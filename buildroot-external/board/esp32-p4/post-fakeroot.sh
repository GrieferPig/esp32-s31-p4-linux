#!/bin/sh
set -eu
target_dir="$1"
board_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

"$board_dir/../esp32-common/stage-persist.sh" "$target_dir" p4-persist

cramfs_out="$BINARIES_DIR/rootfs.cramfs"
if [ ! -x "$HOST_DIR/bin/mkcramfs" ]; then
	echo "ERROR: $HOST_DIR/bin/mkcramfs missing; build host-cramfs first" >&2
	exit 1
fi
"$HOST_DIR/bin/mkcramfs" -L -b 65536 "$target_dir" "$cramfs_out"
