# Released S31 firmware

The S31 defconfig pins the firmware archive URL and SHA-256. Buildroot
verifies the archive before extracting it. The package installs the
S31 SPL and U-Boot FIT into the image directory, and installs LP firmware
into the root filesystem.

The Linux extension imports the radio symbols before Kbuild. S31 image
assembly links the radio payload against that same build's kernel and
then assembles the NOR image with genimage.

## Testing an unreleased firmware revision

The default build uses the published archive. To test the matching review
firmware, build commit `f7e75150f5c89195fc71e2e6fc2007fba9b618c0` of
`esp32-s31-linux-firmware` with its pinned submodules. Use the resulting
trusted local `dist` directory, including `SHA256SUMS`, for the entire build.

```sh
make TARGET=esp32s31 JOBS=2 OUT_ROOT="$PWD/out-buildroot-s31-review" \
    S31_FIRMWARE_DIST="$PWD/../esp32-s31-linux-firmware/dist" image
```

Use a separate output directory for each firmware build. Linux imports
radio symbols during its patch step. The local checksum detects damage,
and the manifest identifies the producer and kernel revisions.
