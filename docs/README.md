# Research documentation

Topic-split notes from the firmware analysis. Start with the architecture.

| Doc | Topic |
|---|---|
| [01-architecture.md](01-architecture.md) | The two computers, hardware/software platforms, boot chain, partition layout, how they communicate |
| [02-driver-display-app.md](02-driver-display-app.md) | The `Launcher` Qt4 app, MCU/I2C data path, frame protocol, multimedia |
| [03-themes-and-assets.md](03-themes-and-assets.md) | Cluster themes (Qt4 `.rcc`), boot visuals, Qt5 fission cluster themes on the main unit |
| [04-update-and-flashing.md](04-update-and-flashing.md) | USB update path, UBI geometry, rebuilding `rootfs.img`, verified proof of concept, risks |
| [05-ui-layout-and-animations.md](05-ui-layout-and-animations.md) | How the UI is drawn, moving elements, animations, frame rates, ADAS states |
| [06-modding-options.md](06-modding-options.md) | The modification options ranked by effort/risk, toolchain needs, what can't be changed |
| [07-open-questions.md](07-open-questions.md) | What is still unverified and how to test it |
| [08-mcu-frame-map.md](08-mcu-frame-map.md) | Generated MCU frame decode map: every written field with its original ELF symbol name, bit slice and condition (frames 0x00..0x06, including the multiplexed frame 0x05) |
| [mcu_state_draft.h](mcu_state_draft.h) | Generated draft C layout of the decoded state struct (`Protocol_ST::App`), offsets verified with `offsetof` |
| [09-mcu-timing-writes-and-state.md](09-mcu-timing-writes-and-state.md) | Polling timers (100 ms main poll, 50 ms LED poll), UI→MCU write commands, `informationMode` screen state machine, plus field semantics/enums/units (gear, units, temperature, speed, tyre pressure) |
| [10-adas-display.md](10-adas-display.md) | ADAS/AEB screen: which frame-5 fields feed the car, distance-zone and lane-line assets, and their exact value-to-asset mapping |
| [11-mapping-backlog.md](11-mapping-backlog.md) | Remaining UI mapping backlog: traffic-sign recognition, turn signals/indicator LEDs, ACC/TJA/LDW, alarm/error messages, ECO/SPORT and charge screens |
| [12-feature-maps.md](12-feature-maps.md) | Feature maps: indicator LEDs, ACC/TJA/LDW, traffic-sign recognition, alarms/error messages, charge/discharge/power-off screens, ECO/SPORT, SpeedUp, traffic info, trip/consumption, VerInfo |
| [13-alarm-map.md](13-alarm-map.md) | Extracted 252-row alarm ID -> icon/text asset map and special variants |
| [14-code-sweep-audit.md](14-code-sweep-audit.md) | Audit sweep of all state-accessing functions/resources; telephony overlays, MainWidget container, NullInterface, dead StartUpAnimation, non-MCU utility code |
| [15-mermaid-flows.md](15-mermaid-flows.md) | Mermaid diagrams: system data flow, boot, MCU polling/timing, screen state machines, ADAS/alarm flows, theme/units, LED flow, SpeedUp animation |
| [16-emulator.md](16-emulator.md) | QEMU driver-display emulator: original rootfs environment, virtual MCU/display/input, scenario presets, custom launcher testing, limitations |
| [17-steering-menu-and-panels.md](17-steering-menu-and-panels.md) | Steering-wheel menu button path: no key decoder in Launcher; MCU drives frame5 `b1` infoID + `b2` arrow flag; `mainInterFaceShowIndex`/`showMenuIndex` card switching |

Firmware packages analyzed:

- `SC2EMY3-SOC-1.88.00.23.06.15-(Sale1）` - driver display / instrument cluster (build 2023-06-15)
- `Di3.0_13.1.32.2608010.1` - main head unit (Android 10, DiLink 3.0, QCM6125)
