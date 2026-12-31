# ESP32-S31 & ESP32-P4 Discovered Issues Checklist

**Updated:** 2026-12-30  
**Current Local Repo State (clean, unpushed):**
- `~/linux-esp32-s31`: `v6.18-esp32-s31-merge-ready` @ `4db5a411137d` (`mmc: dw_mmc-espressif: cap ESP32-P4 max_segs to 64`, fixing the 12.25 MiB `kmalloc-64k` regression; experimental `p4-4k-pages` branch removed totally)
  - Modified upstream `.c` driver files under `drivers/` vs `v6.18`: **1** (`drivers/usb/dwc2/params.c`, `+43` lines). Patch backup for unrelated `raspberrypi,dsi-5inch` (`07aff3e43a7f`, `panel-ilitek-ili9881c.c`) saved at `scratch/0001-drm-panel-ili9881c-restore-raspberrypi-dsi-5inch-mat.patch`.
- `~/esp32-s31-linux-firmware`: `s31-merge-ready` @ `4945c57` (`linux-esp32-s31` pinned to `c32d7e535148`, `opensbi-esp32-s31` pinned to `909f54c`)
- `~/esp32-s31-linux`: `main` (checklist updated below)

**Hardware Status:**
- `COM9`: `Waveshare ESP32-P4-WIFI6-DEV-KIT` (`ESP32-P4` rev v1.3, 5" Raspberry Pi Touch Display 2, OV5647 CSI, MAC `e8:f6:0a:e0:f3:76`) — **Connected & live-verified with 64 KiB `#20 SMP`** (`4db5a411137d`, `p4-fit-r9-fixed`: `Slab: 4,096 kB`, `MemFree: 20,352–20,416 kB`, `MemAvailable: 20,864–20,928 kB`, `kmalloc-64k: 3 (192K)`, `mmcblk2`: 64 seg / 256 KB, 4 MiB `dd`: `1.79s`); SPL, U-Boot, `/persist` preserved.
- `COM7`: `ESP32-S31-Function-CoreBoard-1` (`ESP32-S31NRV16`, MAC `30:ed:a0:f3:d4:ac`) — **Currently unplugged**; S31 `xipImage` (`7,004,108 B`) + DTBs staged.
- `COM24`: `Waveshare ESP32-S31-Zero` (`ESP32-S31NRV32`, MAC `1c:29:04:d7:ee:dc`) — **Currently unplugged**; `xipImage` + `esp32s31-waveshare-zero.dtb` staged.

---

## 1. Open Gaps Requiring Upstream / Bootloader / Driver Changes

- [ ] **[HIGH | P4 | `dw_mmc` slot 1]** ESP32-C6 SDIO (`mmc1`) does not probe on the shared dual-slot controller because unmodified upstream `drivers/mmc/host/dw_mmc.c` only registers one `mmc_host` per platform device. Slot 0 (`mmcblk2`, SD card) works cleanly in IDMAC DMA mode (`max_segments=64`, `2.23 MB/s`).
- [ ] **[MEDIUM | P4 | `esp32p4-csi`]** Second and subsequent `cam_test` opens after boot fail with `espressif-csi 5009f000.csi: CSI lanes did not enter LP-11: 0x0` (`STREAMON: Operation timed out`) at `drivers/media/platform/espressif/esp32p4-csi.c:238`.
- [ ] **[MEDIUM | P4 | `raspberrypi,dsi-5inch` panel match]** `v6.18-esp32-s31-merge-ready` uses upstream `"raspberrypi,dsi-7inch"` (`c32d7e535148`); the Pi OS `"raspberrypi,dsi-5inch"` entry (`07aff3e43a7f`, previously on `p4-4k-pages`) is backed up as a patch in `scratch/` and not currently applied on `v6.18-esp32-s31-merge-ready`.
- [ ] **[LOW | P4 | `esp32p4-mmu`]** `no DMA_MEMSET channel for async zero-page pool` — all 3 `axi_dma` channel pairs are claimed by `sha` (pair 0), `aes` (pair 1), and `cam` (pair 2); MMU falls back cleanly to CPU zero-page.
- [ ] **[LOW | P4 | `p4_pmac_verify_gap()`]** Skips populating `p4_pmac_gap_verified[]` when `CONFIG_HOTPLUG_CPU=y`.

---

## 2. Open / Blocked Findings (Pre-Existing / Hardware)

- [ ] **[BLOCKED | SW | LOW] `hostapd` v2.11 / `wpa_supplicant` built without `SAE` (WPA3)** — `BR2_PACKAGE_*_WPA3` unconditionally selects `libopenssl`; S31 SquashFS only has `77,824 B` (`76 KiB`) free.
- [ ] **[BLOCKED | HW | LOW] `COM24` USB-Serial/JTAG drops characters on fast uploads** — pace serial writes or transfer binaries over Wi-Fi TCP.
- [ ] **[LOW | S31] `crypto@20508000` intentionally `status = "disabled"` in `esp32s31.dtsi:415`** (closed Wi-Fi stack owns AES island while associated).
- [ ] **[LOW | S31/P4] I2C at 100 kHz, PSRAM `memcpy` vs `memset`, SPI Flash MTD sequential read** (measured baselines documented).

---

## 3. Remaining Static Analysis & Untested Coverage

- [ ] **[PENDING | HW] Live boot verification of S31 (`COM7` / `COM24`) with `4db5a411137d`** — S31 boards are currently unplugged.
- [ ] **[PRE-EXISTING | STYLE] `checkpatch.pl` branch warnings** — 0 errors, 147 minor pre-existing warnings; `4db5a411137d` has 0 errors / 0 warnings and `W=1` clean on `dw_mmc-espressif.o`. P4 64K shows 2 pre-existing `-Wunused-function` warnings (`mm/shmem.c:3799`, `mm/page_alloc.c:5901`).
- [ ] **[DEFERRED | SCOPE] Phase 4 (`arch/riscv/mm/` P4 MMU, `sched` hooks, radio `.inc` OSI shim)** — explicitly excluded from the upstreaming refactor scope.
- [ ] **[NOT TESTED] Full 120+-commit incremental bisect build sweep** (skipped earlier under `-j1` wall-clock budget).
- [ ] **[BLOCKED | HW] S31 Analog/ETM/PARLIO/SPI/UART/SDMMC overlays, Ethernet/USB/display traffic; P4 SDIO Wi-Fi module, Ethernet cable (NO-CARRIER), LP ELF**.

---

## 4. Fixed, Root-Caused & Verified

### Round 15 — Fix 12.25 MiB `kmalloc-64k` Regression & Remove 4 KiB Implementation (`v6.18-esp32-s31-merge-ready` @ `4db5a411137d`, live on `COM9` `#20 SMP`)
- [x] **[PASS | Root cause of 12.25 MiB `Slab` regression fixed]** After `abbac8e8f536` restored upstream `drivers/mmc/host/dw_mmc.c`, `#define DESC_RING_BUF_SZ PAGE_SIZE` grew `host->ring_size` to `4,096` descriptors on 64 KiB-page P4, setting `mmc->max_segs = 4,096`. `mmc_mq_init_request()` then allocated `64 KiB` scatterlists per blk-mq request (`193 × 64 KiB = 12,352 KiB` in `kmalloc-64k`). Capping `mmc->max_segs = 64` (`max_req_size = 256 KiB`, `max_blk_count = 512`) inside `dw_mci_esp32p4_set_ios()` in `drivers/mmc/host/dw_mmc-espressif.c` (zero upstream edits) reduced `Slab` from `16,320–16,512 kB` → **`4,096 kB`**, `kmalloc-64k` from `196` → **`3 (192K)`**, and raised `MemAvailable` from `6,528–7,360 kB` → **`20,864–20,928 kB`** (`mmcblk2` 4 MiB `dd`: `1.79s` = `2.23 MB/s`). `checkpatch.pl` 0 errors / 0 warnings; `W=1` clean.
- [x] **[PASS | Apples-to-apples 64K vs 4K evaluation & 4K removal]** Measured `64K #16` vs `4K #15` on `COM9`: `python3` startup was `2.6–3.7×` faster on 64K (`1.75–2.30s` vs `5.51–7.81s`), `25× /bin/true` was `1.7×` faster (`0.71–0.72s` vs `1.21–1.24s`), steady-state loop/IO tied (`0.303s`, `1.02–1.04×`), and with `4db5a411137d` fixed 64K also had more idle free RAM (`20.9 MiB` vs `17.3–18.9 MiB` due to 4K's `2.5–4.6 MiB` `sub4k_shadow_live` buffers). Deleted local `p4-4k-pages` branch and all 4K/diag build artifacts (backed up unrelated `07aff3e43a7f` patch to `scratch/`).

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
