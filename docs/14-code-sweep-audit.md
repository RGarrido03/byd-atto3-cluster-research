# Code sweep audit: what was missing, what remains

Systematic audit of `/usr/bin/Launcher` (this build), not just a memory check:

- every function whose constant-base register resolves to the decoded-state
  block (`Protocol_ST::App` / `Protocol_ST::Sys::srcDataBuf`, 0x1cec68) was
  listed and its state/raw-buffer offsets compared with docs 08–13
  (262 functions touch the state);
- all `:/...` resource strings referenced by the code were cross-checked
  against documented classes/assets;
- all frame raw bytes used by the UI were tabulated against ProcessData's
  frames 0..6 (raw frame access: frames 0–6, frame 6 b3/b4, frame 8 b1,
  frame 5 class-7 payload for SpeedUp).

Result: no hidden MCU frame or decoded-state field was found beyond what docs
08–13 describe. The sweep did surface a few small consumer details not
previously written down (below), plus confirmation that several classes are
container/utility/dead code rather than missing decodes.

## Newly filled small gaps

### Telephony overlays (alertIDs 135–139)

When `informationMode == 1` and `frame5.b1` (`alertID`) is 135..139,
`HA2ENWidget::onAlarmInfo()` routes to five small overlay widgets instead of
the alarm-image switch (mapping from the widget ctor field offsets):

| alertID | Widget (`HA2ENWidget` field) | Data |
|---:|---|---|
| 135 (0x87) | `HA2ENTelePhoneCallingWidget` (+0x440) | none, theme only |
| 136 (0x88) | `HA2ENTelePhoneDialingWIdget` (+0x450) | none, theme only |
| 137 (0x89) | `HA2ENTelePhoneInCallWidget` (+0x44c) | `frame5.b2,b3,b4` stored into widget fields +0x18,+0x1c,+0x20 |
| 138 (0x8a) | `HA2ENTelePhoneCallOverWidget` (+0x448) | `frame5.b2,b3,b4` stored into widget fields +0x18,+0x1c,+0x20 |
| 139 (0x8b) | `HA2ENTelePhoneMuteWidget` (+0x444) | none, theme only |

`alertID 0xff` closes the small overlay. Phone widget `showEvent()` only reads
raw frame4.b0 bit1 for theme (`TelePhoneImages` vs `TelePhoneImages_light`);
the rest are static/animated assets (`Calling.png`, `InCall.png`,
`CallFrame.png`, `CallBar0..17.png`, `CallColon.png`, `AnswerIcon.png`,
`HangupIcon.png`, `Neglect.png`, `SmallInterfaceBg*.png`). The three stored
bytes are rendered by the InCall/CallOver overlay (`+0x18/+0x1c/+0x20`);
their exact semantics (call duration/countdown digits) are not proven
statically. No other frame data drives the phone overlays.

### Container / lifecycle classes

- The actual top-level App widget is `MainWidget` (constructed by
  `LauncherPrivate::initializeParent()`), which owns `MainWidgetPrivate`.
  `MainWidgetPrivate::initializeHA2EnWidget()` constructs
  `HA2ENMainWidget`. `MainWidget::onActivated()` only handles activation/device
  checks (`PRODUCT=5ac/` string) and has no MCU frame decode.
- `Widget` is the base class (theme path/geometry helpers); `HA2ENWidget` etc.
  derive from it. No extra frame decode.
- `HA2ENNullInterface::on_Frame_0x05_B0_0_Changed()` (0x13f368) reads raw
  `frame5.b2` (`srcDataBuf+0x2a`) and passes it to `showMenuIndex()` — just
  the two arrow labels' visibility for infoID 0xff; no new field.
- `HA2ENStartUpAnimationWidget` has no constructor callers anywhere in
  Launcher (only vtable/meta data): dead code in this build. Boot animation is
  handled outside this class (bootanimation partition / START.mov).

### Non-MCU utility code

- `check_encrypt()` opens `/dev/xs508` and `/tmp/encrypt` (license/encryption
  check, ret value logged) — not display/MCU.
- `MultimediaPrivate` refers to `/com/arkmicro` (DBus service), `Util` uses
  `/proc/self`, `find_device` scans `/sys/bus`: media/device plumbing, no MCU
  frames.

## Coverage confirmation from the sweep

- All frame raw bytes used by UI are within documented range: frame0/1/2/3/4/
  5/6 plus raw `frame6.b3` (carColorType), `frame6.b4` (language — already
  documented in doc 12 §6), and `frame8.b1` (TSR prompt). No frame 7 or other
  unaccounted raw frame exists; frame6 b5..b7 remain unused.
- The 13 `itemACC*` / `itemNotice*` fields (+0x21d..+0x229) are still
  confirmed dead (no reads/writes anywhere).
- Decoded-state fields that only ProcessData writes and no UI reads remain
  documented as vestigial (`m_Direction`, `itemLDW`/`itemNoticeTakeOrient`,
  `remainDischargeTime`, etc.).
- Resource-string classes not in docs are only the telephony overlay assets
  (above), media/DBus plumbing, and unreferenced leftover images already
  listed in the earlier docs.
