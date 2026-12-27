#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Pack a standard external-data FIT into the P4 CramFS XIP flash layout.
/boot/xipImage (uncompressed, contiguous, 64 KiB-aligned, mapped to
0x41000000 by SPL via the MSPI flash MMU) lives inside the CramFS rootfs
partition at 0x040000..0xe7c000. The DTB sits in its own 64 KiB flash
partition at 0xe7c000..0xe8c000.
No IDF loader/app is installed. No flash device or network is accessed.
"""

import argparse
import hashlib
import stat
import struct
import subprocess
import tempfile
from pathlib import Path

CRAMFS_MAGIC = 0x28CD3D45
CRAMFS_FLAG_EXT_BLK_PTRS = 0x00000800
CRAMFS_BLK_FLAG_UNCOMPRESSED = 1 << 31
CRAMFS_BLK_FLAG_DIRECT_PTR = 1 << 30
CRAMFS_BLK_FLAGS = CRAMFS_BLK_FLAG_UNCOMPRESSED | CRAMFS_BLK_FLAG_DIRECT_PTR
MMU_PAGE_SIZE = 0x10000


def run(*cmd):
    return subprocess.check_output([str(x) for x in cmd], text=True).strip()


def cramfs_read_inode(img: bytes, off: int):
    w0, w1, w2 = struct.unpack_from("<III", img, off)
    mode = w0 & 0xFFFF
    size = w1 & 0xFFFFFF
    namelen = (w2 & 0x3F) << 2
    data_off = (w2 >> 6) << 2
    return mode, size, namelen, data_off


def cramfs_find_child(img: bytes, fs_size: int, dir_off: int, dir_size: int, target: str):
    pos = dir_off
    end = dir_off + dir_size
    if end > fs_size:
        raise ValueError("CramFS directory extends past image end")
    while pos + 12 <= end:
        mode, size, namelen, data_off = cramfs_read_inode(img, pos)
        name_end = pos + 12 + namelen
        if name_end > end:
            raise ValueError("CramFS directory entry name truncated")
        name = img[pos + 12 : name_end].rstrip(b"\x00").decode("utf-8", errors="strict")
        if name == target:
            return mode, size, data_off
        pos = name_end
    raise FileNotFoundError(f"CramFS entry not found: {target}")


def cramfs_find_raw(img: bytes, path_parts: tuple[str, ...], require_page_align: bool):
    if len(img) < 76:
        raise ValueError("CramFS image too small")
    magic, fs_size, flags = struct.unpack_from("<III", img, 0)
    if magic != CRAMFS_MAGIC:
        raise ValueError("expected a little-endian CramFS image")
    if not 76 <= fs_size <= len(img):
        raise ValueError("invalid CramFS size field")
    if not (flags & CRAMFS_FLAG_EXT_BLK_PTRS):
        raise ValueError("CramFS missing CRAMFS_FLAG_EXT_BLOCK_POINTERS")
    inode = cramfs_read_inode(img, 64)
    mode, size, data_off = inode[0], inode[1], inode[3]
    for part in path_parts:
        if not stat.S_ISDIR(mode):
            raise ValueError(f"not a directory while walking {path_parts}")
        mode, size, data_off = cramfs_find_child(img, fs_size, data_off, size, part)
    if not stat.S_ISREG(mode) or size < 64:
        raise ValueError(f"{'/'.join(path_parts)} is not a valid regular file")
    blocks = (size + MMU_PAGE_SIZE - 1) // MMU_PAGE_SIZE
    if data_off + blocks * 4 > fs_size:
        raise ValueError("CramFS block pointer table out of bounds")
    base_off = None
    rem = size
    for i in range(blocks):
        ptr, = struct.unpack_from("<I", img, data_off + i * 4)
        if (ptr & CRAMFS_BLK_FLAGS) != CRAMFS_BLK_FLAGS:
            raise ValueError(f"block {i} of /{'/'.join(path_parts)} is not direct uncompressed raw")
        blk_off = (ptr & ~CRAMFS_BLK_FLAGS) << 2
        chunk = min(MMU_PAGE_SIZE, rem)
        if blk_off + chunk > fs_size:
            raise ValueError(f"block {i} data out of bounds")
        if base_off is None:
            if require_page_align and blk_off % MMU_PAGE_SIZE != 0:
                raise ValueError(f"block 0 offset 0x{blk_off:x} is not 64 KiB-aligned")
            base_off = blk_off
        elif blk_off != base_off + i * MMU_PAGE_SIZE:
            raise ValueError(f"block {i} is not contiguous (expected 0x{base_off + i * MMU_PAGE_SIZE:x}, got 0x{blk_off:x})")
        rem -= chunk
    return base_off, size


p = argparse.ArgumentParser()
for key in ("spl", "uboot", "linux", "dtb", "out"):
    p.add_argument(key, type=Path)
p.add_argument("--mkimage", default="mkimage")
p.add_argument("--rootfs", required=True, type=Path)
a = p.parse_args()
out = a.out.resolve()
out.mkdir(parents=True, exist_ok=True)

fit_off, capacity = 0xE000, 16 << 20
uboot_dest = 0x4FF40000
spl_entry = 0x4FF6B000
flash_win = 0x40000000
system_off = 0x040000
dtb_off = 0xE7C000
dtb_limit = 0x10000  # 64 KiB
persist_off = 0xE8C000
assert dtb_off + dtb_limit == persist_off
system_limit = dtb_off - system_off  # 0x00e3c000 (14.23 MiB)
linux_vaddr = 0x41000000

spl = a.spl.read_bytes()
if len(spl) > 32:
    chip_id, _, min_rev, max_rev = struct.unpack_from("<HBHH", spl, 12)
else:
    chip_id, min_rev, max_rev = 0, 0, 0
if not (
    32 < len(spl) <= fit_off - 0x2000
    and spl[:2] == b"\xe9\x01"
    and struct.unpack_from("<I", spl, 4)[0] == spl_entry
    and chip_id == 0x12
    and min_rev <= 103
    and max_rev >= 300
):
    p.error("expected direct ROM -> universal P4 U-Boot single-segment SPL")
addr, n = struct.unpack_from("<II", spl, 24)
if addr != spl_entry or not 0 < n < 0xB000 or n > len(spl) - 33:
    p.error("SPL segment lies outside its reserved SRAM or ESP image")

rootfs = a.rootfs.read_bytes()
if not 96 <= len(rootfs) <= system_limit:
    p.error(f"CramFS does not fit 0x{system_limit:x}-byte rootfs slot ({len(rootfs)} bytes)")

linux_in_fs_off, linux_in_fs_size = cramfs_find_raw(rootfs, ("boot", "xipImage"), True)
linux_flash_off = system_off + linux_in_fs_off
if linux_flash_off % MMU_PAGE_SIZE != 0:
    p.error(f"/boot/xipImage flash offset 0x{linux_flash_off:x} is not 64 KiB-aligned")

linux_payload = a.linux.read_bytes()
if len(linux_payload) < 64 or linux_payload[56:60] != b"RSC\x05":
    p.error("expected a RISC-V Linux xipImage")
if struct.unpack_from("<Q", linux_payload, 16)[0] != len(linux_payload):
    p.error("XIP Image header must describe the exact NOR payload")
if linux_in_fs_size != len(linux_payload) or rootfs[linux_in_fs_off : linux_in_fs_off + linux_in_fs_size] != linux_payload:
    p.error("/boot/xipImage inside CramFS does not match provided xipImage")

devices = [
    ("uboot", a.uboot, "standalone", "u-boot", 0xF000, uboot_dest, 0x2B000),
    ("linux", a.linux, "kernel", "linux", linux_flash_off, linux_vaddr, system_limit),
    ("dtb", a.dtb, "flat_dt", "linux", dtb_off, flash_win + dtb_off, dtb_limit),
]

with tempfile.TemporaryDirectory(dir=out) as td:
    t = Path(td)
    nodes = []
    stored = {}
    for name, path, kind, osname, off, dest, limit in devices:
        payload = path.read_bytes()
        if not 64 <= len(payload) <= limit:
            p.error(f"{name} outside board slot ({len(payload)} bytes, limit {limit})")
        stored[name] = payload
        (t / (name + ".bin")).write_bytes(payload)
        entry = "" if name == "dtb" else f"entry = <0x{dest:x}>;"
        nodes.append(
            f'{name} {{ description = "{name}"; '
            f'data = /incbin/("{name}.bin");\n'
            f'            type = "{kind}"; arch = "riscv"; '
            f'os = "{osname}"; compression = "none";\n'
            f'            load = <0x{dest:x}>; {entry} '
            'hash-1 { algo = "sha256"; }; };'
        )

    its = t / "p4.its"
    its.write_text(
        '/dts-v1/; / { description = "ESP32-P4 Linux (CramFS XIP)"; '
        "#address-cells = <1>; images {\n"
        + "\n".join(nodes)
        + '\n}; configurations { default = "p4"; p4 { firmware = "uboot"; '
        'kernel = "linux"; fdt = "dtb"; }; }; };\n'
    )
    compact = t / "compact.itb"
    run(a.mkimage, "-f", its, "-E", "-p", "0x1000", compact)
    original = compact.read_bytes()
    hsize = struct.unpack_from(">I", original, 4)[0]
    hdr = t / "manifest.dtb"
    hdr.write_bytes(original[:hsize])
    for name, path, kind, osname, off, dest, limit in devices:
        node = "/images/" + name
        position = int(run("fdtget", "-t", "x", hdr, node, "data-position"), 16)
        size = int(run("fdtget", "-t", "x", hdr, node, "data-size"), 16)
        payload = stored[name]
        digest = hashlib.sha256(payload).digest()
        hashed = bytes(
            int(b, 16)
            for b in run("fdtget", "-t", "bx", hdr, node + "/hash-1", "value").split()
        )
        if hashed != digest or size != len(payload) or original[position : position + size] != payload:
            raise ValueError(f"mkimage data/hash mismatch: {name}")
        run("fdtput", "-t", "x", hdr, node, "data-position", f"{off - fit_off:x}")

    header = hdr.read_bytes()
    if len(header) > 4096:
        raise ValueError("oversized FIT header")

    flash = bytearray(b"\xff" * capacity)
    flash[0x2000 : 0x2000 + len(spl)] = spl
    flash[fit_off : fit_off + len(header)] = header
    flash[0xF000 : 0xF000 + len(stored["uboot"])] = stored["uboot"]
    flash[system_off : system_off + len(rootfs)] = rootfs
    flash[dtb_off : dtb_off + len(stored["dtb"])] = stored["dtb"]

    fit_end = dtb_off + len(stored["dtb"])
    (out / "p4-fit-header.dtb").write_bytes(header)
    (out / "p4-fit-uboot.bin").write_bytes(stored["uboot"])
    (out / "p4-system.cramfs").write_bytes(rootfs)
    (out / "p4-dtb.bin").write_bytes(stored["dtb"])
    (out / "p4.itb").write_bytes(flash[fit_off:fit_end])
    (out / "p4_full_flash.bin").write_bytes(flash)

print(
    f"Packed P4 CramFS XIP + 64K DTB: rootfs={len(rootfs)}/{system_limit} B, "
    f"/boot/xipImage @ 0x{linux_flash_off:x} -> 0x{linux_vaddr:x} ({linux_in_fs_size} B), "
    f"dtb @ 0x{dtb_off:x} ({len(stored['dtb'])}/{dtb_limit} B)"
)
