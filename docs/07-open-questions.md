# Open questions / next steps

- Exact file name/flow for the `bootlogo` partition in the USB update
  (the U-Boot string table is not explicit).
- Live confirmation that the head unit's instrument CAN messages change the
  5" theme: try setting `InsThemeValue` (`0x49C00028`) from the head unit, or
  sniff CAN while changing a cluster theme from the head unit.
- MCU firmware protocol details (frames `0x02/0x04/0x05/0x06`). The Launcher
  signal names are a good map, but the byte layout is only described by the
  disassembly.
- A working cross toolchain + Qt 4.7.4 headers to rebuild the app.
- Whether `/dev/xs508` is a real touch panel on the Atto 3 cluster or a
  shared-SDK leftover.
- The I2C polling cadence of `HA2ENWorksThread` (the animation timers found so
  far are 42 ms for the road animation and 20 ms for the handshake).
