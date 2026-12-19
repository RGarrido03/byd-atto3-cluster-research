#!/bin/bash
# Rebuild the driver-display UBI rootfs with an overlay directory, using
# mtd-utils + ubi_reader inside a Linux container (macOS cannot run them).
#
# Usage: tools/rebuild_ubi.sh <rootfs.img> <overlay-dir> <out.img>
#   <overlay-dir> mirrors the rootfs layout, e.g.
#     overlay/usr/share/Launcher/Style1/WVGA/common/bg.rcc
#
# The result has the same size/layout as the original (650 PEB):
#   - UBIFS is built with the original geometry (128 KiB PEB, 2 KiB page,
#     126976-byte LEB, 648 LEB volume)
#   - it is padded to the full volume and ubinized with VID offset 2048
set -euo pipefail

SRC=$(cd "$(dirname "${1:?usage: rebuild_ubi.sh <rootfs.img> <overlay-dir> <out.img>}")" && pwd)/$(basename "$1")
OVERLAY=$(cd "${2:?overlay dir required}" && pwd)
OUT=$(cd "$(dirname "${3:?output image required}")" && pwd)/$(basename "$3")
PROJECT=$(cd "$(dirname "$0")/.." && pwd)

case "$SRC$OVERLAY$OUT" in
  "$PROJECT"/*) ;;
  *) echo "paths must live inside $PROJECT (mounted into the container)" >&2; exit 1 ;;
esac

docker run --rm \
  -v "$PROJECT:/work" \
  -e SRC="${SRC#$PROJECT/}" -e OVERLAY="${OVERLAY#$PROJECT/}" -e OUT="${OUT#$PROJECT/}" \
  debian:bookworm bash -c '
set -e
apt-get update -qq >/dev/null 2>&1
apt-get install -y -qq mtd-utils python3 python3-pip >/dev/null 2>&1
python3 -c "import ubireader" 2>/dev/null || pip install --quiet --break-system-packages ubi_reader
rm -rf /tmp/root && mkdir -p /tmp/root
ubireader_extract_files -k "/work/$SRC" -o /tmp/root >/dev/null
R=$(echo /tmp/root/*/rootfs)
cp -a "/work/$OVERLAY/." "$R"/
mkfs.ubifs -r "$R" -m 2048 -e 126976 -c 648 -x zlib -o /tmp/rootfs.ubifs
SZ=$(stat -c %s /tmp/rootfs.ubifs); FULL=$((648*126976))
[ "$SZ" -le "$FULL" ]
python3 - "$SZ" "$FULL" <<PY
import sys
sz, full = int(sys.argv[1]), int(sys.argv[2])
open("/tmp/rootfs.ubifs","ab").write(b"\xff"*(full-sz))
PY
printf "[rootfs]\nmode=ubi\nimage=/tmp/rootfs.ubifs\nvol_id=0\nvol_type=dynamic\nvol_name=rootfs\nvol_size=82280448\n" > /tmp/ubinize.cfg
ubinize -o "/work/$OUT" -p 131072 -m 2048 -s 2048 /tmp/ubinize.cfg
stat -c "%n %s bytes" "/work/$OUT"
'
