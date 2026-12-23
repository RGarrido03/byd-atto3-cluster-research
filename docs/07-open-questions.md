# Open questions / next steps

- Exact file name/flow for the `bootlogo` partition in the USB update
  (the U-Boot string table is not explicit).
- Live confirmation that the head unit's instrument CAN messages change the
  5" theme: try setting `InsThemeValue` (`0x49C00028`) from the head unit, or
  sniff CAN while changing a cluster theme from the head unit.
- Meaning of the UI→MCU write commands `0x10`, `0x20`, `0x30` (see
  [09-mcu-timing-writes-and-state.md](09-mcu-timing-writes-and-state.md)) and
  when they are required — needs a live capture or MCU firmware.
- `Protocol_ST::App::infoID` (`+0x197`) is read as the frame-5 class-0
  selector, but no writer for it was found in Launcher.
- MCU field units/semantics: decoding is mapped in
  [08-mcu-frame-map.md](08-mcu-frame-map.md); units and some odd values (e.g.
  `<= 80 -> *100` scaling, what writes `infoID`) still need live confirmation.
- Cluster ingress for modding on the real car: per owner info there is no USB
  port on the cluster; it has an SD-card reader for firmware updates, OTA can
  update it, and BYD service uses VDS2100 over CAN. The SD-card update path is
  the one to investigate for flashing a custom rootfs.
- A working cross toolchain + Qt 4.7.4 headers to rebuild the app.
- Whether `/dev/xs508` is a real touch panel on the Atto 3 cluster or a
  shared-SDK leftover.
- The I2C polling cadence of `HA2ENWorksThread` (the animation timers found so
  far are 42 ms for the road animation and 20 ms for the handshake).
