# ESP32-S31 & ESP32-P4 Discovered Issues Checklist

**Updated:** 2026-12-30  
**Current Local Repo State (clean, unpushed):**
- `~/linux-esp32-s31`:
  - `p4-4k-pages` @ `b1cf8da2bde9` (two-tier 4 KiB pages on 64 KiB MSPI0 clusters + `raspberrypi,dsi-5inch` restore + 4 KiB MMU throughput & `cow_only=1` optimizations, live-verified on `COM9` `#15 SMP`)
  - `v6.18-esp32-s31-merge-ready` @ `c32d7e535148` (untouched)
  - Modified upstream `.c` driver files under `drivers/` vs `v6.18`: **2** (`drivers/usb/dwc2/params.c`, `+43` lines; `drivers/gpu/drm/panel/panel-ilitek-ili9881c.c`, `+275` lines restored for `"raspberrypi,dsi-5inch"` matching Pi OS)
- `~/esp32-s31-linux-firmware`: `s31-merge-ready` @ `4945c57` (`linux-esp32-s31` pinned to `c32d7e535148`, `opensbi-esp32-s31` pinned to `909f54c`)
- `~/esp32-s31-linux`: `main` (checklist updated below)

**Hardware Status:**
- `COM9`: `Waveshare ESP32-P4-WIFI6-DEV-KIT` (`ESP32-P4` rev v1.3, 5" Raspberry Pi Touch Display 2, OV5647 CSI, MAC `e8:f6:0a:e0:f3:76`) — **Connected & live-verified with 4 KiB `#15 SMP`** (`b1cf8da2bde9`); SPL, U-Boot, `/persist` preserved; 64 KiB rollback (`p4-fit-r9`, `c32d7e535148`) retained at `/var/tmp/s31-val/out/p4-fit-r9`.
- `COM7`: `ESP32-S31-Function-CoreBoard-1` (`ESP32-S31NRV16`, MAC `30:ed:a0:f3:d4:ac`) — **Currently unplugged**; S31 `xipImage` (`7,004,108 B`) + DTBs regression-built cleanly (`-j16`, 0 errors/warnings) against `b1cf8da2bde9`.
- `COM24`: `Waveshare ESP32-S31-Zero` (`ESP32-S31NRV32`, MAC `1c:29:04:d7:ee:dc`) — **Currently unplugged**; `xipImage` + `esp32s31-waveshare-zero.dtb` staged.

---

## 1. Open Gaps Requiring Upstream / Bootloader / Driver Changes

- [ ] **[HIGH | P4 | `dw_mmc` slot 1]** ESP32-C6 SDIO (`mmc1`) does not probe on the shared dual-slot controller because unmodified upstream `drivers/mmc/host/dw_mmc.c` only registers one `mmc_host` per platform device. Slot 0 (`mmcblk2`, SD card) works cleanly in IDMAC DMA mode.
- [ ] **[MEDIUM | P4 | U-Boot SPL CramFS]** Unmodified SPL in flash (`0x2000`) validates `/boot/xipImage` in CramFS with a hardcoded 64 KiB block-pointer stride, whereas Linux `fs/cramfs/inode.c` uses `PAGE_SIZE` (`-b 4096`). Current 4 KiB test pack keeps rootfs at `-b 4096` and patches only `/boot/xipImage`'s block pointers + CramFS CRC32 (via `scratch/patch_xip_ptrs_4k.py`). Permanent fix: update SPL to read 4 KiB stride or store `xipImage` separately from the `-b 4096` CramFS block table.
- [ ] **[MEDIUM | P4 | `esp32p4-csi`]** Second and subsequent `cam_test` opens after boot fail with `espressif-csi 5009f000.csi: CSI lanes did not enter LP-11: 0x0` (`STREAMON: Operation timed out`) at `drivers/media/platform/espressif/esp32p4-csi.c:238`. First open after boot succeeds (`10/10` frames, `614,400 B` @ `50.8 fps` on `#15 SMP`).
- [ ] **[LOW | P4 | 4K `cow_only=1` large-process guard budget]** Shells and small binaries (`nr:4..9`, `ng:4..7`) run at 100% `trusted_wide=2` with 0 fallbacks, but `python3` (`nr:21..23`, `vcls:82`) still exceeds the 10 PMP + 15 PMAC = 25 guard ceiling (`ng:22` after `max_coarsen=2`), leaving `cow_only=1` ~1.1–1.4s slower than `cow_only=0` (`PY2M`: `7.59s–7.80s` vs `6.39s`; `SMALL`: `6.81s–6.94s` vs `5.70s–5.87s`). A future hot-window sub-span umbrella could keep `libpython3.14.so` under `trusted_wide=2` without exceeding 25 guards.
- [ ] **[LOW | P4 | 4K `sub4k_direct_clusters=0`]** Order-0 buddy allocations prevent `sub4k_direct_clusters` from triggering for anonymous buffers (`python3` 4 MiB hit `sub4k_shadow_peak=201`, drained cleanly to `39–44` on exit).
- [ ] **[LOW | P4 | `esp32p4-mmu`]** `no DMA_MEMSET channel for async zero-page pool` — all 3 `axi_dma` channel pairs are claimed by `sha` (pair 0), `aes` (pair 1), and `cam` (pair 2); MMU falls back cleanly to CPU zero-page.
- [ ] **[LOW | P4 | `p4_pmac_verify_gap()`]** Skips populating `p4_pmac_gap_verified[]` when `CONFIG_HOTPLUG_CPU=y` (4K `cow_only=0` now uses `state->pmac_trusted_slots[0..pmac_trusted_nr-1]` directly, matching `cow_only=1`).

---

## 2. Open / Blocked Findings (Pre-Existing / Hardware)

- [ ] **[BLOCKED | SW | LOW] `hostapd` v2.11 / `wpa_supplicant` built without `SAE` (WPA3)** — `BR2_PACKAGE_*_WPA3` unconditionally selects `libopenssl`; S31 SquashFS only has `77,824 B` (`76 KiB`) free.
- [ ] **[BLOCKED | HW | LOW] `COM24` USB-Serial/JTAG drops characters on fast uploads** — pace serial writes or transfer binaries over Wi-Fi TCP.
- [ ] **[LOW | S31] `crypto@20508000` intentionally `status = "disabled"` in `esp32s31.dtsi:415`** (closed Wi-Fi stack owns AES island while associated).
- [ ] **[LOW | S31/P4] I2C at 100 kHz, PSRAM `memcpy` vs `memset`, SPI Flash MTD sequential read** (measured baselines documented).

---

## 3. Remaining Static Analysis & Untested Coverage

- [ ] **[PENDING | HW] Live boot verification of S31 (`COM7` / `COM24`) with `c32d7e535148` / `b1cf8da2bde9`** — S31 boards are currently unplugged; `xipImage` (`7,004,108 B`) + DTBs built cleanly (`-j16`, 0 errors/warnings) and are staged to verify `espressif,esp32s31-clic-intc`, standalone `s31_systimer` clockevent, and `dwc2_set_esp32s31_params()`.
- [ ] **[PENDING | HW] `cow_only=1` `mprotect(PROT_READ)` semantics** — by design (matching 64 KiB `esp32p4_trusted_rwx.inc`), `PageAnonExclusive` skips write-guards under `cow_only=1` (so `test_4k_mmu` test 2 only faults under strict `cow_only=0`, while tests `1, 3, 4, 5, 6` pass in both modes).
- [ ] **[PRE-EXISTING | STYLE] `checkpatch.pl` branch warnings** — 0 errors, 147 minor pre-existing warnings; Round 5–14 commits have 0 code warnings and P4 4K / S31 builds have 0 compiler/linker warnings (P4 64K shows 2 pre-existing `-Wunused-function` warnings in `mm/shmem.c:3799` and `mm/page_alloc.c:5901`).
- [ ] **[DEFERRED | SCOPE] Phase 4 (`arch/riscv/mm/` P4 MMU, `sched` hooks, radio `.inc` OSI shim)** — explicitly excluded from the upstreaming refactor scope.
- [ ] **[NOT TESTED] Full 120+-commit incremental bisect build sweep** (skipped earlier under `-j1` wall-clock budget).
- [ ] **[BLOCKED | HW] S31 Analog/ETM/PARLIO/SPI/UART/SDMMC overlays, Ethernet/USB/display traffic; P4 SDIO Wi-Fi module, Ethernet cable (NO-CARRIER), LP ELF**.

---

## 4. Fixed, Root-Caused & Verified

### Round 14 — 4 KiB MMU Throughput & `cow_only=1` Optimizations (`p4-4k-pages` @ `b1cf8da2bde9`, live on `COM9` `#15 SMP`)
- [x] **[PASS | Root cause of 4K slowdown identified & fixed]** Demand-paged 4 KiB holes inside `r-xp`/`r--p` shared libraries (`54` hole runs in `libpython3.14.so`, `15` in `libc.so`, `99` total inside VMAs) shattered ESP32-P4's 16 NAPOT PMP entries. Adding 64 KiB cluster-aligned fault-around for immutable private read-only regular file-backed VMAs (clamped to VMA & `i_size`, skipped when `<2 MiB` free) sped up the post-startup Python loop alone by **44.2×** (`13.44s` / `1.27M` refills → **`0.304s` / `7.8k` refills**).
- [x] **[PASS | VA packing, `uniform_perms`, `PMAC DENY` gap bridging, `PC`/`SP`-refreshed `cost_age`, dynamic-above-guards `cow_only=1`, KVM shadow fix]**
  - Sub-cluster private anon RW `mmap()` packing cut `python3` `MAPS_LINES` from `~80` → **`29–30`** and `sub4k_shadow_peak` from `231` → **`172–201`** (drains to `39–44` on exit).
  - Cluster-granularity `PMAC DENY` gap bridging in `cow_only=0` (`max_chunks=6`, `P4_MMU_SLOT_SHIFT` fix in `p4_pmac_gap_release_unused()`, removed self-invalidating `p4_hw_gen_bump_all()`) + `PC`/`SP` recency refresh in `cost_age` and `exec_lru` cut `pmac_gap_installs` from `36,178` → `550–989` on `SMALL`. Warm `#14 SMP` sweep: `cost_age` (`PC`/`SP`) beat `exec_lru` 4-for-4 (`6.23s/7.98s/6.11s/6.95s` vs `6.52s/8.41s/6.35s/7.42s`).
  - Dynamic-above-guards `cow_only=1` layout (`pmp[0..dyn_nr-1]` above guards and TOR umbrella), `p4_4k_coarsened_bm` exclusion from `PMAC`, per-NAPOT-chunk `PMAC` safety, `max_coarsen=2`, negative cache, failure-only `sub4k_t_fail` telemetry, and `p4_4k_enqueue_page_free_locked(pg, false)` KVM shadow fix (`trusted_uncertified_std_refill=0`).
- [x] **[PASS | Measured `#3 SMP` baseline vs final `#15 SMP` on `COM9`]**

  | Metric | `#3 SMP` (`07aff3e43a7f`) | `#6 SMP` (VA pack + `cost_age` + dyn-above-guards) | `#9 SMP` (+RO/RX fault-around) | **`#15 SMP` (`b1cf8da2bde9`, warm)** | Speedup vs `#3 SMP` |
  |---|---|---|---|---|---|
  | Boot `pmp_refills` | `18,069` | `14,051` | `1,240` | **`1,576`** (`pmp_evictions=25`) | **-91.3%** |
  | `PY2M cow_only=0` | `22.68s` (`1.80M`) | `21.70s` (`1.69M`) | `10.70s` (`530k`) | **`6.39s`** (`276k`) *(cold: `11.57s`)* | **3.55× (-84.7% ref)** |
  | `PY2M cow_only=1` | `27.82s` (`1.44M`) | `20.51s` (`1.16M`) | `10.56s` (`480k`) | **`7.59s–7.80s`** (`251k`) | **3.67× (-82.6% ref)** |
  | `SMALL cow_only=0` | `28.19s` (`2.56M`) | `23.19s` (`2.01M`) | `7.56s` (`478k`) | **`5.70s–5.87s`** (`246k`) | **4.95× (-90.4% ref)** |
  | `SMALL cow_only=1` | `33.91s` (`2.65M`) | `26.48s` (`2.1M`) | `9.36s` (`480k`) | **`6.81s–6.94s`** (`250k`) | **4.98× (-90.6% ref)** |
  | `sub4k_shadow_peak` | `231` | `183–195` | `192` | **`172–201`** (drain `39–44`) | **-30..-59 shadows** |
  | `MAPS_LINES` | `~80` | `30` | `29` | **`29–30`** | **-62%** |

- [x] **[PASS | Final stress, RAM & peripheral checks on `#15 SMP`]**
  - `python3 3.14.6` `4 MiB bytearray`: **PASS** (`4194304`).
  - `test_4k_mmu`: `cow_only=0` **6/6 PASS** (`20×`, `STRESS_COW0_FAIL=0`, `0.20s`/iter); `cow_only=1` tests `1,3,4,5,6` **PASS** (`20×`, `STRESS_COW1_3456_FAIL=0`).
  - `MemFree: 14,688–15,572 kB`, `MemAvailable: 18,436–18,948 kB`, `Slab: 4,016 kB`.
  - `fb0` read, `mmcblk2` SD read (`64×64 KiB`), `cam_test` (`10/10`, `614,400 B` @ **`50.8 fps`**): **ALL PASS**.
  - Zero errors/warnings: `trusted_uncertified_std_refill=0`, `cache_errors=0`, `mspi_hw_error=0`, `cpu_psram_bus_faults=0`, `withdraw_timeouts=0`, `sub4k_oom_retries=0`, `sub4k_sub_resv_hits=0`, clean `dmesg`.
- [x] **[PASS | Regression builds (`-j16`) against `b1cf8da2bde9`]** P4 4 KiB (`7,385,028 B`, 0 warnings), P4 64 KiB (`7,581,676 B`, 0 errors, 2 pre-existing `-Wunused-function` warnings), S31 (`7,004,108 B` exact match, 0 errors/warnings).

### Round 13b — Restore `raspberrypi,dsi-5inch` Matching Pi OS (`p4-4k-pages` @ `07aff3e43a7f`, live on `COM9` `#3 SMP`–`#15 SMP`)
- [x] **[PASS | P4 5" Touch Display 2]** Reusing `"raspberrypi,dsi-7inch"` (`c32d7e535148`) produced garbled fbcon; restoring `"raspberrypi,dsi-5inch"` in `panel-ilitek-ili9881c.c` (from `abbac8e8f536`) and `esp32p4-waveshare-wifi6-dev-kit.dts` (`80 MHz`, `RGB565`, `htotal=940 vtotal=1482`) made fbcon crisp and readable; temporary faint vertical lines from prior `dsi-7inch` DC-bias retention cleared after settling. Brings modified upstream `.c` drivers under `drivers/` vs `v6.18` to **2** (`dwc2/params.c`, `panel-ilitek-ili9881c.c`).

### Round 13 — Two-Tier 4 KiB Pages Over 64 KiB MSPI0 Clusters (`p4-4k-pages` @ `8d5cf6218af6`, live on `COM9` `#2 SMP`)
- [x] **[PASS | P4 `CONFIG_PAGE_SIZE_4KB=y`]** Added `arch/riscv/mm/esp32p4_mmu_4k.inc`, `PGDIR_SHIFT=22`, `PTRS_PER_PGD=1024`, `THREAD_SIZE_ORDER=1`, and 64 KiB-only Kconfig scoping (`ESP32P4_SLUB_SUBPAGE`, `ARCH_DMA_POOL_4K_SUBPAGE`, `ARCH_COMPACT_PCP_LISTS`, `HIGHMEM`).
- [x] **[PASS | P4 RAM budget]** `MemFree`: `6,016 kB` → `17,456 kB` (+11.4 MiB); `Slab`: `16,512 kB` → `3,968 kB` (-12.5 MiB); `xipImage`: `7,573,484 B` → `7,376,008 B`; `python3 3.14.6` runs cleanly and allocates 4 MiB `bytearray`.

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
