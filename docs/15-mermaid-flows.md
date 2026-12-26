# Mermaid diagrams: flows and state machines

All diagrams are drawn from the decoded `SC2EMY3-SOC-1.88.00.23.06.15-(Sale1)`
Launcher behaviour (docs 08–14).

## 1. System / data-flow overview

```mermaid
flowchart LR
  subgraph VEH["Vehicle side"]
    ECUS["ADAS / ACC / BCM ECUs<br/>CAN network"]
    MCU["Cluster MCU<br/>CAN ↔ I2C gateway"]
    ECUS -->|CAN| MCU
  end
  subgraph CL["Driver display board (ARK1680 Linux)"]
    subgraph APP["Launcher (Qt4 Widgets)"]
      POLL["HA2ENWorksThread<br/>100 ms poll: frames 0x00–0x06"]
      LEDPOLL["onLedTimer<br/>50 ms poll: frames 0x01, 0x08"]
      DEC["ProcessData_0x00..06<br/>decoded state @ 0x1cec68"]
      WID["HA2ENMainWidget / HA2EN* widgets"]
      WR["I2C writes<br/>heartbeat + id1 0x10/0x20/0x30"]
    end
    FB["DirectFB → /dev/fb0 800×480"]
    RCC["Theme .rcc files<br/>/usr/share/Launcher/Style1/..."]
  end
  MCU -->|"I2C /dev/i2c-0 addr 0x77"| POLL
  MCU --> LEDPOLL
  POLL --> DEC --> WID
  LEDPOLL --> WID
  RCC --> WID
  WID --> FB
  APP -->|"9/10-byte transfers"| MCU
```

## 2. Boot / startup flow

```mermaid
flowchart TD
  PWR["Power on"] --> UB["U-Boot 2012.10 (bootcmd=nandboot)"]
  SD["SD card / USB update files"] -.->|"if update path used"| UPD["bootloader media update<br/>rootfs.img, zImage, ..."]
  UPD -.-> UB
  UB --> K["Linux 3.4.0 zImage<br/>root=ubi0:rootfs ro"]
  K --> RCS["/etc/rc.d/rcS<br/>mounts /data (ubi1_0)"]
  RCS --> PROF["/etc/profile<br/>dbus, galcore, Launcher -qws, appDaemon.sh"]
  PROF --> LT["Launcher constructors<br/>themes + widgets + timers"]
  LT --> LW["onRegisterResourceFinish()<br/>start main poll timer 100 ms"]
  LT --> LO["onLoadRcc()<br/>start LED timer 50 ms"]
  LW --> FIRST["first main frame<br/>firstStart → id1 write 0x30"]
  FIRST --> DAY["Main cluster screen<br/>informationMode = 0"]
  DAY --> OTHER["Other screens selected by frame5.b0"]
```

## 3. MCU polling and decode pipeline

```mermaid
flowchart LR
  T100["QTimer 100 ms<br/>HA2ENMainWidget+0x4c"] --> TMO["onTimeOut()<br/>→ startReadFrameData()"]
  TMO --> READ["onStartReadI2C()"]
  READ --> FR["ReadFrame 0x00 .. 0x06<br/>9-byte I2C read<br/>checksum = id + sum(data)"]
  FR --> PD["ProcessData_0x01..0x06<br/>decode into state struct"]
  PD --> WR0["Write id=0 heartbeat<br/>00 49 70 6f 17 00 15 6d 01 c2"]
  PD --> UI["changeData() → Qt signals<br/>mainInterface / powerSpeed / frame5 / alarmInfo"]
  T50["QTimer 50 ms<br/>HA2ENWorksThread+0x08"] --> LT["onLedTimer()"]
  LT --> F18["ReadFrame 0x01 + 0x08"]
  F18 --> LED["ledDataChanged()<br/>frame1 LED bitmap + frame8.b1 TSR"]
```

## 4. Timing / sequence

```mermaid
sequenceDiagram
  participant UI as HA2ENMainWidget
  participant WT as HA2ENWorksThread
  participant I2C as Cluster MCU (I2C 0x77)
  participant LED as LED timer
  participant JPG as /dev/ark_jpeg
  loop every 100 ms
    UI->>WT: startReadFrameData()
    WT->>I2C: Read frames 0x00..0x06
    I2C-->>WT: 9 bytes each (8 data + checksum)
    WT->>I2C: Write id=0 heartbeat 49 70 6f 17 00 15 6d 01 c2
    WT-->>UI: changeData() / UI update signals
  end
  loop every 50 ms
    LED->>I2C: Read frames 0x01 and 0x08
    LED-->>UI: ledDataChanged()
  end
  Note over UI,I2C: id=1 writes: 0x30 once on firstStart,<br/>0x10 and 0x20/0x30 from state paths
  Note over UI,JPG: getAnimationStatus() ioctl 0x4004e00f<br/>chooses 0x20 vs 0x30
  loop every 42 ms while RoadAnimation active
    UI->>UI: updateEvent() frame 0..9 (SpeedUp1..10)
  end
  Note over UI: 250 ms timer hides ECO/SPORT flame<br/>2 s timer hides gear-change popup
```

## 5. Main screen state machine (`informationMode` = frame5.b0)

```mermaid
stateDiagram-v2
  [*] --> Main
  Main: Main cluster (0)
  Alarm: Alarm info (1)
  ADAS: ADAS / AEB (2)
  Charge: Charge (3)
  PowerOff: Power-off (4, WorkMode=1 only)
  Discharge: Discharge (5)
  VerInfo: VerInfo (6)
  SpeedUp: SpeedUp / race (7)

  Main --> Alarm: b0 = 1
  Main --> ADAS: b0 = 2
  Main --> Charge: b0 = 3
  Main --> PowerOff: b0 = 4
  Main --> Discharge: b0 = 5
  Main --> VerInfo: b0 = 6
  Main --> SpeedUp: b0 = 7
  Alarm --> Main: b0 = 0
  ADAS --> Main: b0 = 0
  Charge --> Main: b0 = 0
  PowerOff --> Main: b0 = 0
  Discharge --> Main: b0 = 0
  VerInfo --> Main: b0 = 0
  SpeedUp --> Main: b0 = 0

  note right of Main
    b0 is a direct selector; any mode change jumps
    directly to the new screen. Edges to Main are drawn
    only to keep the diagram readable.
    WorkMode = frame0.b0[1:0]: 0/3 default, 1 off/charging
    (hides gauges, blocks info screens, enables mode 4),
    2 alternate background BGL/BGD.
    Mode 2 is skipped when WorkMode==1 and alertID in {10,11}.
  end note
```

## 6. WorkMode state machine (frame0.b0[1:0])

```mermaid
stateDiagram-v2
  [*] --> Default
  Default: WorkMode 0 or 3<br/>normal gauges + main UI
  Off: WorkMode 1<br/>off / charging path
  Alt: WorkMode 2<br/>background BGL/BGD

  Default --> Off: frame0.b0[1:0] = 1
  Default --> Alt: frame0.b0[1:0] = 2
  Off --> Default: 0 or 3
  Off --> Alt: 2
  Alt --> Default: 0 or 3
  Alt --> Off: 1

  note right of Off
    Hides speed / temp / gear / power / trip widgets,
    selects :/Bg/Black.png, blocks info sub-screens.
  end note
  note right of Alt
    Picks :/Bg/BGL.png when frame4.b0 bit1 = 1,
    else :/Bg/BGD.png; theme dir dark/light also bit1.
  end note
```

## 7. Sub-screen dispatch (infoID / alertID = frame5.b1)

```mermaid
flowchart TD
  ID["frame5.b1 (infoID / alertID)"]
  ID --> M0["informationMode 0: mainInterFaceShowIndex"]
  M0 -->|0| TP["TirePressureWidget"]
  M0 -->|1| P50["Past50kmWidget"]
  M0 -->|2| TAVG["TotalAVGWidget"]
  M0 -->|5| CLOSE["closeSmallWidget only"]
  M0 -->|6| ID1["no child, id 1"]
  M0 -->|8| SUW["SpeedUpWidget"]
  M0 -->|9| AVS["AverageSpeedWidget"]
  M0 -->|10| TRV["TravelTimeWidget"]
  M0 -->|11| THM["ThemeModeWidget"]
  M0 -->|0xff| NUL["NullInterface"]
  M0 -->|"3,4,7"| NOOP["no-op"]
  ID --> M3["informationMode 3: chargeInterfaceShowIndex"]
  M3 -->|0| CC["ChargingConnectionWidget"]
  M3 -->|"1,2,3"| CW["ChargeWidget type 0/1/2"]
  M3 -->|4| CWAIT["ChargeWaitWidget"]
  ID --> M5["informationMode 5: disChargeInterfaceShowIndex"]
  M5 -->|0| DC["DisChargeingConnectionWidget"]
  M5 -->|1| DW["DisChargeWidget"]
  M5 -->|2| DE["DisChargeEndWidget"]
  M5 -->|"3,4"| DCS["DisChargeCloseSoonWidget"]
  ID --> M4["informationMode 4: powerOffInterfaceShowIndex"]
  M4 -->|0| PJ["PowerOffJourneyWidget"]
  M4 -->|1| PS["PowerOffSmartWidget (unreachable)"]
```

## 8. ADAS / AEB display pipeline (frame5 class 2, b0=2)

```mermaid
flowchart LR
  subgraph PAY["frame5 payload (b0 = 2)"]
    B1["b1 alertID"]
    B2["b2 flags"]
    B3["b3 itemFrontTimeDis"]
    B4["b4 itemFrontDis"]
    B5["b5 itemLeftCarLine"]
    B6["b6 itemRightCarLine"]
    B7["b7 itemCarHead"]
  end
  B1 -->|"1..9"| AL["ADASAlarm1..9.png"]
  B1 -->|10| AEB["AEB.png takeover"]
  B1 -->|11| TO["Taken1.png takeover"]
  B1 -->|0| HID["hide alarm icon"]
  B2 -->|bit0 enable| TM["showTimeInterval"]
  B3 -->|"0..3 → TimeDis1..4<br/>4 → hide"| TM
  B2 -->|bit1 enable| DS["showDistantInterval"]
  B4 -->|"0 red close, 1 orange,<br/>2 green, 3 car only, 4 hide"| DS
  B5 -->|"0 grey,1 green,2 orange,3 red,4 hide"| LL["Left lane L0..L3"]
  B6 -->|"0..3 colours, 4 hide"| RR["Right lane R0..R3"]
  B2 -->|bit4 itemOverAccelent| OV["Override.png / normal"]
  B7 -->|"0/4 centre, 1 left, 2 right, 3 hide"| CG["Ego car Car0.png geometry"]
  B2 -->|bit2 itemLDW / bit3 orient| DEAD["not used by this widget"]
```

## 9. Alarm / error message flow (informationMode = 1)

```mermaid
flowchart TD
  MODE["frame5.b0 == 1"] --> AID["alertID = frame5.b1"]
  AID -->|"135..139"| PH["telephony overlay widgets<br/>Calling / Dialing / InCall / CallOver / Mute"]
  AID -->|"0xff"| CLS["closeSmallWidget()"]
  AID -->|"134"| DB["door/belt layout:<br/>FL/FR/BL/BR ON/OFF, BaggageSC,<br/>FrontHatchSC, BeltCar, Belt0"]
  AID -->|"other 0..251"| SW["showAlarmInfoIcon()<br/>showAlarmInfoEn() / showAlarmInfoCn()<br/>252-way switch"]
  SW --> ICON["alarmiconN / reused icon<br/>AlarmInfoImages or _light<br/>(frame4.b0 bit1)"]
  SW --> TXT["alarmN text from locale rcc"]
  F6["frame6.b4 language"] --> LANG["3 = en → En layout<br/>others → localized Cn layout"]
  SW --> PAY["payload b2..b4 per ID"]
  PAY --> RULES["rain 100–105 variants, power 122/123,<br/>maintenance 125–129 suffix variants, 40 speedLimit, 132 speedOver"]
  PAY --> DIG["yellow AlarmDtY digits for 40/120/121/132<br/>white AlarmDt digits for 122/123/125–129"]
  note["No alarm list / priority / timeout in Launcher:<br/>MCU selects one alertID at a time"] -.-> AID
```

## 10. Theme, units and localisation flow

```mermaid
flowchart LR
  F4B1["frame4.b0 bit1"] --> THEME["dark / light theme dirs<br/>*_light image variants<br/>(ADAS, AlarmInfo, TelePhone, Charge...)"]
  F4B0["frame4.b0 bit0"] --> SU["m_SpeedUnit:<br/>0 km/h, 1 MPH"]
  F6B4["frame6.b4 (raw, not ProcessData)"] --> LOC["locale rcc + curLanguage<br/>1/2 zh, 3 en, 9 de, 10 fr,<br/>11 es, 13 pt, 15 nl, 16 it"]
  F0B2["frame0.b2 bits"] --> UNITS["m_PowerUnit kW/HP<br/>m_TyUnit kPa/bar/psi<br/>m_TripUnit metric/imperial<br/>m_TempUnit °C/°F"]
  F3B3["frame3.b3 bit7 m_TyTempUnit"] --> TT["tyre temp °C/°F"]
  F4B4["frame4.b0[5:4] m_CRUISEcolor"] --> CR["cruise set digits:<br/>0 hide, 1 gray, 2 green, 3 no-op"]
```

## 11. Indicator LED flow (frame1 bitmap + frame8 TSR)

```mermaid
flowchart LR
  F1["frame1 bytes b0..b7<br/>raw srcDataBuf+8..+15"] --> HAND["onledFirst..EightthFrameChanged<br/>20 Hz LED poll"]
  HAND --> G1{"HA2ENMainWidget+0x50 == 0?"}
  G1 -->|no| SKIP["handler returns untouched"]
  G1 -->|yes| G2{"needs +0x90 == 2?"}
  G2 -->|no / yes| OUT["show/hide label; cached QPixmap<br/>Led*.png or W*/Y*/R*/B* variant"]
  F8B1["frame8.b1"] --> TSR["setLedTrafficSignPrompt()<br/>enum 1..19 → 13 sign icons<br/>0/10–15/>19 hide"]
  F1B6["frame1.b6 bits 0..3"] --> MODES["LedECO / LedSPORT / LedEV / LedHEV<br/>250 ms ECOFlame/SPORTFlame popup"]
  F1B7["frame1.b7 bit pairs"] --> PAIR["0/1/2/3 mappings:<br/>ACCWorkWait, PCW, AVH, GPF, BSD, Autolamp"]
```

## 12. SpeedUp road animation state machine

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Running: frame4.b1 != 0<br/>RoadAnimation::start()
  Running --> Running: QTimer 42 ms<br/>updateEvent() frame (idx+1) % 10
  Running --> Idle: frame4.b1 == 0<br/>RoadAnimation::stop()
  note right of Running
    Under SpeedUp/race screen (informationMode = 7),
    repaints SpeedUp1..10.png at ~24 fps.
    Smoke/score sheet and six TimeWidget slots come from
    frame5 class-7 raw payload (b1..b6).
  end note
```
