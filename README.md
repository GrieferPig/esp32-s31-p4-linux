# Linux 6.18 LTS for ESP32-S31 and ESP32-P4

Native RV32 Linux on Espressif microcontrollers

- **ESP32-S31** — Sv32, dual-core SMP, Wi-Fi and Bluetooth.
- **ESP32-P4** — (Yes, it's *technically* [MMU Linux](#mmu-flavored-mmu))

<p align="center">
  <img src="https://raw.githubusercontent.com/GrieferPig/esp32-s31-linux-docs/main/bootlog.png"
       alt="Linux booted on an ESP32-S31 development board"
       width="850">
</p>

## Quick Start

Download the image for your board from the [latest release](https://github.com/GrieferPig/esp32-s31-p4-linux/releases/latest).

| Board | Flash image |
|---|---|
| ESP32-S31-Function-CoreBoard-1 | [`s31-coreboard_full_flash.bin`](https://github.com/GrieferPig/esp32-s31-p4-linux/releases/latest/download/s31-coreboard_full_flash.bin) |
| ESP32-S31-Korvo-1 | [`s31-korvo_full_flash.bin`](https://github.com/GrieferPig/esp32-s31-p4-linux/releases/latest/download/s31-korvo_full_flash.bin) |
| ESP32-S31 (generic) | [`s31-generic_full_flash.bin`](https://github.com/GrieferPig/esp32-s31-p4-linux/releases/latest/download/s31-generic_full_flash.bin) |
| Waveshare ESP32-P4-WIFI6-DEV-KIT | [`p4-waveshare-wifi6-dev-kit_full_flash.bin`](https://github.com/GrieferPig/esp32-s31-p4-linux/releases/latest/download/p4-waveshare-wifi6-dev-kit_full_flash.bin) |
| Waveshare ESP32-P4-Pico | [`p4-waveshare-pico_full_flash.bin`](https://github.com/GrieferPig/esp32-s31-p4-linux/releases/latest/download/p4-waveshare-pico_full_flash.bin) |
| ESP32-P4 (generic) | [`p4-generic_full_flash.bin`](https://github.com/GrieferPig/esp32-s31-p4-linux/releases/latest/download/p4-generic_full_flash.bin) |

Generic images enable only on-chip peripherals. To support another board, adapt an existing device tree. PRs welcome!

### Building from source

Run `git submodule update --init buildroot` once to fetch Buildroot, then build for your chip.

```sh
make TARGET=esp32s31 image
# or
make TARGET=esp32p4 image
```

S31 uses the released firmware by default. To test the matching firmware
review branch, follow the [local firmware build instructions](buildroot-external/package/s31-firmware/README.md).

### Updating the P4 kernel

The P4 layout stores the XIP kernel separately from CramFS.
Use a fresh Buildroot output directory when upgrading from the layout
that stored `/boot/xipImage` inside CramFS.

For the first migration, back up `persist` and install the matching SPL,
U-Boot, FIT header, kernel, rootfs and board DTB together. The full flash
image overwrites data in `persist`, which still starts at `0xe8c000`.

For later updates, use files from the same build under
`out-buildroot-esp32p4/images/`. With unchanged U-Boot and DTB, a kernel
update requires only these two writes.

| Flash offset | File |
|---|---|
| `0xe000` | `fit/<board>/p4-fit-header.dtb` |
| `0x40000` | `xipImage` |

The FIT header records the size and SHA-256 digest of the kernel, U-Boot
and DTB. If the DTB changes too, write `fit/<board>/p4-dtb.bin` at
`0xe7c000`. Update `rootfs.cramfs` independently at `0x7e0000`.

## Documentation

~[Over here](...)~

> Note: Outdated, updates pending.

## Hardware support

### Legend

| Status | Meaning |
|---|---|
| 🟢 Stable | Fully supported and tested |
| 🟡 Experimental | Supported and mostly working |
| 🟠 WIP | Driver exists, features not complete |
| 🔴 Unsupported | Not implemented |
| ⚫ N/A | Lacks relevant peripheral |

### System

| Feature | ESP32-S31 | ESP32-P4 |
|---|---|---|
| Linux 6.18 | 🟢 Stable | 🟢 Stable |
| MMU | 🟢 Stable (Sv32) | 🟢 Stable [(MMU-Flavored MMU)](#mmu-flavored-mmu) |
| Dual-core SMP | 🟢 Stable | 🟡 Experimental |
| LP firmware and mailbox | 🟡 Experimental | 🟠 WIP |
| Power management | 🟠 WIP | 🔴 Unsupported |

### Wireless

| Feature | ESP32-S31 | ESP32-P4 |
|---|---|---|
| Wi-Fi station | 🟢 Stable | ⚫ N/A |
| Bluetooth (via BTstack) | 🟢 Stable | ⚫ N/A |
| IEEE 802.15.4 / WPAN | 🟠 WIP | ⚫ N/A |

### Peripherals

| Feature | ESP32-S31 | ESP32-P4 |
|---|---|---|
| GPIO | 🟢 Stable | 🟢 Stable |
| UART / USB Serial-JTAG | 🟢 Stable | 🟢 Stable |
| I2C0/I2C1 | 🟡 Experimental | 🟡 Experimental |
| GPSPI2/GPSPI3 host & target | 🟡 Experimental | 🟡 Experimental |
| I2S/TDM & audio | 🟡 Experimental | 🟡 Experimental |
| SD/MMC | 🟢 Stable | 🟡 Experimental |
| Ethernet | 🟢 Stable | 🟡 Experimental |
| USB gadget / host | 🟡 Experimental | 🟡 Experimental |
| AHB/AXI GDMA | 🟡 Experimental | 🟡 Experimental |
| DMA2D / PPA / JPEG / Camera | 🟡 Experimental | 🟡 Experimental |
| Timers, PWM, and pulse counter | 🟡 Experimental | 🟡 Experimental |
| Analog and sensor blocks | 🟡 Experimental | 🟡 Experimental |
| Watchdog, NVMEM, RNG, and crypto | 🟢 Stable | 🟡 Experimental |
| TWAI/CAN | 🟠 WIP | 🟠 WIP |
| RMT | 🟡 Experimental | 🟠 WIP |

## FAQs

### MMU-flavored MMU?

**TL;DR: hardware translation/permission enforcement, software PT management** 

Despite not having a Sv32 MMU, the P4 does have a flash/PSRAM remapper, which (surprisingly) implements page-based virtual memory translation for the flash/PSRAM PA region. Combined with PMP (Physical Memory Protection), one can implement a MIPS-style, software backed, hardware enforced MM mechanism.

The P4 has two remappers, one for flash and the other for PSRAM. Each remapper has 1024 entries of 64KiB (**ENORMOUS!**) pages[^1], spanning 64MiB in total. Since we care about PSRAM only, this means its maximum VA address range would be a *rather pitiful* 64MiB, compared to 4GiB for Sv32. Subtracting linear mapping (assuming 32MiB PSRAM) for the kernel's use and `vmalloc()` usage, an application would have 28MiB usable VA space. This means that although it is enough for most applications that realistically would run on the P4, anything that allocates a large section of pages (e.g. Go programs) would deplete VA and not run. There's not really a way to bypass this unless we intercept memory access and manually translate the addresses on the fly, which is really bad for performance.

Another difference is that Sv32 is per-hart, while the remapper mapping is shared across two harts. This made SMP more complicated, as two processes can be mapped to the same VA and therefore causing conflicts. It is possible to mitigate this by leveraging PIE (position-independent executables) supported by the `musl` toolchain, by loading executables to different base addresses allocated by the OS, so that parallel processes's VA mapping are less likely to overlap. Overlap can still occur, and in this case, a software arbiter is needed to temporarily pause execution of a program in favor of the other's VA mapping.

For permission control, PMP provides permission management for user code. However, it only has 16 entries (doubled to 32 on the later `v3.x` chips), and doesn't fit the 448 PTEs needed for each process. That's why Linux still has to manage all the PT and PTEs in software, and flush/refill when needed (triggered by a PMP access violation, similar to a page fault). Think the hardware PMP and remapper entries as a TLB. NAPOT PMP entries are also preferred when the mapping allows it, so that contiguous multi-page mapping doesn't consume an absurd amount of PMP and "evicts" PMP entries too frequently. The P4 also has a PMAC builtin per hart, which is Espressif's enhanced[^2] version of the PMP that functions independently. It has 16 entries per core too, so it can be used to offload some of the entries from PMP (which turned out to be very useful on the rev1.3 P4!)

That said, for applications that loads dynamic libraries (like `CPython` when loading modules), there isn't just enough PMP entries to cover all these items. So, for those who seek *ultimate performance*, you can disable all page protection[^3], while keeping the bare minimal (unmapped holes and COW faults) that makes Linux work.  It makes Python almost twice as fast when loading modules on rev1.3 P4, though less noticeable on rev3.2. This option is accessible under `esp32-config` -> Advanced -> Performance -> Disable page permission protection (default off).

[^1]: Later `v3.x` revisions introduced selectable page sizes, but using smaller pages would reduce VA space as remapper entries haven't increased.
[^2]: i guess
[^3]: **Beware that applications CAN overwrite each other's memory under this mode.**

### Vibe-coded?

I noticed folks on [Hacker News](https://news.ycombinator.com/item?id=49087499) questioning the use of AI-generated code. For transparency:

Yes. I understand the esp32 microcontroller architecture to some extent, but I barely know how to port Linux to other RISC-V platforms. What I did is to tell the agent something like "Go implement an IPC transport that uses a shared SRAM buffer and an IPC interrupt doorbell" or "sdmmc uses designware ip, search esp-idf usage and port the existing Linux driver over." An AI agent on its own would never discover S31's bespoke hardware behavior without my guidance, for example, that the register `mcliccfg` has writable bits, despite esp-idf saying otherwise. However, AI assistance is the direct reason why I am able to progress this fast, and I did learn a lot about kernel development during the process.
