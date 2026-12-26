#!/usr/bin/env bash
# Build the emulator inputs: ARM kernel, ARM preload shim, DirectFB software
# gfxdriver and ext4 rootfs image. Requires Docker (for the cross toolchain and
# kernel build) and a local/extracted cluster rootfs under drv/.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HERE="$ROOT/emulator"
BUILD="$ROOT/.emulator"
OUT="$BUILD/out"
CACHE="$BUILD/cache"
SRCROOT="$ROOT/drv/rootfs/1763745940/rootfs"
IMAGE="byd-cluster-emu-builder"
FORCE=0
for arg in "$@"; do
  case "$arg" in
    --force) FORCE=1 ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done
[ -d "$SRCROOT" ] || { echo "missing extracted rootfs: $SRCROOT" >&2; exit 1; }
mkdir -p "$BUILD" "$OUT" "$CACHE"

echo "[setup] builder image"
docker build -q -t "$IMAGE" -f "$HERE/build/Dockerfile" "$HERE/build" >/dev/null

echo "[setup] kernel (Linux 6.6, ARM virt)"
if [ "$FORCE" = 1 ] || [ ! -f "$OUT/zImage" ]; then
  if [ ! -f "$CACHE/linux-6.6.tar.xz" ]; then
    curl -L --fail --retry 3 -o "$CACHE/linux-6.6.tar.xz" \
      https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.6.tar.xz
  fi
  if [ "$FORCE" = 1 ] || [ ! -f "$BUILD/linux-6.6/Makefile" ]; then
    rm -rf "$BUILD/linux-6.6"
    mkdir -p "$BUILD/linux-6.6"
    tar -xJf "$CACHE/linux-6.6.tar.xz" -C "$BUILD/linux-6.6" --strip-components=1
  fi
  docker run --rm -v "$BUILD/linux-6.6:/linux" -v "$OUT:/out" \
    -v "$HERE/build/build-kernel.sh:/build-kernel.sh:ro" "$IMAGE" \
    bash /build-kernel.sh
fi

echo "[setup] DirectFB 1.7.4 headers (for the emulator software gfxdriver)"
if [ "$FORCE" = 1 ] || [ ! -d "$BUILD/directfb-src/include" ]; then
  if [ ! -f "$CACHE/directfb-1.7.4.tar.gz" ]; then
    curl -L --fail --retry 3 -o "$CACHE/directfb-1.7.4.tar.gz" \
      https://api.github.com/repos/deniskropp/DirectFB/tarball/refs/tags/DIRECTFB_1_7_4
  fi
  rm -rf "$BUILD/directfb-src"
  mkdir -p "$BUILD/directfb-src"
  tar -xzf "$CACHE/directfb-1.7.4.tar.gz" -C "$BUILD/directfb-src" --strip-components=1
fi

echo "[setup] ARM shim and DirectFB emugfx module"
docker run --rm -v "$HERE/guest:/src:ro" -v "$HERE/build/dfb-include:/dfbinc:ro" \
  -v "$BUILD/directfb-src:/dfb:ro" -v "$OUT:/out" "$IMAGE" bash -lc '
set -e
arm-linux-gnueabihf-gcc -shared -fPIC -O2 -Wall -Wextra -fno-stack-protector \
  -o /out/emu_hw.so /src/emu_hw.c
arm-linux-gnueabihf-gcc -shared -fPIC -O2 -Wall -Wextra -fno-stack-protector -D_GNU_SOURCE \
  -I/dfbinc -I/dfb/include -I/dfb/src -I/dfb/lib -I/dfb \
  -o /out/libdirectfb_emugfx.so /src/dfb_emugfx.c
ls -lh /out/emu_hw.so /out/libdirectfb_emugfx.so
'

echo "[setup] ext4 rootfs image with guest overlay"
rm -rf "$BUILD/rootfs"
cp -a "$SRCROOT" "$BUILD/rootfs"
find "$BUILD/rootfs" -name .DS_Store -delete
find "$BUILD/rootfs" -type f -exec chmod 755 {} +
find "$BUILD/rootfs" -type d -exec chmod 755 {} +
mkdir -p "$BUILD/rootfs/opt/byd-emu"
cp "$HERE/guest/guest-init.sh" "$BUILD/rootfs/opt/byd-emu/guest-init"
cp "$OUT/emu_hw.so" "$BUILD/rootfs/opt/byd-emu/emu_hw.so"
chmod 755 "$BUILD/rootfs/opt/byd-emu/guest-init" "$BUILD/rootfs/opt/byd-emu/emu_hw.so"
# No GAL hardware in QEMU: replace the gal DirectFB gfxdriver with our software one.
rm -f "$BUILD/rootfs/usr/lib/directfb-1.7-4/gfxdrivers/libdirectfb_gal.so" \
      "$BUILD/rootfs/usr/lib/directfb-1.7-4/gfxdrivers/libdirectfb_gal.la"
cp "$OUT/libdirectfb_emugfx.so" "$BUILD/rootfs/usr/lib/directfb-1.7-4/gfxdrivers/"
chmod 755 "$BUILD/rootfs/usr/lib/directfb-1.7-4/gfxdrivers/libdirectfb_emugfx.so"
rm -f "$BUILD/rootfs.ext4"
if command -v mke2fs >/dev/null 2>&1; then
  mke2fs -q -t ext4 -d "$BUILD/rootfs" -F -b 4096 -L rootfs "$BUILD/rootfs.ext4" 256M
else
  docker run --rm -v "$BUILD:/work" "$IMAGE" \
    mke2fs -q -t ext4 -d /work/rootfs -F -b 4096 -L rootfs /work/rootfs.ext4 256M
fi
echo "[setup] done: $OUT/zImage $BUILD/rootfs.ext4"
