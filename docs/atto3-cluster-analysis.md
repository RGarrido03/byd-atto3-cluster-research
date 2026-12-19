# BYD Atto 3 (5" cluster) + DiLink 3.0 main unit - firmware analysis

Analysis of the two firmware packages in this workspace:

- `SC2EMY3-SOC-1.88.00.23.06.15-(Sale1）/` - driver display / instrument cluster
- `Di3.0_13.1.32.2608010.1.zip` - main head unit (Android), `update.zip` extracted here

---

## 1. TL;DR

The 5" driver display is **not** driven by the head unit's Qt app. It is its own
embedded Linux computer (ARK1680 SoC, Qt 4.7.4 Widgets, DirectFB) that renders
the cluster and talks to its own MCU over I2C. The MCU is the car-network
gateway (CAN); the Qt app only consumes the frames the MCU gives it.

The main unit additionally carries a completely different, much newer Qt5/QML
cluster stack used by other trims/markets (fission cell2). Its themes are the
`cluster_theme*.rcc` files in `/system/lib64`, and they contain full QML
source, images, KTX textures, meshes and shaders.

The practical modding path for the 5" display is: modify `rootfs.img`
(theme `.rcc`, boot animation, or the `Launcher` binary), repack the UBI image
and flash it through U-Boot's USB update path. No signature verification was
found in U-Boot; the update path only uses CRC.

---

## 2. Driver display hardware/software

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

So `rootfs` is a read-only UBIFS on MTD7; `userdata` (mounted on `/data`) is a
small writable UBIFS on MTD8.

### Boot

1. U-Boot loads `zImage` and boots with the arguments above.
2. `init` (busybox) runs `/etc/rc.d/rcS`: mounts proc/sys/tmp/media/var, mdev,
   attaches UBI on MTD8 and mounts `ubi1_0` on `/data` (reformats it if broken).
3. `/etc/inittab` respawns a shell; `/etc/profile` starts dbus, loads the
   `galcore` GPU module and runs:
   - `Launcher -qws` - the whole cluster UI
   - `/etc/appDaemon.sh` - restarts `UsbMonitorUpdate` every 5 s

### The UI application: `/usr/bin/Launcher`

A single Qt4 Widgets application (~2 MB, unstripped, ARM). Main pieces from
its symbol table:

- `HA2ENWidget` and per-screen widgets: `HA2ENMainWidget`, `HA2ENChargeWidget`,
  `HA2ENDisChargeWidget`, `HA2ENThemeModeWidget`, `HA2ENADASAEBWidget`,
  `HA2ENAlarmInfoWidget`, `HA2ENTirePressureWidget`, `HA2ENTelePhone*Widget`,
  `HA2ENTravelTimeWidget`, `HA2ENStartUpAnimationWidget`, ...
- `Instrument` - the MCU transport: `I2cRequest::Init/Read/Write`,
  `ReadFrame`, `ProcessData_0x00..0x06`, `VerifyAndStore`
- `HA2ENWorksThread` - parses frames and emits per-byte signals
  (`frame_0x05_B0_0_Changed`, `mainInterfaceFirstFrameChanged`,
  `powerSpeed...`, `led...`, `alarmInfo`, `gasElectricRange...`)
- `Multimedia`, `MusicPlayer`, `VideoPlayer`, `ImagePlayer`,
  `MultimediaService`, `LocalDbusServerMultimediaInterface`
- `DiskScanner`, `DiskDeviceWatcher`, `UsbManager` - USB/SD media

Data path:

```
cluster MCU  ──I2C──  /dev/ark_i2c_mcu (and /dev/i2c-0/1/2)
                         │
                    Instrument::ReadFrame
                         │  frames 0x00-0x06
                    HA2ENWorksThread  ── Qt signals ──  HA2EN* widgets
                         │
                    Qt4 paint → DirectFB → /dev/fb0 (800x480)
```

`/dev/ark_i2c_mcu` is an I2C-attached MCU device provided by the kernel
(`ark_i2c_mcu_read_byte_data`, checksum errors are logged with a `cmdId`).
The MCU is the only source of vehicle state: speed, gear, power, range,
odometer/trip, warning LEDs, tyre pressure, ADAS, charging, temperature,
theme mode, etc. The Launcher has no serial/network link to the head unit in
this rootfs - the only external interfaces are the MCU/I2C bus, display,
touch (`/dev/xs508`), USB host (media + updates) and a local DBus.

The `libArkNaviProtocol.so` library mentions `/dev/ttyHS0`, `/dev/ttyHS1`,
`/dev/ttyS2` and "can box", but `Launcher` does not link or load it - it is a
leftover of the generic ARK SDK.

### Themes

Theme files are Qt binary resources, per display resolution, per language and
per module:

```
/usr/share/Launcher/Style1/
    WVGA/                       # 800x480
        WVGA.rcc                # base widget images
        common/{main,bg,adas,alarminfo,animation,charging,chargeconnection,
                discharge,indicatorled,maineco,speedup,telephone,
                tirepressure,trafficinfo}.rcc
        {en,de,es,fr,it,nl,pt,zh,...}/   # language-specific variants
    WSVGA/                      # 1024x600
        WSVGA.rcc ...
/usr/share/Launcher/START.mov   # startup movie (QuickTime)
```

`LauncherPrivate::initializeTheme()` builds the path from
`/usr/share/Launcher` + `/Style1/` + `WVGA/common/bg.rcc`, and
`Widget::setThemeRccPath()` registers each resource. The theme *mode*
(Science / Simple - see `ScienceTheme.png`, `SimpleTheme.png`,
`science_theme_bg.jpg`, `simple_theme_bg.jpg`) is selected from MCU frame
`0x04`: the code logs `onFrame_0x04_Changed m_currentThemeMode = %d`.

Format of the `.rcc` files is the Qt4 `qres` version 1 format
(14-byte tree nodes, UTF-16BE names, optional qCompress/zlib payloads).
`tools/qres.py` can list, extract and rebuild them.

### Boot visuals

- `bootlogo.jpg` (1024x600 JPEG) → `bootlogo` MTD partition.
- `bootanimation` → `bootanimation` partition. Format is `BANII`:
  `"BANII\0"`, `u16` (0x14), then records of
  `u32 size` (multiple of 8, includes itself) followed by a JPEG frame zero
  padded to `size - 4`. This package has 73 frames.
  `tools/banii.py` unpacks/packs it.
- `START.mov` played by the Launcher at startup.

### Update / flashing path

`UsbMonitorUpdate` (running as root from the rootfs) watches an inserted USB
disk:

1. mounts it on `/media/udisk`,
2. reads `/media/udisk/update`, looking for the `buildtime:` line,
3. compares it with the stored version, then runs
   `fw_setenv updatefromUsb yes` and reboots,
4. U-Boot sees `updatefromUsb=yes` and flashes the images from the USB root
   partition using the fixed file names (from U-Boot strings):
   `Nboot.bin`, `Stepldr.bin`, `uboot.bin`, `arkdata.ini`, `bootanimation`,
   `reversingtrack`, `zImage`, `rootfs.img`, `userdata.img`,
   `Unicode/Uuidcode.ini` (bootlogo handling is less obvious; keep the
   original files for it).
5. U-Boot erases the target MTD partition and writes the file raw.

No signature or hash verification was found in U-Boot - only CRC32 of the
loaded USB file and UBI/UBIFS internal CRCs. Recovery is possible from U-Boot
(USB update is available before Linux, and there is a backup U-Boot
partition), but a bad U-Boot/Nboot image is the risky case.

The `update` manifest in the package lists the image names and
`buildtime:2023-06-15-17:09:19`; `UpConfig` contains `NBOOT_UPDATE` and
`UBOOT_UPDATE`.

`userdata.img` is a 2 MiB UBI volume containing only `/data` with
`arkcfg` (`tp_cal=0`) and `pointercal`. `/data` is writable at runtime.

---

## 3. Main unit (DiLink 3.0, Android 10)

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
  (including QtQuick, Qt3D, Multimedia, CAN bus plugins, etc.)

The two `cluster_theme*.rcc` are Qt5 `qres` version 3 resources. They contain
thousands of entries: QML files (`/qml/menu/ThemeSwitch.qml`,
`/qml/adas3d/...`, `/qml/cluster2.qml`, ...), PNGs, KTX textures, `.mesh`
models, vertex/fragment shaders. Images include 1920x720 assets - this is the
UI of a much larger cluster display than the 5" one, and it is fully
inspectable/extractable with `tools/qres.py`.

### How the main unit talks to the cluster

- Qt5 cluster path: `BydThemeStore` -> `ClusterApiManager` (`q.a`) ->
  `AutoContainerManager.sendInfo2(type=8, FlatBuffer)` ->
  `PadToClusterReq` (`cmdId`: 1 query, 2 set skin, 3 set car body) ->
  cluster answers through `IContainerCallback`.
  `ClusterDebug` uses `sendInfo(1000, cmdId, "")` for debug commands.
  On single-OS units the native AutoContainer implementation is a stub
  (`IllegalStateException: no AutoContainerNative`), which blocks these
  commands - this matches the findings in the
  `byd-dolphin-hacking` repo.
- The 5" ARK cluster path: MCU/CAN (see above). The head unit exposes
  instrument values through `BYDAutoInstrumentDevice` / `BYDAutoManager`
  (e.g. `InsThemeValue` feature `0x49C00028`, media/call/guidance senders),
  which go to the vehicle MCU and over CAN.

Note: `fission_screencap -d 1` captures the main SoC's second display
(the Qt5 cluster cell). If the PNG is 1920x720 it is that stack; if it is
800x480 it is the ARK cluster. This is the quick way to tell which UI your
screenshot shows.

---

## 4. Modding the driver display

### 4.1 Safest: theme-only changes (no code)

1. Extract a `.rcc`:
   `.venv/bin/python tools/qres.py extract <file.rcc> <dir>`
2. Replace PNGs (keep the paths and preferably the dimensions).
3. Rebuild the `.rcc` with `qres.build()` (Qt4 format; see `tools/qres.py`).
4. Put the changed file into an overlay directory mirroring the rootfs:
   `overlay/usr/share/Launcher/Style1/WVGA/common/bg.rcc`
5. Rebuild the UBI image:
   `tools/rebuild_ubi.sh "<rootfs.img>" overlay drv/rootfs_new.img`
6. Prepare a USB update stick (original package files, `rootfs.img` replaced,
   `update` buildtime newer) and flash.

This workspace contains a verified proof of concept:
`drv/rootfs_poc.img` - same 85,196,800-byte layout as the original, with only
`usr/share/Launcher/Style1/WVGA/common/bg.rcc` changed (background hue
rotated). Extraction of the rebuilt image shows all 642 real files identical
except that one.

### 4.2 Boot branding

- `bootlogo.jpg` - replace with your own JPEG (same resolution).
- `bootanimation` - `tools/banii.py unpack/pack` with your own JPEG frames.
- `START.mov` - replace with another QuickTime movie.

### 4.3 Patch the Qt app

`Launcher` is unstripped and ARM32. The theme base path, resolution suffix and
language directory are built in `LauncherPrivate::initializeTheme()`
(strings at `.rodata` offsets are easy to locate). Patches can:
- point the theme path to `/data` (writable!) so themes can be changed without
  reflashing,
- skip UI checks or force a widget set,
- change the START.mov path, etc.

`/data` is a writable UBIFS mounted at boot, so a patched Launcher that loads
its theme (or even a plugin) from `/data` is the most comfortable development
loop: flash once, then iterate by copying files through the USB media or a
custom updater.

### 4.4 Run your own Qt app

The rootfs ships the Qt 4.7.4 runtime (ARMHF, Cortex-A5) and DirectFB. To build
against it you need:

- an `arm-none-linux-gnueabihf` GCC 4.9.4-class cross toolchain
  (Buildroot 2018.08-rc1 is what BYD used),
- Qt 4.7.4 headers built for the same toolchain (the device only has the
  runtime libraries),
- deployment as `/usr/bin/Launcher` (or change `/etc/profile`), plus your
  `.rcc` if you use Qt resources.

A simpler alternative is a plain DirectFB or `/dev/fb0` app with no Qt
dependency - the display is 800x480, 32-bit ARGB, and input goes through
tslib. You lose the ready-made widgets but the toolchain requirements are
minimal.

### 4.5 What you cannot easily change

- The MCU firmware is not part of this package (the `UpdataImg` partition is
  listed in the manifest but no image is included). You cannot change how
  CAN data is acquired, only how it is displayed.
- The kernel/display timings live in `arkdata.ini` (Width=800, Height=480,
  LVDS/RGB config). Changing these can leave you with a blank panel.
- The U-Boot/S-Loader chain is the brick risk. Prefer rootfs-only changes.

### 4.6 Risks

- No verification found in U-Boot, but a wrong `rootfs.img`/`zImage`/U-Boot
  can make the cluster unbootable. Keep the original package; recovery via
  USB update should work if U-Boot is intact.
- The 5" panel, its timing (`arkdata.ini`) and the MCU protocol are specific
  to this hardware generation; do not mix packages between models.
- Legal/warranty: modifying firmware can void the warranty and is subject to
  BYD's terms.

---

## 5. UI rendering model, moving things, animations

The driver UI is a **Qt4 Widgets tree**, not a video and not a declarative layout:

- Each element is a `QWidget`/`QLabel` holding `QPixmap`s loaded from the `.rcc`
  resources (`:/MainImages/Main/dark/TripA.png`, `:/MainImages/SpeedUp/SpeedUp3.png`,
  per-digit number images such as `dt60_1.png`, warning icons, etc.).
  Some widgets also paint in `paintEvent` with `QPainter`.
- **Positions and sizes are C++ constants**, passed to `QWidget::setGeometry(QRect)`.
  Example from `HA2ENADASAEBWidget`'s constructor:
  `mov r2, #0xe4` / `mov r3, #0xc4` right before `setGeometry`, i.e. the icon
  geometry is an immediate operand in ARM code. `HA2ENWidget::resizeEvent`
  and `Widget::geometryFit`/`widthScalabilityFactor`/`heightScalabilityFactor`
  rescale for WVGA vs WSVGA.
- Therefore moving an element (e.g. speed to the centre) is not a resource
  edit: you patch the immediates of the relevant `setGeometry` call in the
  `Launcher` binary (find the widget by its symbol or the call site), or you
  rebuild/replace the app. The background PNGs are just the backdrop.

Animations:

- The app is fully capable of timer animations - it already uses them.
  `RoadAnimation`'s constructor sets a `QTimer` interval of **42 ms**
  (≈24 fps) and connects it to `updateEvent()` for the lane/road animation.
  A 20 ms timer is used for the MCU handshake.
- Vehicle widgets are **data-driven**: they repaint when MCU frames arrive
  (`frame_0x05_B0_x_Changed`, `mainInterface...`, `powerSpeed...`), so their
  rate is the MCU frame rate, not a fixed fps.
- The ADAS "car gets closer/farther" is **not** a frame sequence like the boot
  animation: `adas.rcc` contains a single `Car0.png`, plus `Distance0..3`,
  `L0..L3`/`R0..R3` lane images and `TimeDis1..4`. The code has
  `showCar0State(int)`, `showDistantInterval(int, int)`, `showLeftLine(int)`,
  `showRightLine(int)`, `showTakeOverState(int)` - it selects images/states
  from MCU values. It is discrete state switching, not interpolated motion.
- The **boot animation is** a real frame sequence (73 JPEG frames in this
  package), but the BANII container stores **no timestamps or fps** - the
  playback pace lives in the player (kernel/MCU boot path), not in the file.
- To get smooth motion you add it yourself: a `QTimer`/`QPropertyAnimation`
  in a patched Launcher or in your own Qt app (the Qt5 fission cluster already
  does this with QML animations in `cluster_theme*.rcc`).

## 6. Tools in this workspace

| Tool | Purpose |
|---|---|
| `tools/qres.py` | Qt4/Qt5 `.rcc` list/extract/rebuild (Qt4 build for repacking) |
| `tools/banii.py` | `bootanimation` unpack/pack |
| `tools/rebuild_ubi.sh` | Reproducible rootfs UBI rebuild with overlay (Docker) |

PoC artifacts:

- `drv/rootfs_poc.img` - rebuilt rootfs with a modified theme
- `drv/rootfs_rebuilt.img` - unmodified round-trip rebuild
- `drv/themes_extracted/` - all 112 theme `.rcc` files extracted
- `drv/bootanim_frames/` - 73 boot animation frames

---

## 7. Open questions / next steps

- Exact file name/flow for the `bootlogo` partition in the USB update
  (the U-Boot string table is not explicit).
- Live confirmation that the head unit's instrument CAN messages change the
  5" theme: try setting `InsThemeValue` (`0x49C00028`) from the head unit, or
  sniff CAN while changing a cluster theme from the head unit.
- MCU firmware protocol details (frames `0x02/0x04/0x05/0x06`). The Launcher
  signal names are a good map, but the byte layout is only described by the
  disassembly.
- A working cross toolchain + Qt 4.7.4 headers to rebuild the app.
