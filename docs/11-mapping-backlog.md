# Remaining UI mapping backlog

> **Status update:** all static items in this backlog have now been decoded — see [12-feature-maps.md](12-feature-maps.md) and [13-alarm-map.md](13-alarm-map.md). The list below is kept as the original checklist; only live/bench verification items remain open.

Status after the frame map (doc 08), timing/writes/state machine (doc 09),
ADAS (doc 10). "Known" = field bits + asset names located; "to decode" = the
value->asset/conditional logic in the Launcher still needs a pass.

## Traffic-sign recognition

| Item | Where | Assets | Status |
|---|---|---|---|
| TSR prompt icon | **frame 8 byte 1** (`srcDataBuf[0x41]`), read in `onledSixthFrameChanged`, passed to `HA2ENWidget::setLedTrafficSignPrompt(unsigned char)` (0x132d3c, 1808 bytes) | `indicatorled.rcc`: `LedTrafficSignAccident/Crossroads/Distance/Lamp/NoEntry/Rain/RoadConstruct/Roundabout/Snow/StopCar/Time/Trfficjam/Yield.png` | To decode: byte value (or bits?) -> sign asset, on/off/hide |
| TSR feature indicator | `m_LedTraffic` = frame1 b5 bit3 -> `LedTraffic.png` | same | simple on/off; check if colour/blink matters |

## Turn signals / indicator LEDs (frame 1)

- `m_LedTUL` = frame1 b0 bit3, `m_LedTUR` = frame1 b0 bit7 -> `LedTUL.png` /
  `LedTUR.png`.
- The whole frame 1 is a 64-bit LED bitmap decoded to `m_Led*` fields in doc 08
  (headlight, fog, AFS, ABS, ESP, TPMS, seat belt, doors, PCW/BSD colour
  variants `W*/Y*/R*Led`, AVH/AVHG, GPF/GPFG, slow-down, etc.). Asset names are
  in `indicatorled.rcc` (`Led*`, `W*`, `Y*`, `B*`, `R*`, `TJA_1..3`, `LDW_1..3`).
- LED handlers are `HA2ENWidget::onledFirstFrameChanged()` ...
  `onledEightthFrameChanged()`, each reading one raw frame1 byte from
  `srcDataBuf+8..0xf`.
- To decode: per-bit asset mapping (incl. colour variants and blinking /
  `onTimeOut` behaviour). Turn signals specifically: verify whether blinking
  is driven by MCU bits or a UI timer.

## ADAS / ACC / TJA / LDW / cruise

Known fields:

| Field | Source | Known asset(s) |
|---|---|---|
| `m_LedCruise` (cruise active), `m_LedCruiseCtrol` (cruise control), `m_LedACCFault` | frame1 b2 bits 5, 6, 4 | `LedCurise.png` (typo in asset), `LedCuriseSet.png`, `LedACC.png`, `WLedACC.png`, `LedACCAlert.png` |
| `m_LedACCWorkWait` (2 bits) | frame1 b7[1:0] | ACC wait icon(s) |
| `m_LedTJA` (2 bits), `m_LedTJAS` | frame3 b4[5:4], frame1 b5 bit2 | `TJA_1..3.png`, `LEDTJA.png`, `LedTJAS.png` |
| `m_CRUISEcolor` (2 bits) | frame4 b0[5:4] | colour variant of cruise icon |
| `m_CRUISESpeed` (8 bits) | frame4 b3 | `HA2ENWidget::setCRUISESpeedPixmap(int)` (0x136918) digit renderer |
| `m_LedPCW`, `m_LedBSD`, `m_LedAVH`, `m_LedGPF` (2 bits each) | frame1 b7[3:2], b6[7:6], b7[5:4], b7[7:6] | `LedPCW/WLedPCW/YLedPCW/RLedPCW`, `LedBSD/YLedBSD`, `LedAVH/LedAVHG`, `LedGPF/LedGPFG` |
| LDW icon | frame3 b5 bits [3:2] (`onPowerSpeedFifthFrameChanged`) | `LDW_1..3.png` |
| ACC msg items | `itemACCActive`, `itemACCOpen`, `itemACCClose`, `itemACCCanNotActive`, `itemADAS`, `ADASID` | state fields +0x224..+0x229 (no frame-map write yet; from a class-1 alert/other message) |

To decode: value/enum -> asset and colour rules for the 2-bit LED fields,
`setCRUISESpeedPixmap` layout/digits, colour value meaning, TJA states,
`itemACC*` message source and what they draw.

## Error / warning messages (alarm info)

- `HA2ENAlarmInfoWidget` uses `alarminfo.rcc` assets: hundreds of
  `alarm0..alarm251.png`, `alarmicon0..alarmicon251.png`, yellow/light variants
  (`*Y*`, `_light`, `*Single`, `*M-s`, `*D-s`), `Belt0..4`, `BeltCar`,
  `AlarmDt*` / `AlarmDtY*` digits, `AlarmMinus`.
- Entry points: `HA2ENWidget::onAlarmInfo()` (0x11c4ec) reads raw frame5 b1
  (`0x29`), `HA2ENAlarmInfoWidget::showAlarmInfoIcon()` (0x63cb8, ~90 KB
  switch), `showAlarmInfoEn()`, `showAlarmInfoCn()`, plus
  `setValuePixmap`, `setValuePixmapYellow`, `setenValuePixmap*`,
  `setAlarmSpeedValuePixmap`.
- To decode: the alarm ID input protocol (which frame/bytes/bitmap; list order
  and priority; yellow vs white variant rules; single/multiple layout,
  language branches, timeout), and the alarm-ID -> asset mapping table
  (generated code, can be extracted programmatically).

## Other UI areas still to map

- **Drive modes / energy screens**: `m_LedECO`, `m_LedSPORT`, `m_LedEV`,
  `m_LedHEV` (frame1), ECO/SPORT flame animations (`ECOFlame/SPORTFlame`,
  `MainECO/ECOL*`), energy-flow screens, `maineco.rcc`, `bg.rcc`
  (`EleBackBG`, `SpeedUpBGL`). `SpeedUpWidget` (frame5 class 7? reads b1..b6
  for 0-100 times etc.).
- **SpeedUp mode**: `SpeedUpWidget`/`HA2ENSpeedUpWidget` (informationMode 7);
  race-timer fields, `AccelerationTimer`, `RoadAnimation` (42 ms).
- **Traffic info**: `trafficinfo.rcc`, `m_TrfficData` (frame3 b7), `TrfDt*` /
  `Ran*Dt*` digits.
- **Charge / discharge / power-off screens**: fields for frame5 classes 3/4/5
  are decoded by name in doc 08; screen layouts & `chargeInterfaceShowIndex` /
  `disChargeInterfaceShowIndex` / `powerOffInterfaceShowIndex` state tables are
  only partially mapped.
- **Trip / consumption screens**: `totalAVG`, `Past50km`, `TravelTime`,
  `AverageSpeed`, `Consumption`, `Battery`/`DrivingMileage`; many fields named
  in frame map; display logic not individually decoded.
- **Theme mode screen**, `HA2ENVerInfo`, `HA2ENOTAWidget`, telephone widgets
  (BT/media/DBus), menus (`MenuView`?) and `MessageBox` popups.
- **Live checks**: field semantics/units on real car, heartbeat/write code
  meanings (`0x10/0x20/0x30`), SD-card update layout, framebuffer/backlight,
  input (touch/steering keys).

## Suggested order

1. Frame1 LED bitmap -> asset table (mostly mechanical, covers turn signals +
   many warnings).
2. ACC / TJA / LDW / cruise-speed fields.
3. Traffic-sign byte decode (frame 8 b1).
4. Alarm/error-message ID table (`HA2ENAlarmInfoWidget`).
5. Charge/discharge/power-off & ECO/SPORT screens.
6. Bench/live verification.
