# Steering-wheel menu button and info panel switching

This document explains how the cluster moves from the normal screen to the tyre
pressure card, shows the up/down arrow hints on a second menu press, and
switches between the other info cards (efficiency, average speed, travel time,
etc.). All claims below are from the unstripped `Launcher` ELF unless marked
otherwise.

## Short answer

The display app never receives or decodes a steering-wheel key event. It has no
keyboard/input handler and reads no input device. The cluster MCU handles the
steering-wheel button and encodes the result into the periodic **frame 5**
payload:

- `frame5.b0` = `informationMode` (`0` = normal driving/cluster screen),
- `frame5.b1` = `infoID` card selector (`0` = tyre pressure card, ...),
- `frame5.b2` = raw menu/arrow flag for the info screens.

`Launcher` polls frames `0x00` and `0x02..0x06` every 100 ms (frame `0x01`
is polled with `0x08` by the separate 50 ms LED timer), dispatches `frame5.b1`
to `HA2ENMainWidget::mainInterFaceShowIndex(int)`, and shows/hides the two
small arrow `QLabel`s from raw `frame5.b2`.

So the display-side mechanism is simply: **MCU turns the key action into
frame-5 state; Launcher renders that state on its next 100 ms poll.** The MCU
is the state machine that remembers the selected card, not Launcher.

```mermaid
sequenceDiagram
  participant SW as Steering-wheel menu / arrow buttons
  participant MCU as Cluster MCU (CAN <-> I2C)
  participant WT as HA2ENWorksThread
  participant MW as HA2ENMainWidget::onInformationMode()
  participant TP as HA2ENTirePressureWidget
  participant CARD as Info card widget

  SW->>MCU: physical key action (outside Launcher)
  Note over MCU: MCU updates frame5 b0/b1/b2
  loop every 100 ms
    WT->>MCU: I2C ReadFrame 0x00, 0x02..0x06 + heartbeat write
    MCU-->>WT: 8 data bytes + checksum per frame
    WT->>WT: changeData() emits poll signals
    WT-->>MW: informationMode()
    MW->>CARD: mainInterFaceShowIndex(frame5.b1)
    WT-->>TP: frame_0x02_Changed()
    TP->>TP: showMenuIndex(frame5.b2)
    Note right of TP: b2 != 0 -> show both<br/>arrows; b2 == 0 -> hide both
  end
```

## 1. Why there is no steering-key input in Launcher

Evidence that `Launcher` itself never sees a steering-wheel key:

- No custom class defines `keyPressEvent`/`keyReleaseEvent`; the only matching
  symbols are imported `QWidget::keyPressEvent(QKeyEvent*)` /
  `keyReleaseEvent(QKeyEvent*)` base stubs with no callers. No `QKeyEvent`
  accessor (`key()`, etc.) is imported or called.
- No `/dev/input*`, evdev, or similar input device string exists in the
  binary; the only char/block device strings are `/dev/i2c-0..2`,
  `/dev/ark_i2c_mcu`, `/dev/ark_jpeg`, `/dev/xs508`, and `/dev/sd` /
  `/dev/mmcblk`. Only `Instrument*`/`I2cRequest` touch `/dev/i2c-0` (MCU,
  address `0x77`).
- The only Qt event-handler override found in app code is
  `MessageBox::mouseReleaseEvent`, unrelated to the cluster cards.
- The arrows are plain child `QLabel`s (`HA2ENDriveInfoUper.png` and
  `HA2ENDriveInfoDown.png`), not buttons; no mouse/touch handler is attached
  to them. They are purely visual hints telling the driver that the
  steering-wheel up/down buttons can now choose another card.
- `m_LedKey` (frame 1 bit `b5[1]`, `LedKey.png`) is just an indicator icon,
  not a key decoder.

Physical steering-wheel buttons therefore reach the cluster only through the
vehicle network / cluster MCU path (`MCU` is the CAN gateway; the ARK display
board has no separate serial/network link to the head unit). The exact CAN or
LIN message on the car side is outside this binary and would have to be
confirmed with a CAN capture or MCU firmware.

## 2. Polling and signal fan-out (why state updates quickly)

`HA2ENWorksThread::onStartReadI2C()` (`0x3372c`) reads frames `0x00` and
`0x02..0x06` (frame `0x01` is fetched separately by the 50 ms LED timer),
sends the `id 0` heartbeat write, and calls the `changeData()` signal at the
end of every 100 ms cycle.

`HA2ENWorksThread::executeAllConnect()` (`0x334f4`) connects `changeData()` to
the thread's own handlers, including:

- `onInformationMode()` -> emits `informationMode()` to `HA2ENMainWidget`
- `onFrame_0x05_Changed()` -> emits all `frame_0x05_B0_x_Changed()` signals
- `onFrame_0x02_Changed()` -> emits `frame_0x02_Changed()`

**Despite the names, these signals are emitted on every poll, not only when a
byte changes.** Each handler reads the current raw bytes from
`srcDataBuf` (`0x1cec6c`). That is why a change in `frame5.b2` alone is enough
to make the arrows appear or disappear within at most 100 ms.

## 3. Card selection: `frame5.b0` + `frame5.b1`

`HA2ENMainWidget::onInformationMode()` (`0x32bd8`) reads raw
`frame5.b0` (`srcDataBuf+0x28`) and `frame5.b1` (`srcDataBuf+0x29`). For
`b0 == 0` (normal cluster screen) it calls
`mainInterFaceShowIndex(frame5.b1)` (`0x31ffc`) every poll.

`mainInterFaceShowIndex` checks the current sub-screen id stored at
`HA2ENWidget+0x14` (skips if already showing that id), checks `WorkMode != 1`,
calls `closeSmallWidget()` (`0x117e14`, hides all info child widgets), sets
the new sub-screen id, and shows the target widget.

| `frame5.b1` (`infoID`) | Widget shown (`HA2ENWidget` field) | Sub-screen id | Notes |
|---:|---|---:|---|
| 0 | `HA2ENTirePressureWidget` (+0x438) | 7 | first menu press lands here |
| 1 | `HA2ENPast50kmWidget` (+0x430) | 6 | efficiency card |
| 2 | `HA2ENTotalAVGWidget` (+0x424) | 3 | total average consumption |
| 5 | none, `closeSmallWidget()` only | 0 | likely closes the info card |
| 6 | none, keeps base cluster | 1 | no child widget shown |
| 8 | `HA2ENSpeedUpWidget` (+0x460) | 18 | traffic-info acceleration page |
| 9 | `HA2ENAverageSpeedWidget` (+0x45c) | 16 | average speed |
| 10 | `HA2ENTravelTimeWidget` (+0x434) | 17 | travel time |
| 11 | `HA2ENThemeModeWidget` (+0x468) | 20 | theme mode |
| 0xff | `HA2ENNullInterface` (+0x42c) | 15 | blank/placeholder info screen |
| 3, 4, 7 | nothing (no-op) | — | |

`HA2ENConsumptionWidget` (+0x428) exists in the widget tree but is not selected
by `mainInterFaceShowIndex`; its only external reference is `closeSmallWidget`.

The `WorkMode` check (`raw frame0.b0 & 3 == 1`) makes all these info cards
unreachable in the off/charging path.

## 4. What the two menu presses do

Static reconstruction of the observed behaviour:

1. **First menu press while driving (`frame5.b0 == 0`):** the MCU changes
   `frame5.b1` from the normal value to `0`. On the next poll,
   `mainInterFaceShowIndex(0)` hides the previous child and shows
   `HA2ENTirePressureWidget`.
2. **Second menu press (tyre card stays selected):** the MCU sets
   `frame5.b2` to a non-zero menu-active value while keeping `frame5.b0 = 0`
   and `frame5.b1 = 0`. The tyre widget's slot runs on every poll, reads raw
   `frame5.b2`, and calls `showMenuIndex(b2)`.
3. **Up/down arrow selection:** the two labels appear at the top and bottom of
   the tyre card. The steering-wheel up/down buttons are handled by the MCU,
   which changes `frame5.b1` to the next/previous card id (for example 1, 2,
   9, 10, 11, ...). Launcher simply receives the new `infoID` and switches the
   widget; there is no next/previous list in Launcher.

`showMenuIndex(int)` (for example `HA2ENTirePressureWidget::showMenuIndex(int)`
at `0x3fda0`) treats its argument as a boolean:

- argument != 0 -> both arrow labels visible (`setVisible(1)`),
- argument == 0 -> both arrow labels hidden.

The arrow labels are created in each card widget's constructor and filled in
its `showEvent`:

- tyre card (`HA2ENTirePressureWidget` fields `+0x194`/`+0x198`):
  `:/MainImages/TrafficInfoImages/HA2ENDriveInfoUper.png` (top) and
  `HA2ENDriveInfoDown.png` (bottom), light variants from
  `TrafficInfoImages_light` when `frame4.b0 bit1` is set.

`HA2ENDriveInfoUper.png` is the actual resource name (sic, one `p`).

## 5. Which byte/bit shows the arrows on each card

All arrow logic reads raw `frame5.b2` (`srcDataBuf+0x2a`), never a
`ProcessData_0x05` decoded field. There is no fixed bitfield definition for
`frame5.b2` in `ProcessData`; each widget tests it directly:

| Card / `infoID` | Handler that reads `frame5.b2` | Test | Signal connection in `HA2ENMainWidget` ctor |
|---:|---|---|---|
| 0 TyrePressure | `onFrame_0x02_Changed()` (`0x57544`, connected to `frame_0x02_Changed()` at `0x312c8`) | whole b2: `!= 0` shows, `== 0` hides | connected |
| 1 Past50km | `on_Frame_0x05_B0_0_Changed()` (`0x3ce24`) | whole b2 `!= 0` | connected at `0x31388` |
| 2 TotalAVG | `on_Frame_0x05_B0_0_Changed()` (`0x38048`) | whole b2 `!= 0` | connected at `0x31338` |
| 0xff NullInterface | `on_Frame_0x05_B0_0_Changed()` (`0x13f368`) | whole b2 `!= 0` | connected at `0x31360` |
| 9 AverageSpeed | `on_Frame_0x05_B0_0_Changed()` (`0x39ef4`) | whole b2 `!= 0` | connected at `0x313d8` |
| 10 TravelTime | `showEvent()` (`0x20acc`) calls `showMenuIndex(frame5.b2)`; its `on_Frame_0x05_B0_0_Changed()` (`0x1da08`) is just a tail-call to `QWidget::repaint()` | whole b2 `!= 0` when shown | connected at `0x313b0` for repaint only |
| 8 HA2ENSpeedUpWidget | `on_Frame_0x05_B0_0_Changed()` (`0x3a298`) | `ubfx b2, #2, #1` (`b2 & 4`) | **not connected** in this build |
| 11 ThemeMode | `on_Frame_0x05_B0_0_Changed()` (`0x1d5d8`) | `b2 & 4` | **not connected** in this build |
| — Consumption (+0x428) | `on_Frame_0x05_B0_0_Changed()` (`0x3e4fc`) | `b2 & 4` | **not connected**; widget not selectable anyway |

Consequences / static observations:

- The tyre card (and trip cards 1/2/9) checks the whole byte, so any non-zero
  `frame5.b2` makes arrows appear. A value of `0x04` (bit 2 set) satisfies
  both the reachable-card whole-byte checks and the `b2 & 4` checks found in
  the Acceleration/Theme/Consumption handlers, so `b2 = 0x04` is a good
  candidate for the MCU's "menu arrows" flag; the exact byte value still
  needs live/emulator confirmation.
- The slot named `onFrame_0x02_Changed()` on the tyre widget is a naming
  oddity: its signal is emitted every 100 ms from the normal poll and the slot
  reads diagnostic/theme fields plus raw `frame5.b2`, so arrow updates do not
  depend on frame 2 data actually changing.
- The menu selection is visible in the UI only because `mainInterFaceShowIndex`
  maps distinct `frame5.b1` values to widgets. Nothing in Launcher's code
  computes "next card" from a button; that ordering lives in the MCU.
- `HA2ENMainWidget` ctor is the only place with `frame_0x05_B0_0_Changed()`
  connections to these widgets (`0x312bc..0x313d8`), and only five are wired
  (tyre uses the separate `frame_0x02_Changed()` connection). The
  ThemeMode/HA2ENSpeedUpWidget/Consumption handlers are present in the binary
  but have no connect call in this build; do not rely on those three updating
  their arrow hints dynamically.

## 6. What remains outside the Launcher binary

These need an MCU/CAN capture or live test (or the emulator by injecting frame
5 states directly):

- Which steering-wheel/CAN/LIN message the cluster MCU consumes for the menu
  and up/down keys, and how it stores the selected card index.
- The exact `frame5.b2` value/bit the MCU writes when entering/leaving the
  arrow-hint mode, and whether it changes on any other event (e.g. alarm or
  ADAS overlays).
- Whether `infoID` 5 and 6 are the MCU's "back to base cluster" values or
  something else; only their Launcher mapping is known here.
- Physical confirmation that tyre card is selected by `frame5.b1 == 0` when
  the menu key is pressed (the static code path is proven; the MCU output is
  inferred from the observed UI behaviour).


## Emulator support

The QEMU emulator exposes this mechanism in its tkinter **Drive** tab (with the
ADAS overlay off): **Info card** selects `frame5.b1`, **Menu arrow hints** sets
`frame5.b2=0x04`, and **Show ADAS overlay** toggles `frame5.b0` between `0`
(normal cluster/cards) and `2` (ADAS overlay; `b1=alertID`, `b2` ADAS flags).
CLI presets `tyres` (`b0=0,b1=0,b2=0`) and `tyres_menu`
(`b0=0,b1=0,b2=0x04`) reproduce the first and second steering-wheel menu
presses. See [16-emulator.md](16-emulator.md).
