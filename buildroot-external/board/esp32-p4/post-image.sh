#!/bin/sh
set -eu

images="$1"
board_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

for board in generic waveshare-wifi6-dev-kit waveshare-pico function-ev-board; do
	out="$images/fit/$board"
	case "$board" in
	generic)
		spl="$images/spl-p4-usb.bin"
		uboot="$images/uboot-p4-usb.bin"
		;;
	*)
		spl="$images/spl-p4-uart.bin"
		uboot="$images/uboot-p4-uart.bin"
		;;
	esac
	python3 "$board_dir/pack-fit.py" --mkimage "$HOST_DIR/bin/mkimage" \
		--rootfs "$images/rootfs-xip.cramfs" \
		"$spl" "$uboot" \
		"$images/xipImage" "$images/esp32p4-$board.dtb" "$out"
	mv "$out/p4_full_flash.bin" "$images/p4-${board}_full_flash.bin"
done
