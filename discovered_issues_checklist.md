# ESP32-S31 & ESP32-P4 Discovered Issues Checklist

**Updated:** 2026-12-30  
**Current Local Repo State (clean, unpushed):**
- `~/linux-esp32-s31`:
  - `p4-4k-pages` @ `8d5cf6218af6` (two-tier 4 KiB pages on 64 KiB MSPI0 clusters, live-verified on `COM9` `#2 SMP`)
  - `v6.18-esp32-s31-merge-ready` @ `c32d7e535148` (untouched; **only 1 modified upstream driver file** under `drivers/` vs `v6.18`: `drivers/usb/dwc2/params.c`, `+43` lines of standard `dwc2_of_match_table[]` SoC params!)
- `~/esp32-s31-linux-firmware`: `s31-merge-ready` @ `4945c57` (`linux-esp32-s31` pinned to `c32d7e535148`, `opensbi-esp32-s31` pinned to `909f54c`)
- `~/esp32-s31-linux`: `main` @ `c4f0b0e` (plus this checklist update)

**Hardware Status:**
- `COM9`: `Waveshare ESP32-P4-WIFI6-DEV-KIT` (`ESP32-P4` rev v1.3, 5" Raspberry Pi Touch Display 2, OV5647 CSI, MAC `e8:f6:0a:e0:f3:76`) — **Connected & live-verified with 4 KiB `#2 SMP`** (`8d5cf6218af6`); SPL, U-Boot, `/persist` preserved; 64 KiB rollback (`p4-fit-r9`, `c32d7e535148`) retained at `/var/tmp/s31-val/out/p4-fit-r9`.
- `COM7`: `ESP32-S31-Function-CoreBoard-1` (`ESP32-S31NRV16`, MAC `30:ed:a0:f3:d4:ac`) — **Currently unplugged**; S31 `xipImage` (`7,004,108 B`) + DTBs regression-built cleanly (`-j16`, 0 errors/warnings) against `8d5cf6218af6`.
- `COM24`: `Waveshare ESP32-S31-Zero` (`ESP32-S31NRV32`, MAC `1c:29:04:d7:ee:dc`) — **Currently unplugged**; `xipImage` + `esp32s31-waveshare-zero.dtb` staged.

---

## 1. Open Gaps Requiring Upstream / Bootloader / Driver Changes

- [ ] **[HIGH | P4 | `dw_mmc` slot 1]** ESP32-C6 SDIO (`mmc1`) does not probe on the shared dual-slot controller because unmodified upstream `drivers/mmc/host/dw_mmc.c` only registers one `mmc_host` per platform device. Slot 0 (`mmcblk2`, SD card) works cleanly in IDMAC DMA mode.
- [ ] **[MEDIUM | P4 | U-Boot SPL CramFS]** Unmodified SPL in flash (`0x2000`) validates `/boot/xipImage` in CramFS with a hardcoded 64 KiB block-pointer stride, whereas Linux `fs/cramfs/inode.c` uses `PAGE_SIZE` (`-b 4096`). Current 4 KiB test pack keeps rootfs at `-b 4096` and patches only `/boot/xipImage`'s block pointers + CramFS CRC32 (via `scratch/patch_xip_ptrs_4k.py`). Permanent fix: update SPL to read 4 KiB stride or store `xipImage` separately from the `-b 4096` CramFS block table.
- [ ] **[MEDIUM | P4 | `esp32p4-csi`]** Second and subsequent `cam_test` opens after boot fail with `espressif-csi 5009f000.csi: CSI lanes did not enter LP-11: 0x0` (`STREAMON: Operation timed out`) at `drivers/media/platform/espressif/esp32p4-csi.c:238`. First open after boot succeeds (`10/10` frames, `614,400 B` @ `49.9 fps`).
- [ ] **[LOW | P4 | 4K `cow_only=1` perf]** On fragmented 4 KiB `python3` workloads, Stage 3 cluster coarsening loops repeatedly and falls back near strict PMP refill counts, making `cow_only=1` slower than `cow_only=0` (`2 MiB` bytearray bench: `29.23s` real / `26.56s` sys / `40,663` coarsens vs `16.98s` real / `14.61s` sys). Add a fast-bail threshold before coarsening to avoid wasted `sys` time.
- [ ] **[LOW | P4 | 4K `sub4k` refill & direct-cluster rate]** Order-0 buddy allocations prevent `sub4k_direct_clusters` from triggering for anonymous buffers (`python3` 4 MiB hit `sub4k_shadow_peak=230`, drained cleanly back to `48` on exit), and strict PMP `cow_only=0` incurred `1,397,627` refills on the 2 MiB strided `python3` benchmark (`~1,626` cycles/refill).
- [ ] **[LOW | P4 | `esp32p4-mmu`]** `no DMA_MEMSET channel for async zero-page pool` — all 3 `axi_dma` channel pairs are claimed by `sha` (pair 0), `aes` (pair 1), and `cam` (pair 2); MMU falls back cleanly to CPU zero-page.

---

## 2. Open / Blocked Findings (Pre-Existing / Hardware)

- [ ] **[BLOCKED | SW | LOW] `hostapd` v2.11 / `wpa_supplicant` built without `SAE` (WPA3)** — `BR2_PACKAGE_*_WPA3` unconditionally selects `libopenssl`; S31 SquashFS only has `77,824 B` (`76 KiB`) free.
- [ ] **[BLOCKED | HW | LOW] `COM24` USB-Serial/JTAG drops characters on fast uploads** — pace serial writes or transfer binaries over Wi-Fi TCP.
- [ ] **[LOW | S31] `crypto@20508000` intentionally `status = "disabled"` in `esp32s31.dtsi:415`** (closed Wi-Fi stack owns AES island while associated).
- [ ] **[LOW | S31/P4] I2C at 100 kHz, PSRAM `memcpy` vs `memset`, SPI Flash MTD sequential read** (measured baselines documented).

---

## 3. Remaining Static Analysis & Untested Coverage

- [ ] **[PENDING | HW] Live boot verification of S31 (`COM7` / `COM24`) with `c32d7e535148` / `8d5cf6218af6`** — S31 boards are currently unplugged; `xipImage` (`7,004,108 B`) + DTBs built cleanly (`-j16`, 0 errors/warnings) and are staged to verify `espressif,esp32s31-clic-intc`, standalone `s31_systimer` clockevent, and `dwc2_set_esp32s31_params()`.
- [ ] **[PENDING | HW] `cow_only=1` `mprotect(PROT_READ)` semantics** — by design (matching 64 KiB `esp32p4_trusted_rwx.inc`), `PageAnonExclusive` skips write-guards under `cow_only=1` (so `test_4k_mmu` test 2 only faults under strict `cow_only=0`, while tests `1, 3, 4, 5, 6` pass in both modes).
- [ ] **[PRE-EXISTING | STYLE] `checkpatch.pl` branch warnings** — 0 errors, 147 minor pre-existing warnings; Round 5–12 commits have 0 code warnings and P4 4K / S31 builds have 0 compiler/linker warnings (P4 64K shows 2 pre-existing `-Wunused-function` warnings in `mm/shmem.c:3799` and `mm/page_alloc.c:5901`).
- [ ] **[DEFERRED | SCOPE] Phase 4 (`arch/riscv/mm/` P4 MMU, `sched` hooks, radio `.inc` OSI shim)** — explicitly excluded from the upstreaming refactor scope.
- [ ] **[NOT TESTED] Full 120+-commit incremental bisect build sweep** (skipped earlier under `-j1` wall-clock budget).
- [ ] **[BLOCKED | HW] S31 Analog/ETM/PARLIO/SPI/UART/SDMMC overlays, Ethernet/USB/display traffic; P4 SDIO Wi-Fi module, Ethernet cable (NO-CARRIER), LP ELF**.

---

## 4. Fixed, Root-Caused & Verified

### Round 13 — Two-Tier 4 KiB Pages Over 64 KiB MSPI0 Clusters (`p4-4k-pages` @ `8d5cf6218af6`, live on `COM9` `#2 SMP`)
- [x] **[PASS | P4 `CONFIG_PAGE_SIZE_4KB=y`]** Added `arch/riscv/mm/esp32p4_mmu_4k.inc`, `PGDIR_SHIFT=22`, `PTRS_PER_PGD=1024`, `THREAD_SIZE_ORDER=1` (fixes 4 KiB stack overflow after `Mountpoint-cache` when `THREAD_SIZE=SZ_8K`), and 64 KiB-only Kconfig scoping (`ESP32P4_SLUB_SUBPAGE`, `ARCH_DMA_POOL_4K_SUBPAGE`, `ARCH_COMPACT_PCP_LISTS`, `HIGHMEM`), with zero new upstream driver changes.
- [x] **[PASS | P4 RAM & `python3` budget (resolved 64 KiB Slab issue)]** Measured before (64 KiB `#16 SMP`) vs after (4 KiB `#2 SMP`) on `COM9`:
  - `MemTotal`: `31,168 kB` → **`31,264 kB`**
  - `MemFree`: `6,016 kB` → **`17,456 kB`** (**+11.4 MiB / 2.9×**; `MemAvailable: 17,264 kB`)
  - `Slab`: `16,512 kB` → **`3,968 kB`** (**-12.5 MiB**)
  - `AnonPages`: `2,496 kB` → **`200 kB`**; `Mapped`: `768 kB` → **`416 kB`**; `VmallocUsed`: `576 kB` → **`296 kB`**
  - `xipImage`: `7,573,484 B` → **`7,376,008 B`** (**-197,476 B**)
  - `python3 3.14.6` now runs and allocates a **4 MiB `bytearray`** cleanly (previously `-ENOMEM` on 64 KiB pages); `sub4k_shadow_peak=230` drained back to `48` on exit with `MemFree` rebounding to `18,140 kB`.
- [x] **[PASS | P4 4 KiB MMU semantics & stress]**
  - `test_4k_mmu` under `cow_only=0`: **6/6 PASS** (`20×` stress, `STRESS_COW0_FAIL=0`, `0.17s`/iter) — `pagesize=4096`, 4K `mprotect` fault, 4K middle-hole `munmap` fault, interleaved 4K `fork()` COW in one 64K cluster, `MAP_SHARED` shadow sync-back, cross-4K pipe `uaccess`.
  - `test_4k_mmu` under `cow_only=1`: tests `1, 3, 4, 5, 6` **PASS** (`20×` stress, `STRESS_COW1_3456_FAIL=0`).
  - Across `14,348` shadow allocs, `73,950` copy-ins, `28,268` sync-backs, and `4.66M` PMP refills: `cache_errors=0`, `mspi_hw_error=0`, `cpu_psram_bus_faults=0`, `withdraw_timeouts=0`, `sub4k_oom_retries=0`, `sub4k_sub_resv_hits=0`, zero `WARN`/`BUG`/`Oops`.
  - Peripherals on 4 KiB `#2 SMP`: `espressif-crypto`, `espressif-csi` first open (`10/10` frames @ `49.9 fps`), `mmcblk2: p1` read (`64×64 KiB`), `esp32p4-dsi-drm` `/dev/fb0` + `mmap(262,144 B)`, `Goodix-TS` (`ID 911, version: 1060`), `hub 1-1:1.0: 4 ports`, `eth0` (`ICPlus IP101G`) up/down, `/persist` JFFS2.
- [x] **[PASS | Regression builds (`-j16`)]** Against `8d5cf6218af6`: P4 4 KiB (`7,376,008 B`, 0 warnings), P4 64 KiB (`7,573,484 B`, exact size match, 0 errors, 2 pre-existing warnings), and S31 (`7,004,108 B`, exact size match, 0 warnings).

### Round 12 — Fix All P4 Regressions With Minimal Upstream Footprint (`c9d9c10c9c5b`..`c32d7e535148` / `4945c57`, live on `COM9` `#16 SMP`)
- [x] **[PASS | P4 `usbhs`] Standard `dwc2_of_match_table[]` SoC params (`c9d9c10c9c5b`)** — added `dwc2_set_esp32p4_params()`, `dwc2_set_esp32p4_fs_params()`, `dwc2_set_esp32s31_params()` to `drivers/usb/dwc2/params.c` (`+43` lines, exact upstream pattern). **Live on `COM9`:** `hub 1-1:1.0: 4 ports detected` (no `invalid fifo sizes`, no `-71`).
- [x] **[PASS | P4 `eth0`] Size `stmmac` rings on `NETDEV_PRE_UP` (`6133ac67e3b0`)** — `stmmac_open()` runs before `NETDEV_UP`, so setting `dma_rx_size = 16; dma_tx_size = 16;` on `NETDEV_PRE_UP` (and `tx_coal_frames[0] = 8` on `NETDEV_UP`) inside `dwmac-espressif.c` avoids the 512-entry default with **zero** `stmmac` core changes. **Live on `COM9`:** `ip link set eth0 up/down` clean, `ICPlus IP101G` detected.
- [x] **[PASS | P4 `ov5647` CSI] Match unmodified upstream `ov5647.c` `640×480` `SBGGR10` RAW10 (`137aea058be3`)** — fixed `ISP_CNTL.ISP_ISP_DATA_TYPE` (`[26:25] = 1`, `byte_endian_order = 0`), `ISP_FRAME_CFG.ISP_BAYER_MODE` (`[28:27] = 0`, `BG/GR`), and dropped premature `v4l2_ctrl_s_ctrl()` calls (zero `Runtime PM usage count underflow!`). **Live on `COM9`:** `10/10` non-zero frames (`614,400 B`) at **`50.3–51.3 fps`** (faster than previous `34.1 fps` `800×640`!).
- [x] **[PASS | P4 DSI Panel & Touch] Reuse upstream `"raspberrypi,dsi-7inch"` (`c32d7e535148`)** — **Live on `COM9`:** `/dev/dri/card0`, `/dev/fb0` (`720×1280 RGB565`), and unmodified `Goodix-TS 1-005d` (`ID 911, version: 1060`, `/dev/input/event1`).
- [x] **[PASS | P4 `/persist` JFFS2]** Mounted cleanly (`mtd:persist on /persist type jffs2 (rw,relatime)`) with unmodified `mtdpart.c` once `/persist` mountpoint existed in the CramFS rootfs (`P4 persist: configuration ready`, `Starting network: OK`).
- [x] **[PASS | P4 `mmcblk2` SD Card]** Unmodified `dw_mmc.c` + 64 KiB `sdmmc_dma` pool enumerates `mmcblk2: p1` in IDMAC DMA mode, reads cleanly (`dd` 32–64×64 KiB), and boots cleanly in 12 s with no RCU stall.

### Round 11 — Zero Modified Upstream Drivers (`abbac8e8f536`, `992e658d4d8d` / `74f03a4`)
- [x] Restored all 27 modified upstream driver files + 3 driver headers to exact `v6.18` (`abbac8e8f536`); added standalone `esp32s31-clic-intc` & `s31_systimer` clockevent (`992e658d4d8d`).

### Round 10 Fixes & Live Hardware Verification (`#10 SMP` on `COM9`, `778581722745` / `6ebc142`)
- [x] AXI-GDMA AES DMA (`ECB` `6.96`, `CBC` `7.15`, `CTR` `7.18 MB/s`, 2.2–2.5× faster; NIST FIPS 197 + round-trips `PASS`).

### Round 9 Fixes & Live Hardware Verification (`#9 SMP` on `COM9`, `9ce353e3aadb` / `a74f822`)
- [x] Chunk SHA DMA at 63 blocks & enable P4 SHA DMA (`SHA-1 18.58`, `SHA-256 20.46`, `SHA-512 29.57 MB/s`, 2.9–3.9× faster).

### Rounds 1–8 Fixes & Hardware Verifications (`821c466`..`10eec1c7865f`, `1328718`)
- [x] S31 SoftMAC `BSS_CHANGED_TXPOWER` (`6.71/6.50 Mbps`, `0.96%` retries @ `14 dBm`), AP/STA beacons & HE, P4 spinlock & `.sbss` linker fixes, CORDIC futex mutex (`2.50 us/op`), radio sparse/W=1 fixes, BUG-1..5 & UP-1..8.
