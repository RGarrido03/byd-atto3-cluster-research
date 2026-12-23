# MCU timing, UI->MCU writes, and the screen state machine

Everything below was extracted statically from the unstripped
`/usr/bin/Launcher` ELF (symbols, vtables, Qt string literals and timer
set-up). Addresses are from the `SC2EMY3-SOC-1.88.00.23.06.15-(Sale1)` build.

## 1. Polling and timers

The MCU link is driven by two independent timers in `HA2ENWorksThread` and
`HA2ENMainWidget`:

| Timer | Object | Interval | Starts in | Fires | Action |
|---|---|---|---|---|---|
| Main frame poll | `QTimer` at `HA2ENMainWidget+0x4c` | **100 ms** (10 Hz) | `HA2ENMainWidget::onRegisterResourceFinish()` (`QTimer::start(0x64)`) | `HA2ENMainWidget::onTimeOut()` → signal `startReadFrameData()` → slot `HA2ENWorksThread::onStartReadI2C()` | reads frames `0x00`..`0x06` via `Instrument::ReadFrame`, sends the 9-byte write `id 0`, calls `changeData()` |
| LED/extra poll | `QTimer` at `HA2ENWorksThread+0x08` | **50 ms** (20 Hz) | `HA2ENWorksThread::onLoadRcc()` after theme resources are loaded (`QTimer::start(0x32)`) | `HA2ENWorksThread::onLedTimer()` | reads frame `0x01` and frame `0x08`, then emits `ledDataChanged()` (connected to dozens of widget slots in `HA2ENMainWidget`'s constructor) |

Other timers found in the UI (not MCU transport):

- `RoadAnimation` QTimer: 42 ms (~24 fps) `updateEvent()` – the only real
  frame-by-frame animation timer.
- `HA2ENWidget` constructor creates two timers: 2000 ms → `hideGearChangedUi()`
  and 250 ms → `hideEcoOrSportFrame()`.
- `LauncherPrivate::initializeHandShakeTimer()` creates a 20 ms QTimer
  connected to a `Launcher` timeout slot (separate from the MCU poll).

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
