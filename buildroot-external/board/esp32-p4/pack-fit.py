#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Pack a P4 external-data FIT with separate XIP kernel and CramFS partitions."""

import argparse
import hashlib
import struct
import subprocess
import tempfile
from pathlib import Path

CRAMFS_MAGIC = 0x28CD3D45


def run(*cmd):
    return subprocess.check_output([str(x) for x in cmd], text=True).strip()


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
linux_flash_off = 0x040000
rootfs_off = 0x7E0000
dtb_off = 0xE7C000
dtb_limit = 0x10000  # 64 KiB
persist_off = 0xE8C000
assert dtb_off + dtb_limit == persist_off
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

# SPL enforces the kernel slot. Reject stale DTBs before writing an image.
kernel_limit = rootfs_off - linux_flash_off
rootfs_limit = dtb_off - rootfs_off
for label, offset, size in (
    ("kernel", linux_flash_off, kernel_limit),
    ("rootfs", rootfs_off, rootfs_limit),
    ("dtb", dtb_off, dtb_limit),
):
    node = f"/flash@40000000/partitions/partition@{offset:x}"
    if (run("fdtget", a.dtb, node, "label") != label or
            run("fdtget", "-t", "u", a.dtb, node, "reg") != f"{offset} {size}"):
        p.error(f"unexpected P4 {label} partition in {a.dtb} (rebuild Linux)")

# The Waveshare Pico extends persist into the upper 16 MiB of NOR.
node = f"/flash@40000000/partitions/partition@{persist_off:x}"
if run("fdtget", a.dtb, node, "label") != "persist" or run(
    "fdtget", "-t", "u", a.dtb, node, "reg"
) not in {f"{persist_off} {size - persist_off}" for size in (16 << 20, 32 << 20)}:
    p.error(f"unexpected P4 persist partition in {a.dtb}")

rootfs = a.rootfs.read_bytes()
if not 96 <= len(rootfs) <= rootfs_limit:
    p.error(f"CramFS does not fit 0x{rootfs_limit:x}-byte rootfs slot ({len(rootfs)} bytes)")

magic, fs_size = struct.unpack_from("<II", rootfs)
if magic != CRAMFS_MAGIC or not 76 <= fs_size <= len(rootfs):
    p.error("invalid little-endian CramFS image")

linux_payload = a.linux.read_bytes()
if len(linux_payload) < 64 or linux_payload[56:60] != b"RSC\x05":
    p.error("expected a RISC-V Linux xipImage")
if struct.unpack_from("<Q", linux_payload, 16)[0] != len(linux_payload):
    p.error("XIP Image header must describe the exact NOR payload")

devices = [
    ("uboot", a.uboot, "standalone", "u-boot", 0xF000, uboot_dest, 0x2B000),
    ("linux", a.linux, "kernel", "linux", linux_flash_off, linux_vaddr, kernel_limit),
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
        '/dts-v1/; / { description = "ESP32-P4 Linux (XIP)"; '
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
    for name, _, _, _, off, _, _ in devices:
        flash[off : off + len(stored[name])] = stored[name]
    flash[rootfs_off : rootfs_off + len(rootfs)] = rootfs

    fit_end = dtb_off + len(stored["dtb"])
    (out / "p4-fit-header.dtb").write_bytes(header)
    (out / "p4-fit-uboot.bin").write_bytes(stored["uboot"])
    (out / "p4-dtb.bin").write_bytes(stored["dtb"])
    (out / "p4.itb").write_bytes(flash[fit_off:fit_end])
    (out / "p4_full_flash.bin").write_bytes(flash)

print(
    f"Packed P4 XIP: kernel @ 0x{linux_flash_off:x} ({len(linux_payload)}/{kernel_limit} B), "
    f"rootfs @ 0x{rootfs_off:x} ({len(rootfs)}/{rootfs_limit} B), "
    f"dtb @ 0x{dtb_off:x} ({len(stored['dtb'])}/{dtb_limit} B)"
)
