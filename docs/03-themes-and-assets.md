# Themes and visual assets

## The 5" cluster theme system (Qt4)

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
/usr/share/Launcher/START.mov   # startup movie (H.264, 800x480)
```

`LauncherPrivate::initializeTheme()` builds the path from
`/usr/share/Launcher` + `/Style1/` + `WVGA/common/bg.rcc`, and
`Widget::setThemeRccPath()` registers each resource.

The theme *mode* (Science / Simple - see `ScienceTheme.png`, `SimpleTheme.png`,
`science_theme_bg.jpg`, `simple_theme_bg.jpg`) is selected from MCU frame
`0x04`: the code logs `onFrame_0x04_Changed m_currentThemeMode = %d`.

The `.rcc` files are Qt4 `qres` version 1: 14-byte tree nodes, UTF-16BE names,
optional qCompress/zlib payloads. `tools/qres.py` can list, extract and rebuild
them.

## Boot visuals

- `bootlogo.jpg` (1024x600 JPEG) -> `bootlogo` MTD partition.
- `bootanimation` -> `bootanimation` partition. Format is `BANII`:
  `"BANII\0"`, `u16` (0x14), then records of `u32 size` (multiple of 8,
  includes itself) followed by a JPEG frame zero padded to `size - 4`.
  This package has 73 frames. `tools/banii.py` unpacks/packs it.
- `START.mov` - QuickTime movie played by the Launcher at startup.

## Qt5 fission cluster themes (main unit)

The Android firmware carries a different, much larger cluster stack:

- `system/lib64/libBydCluster.so` (31 MB) - cluster engine
- `system/lib64/cluster_theme1.rcc` (132 MB), `cluster_theme2.rcc` (124 MB)
- `vendor/FissionCluster_5_15_10/`, `FissionCluster_6_5_5/` - Qt runtimes

The two `cluster_theme*.rcc` are Qt5 `qres` version 3 resources with thousands
of entries: QML source (`/qml/menu/ThemeSwitch.qml`, `/qml/adas3d/...`,
`/qml/cluster2.qml`, ...), PNGs, KTX textures, `.mesh` models, vertex/fragment
shaders. Images include 1920x720 assets - a much bigger display than the 5"
one. They are fully listable/extractable with `tools/qres.py`.

These are the "themes somewhere else in the code" if you have been looking at
the head unit firmware: skins are selected by `BydThemeStore` through
`ClusterApiManager` -> AutoContainer FlatBuffers (`PadToClusterReq`).

See [01-architecture.md](01-architecture.md) for how the two cluster stacks
differ.
