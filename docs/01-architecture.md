# Architecture

## TL;DR

The 5" driver display is **not** driven by the head unit's Qt app. It is its own
embedded Linux computer (ARK1680 SoC, Qt 4.7.4 Widgets, DirectFB) that renders
the cluster and talks to its own MCU over I2C. The MCU is the car-network
gateway (CAN); the Qt app only consumes the frames the MCU gives it.

The main unit additionally carries a completely different, much newer Qt5/QML
cluster stack used by other trims/markets (fission cell2). Its themes are the
`cluster_theme*.rcc` files in `/system/lib64`, and they contain full QML
source, images, KTX textures, meshes and shaders.

## Driver display platform

| Item | Value |
|---|---|
| Board/SoC | ARK1668/ARK1680 (Ark Micro), ARM Cortex-A5, hard-float ARMHF |
| Kernel | Linux 3.4.0, built 2023-06-15, GCC 4.9.4 (Buildroot 2018.08) |
| C library | glibc 2.27 |
| UI stack | Qt 4.7.4 (Widgets, QWS) + DirectFB 1.7 + tslib, font wqy-microhei |
| Display | 800x480 (WVGA) per `arkdata.ini`; themes also ship WSVGA 1024x600 |
| Bootloader | U-Boot 2012.10 + Nboot/Stepldr/S-Loader |
| Storage | NAND, UBI/UBIFS |
| Build id | `version: c80fcaa ... boardtype: pure`, build 2023-06-15 |

It is plain Linux, not Android: busybox init, glibc, Qt, DirectFB. The
`.android/adbkey` in the rootfs is a leftover from the generic ARK SDK (there is
no adbd or Android runtime).

### Partition layout (from `uboot-env.bin`)

```
ark1680-nand: 128k(S-Loader) 512k(U-boot) 512k(U-boot_back)
              256K(U-boot-Env) 256K(U-boot-Env_Back) 256K(arkdata)
              4m(kernel) 109m(rootfs) 6m(userdata) 512K(bootlogo)
              2m(bootanimation) 2m(reversingtrack) 256K(Unicode)
```

Boot arguments:

```
console=ttyS0,115200n8 mem=180M earlyprintk=serial
ubi.mtd=7 root=ubi0:rootfs rootfstype=ubifs rootwait ro
```

`rootfs` is a read-only UBIFS on MTD7; `userdata` (mounted on `/data`) is a
small writable UBIFS on MTD8.

### Boot chain

1. U-Boot loads `zImage` and boots with the arguments above.
2. `init` (busybox) runs `/etc/rc.d/rcS`: mounts proc/sys/tmp/media/var, runs
   mdev, attaches UBI on MTD8 and mounts `ubi1_0` on `/data` (reformats it if
   broken).
3. `/etc/inittab` respawns a shell; `/etc/profile` starts dbus, loads the
   `galcore` GPU module and runs:
   - `Launcher -qws` - the whole cluster UI
   - `/etc/appDaemon.sh` - restarts `UsbMonitorUpdate` every 5 s

See [02-driver-display-app.md](02-driver-display-app.md) for what the app does.

## Main unit (DiLink 3.0, Android 10)

| Item | Value |
|---|---|
| Platform | Qualcomm QCM6125 (SM6125), ARM64 |
| OS | Android 10 (API 29), DiLink 3.0 |
| Build | `BYD-AUTO/DiLink3.0/.../eng.build.20260801.103234` |
| OTA | A/B payload (`payload.bin`), signed |
| Fission | `ro.build.system.fission_single_os=1` (single SoC, host + cell2) |

The main unit implements BYD's **fission** container system: an Android host
plus a second OS cell (`cell2`, mounted under `/dev/cells/cell2`) used for the
cluster. Init scripts (`xdja.fission_host.rc`) bind-mount USB/ADB and cluster
logs into cell2 and start `fissiond -c /data/cells`.

Cluster-related contents:

- `system/priv-app/ClusterDebug/ClusterDebug.apk` - debug commands
- `system/app/BydThemeStore/BydThemeStore.apk` - theme/skin store
- `system/lib64/libBydCluster.so` (31 MB) - cluster engine
- `system/lib64/cluster_theme1.rcc` (132 MB), `cluster_theme2.rcc` (124 MB)
- `vendor/FissionCluster_5_15_10/` and `FissionCluster_6_5_5/` - Qt runtimes
  (QtQuick, Qt3D, Multimedia, CAN bus plugins, ...)

More on those themes in [03-themes-and-assets.md](03-themes-and-assets.md).

## How the units communicate

- **Main unit <-> Qt5 cluster cell:** `BydThemeStore` -> `ClusterApiManager`
  (`q.a`) -> `AutoContainerManager.sendInfo2(type=8, FlatBuffer)` ->
  `PadToClusterReq` (`cmdId`: 1 query, 2 set skin, 3 set car body); the cluster
  answers through `IContainerCallback`. `ClusterDebug` uses
  `sendInfo(1000, cmdId, "")` for debug commands. On single-OS units the native
  AutoContainer implementation is a stub
  (`IllegalStateException: no AutoContainerNative`), which blocks these
  commands - matching the findings in `byd-dolphin-hacking`.
- **Main unit <-> 5" ARK cluster:** MCU/CAN. The ARK firmware has no
  serial/network link to the head unit; the head unit exposes instrument values
  through `BYDAutoInstrumentDevice` / `BYDAutoManager` (e.g. `InsThemeValue`
  feature `0x49C00028`, media/call/guidance senders), which go to the vehicle
  MCU and over CAN. See [02-driver-display-app.md](02-driver-display-app.md).
- **Updates:** the head unit uses Android A/B OTA; the cluster is updated from
  a USB stick through U-Boot - see
  [04-update-and-flashing.md](04-update-and-flashing.md).

### Which UI is that screenshot?

`fission_screencap -d 1` captures the main SoC's second display (the Qt5
cluster cell). If the PNG is 1920x720 it is that stack; if it is 800x480 it is
the ARK cluster. This is the quick way to tell which UI your screenshot shows.
