# Modding options

Ranked from safest to most ambitious.

## 1. Theme-only changes (no code)

1. Extract a `.rcc`: `python3 tools/qres.py extract <file.rcc> <dir>`
2. Replace PNGs (keep the paths, preferably the dimensions).
3. Rebuild the `.rcc` with `qres.build()` (Qt4 format).
4. Put the changed file into an overlay mirroring the rootfs:
   `overlay/usr/share/Launcher/Style1/WVGA/common/bg.rcc`
5. Rebuild the UBI image:
   `tools/rebuild_ubi.sh "<rootfs.img>" overlay rootfs_new.img`
6. Prepare a USB update stick (original package files, `rootfs.img` replaced,
   `update` buildtime newer) and flash.

Limits: you can restyle everything that is a picture, but not move widgets -
their geometry is code.

## 2. Boot branding

- `bootlogo.jpg` - replace with your own JPEG (same resolution).
- `bootanimation` - `tools/banii.py unpack/pack` with your own JPEG frames.
- `START.mov` - replace with another QuickTime movie (H.264, 800x480).

## 3. Patch the Qt app

`Launcher` is unstripped and ARM32. The theme base path, resolution suffix and
language directory are built in `LauncherPrivate::initializeTheme()`.
Possible patches:

- point the theme path to `/data` (writable) so themes can be changed without
  reflashing,
- move/resize widgets by changing `setGeometry` immediates,
- skip UI checks or force a widget set,
- change the `START.mov` path, etc.

`/data` is a writable UBIFS mounted at boot, so a patched Launcher that loads
its theme (or even a plugin) from `/data` is the most comfortable development
loop: flash once, then iterate by copying files over USB media.

## 4. Run your own Qt app

The rootfs ships the Qt 4.7.4 runtime (ARMHF, Cortex-A5) and DirectFB. To build
against it you need:

- an `arm-none-linux-gnueabihf` GCC 4.9.4-class cross toolchain
  (Buildroot 2018.08-rc1 is what BYD used),
- Qt 4.7.4 headers built for the same toolchain (the device only has runtime
  libraries),
- deployment as `/usr/bin/Launcher` (or change `/etc/profile`), plus your
  `.rcc` if you use Qt resources.

A simpler alternative is a plain DirectFB or `/dev/fb0` app with no Qt
dependency - the display is 800x480, 32-bit ARGB, and input goes through
tslib. You lose the ready-made widgets but the toolchain requirements are
minimal.

## What cannot easily be changed

- The MCU firmware is not part of this package (the `UpdataImg` partition is
  listed in the manifest but no image is included). You cannot change how CAN
  data is acquired, only how it is displayed.
- The kernel/display timings live in `arkdata.ini` (Width=800, Height=480,
  LVDS/RGB config). Changing these can leave you with a blank panel.
- The U-Boot/S-Loader chain is the brick risk. Prefer rootfs-only changes.

## Risks

- No verification was found in U-Boot, but a wrong `rootfs.img`/`zImage`/
  U-Boot can make the cluster unbootable. Keep the original package; recovery
  via USB update should work if U-Boot is intact.
- The 5" panel, its timing (`arkdata.ini`) and the MCU protocol are specific
  to this hardware generation; do not mix packages between models.
- Modifying firmware can void the warranty and is subject to BYD's terms.

See [04-update-and-flashing.md](04-update-and-flashing.md) for the flashing
details and [05-ui-layout-and-animations.md](05-ui-layout-and-animations.md)
for layout/animation work.
