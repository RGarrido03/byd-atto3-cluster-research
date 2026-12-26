#!/bin/bash
# Runs inside the builder container with the Linux 6.6 tree at /linux.
set -euo pipefail
cd /linux

make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- allnoconfig >/dev/null
enable() { for sym in "$@"; do scripts/config --file .config --enable "$sym"; done; }
disable() { for sym in "$@"; do scripts/config --file .config --disable "$sym"; done; }

enable MMU
enable ARCH_MULTIPLATFORM ARCH_MULTI_V7 ARCH_VIRT
enable VFP VFPv3 NEON
enable BINFMT_ELF BINFMT_SCRIPT

enable DEVTMPFS DEVTMPFS_MOUNT TMPFS TMPFS_POSIX_ACL SHMEM
enable SYSVIPC POSIX_MQUEUE FUTEX EPOLL SIGNALFD TIMERFD EVENTFD INOTIFY_USER
# glibc 2.27 uses the time32 futex/clock syscalls (ARM __NR_futex = 240).
enable COMPAT_32BIT_TIME

enable PROC_FS SYSFS EXT4_FS EXT4_USE_FOR_EXT2
enable BLK_DEV BLK_DEV_LOOP
enable VIRTIO_MENU VIRTIO_MMIO VIRTIO_BLK VIRTIO_INPUT VIRTIO_CONSOLE
enable INPUT INPUT_EVDEV
enable DRM DRM_VIRTIO_GPU DRM_FBDEV_EMULATION FB
# fbcon is what triggers the initial DRM modeset/scanout for generic fbdev.
enable FRAMEBUFFER_CONSOLE FONT_SUPPORT FONTS FONT_8x16 VT VT_CONSOLE
enable SERIAL_AMBA_PL011 SERIAL_AMBA_PL011_CONSOLE TTY
enable NET UNIX NET_9P NET_9P_VIRTIO 9P_FS

disable PCI
disable LOGO

make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- olddefconfig >/dev/null
grep -q '^CONFIG_ARCH_VIRT=y' .config
grep -q '^CONFIG_DRM_VIRTIO_GPU=y' .config
grep -q '^CONFIG_FRAMEBUFFER_CONSOLE=y' .config
grep -q '^CONFIG_COMPAT_32BIT_TIME=y' .config
grep -q '^CONFIG_NET_9P_VIRTIO=y' .config

make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- -j"$(nproc)" zImage >/tmp/kbuild.log 2>&1 || {
  tail -80 /tmp/kbuild.log
  exit 1
}
mkdir -p /out
cp arch/arm/boot/zImage /out/zImage
cp .config /out/kernel.config
ls -lh /out/zImage
