# Driver display app (`Launcher`) and the MCU data path

## The application

`/usr/bin/Launcher` is a single Qt4 Widgets application (~2 MB, unstripped,
ARM32). Main pieces from its symbol table:

- `HA2ENWidget` and per-screen widgets: `HA2ENMainWidget`, `HA2ENChargeWidget`,
  `HA2ENDisChargeWidget`, `HA2ENThemeModeWidget`, `HA2ENADASAEBWidget`,
  `HA2ENAlarmInfoWidget`, `HA2ENTirePressureWidget`, `HA2ENTelePhone*Widget`,
  `HA2ENTravelTimeWidget`, `HA2ENStartUpAnimationWidget`, ...
- `Instrument` - the MCU transport: `I2cRequest::Init/Read/Write`, `ReadFrame`,
  `ProcessData_0x00..0x06`, `VerifyAndStore`
- `HA2ENWorksThread` - parses frames and emits per-byte signals
  (`frame_0x05_B0_0_Changed`, `mainInterfaceFirstFrameChanged`,
  `powerSpeed...`, `led...`, `alarmInfo`, `gasElectricRange...`)
- `Multimedia`, `MusicPlayer`, `VideoPlayer`, `ImagePlayer`,
  `MultimediaService`, `LocalDbusServerMultimediaInterface`
- `DiskScanner`, `DiskDeviceWatcher`, `UsbManager` - USB/SD media

## Data path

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
(`ark_i2c_mcu_read_byte_data`; checksum errors are logged with a `cmdId`).
The MCU is the only source of vehicle state: speed, gear, power, range,
odometer/trip, warning LEDs, tyre pressure, ADAS, charging, temperature,
theme mode, etc.

The Launcher has no serial/network link to the head unit in this rootfs - the
only external interfaces are the MCU/I2C bus, display, touch (`/dev/xs508`),
USB host (media + updates) and a local DBus. The `libArkNaviProtocol.so`
library mentions `/dev/ttyHS0`, `/dev/ttyHS1`, `/dev/ttyS2` and "can box", but
`Launcher` does not link or load it - it is a leftover of the generic ARK SDK.

## Frame protocol

`HA2ENWorksThread::onStartReadI2C()` reads frames `0x00` through `0x06` in
sequence through `Instrument::ReadFrame()`. The handler names map the payload:

- `mainInterface...FrameChanged` - speed, gear, range, odometer/trip, units
- `powerSpeed...FrameChanged` - power/consumption, eco/sport
- `led...FrameChanged` - warning/indicator LEDs (ACC, AVH, BSD, PCW, GPF, ...)
- `alarmInfo` - warning popups
- `gasElectricRange...`, `sixthFrameData...`
- frame `0x04` - theme mode (`onFrame_0x04_Changed m_currentThemeMode = %d`)

The byte layout is only described by the disassembly; the signal names in the
symbol table are a good map.

## Writable `/data`

`userdata.img` is a 2 MiB UBI volume mounted on `/data`, containing `arkcfg`
(`tp_cal=0`) and `pointercal`. It is writable at runtime, and the Launcher reads
`/data/Multimedia.ini` and `/data/MultimediaBackup.ini` - useful as a
persistent configuration store for a patched app.
