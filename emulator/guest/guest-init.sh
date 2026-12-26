#!/bin/busybox sh
# PID 1 inside the QEMU guest. Mounts pseudo-filesystems, loads the same
# Qt4/DirectFB environment as /etc/profile on the cluster, and starts either a
# replacement launcher from the host share or the original /usr/bin/Launcher.

PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin
export PATH

mkdir -p /proc /sys /dev /tmp /var/run /media /mnt/host /data /dev/pts /dev/shm
mount -t proc proc /proc 2>/dev/null
mount -t sysfs sysfs /sys 2>/dev/null
mount -t devtmpfs devtmpfs /dev 2>/dev/null
mount -t devpts devpts /dev/pts 2>/dev/null
mount -t tmpfs tmpfs /tmp
mount -t tmpfs tmpfs /var
mount -t tmpfs tmpfs /dev/shm
chmod 1777 /tmp /dev/shm
mkdir -p /var/run /var/lib/lockdown /media /data
echo byd-cluster > /proc/sys/kernel/hostname
log() { echo "[emu] $*" > /dev/ttyAMA0; }
log "boot: kernel $(uname -r), $(cat /sys/class/graphics/fb0/virtual_size 2>/dev/null || echo no-fb)"

if ! mount -t 9p -o trans=virtio,version=9p2000.L,msize=262144 hostshare /mnt/host 2>/dev/null; then
    log "WARNING: host share mount failed"
fi

# Same Qt4/DirectFB environment as /etc/profile on the cluster.  pixelformat
# is RGB32 here because QEMU's virtio-gpu fbdev is XRGB8888 (no alpha).
export DIRECTFB_ROOT=/usr
export DFBARGS=module-dir=$DIRECTFB_ROOT/lib/directfb-1.7-4,pixelformat=RGB32
export DBUS_ROOT=/usr
export QTDIR=/usr/local/Qt4.7.4
export QT_PLUGIN_PATH=$QTDIR/plugins
export QWS_DISPLAY=directfb:boundingrectflip:mmWidth220:mmHeight120:0
export QT_QWS_FONTDIR=$QTDIR/lib/fonts
export TSLIB_TSEVENTTYPE=H3600
export LD_LIBRARY_PATH=$QTDIR/lib:$DBUS_ROOT/lib:$DIRECTFB_ROOT/lib
export GAL_CONFIG_FILE=/etc/gal_config
export LD_PRELOAD=/opt/byd-emu/emu_hw.so
rm -rf /tmp/qtembedded-0

[ -x /usr/bin/dbus-launch ] && eval $(/usr/bin/dbus-launch --auto-syntax 2>/dev/null)

if [ -x /mnt/host/launcher ]; then
    log "starting replacement launcher /mnt/host/launcher"
    cp /mnt/host/launcher /tmp/custom-launcher
    chmod +x /tmp/custom-launcher
    ARGS=""
    [ -f /mnt/host/launcher.args ] && ARGS=$(cat /mnt/host/launcher.args)
    /tmp/custom-launcher $ARGS > /dev/ttyAMA0 2>&1 &
else
    log "starting /usr/bin/Launcher"
    /usr/bin/Launcher > /dev/ttyAMA0 2>&1 &
fi
LPID=$!
wait $LPID
log "launcher exited rc=$?"
while :; do sleep 3600; done
