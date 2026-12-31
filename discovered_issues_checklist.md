# ESP32-S31 & ESP32-P4 Discovered Issues Checklist

**Updated:** 2026-12-30  
**Current Local Repo State (clean, unpushed):**
- `~/linux-esp32-s31`: `v6.18-esp32-s31-merge-ready` @ `726004334474` (Round 20 Phase 4 cleanup on top of `330b7cc47247`; **0** `esp32`/`s31`/`p4`/`radio` `.inc` fragments remain; experimental `p4-4k-pages` branch removed totally)
  - Modified upstream `.c` driver files under `drivers/` vs `v6.18`: **3** (`drivers/usb/dwc2/params.c`, `drivers/gpu/drm/panel/panel-ilitek-ili9881c.c`, `drivers/mmc/host/dw_mmc.c` — explicitly approved dual-slot + `SDIO_EDGE_IRQ` subset). Plus `drivers/mmc/host/dw_mmc.h` and `#ifndef` `-Wunused-function` guards in `mm/page_alloc.c` and `mm/shmem.c`.
- `~/esp32-s31-linux-firmware`: `s31-merge-ready` @ `632aad0` (`linux-esp32-s31` pinned to `726004334474`, `opensbi-esp32-s31` pinned to `909f54c`)
- `~/esp32-s31-linux`: `main` (checklist updated below)

**Hardware Status:**
- `COM9`: `Waveshare ESP32-P4-WIFI6-DEV-KIT` (`ESP32-P4` rev v1.3, 5" Raspberry Pi Touch Display 2, OV5647 CSI, MAC `e8:f6:0a:e0:f3:76`) — **Connected & live-verified with 64 KiB `#31 SMP`** (`p4-r23`: `fb0` `720x1280` RGB565, `P4-CLIC 24 Level`, `async GDMA zero-page pool active (chan=dma2chan0 target=8)` with `zero_pool_dma_ok=210`/`dma_err=0`/`hits=205`/`misses=16`, `ZERO_CHECK_OK 32`, ALSA card `0 [ES8311]`, `Goodix-TS ID 911 v1060`, `30/30` CSI smoke = `430/430` post-`2f61c815777b`, `mmc0` 40 MHz SD `max_segments=64`, `mmc1` ESP32-C6 SDIO `0092:6666`/`0092:7777`, `Slab: 4,160 kB`, `MemAvailable: 16,960 kB` w/ `fb0` + ALSA + zero pool, `pmac_gap_verified=0x3`, `pmac_ro_verified=0x3,0x3`); SPL, U-Boot, `/persist` preserved.
- `COM7`: `ESP32-S31-Function-CoreBoard-1` (`ESP32-S31NRV16`, MAC `30:ed:a0:f3:d4:ac`) — **Currently unplugged**; `s31-blob-fp-adapter.o`, `esp32s31-radio-{rtos,smode}.o`, `kernel/sched/{core,build_policy}.o`, `espressif-gdma-ahb.o`, `dw_mmc.o`, `dw_mmc-espressif.o`, `mm/page_alloc.o`, and `mm/shmem.o` compile-verified cleanly on `k-s31-final` (`-j1`, 0 warnings).
- `COM24`: `Waveshare ESP32-S31-Zero` (`ESP32-S31NRV32`, MAC `1c:29:04:d7:ee:dc`) — **Currently unplugged**; `xipImage` + `esp32s31-waveshare-zero.dtb` staged.

---

## 1. Open Gaps Requiring Upstream / Bootloader / Driver / Hardware Action

- [ ] **[MONITOR | P4 | single `sh[90]` SIGSEGV on `#25 SMP`]** Observed once immediately after `FAIL 23` (`TIMEOUT 1`) on `p4-r17` (`epc=0x00200020, ra=0x00200020, t1="/cam", cause=1`). Did not recur across `510` subsequent CSI runs (`80` on `#26`, `100` on `#27`, `100` on `#28`, `100` on `#29`, `100` on `#30`, `30` on `#31`). The preceding `TIMEOUT 1` stall itself was fixed in `2f61c815777b`; re-open if ever observed again.

---

## 2. Open / Blocked Findings (Pre-Existing / Hardware)

- [ ] **[BLOCKED | SW | LOW] `hostapd` v2.11 / `wpa_supplicant` built without `SAE` (WPA3)** — `BR2_PACKAGE_*_WPA3` unconditionally selects `libopenssl`; S31 SquashFS only has `77,824 B` (`76 KiB`) free.
- [ ] **[BLOCKED | HW | LOW] `COM24` USB-Serial/JTAG drops characters on fast uploads** — pace serial writes or transfer binaries over Wi-Fi TCP.
- [ ] **[LOW | S31] `crypto@20508000` intentionally `status = "disabled"` in `esp32s31.dtsi:415`** (closed Wi-Fi stack owns AES island while associated).
- [ ] **[LOW | S31/P4] I2C at 100 kHz, PSRAM `memcpy` vs `memset`, SPI Flash MTD sequential read** (measured baselines documented).

---

## 3. Remaining Static Analysis & Untested Coverage

- [ ] **[PENDING | HW] Live boot verification of S31 (`COM7` / `COM24`) with `726004334474`** — S31 boards are currently unplugged (Phase 4 radio/sched objects, `espressif-gdma-ahb.o`, `dw_mmc.o`, `dw_mmc-espressif.o`, `mm/page_alloc.o`, and `mm/shmem.o` compile-verified 0 warnings with `-j1`).
- [ ] **[PRE-EXISTING | STYLE] `checkpatch.pl` branch warnings** — 0 errors, 147 minor pre-existing warnings; `4db5a411137d`..`330b7cc47247` (excluding `ae12399daabb`) each have `0 errors, 0 warnings`, and P4 64K / S31 `mm/`, `dw_mmc`, and `espressif-gdma-ahb.o` compile with **0 warnings**. `ae12399daabb` adds 2 undocumented-compatible warnings for `"raspberrypi,dsi-5inch"`.
- [ ] **[REMAINING | HARDWARE-SPECIFIC] Phase 4 core internals** — safe cleanups completed in Round 20 (`99b5aa9ed0be`..`726004334474`); remaining code is inherently SoC-specific (P4 M-mode PMP/PMAC/MSPI0 MMU with no Sv32 walker, P4 dual-core MMU & S31 radio PI/fair-server scheduler hooks, S31 radio blob OS/S-mode shim `.c` files).
- [ ] **[NOT TESTED] Full 120+-commit incremental bisect build sweep** (skipped earlier under `-j1` wall-clock budget).
- [ ] **[BLOCKED | HW] S31 Analog/ETM/PARLIO/SPI/UART/SDMMC overlays, Ethernet/USB/display traffic; P4 SDIO Wi-Fi module, Ethernet cable (NO-CARRIER), LP ELF**.

---

## 4. Fixed, Root-Caused & Verified

### Round 20 — Phase 4 Cleanup: Fold All 12 `.inc` Fragments, Drop `sched` Whitespace Churn & Duplicate SPDX (`99b5aa9ed0be`..`726004334474` / `632aad0`, P4 live on `COM9` `#31 SMP`, S31 `-j1` compile-verified)
- [x] **[PASS | `kernel/sched/` hygiene (`99b5aa9ed0be`)]** Reverted 9 pure blank-line hunks in `kernel/sched/core.c` and 4 in `kernel/sched/sched.h` vs `v6.18`, and folded single-use `kernel/sched/s31-radio-fair-server.inc` (15 lines) into `kernel/sched/deadline.c` (preserving all functional P4/S31 sched hooks verbatim). Byte-exact `text/data/bss` on both P4 and S31 `core.o`/`build_policy.o`.
- [x] **[PASS | `arch/riscv/mm/` cleanup (`00fdd6f76524`)]** Folded single-use `arch/riscv/mm/esp32p4_trusted_rwx.inc` (1,522 lines) into `arch/riscv/mm/esp32p4_mmu.c`, and dropped the duplicate `SPDX-License-Identifier` inside `arch/riscv/mm/tlbflush.c`'s `#else` branch. Byte-exact `text/data/bss` for `esp32p4_mmu.o` (`99432/576/23188`) and `tlbflush.o` (`234/4/0`); live-verified on `#31 SMP` (`ZERO_CHECK_OK 32`, `zero_pool_dma_ok=210`/`dma_err=0`, `P4-CLIC 24 Level`, `ES8311`, `Goodix-TS`, `mmc1` SDIO, `30/30` CSI smoke).
- [x] **[PASS | S31 radio `.inc` elimination (`726004334474`)]** Folded the remaining 10 single-use `.inc` fragments (including nested `s31-radio-errno-domain.inc`) into `arch/riscv/kernel/s31-blob-fp-adapter.c`, `drivers/platform/esp32s31-radio-rtos.c`, and `drivers/platform/esp32s31-radio-smode.c`. **0** `esp32`/`s31`/`p4`/`radio` `.inc` fragments remain in the tree. Exact expanded-source match on all 5 host files; S31 `-j1` build `0` warnings (`s31-blob-fp-adapter.o` & `esp32s31-radio-smode.o` byte-exact; `esp32s31-radio-rtos.o` `-102 B` in `.text`/`.rodata`, `data`/`bss` identical, from shorter `__FILE__` strings). Live S31 boot pending `COM7`/`COM24` reconnection.

### Round 19 — `P4-CLIC 24 Level` & AHB-GDMA `DMA_MEMSET` Zero-Page Pool (`95ceb1ed28ee`..`330b7cc47247` / `0c04a2a`, live on `COM9` `#29–#30 SMP`)
- [x] **[PASS | `P4-CLIC 24 Edge` cosmetic label (`95ceb1ed28ee`)]** Called `irq_set_irq_type(irq, IRQ_TYPE_LEVEL_HIGH)` after `irq_create_mapping()` in `dsi_map_irq()`. `/proc/interrupts` now accurately reports `P4-CLIC 24 Level 500a0000.display-controller, espressif-csi`.
- [x] **[PASS | `esp32p4-mmu` async `DMA_MEMSET` zero-page pool (`330b7cc47247`)]** Added `esp32s31_ahb_prep_memset()` (`1024 B` pattern buffer, `2,000 B` of the `SZ_4K` coherent SRAM pool per 64 KiB fill), advertised `DMA_MEMSET` on `dma_dev` (cleared on `slave_dev`), and bumped `esp32p4_ahb_layout.memcpy_first` from `1` to `2` after `#29 SMP` caught `zero_pool` claiming `I2S0` TX's channel 1 (`Missing dma channel for stream: 0`). Verified live on `#30 SMP`: `async GDMA zero-page pool active (chan=dma2chan0 target=8)` (IRQ `58`), `zero_pool_hits=876`, `zero_pool_misses=16`, `zero_pool_dma_ok=879`, `zero_pool_dma_err=0`, `ZERO_CHECK_OK 32` (2 MiB verified zero), ALSA card `0 [ES8311]` probes cleanly, concurrent `mmcblk0 dd` + `100/100` CSI capture passes (`0` failures, `0` warnings). Note: `python3 -c "pass"` measured `1.09s` (`sum(i*i)`: `1.25s`) with `fb0` + ALSA + zero pool active (vs `#22`'s `0.94s`/`1.32s` w/o `fb0`). Both P4 and S31 `espressif-gdma-ahb.o` compile with `0` warnings (`-j1`); `checkpatch.pl` `0 errors, 0 warnings`.

### Round 18 — DSI Unbind Fix, `dw_mmc` Dual-Slot & SDIO, and CSI `TIMEOUT 1` Root-Cause Fix (`8ebcaab9be42`..`2f61c815777b`, live on `COM9` `#26–#28 SMP`)
- [x] **[PASS | `esp32p4-dsi-drm` sysfs unbind/rebind panic (`8ebcaab9be42`)]** Unregistered `dsi->device` (with `get_device`/`put_device`) before `mipi_dsi_host_unregister()` in `esp32p4_dsi_unregister_host()`, and called it from `p4_remove()` after `drm_dev_unplug()` + `drm_atomic_helper_shutdown()`, preventing double `mipi_dsi_detach()` (`WARN_ON(!dsi->attached)`). Verified live on `#26`/`#28 SMP`: unbind removes `/dev/fb0` cleanly with zero `BUG`/`WARN`, and re-bind restores `720x1280` RGB565 `/dev/fb0` and `/dev/video4`.
- [x] **[PASS | `dw_mmc` dual-slot & ESP32-C6 SDIO (`268d7d62ee1e`)]** Restored only the minimal dual-slot + `DW_MMC_QUIRK_SDIO_EDGE_IRQ` subset of pre-`abbac8e8f536` `dw_mmc.{c,h}` and `dw_mmc-espressif.c` (explicitly authorized; excludes noncoherent IDMAC, lost-IRQ hrtimer poll, P4 profile override, short SCR quirk, `irq_handler_lock`, and error log spam), while preserving `ESP32P4_SDMMC_MAX_SEGS = 64` across all registered slots. Verified live on `#26`/`#28 SMP`: `mmc0` high-speed SD card at 40 MHz (`max_segments=64`, cold 4 MiB `dd` in `0.29s` ≈ `13.8 MiB/s`, up from `1.79s` @ 20 MHz), `mmc1` onboard ESP32-C6 SDIO (`mmc1:0001:1` `0092:6666`, `mmc1:0001:2` `0092:7777`), `Slab: 4,096 kB`, `MemAvailable: 19,648 kB` w/ `fb0`. P4 and S31 `dw_mmc` objects both compile with 0 warnings (`-j1`); `checkpatch.pl` `0 errors, 0 warnings`.
- [x] **[PASS | `esp32p4-csi` intermittent frame-1 `TIMEOUT 1` (`2f61c815777b`)]** Stop-path register diagnostics on `#26 SMP` showed 100% correlation (`3/3` failures across `nreq=2` and `nreq=1`, `0/77` passes): `frames=1, seq=1, brg_raw=0x24` (`dma_cfg_has_updated | discard_int_raw`), `flow=0x3c0` (depth `0`), `chen=0x3`, `dma_st=0x0`, `bts=0x95ff`, `host=(0,0,0)`. Upstream unmodified `ov5647.c` writes `{0x0100, 0x01}` inside `ov5647_set_mode()` and then updates `MIPI_CTRL00`/`FRAME_OFF_NUMBER`/`PAD_OUT` mid-stream. Starting `s_stream(1)` before clearing `CSI_BRG_INT_CLR`, arming VDMA, and setting `CSI_BRG_ENABLE = 1` eliminated the stall completely: **`100/100` consecutive opens on `#27 SMP` and `100/100` post-DSI-rebind on `#28 SMP` (`2,000` frames total, `0` failures, `0` `discard_int_raw`, `0` crashes)**. `checkpatch.pl` `0 errors, 0 warnings`; `-j1` build `0` warnings.

### Round 17 — Live 5" Display/Touch Verification & CSI HAL Alignment (`5c7569b59cde` / `3768a73`, live on `COM9` `#25 SMP`)
- [x] **[PASS | 5" Display & Touch (`ae12399daabb`) verified live after 5V power cycle]** `panel_mcu` (`1-0045`) returns `0x89`, backlight `16/31`, `/dev/dri/card0` & `/dev/fb0` (`720x1280` RGB565, `800 Mbps/lane`, `dpi=80 MHz`, `connected enabled`, `28×64K` read OK), `Goodix-TS 1-005d` (`ID 911, version: 1060`) on `/dev/input/event1`, `Slab: 4,096 kB`, `MemAvailable: 17,920–18,624 kB` with `fb0` allocated.
- [x] **[PASS | `esp32p4-csi` ESP-IDF HAL alignment & LP-11 false-positive fix (`5c7569b59cde`)]** With `fb0` and `Goodix-TS` active after power cycle, `ov5647` still reported `CSI_PHY_STOPSTATE=0x0` before `s_stream(1)` even after `EN` reset and `0x0103=0x01` SW reset (all clocks/resets clean: `clk18=0x7c055d7c`, `dphy3c=0x2b3`, `rstc0=0x0`, `rx=0x10000`). Enabled `BIT(10)|BIT(11)` in `P4_CSI_BUS_CLOCKS`, cleared `CSI_PHY_TEST_CTRL1` before `testclr`, dropped the spurious pre-`s_stream(1)` LP-11 poll (matching ESP-IDF `mipi_csi_hal_init()`), disabled `CSI_BRG_ENABLE` before stopping VDMA (matching `s_ctlr_csi_stop()`), and added an `INT_ST0` readback barrier after `INT_CLR0`. Verified live on `#25 SMP` with `fb0` + `Goodix-TS` active: **`10/10` consecutive runs captured `10/10` frames @ `50.2–51.4 fps` (`0.195–0.199s`)** with zero warnings or LP-11 errors (`checkpatch.pl` `0 errors, 0 warnings`; `-j1` build `0` warnings).

### Round 16 — CSI Repeat-Open, PMAC Gap CPUHP, `mm/` Warnings & `dsi-5inch` Restore (`80a45b23b1f6`..`ae12399daabb` / `e726f3d`, live on `COM9` `#22 SMP`)
- [x] **[PASS | `esp32p4-csi` repeat-open LP-11 timeout (`80a45b23b1f6`)]** Reset `CSI_PHY_TEST_CTRL0/1` and widen LP-11 poll (`10 ms → 100 ms`) in `csi_receiver_init()`; power down D-PHY, clear test controls, and pulse `P4_CSI_RESET_MASK` in `csi_receiver_stop()`; switch `start()` error and `stop()` sensor PM release to `pm_runtime_put_sync()`. Repeat opens now pass LP-11 and `STREAMON` consistently (`10/10` consecutive `nreq=2`/`nreq=1` runs captured `10/10` frames @ `50.2–50.3 fps`, `0.199s`). Separate intermittent frame-1 `TIMEOUT 1` tracked in §1.
- [x] **[PASS | `p4_pmac_verify_gap()` under `CONFIG_HOTPLUG_CPU=y` (`b74b3186f458`)]** Dropped `__ro_after_init` from `p4_pmac_gap_verified[]` and `__init` from `p4_pmac_verify_gap_cpu()`, registered `CPUHP_AP_ONLINE_DYN` to mark online harts with discovered PMAC slots and clear `p4_pmac_gap_verified[]` on offline (kept `p4_pmac_ro_verified[]` `__ro_after_init`). Verified live on `#22 SMP`: `pmac_gap_verified=0x3`, `pmac_ro_verified=0x3,0x3`, **`0` `pmp_refills`** and `trusted_budget_fallbacks=0` under `cow_only=1`, and major 64 KiB speedups:
  - `python3 -c "pass"`: `2.09s → 0.94s` (`cow_only=0`, **2.22×**), `1.75s → 0.64s` (`cow_only=1`, **2.73×**)
  - `SMALL` (`sum(i*i)`): `2.12s → 1.32s` (`cow_only=0`), `0.94s` (`cow_only=1`)
  - `PY2M` (`#21 SMP`): `2.30s → 1.06s` (`cow_only=0`), `0.69s` (`cow_only=1`)
  - `25× /bin/true` (`#21 SMP`): `0.71–0.72s → 0.65s` (`cow_only=0`), `0.66s` (`cow_only=1`); `mtd2` 4 MiB `dd`: `0.24s → 0.20s`
- [x] **[PASS | 2 `-Wunused-function` warnings fixed (`fb0b2fba35bc`)]** Guarded `zone_highsize()` under `#ifndef CONFIG_ARCH_COMPACT_PCP_LISTS` (`mm/page_alloc.c`) and `zero_pipe_buf_get()`..`shmem_file_splice_read()` under `#ifndef CONFIG_ESP32P4_SLUB_SUBPAGE` (`mm/shmem.c`). Zero compiler warnings on both P4 64K and S31 `mm/` (`-j1`); `checkpatch.pl` `0 errors, 0 warnings`.
- [x] **[PASS | `raspberrypi,dsi-5inch` panel match (`ae12399daabb`)]** Restored Pi OS panel patch matching `07aff3e43a7f`; verified live on `#22/#25 SMP` after 5V power cycle (see Round 17).
- [x] **[PASS | Firmware submodule pin (`e726f3d`)]** Pinned `linux-esp32-s31` in `~/esp32-s31-linux-firmware` (`s31-merge-ready`) to `ae12399daabb`.

### Round 15 — Fix 12.25 MiB `kmalloc-64k` Regression & Remove 4 KiB Implementation (`4db5a411137d`, live on `COM9` `#20 SMP`)
- [x] **[PASS | Root cause of 12.25 MiB `Slab` regression fixed]** Capped `mmc->max_segs = 64` (`max_req_size = 256 KiB`, `max_blk_count = 512`) inside `dw_mci_esp32p4_set_ios()` in `drivers/mmc/host/dw_mmc-espressif.c` (zero upstream edits to `dw_mmc.c`), reducing `Slab` from `16,320–16,512 kB → 4,096 kB`, `kmalloc-64k` from `196 → 3 (192K)`, and raising `MemAvailable` from `6,528–7,360 kB → 20,864–20,928 kB` (`mmcblk2` 4 MiB `dd`: `1.79s` = `2.23 MB/s`).
- [x] **[PASS | Apples-to-apples 64K vs 4K evaluation & 4K removal]** Deleted local `p4-4k-pages` branch and all 4K/diag build artifacts after confirming 64K was `2.6–3.7×` faster on `python3` and had more free RAM once `4db5a411137d` landed.

### Round 12 — Fix All P4 Regressions With Minimal Upstream Footprint (`c9d9c10c9c5b`..`c32d7e535148` / `4945c57`, live on `COM9` `#16 SMP`)
- [x] **[PASS | P4 `usbhs`]** Standard `dwc2_of_match_table[]` SoC params in `drivers/usb/dwc2/params.c` (`+43` lines): `hub 1-1:1.0: 4 ports detected`.
- [x] **[PASS | P4 `eth0`]** Size `stmmac` rings on `NETDEV_PRE_UP` inside `dwmac-espressif.c` (`ICPlus IP101G`).
- [x] **[PASS | P4 `ov5647` CSI]** Unmodified upstream `ov5647.c` `640×480` `SBGGR10` RAW10 (`50.3–51.3 fps`).
- [x] **[PASS | P4 DSI Touch, `/persist` JFFS2, `mmcblk2` SD]** `Goodix-TS 1-005d` (`ID 911, version: 1060`), `/persist` JFFS2, IDMAC DMA SD card.

### Round 11 — Zero Modified Upstream Drivers (`abbac8e8f536`, `992e658d4d8d` / `74f03a4`)
- [x] Restored all 27 modified upstream driver files + 3 driver headers to exact `v6.18` (`abbac8e8f536`); added standalone `esp32s31-clic-intc` & `s31_systimer` clockevent (`992e658d4d8d`).

### Round 10 Fixes & Live Hardware Verification (`#10 SMP` on `COM9`, `778581722745` / `6ebc142`)
- [x] AXI-GDMA AES DMA (`ECB` `6.96`, `CBC` `7.15`, `CTR` `7.18 MB/s`, 2.2–2.5× faster; NIST FIPS 197 + round-trips `PASS`).

### Round 9 Fixes & Live Hardware Verification (`#9 SMP` on `COM9`, `9ce353e3aadb` / `a74f822`)
- [x] Chunk SHA DMA at 63 blocks & enable P4 SHA DMA (`SHA-1 18.58`, `SHA-256 20.46`, `SHA-512 29.57 MB/s`, 2.9–3.9× faster).

### Rounds 1–8 Fixes & Hardware Verifications (`821c466`..`10eec1c7865f`, `1328718`)
- [x] S31 SoftMAC `BSS_CHANGED_TXPOWER` (`6.71/6.50 Mbps`, `0.96%` retries @ `14 dBm`), AP/STA beacons & HE, P4 spinlock & `.sbss` linker fixes, CORDIC futex mutex (`2.50 us/op`), radio sparse/W=1 fixes, BUG-1..5 & UP-1..8.
