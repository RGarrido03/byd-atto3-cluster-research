# Feature maps: indicators, ACC/TJA/LDW, traffic signs, alarms, charge, misc

Decoded from the `SC2EMY3-SOC-1.88.00.23.06.15-(Sale1)` `/usr/bin/Launcher`
ELF (see docs 08/09 for field offsets and protocol).

## 1. Traffic-sign recognition

`HA2ENWidget::setLedTrafficSignPrompt(unsigned char)` (0x132d3c) is called from
`onledSixthFrameChanged` with raw **frame 8 byte 1** (`srcDataBuf[0x41]`,
0x13381c). The byte is a direct enum (jump table at 0x132d54, `cmp r1,#0x13`);
default and holes hide the label `[HA2ENWidget+0x1d8]`. No priority or blink.

| frame8.b1 | Asset (`IndicatorLed/`) |
|---:|---|
| 0, 10–15, >19 | hidden |
| 1 | `LedTrafficSignNoEntry.png` |
| 2 | `LedTrafficSignYield.png` |
| 3 | `LedTrafficSignRoadConstruct.png` |
| 4 | `LedTrafficSignAccident.png` |
| 5 | `LedTrafficSignTrfficjam.png` |
| 6 | `LedTrafficSignRoundabout.png` |
| 7 | `LedTrafficSignCrossroads.png` |
| 8 | `LedTrafficSignLamp.png` |
| 9 | `LedTrafficSignRain.png` |
| 16 | `LedTrafficSignSnow.png` |
| 17 | `LedTrafficSignTime.png` |
| 18 | `LedTrafficSignDistance.png` |
| 19 | `LedTrafficSignStopCar.png` |

`m_LedTraffic` (frame1 b5 bit3) → `LedTraffic.png` on `[+0x23c]` (bit set
shows, clear hides); no colour/blink variants. `m_LedTJAS` (frame1 b5 bit2) →
`LedTJAS.png` on `[+0x234]`; `LEDTJA.png` is a byte-identical unreferenced copy.

## 2. ACC / cruise / TJA / LDW

### ADAS colour semantics (vehicle observation)

The 2-bit ADAS state icons encode availability/activity, not just warning
severity. Owner-observed behaviour on the car:

| Colour | Meaning | Examples |
|---|---|---|
| Green | feature activated / actively controlling | ICC/ACC actively steering or accelerating (`LedACC.png`, `TJA_1.png`, `LDW_1.png`); green set-speed digits (`RanGreenDt*`) |
| White/gray | feature on / available, idle | ICC/ACC enabled but not currently controlling (`WLedACC.png`, `TJA_2.png`, `LDW_3.png`); gray set-speed digits (`RanGrayDt*`) |
| Orange/amber | feature unavailable / degraded | `LedACCAlert.png`, `TJA_3.png`, `LDW_2.png`; on the owner's car this appears together with the error alert “Intelligent camera is not available due to poor condition” |

These three-state rules are vehicle knowledge, not derivable from Launcher
alone. The exact alarm ID carrying the "Intelligent camera is not available
due to poor condition" message is not mapped statically yet (alarm artwork is
PNG assets). PCW/BSD/GPF warning LEDs also use yellow/orange/red variants with
their own warning meanings; do not apply the availability rule blindly to
those fields.

### ACC / cruise LEDs (`onledThirdFrameChanged` 0x119af0)

Evaluated only when `HA2ENMainWidget+0x90 == 2`. Active = show, inactive = hide.

| Field | Source | Asset |
|---|---|---|
| `m_LedACCFault` | frame1 b2 bit4 | `LedACCAlert.png` (orange: ACC unavailable/fault) |
| `m_LedCruise` | frame1 b2 bit5 | `LedCurise.png` (green; sic, asset typo) |
| `m_LedCruiseCtrol` | frame1 b2 bit6 | `LedCuriseSet.png` (green) |

`m_CRUISEcolor` has no effect on these three (fixed single PNGs).

### `m_LedACCWorkWait` (frame1 b7[1:0]) → `setLedACCWorkWait` 0x1342cc

Label `[+0x274]`, gated by `HA2ENMainWidget+0x50 == 0` and `+0x90 == 2`:

| Value | Behaviour | Vehicle meaning |
|---:|---|---|
| 0 | hide | system off / not available |
| 1 | show `WLedACC.png` (gray/white) | ICC/ACC on, but not actively controlling |
| 2 | show `LedACC.png` (green) | actively controlling (steering/ICC active) |
| 3 | no-op (unchanged) | - |

This field directly implements the observed ICC indicator rule: gray = on,
green = actively controlling the steering wheel.

No input path: Launcher has no steering-wheel/key-event decoder and sends no
ACC/ICC commands (the only I2C writes are the heartbeat and the `0x10/0x20/0x30`
UI state messages). Steering-wheel ACC set / on-off goes directly to the
vehicle/ADAS/CAN side; the cluster only receives the resulting LED/state and
speed-set display fields from the MCU.

### Speed set value (`m_CRUISESpeed`, frame4 b3) + `m_CRUISEcolor` (frame4 b0[5:4])

`onPowerSpeedFirstFrameChanged` (0x137548) reads raw frame4 b0/b3; stores
colour `(b0>>4)&3` in `[+0x80]` and speed in `[+0x90]`, calls
`setCRUISESpeedPixmap(speed)` (0x136918). Gate `+0x50 == 0`; `m_WorkMode == 1`
hides the digits. In `setCRUISESpeedPixmap`:

- if raw `srcDataBuf[0]&3 == 1` → hides labels `+0x2ac/+0x2b0/+0x2b4`;
- colour mode 0 → hide all; 1 → `RanGrayDt%1.png` (gray: set speed shown,
  feature on/idle); 2 → `RanGreenDt%1.png` (green: actively controlling);
  3 → no-op. There is no orange set-speed digit asset; `RanWhiteDt*` and
  `RanDtMinus` are unreferenced leftovers.
- digits shown as raw decimal value (0–9 units only, 10–99 tens/units,
  100–255 hundreds/tens/units), no scaling or minus sign. The value is the
  raw `frame4.b3` byte; no km/h↔mph conversion is done in Launcher (the speed
  unit setting `frame4.b0 bit0` is handled separately for the main speed).

### TJA (`m_LedTJA`, frame3 b4[5:4]) and LDW (frame3 b5[3:2])

`onPowerSpeedFifthFrameChanged` (0x135958):

- **LDW** reads raw `srcDataBuf[0x1d]` bits[3:2], cached in `[+0x418]`;
  runs before parent/workmode gates. 0 hides `[+0x288]`; 1 →
  `LDW_1.png` (green: active); 2 → `LDW_2.png` (orange: unavailable);
  3 → `LDW_3.png` (gray: on/idle).
- **TJA** reads raw `srcDataBuf[0x1c]` bits[5:4], after `+0x50==0` and
  `m_WorkMode != 1`. 0 hides `[+0x284]`; 1 → `TJA_1.png` (green: active);
  2 → `TJA_2.png` (gray: on/idle); 3 → `TJA_3.png` (orange: unavailable).
- The same handler also updates `b4 bit2 → [+0x98]`, `b4 bit3 → [+0x70]`.

## 3. Unused ACC/notice fields

The 13 state fields at `+0x21d..+0x229` (`itemNoticeTake`,
`itemEmergencyBreaking`, `itemNoticeOpenESP`, `itemNoticeReleaseEPB`,
`itemNoticeGearD`, `itemNoticeDoor`, `itemNoticeBelt`, `itemACCCanNotActive`,
`itemACCActive`, `itemACCClose`, `itemACCOpen`, `itemADAS`, `ADASID`) are
**completely unreferenced** by Launcher: no reader, no writer, no raw access
(scan of all code for displacement 0x21d..0x229 and symbol addresses found
nothing; `ProcessData_0x05` writes up to +0x20e; ADAS widget reads raw frame5
b1..b7 instead). Dead/vestigial protocol fields in this build.

## 4. Frame 0x01 indicator LED bitmap (complete)

Raw frame1 bytes b0..b7 = `srcDataBuf+0x08..0x0f`; handlers
`HA2ENWidget::onledFirstFrameChanged` (0x118c28) .. `onledEightthFrameChanged`
(0x134a20). Gates: `HA2ENMainWidget+0x50 == 0` (screen id) for all; some blocks
only run when `+0x90 == 2` (a value read in `HA2ENMainWidget::showEvent` from an
`ioctl(0x4004aa00)` on `/dev/ark_i2c_mcu`, clamped to 1 or 2). No UI blink
timer: **turn signals and LEDs are plain visibility** — the MCU must toggle
bits for blinking (read at 20 Hz).

| Frame1 byte.bit | Field | 0 | Set -> asset (`IndicatorLed/`) | Notes |
|---|---|---|---|---|
| b0.0 | m_LedFar | hide | `LedHeadlight.png` | |
| b0.1 | m_LedAllWeather | hide | `LedAllweather.png` | |
| b0.2 | m_LedFrontFog | hide | `LedFrontfog.png` | |
| b0.3 | m_LedTUL | hide | `LedTUL.png` | left turn (MCU-driven blink) |
| b0.4 | m_LedMud | hide | `LedMud.png` (+ hides `LedNomal`) | `+0x90==2` |
| b0.5 | m_LedSand | hide | `LedSand.png` (+ hides `LedNomal`) | `+0x90==2` |
| b0.6 | m_LedSnow | hide | `LedSnow.png` (+ hides `LedNomal`) | `+0x90==2` |
| b0.7 | m_LedTUR | hide | `LedTUR.png` | right turn |
| b1.0 | m_LedAFS | hide | `LedAFS.png` | |
| b1.1 | m_LedLittle | hide | `LedLittle.png` | |
| b1.2 | m_LedTotal | hide | `LedTotal.png` | |
| b1.3 | m_LedRearfog | hide | `LedRearfog.png` | |
| b1.4 | m_LedCharge | hide | `LedCharge.png` | |
| b1.5 | m_LedPBF | hide | `LedPBF.png` | |
| b1.6 | m_LedPBOH | hide | `LedPBOH.png` | |
| b1.7 | m_LedTPMS | hide | `LedTPMS.png` | |
| b2.0 | m_LedParking | hide | `LedParking.png` | |
| b2.1 | m_LedSeatBelt | hide | `LedSeatBelt.png` | |
| b2.2 | m_LedDrvPowerLimit | hide | `LedPowerLimit.png` | |
| b2.3 | m_LedSRS | hide | `LedSRS.png` | |
| b2.4 | m_LedACCFault | hide | `LedACCAlert.png` | `+0x90==2` |
| b2.5 | m_LedCruise | hide | `LedCurise.png` (sic) | `+0x90==2` |
| b2.6 | m_LedCruiseCtrol | hide | `LedCuriseSet.png` | `+0x90==2` |
| b2.7 | m_LedMainAlert | hide | `LedMainAlert.png` | |
| b3.0 | m_LedFriction | hide | `LedFriction.png` | |
| b3.1 | m_Led2Drv | ignored | no code path | asset `Led2Drv.png` unused |
| b3.2 | m_LedEPS | hide | `LedEPS.png` | |
| b3.3 | m_LedDynamoOH | hide | `LedDynamoOH.png` | |
| b3.4 | m_LedDynTPOH | hide | `LedDynTPOH.png` | |
| b3.5 | m_LedWaterOH | hide | `LedWaterOH.png` | |
| b3.6 | m_LedPowerBreak | hide | `LedPowerBreak.png` | |
| b3.7 | m_LedChargeConnect | hide | `LedChargeConnect.png` | |
| b4.0 | m_LedDischarge | hide | `LedDischarge.png` | |
| b4.1 | m_Led4Drv | ignored | no code path | asset `Led4Drv.png` unused |
| b4.2 | m_LedESPOFF | hide | `LedESPOFF.png` | |
| b4.3 | m_LedESP | hide | `LedESP.png` | |
| b4.4 | m_LedHDC | hide | `LedSlowDown.png` | |
| b4.5 | m_LedHDCFault | hide | `LedSlowDownAlarm.png` | |
| b4.6 | m_LedHDCSet | hide | `LedSlowDownSet.png` | |
| b4.7 | m_LedOilPressLow | hide | `LedOilPressLow.png` | |
| b5.0 | m_LedSVS | hide | `LedEngineFail.png` | |
| b5.1 | m_LedKey | hide | `LedKey.png` | |
| b5.2 | m_LedTJAS | hide | `LedTJAS.png` | `+0x90==2`; hidden at start if WorkMode==1 |
| b5.3 | m_LedTraffic | hide | `LedTraffic.png` | `+0x90==2`; hidden if WorkMode==1 |
| b5.4 | m_LedABS | hide both | `LedABS.png` (normal) / `LedABSUS.png` (US) | frame3 b2 bit5 = m_GBUS selects US variant; both hidden if bit=0 |
| b5.5 | m_LedBreak | hide both | `LedBreak.png` / `LedBreakUS.png` | same m_GBUS switch |
| b5.6 | m_LedCardoor | ignored | no code path | asset `LedCardoor.png` unused |
| b5.7 | m_LedOK | hide | `LedOK.png` | |
| b6.0 | m_LedECO | hide | `LedECO.png` (hides SPORT + `LedNomal`) | ECO/SPORT flame popup |
| b6.1 | m_LedSPORT | hide | `LedSPORT.png` (hides ECO + `LedNomal`) | SPORT wins if both set |
| b6.2 | m_LedEV | hide | `LedEV.png` (hides HEV + `LedEVBlue`) | |
| b6.3 | m_LedHEV | hide | `LedHEV.png` (hides EV + `LedEVBlue`) | HEV wins if both set |
| b6.5:4 | m_LedAutolamp | hide | 1 `LedAutolamp.png`, 2 `WLedAutolamp.png`, 3 `BLedAutolamp.png` | `setLedAutolamp(int)` 0x13294c; >3 unchanged |
| b6.7:6 | m_LedBSD | hide | 1 `YLedBSD.png`, 2 `LedBSD.png`, 3 hidden | `setLedbsd(int)` 0x132b9c; `+0x90==2` |
| b7.1:0 | m_LedACCWorkWait | hide | 1 `WLedACC.png`, 2 `LedACC.png`, 3 unchanged | `setLedACCWorkWait(int)`; `+0x50==0 && +0x90==2` |
| b7.3:2 | m_LedPCW | hide | 1 `LedPCW.png`, 2 `RLedPCW.png`, 3 `YLedPCW.png` | `+0x90==2`; also refreshed by `onMainInterfaceFirstFrameChanged` (0x134c54/0x134c60) outside the gate |
| b7.5:4 | m_LedAVH | hide | 1 `LedAVH.png`, 2 `LedAVHG.png`, 3 unchanged | `+0x90==2` |
| b7.7:6 | m_LedGPF | hide | 1 `LedGPF.png`, 2 `LedGPFG.png`, 3 unchanged | `+0x90==2` |

Notes:

- **ECO/SPORT popup animation**: label `HA2ENWidget+0xa0` shows
  `:/Bg/ECOFlame.png` or `:/Bg/SPORTFlame.png` for 250 ms (the +0xcc timer ->
  `hideEcoOrSportFrame` 0x11c99c); skipped when frame5 b0 == 7 (SpeedUp mode).
- **Other screen widgets** (`HA2ENChargeWidget`, `DisCharge*`, `PowerOff*`,
  `ChargingConnectionWidget`) use the same core bit→asset map but are gated by
  their own `parent+0x50` screen ids (1..9) and have small differences:
  `DisCharge*/DisChargeing/PowerOff*` add `LedAirFuel.png`; `DisCharge*` add
  `LedDippedHeadlight.png` from frame3 b5 bit4; only main handles cruise
  LEDs/TJAS/frame8 traffic prompt/OK-on-PowerOffJourney variants; non-main
  onledSecond/Third/Sixth/Seventh/Eighth gate differently.
- Leftover assets with no code path: `Led2Drv.png`, `Led4Drv.png`,
  `LedCardoor.png`, `LedFuel.png`, `LedFuelW.png`, `LedTrailerModeYellow.png`,
  `LEDTJA.png`, `RanDtMinus.png`, `RanWhiteDt0..9.png`.

## 5. ECO/SPORT, SpeedUp/race mode, traffic info, trip/consumption, VerInfo

### ECO / SPORT / EV / HEV

- Frame1 b6 bits 0–3 (`onledSeventhFrameChanged`) → `LedECO.png`, `LedSPORT.png`,
  `LedEV.png`, `LedHEV.png` (SPORT wins over ECO if both set; HEV wins over EV).
  The **normal** mode icon `LedNomal.png` is driven separately by `frame0.b2
  bit6` (`m_LedNomal`), not by frame1; ECO/SPORT hide it. So the three drive
  modes are: Normal = frame0.b2 bit6 set + frame1.b6 bits0/1 clear; ECO =
  frame1.b6 bit0; SPORT = frame1.b6 bit1 (GUI gives a Normal/ECO/SPORT combo).
- On a change into ECO/SPORT, a 250 ms popup shows `:/Bg/ECOFlame.png` /
  `:/Bg/SPORTFlame.png` (label `HA2ENWidget+0xa0`, timer +0xcc →
  `hideEcoOrSportFrame` 0x11c99c), state byte +0xd0. Suppressed while
  `HA2ENWidget+0x408 != 0` (SpeedUp mode flag, `frame5.b0 == 7`).
- ECO/SPORT car model: `frame5.b0 == 0 && b1 == 6` (class 0 infoID 6),
  `frame5.b3[1:0]` = `modeSwitch`: 0 → `ECOModel.png`, 1 → `NORMALModel.png`,
  2 → `sportModel.png`; theme dir `$theme/dark|light` from `frame4.b0 bit1`
  (`onSixthFrameDataChanged` 0x137668).
- Power progress bar: `m_PowerUnit` (frame0 b2 bit2) selects source — kW =
  `frame3.b6` (`m_PowerDataL`), HP = `frame6.b1 | frame6.b2<<8`; overload flag
  from `m_PowerFlg` (frame0 b2 bit5) with limits kW 130/170, HP 174/228.
  `setPowerProgressBarPixmap(isHP, value)` maps piecewise/non-linearly to
  `:/MainImages/MainECO/ECOL%1.png` (ECOL0..34) via `setEcolPixmap(int)`
  (0x11d5c4); only `ECOL%1` and `SocR%1` from maineco.rcc are referenced by
  Launcher (ModeSport/ECOSportBar etc are leftover assets).
- Battery % (`frame3.b0` `m_Battery`, shown only if `frame4.b0 bit7` set, 0xFF
  hides) → `SocR%1.png` with index `24*arg/100` (SocR0..23), plus percent digits.

### SpeedUp / race mode (two different widgets)

| Widget | Selected by | Data |
|---|---|---|
| `SpeedUpWidget` (+0x464, 42 ms road animation) | `informationMode == 7` (`frame5.b0`) | reads raw frame5 **class 7 payload** (not decoded by ProcessData): `b1 bit0` show/hide score sheet; `b1[4:1]` → `SpeedWord%1.png` index; `b2 + 100*b3` → 4-digit TimerWidget; `b4 | (b5[1:0]<<8)` → one of six TimeWidgets selected by `b5>>2` in {1,2,4,8,16,32} → assets `SpeedDt%1/SpeedDtDot/SpeedSec`, `TimerDt%1/TimerDtdot/TimerSec`, `SpeedWord%1/SpeedUp%1..10`; `frame4.b1` (raw) starts/stops 42 ms `SpeedUp1..10` animation; `frame6.b3` carColorType stored |
| `HA2ENSpeedUpWidget` (+0x460) | `informationMode 0 + infoID == 8` (trafficinfo "Acceleration" page) | reads `frame5.b2 bit2` only → show/hide labels; assets from `trafficinfo.rcc` (`TrafficInfoImages/`: `speedbg0.png`, `Acceleration.png`, `HA2ENDriveInfoUper/Down.png`, `AveragespeedMPH.png`) |

The six TimeWidget slots' real-world labels are image-only (`SpeedWord%1`),
not named in the binary; `0x3FF` sentinel shows `-1` digits.

### Traffic info / speed digits / trip screens

- `trafficinfo.rcc` is the trip/consumption/acceleration theme, NOT the
  traffic-sign assets. `TrfDt*` / `RanGreenDt*` / `RanGrayDt*` are in
  `indicatorled.rcc`; `RanWhiteDt*` and `RanDtMinus.png` are unreferenced.
- `m_TrfficData` (frame3 b7) → `setTrfficDataPixmap`: digits 0..199
  (`TrfDt%1.png`), >199 hides. Exact meaning (likely traffic speed sign / count)
  not stated in binary.
- `m_CRUISESpeed` (frame4 b3) + `m_CRUISEcolor` (frame4 b0[5:4]): 0 hide,
  1 gray `RanGrayDt%1`, 2 green `RanGreenDt%1` (see §2).
- Trip screens read raw frame5 bytes:
  - TotalAVG (`+0x424`): value `b6 | b7<<8`, unit `b3[7:6]` → `kWh_100km`,
    `kWh_100mi`, `HPh_100km`, `HPh_100mi`; sign `b3[5:4]`; menu `b2`;
    digits `DrvDt%1`, sentinels `0xFFFE/0xFFFF`; `/100` digit split.
  - Past50km (`+0x430`): value `b5 | b3[3:2]<<8` (10-bit); same unit/sign/menu.
  - AverageSpeed (`+0x45c`): value `b4`, unit `b3`/`m_TripUnit`,
    `Averagespeedkmh.png` / `AveragespeedMPH.png`.
  - Consumption (`+0x428`): `b3`, `b4`, `b2` menu → `AirFuelBar0..5.png` + digits.
  - TravelTime (`+0x434`): `b5 | b6<<8` → decimal time digits (`DrvDt%1`,
    `InvalidPic.png`); value read in showEvent (handler is a repaint thunk).
    16-bit only; upper bits of `TripTimeFuel` not read.
- `m_WorkMode==1` hides all gauges; theme dir dark/light = `frame4.b0 bit1`.
- Trip/consumption sub-screens (Raw class-0 `infoID`) use `frame5.b1` selector
  values 1/2/9/10/3 etc.; the main-screen ODO/Trip readout above is separate.

### Battery status / driving mileage / range / power

- `HA2ENBatStatusWidget::paintEvent`: raw `frame3.b0` (`m_Battery`, sentinels
  0 / 0xFF), colour from `frame3.b2 bit6` (`m_BatteryProgColor`); piecewise FP
  factor 1.6 (`raw>75 → (raw-75)*1.6`, 51..75 → `(raw-50)*1.6`, <=50 other);
  SPORT mode (`frame1.b6 bit1`) selects a different branch. No assets (QPainter).
- `HA2ENDrivingMileageWidget::paintEvent`: raw `frame3.b1` (`m_OilMass`) with
  same 1.6 piecewise scaling; branch selected by `frame3.b4[1:0]`
  (energy recovery mode: Standard/High/...); QPainter drawing.
- Electric range: `frame4.b2 | frame4.b0[3:2]<<8` (10-bit, `m_DrvRange_Ele`)
  with unit from `frame6.b0 bit0` (`electricOdoUnit`) → `dt60_%1.png`; sentinels
  0x3E8..0x3FD invalid, 0x3FE/0x3FF special. Oil range (`frame4.b1` /
  `frame4.b5[7:5]`) has no clear widget assignment (frame4 b1 is reused to
  start/stop the SpeedUp road animation).
- Main power value (kW/HP, see above) uses `dt60_%1` digits + overload LED.
- **Power gauge visibility:** `frame3.b4 bit2` (`m_PowerON`, misleading name)
  when **set** calls `setPowerPixmapHidden()`: the kW/HP digits, unit label and
  progress bar all disappear. It must be **0** to show the power gauge. The
  decoded fields otherwise come from `frame3.b6` (kW) or `frame6.b1 |
  frame6.b2<<8` (HP), with `frame0.b2 bit2` selecting kW/HP.
- **Trip display visibility:** `HA2ENWidget::onMainInterfaceEightthFrameChanged`
  only updates the trip readout when raw `frame6.b0 bit6` is set; otherwise it
  calls `setTripValueHidden()`. `frame0.b4[5:3]` selects ODO (0/1/2), TripA
  (3), TripB (4) and `frame0.b5..b7` is the 24-bit value. The emulator `drive`
  preset and GUI set this bit; it was not in the generated frame map (raw bit).

### ThemeMode / VerInfo / OTA / menus

- ThemeModeWidget: `showThemeIndex(int)` from `frame5.b3[1:0]`: 0 → `ScienceTheme.png`
  + `science_theme_bg.jpg`; 1 → `SimpleTheme.png` + `simple_theme_bg.jpg`;
  `2/3` keep theme image, geometry only. Menu visibility from `frame5.b2 bit2`.
- `HA2ENVerInfo onReadVer`: requires `frame5.b0 == 6` (informationMode 6);
  `b1` selects sub-page 0 (motherboard: `(b2<<8)|b3` + b4,b5,b6) or 1
  (hardware: `b2` + b4,b5,b6); all-zero hides labels. SVN version uses parent
  object fields, not frame bytes.
- `HA2ENOTAWidget::onledFirstFrameChanged`: reads raw frame1 b0 bit3/bit7
  (`m_LedTUL`/`m_LedTUR`) for `LedTUL/TUR` labels — legacy copy-paste slot,
  no OTA data path found.
- No frame-based steering-key/menu decoder found in Launcher; `m_LedKey`
  (frame1 b5 bit1) is only a key indicator icon. Steering-wheel menu actions
  arrive only as MCU frame-5 state: `b1` infoID selects the card and raw `b2`
  shows/hides its arrow hints; see
  [17-steering-menu-and-panels.md](17-steering-menu-and-panels.md).

## 6. Alarm / error messages (`HA2ENAlarmInfoWidget`)

- Trigger: `onAlarmInfo()` is called every 100 ms via `changeData()` →
  `onFrame_0x05_00Change` → alarmInfo() → `HA2ENWidget::onAlarmInfo()`
  (0x11c4ec), not on a frame edge. Requires `HA2ENMainWidget+0x50 == 0`.
- Input: **frame5.b0 == 1** (informationMode 1, alarm-info screen) and
  **frame5.b1 = alertID** (0..251). There is **no active-alarm list, priority,
  multiple-alarm cycle or timeout in Launcher** — the MCU selects one alarm at
  a time. `showAlarmInfoIcon/En/Cn` have 252-way switch tables on alertID.
- `alertID 135..139` (`0x87..0x8b`) are NOT alarms: routed to small telephony
  overlay widgets (`+0x440/+0x450/+0x44c/+0x448/+0x444`), with `b2..b4` as
  hour/min/sec for 137/138; `0xff` closes the small widget.
- Payload bytes after `b1` carry per-alarm values: `b2` speedLimit (40),
  rain interval/auto (101/102), communication date (120), anomaly hour (121),
  power kW/HP + sign (122/123), discharge percent (124), maintenance date / km
  / miles (125–129), speedOver (132), **doorStatus (134)**, **beltStatus (134)**;
  `b4` is high byte for 16-bit km/miles (126–129).
- **Door/belt special layout** (ID 134): `alarmicon134.png` + FL/FR/BL/BR
  ON/OFF icons (`FL_ON/OFF` etc according to b2 bits0..3), `BaggageSC.png`
  (bit4), `FrontHatchSC.png` (bit5); belt bits0..4 from b3 show `BeltCar.png`
  and `Belt0.png` on five seat labels. No En/Cn text for 134.
- **Yellow vs white**: only numeric digit glyphs differ — yellow
  `AlarmDtY%1.png` for IDs 40, 120/121, 132 (and small yellow digits);
  white `AlarmDt%1.png` for 122/123, 125–129; white minus `AlarmDt-.png` for
  122/123 when b3 != 0. Icons/text have no yellow variants.
- **Rain IDs 100–105**: b3/b2 pick `alarmicon100A`, `rainInterAuto1..4`,
  `rainInterM1..4`, `rainAutoIcon1..4`, `rain1..4`, `rainAuto1..4`,
  `alarmicon103A/104A/105A` etc; 100–105 map to `alarm100..105`/`rain*`.
- **Maintenance 125–129 variants**: 125 `alarm125-S` if b2<=1 else
  `alarm125`; 127 `alarm127` if b3<=1 else `alarm127M-s`; 128
  `alarm128D-s` if b2<=1 else `alarm128`; 129 selects `alarm129` /
  `alarm129D-s` / `alarm129M-s` / `alarm129DM-s` by (b2<=1,b3<=1);
  120/121 `alarm120Single`/`alarm121Single` if b2==1 else `alarm120`/`alarm121`.
- **Theme**: `frame4.b0 bit1` (`&2`) selects `AlarmInfoImages_light/` vs
  `AlarmInfoImages/` where that variant exists (78 icon IDs have light pair).
- **Language**: `HA2ENWorksThread::onLoadRcc` reads **frame6.b4**
  (`srcDataBuf+0x34`, not decoded by ProcessData_0x06) → `curLanguage` at
  0x1ceb3c / locale rcc: 1/2→zh, 3→en, 9→de,10→fr,11→es,13→pt,15→nl,16→it,
  others fall back to en(3). `showAlarmInfoEn` only for language 3;
  `showAlarmInfoCn` is the generic non-English/localized layout (nested
  language switches).
- Full 252-row ID→icon/text asset table with conditions:
  [13-alarm-map.md](13-alarm-map.md). Examples: ID0
  `alarmicon0/alarm0`; ID45 icon reuses `alarmicon44`; 124 uses
  `alarmicon56/alarm56`; 195 En light typo `_lightalarm195.png`; 67 adds
  `moof_roof_open.png`; 213 adds `check_moon_roof_system.png`.

## 7. Charge / discharge / power-off screens

### Screen selection (`onInformationMode` passes raw frame5.b1)

`HA2ENMainWidget::chargeInterfaceShowIndex(b1)` (0x32588):

| b1 | Widget (field) | Screen id |
|---|---|---|
| 0 | `HA2ENChargingConnectionWidget` (+0x18), latched via +0x5c once | 1 |
| 1/2/3 | `HA2ENChargeWidget` (+0x1c), internal type [+0x14] = 0/1/2 | 3 |
| 4 | `HA2ENChargeWaitWidget` (+0x20) | 2 |
| >4 | no-op | |

`disChargeInterfaceShowIndex(b1)` (0x329b4):

| b1 | Widget (field) | Screen id |
|---|---|---|
| 0 | `HA2ENDisChargeingConnectionWidget` (+0x2c), latched +0x5d | 6 |
| 1 | `HA2ENDisChargeWidget` (+0x30) | 7 |
| 2 | `HA2ENDisChargeEndWidget` (+0x34) | 9 |
| 3 or 4 | `HA2ENDisChargeCloseSoonWidget` (+0x38); handler reads b1 to swap `DisChargeTittle4/5` | 8 |

`powerOffInterfaceShowIndex`: 0 → `PowerOffJourneyWidget` (+0x28, screen 4),
1 → `PowerOffSmartWidget` (+0x24, screen 5). `onInformationMode` mode 4
hardcodes argument 0, so only Journey is reachable; Smart has no caller.

All `frame_0x05_B0_*` signals are emitted every 100 ms and widgets gate on
`HA2ENMainWidget+0x50` screen id. ChargeWait's `onWaitingForCharging` connects
to `informationMode()`, not a class-3 signal.

### Charge class 3 payload (frame5 b0=3)

- `b2` (`batteryCapicity`) → numeric percent (`ChageDt*`, `ChargePercent`) +
  `Battery{floor(0.8*b2)}.png` bar (79→78, 80→79 clamp).
- `b3[0]` (`predictTime`) → `ReTime`/`Calculate` indicator.
- `b3[1]` (`powerSymbol`) → power sign (`DrvDtMinus`).
- raw power = `(b3>>4)<<8 | b4` (12-bit; note ProcessData decodes only
  `b3[7:6]` as chargePowerH, mismatch) → ChargePower digits/icon
  (`ChargeHP`/`ChargekW`, `PowerUnit_HP/KW`).
- `b5`,`b6` → predict hour/min digits (`RetimeDt%1`).
- `b7` (`chargeWarmPrompt`) → `Reminder0..7` in Charge/ChargeWait, `0..9` in
  ChargingConnection.
- `b1==4` plan fields: `b3[1:0]` chargingPlan, `b3[3:2]` today/tomorrow,
  `b3[7:4]` month (note decoded `chargeStartMonth` came from frame3 b7[7:4] —
  ChargeWait reads raw frame5.b3[7:4] as month), `b4` date, `b5` hour, `b6`
  minute → ChargeWait Today/Tomorrow/date + `RetimeDt%1`.

### Power-off class 4 payload (frame5 b0=4)

`PowerOffJourneyWidget` reads `b1` as a **bitmask** selecting which values are
shown: bit0 → driveTime = `b2|b3<<8`; bit1 → mileage = `b4|b5<<8`; bit2 →
consumption = `b6|b7<<8`. `PowerOffSmartWidget` (unreachable) shows
`Reminder0/1` for b3==0/1 and all three 16-bit values. Units from
`frame0.b2 bit3`: `EleBkm`/`EleBmiles`/`EleBMi`/`EleBkWh`/`EleBHph`.

### Discharge class 5 payload (frame5 b0=5)

- `b2` (`batteryCapicity`) → numeric percent (`ChageDt*`) + `Battery*.png`.
- `b7` (`dischargeWarmPrompt`) → 0→`Reminder10`, 1→`Reminder11`.
- `b5/b6` passed as combined `(b6<<8)|b5` to `setValuePixmap` on
  DisChargeWidget/End/CloseSoon; decoded discharge power fields are unused;
  the `remainDischargeTime` reader appears dead.
- Raw `frame4.b7` `m_SafeSOC` → SafeSOC percent (ChargeWidget type0/ChargeWait/
  Smart); frame4 plan fields → `setplanValuePixmap`; frame0.b2 bit2 power unit
  (ChargeHP/kW etc), bit3 trip unit.

### Ambiguities

- Charge power UI uses 12 bits `b3[7:4]<<8|b4` while ProcessData decodes only
  `b3[7:6]`; month source differs between frame3/raw frame5; discharge UI
  combines b5/b6 as a 16-bit value though symbols call them hour/minute.
  Semantics of these need live confirmation.
