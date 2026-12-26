# BYD Launcher alarm/error message mapping (extracted from Launcher)

Binary: `/Users/ruben/byd/drv/rootfs/1763745940/rootfs/usr/bin/Launcher` (ARM32 LE, unstripped).
Assets: `:/MainImages/AlarmInfoImages/...` (normal) and `:/MainImages/AlarmInfoImages_light/...` (light theme).
Selection: normal vs `_light` is chosen by `frame4.b0 & 2` (srcDataBuf+0x20 bit1), where present. All entries below are from code reachable from the alarmID switch; `[dark+light]` means both folders are referenced and runtime picks by the theme bit.

## Parameter/value-rendering helper assets

- `setValuePixmap(value,x,y)` / `setenValuePixmap(x,y,value)` -> `AlarmDt%1.png` (white digits, dark/light)
- `setValuePixmapYellow` / `setenValuePixmapYellow` / `setSmallValuePixmap` / `setAlarmSpeedValuePixmap` -> `AlarmDtY%1.png` (yellow digits, dark/light)
- `%1` is a digit character; assets exist for `AlarmDt0..9`, `AlarmDtD`, `AlarmDt-`, and yellow `AlarmDtY0..9`, `AlarmDtYD`, `AlarmDtY-`. Standalone `AlarmDt-.png` is loaded as a white minus sign for IDs 122/123.
- `AlarmDtY-`, `AlarmDtYD`, `AlarmDtD`, `PDt0..9`, `AlarmMinus.png`, `Wipericon*`, `WipericonL*` are not referenced directly by the alarm functions (some are pattern assets/localized or unused leftovers).

## Per-alarm-ID table

Columns: Icon = `showAlarmInfoIcon`; En = `showAlarmInfoEn` (language==3, English rcc); Cn = `showAlarmInfoCn` (all non-English locales: zh/de/fr/es/pt/nl/it; assets are localized from that locale's alarminfo.rcc even though paths look identical).

| ID | Icon assets | En text assets | Cn text assets | Notes / conditions |
|---|---|---|---|---|
| 0 | alarmicon0.png | alarm0.png | alarm0.png |  |
| 1 | alarmicon1.png | alarm1.png | alarm1.png |  |
| 2 | alarmicon14.png | alarm2.png | alarm2.png |  |
| 3 | alarmicon14.png | alarm3.png | alarm3.png |  |
| 4 | alarmicon4.png | alarm4.png | alarm4.png |  |
| 5 | alarmicon5.png | alarm5.png | alarm5.png |  |
| 6 | alarmicon6.png | alarm6.png | alarm6.png |  |
| 7 | alarmicon7.png | alarm7.png | alarm7.png |  |
| 8 | alarmicon8.png | alarm8.png | alarm8.png |  |
| 9 | alarmicon8.png | alarm9.png | alarm9.png |  |
| 10 | alarmicon1.png | alarm10.png | alarm10.png |  |
| 11 | alarmicon11.png | alarm11.png | alarm11.png |  |
| 12 | alarmicon12.png | alarm12.png | alarm12.png |  |
| 13 | alarmicon7.png | alarm13.png | alarm13.png |  |
| 14 | alarmicon14.png | alarm14.png | alarm14.png |  |
| 15 | alarmicon14.png | alarm15.png | alarm15.png |  |
| 16 | alarmicon8.png | alarm16.png | alarm16.png |  |
| 17 | alarmicon17.png | alarm17.png | alarm17.png |  |
| 18 | alarmicon1.png | alarm18.png | alarm18.png |  |
| 19 | alarmicon11.png | alarm19.png | alarm19.png |  |
| 20 | alarmicon20.png | alarm20.png | alarm20.png |  |
| 21 | alarmicon21.png | alarm21.png | alarm21.png |  |
| 22 | alarmicon22.png | alarm22.png | alarm22.png |  |
| 23 | alarmicon23.png | alarm23.png | alarm23.png |  |
| 24 | alarmicon5.png | alarm24.png | alarm24.png |  |
| 25 | alarmicon25.png | alarm25.png | alarm25.png |  |
| 26 | alarmicon26.png | alarm26.png | alarm26.png |  |
| 27 | alarmicon26.png | alarm27.png | alarm27.png |  |
| 28 | alarmicon14.png | alarm28.png | alarm28.png |  |
| 29 | alarmicon29.png | alarm29.png | alarm29.png |  |
| 30 | alarmicon1.png | alarm30.png | alarm30.png |  |
| 31 | alarmicon31.png | alarm31.png | alarm31.png |  |
| 32 | alarmicon32.png | alarm32.png | alarm32.png |  |
| 33 | alarmicon12.png | alarm33.png | alarm33.png |  |
| 34 | alarmicon34.png | alarm34.png | alarm34.png |  |
| 35 | alarmicon1.png | alarm35.png | alarm35.png |  |
| 36 | alarmicon62.png | alarm36.png | alarm36.png |  |
| 37 | alarmicon1.png | alarm37.png | alarm37.png |  |
| 38 | alarmicon14.png | alarm38.png | alarm38.png |  |
| 39 | alarmicon39.png | alarm39.png | alarm39.png |  |
| 40 | alarmicon40.png | alarm40.png | alarm40.png | speedLimit frame5.b2 rendered with yellow digits (setSmall + set(en)ValueYellow / setAlarmSpeedValuePixmap); Cn has language layout switch |
| 41 | alarmicon41.png | alarm41.png | alarm41.png |  |
| 42 | alarmicon12.png | alarm42.png | alarm42.png |  |
| 43 | alarmicon43.png | alarm43.png | alarm43.png |  |
| 44 | alarmicon44.png | alarm44.png | alarm44.png |  |
| 45 | alarmicon44.png | alarm45.png | alarm45.png |  |
| 46 | alarmicon46.png | alarm46.png | alarm46.png |  |
| 47 | alarmicon44.png | alarm47.png | alarm47.png |  |
| 48 | alarmicon48.png | alarm48.png | alarm48.png |  |
| 49 | alarmicon49.png | alarm49.png | alarm49.png |  |
| 50 | alarmicon50.png | alarm50.png | alarm50.png |  |
| 51 | alarmicon51.png[dark+light] | alarm51.png[dark+light] | alarm51.png[dark+light] |  |
| 52 | alarmicon51.png[dark+light] | alarm52.png[dark+light] | alarm52.png[dark+light] |  |
| 53 | alarmicon12.png | alarm53.png | alarm53.png |  |
| 54 | alarmicon54.png | alarm54.png[dark+light] | alarm54.png[dark+light] |  |
| 55 | alarmicon55.png | alarm55.png[dark+light] | alarm55.png[dark+light] |  |
| 56 | alarmicon56.png | alarm56.png[dark+light] | alarm56.png[dark+light] |  |
| 57 | alarmicon57.png[dark+light] | alarm57.png[dark+light] | alarm57.png[dark+light] |  |
| 58 | alarmicon57.png[dark+light] | alarm58.png[dark+light] | alarm58.png[dark+light] |  |
| 59 | alarmicon59.png[dark+light] | alarm59.png[dark+light] | alarm59.png[dark+light] |  |
| 60 | alarmicon60.png[dark+light] | alarm60.png[dark+light] | alarm60.png[dark+light] |  |
| 61 | alarmicon61.png[dark+light] | alarm61.png[dark+light] | alarm61.png[dark+light] |  |
| 62 | alarmicon62.png | alarm62.png | alarm62.png |  |
| 63 | alarmicon63.png[dark+light] | alarm63.png[dark+light] | alarm63.png[dark+light] |  |
| 64 | alarmicon64.png[dark+light] | alarm64.png[dark+light] | alarm64.png[dark+light] |  |
| 65 | alarmicon1.png | alarm65.png[dark+light] | alarm65.png[dark+light] |  |
| 66 | alarmicon66.png | alarm66.png[dark+light] | alarm66.png[dark+light] |  |
| 67 | alarmicon67.png, moof_roof_open.png | alarm67.png[dark+light] | alarm67.png[dark+light] | icon also uses moof_roof_open.png |
| 68 | alarmicon68.png | alarm68.png[dark+light] | alarm68.png[dark+light] |  |
| 69 | alarmicon69.png[dark+light] | alarm69.png[dark+light] | alarm69.png[dark+light] |  |
| 70 | alarmicon70.png[dark+light] | alarm70.png[dark+light] | alarm70.png[dark+light] |  |
| 71 | alarmicon71.png[dark+light] | alarm71.png[dark+light] | alarm71.png[dark+light] |  |
| 72 | alarmicon72.png[dark+light] | alarm72.png[dark+light] | alarm72.png[dark+light] |  |
| 73 | alarmicon72.png[dark+light] | alarm73.png[dark+light] | alarm73.png[dark+light] |  |
| 74 | alarmicon74.png[dark+light] | alarm74.png[dark+light] | alarm74.png[dark+light] |  |
| 75 | alarmicon75.png[dark+light] | alarm75.png[dark+light] | alarm75.png[dark+light] |  |
| 76 | alarmicon76.png[dark+light] | alarm76.png[dark+light] | alarm76.png[dark+light] |  |
| 77 | alarmicon77.png[dark+light] | alarm77.png[dark+light] | alarm77.png[dark+light] |  |
| 78 | alarmicon78.png[dark+light] | alarm78.png[dark+light] | alarm78.png[dark+light] |  |
| 79 | alarmicon79.png[dark+light] | alarm79.png[dark+light] | alarm79.png[dark+light] |  |
| 80 | alarmicon80.png[dark+light] | alarm80.png[dark+light] | alarm80.png[dark+light] |  |
| 81 | alarmicon8.png | alarm81.png | alarm81.png |  |
| 82 | alarmicon82.png[dark+light] | alarm82.png[dark+light] | alarm82.png[dark+light] |  |
| 83 | alarmicon82.png | alarm83.png[dark+light] | alarm83.png[dark+light] |  |
| 84 | alarmicon84.png | alarm84.png | alarm84.png |  |
| 85 | alarmicon85.png | alarm85.png | alarm85.png |  |
| 86 | alarmicon86.png[dark+light] | alarm86.png[dark+light] | alarm86.png[dark+light] |  |
| 87 | alarmicon91.png | alarm87.png[dark+light] | alarm87.png[dark+light] |  |
| 88 | alarmicon88.png | alarm88.png[dark+light] | alarm88.png[dark+light] |  |
| 89 | alarmicon89.png | alarm89.png[dark+light] | alarm89.png[dark+light] |  |
| 90 | alarmicon69.png | alarm90.png[dark+light] | alarm90.png[dark+light] |  |
| 91 | alarmicon91.png[dark+light] | alarm91.png[dark+light] | alarm91.png[dark+light] |  |
| 92 | alarmicon91.png[dark+light] | alarm92.png[dark+light] | alarm92.png[dark+light] |  |
| 93 | alarmicon112.png[dark+light] | alarm93.png[dark+light] | alarm93.png[dark+light] |  |
| 94 | alarmicon94.png[dark+light] | alarm94.png[dark+light] | alarm94.png[dark+light] |  |
| 95 | alarmicon95.png[dark+light] | alarm95.png[dark+light] | alarm95.png[dark+light] |  |
| 96 | alarmicon95.png[dark+light] | alarm96.png[dark+light] | alarm96.png[dark+light] |  |
| 97 | alarmicon97.png | alarm97.png[dark+light] | alarm97.png[dark+light] |  |
| 98 | alarmicon98.png | alarm98.png[dark+light] | alarm98.png[dark+light] |  |
| 99 | alarmicon99.png[dark+light] | alarm99.png[dark+light] | alarm99.png[dark+light] |  |
| 100 | alarmicon100.png[dark+light], alarmicon100A.png[dark+light] | alarm100.png[dark+light] | alarm100.png[dark+light] | Icon: base vs alarmicon100A when frame5.b3==1; light/dark |
| 101 | rainInterAuto1.png[dark+light], rainInterAuto2.png[dark+light], rainInterAuto3.png[dark+light], rainInterAuto4.png[dark+light], rainInterM1.png[dark+light], rainInterM2.png[dark+light], rainInterM3.png[dark+light], rainInterM4.png[dark+light] | rain1.png[dark+light], rain2.png[dark+light], rain3.png[dark+light], rain4.png[dark+light] | rain1.png[dark+light], rain2.png[dark+light], rain3.png[dark+light], rain4.png[dark+light] | Icon: frame5.b3==0 -> rainInterM1..4 by b2; b3==1 -> rainInterAuto1..4 by b2; text rain1..4 by b2 (1..4) |
| 102 | rainAutoIcon1.png[dark+light], rainAutoIcon2.png[dark+light], rainAutoIcon3.png[dark+light], rainAutoIcon4.png[dark+light] | rainAuto1.png[dark+light], rainAuto2.png[dark+light], rainAuto3.png[dark+light], rainAuto4.png[dark+light] | rainAuto1.png[dark+light], rainAuto2.png[dark+light], rainAuto3.png[dark+light], rainAuto4.png[dark+light] | Icon rainAutoIcon1..4 by b2 (1..4); text rainAuto1..4 by b2 |
| 103 | alarmicon103.png[dark+light], alarmicon103A.png[dark+light] | alarm103.png[dark+light] | alarm103.png[dark+light] | Icon: base vs alarmicon103A when frame5.b3==1 |
| 104 | alarmicon104.png[dark+light], alarmicon104A.png[dark+light] | alarm104.png[dark+light] | alarm104.png[dark+light] | Icon: base vs alarmicon104A when frame5.b3==1 |
| 105 | alarmicon105.png[dark+light], alarmicon105A.png[dark+light] | alarm105.png[dark+light] | alarm105.png[dark+light] | Icon: base vs alarmicon105A when frame5.b3==1 |
| 106 | alarmicon107.png[dark+light] | alarm106.png[dark+light] | alarm106.png[dark+light] |  |
| 107 | alarmicon107.png[dark+light] | alarm106.png[dark+light] | alarm106.png[dark+light] |  |
| 108 | alarmicon108.png[dark+light] | alarm108.png[dark+light] | alarm108.png[dark+light] |  |
| 109 | alarmicon109.png[dark+light] | alarm109.png[dark+light] | alarm109.png[dark+light] |  |
| 110 | alarmicon110.png[dark+light] | alarm110.png[dark+light] | alarm110.png[dark+light] |  |
| 111 | alarmicon111.png[dark+light] | alarm111.png[dark+light] | alarm111.png[dark+light] |  |
| 112 | alarmicon112.png[dark+light] | alarm112.png[dark+light] | alarm112.png[dark+light] |  |
| 113 | alarmicon7.png | alarm113.png | alarm113.png |  |
| 114 | alarmicon1.png | alarm114.png | alarm114.png |  |
| 115 | alarmicon1.png | alarm115.png | alarm115.png |  |
| 116 | alarmicon1.png | alarm116.png | alarm116.png |  |
| 117 | alarmicon117.png | alarm117.png[dark+light] | alarm117.png[dark+light] |  |
| 118 | alarmicon1.png | alarm118.png | alarm118.png |  |
| 119 | alarmicon25.png | alarm119.png | alarm119.png |  |
| 120 | alarmicon120.png | alarm120.png, alarm120Single.png | alarm120.png | text: b2==0 none; b2==1 alarm120Single; b2>1 alarm120; yellow digits of b2 (set*Yellow); Cn language layout |
| 121 | alarmicon120.png | alarm121.png, alarm121Single.png | alarm121.png | same as 120 with alarm121Single/alarm121 |
| 122 | alarmicon122.png | AlarmDt-.png[dark+light], alarm122.png[dark+light] | AlarmDt-.png[dark+light], alarm122.png[dark+light] | text alarm122; if b2!=0 renders white b2 digits; AlarmDt-.png minus sign if b3!=0 |
| 123 | alarmicon122.png | AlarmDt-.png[dark+light], alarm123.png[dark+light] | AlarmDt-.png[dark+light], alarm123.png[dark+light] | text alarm123; same numeric logic as 122 |
| 124 | alarmicon56.png | alarm56.png[dark+light] | alarm56.png[dark+light] | reads workMode frame0.b0&3 (branch same asset); icon/text use alarm56 assets |
| 125 | alarmicon125.png[dark+light] | alarm125-S.png[dark+light], alarm125.png[dark+light] | alarm125.png[dark+light] | text b2<=1 -> alarm125-S; b2>1 -> alarm125; white digits of b2 (set(en)Value white) |
| 126 | alarmicon125.png[dark+light] | alarm126.png[dark+light] | alarm126.png[dark+light] | white 16-bit digits b3|b4<<8; asset alarm126 |
| 127 | alarmicon125.png[dark+light] | alarm127.png[dark+light], alarm127M-s.png[dark+light] | alarm127.png[dark+light], alarm127M-s.png[dark+light] | text b3<=1 -> alarm127; b3>1 -> alarm127M-s; white 16-bit digits b3|b4<<8 |
| 128 | alarmicon125.png[dark+light] | alarm128.png[dark+light], alarm128D-s.png[dark+light] | alarm128.png[dark+light] | text b2<=1 -> alarm128D-s; b2>1 -> alarm128; white digits date b2 + 16-bit distance b3|b4<<8 |
| 129 | alarmicon125.png[dark+light] | alarm129.png[dark+light], alarm129D-s.png[dark+light], alarm129DM-s.png[dark+light], alarm129M-s.png[dark+light] | alarm129.png[dark+light], alarm129D-s.png[dark+light], alarm129DM-s.png[dark+light], alarm129M-s.png[dark+light] | text variants by b2<=1 and b3<=1: none->alarm129, D->D-s, M->M-s, both->DM-s; white digits date b2 + 16-bit distance b3|b4<<8 |
| 130 | alarmicon130.png | alarm130.png[dark+light] | alarm130.png[dark+light] |  |
| 131 | alarmicon130.png | alarm131.png[dark+light] | alarm131.png[dark+light] |  |
| 132 | alarmicon132.png | alarm132.png | alarm132.png | yellow digits b2 (speedOver) + small yellow; Cn language layout |
| 133 | alarmicon57.png | alarm133.png[dark+light] | alarm133.png[dark+light] |  |
| 134 | BL_OFF.png, BL_ON.png, BR_OFF.png, BR_ON.png, BaggageSC.png, Belt0.png, BeltCar.png, FL_OFF.png, FL_ON.png, FR_OFF.png, FR_ON.png, FrontHatchSC.png, alarmicon134.png | — | — | door/belt special: alarmicon134 + FL/FR/BL/BR ON/OFF, BaggageSC, FrontHatchSC from frame5.b2 doorStatus bits0..5; BeltCar + Belt0 on 5 labels from frame5.b3 beltStatus bits0..4; En/Cn no text asset (default) |
| 135 | — | — | — | NOT alarm asset: onAlarmInfo treats 0x87 as small widget HA2ENWidget+0x440 visible |
| 136 | — | — | — | NOT alarm asset: 0x88 -> small widget +0x450 |
| 137 | — | — | — | NOT alarm asset: 0x89 -> +0x44c widget fields from frame5.b2,b3,b4 (time); En/Cn default no text |
| 138 | — | — | — | NOT alarm asset: 0x8a -> +0x448 widget fields from frame5.b2,b3,b4 (time); En/Cn default no text |
| 139 | — | — | — | NOT alarm asset: 0x8b -> +0x444 widget visible; 0xff closes small widget |
| 140 | alarmicon91.png | alarm140.png[dark+light] | alarm140.png[dark+light] |  |
| 141 | alarmicon12.png | alarm141.png | alarm141.png |  |
| 142 | alarmicon142.png | alarm142.png | alarm142.png |  |
| 143 | alarmicon143.png | alarm143.png | alarm143.png |  |
| 144 | alarmicon144.png[dark+light] | alarm144.png[dark+light] | alarm144.png[dark+light] |  |
| 145 | alarmicon91.png[dark+light] | alarm145.png[dark+light] | alarm145.png[dark+light] |  |
| 146 | alarmicon146.png | alarm146.png | alarm146.png |  |
| 147 | alarmicon147.png | alarm147.png[dark+light] | alarm147.png[dark+light] |  |
| 148 | alarmicon1.png | alarm148.png | alarm148.png |  |
| 149 | alarmicon149.png | alarm149.png | alarm149.png |  |
| 150 | alarmicon150.png | alarm150.png | alarm150.png |  |
| 151 | alarmicon151.png | alarm151.png | alarm151.png |  |
| 152 | alarmicon110.png[dark+light] | alarm152.png[dark+light] | alarm152.png[dark+light] |  |
| 153 | alarmicon0.png | alarm153.png | alarm153.png |  |
| 154 | alarmicon154.png[dark+light] | alarm154.png[dark+light] | alarm154.png[dark+light] |  |
| 155 | alarmicon154.png | alarm155.png[dark+light] | alarm155.png[dark+light] |  |
| 156 | alarmicon156.png[dark+light] | alarm156.png[dark+light] | alarm156.png[dark+light] |  |
| 157 | alarmicon156.png[dark+light] | alarm157.png[dark+light] | alarm157.png[dark+light] |  |
| 158 | alarmicon158.png[dark+light] | alarm158.png[dark+light] | alarm158.png[dark+light] |  |
| 159 | alarmicon158.png | alarm159.png[dark+light] | alarm159.png[dark+light] |  |
| 160 | alarmicon160.png[dark+light] | alarm160.png[dark+light] | alarm160.png[dark+light] |  |
| 161 | alarmicon160.png | alarm161.png[dark+light] | alarm161.png[dark+light] |  |
| 162 | alarmicon162.png[dark+light] | alarm162.png[dark+light] | alarm162.png[dark+light] |  |
| 163 | alarmicon162.png | alarm163.png[dark+light] | alarm163.png[dark+light] |  |
| 164 | alarmicon164.png[dark+light] | alarm164.png[dark+light] | alarm164.png[dark+light] |  |
| 165 | alarmicon164.png | alarm165.png[dark+light] | alarm165.png[dark+light] |  |
| 166 | alarmicon166.png[dark+light] | alarm166.png[dark+light] | alarm166.png[dark+light] |  |
| 167 | alarmicon166.png | alarm167.png[dark+light] | alarm167.png[dark+light] |  |
| 168 | alarmicon166.png | alarm168.png[dark+light] | alarm168.png[dark+light] |  |
| 169 | alarmicon169.png[dark+light] | alarm169.png[dark+light] | alarm169.png[dark+light] |  |
| 170 | alarmicon169.png | alarm170.png[dark+light] | alarm170.png[dark+light] |  |
| 171 | alarmicon171.png[dark+light] | alarm171.png[dark+light] | alarm171.png[dark+light] |  |
| 172 | alarmicon91.png[dark+light] | alarm172.png[dark+light] | alarm172.png[dark+light] |  |
| 173 | alarmicon173.png | alarm173.png[dark+light] | alarm173.png[dark+light] |  |
| 174 | alarmicon174.png[dark+light] | alarm174.png[dark+light] | alarm174.png[dark+light] |  |
| 175 | alarmicon175.png | alarm175.png | alarm175.png[light] | Cn mapping references only light alarm175.png in generated code (dark path unresolved/absent) |
| 176 | alarmicon164.png[dark+light] | alarm176.png[dark+light] | alarm176.png[dark+light] |  |
| 177 | alarmicon91.png[dark+light] | alarm177.png[dark+light] | alarm177.png[dark+light] |  |
| 178 | alarmicon34.png | alarm178.png | alarm178.png |  |
| 179 | alarmicon179.png | alarm179.png | alarm179.png |  |
| 180 | alarmicon34.png | alarm180.png[dark+light] | alarm180.png[dark+light] |  |
| 181 | alarmicon34.png | alarm181.png | alarm181.png |  |
| 182 | alarmicon144.png[dark+light] | alarm182.png[dark+light] | alarm182.png[dark+light] |  |
| 183 | alarmicon183.png[dark+light] | alarm183.png[dark+light] | alarm183.png[dark+light] |  |
| 184 | alarmicon183.png | alarm184.png[dark+light] | alarm184.png[dark+light] |  |
| 185 | alarmicon185.png | alarm185.png | alarm185.png |  |
| 186 | alarmicon7.png | alarm186.png | alarm186.png |  |
| 187 | alarmicon1.png | alarm187.png | alarm187.png |  |
| 188 | alarmicon188.png[dark+light] | alarm188.png[dark+light] | alarm188.png[dark+light] |  |
| 189 | alarmicon189.png[dark+light] | alarm189.png[dark+light] | alarm189.png[dark+light] |  |
| 190 | alarmicon190.png | alarm190.png | alarm190.png |  |
| 191 | alarmicon191.png | alarm191.png | alarm191.png |  |
| 192 | alarmicon192.png[dark+light] | alarm192.png[dark+light] | alarm192.png[dark+light] |  |
| 193 | alarmicon193.png[dark+light] | alarm193.png[dark+light] | alarm193.png[dark+light] |  |
| 194 | alarmicon194.png[dark+light] | alarm194.png[dark+light] | alarm194.png[dark+light] |  |
| 195 | alarmicon195.png | _lightalarm195.png, alarm195.png | alarm195.png[dark+light] | En light branch uses typo path AlarmInfoImages/_lightalarm195.png; other assets normal |
| 196 | alarmicon196.png | alarm196.png[dark+light] | alarm196.png[dark+light] |  |
| 197 | alarmicon197.png | alarm197.png | alarm197.png |  |
| 198 | alarmicon198.png | alarm198.png | alarm198.png |  |
| 199 | alarmicon199.png | alarm199.png | alarm199.png |  |
| 200 | alarmicon200.png | alarm200.png | alarm200.png |  |
| 201 | alarmicon201.png | alarm201.png | alarm201.png |  |
| 202 | alarmicon202.png | alarm202.png | alarm202.png |  |
| 203 | alarmicon203.png | alarm203.png | alarm203.png |  |
| 204 | alarmicon204.png | alarm204.png | alarm204.png |  |
| 205 | alarmicon205.png | alarm205.png | alarm205.png |  |
| 206 | alarmicon206.png | alarm206.png[dark+light] | alarm206.png[dark+light] |  |
| 207 | alarmicon207.png[dark+light] | alarm207.png | alarm207.png |  |
| 208 | alarmicon208.png[dark+light] | alarm208.png[dark+light] | alarm208.png[dark+light] |  |
| 209 | alarmicon209.png[dark+light] | alarm209.png[dark+light] | alarm209.png[dark+light] |  |
| 210 | alarmicon210.png[dark+light] | alarm210.png[dark+light] | alarm210.png[dark+light] |  |
| 211 | alarmicon211.png | alarm211.png | alarm211.png |  |
| 212 | alarmicon91.png[dark+light] | alarm212.png[dark+light] | alarm212.png[dark+light] |  |
| 213 | alarmicon67.png, check_moon_roof_system.png | alarm213.png | alarm213.png |  |
| 214 | — | alarm214.png[dark+light] | alarm214.png[dark+light] | Icon has no image (hide label only); text alarm214 exists |
| 215 | — | alarm215.png[dark+light] | alarm215.png[dark+light] | Icon has no image (hide label only); text alarm215 exists |
| 216 | — | — | — |  |
| 217 | — | — | — |  |
| 218 | — | — | — |  |
| 219 | — | — | — |  |
| 220 | — | — | — |  |
| 221 | — | — | — |  |
| 222 | — | — | — |  |
| 223 | — | — | — |  |
| 224 | — | — | — |  |
| 225 | — | — | — |  |
| 226 | — | — | — |  |
| 227 | — | — | — |  |
| 228 | — | — | — |  |
| 229 | — | — | — |  |
| 230 | — | — | — |  |
| 231 | — | — | — |  |
| 232 | — | — | — |  |
| 233 | — | — | — |  |
| 234 | — | — | — |  |
| 235 | — | — | — |  |
| 236 | — | — | — |  |
| 237 | — | — | — |  |
| 238 | alarmicon238.png | alarm238.png | alarm238.png |  |
| 239 | — | — | — |  |
| 240 | — | — | — |  |
| 241 | — | — | — |  |
| 242 | — | — | — |  |
| 243 | — | — | — |  |
| 244 | — | — | — |  |
| 245 | alarmicon245.png | alarm245.png | alarm245.png |  |
| 246 | alarmicon246.png[dark+light] | alarm246.png[dark+light] | alarm246.png[dark+light] |  |
| 247 | alarmicon238.png | alarm247.png[dark+light] | alarm247.png[dark+light] |  |
| 248 | alarmicon238.png | alarm248.png[dark+light] | alarm248.png[dark+light] |  |
| 249 | alarmicon238.png | alarm249.png[dark+light] | alarm249.png[dark+light] |  |
| 250 | — | — | — |  |
| 251 | alarmicon251.png | alarm251.png[dark+light] | alarm251.png[dark+light] |  |

## Default (no-asset) IDs

- Icon default/hide-only IDs (table entry = 0x74318): 135,136,137,138,139,216..237,239..244,250 (34 IDs) plus 214,215 have dedicated blocks that only hide the label.
- En/Cn default IDs (table entry = 0xab3e8 / 0x923f4): the same set plus 134 (door/belt has no text image).
- 137/138 are used by onAlarmInfo as small telephony overlay slots, not alarm text; 135/136/139 likewise map to small widgets.
