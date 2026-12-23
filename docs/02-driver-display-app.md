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

## Frame protocol (decoded from the binary)

Transport, from `Instrument::I2cRequest` and `HA2ENWorksThread`:

- I2C via Linux `i2c-dev`, opened on `/dev/i2c-0` (the worker thread uses
  device index 0; the class also supports `/dev/i2c-1` and `/dev/i2c-2`),
  configured with timeout 50, 5 retries, slave address **0x77**.
- Reads/writes use `I2C_RDWR` transfers; a 9-byte payload is allocated for
  each direction.
- `HA2ENWorksThread::onStartReadI2C()` reads frames `0x00` through `0x06` in
  sequence via `Instrument::ReadFrame()`, then sends a 9-byte write command
  (`49 70 6f 17 00 15 6d 01 c2`, write id `0`) and calls `changeData()` to
  notify the widgets.

Frame format, from `Instrument::VerifyAndStore()`:

- 9 bytes on the wire: 8 data bytes + 1 checksum byte.
- Checksum is additive (mod 256): frame id + sum of the 8 data bytes.
- On success `VerifyAndStore` copies the 8 data bytes into a frame table
  (global at `0x1cec6c + 8*id`); `Instrument::ProcessData(id)` dispatches by
  id to `ProcessData_0x00`..`ProcessData_0x06`.

Frame decoding is simple straight-line bitfield extraction (`ubfx`/`and`/
`lsr` + stores into a global state struct), no calls, no obfuscation:

| Function | ARM instructions | Decoded fields (stores) |
|---|---|---|
| `ProcessData_0x00` | 49 | 19 |
| `ProcessData_0x01` | 135 | 58 |
| `ProcessData_0x02` | 93 | 30 |
| `ProcessData_0x03` | 58 | 18 |
| `ProcessData_0x04` | 46 | 15 |
| `ProcessData_0x05` | 358 | 101 |
| `ProcessData_0x06` | 20 | 6 |

The handler names map the payload:

- `mainInterface...FrameChanged` - speed, gear, range, odometer/trip, units
- `powerSpeed...FrameChanged` - power/consumption, eco/sport
- `led...FrameChanged` - warning/indicator LEDs (ACC, AVH, BSD, PCW, GPF, ...)
- `alarmInfo` - warning popups
- `gasElectricRange...`, `sixthFrameData...`
- frame `0x04` - theme mode (`onFrame_0x04_Changed m_currentThemeMode = %d`)

The byte layout to field meaning is only described by the disassembly; the
signal names in the symbol table are a good map of what is what.

The full decoded field map is in [08-mcu-frame-map.md](08-mcu-frame-map.md):
the Launcher ELF symbol table carries original names for every state field
(`Protocol_ST::App::m_Speed`, `m_Gear`, `m_Led*`, `m_Battery`, ...), so every
write can be annotated with its symbol. Still to determine: units/semantics
(need checking against the `HA2ENWidget` handlers and a live capture).

## Writable `/data`

`userdata.img` is a 2 MiB UBI volume mounted on `/data`, containing `arkcfg`
(`tp_cal=0`) and `pointercal`. It is writable at runtime, and the Launcher reads
`/data/Multimedia.ini` and `/data/MultimediaBackup.ini` - useful as a
persistent configuration store for a patched app.
