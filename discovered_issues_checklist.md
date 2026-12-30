# ESP32-S31 & ESP32-P4 Discovered Issues Checklist

**Updated:** 2026-12-30  
**Current Local Repo State (clean, unpushed):**
- `~/linux-esp32-s31`: `v6.18-esp32-s31-merge-ready` @ `c32d7e535148` (**only 1 modified upstream driver file** under `drivers/` vs `v6.18`: `drivers/usb/dwc2/params.c`, `+43` lines of standard `dwc2_of_match_table[]` SoC params!)
- `~/esp32-s31-linux-firmware`: `s31-merge-ready` @ `4945c57` (`linux-esp32-s31` pinned to `c32d7e535148`, `opensbi-esp32-s31` pinned to `909f54c`)
- `~/esp32-s31-linux`: `main` @ `1328718` (plus this untracked checklist)

**Hardware Status:**
- `COM9`: `Waveshare ESP32-P4-WIFI6-DEV-KIT` (`ESP32-P4` rev v1.3, 5" Raspberry Pi Touch Display 2, OV5647 CSI, MAC `e8:f6:0a:e0:f3:76`) — **Connected & live-verified with `#16 SMP`** (`c32d7e535148`); SPL, U-Boot, `/persist` preserved.
- `COM7`: `ESP32-S31-Function-CoreBoard-1` (`ESP32-S31NRV16`, MAC `30:ed:a0:f3:d4:ac`) — **Currently unplugged**; S31 `xipImage` (`7,004,108 B`) + DTBs built cleanly (`-j1`, 0 errors/warnings) and staged.
- `COM24`: `Waveshare ESP32-S31-Zero` (`ESP32-S31NRV32`, MAC `1c:29:04:d7:ee:dc`) — **Currently unplugged**; `xipImage` + `esp32s31-waveshare-zero.dtb` staged.

---

## 1. Open Gaps Requiring Upstream Driver Changes (By Architecture)

- [ ] **[HIGH | P4 | `dw_mmc` slot 1]** ESP32-C6 SDIO (`mmc1`) does not probe on the shared dual-slot controller because unmodified upstream `drivers/mmc/host/dw_mmc.c` only registers one `mmc_host` per platform device. Slot 0 (`mmcblk2`, SD card) works cleanly in IDMAC DMA mode.
- [ ] **[LOW | P4 | `esp32p4-mmu`]** `no DMA_MEMSET channel for async zero-page pool` — all 3 `axi_dma` channel pairs are claimed by `sha` (pair 0), `aes` (pair 1), and `cam` (pair 2); MMU falls back cleanly to CPU zero-page.
- [ ] **[LOW | P4 | memory budget]** On 30.4 MiB PSRAM with `PAGE_SIZE = 64 KiB` and `slub_max_order=0`, unreclaimable Slab uses `16 MiB` (`256 × 64 KiB`), leaving ~6.9 MiB free after `fb0` (`1.8 MiB`) and daemons. Running `python3` camera tests hits `-ENOMEM` (`order 4`), while lightweight C `cam_test` (`64 KiB`) captures reliably (`10/10` frames @ `50.3–51.3 fps`).

---

## 2. Open / Blocked Findings (Pre-Existing / Hardware)

- [ ] **[BLOCKED | SW | LOW] `hostapd` v2.11 / `wpa_supplicant` built without `SAE` (WPA3)** — `BR2_PACKAGE_*_WPA3` unconditionally selects `libopenssl`; S31 SquashFS only has `77,824 B` (`76 KiB`) free.
- [ ] **[BLOCKED | HW | LOW] `COM24` USB-Serial/JTAG drops characters on fast uploads** — pace serial writes or transfer binaries over Wi-Fi TCP.
- [ ] **[LOW | S31] `crypto@20508000` intentionally `status = "disabled"` in `esp32s31.dtsi:415`** (closed Wi-Fi stack owns AES island while associated).
- [ ] **[LOW | S31/P4] I2C at 100 kHz, PSRAM `memcpy` vs `memset`, SPI Flash MTD sequential read** (measured baselines documented).

---

## 3. Remaining Static Analysis & Untested Coverage

- [ ] **[PENDING | HW] Live boot verification of S31 (`COM7` / `COM24`) with `c32d7e535148`** — S31 boards are currently unplugged; `xipImage` + DTBs compiled cleanly (`-j1`, 0 errors/warnings) and are staged to verify `espressif,esp32s31-clic-intc`, standalone `s31_systimer` clockevent, and `dwc2_set_esp32s31_params()`.
- [ ] **[PRE-EXISTING | STYLE] `checkpatch.pl` branch warnings** — 0 errors, 147 minor pre-existing warnings; Round 5–12 commits have 0 code warnings and both P4 and S31 builds have 0 compiler/linker warnings.
- [ ] **[DEFERRED | SCOPE] Phase 4 (`arch/riscv/mm/` P4 MMU, `sched` hooks, radio `.inc` OSI shim)** — explicitly excluded by user scope.
- [ ] **[NOT TESTED] Full 120+-commit `-j1` incremental bisect build sweep** (skipped due to `-j1` wall-clock budget).
- [ ] **[BLOCKED | HW] S31 Analog/ETM/PARLIO/SPI/UART/SDMMC overlays, Ethernet/USB/display traffic; P4 SDIO Wi-Fi module, Ethernet cable (NO-CARRIER), LP ELF**.

---

## 4. Fixed, Root-Caused & Verified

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
