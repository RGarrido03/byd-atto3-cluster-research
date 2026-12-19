# UI layout and animations

## How the UI is drawn

The driver UI is a **Qt4 Widgets tree**, not a video and not a declarative
layout:

- Each element is a `QWidget`/`QLabel` holding `QPixmap`s loaded from the
  `.rcc` resources (`:/MainImages/Main/dark/TripA.png`,
  `:/MainImages/SpeedUp/SpeedUp3.png`, per-digit number images such as
  `dt60_1.png`, warning icons, ...). Some widgets also paint in `paintEvent`
  with `QPainter`.
- **Positions and sizes are C++ constants**, passed to
  `QWidget::setGeometry(QRect)`. Example from `HA2ENADASAEBWidget`'s
  constructor: `mov r2, #0xe4` / `mov r3, #0xc4` right before `setGeometry` -
  the icon geometry is an immediate operand in ARM code.
  `HA2ENWidget::resizeEvent` and
  `Widget::geometryFit`/`widthScalabilityFactor`/`heightScalabilityFactor`
  rescale for WVGA vs WSVGA.

So the "transparent pictures stacked" intuition is right for the *look*, but
the *stacking order and coordinates* live in code, not in the theme files.

## Moving an element (e.g. speed to the centre)

You cannot do it by editing a PNG. Options:

1. **Patch the binary** (feasible): find the `setGeometry` call of the widget
   you want (symbols are present, e.g. `HA2ENWidget::resizeEvent`, or the
   constructor of the screen class) and change the `mov`/`movw` immediates for
   x/y. Watch out for `resizeEvent` recomputing geometry and for the WVGA/
   WSVGA scaling factors - patch both paths or force one.
2. **Rebuild the app** from source (not available) or **write your own Qt4
   app** - full control over layout.
3. **Bake it into the background**: replace the background PNG with your own
   composition and hide the original widgets (needs at least small code
   patches to hide them).

The speed readout is made of several labels (digits, unit, maybe a shadow), so
moving it means moving each of them consistently.

## Animations

- The app is fully capable of timer animations - it already uses them.
  `RoadAnimation`'s constructor sets a `QTimer` interval of **42 ms**
  (≈24 fps) and connects it to `updateEvent()` for the lane/road animation.
  A 20 ms timer is used for the MCU handshake.
- Vehicle widgets are **data-driven**: they repaint when MCU frames arrive
  (`frame_0x05_B0_x_Changed`, `mainInterface...`, `powerSpeed...`), so their
  rate is the MCU frame rate, not a fixed fps.
- The **ADAS** "car gets closer/farther" is **not** a frame sequence like the
  boot animation: `adas.rcc` contains a single `Car0.png`, plus
  `Distance0..3`, `L0..L3`/`R0..R3` lane images and `TimeDis1..4`. The code has
  `showCar0State(int)`, `showDistantInterval(int, int)`, `showLeftLine(int)`,
  `showRightLine(int)`, `showTakeOverState(int)` - it selects images/states
  from MCU values. It is discrete state switching, not interpolated motion.
- The **boot animation is** a real frame sequence (73 JPEG frames in this
  package), but the BANII container stores **no timestamps or fps** - the
  playback pace lives in the player (kernel/MCU boot path), not in the file.

## Adding smooth motion

Feasible, but it means adding code, not just changing a constant:

- In a patched Launcher: hook the ADAS widget's state updates and drive a
  `QPropertyAnimation` (or a 42 ms `QTimer` like the existing road animation)
  that interpolates the car label's geometry/scale between the discrete MCU
  states.
- In your own Qt4 app: trivial - you own the widgets.
- In the Qt5 fission cluster: QML animations are already available and easy
  to edit in `cluster_theme*.rcc`.

The hardware can clearly do it: the 800x480 UI already runs a ~24 fps pixmap
animation, and the 42 ms timer is a good reference for a safe frame budget.
