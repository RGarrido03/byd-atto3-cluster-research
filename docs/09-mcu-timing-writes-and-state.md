# MCU timing, UI->MCU writes, and the screen state machine

Everything below was extracted statically from the unstripped
`/usr/bin/Launcher` ELF (symbols, vtables, Qt string literals and timer
set-up). Addresses are from the `SC2EMY3-SOC-1.88.00.23.06.15-(Sale1)` build.

## 1. Polling and timers

The MCU link is driven by two independent timers in `HA2ENWorksThread` and
`HA2ENMainWidget`:

| Timer | Object | Interval | Starts in | Fires | Action |
|---|---|---|---|---|---|
| Main frame poll | `QTimer` at `HA2ENMainWidget+0x4c` | **100 ms** (10 Hz) | `HA2ENMainWidget::onRegisterResourceFinish()` (`QTimer::start(0x64)`) | `HA2ENMainWidget::onTimeOut()` → signal `startReadFrameData()` → slot `HA2ENWorksThread::onStartReadI2C()` | reads frames `0x00`, `0x02`..`0x06` via `Instrument::ReadFrame` (frame `0x01` is read by the 50 ms LED poll below), sends the 9-byte write `id 0`, calls `changeData()` |
| LED/extra poll | `QTimer` at `HA2ENWorksThread+0x08` | **50 ms** (20 Hz) | `HA2ENWorksThread::onLoadRcc()` after theme resources are loaded (`QTimer::start(0x32)`) | `HA2ENWorksThread::onLedTimer()` | reads frame `0x01` and frame `0x08`, then emits `ledDataChanged()` (connected to dozens of widget slots in `HA2ENMainWidget`'s constructor) |

Other timers found in the UI (not MCU transport):

- `RoadAnimation` QTimer: 42 ms (~24 fps) `updateEvent()` – the only real
  frame-by-frame animation timer.
- `HA2ENWidget` constructor creates two timers: 2000 ms → `hideGearChangedUi()`
  and 250 ms → `hideEcoOrSportFrame()`.
- `LauncherPrivate::initializeHandShakeTimer()` creates a 20 ms QTimer
  connected to a `Launcher` timeout slot (separate from the MCU poll).

Note that `onStartReadI2C()` calls `changeData()` once per cycle, and the
connections made in `HA2ENWorksThread::executeAllConnect()` run their
`*Changed` handlers unconditionally on every 100 ms tick, not only when a byte
value changed. See [17-steering-menu-and-panels.md](17-steering-menu-and-panels.md)
for how that makes raw `frame5.b2` arrow flags update while the screen is open.

### Frame 0x08 and the `onled*FrameChanged` handlers

`onLedTimer()` calls `ReadFrame(id=1)` and `ReadFrame(id=8)`; the second one
stores frame 8 raw at `srcDataBuf + 0x40..0x47`. `Instrument::ProcessData()`
only dispatches ids 0..6, so frame 8 has no `ProcessData_0xNN` decoder.

The `ledDataChanged()` signal is connected in the `HA2ENMainWidget`
constructor to the `onledFirstFrameChanged()`..`onledEightthFrameChanged()`
slots of every display widget. Those slots read the **raw bytes** directly
from `srcDataBuf`:

- `onledFirstFrameChanged`..`onledEightthFrameChanged` read frame 1 bytes
  0..7 (`srcDataBuf+0x08`..`+0x0f`), bit by bit (bit 0, bit 1, ... of each
  byte select LED icons; matches the `m_Led*` fields decoded by
  `ProcessData_0x01`).
- `onledSixthFrameChanged` additionally reads `srcDataBuf[0x41]` = **frame 8
  byte 1** and passes it to `HA2ENWidget::setLedTrafficSignPrompt(unsigned
  char)`; no other frame-8 consumer was found. So frame 8 byte 1 carries the
  traffic-sign-prompt icon bits (re-read at 20 Hz).

## 2. UI -> MCU write channel

`I2cRequest::Write(id, buf)` sends a **10-byte** transfer:

```
byte 0      : message id (r1)
bytes 1..8  : buf[0..7]        (8 payload bytes)
byte 9      : buf[8] + id      (additive checksum, mod 256)
```

The constructor sets the write length to 9 bytes (`[this+0x18] = 9`) and the
write uses `I2C_RDWR` on the same `0x77` slave. There are **only five**
`I2cRequest::Write` call sites in the whole Launcher:

| Call site | Id | Wire bytes (hex) | Trigger |
|---|---|---|---|
| `HA2ENWorksThread::onStartReadI2C` @0x33818 | 0 | `00 49 70 6f 17 00 15 6d 01 c2` | every 100 ms poll, right after reading frames 0..6 |
| `HA2ENWidget::onMainInterfaceFirstFrameChanged` @0x134b10 | 1 | `01 00 00 00 00 00 00 00 30 31` | once at startup: guarded by static `firstStart` flag (`0x1ce990`), which it clears |
| same function @0x134d08 | 1 | `01 00 00 00 00 00 00 00 30 31` | a normal-state branch of the main widget update |
| same function @0x135130 | 1 | `01 00 00 00 00 00 00 00 10 11` | another branch of the main update (non-standard index) |
| same function @0x135634 | 1 | `01 00 00 00 00 00 00 00 20 21` or `... 30 31` | branch calls `getAnimationStatus()`; code `0x20` if it returns 1, else `0x30` |

Notes:

- `getAnimationStatus()` (`0x11746c`) opens `/dev/ark_jpeg`, issues an ioctl
  `0x4004e00f` and reads back an int. It reports the status of the JPEG
  hardware animation (used by the startup animation path).
- The single data byte in the id-1 writes is always at payload position 7
  (wire byte 8); payload bytes 1..7 are zero. Values seen: `0x10`, `0x20`,
  `0x30`.
- Purpose is not documented in the binary strings; these look like
  UI→MCU control/ack messages (likely tied to startup animation / screen state).
  Live sniffing or MCU firmware would be needed to name them.

## 3. Screen state machine (frame 0x05 `informationMode`)

`HA2ENMainWidget::onInformationMode()` (`0x32bd8`) reads raw frame 5 bytes
directly:

- `r2 = srcDataBuf[0x28]` = frame 5 `b0` = `informationMode`
- `r5 = srcDataBuf[0x29]` = frame 5 `b1` = `alertID`/selector

It reads `HA2ENMainWidget` field `+0x14` = `HA2ENWidget` (the normal cluster
widget), and `+0x18..+0x40` = the specialised screen widgets created in its
constructor:

| `HA2ENMainWidget` field | Widget class |
|---|---|
| `+0x14` | `HA2ENWidget` (normal cluster; sub-widgets at `+0x420` AlarmInfo, `+0x43c` ADASAEB, `+0x464` SpeedUpWidget) |
| `+0x18` | `HA2ENChargingConnectionWidget` |
| `+0x1c` | `HA2ENChargeWidget` |
| `+0x20` | `HA2ENChargeWaitWidget` |
| `+0x24` | `HA2ENPowerOffSmartWidget` |
| `+0x28` | `HA2ENPowerOffJourneyWidget` |
| `+0x2c` | `HA2ENDisChargeingConnectionWidget` |
| `+0x30` | `HA2ENDisChargeWidget` |
| `+0x34` | `HA2ENDisChargeEndWidget` |
| `+0x38` | `HA2ENDisChargeCloseSoonWidget` |
| `+0x40` | `HA2ENVerInfo` |
| `+0x44` | `HA2ENOTAWidget` |

`informationMode` dispatch (jump table at `0x32c0c`, values 0..6 plus special 7):

| `informationMode` | Screen |
|---|---|
| 0 | main cluster interface → `mainInterFaceShowIndex(alertID)` |
| 1 | `HA2ENAlarmInfoWidget` (`HA2ENWidget+0x420`) |
| 2 | `HA2ENADASAEBWidget` (`HA2ENWidget+0x43c`), only if raw `m_WorkMode` (`b0&3`) == 1 and `alertID` in `{0x0a,0x0b}` |
| 3 | charge interface → `chargeInterfaceShowIndex(alertID)` |
| 4 | power-off interface → `powerOffInterfaceShowIndex(0)`, only if `m_WorkMode == 1` |
| 5 | discharge interface → `disChargeInterfaceShowIndex(alertID)` |
| 6 | `HA2ENVerInfo` (`HA2ENMainWidget+0x40`) – hides everything else, sets index 10 |
| 7 | `SpeedUpWidget` (`HA2ENWidget+0x464`) once (guarded by `MainWidget+0xa0`); sets index `0x13` |

Sub-index functions:

- `mainInterFaceShowIndex(int)` (`0x31ffc`) – maps an index (0..16ish) to the
  normal driving screens; uses `m_WorkMode` checks and the extra sub-widgets.
- `chargeInterfaceShowIndex(int)` (`0x32588`) – jump table for index 0..4 over
  the charge widgets.
- `disChargeInterfaceShowIndex(int)` (`0x329b4`) – jump table for index 0..4
  over the discharge widgets.
- `powerOffInterfaceShowIndex(int)` (`0x328a4`) – index 0 or 1 → power-off
  smart/journey widgets.

`onInformationMode()` is called by the signal handler for frame 5 class 0
(`informationMode`). The `alertID` (`b1`) that is passed into the sub-index
functions is the same message id decoded in
[08-mcu-frame-map.md](08-mcu-frame-map.md) class 1 (0x28, 0x64..0x69,
0x78..0x8a). Most of those selector values map to UI sub-screens as well as to
the payload fields decoded there.

## 4. Field semantics, enums and units

Decoded from the widget update code (functions named below, addresses in this
build). Raw frame reads use `srcDataBuf` (`0x1cec6c`) offsets directly; the
decoded field names/offsets are as in
[08-mcu-frame-map.md](08-mcu-frame-map.md).

### Gear (`m_Gear` = frame 0 byte 4 & 7)

`HA2ENWidget::setGearPixmap(int)` (0x12fd5c), called from
`onMainInterfaceFifthFrameChanged` (uses `frame0.b4 & 7`; skipped when
`m_WorkMode == 1`):

| Value | Display |
|---|---|
| 0 | `Gear_P.png` + `gear_changed_p.png` |
| 1 | `Gear_R.png` + `gear_changed_r.png` |
| 2 | `Gear_N.png` + `gear_changed_n.png` |
| 3 | `Gear_D.png` + `gear_changed_d.png` |
| 4, 5, 6 | blank (all gear labels cleared) |
| >= 7 | ignored (no change) |

The `gear_changed_*` popup is hidden by a 2 s timer (`hideGearChangedUi`), the
eco/sport frame popup by a 250 ms timer (`hideEcoOrSportFrame`).

### Units / enum values

| Field | Source | Values -> unit (image) |
|---|---|---|
| `m_PowerUnit` | frame0 b2 bit2 | 0 = kW (`PowerUnit_KW.png`), 1 = HP (`PowerUnit_HP.png`) |
| `m_TyUnit` | frame0 b2[1:0] | 0 = kPa (`Tire_kPa.png`), 1 = bar (`Tire_bar.png`), 2 = psi (`Tire_psi.png`) |
| `m_TripUnit` | frame0 b2 bit3 | 0 = metric (km, kWh: `UnitKM.png`, `EleBkWh.png`), 1 = imperial (miles, HP·h: `UnitMiles.png`, `EleBHPh.png`) |
| `m_TempUnit` | frame0 b2 bit4 | 0 = °C (`Temp_unit.png`), 1 = °F (`Temp_unit1.png`) |
| `m_TyTempUnit` | frame3 b3 bit7 | 0 = °C (`HA2ENTemp_unit.png`), 1 = °F (`HA2ENTemp_unit2.png`) |
| `m_SpeedUnit` | frame4 b0 bit0 | 0 = km/h (`Speed_unit0.png`), 1 = MPH (`Speed_unit1.png`) |

- **Speed (`m_Speed`, frame0 byte1)**: accepted only when `<= 240` (`0xF0`);
  a larger value leaves the previous speed on screen. No km/h -> MPH
  conversion in the UI - the raw byte is displayed directly and the unit icon
  follows `m_SpeedUnit`. `m_SpeedON` (frame0 b0 bit7): when the bit is set,
  `setSpeedValuePixmap` hides all speed labels (name is misleading; observed
  behaviour is "hide speed").
- **Cabin temperature (`m_TempertureDt`, frame0 b3[6:0], + `m_TempFlg`
  b3 bit7)**: magnitude in whole degrees in the unit selected by `m_TempUnit`,
  `m_TempFlg == 1` is negative. No offset or °C/°F arithmetic in the UI.
  Special values: `123..125` ignored (stale last value kept), `126` -> `--`,
  `127` -> blank.
- **Speed/rotation scaled fields**: `m_RotationData` and `motorRPM` are the
  byte `* 100` (see frame map).
- **Trip (`m_TripMode` = frame0 b4[5:3])**: `setTripPixmap` maps 0,1,2 ->
  `ODO.png`; 3 -> `TripA.png`; 4 -> `TripB.png`; >4 ignored. Trip value is a
  24-bit little-endian integer from frame0 b5 (L), b6 (M), b7 (H); max
  9,999,999 in mode 0, otherwise 999,999 (larger values keep previous).
- **`m_Direction` (frame0 b0[6:3])**: decoded but no code in Launcher reads
  it; purpose unknown/unused by the UI.
- **`m_WorkMode` (frame0 b0[1:0])**: only values 1 and 2 are compared:
  - `1` = off/power-off/charging path: all gauge handlers hide their widgets
    (speed, temperature, gear, power, trip), info sub-screens return early,
    background becomes `:/Bg/Black.png`.
  - `2` = background/theme variant: selects `:/Bg/BGL.png` when frame4 b0 bit1
    is set, else `:/Bg/BGD.png`; theme dir dark/light is also frame4 b0 bit1.
  - `0` and `3` behave identically (default UI).

### Tyre pressure fields (frame 2)

Each wheel has an 11-bit raw value:
`raw = L | (M << 8) | (H << 10)` where `L` is frame2 b0..b3, `M` is a 2-bit
pair from b4, `H` is a bit from b7 (4..7) - see frame 2 in the frame map.
Per wheel also `Type` (2-bit pair from b5), `Mode` (2-bit pair from b6),
`Polar` (1 bit from b7 bits0..3).

- `Mode`: colour/state path - 0 normal (`WTyre*.png`), 1 yellow/warning
  (`YTyre*.png`), 2 red/alarm (`RTyre*.png`), 3 fallback shared path.
- `TyUnit == 1` (bar): raw is displayed as `raw / 100` with two decimals
  (raw 230 -> `2.30` bar, i.e. raw units are 0.01 bar / kPa). Other units
  (kPa/psi) display raw as decimal integer; no psi conversion constant exists
  in Launcher (likely the MCU sends the value in the selected unit).
- Sentinels: `0x3FD` (1021) -> `Indirect.png`; `0x7FE` (2046) ->
  `Nosignal.png`; `0x7FC` (2044) and `0x7FF` (2047) take special hide/alarm
  paths.
- `Type`: four branches (0 normal pressure display, 1 alternate pressure path
  with separate cached value, 2 hides digits and shows warning angle icon,
  3 uses cached values only). Exact protocol meaning not proven.
- `Polar`: toggles visibility of a small label; meaning not proven.

### `informationMode` sub-screens (`mainInterFaceShowIndex(infoID)`)

`onInformationMode` passes frame 5 byte 1 (called `infoID`/`alertID`) to
`mainInterFaceShowIndex(int)` (0x31ffc). Sub-widgets live inside
`HA2ENWidget`: `+0x420` AlarmInfo, `+0x424` TotalAVG, `+0x428` Consumption,
`+0x42c` NullInterface, `+0x430` Past50km, `+0x434` TravelTime, `+0x438`
TirePressure, `+0x43c` ADASAEB, `+0x440..0x450` telephony, `+0x454`
BatStatus, `+0x458` DrivingMileage, `+0x45c` AverageSpeed, `+0x460`
SpeedUp, `+0x464` SpeedUpWidget, `+0x468` ThemeMode.

| infoID (frame5 b1) | Result |
|---|---|
| 0 | `HA2ENTirePressureWidget` (+0x438), screen id 7 |
| 1 | `HA2ENPast50kmWidget` (+0x430), id 6 |
| 2 | `HA2ENTotalAVGWidget` (+0x424), id 3 |
| 5 | close small widget only |
| 6 | no child, id 1 |
| 8 | `SpeedUpWidget` (+0x460), id 18 |
| 9 | `HA2ENAverageSpeedWidget` (+0x45c), id 16 |
| 10 | `HA2ENTravelTimeWidget` (+0x434), id 17 |
| 11 | `HA2ENThemeModeWidget` (+0x468), id 20 |
| 0xff | `HA2ENNullInterface` (+0x42c), id 15 |
| 3, 4, 7 | no-op |

All branches return early when `m_WorkMode == 1`.

The arrow-hint labels on these cards are controlled separately by raw
`frame5.b2` (`showMenuIndex()`; any non-zero shows both arrow labels on the
tyre/trip cards). See
[17-steering-menu-and-panels.md](17-steering-menu-and-panels.md) for the full
steering-wheel menu -> frame5 -> panel-switch path.

### Still open from this pass

- Exact protocol meaning of tyre `Type` (2-bit) and `Polar` (1-bit), and
  whether psi values are pre-converted by the MCU.
- Meaning of UI->MCU write codes `0x10`/`0x20`/`0x30`.
- `infoID` (`+0x197`) has no writer found in Launcher; `onInformationMode`
  uses the raw frame5 b1 byte directly while `ProcessData_0x05` class 0
  reads `infoID` from `+0x197`. (Verified: only `informationMode` at +0x196
  is stored by `ProcessData_0x05`.)

## 5. Energy recovery (regeneration) indicator: Standard vs High

The "Standard" / "High" regeneration indicator is driven by **frame 3 byte 4
bits [1:0]** — the decoded 2-bit field `m_LedFuel` (+0x166, despite the symbol
name it is used for the energy-recovery display). `HA2ENWidget::
onMainInterfaceFirstFrameChanged` reads it raw from `srcDataBuf + 0x1c`:

| `frame3.b4[1:0]` | Icon shown |
|---|---|
| 0 | none (label `HA2ENWidget+0x2c8` hidden) |
| 1 | `LedEnergyStandard_%1.png` (text "Standard") |
| 2 | `LedEnergyLarger_%1.png` (text "High"; "Larger" is the internal BYD name) |
| 3 | Standard is drawn, then High overwrites it — net result "High" |

The `%1` suffix selects the day/night variant (`_dark.png` / `_light.png`)
from the same theme flag used for the other LED icons. The images are just
the words "Standard" and "High" (120x25 and 55x30 at WVGA); there is no
numeric regen percentage, no bar and no thresholding in the cluster. The MCU
sends the final 2-bit state.
