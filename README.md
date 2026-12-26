# BYD cluster firmware research

Reverse-engineering notes and tooling for the **BYD Atto 3 / Dolphin 5" driver
display** (instrument cluster) and the **DiLink 3.0** head unit. No firmware or
extracted proprietary assets are included in this repository - only notes,
scripts and tools.

Tested against:

- Driver display: `SC2EMY3-SOC-1.88.00.23.06.15-(Sale1)` (build 2023-06-15)
- Main unit: `Di3.0_13.1.32.2608010.1` (Android 10, DiLink 3.0, QCM6125)

## What's here

| Path | Contents |
|---|---|
| `docs/README.md` | Analysis split by topic: architecture, app/MCU data path, themes, update/flashing, UI/layout/animations, modding options, generated MCU frame map |
| `tools/qres.py` | Qt binary resource (`.rcc`) lister, extractor and re-packer (Qt4 v1 and Qt5 v2/v3 readers) |
| `tools/banii.py` | `bootanimation` (BANII JPEG frame container) unpack/pack |
| `tools/rebuild_ubi.sh` | Rebuilds the cluster rootfs UBI image from an overlay directory (mtd-utils in Docker) |
| `tools/mcu_field_map.py`, `tools/gen_mcu_frame_map.py` | Symbolic bitfield tracer for the MCU frame decoders; regenerates `docs/08-mcu-frame-map.md` and `docs/mcu_state_draft.h` from the Launcher ELF |
| `emulator/` | QEMU driver-display emulator: original rootfs software environment + virtual MCU/display/input, scenario injection and screenshots (see `docs/16-emulator.md`) |

## Short version

- The 5" cluster is a standalone **Linux** computer: ARK1680 (Cortex-A5),
  Linux 3.4.0, Qt 4.7.4 Widgets on DirectFB, 800x480, UBI/UBIFS.
- The UI (`/usr/bin/Launcher`) gets all vehicle data from its **MCU over I2C**
  (`/dev/ark_i2c_mcu`, frames `0x00`-`0x06`). The MCU is the CAN gateway.
- Themes are Qt4 `.rcc` resources in
  `/usr/share/Launcher/Style1/{WVGA,WSVGA}/<lang>/`; the theme mode comes from
  MCU frame `0x04`.
- The main unit additionally carries a Qt5/QML fission cluster
  (`cluster_theme1/2.rcc` in `/system/lib64` contain the QML source, images,
  KTX textures, meshes and shaders) - a different, larger cluster stack.
- The driver-display rootfs is reflashable through U-Boot's USB update path;
  no signature verification was found, only CRC/UBI checksums.

## Tool usage

```bash
# Qt resources
python3 tools/qres.py list  path/to/theme.rcc
python3 tools/qres.py extract path/to/theme.rcc outdir
# repack from Python: qres.build(qres.parse(path)) after editing node.data

# boot animation
python3 tools/banii.py unpack bootanimation frames/
python3 tools/banii.py pack   frames/ bootanimation.new

# rootfs rebuild (needs Docker; overlay mirrors the rootfs layout)
tools/rebuild_ubi.sh rootfs.img overlay/ rootfs_new.img
```

A round-trip rebuild of the unmodified rootfs and a themed proof-of-concept
(both exactly 85,196,800 bytes, same 650-PEB UBI layout) were verified locally
by re-extracting the images and comparing every file.

## Emulator quick start

```bash
./emulator/setup.sh                 # build kernel/shim/rootfs into .emulator
./emulator/emu.py start             # original Launcher, drive scenario, native window
./emulator/emu.py gui               # tkinter panel: edit speed/battery/tyres/etc live
./emulator/emu.py shot display.png  # QMP PNG screenshot (800x480)
./emulator/emu.py set charging      # switch MCU frames live
./emulator/emu.py stop
```

See [docs/16-emulator.md](docs/16-emulator.md) for architecture, presets,
custom launcher testing and limitations. Requires Docker for the one-time
build and `qemu-system-arm` >= 8 to run; no firmware is committed.

## Disclaimer

Unofficial, community-driven research - not affiliated with BYD. Modifying
vehicle firmware can void your warranty, and flashing wrong images can leave
the cluster unbootable. Use at your own risk. Prior art and complementary
head-unit findings: [wheregoes/byd-dolphin-hacking](https://github.com/wheregoes/byd-dolphin-hacking).
