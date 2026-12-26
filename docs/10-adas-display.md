# ADAS / AEB display: what comes from the MCU

Short answer: the cluster does **not** compute distance or warning levels. The
MCU sends small discrete enums and the Launcher copies them straight to the
asset number (a switch table, no thresholds, no unit math).

## Source

`HA2ENADASAEBWidget::on_Frame_0x05_B0_2_Changed()` (0xb48ec) only runs while
`informationMode == 2` (raw frame 5 byte 0). It reads frame 5 bytes `b1..b7`
straight from `Protocol_ST::Sys::srcDataBuf + 0x29..0x2f` and calls the UI
helpers; the fields are the class-2 payload decoded in
[08-mcu-frame-map.md](08-mcu-frame-map.md):

| Frame 5 | Field (symbol) | Meaning in the ADAS widget |
|---|---|---|
| b1 | `alertID` | 1..9: show `ADASAlarm%1.png` text alarm (0 hides). 10: takeover path `showTakeOverState(10)` -> `AEB.png`; 11 -> `Taken1.png`. |
| b2 bit0 | `itemTimeDistace` | enable flag for the time-interval icon (`TimeDis*`) |
| b2 bit1 | `itemDistance` | enable flag for the distance/vehicle zone (`Distance*`) |
| b2 bit2 | `itemLDW` | not read by this widget (LDW icon elsewhere is driven from frame 3 byte 5 bits [3:2], `LDW_%1.png`) |
| b2 bit3 | `itemNoticeTakeOrient` | not read by this widget |
| b2 bit4 | `itemOverAccelent` | 1: show `Override.png` overlay (`showCar0State(1)`), 0: normal (`showCar0State(0)`) |
| b3 | `itemFrontTimeDis` | `showTimeInterval(value=b3, enable=b2 bit0)`: 0..3 -> `TimeDis1..4.png`; 4 -> hide; >4 ignored |
| b4 | `itemFrontDis` | `showDistantInterval(value=b4, enable=b2 bit1)`: 0..3 -> `Distance0..3.png`; 4 -> hide; >4 ignored |
| b5 | `itemLeftCarLine` | `showLeftLine`: 0..3 -> `L0..L3.png`; 4 -> hide; >4 ignored |
| b6 | `itemRightCarLine` | `showRightLine`: 0..3 -> `R0..R3.png`; 4 -> hide; >4 ignored |
| b7 | `itemCarHead` | `showCarHead`: 0/4 centre; 1 shift ego-car sprite left; 2 shift right; 3 hide ego car; >4 ignored |

`showDistantInterval` / `showTimeInterval` first check the enable flag: if it
is not `1`, the whole label (`[widget+0x2c]` / `[widget+0x34]`) is hidden.

## Asset value mapping (verified against the PNGs)

**Vehicle distance / warning zone** (`Distance0..3.png`, 128x105/136x105 etc.):

| Value (`b4`) | Asset | Look |
|---|---|---|
| 0 | `Distance0.png` | red zone under the car (close warning) |
| 1 | `Distance1.png` | orange zone (medium) |
| 2 | `Distance2.png` | green zone (far) |
| 3 | `Distance3.png` | ego car only, no coloured zone (small grey car) |
| 4 | - | hidden |

**Lateral lane lines** (`L*.png` left, `R*.png` right):

| Value (`b5`/`b6`) | Asset | Colour |
|---|---|---|
| 0 | `L0.png` / `R0.png` | grey |
| 1 | `L1.png` / `R1.png` | green |
| 2 | `L2.png` / `R2.png` | orange |
| 3 | `L3.png` / `R3.png` | red |
| 4 | - | hidden |

**Time interval** (`TimeDis1..4.png`, 64x96): `b3` 0..3 selects `TimeDis(b3+1)`.
Dark/light variants of `ADASAlarm`, `Override` and `TimeDis` are chosen from
frame 4 byte 0 bit1 (the same day/night flag used for the theme: `dark` vs
`light`; `ADASImages` vs `ADASImages_light`).

**Ego car sprite** (`Car0.png`, 100x95 at 0x95,0x56..0xf8,0xb4):
`b7 == 1` moves it left to x 0x83..0xe6, `b7 == 2` moves it right to x
0xa8..0x10b (same y and size), `b7 == 3` hides it, `0`/`4` are the default
position.

## Colour semantics for status icons (separate from zone colours)

Owner-observed vehicle semantics for the **ADAS status icons** (ICC/ACC
indicator, TJA, LDW, set-speed digits): green = activated/actively
controlling, white/gray = on/available but idle, orange/amber = unavailable or
degraded (typically accompanied by the "Intelligent camera is not available
due to poor condition" alert). See
[12-feature-maps.md §2](12-feature-maps.md#2-acc--cruise--tja--ldw). This is
distinct from the distance-zone red/orange/green values below, which are
proximity-warning levels; whether the orange lane-line value (`L2`/`R2`) also
means unavailable/degraded lane detection is not confirmed yet.

## Where thresholds would be

There are none in the cluster: the comparisons in the handler are only
`value == 1`, `value <= 4` switch-table bounds and equality cases; there is no
distance number, speed, time-to-collision or scaling arithmetic anywhere in
`HA2ENADASAEBWidget`. The ADAS camera / domain ECU (or MCU firmware) must be
the one turning real distances into these 0..3 levels before the MCU puts them
in I2C frame 5. The Launcher receives final display states ("red zone",
"orange lane", "alarm id", etc.) verbatim from the MCU.


## Normal / no-alert state (combined with the main cluster)

`informationMode=2` is not a separate full-screen page: the main cluster
(speed, range, gear, power, clock, temperature, background) stays visible and
the ADAS widget replaces the tyre-pressure sub-page with the lane/ego-car/
distance/time overlay. `alertID=0` hides the alarm text and AEB/takeover icon;
with `b2` bits 0 and 1 set and `b3/b4/b5/b6/b7` selecting the time gap, green
distance zone, green lanes and centred ego car this is the **normal ADAS
view**. `alertID=1..9` adds the text alarm icons, 10 = AEB, 11 = takeover.

Because the original Launcher only runs the ADAS widget handler while
`informationMode == 2`, the real MCU switches frame5 to mode 2 when ACC/ADAS is
active (which is why the ADAS overlay only appears with ACC on). The emulator's
`drive` preset and GUI Drive tab force `frame5 = [2, 0, ...]` to show Drive +
normal ADAS together; toggling "Show ADAS overlay" off returns to
`informationMode=0` (plain driving page, tyre-pressure sub-page).
