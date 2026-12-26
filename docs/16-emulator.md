# Driver-display emulator (QEMU)

A full-system QEMU emulator for the 5" cluster that boots the **original
extracted rootfs software environment** (glibc 2.27, Qt 4.7.4 QWS, DirectFB
1.7.4, themes and `/usr/bin/Launcher`) on a modern ARM Linux kernel, with a
virtual 800x480 display, virtual input devices and a controllable fake cluster
MCU on I2C address `0x77`.

It is meant for testing a replacement/new launcher without touching the car:
the replacement gets the same Qt/DirectFB/fbdev environment and the same MCU
frame protocol, while scenarios (`drive`, `charging`, `adas_aeb`, ...) can be
switched live from the host.

Firmware/extracted rootfs stays outside git (`.gitignore` already excludes
`drv/` and `.emulator/`); only scripts and notes are committed.

## What is emulated

| Part | Implementation |
|---|---|
| CPU / board | QEMU `virt` machine, Cortex-A15 (ARMv7 ARMHF), 512 MiB RAM, 1 vCPU |
| Kernel | minimal mainline Linux 6.6 ARM `zImage` built for `ARCH_VIRT` (not the original 3.4.0 ARK1680 kernel) |
| Root filesystem | original `drv/rootfs/1763745940/rootfs` copied into an ext4 image with a tiny `/opt/byd-emu` overlay (guest init, ARM preload shim, DirectFB gfxdriver) |
| Display | QEMU `virtio-gpu-device` at 800x480, DRM fbdev `/dev/fb0` (XRGB8888/RGB32, stride 3200), DirectFB 1.7.4 `system=fbdev` + software rasterizer gfxdriver (`libdirectfb_emugfx.so`) |
| Display transport | virtio-gpu framebuffer + fbcon triggers the initial DRM modeset; mmap writes from DirectFB are uploaded by DRM fbdev deferred I/O |
| Viewer / capture | native QEMU cocoa window (default), optional VNC (`--display vnc`, no auth, `127.0.0.1:5901`), or QMP `screendump` PNG via the host CLI |
| Qt/DirectFB env | same `/etc/profile` variables (`QTDIR`, `QT_PLUGIN_PATH`, `QWS_DISPLAY=directfb:...`, `QT_QWS_FONTDIR`, `LD_LIBRARY_PATH`, `DBUS_ROOT`, `DFBARGS`), with `pixelformat=RGB32` because DRM fbdev has no alpha channel |
| Cluster MCU | `LD_PRELOAD` ARM shim intercepts `/dev/i2c-0/1/2` `I2C_RDWR` (slave `0x77`); reads frames 0x00..0x0f from host-shared `/mnt/host/frames.bin`, logs UI writes to `/mnt/host/i2c_writes.log` |
| Other devices | `/dev/ark_i2c_mcu` ioctl `0x4004aa00` returns 2; `/dev/ark_jpeg` ioctls `0x4004e00d/0f/10` return status 0; `/dev/xs508` ioctl `0x6011` succeeds; `/proc/display` accepts writes/reads |
| Input | QEMU `virtio-tablet-device` (`/dev/input/event0`, absolute pointer/touchscreen) and `virtio-keyboard-device` (`/dev/input/event1`) |
| Host share | 9p virtio filesystem mounted at `/mnt/host` (frames, write log, replacement launcher binary) |

The original `Launcher` is started **without arguments** (its `main()` parses
only `-t:`/`-multimedia` and constructs `ArkApplication(..., GuiServer)`
directly; passing `-qws` as in `/etc/profile` makes getopt print `invalid
option -- 'q'` in this environment).

### Why the kernel/setup has a few requirements

- `-global virtio-mmio.force-legacy=false`: modern virtio is needed because
  `virtio-gpu` rejects legacy virtio (`VIRTIO_F_VERSION_1` required); legacy
  virtio-mmio on QEMU `virt` otherwise leaves fb/input unbound.
- `CONFIG_COMPAT_32BIT_TIME=y`: glibc 2.27 uses the time32 syscalls
  (`__NR_futex=240`, `clock_nanosleep`, ...); without it Launcher aborts with
  `The futex facility returned an unexpected error code`.
- `CONFIG_FRAMEBUFFER_CONSOLE=y`: generic DRM fbdev in Linux 6.6 only does the
  initial connector modeset when fbcon takes over; without it `/dev/fb0` exists
  as a shadow buffer but the QEMU scanout stays disabled/640x480.
- `libdirectfb_gal.so` is removed from the runtime rootfs and replaced by
  `libdirectfb_emugfx.so` (a no-acceleration DirectFB driver), because the
  ARK1680 `galcore` hardware/GPU does not exist in QEMU. DirectFB still paints
  everything through its software renderer into `/dev/fb0`.
- `pixelformat=RGB32` matches QEMU's XRGB8888 fbdev; the original ARGB setting
  made `FBIOPUT_VSCREENINFO` fail with `EINVAL` (`check_var` rejects format
  changes).

## Requirements

Already present on this machine: `qemu-system-arm` (tested 11.2), Docker,
Python 3, `mke2fs` (e2fsprogs), `curl`/`tar`/`xz`. No extra packages were
needed. On another machine install:

- `qemu-system-arm` (QEMU >= 8 with QMP `screendump` PNG support; 11.2 tested)
- Docker (builds the ARM cross toolchain/kernel; `setup.sh` runs containers)
- `e2fsprogs` for host `mke2fs` (fallback: runs `mke2fs` in the builder image)
- optional: a VNC viewer that supports unauthenticated VNC (macOS Screen Sharing prompts for a password; use the default cocoa window instead)
- tkinter GUI: `emu.py gui` auto-selects a Python with Tk >= 8.6 (here `/opt/homebrew/bin/python3.14`; Homebrew `python3` 3.15 lacks `_tkinter`, system Tk 8.5 hangs); on Linux install `python3-tk` if needed

The extracted cluster rootfs must be at
`drv/rootfs/1763745940/rootfs` (already present locally).

## Setup

```bash
# One-time (cached in .emulator/, ignored by git): builds Linux 6.6 zImage,
# ARM preload shim, DirectFB emugfx driver, runtime rootfs and ext4 image.
./emulator/setup.sh
./emulator/setup.sh --force   # rebuild everything from scratch
```

Downloads cached under `.emulator/cache/`: `linux-6.6.tar.xz` (kernel.org)
and the DirectFB 1.7.4 headers tarball (GitHub mirror; used only to compile
the tiny gfxdriver module).

## Quick start

```bash
# Boot the original Launcher with the "drive" scenario (main BGD background,
# 88 km/h, gear D, 78%, 412 km, 12:34, 22 C, no EV/HEV badge). Default is a
# native QEMU cocoa window (no password).
./emulator/emu.py start

# Edit individual MCU states live in a tkinter window (speed, battery, gear,
# range, temps, tyres, charging, ADAS, alarm, power-off, discharge, SpeedUp):
./emulator/emu.py gui

# Optional VNC backend instead (QEMU VNC has no auth; use a viewer that
# accepts no-auth, or use --display cocoa / --display none for screenshots):
# ./emulator/emu.py start --display vnc   # vnc://127.0.0.1:5901
# On macOS the built-in Screen Sharing app prompts for a password even though
# QEMU advertises security type None; use --display cocoa instead.

# Capture the current 800x480 display as PNG (QMP screendump)
./emulator/emu.py shot drive.png

# Or inject a named preset/JSON scenario; Launcher polls every 100 ms
./emulator/emu.py set charging
./emulator/emu.py shot charging.png

# Logs / state / stop
./emulator/emu.py log                 # QEMU serial + Launcher stderr
./emulator/emu.py log --writes -n 10  # UI -> MCU I2C writes (heartbeat/id1)
./emulator/emu.py status
./emulator/emu.py stop
```

### tkinter state GUI

```bash
./emulator/emu.py gui
# or with an explicit Tk 8.6+ interpreter:
# python3.14 emulator/gui.py
```

`emu.py gui` picks a Python interpreter with **Tk >= 8.6** and starts the
emulator in a cocoa window if it is not already running. On this Mac the
default Homebrew `python3` (3.15) has no tkinter, while `/usr/bin/python3`
ships the deprecated system Tk 8.5 — its window stays blank/hung on macOS 27.
A Python 3.14 with working Tk 9.x is installed here (for example
`/opt/homebrew/bin/python3.14` or `~/.local/bin/python3.14`) and is selected
automatically. Changes are
encoded to `.emulator/share/frames.bin` live (180 ms debounce) and appear in
the cluster on the next 100 ms poll. Tabs and editable fields:

| Tab (screen) | Fields |
|---|---|
| **Drive** (`0,0` or normal ADAS `2,0`) | speed, gear P/R/N/D, cabin temp (+/-), power unit/gauge + **show power gauge**, temp unit, clock, battery % + show LED, range, **Drive mode Normal/ECO/SPORT**, **Regeneration None/Standard/High**, background BGD/BGL (`WorkMode 2`), light/day theme, trip mode/value + **show trip**, four tyre pressures, powertrain badge `None/EV/HEV`, position lamp, **OK**, **parking brake**, **AVH**; **Steering cards** (when ADAS overlay is off): info-card selector `frame5.b1` and **Menu arrow hints** (`frame5.b2=0x04`); **merged ADAS controls** (overlay enable, alertID 0=normal/10 AEB/11 takeover/1-9 alarm, time/distance/override flags, TimeDis, distance zone, lanes, ego car), **ACC set speed** (`frame4.b3`, raw 0-255) and **ACC set-speed digits state** (`frame4.b0[5:4]`: hidden / grey on-idle / green active / no-change) |
| **Indicators** | all documented frame1 indicator LEDs: headlights/fog/turn signals, TPMS, ABS/brake/ESP/HDC, ACC/cruise/cruise control, PCW/BSD/GPF/ACC wait, EPS, SRS, charge/discharge/charge-connect, key, SVS, etc., plus LDW/TJA icon enums. Edits leave the visible screen as-is |
| **Charging** (`3,1`) | battery %, power kW, time known + hours/minutes, power minus sign, warm prompt, SafeSOC %, plan date mode/month/day/hour/minute |
| **Charge wait** (`3,4`) | battery %, start day mode/month/day/hour/minute, warm prompt, SafeSOC %, planned date/time |
| **Alarm** (`1,134`) | alertID (0..251) and payload bytes b2/b3/b4 (ID 134 door/belt bits in comments) |
| **Power-off** (`4,7`) | show time/mileage/consumption mask, hours, km, kWh |
| **Discharge** (`5,1`) | battery %, discharged kWh, warm prompt 0/1 |
| **SpeedUp** (`7,1`) | score sheet, timer seconds, road animation |

Each tab keeps its own `frame5` payload state while switching; the shared main
cluster fields stay applied. The toolbar has **Screenshot** (saves
`.emulator/gui-shot.png`) and **Reset to drive**.

> **Background looks black?** That is the Launcher's normal main-screen
> fallback when `WorkMode = frame0.b0[1:0]` is `0`/`3` (no background pixmap).
> The original car main background is selected by `WorkMode = 2`:
> `frame4.b0 bit1=0` -> `:/Bg/BGD.png` (dark), `bit1=1` -> `:/Bg/BGL.png`
> (light). It is not a GPU fault; the emulator renders the 800x480 BGD/BGL
> image in software. The `drive` preset now uses `WorkMode=2`, and the GUI
> **Main background** checkbox controls it.

> **EV/HEV indicator:** the original Launcher draws `LedEV`/`LedHEV` only if
> `frame1.b6` bit2/bit3 is set. A fully-EV car has no EV/HEV selector badge,
> so those bits stay 0; the old `drive` preset incorrectly had EV (bit2) set.
> The GUI exposes **Powertrain badge: None/EV/HEV** with `None` default.
>
> **Power gauge not showing?** `frame3.b4 bit2` (`m_PowerON`, misleading name)
> when **set** hides the power digits, unit and progress bar. The `drive`
> preset and GUI now clear it (0 = show gauge) and expose a "Show power gauge"
> checkbox. `frame3.b6` is kW; `frame6.b1 | frame6.b2<<8` is HP.
>
> **Trip mode/value not showing?** The trip readout is hidden unless raw
> `frame6.b0 bit6` is set; `frame0.b4[5:3]` selects ODO/TripA/TripB and
> `frame0.b5..b7` is the value. The `drive` preset sets bit6; GUI has "Show
> trip".
>
> **Mode / regeneration / OK / parking / AVH:** Normal mode is `frame0.b2 bit6`
> (`LedNomal`), ECO/SPORT are `frame1.b6` bits0/1; regeneration
> Standard/High is `frame3.b4[1:0]`; OK is `frame1.b5 bit7`; parking brake is
> `frame1.b2 bit0`; AVH is `frame1.b7[5:4]` (1 white, 2 green). All are
> exposed in the Drive tab (the rest of the indicator LEDs are in Indicators).
>
> **ADAS normal merged into Drive:** the original Launcher only activates the
> ADAS overlay widget while `informationMode == 2`; `alertID=0` is the normal
> no-alert view (lanes, ego car, distance/time gap) over the main cluster. In
> the car the MCU only switches to informationMode 2 when ACC/ADAS is active,
> which is why it appears to need ACC. The emulator's `drive` preset and GUI
> Drive tab now set `frame5 = [2, 0, 0x03, ...]` (Drive + normal ADAS); ticking
> "Show ADAS overlay" off returns to `informationMode=0` (tyre page). alertID
> 1-9/10/11 in the same tab are the alarm/AEB/takeover variants.
>
> **Steering-wheel menu / info cards:** Launcher never receives a steering-key
> event. The MCU maps menu/up/down presses to `frame5` state; Launcher only
> renders it. With ADAS off (`frame5.b0=0`), GUI **Info card** sets `b1`
> (Tyre pressure 0, Past 50 km 1, Total average 2, Acceleration 8, Average
> speed 9, Travel time 10, Theme mode 11, Close card 5, Base cluster 6,
> NullInterface 0xff) and **Menu arrow hints** sets `b2 = 0x04` while on
> (`b2=0` hides the arrows). First menu press → Tyre card (0) with arrows
> off; second press → arrows on; steering-wheel up/down changes the card id.
> Verified live in the GUI: tyre card + arrows, Past 50 km, Total average,
> Average speed, Travel time, Theme mode, Acceleration, NullInterface.
> See [17-steering-menu-and-panels.md](17-steering-menu-and-panels.md) for the
> static proof and the cards whose arrow handlers are not connected.
>
> **ADAS colours / ACC set speed:** green = activated/actively controlling,
> white/grey = on/idle, orange/amber = unavailable/degraded (on the owner's car
> orange ADAS usually comes with the "Intelligent camera is not available due
> to poor condition" alert; alarm ID not identified statically). The GUI labels
> reflect this: ACC set-speed state maps to `frame4.b0[5:4]` and speed to
> `frame4.b3`; ICC/ACC state (`frame1.b7[1:0]`) has "White/grey (on, idle)" and
> "Green (active control)"; ACC fault is orange; TJA (`frame3.b4[5:4]`: 1
> green active / 2 grey idle / 3 orange unavailable) and LDW (`frame3.b5[3:2]`:
> 1 green active / 2 orange unavailable / 3 grey idle) use colour-labelled
> combos. Orange has no set-speed digit asset, so set-speed digits hide.
> Presets `acc_idle` (grey: 100 km/h grey, ICC/TJA/LDW grey), `acc_active`
> (green: 100 km/h green, ICC/TJA/LDW green) and `acc_unavailable` (orange:
> ACC fault + TJA/LDW orange, set speed hidden) are verified visually.

Display options:

```bash
./emulator/emu.py start --display cocoa          # native QEMU window (default)
./emulator/emu.py start --display none           # headless, QMP shot only
./emulator/emu.py start --display vnc --vnc 127.0.0.1:2  # VNC :2 (port 5902)
```

## Testing a replacement launcher

```bash
./emulator/emu.py start --launcher ./path/to/my-launcher
# or with arguments:
./emulator/emu.py start --launcher ./path/to/my-launcher --launcher-args "--foo"
```

`guest-init` copies `/mnt/host/launcher` to `/tmp/custom-launcher` and runs it
with the same Qt4/DirectFB env and `LD_PRELOAD=/opt/byd-emu/emu_hw.so`.

Constraints for the replacement binary:

- **ARM32 little-endian EABI5 hard-float**, dynamically linked against
  libraries available in the rootfs (glibc 2.27, Qt 4.7.4, DirectFB 1.7.4,
  libstdc++, ...). A binary built with a modern toolchain may reference
  `GLIBC_2.34+` symbols and will not start under the rootfs glibc 2.27; build
  with glibc <= 2.31 (e.g. Debian bullseye cross toolchain, verified with a
  test binary requiring only `GLIBC_2.4`) or use the device's original
  Buildroot 4.9.4-class toolchain/Qt headers.
- A **static** ARM binary runs for framebuffer/evdev output, but `LD_PRELOAD`
  does not apply, so it will not see the fake `/dev/i2c-*` MCU devices.
- Display: `/dev/fb0` is 800x480, 32 bpp RGB32 (LE `BGRX`/`BGR` in memory,
  stride 3200 bytes) with fbdev deferred I/O; a plain `mmap`/write is enough.
  Qt4 QWS/DirectFB works automatically with the env from `guest-init`.
- Input: `/dev/input/event0` = QEMU virtio tablet (absolute pointer + BTN_LEFT),
  `/dev/input/event1` = virtio keyboard. The original Launcher's custom touch
  stays disabled (`QWS_ARK_TOUCH_DEVICE` unset), but a new launcher can read
  evdev directly or use DirectFB's `linux_input` driver. QEMU input events
  (QMP `send-key` / `input-send-event`) were verified to reach event0/event1;
  VNC uses the same QEMU input path. The default cocoa window also sends keyboard/pointer directly.
- MCU: `/dev/i2c-0` (also `-1/-2`) `I2C_RDWR` frames work through the shim;
  `/dev/ark_i2c_mcu`, `/dev/ark_jpeg`, `/dev/xs508`, `/proc/display` stubs are
  available to the dynamically linked launcher.

Example `launcher.c` that opens `/dev/fb0` and `/dev/i2c-0` was verified
end-to-end (compiled dynamically with Debian bullseye cross gcc; painted a
gradient, `open("/dev/i2c-0")` returned the fake fd).

## MCU scenarios

`emulator/scenarios.py` encodes 16 frames × 9 bytes (8 data bytes + additive
checksum = `frame_id + sum(data) mod 256`) and writes
`.emulator/share/frames.bin`. The shim serves frames 0x00..0x0f; the original
Launcher consumes 0x00..0x06 and 0x08.

```bash
./emulator/emu.py presets
./emulator/emu.py set drive
./emulator/emu.py set charging
```

| Preset | What it drives (visually verified with original Launcher) |
|---|---|
| `blank` | all-zero valid frames (default 0 state) |
| `drive` | main cluster + normal ADAS overlay (`frame5 = 2,0,0x03,1,2,1,1,0`), BGD background (WorkMode 2), 88 km/h, 32 kW, gear D, 78%, 412 km, 12:34, 22 C, 230 kPa tyres, ODO 12345, OK / NORMAL / Standard regen, position lamp, no EV/HEV badge |
| `tyres` | main cluster + tyre-pressure card without ADAS (`frame5 = 0,0,0,...`); first menu-press equivalent |
| `tyres_menu` | tyre-pressure card with arrow hints (`frame5 = 0,0,0x04,...`); second menu-press equivalent |
| `acc_idle` | ACC/ICC on but idle (grey): 100 km/h grey set speed, ICC/TJA/LDW grey |
| `acc_active` | ACC/ICC actively controlling (green): 100 km/h green set speed, ICC/TJA/LDW green |
| `acc_unavailable` | ACC/ADAS unavailable (orange): ACC fault + TJA/LDW orange, set speed hidden |
| `charging` | charge screen (`frame5.b0=3,b1=1`): 62%, 12.3 kW (raw 123), 2 h 15 min, SafeSOC 20%, plan 02/12 14:10 |
| `charge_connected` | charging connection screen (`3,0`), 62% |
| `charge_wait` | plan/wait screen (`3,4`): "Charging start time 12:45 Tomorrow", SafeSOC 20%, plan 14:10 12m 02d |
| `discharge` | V2L discharge screen (`5,1`): 45%, 100.0 kWh (raw 1000) |
| `adas_aeb` | ADAS overlay (`2,10`): AEB icon, red car, orange zone, green lanes (same Drive screen, alertID 10) |
| `alarm_door` | alarm screen (`1,134`): door/belt layout, all doors/hatches/belts open |
| `poweroff` | power-off journey (`4,0x07`, WorkMode 1): 12.0 h, 162 km, 15.6 kWh |
| `speedup` | SpeedUp/race screen (`7`): road animation (`frame4.b1=1`), score sheet, 05.45 s |

Custom JSON scenarios extend a preset and override raw frames; bytes can be
an 8-integer list or a 16-hex-digit string:

```json
{
  "base": "drive",
  "frames": {
    "0": "00 64 00 16 03 00 00 00",
    "5": [3, 1, 80, 0, 12, 4, 30, 0]
  }
}
```

```bash
./emulator/emu.py set ./my-scenario.json
```

Note: frame 0x05 is multiplexed; see `docs/08-mcu-frame-map.md` and
`docs/12-feature-maps.md` for class/selector meanings. The `adas_aeb` preset
uses `informationMode=2`, alertID 10 and `WorkMode=0` (verified visually with
the original Launcher).

## Files

| Path | Purpose |
|---|---|
| `emulator/emu.py` | host CLI: `start`, `stop`, `status`, `set`, `shot`, `log`, `presets`, `setup` |
| `emulator/scenarios.py` | preset definitions + JSON scenario loader/encoder |
| `emulator/gui.py` | tkinter control panel for live individual MCU states (`emu.py gui`) |
| `emulator/test_scenarios.py` | self-checks for frame checksums/presets/JSON (`python3 emulator/test_scenarios.py`; GUI self-check `python3.14 emulator/gui.py --selftest`) |
| `emulator/setup.sh` | builds kernel/shim/gfxdriver/rootfs image into `.emulator/` |
| `emulator/build/Dockerfile` | Debian cross-build container (ARMHF toolchain + kernel deps) |
| `emulator/build/build-kernel.sh` | kernel config + `zImage` build |
| `emulator/build/dfb-include/` | minimal DirectFB 1.7.4 build headers for the emugfx module |
| `emulator/guest/emu_hw.c` | ARM `LD_PRELOAD` fake MCU/device shim |
| `emulator/guest/dfb_emugfx.c` | minimal DirectFB software-only gfxdriver |
| `emulator/guest/guest-init.sh` | PID 1 guest init: mounts, Qt env, launcher selection |
| `.emulator/` (ignored) | cached sources, `out/zImage`, `rootfs.ext4`, `share/frames.bin`, logs, screenshots |

## Limitations

- No ARK1680 SoC peripherals: no `galcore` GPU, `ark_jpeg` H.264 codec, real
  touchscreen controller, USB/SD update path, CAN gateway or MCU firmware.
  `ark_jpeg`/`ark_i2c_mcu` ioctls are just successful stubs; GPU acceleration
  is replaced by DirectFB software rendering. The original kernel 3.4.0 is
  replaced by mainline 6.6 for QEMU `virt`.
- MCU reads are always served with the checksums the host encoder computed;
  there is no invalid-checksum/error-injection mode (to test error handling,
  write a raw `frames.bin` with bad checksums directly).
- The original Launcher has no active touch input (its own
  `QWS_ARK_TOUCH_DEVICE` is unset); a new launcher must read evdev/tablet
  (event0) or keyboard (event1) itself.
- VNC/QMP capture and the CLI were tested on macOS arm64 with QEMU 11.2.0.
  Screen recording/audio, suspend/resume and multi-display are not modelled.
- The original Launcher startup animation (`START.mov`) and update daemon are
  not run by `guest-init`; only the launcher UI and its Qt/DirectFB/MCU
  environment are booted. `/etc/profile`, `appDaemon.sh` and `UsbMonitorUpdate`
  are deliberately bypassed.
