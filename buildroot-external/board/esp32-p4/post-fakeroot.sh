#!/bin/sh
set -eu
target_dir="$1"
board_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

"$board_dir/../esp32-common/stage-persist.sh" "$target_dir" p4-persist

if [ -f "$BINARIES_DIR/xipImage" ]; then
	mkdir -p "$target_dir/boot"
	cp "$BINARIES_DIR/xipImage" "$target_dir/boot/xipImage"
	chmod 01644 "$target_dir/boot/xipImage"
fi

cramfs_out="$BINARIES_DIR/rootfs-xip.cramfs"
if [ ! -x "$HOST_DIR/bin/mkcramfs" ]; then
	echo "ERROR: $HOST_DIR/bin/mkcramfs missing; build host-cramfs first" >&2
	exit 1
fi
"$HOST_DIR/bin/mkcramfs" -L -U -b 65536 "$target_dir" "$cramfs_out"
cramfs_size=$(wc -c < "$cramfs_out")
if [ "$cramfs_size" -gt 14925824 ]; then
	echo "ERROR: $cramfs_out ($cramfs_size bytes) exceeds 14925824-byte unified system slot" >&2
	exit 1
fi
