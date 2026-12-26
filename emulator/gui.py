#!/usr/bin/python3
"""Tkinter control panel for the driver-display emulator MCU frames."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import emu  # noqa: E402
import scenarios  # noqa: E402

TABS = ["Drive", "Indicators", "Charging", "Charge wait", "Alarm",
        "Power-off", "Discharge", "SpeedUp"]
PRESET_BY_TAB = {
    "Charging": "charging",
    "Charge wait": "charge_wait",
    "Alarm": "alarm_door",
    "Power-off": "poweroff",
    "Discharge": "discharge",
    "SpeedUp": "speedup",
}

# frame1 single-bit indicator LEDs (label, key, byte, bit)
LED_SINGLE = [
    ("Headlight / high beam", "headlight", 0, 0),
    ("All-weather lights", "allweather", 0, 1),
    ("Front fog", "frontfog", 0, 2),
    ("Left turn", "tul", 0, 3),
    ("Mud mode", "mud", 0, 4),
    ("Sand mode", "sand", 0, 5),
    ("Snow mode", "snow", 0, 6),
    ("Right turn", "tur", 0, 7),
    ("AFS", "afs", 1, 0),
    ("Rear fog", "rearfog", 1, 3),
    ("Charging LED", "charge_led", 1, 4),
    ("PBF", "pbf", 1, 5),
    ("PBOH", "pboh", 1, 6),
    ("TPMS", "tpms", 1, 7),
    ("Seat belt", "seatbelt", 2, 1),
    ("Power limit", "powerlimit", 2, 2),
    ("SRS", "srs", 2, 3),
    ("ACC fault / unavailable (orange)", "accfault", 2, 4),
    ("Cruise", "cruise", 2, 5),
    ("Cruise control", "cruisectrl", 2, 6),
    ("Main alert", "mainalert", 2, 7),
    ("Friction", "friction", 3, 0),
    ("EPS", "eps", 3, 2),
    ("Dynamo overheat", "dynamooh", 3, 3),
    ("Drive motor temp overheat", "dyntpoh", 3, 4),
    ("Water overheat", "wateroh", 3, 5),
    ("Power brake", "powerbreak", 3, 6),
    ("Charge connect", "chargeconnect", 3, 7),
    ("Discharge LED", "discharge_led", 4, 0),
    ("ESP OFF", "espoff", 4, 2),
    ("ESP", "esp", 4, 3),
    ("HDC", "hdc", 4, 4),
    ("HDC fault", "hdcfault", 4, 5),
    ("HDC set", "hdcset", 4, 6),
    ("Oil pressure low", "oilpress", 4, 7),
    ("Engine / SVS", "svs", 5, 0),
    ("Key", "key", 5, 1),
    ("TJAS", "tjas", 5, 2),
    ("Traffic", "traffic", 5, 3),
    ("ABS", "abs", 5, 4),
    ("Brake", "brake", 5, 5),
]

# frame1 2-bit enum LEDs (label, key, byte, shift, values)
LED_ENUMS = [
    ("Auto lamp", "autolamp", 6, 4, ["Off", "On", "White", "Blue"]),
    ("Blind spot (BSD)", "bsd", 6, 6, ["Off", "Yellow", "On", "Hidden"]),
    ("ICC/ACC state", "accwait", 7, 0,
     ["Hidden", "White/grey (on, idle)", "Green (active control)", "No change (3)"]),
    ("PCW", "pcw", 7, 2, ["Off", "On", "Red", "Yellow"]),
    ("GPF", "gpf", 7, 6, ["Off", "On", "Green", "No change"]),
]

# main info-card selector frame5.b1 when informationMode == 0 (ADAS off)
CARD_CHOICES = [
    ("Tyre pressure (0)", 0),
    ("Past 50 km (1)", 1),
    ("Total average (2)", 2),
    ("Acceleration (8)", 8),
    ("Average speed (9)", 9),
    ("Travel time (10)", 10),
    ("Theme mode (11)", 11),
    ("Close card (5)", 5),
    ("Base cluster (6)", 6),
    ("NullInterface (0xff)", 0xff),
]
CARD_VALUES = dict(CARD_CHOICES)

TJA_CHOICES = ["Hidden", "Green (active)", "Grey (on, idle)", "Orange (unavailable)"]
LDW_CHOICES = ["Hidden", "Green (active)", "Orange (unavailable)", "Grey (on, idle)"]
CRUISE_CHOICES = ["Hidden", "Grey (on, idle)", "Green (active)", "No change (3)"]


def clamp(v, lo, hi):
    return max(lo, min(hi, int(v)))


def load_frames_bin(path):
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    if len(raw) != 144:
        return None
    return {i: list(raw[i * 9:i * 9 + 8]) for i in range(16)}


class App:
    def __init__(self, root, frames_path=None):
        self.root = root
        self.frames_path = Path(frames_path) if frames_path else emu.SHARE / "frames.bin"
        self.updating = False
        self.pending = None
        frames = load_frames_bin(self.frames_path) or scenarios.drive()
        self.frames = {i: list(frames.get(i, [0] * 8)) for i in range(16)}
        self.active_tab = self.tab_for_frames()
        self.payload_tab = self.active_tab
        self.tab_state = {self.payload_tab: list(self.frames[5])}

        root.title("BYD cluster emulator - MCU control")
        root.geometry("1060x710")
        root.minsize(980, 650)

        self._create_vars()
        self._build_ui()
        self.refresh_vars()
        self.apply_all(write=False)

    # ---------------- screen/tab helpers ----------------
    def tab_for_frames(self):
        b0, b1 = self.frames[5][0], self.frames[5][1]
        if b0 == 1:
            return "Alarm"
        if b0 == 2:
            return "Drive"
        if b0 == 3 and b1 == 4:
            return "Charge wait"
        if b0 == 3:
            return "Charging"
        if b0 == 4:
            return "Power-off"
        if b0 == 5:
            return "Discharge"
        if b0 == 7:
            return "SpeedUp"
        return "Drive"

    def default_payload(self, tab):
        if tab == "Drive":
            return list(scenarios.PRESETS["drive"][0]()[5])
        return list(scenarios.PRESETS[PRESET_BY_TAB[tab]][0]()[5])

    # ---------------- tk variables ----------------
    def _create_vars(self):
        self.vars = []
        def iv(v=0):
            x = tk.IntVar(value=v); self.vars.append(x); return x
        def dv(v=0.0):
            x = tk.DoubleVar(value=v); self.vars.append(x); return x
        def bv(v=False):
            x = tk.BooleanVar(value=v); self.vars.append(x); return x
        def sv(v=""):
            x = tk.StringVar(value=v); self.vars.append(x); return x

        # Drive/main cluster
        self.speed = iv()
        self.gear = sv("P")
        self.cabin_temp = iv()
        self.power_unit = sv("kW")
        self.power_val = iv()
        self.show_power_gauge = bv(True)
        self.temp_unit = sv("°C")
        self.battery = iv()
        self.show_battery = bv(True)
        self.range_km = iv()
        self.clock_hour = iv()
        self.clock_min = iv()
        self.background = bv(True)
        self.light_theme = bv(False)
        self.trip_mode = sv("ODO")
        self.trip_value = iv()
        self.show_trip = bv(True)
        self.tyre_fl = iv(); self.tyre_fr = iv(); self.tyre_bl = iv(); self.tyre_br = iv()
        self.badge = sv("None")
        self.position_lamp = bv(True)
        self.ok_led = bv(True)
        self.parking_brake = bv(False)
        self.avh = sv("Off")
        self.drive_mode = sv("Normal")
        self.regen = sv("Standard")

        # Steering-menu info cards (informationMode 0; frame5 b1/b2)
        self.card_choice = sv(CARD_CHOICES[0][0])
        self.menu_arrows = bv(False)

        # ADAS normal/AEB fields (shown in the Drive tab; informationMode=2)
        self.adas_enabled = bv(True)
        self.adas_alert = iv()
        self.adas_time_en = bv(False)
        self.adas_dist_en = bv(False)
        self.adas_override = bv(False)
        self.adas_time_val = iv()
        self.adas_dist_val = iv()
        self.adas_left = iv(); self.adas_right = iv()
        self.adas_car = sv("centre")
        self.cruise_speed = iv()
        self.cruise_state = sv(CRUISE_CHOICES[0])

        # LEDs tab
        self.led_vars = {key: bv(False) for _, key, _, _ in LED_SINGLE}
        self.led_enums = {key: sv("Off") for _, key, _, _, _ in LED_ENUMS}
        self.ldw = sv(LDW_CHOICES[0])   # frame3.b5[3:2]
        self.tja = sv(TJA_CHOICES[0])   # frame3.b4[5:4]

        # Charging + plan (SafeSOC/plan shared with charge-wait)
        self.chg_battery = iv()
        self.chg_power_kw = dv()
        self.chg_time_known = bv(True)
        self.chg_hours = iv()
        self.chg_mins = iv()
        self.chg_power_minus = bv(False)
        self.chg_prompt = iv()
        self.plan_safesoc = iv()
        self.plan_mode = sv("Today")
        self.plan_month = iv(1); self.plan_day = iv(1)
        self.plan_hour = iv(0); self.plan_min = iv(0)
        self.wait_mode = sv("Today")
        self.wait_month = iv(1); self.wait_day = iv(1)
        self.wait_hour = iv(0); self.wait_min = iv(0)

        # Alarm
        self.alarm_id = iv()
        self.alarm_b2 = iv(); self.alarm_b3 = iv(); self.alarm_b4 = iv()
        # Power-off
        self.po_time_en = bv(True); self.po_mileage_en = bv(True); self.po_cons_en = bv(True)
        self.po_time_h = dv(); self.po_km = iv(); self.po_kwh = dv()
        # Discharge
        self.dis_battery = iv(); self.dis_kwh = dv(); self.dis_prompt = iv()
        # SpeedUp
        self.su_scores = bv(True); self.su_sec = dv(); self.su_anim = bv(True)

        for var in self.vars:
            var.trace_add("write", self._on_var_change)

    # ---------------- widgets ----------------
    def _spin(self, parent, row, col, label, var, lo, hi, inc=1, width=7):
        ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=(8, 4), pady=3)
        sp = tk.Spinbox(parent, from_=lo, to=hi, increment=inc, textvariable=var,
                        width=width, justify="right")
        sp.grid(row=row, column=col + 1, sticky="w", padx=(0, 8), pady=3)
        return sp

    def _combo(self, parent, row, col, label, var, values, width=11):
        ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=(8, 4), pady=3)
        cb = ttk.Combobox(parent, textvariable=var, values=values, state="readonly", width=width)
        cb.grid(row=row, column=col + 1, sticky="w", padx=(0, 8), pady=3)
        return cb

    def _check(self, parent, row, col, label, var, colspan=2):
        cb = ttk.Checkbutton(parent, text=label, variable=var)
        cb.grid(row=row, column=col, columnspan=colspan, sticky="w", padx=8, pady=3)
        return cb

    def _build_ui(self):
        top = ttk.Frame(self.root); top.pack(fill="x", padx=8, pady=(6, 2))
        self.status_top = ttk.Label(top, text="")
        self.status_top.pack(side="left")
        ttk.Button(top, text="Screenshot", command=self.do_screenshot).pack(side="right", padx=(4, 0))
        ttk.Button(top, text="Reset to drive", command=self.reset_drive).pack(side="right", padx=(4, 0))

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=4)
        self.tab_frames = {}
        for name in TABS:
            fr = ttk.Frame(self.notebook)
            self.notebook.add(fr, text=name)
            self.tab_frames[name] = fr
            if name == "Drive":
                self._build_drive_tab(fr)
            elif name == "Indicators":
                self._build_indicators_tab(fr)
            else:
                self._build_screen_tab(name, fr)

        self.status_bottom = ttk.Label(self.root, text="", anchor="w")
        self.status_bottom.pack(fill="x", padx=8, pady=(2, 6))

        self.notebook.select(TABS.index(self.active_tab))
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)
        self.update_top_status()

    def _build_drive_tab(self, fr):
        for i in range(3):
            fr.columnconfigure(i, weight=1)
        c0 = ttk.LabelFrame(fr, text="Gauges & driving"); c0.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        c1 = ttk.LabelFrame(fr, text="Trip / tyres / status"); c1.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        c2 = ttk.LabelFrame(fr, text="Steering cards / ADAS"); c2.grid(row=0, column=2, sticky="nsew", padx=6, pady=6)

        r = 0
        self._spin(c0, r, 0, "Speed (km/h)", self.speed, 0, 240); r += 1
        self._combo(c0, r, 0, "Gear", self.gear, ["P", "R", "N", "D"], 5); r += 1
        self._spin(c0, r, 0, "Cabin temp", self.cabin_temp, -40, 85); r += 1
        self._combo(c0, r, 0, "Power unit", self.power_unit, ["kW", "HP"], 5); r += 1
        self._spin(c0, r, 0, "Power gauge value", self.power_val, 0, 255); r += 1
        self._check(c0, r, 0, "Show power gauge (clear m_PowerON bit)", self.show_power_gauge, 2); r += 1
        self._combo(c0, r, 0, "Temp unit", self.temp_unit, ["°C", "°F"], 5); r += 1
        self._spin(c0, r, 0, "Battery %", self.battery, 0, 100); r += 1
        self._check(c0, r, 0, "Show battery % LED", self.show_battery, 2); r += 1
        self._spin(c0, r, 0, "Range (km)", self.range_km, 0, 999); r += 1
        self._spin(c0, r, 0, "Clock hour", self.clock_hour, 0, 23); r += 1
        self._spin(c0, r, 0, "Clock minute", self.clock_min, 0, 59); r += 1
        self._combo(c0, r, 0, "Drive mode", self.drive_mode, ["Normal", "ECO", "SPORT"], 8); r += 1
        self._combo(c0, r, 0, "Regeneration", self.regen, ["None", "Standard", "High"], 9); r += 1
        self._check(c0, r, 0, "Main background (BGD/BGL, WorkMode 2)", self.background, 2); r += 1
        self._check(c0, r, 0, "Light/day background + theme (BGL)", self.light_theme, 2); r += 1

        r = 0
        self._combo(c1, r, 0, "Trip mode", self.trip_mode, ["ODO", "Trip A", "Trip B"], 8); r += 1
        self._spin(c1, r, 0, "Trip value", self.trip_value, 0, 9999999, width=10); r += 1
        self._check(c1, r, 0, "Show trip (frame6.b0 bit6)", self.show_trip, 2); r += 1
        self._spin(c1, r, 0, "Tyre FL (kPa)", self.tyre_fl, 0, 1021); r += 1
        self._spin(c1, r, 0, "Tyre FR (kPa)", self.tyre_fr, 0, 1021); r += 1
        self._spin(c1, r, 0, "Tyre BL (kPa)", self.tyre_bl, 0, 1021); r += 1
        self._spin(c1, r, 0, "Tyre BR (kPa)", self.tyre_br, 0, 1021); r += 1
        self._combo(c1, r, 0, "Powertrain badge", self.badge, ["None", "EV", "HEV"], 6); r += 1
        self._check(c1, r, 0, "Position lamp icon", self.position_lamp); r += 1
        self._check(c1, r, 0, "OK indicator", self.ok_led); r += 1
        self._check(c1, r, 0, "Parking brake indicator", self.parking_brake); r += 1
        self._combo(c1, r, 0, "Auto Vehicle Hold (AVH)", self.avh, ["Off", "White", "Green"], 8); r += 1

        r = 0
        self._combo(c2, r, 0, "Info card (ADAS off)", self.card_choice,
                    [label for label, _ in CARD_CHOICES], 21); r += 1
        self._check(c2, r, 0, "Menu arrow hints (frame5.b2=0x04)", self.menu_arrows, 2); r += 1
        self._check(c2, r, 0, "Show ADAS overlay in Drive (informationMode 2)", self.adas_enabled, 2); r += 1
        self._spin(c2, r, 0, "alertID (0 none, 1-9 alarm, 10 AEB, 11 takeover)", self.adas_alert, 0, 11); r += 1
        self._check(c2, r, 0, "Time interval enabled (b2.0)", self.adas_time_en, 2); r += 1
        self._check(c2, r, 0, "Distance zone enabled (b2.1)", self.adas_dist_en, 2); r += 1
        self._check(c2, r, 0, "Override / take-over (b2.4)", self.adas_override, 2); r += 1
        self._spin(c2, r, 0, "TimeDis (0..3, 4=hide)", self.adas_time_val, 0, 4); r += 1
        self._spin(c2, r, 0, "Distance zone (0..3, 4=hide)", self.adas_dist_val, 0, 4); r += 1
        self._spin(c2, r, 0, "Left lane (0..3, 4=hide)", self.adas_left, 0, 4); r += 1
        self._spin(c2, r, 0, "Right lane (0..3, 4=hide)", self.adas_right, 0, 4); r += 1
        self._combo(c2, r, 0, "Ego car position", self.adas_car, ["centre", "left", "right", "hide"], 8); r += 1
        self._spin(c2, r, 0, "ACC set speed (frame4.b3, raw)", self.cruise_speed, 0, 255); r += 1
        self._combo(c2, r, 0, "ACC set-speed digits state", self.cruise_state, CRUISE_CHOICES, 18); r += 1
        ttk.Label(c2, text="ADAS colours: green = active, grey/white = on/idle,\norange = unavailable/fault (often with camera alert).\nSteering keys never reach Launcher: MCU sets b0/b1/b2.\nADAS off: b1=card, b2=4 arrows (1st menu: tyre+off;\n2nd: arrows). ADAS on: b0=2, b1=alertID, b2=flags.",
                  foreground="#666", justify="left").grid(row=r, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 4))

    def _build_indicators_tab(self, fr):
        # Split the single-bit list across 3 columns, then distribute enums.
        for i in range(3):
            fr.columnconfigure(i, weight=1)
        headings = ["Lights & body", "Assist & warnings", "Vehicle status"]
        frames = []
        rows = []
        for i, h in enumerate(headings):
            f = ttk.LabelFrame(fr, text=h)
            f.grid(row=0, column=i, sticky="nsew", padx=6, pady=6)
            frames.append(f); rows.append(0)
        chunk = (len(LED_SINGLE) + 2) // 3
        for idx, (label, key, _byte, _bit) in enumerate(LED_SINGLE):
            col = min(2, idx // chunk)
            self._check(frames[col], rows[col], 0, label, self.led_vars[key]); rows[col] += 1
        for idx, (label, key, _byte, _shift, values) in enumerate(LED_ENUMS):
            col = idx % 3
            self._combo(frames[col], rows[col], 0, label, self.led_enums[key], values, 12); rows[col] += 1
        self._combo(frames[2], rows[2], 0, "LDW icon", self.ldw, LDW_CHOICES, 21); rows[2] += 1
        self._combo(frames[2], rows[2], 0, "TJA icon", self.tja, TJA_CHOICES, 21); rows[2] += 1
        ttk.Label(frames[2], text="ADAS colour rule: green = active, grey/white = on/idle,\norange = unavailable/fault. Mode (Normal/ECO/SPORT),\nbadge, OK, parking brake, AVH, ACC set speed, power\ngauge, trip and regeneration are in the Drive tab.",
                  foreground="#666", justify="left").grid(row=rows[2], column=0, columnspan=2, sticky="w", padx=8, pady=(10, 4))

    def _plan_widgets(self, p):
        r = 0
        self._spin(p, r, 0, "SafeSOC % (frame4.b7)", self.plan_safesoc, 0, 100); r += 1
        self._combo(p, r, 0, "Plan date mode", self.plan_mode, ["Today", "Tomorrow", "Explicit date", "Hidden"], 12); r += 1
        self._spin(p, r, 0, "Plan month", self.plan_month, 1, 12); r += 1
        self._spin(p, r, 0, "Plan day", self.plan_day, 1, 31); r += 1
        self._spin(p, r, 0, "Plan hour", self.plan_hour, 0, 23); r += 1
        self._spin(p, r, 0, "Plan minute", self.plan_min, 0, 59); r += 1

    def _build_screen_tab(self, name, fr):
        if name == "Charging":
            l = ttk.LabelFrame(fr, text="Charging (frame5.b0=3, b1=1)"); l.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            p = ttk.LabelFrame(fr, text="SafeSOC and scheduled plan (frame4 / frame5 b1=4)"); p.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
            fr.columnconfigure(0, weight=1); fr.columnconfigure(1, weight=1)
            r = 0
            self._spin(l, r, 0, "Battery %", self.chg_battery, 0, 100); r += 1
            self._spin(l, r, 0, "Power (kW)", self.chg_power_kw, 0, 409.5, 0.1, width=8); r += 1
            self._check(l, r, 0, "Charge time known (show hours/min)", self.chg_time_known, 2); r += 1
            self._spin(l, r, 0, "Hours left", self.chg_hours, 0, 99); r += 1
            self._spin(l, r, 0, "Minutes left", self.chg_mins, 0, 59); r += 1
            self._check(l, r, 0, "Power minus sign", self.chg_power_minus, 2); r += 1
            self._spin(l, r, 0, "Warm prompt ID", self.chg_prompt, 0, 9); r += 1
            self._plan_widgets(p)
        elif name == "Charge wait":
            l = ttk.LabelFrame(fr, text="Charge wait/plan (frame5.b0=3, b1=4)"); l.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            p = ttk.LabelFrame(fr, text="SafeSOC and scheduled plan"); p.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
            fr.columnconfigure(0, weight=1); fr.columnconfigure(1, weight=1)
            r = 0
            self._spin(l, r, 0, "Battery %", self.chg_battery, 0, 100); r += 1
            self._combo(l, r, 0, "Start day mode", self.wait_mode, ["Today", "Tomorrow", "Explicit date", "Hidden"], 12); r += 1
            self._spin(l, r, 0, "Start month", self.wait_month, 1, 12); r += 1
            self._spin(l, r, 0, "Start day", self.wait_day, 1, 31); r += 1
            self._spin(l, r, 0, "Start hour", self.wait_hour, 0, 23); r += 1
            self._spin(l, r, 0, "Start minute", self.wait_min, 0, 59); r += 1
            self._spin(l, r, 0, "Warm prompt ID", self.chg_prompt, 0, 9); r += 1
            self._plan_widgets(p)
        elif name == "Alarm":
            l = ttk.LabelFrame(fr, text="Alarm info (frame5.b0=1)"); l.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            r = 0
            self._spin(l, r, 0, "alertID", self.alarm_id, 0, 251); r += 1
            self._spin(l, r, 0, "Payload b2 (doors/value)", self.alarm_b2, 0, 255); r += 1
            self._spin(l, r, 0, "Payload b3 (belts/value)", self.alarm_b3, 0, 255); r += 1
            self._spin(l, r, 0, "Payload b4", self.alarm_b4, 0, 255); r += 1
            ttk.Label(l, text="ID 134: b2 bits0-3 doors FL/FR/BL/BR, bit4 baggage,\nbit5 front hatch; b3 bits0-4 belts.\nSee docs/13-alarm-map.md for other IDs.",
                      foreground="#666", justify="left").grid(row=r, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 4))
        elif name == "Power-off":
            l = ttk.LabelFrame(fr, text="Power-off journey (frame5.b0=4, WorkMode=1)"); l.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            r = 0
            self._check(l, r, 0, "Show driving time (b1 bit0)", self.po_time_en, 2); r += 1
            self._check(l, r, 0, "Show driving mileage (b1 bit1)", self.po_mileage_en, 2); r += 1
            self._check(l, r, 0, "Show power consumption (b1 bit2)", self.po_cons_en, 2); r += 1
            self._spin(l, r, 0, "Driving time (hours)", self.po_time_h, 0, 999.9, 0.1, width=8); r += 1
            self._spin(l, r, 0, "Driving mileage (km)", self.po_km, 0, 9999); r += 1
            self._spin(l, r, 0, "Consumption (kWh)", self.po_kwh, 0, 999.9, 0.1, width=8); r += 1
        elif name == "Discharge":
            l = ttk.LabelFrame(fr, text="Discharging / V2L (frame5.b0=5, b1=1)"); l.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            r = 0
            self._spin(l, r, 0, "Battery %", self.dis_battery, 0, 100); r += 1
            self._spin(l, r, 0, "Discharged energy (kWh)", self.dis_kwh, 0, 6553.5, 0.1, width=8); r += 1
            self._spin(l, r, 0, "Warm prompt (0/1)", self.dis_prompt, 0, 1); r += 1
        elif name == "SpeedUp":
            l = ttk.LabelFrame(fr, text="SpeedUp / race (frame5.b0=7)"); l.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            r = 0
            self._check(l, r, 0, "Show score sheet (b1.0)", self.su_scores, 2); r += 1
            self._spin(l, r, 0, "Timer (seconds)", self.su_sec, 0, 99.99, 0.01, width=8); r += 1
            self._check(l, r, 0, "Road animation (frame4.b1=1)", self.su_anim, 2); r += 1

    # ---------------- status / actions ----------------
    def update_top_status(self):
        pid = emu.running_pid()
        if pid is None:
            self.status_top.config(text="Emulator: stopped  (changes are saved to frames.bin)")
        else:
            self.status_top.config(text=f"Emulator: running (pid {pid})  -  live MCU frames")

    def do_screenshot(self):
        if emu.running_pid() is None:
            messagebox.showinfo("Screenshot", "Emulator is not running.")
            return
        out = emu.BUILD / "gui-shot.png"
        try:
            subprocess.run([sys.executable, str(HERE / "emu.py"), "shot", str(out)], check=True,
                           capture_output=True, text=True)
            self.status_bottom.config(text=f"screenshot saved: {out}")
            print(out)
        except subprocess.CalledProcessError as e:
            messagebox.showerror("Screenshot failed", e.stderr or e.stdout or str(e))

    def reset_drive(self):
        frames = scenarios.drive()
        self.frames = {i: list(frames[i]) for i in range(16)}
        self.active_tab = "Drive"
        self.payload_tab = "Drive"
        self.tab_state = {"Drive": list(self.frames[5])}
        self.card_choice.set(CARD_CHOICES[0][0])
        self.menu_arrows.set(False)
        self.updating = True
        self.notebook.select(TABS.index("Drive"))
        self.updating = False
        self.refresh_vars()
        self.apply_all()

    def _on_var_change(self, *_):
        if self.updating:
            return
        if self.pending is not None:
            try:
                self.root.after_cancel(self.pending)
            except tk.TclError:
                pass
        self.pending = self.root.after(180, self.apply_all)

    def on_tab_changed(self, _event=None):
        if self.updating:
            return
        idx = self.notebook.index(self.notebook.select())
        new = TABS[idx]
        if new == self.active_tab:
            return
        self.apply_all(write=False)
        self.tab_state[self.payload_tab] = list(self.frames[5])
        if new == "Indicators":
            # Indicators edits shared fields; the visible screen stays as-is.
            self.active_tab = "Indicators"
            self.refresh_vars()
            self.apply_all()
            return
        self.active_tab = new
        self.payload_tab = new
        first_visit = new not in self.tab_state
        if first_visit:
            self.tab_state[new] = self.default_payload(new)
            if new == "SpeedUp":
                self.frames[4][1] = 1
        self.frames[5] = list(self.tab_state[new])
        self.refresh_vars()
        self.apply_all()

    # ---------------- data model ----------------
    def refresh_vars(self):
        f = self.frames
        self.updating = True
        try:
            f0, f1, f2, f3, f4, f5, f6 = (f[i] for i in range(7))
            self.speed.set(f0[1])
            self.gear.set(["P", "R", "N", "D"][f0[4] & 7] if (f0[4] & 7) <= 3 else "P")
            mag = f0[3] & 0x7f
            self.cabin_temp.set(-mag if (f0[3] & 0x80) else mag)
            self.power_unit.set("HP" if (f0[2] & 0x04) else "kW")
            self.power_val.set(f3[6])
            self.show_power_gauge.set(not bool(f3[4] & 0x04))
            self.temp_unit.set("°F" if (f0[2] & 0x10) else "°C")
            tm = (f0[4] >> 3) & 7
            self.trip_mode.set({0: "ODO", 1: "ODO", 2: "ODO", 3: "Trip A", 4: "Trip B"}.get(tm, "ODO"))
            self.trip_value.set(f0[5] | (f0[6] << 8) | (f0[7] << 16))
            self.show_trip.set(bool(f6[0] & 0x40))
            self.background.set((f0[0] & 3) == 2)
            self.light_theme.set(bool(f4[0] & 0x02))
            self.battery.set(f3[0])
            self.show_battery.set(bool(f4[0] & 0x80))
            self.range_km.set(((f4[0] >> 2) & 3) << 8 | f4[2])
            self.clock_hour.set(f3[2] & 0x1f)
            self.clock_min.set(f3[3] & 0x3f)
            self.tyre_fl.set(f2[0] | ((f2[4] & 3) << 8) | (((f2[7] >> 4) & 1) << 10))
            self.tyre_fr.set(f2[1] | (((f2[4] >> 2) & 3) << 8) | (((f2[7] >> 5) & 1) << 10))
            self.tyre_bl.set(f2[2] | (((f2[4] >> 4) & 3) << 8) | (((f2[7] >> 6) & 1) << 10))
            self.tyre_br.set(f2[3] | (((f2[4] >> 6) & 3) << 8) | (((f2[7] >> 7) & 1) << 10))
            self.badge.set("EV" if (f1[6] & 0x04) else ("HEV" if (f1[6] & 0x08) else "None"))
            self.position_lamp.set(bool(f1[1] & 0x02))
            self.ok_led.set(bool(f1[5] & 0x80))
            self.parking_brake.set(bool(f1[2] & 0x01))
            avh = (f1[7] >> 4) & 3
            self.avh.set(["Off", "White", "Green"][avh] if avh <= 2 else "Off")
            self.drive_mode.set("SPORT" if (f1[6] & 0x02) else ("ECO" if (f1[6] & 0x01) else "Normal"))
            regen = f3[4] & 3
            self.regen.set({0: "None", 1: "Standard", 2: "High", 3: "High"}[regen])
            for _label, key, byte, bit in LED_SINGLE:
                self.led_vars[key].set(bool(f1[byte] & (1 << bit)))
            for _label, key, byte, shift, values in LED_ENUMS:
                self.led_enums[key].set(values[(f1[byte] >> shift) & 3])
            self.ldw.set(LDW_CHOICES[(f3[5] >> 2) & 3])
            self.tja.set(TJA_CHOICES[(f3[4] >> 4) & 3])
            self.cruise_speed.set(f4[3])
            self.cruise_state.set(CRUISE_CHOICES[(f4[0] >> 4) & 3])

            # Charging / wait fields from raw frame5 bytes
            self.chg_battery.set(f5[2])
            raw = ((f5[3] >> 4) << 8) | f5[4]
            self.chg_power_kw.set(round(raw / 10.0, 1))
            self.chg_time_known.set(not (f5[3] & 0x01))
            self.chg_hours.set(f5[5])
            self.chg_mins.set(f5[6])
            self.chg_power_minus.set(bool(f5[3] & 0x02))
            self.chg_prompt.set(f5[7])
            # Plan fields from frame4
            self.plan_safesoc.set(f4[7])
            self.plan_mode.set(["Today", "Tomorrow", "Explicit date", "Hidden"][(f4[6] >> 6) & 3])
            self.plan_month.set(f4[4] & 0x0f or 1)
            self.plan_day.set((((f4[0] >> 6) & 1) << 4) | ((f4[4] >> 4) & 0x0f) or 1)
            self.plan_hour.set(f4[5] & 0x1f)
            self.plan_min.set(f4[6] & 0x3f)
            self.wait_mode.set(["Today", "Tomorrow", "Explicit date", "Hidden"][(f5[3] >> 2) & 3])
            self.wait_month.set((f5[3] >> 4) & 0x0f or 1)
            self.wait_day.set(f5[4] or 1)
            self.wait_hour.set(f5[5]); self.wait_min.set(f5[6])

            # Steering-card controls (informationMode 0; b1=card, b2=arrows)
            if f5[0] == 0:
                label = next((label for label, val in CARD_CHOICES if val == f5[1]), None)
                if label:
                    self.card_choice.set(label)
                self.menu_arrows.set(bool(f5[2]))
            # ADAS controls are in the Drive tab (frame5.0=2; alertID=0 normal)
            self.adas_enabled.set(f5[0] == 2)
            self.adas_alert.set(f5[1])
            self.adas_time_en.set(bool(f5[2] & 1))
            self.adas_dist_en.set(bool(f5[2] & 2))
            self.adas_override.set(bool(f5[2] & 0x10))
            self.adas_time_val.set(f5[3]); self.adas_dist_val.set(f5[4])
            self.adas_left.set(f5[5]); self.adas_right.set(f5[6])
            self.adas_car.set(["centre", "left", "right", "hide"][f5[7]] if f5[7] <= 3 else "centre")

            self.alarm_id.set(f5[1]); self.alarm_b2.set(f5[2]); self.alarm_b3.set(f5[3]); self.alarm_b4.set(f5[4])
            self.po_time_en.set(bool(f5[1] & 1)); self.po_mileage_en.set(bool(f5[1] & 2)); self.po_cons_en.set(bool(f5[1] & 4))
            self.po_time_h.set(round((f5[2] | f5[3] << 8) / 10.0, 1))
            self.po_km.set(f5[4] | f5[5] << 8)
            self.po_kwh.set(round((f5[6] | f5[7] << 8) / 10.0, 1))
            self.dis_battery.set(f5[2]); self.dis_kwh.set(round((f5[5] | f5[6] << 8) / 10.0, 1))
            self.dis_prompt.set(f5[7])
            self.su_scores.set(bool(f5[1] & 1)); self.su_sec.set(round((f5[2] + 100 * f5[3]) / 100.0, 2))
            self.su_anim.set(bool(f4[1] & 1))
        finally:
            self.updating = False

    def apply_all(self, write=True):
        """Read Tk vars and update frames. Shared fields apply always; only the
        active screen's multiplexed frame5 payload is written."""
        self.pending = None
        screen_tab = self.payload_tab if self.active_tab == "Indicators" else self.active_tab
        try:
            speed = clamp(self.speed.get(), 0, 240)
            gear = {"P": 0, "R": 1, "N": 2, "D": 3}[self.gear.get()]
            cabin = clamp(self.cabin_temp.get(), -85, 85)
            pwr = clamp(self.power_val.get(), 0, 255)
            hour = clamp(self.clock_hour.get(), 0, 23)
            minute = clamp(self.clock_min.get(), 0, 59)
            battery = clamp(self.battery.get(), 0, 100)
            range_km = clamp(self.range_km.get(), 0, 999)
            trip_code = {"ODO": 0, "Trip A": 3, "Trip B": 4}[self.trip_mode.get()]
            trip_max = 9999999 if trip_code == 0 else 999999
            trip = clamp(self.trip_value.get(), 0, trip_max)
            tyres = [clamp(x.get(), 0, 1021) for x in (self.tyre_fl, self.tyre_fr, self.tyre_bl, self.tyre_br)]
            drive_mode = self.drive_mode.get()
            regen_idx = {"None": 0, "Standard": 1, "High": 2}[self.regen.get()]
            badge = {"None": 0, "EV": 0x04, "HEV": 0x08}[self.badge.get()]
            avh_idx = ["Off", "White", "Green"].index(self.avh.get())
            ldw_idx = LDW_CHOICES.index(self.ldw.get())
            tja_idx = TJA_CHOICES.index(self.tja.get())
            cruise_idx = CRUISE_CHOICES.index(self.cruise_state.get())
            cruise_speed = clamp(self.cruise_speed.get(), 0, 255)
            led_bits = [(byte, bit, bool(self.led_vars[key].get()))
                        for _label, key, byte, bit in LED_SINGLE]
            enum_vals = []
            for _label, key, byte, shift, values in LED_ENUMS:
                enum_vals.append((byte, shift, values.index(self.led_enums[key].get())))
            plan = {
                "safesoc": clamp(self.plan_safesoc.get(), 0, 100),
                "mode": ["Today", "Tomorrow", "Explicit date", "Hidden"].index(self.plan_mode.get()),
                "month": clamp(self.plan_month.get(), 1, 12),
                "day": clamp(self.plan_day.get(), 1, 31),
                "hour": clamp(self.plan_hour.get(), 0, 23),
                "min": clamp(self.plan_min.get(), 0, 59),
            }
            if self.active_tab == "Drive":
                card_val = CARD_VALUES[self.card_choice.get()]
                menu_arrows = bool(self.menu_arrows.get())
                adas = {
                    "enabled": bool(self.adas_enabled.get()),
                    "alert": clamp(self.adas_alert.get(), 0, 11),
                    "time_en": bool(self.adas_time_en.get()), "dist_en": bool(self.adas_dist_en.get()),
                    "override": bool(self.adas_override.get()),
                    "time": clamp(self.adas_time_val.get(), 0, 4),
                    "dist": clamp(self.adas_dist_val.get(), 0, 4),
                    "left": clamp(self.adas_left.get(), 0, 4),
                    "right": clamp(self.adas_right.get(), 0, 4),
                    "car": ["centre", "left", "right", "hide"].index(self.adas_car.get()),
                }
            elif self.active_tab == "Charging":
                chg = {
                    "battery": clamp(self.chg_battery.get(), 0, 100),
                    "raw": clamp(round(self.chg_power_kw.get() * 10), 0, 4095),
                    "known": bool(self.chg_time_known.get()),
                    "hours": clamp(self.chg_hours.get(), 0, 99),
                    "mins": clamp(self.chg_mins.get(), 0, 59),
                    "minus": bool(self.chg_power_minus.get()),
                    "prompt": clamp(self.chg_prompt.get(), 0, 9),
                }
            elif self.active_tab == "Charge wait":
                wait = {
                    "battery": clamp(self.chg_battery.get(), 0, 100),
                    "mode": ["Today", "Tomorrow", "Explicit date", "Hidden"].index(self.wait_mode.get()),
                    "month": clamp(self.wait_month.get(), 1, 12),
                    "day": clamp(self.wait_day.get(), 1, 31),
                    "hour": clamp(self.wait_hour.get(), 0, 23),
                    "min": clamp(self.wait_min.get(), 0, 59),
                    "prompt": clamp(self.chg_prompt.get(), 0, 9),
                }
            elif self.active_tab == "Alarm":
                alarm = {"id": clamp(self.alarm_id.get(), 0, 251), "b2": clamp(self.alarm_b2.get(), 0, 255),
                         "b3": clamp(self.alarm_b3.get(), 0, 255), "b4": clamp(self.alarm_b4.get(), 0, 255)}
            elif self.active_tab == "Power-off":
                po = {"time_en": bool(self.po_time_en.get()), "km_en": bool(self.po_mileage_en.get()),
                      "cons_en": bool(self.po_cons_en.get()),
                      "t_raw": clamp(round(self.po_time_h.get() * 10), 0, 0xffff),
                      "km": clamp(self.po_km.get(), 0, 0xffff),
                      "c_raw": clamp(round(self.po_kwh.get() * 10), 0, 0xffff)}
            elif self.active_tab == "Discharge":
                dis = {"battery": clamp(self.dis_battery.get(), 0, 100),
                       "raw": clamp(round(self.dis_kwh.get() * 10), 0, 0xffff),
                       "prompt": clamp(self.dis_prompt.get(), 0, 1)}
            elif self.active_tab == "SpeedUp":
                su = {"scores": bool(self.su_scores.get()),
                      "raw": clamp(round(self.su_sec.get() * 100), 0, 9999),
                      "anim": bool(self.su_anim.get())}
        except (tk.TclError, ValueError, KeyError):
            return False

        f = self.frames
        f0, f1, f2, f3, f4, f5, f6 = (f[i] for i in range(7))

        # ---- shared main-cluster fields ----
        f0[0] = (f0[0] & ~0x03) | (1 if screen_tab == "Power-off" else (2 if self.background.get() else 0))
        f0[1] = speed
        mag = abs(cabin)
        f0[3] = (0x80 if cabin < 0 else 0) | (mag & 0x7f)
        b2 = f0[2] & ~(0x04 | 0x10 | 0x40)
        if self.power_unit.get() == "HP": b2 |= 0x04
        if self.temp_unit.get() == "°F": b2 |= 0x10
        if drive_mode == "Normal": b2 |= 0x40
        f0[2] = b2
        f0[4] = (f0[4] & ~0x3f) | gear | (trip_code << 3)
        f0[5] = trip & 0xff; f0[6] = (trip >> 8) & 0xff; f0[7] = (trip >> 16) & 0xff

        # frame1: LEDs, mode, badge, OK, parking, AVH
        f1[1] = (f1[1] & ~0x02) | (0x02 if self.position_lamp.get() else 0)
        modebits = 0x01 if drive_mode == "ECO" else (0x02 if drive_mode == "SPORT" else 0)
        f1[6] = (f1[6] & ~0x0f) | modebits | badge
        f1[5] = (f1[5] & ~0x80) | (0x80 if self.ok_led.get() else 0)
        f1[2] = (f1[2] & ~0x01) | (0x01 if self.parking_brake.get() else 0)
        for byte, bit, val in led_bits:
            if val: f1[byte] |= (1 << bit)
            else: f1[byte] &= ~(1 << bit)
        f1[7] = (f1[7] & ~0x30) | ((avh_idx & 3) << 4)
        for byte, shift, val in enum_vals:
            mask = 3 << shift
            f1[byte] = (f1[byte] & ~mask) | ((val & 3) << shift)

        # frame2: four 11-bit tyre pressures
        f2[:] = [0] * 8
        b4 = 0; b7 = 0
        for idx, raw in enumerate(tyres):
            f2[idx] = raw & 0xff
            b4 |= ((raw >> 8) & 3) << (2 * idx)
            b7 |= ((raw >> 10) & 1) << (4 + idx)
        f2[4] = b4; f2[7] = b7

        f3[0] = battery
        f3[2] = (f3[2] & 0xe0) | hour
        f3[3] = (f3[3] & 0xc0) | minute
        f3[6] = pwr
        # frame3.b4: bits1:0 regen, bit2 m_PowerON (1 = hide power gauge),
        #             bits5:4 TJA icon; frame3.b5[3:2] LDW icon.
        b4_3 = f3[4] & ~(0x07 | 0x30)
        b4_3 |= regen_idx | (0x04 if not self.show_power_gauge.get() else 0) | (tja_idx << 4)
        f3[4] = b4_3
        f3[5] = (f3[5] & ~0x0c) | (ldw_idx << 2)
        f6[0] = (f6[0] & ~0x40) | (0x40 if self.show_trip.get() else 0)
        f6[1] = pwr & 0xff; f6[2] = (pwr >> 8) & 0xff

        f4[0] = (f4[0] & ~(0x80 | 0x30 | 0x08 | 0x04 | 0x02 | 0x40)) | (
            (0x80 if self.show_battery.get() else 0) |
            ((cruise_idx & 0x03) << 4) |
            (((range_km >> 8) & 0x03) << 2) |
            (0x02 if self.light_theme.get() else 0))
        f4[2] = range_km & 0xff
        f4[3] = cruise_speed

        # ---- active screen frame5 payload ----
        if self.active_tab == "Drive":
            if adas["enabled"]:
                f5[0] = 2
                f5[1] = adas["alert"]
                f5[2] = ((1 if adas["time_en"] else 0) | (2 if adas["dist_en"] else 0) |
                         (0x10 if adas["override"] else 0))
                f5[3] = adas["time"]; f5[4] = adas["dist"]
                f5[5] = adas["left"]; f5[6] = adas["right"]; f5[7] = adas["car"]
            else:
                f5[0] = 0
                f5[1] = card_val
                f5[2] = 0x04 if menu_arrows else 0
                f5[3] = 0; f5[4] = 0; f5[5] = 0; f5[6] = 0; f5[7] = 0
        elif self.active_tab == "Charging":
            f5[0] = 3; f5[1] = 1
            f5[2] = chg["battery"]
            f5[3] = ((chg["raw"] >> 8) << 4) | (0 if chg["known"] else 1) | (2 if chg["minus"] else 0)
            f5[4] = chg["raw"] & 0xff
            f5[5] = chg["hours"]; f5[6] = chg["mins"]; f5[7] = chg["prompt"]
            self._apply_plan(f4, plan)
        elif self.active_tab == "Charge wait":
            f5[0] = 3; f5[1] = 4
            f5[2] = wait["battery"]
            f5[3] = ((wait["month"] & 0x0f) << 4) | ((wait["mode"] & 3) << 2)
            f5[4] = wait["day"]; f5[5] = wait["hour"]; f5[6] = wait["min"]; f5[7] = wait["prompt"]
            self._apply_plan(f4, plan)
        elif self.active_tab == "Alarm":
            f5[0] = 1; f5[1] = alarm["id"]; f5[2] = alarm["b2"]; f5[3] = alarm["b3"]; f5[4] = alarm["b4"]
        elif self.active_tab == "Power-off":
            f5[0] = 4
            f5[1] = (1 if po["time_en"] else 0) | (2 if po["km_en"] else 0) | (4 if po["cons_en"] else 0)
            f5[2] = po["t_raw"] & 0xff; f5[3] = po["t_raw"] >> 8
            f5[4] = po["km"] & 0xff; f5[5] = po["km"] >> 8
            f5[6] = po["c_raw"] & 0xff; f5[7] = po["c_raw"] >> 8
        elif self.active_tab == "Discharge":
            f5[0] = 5; f5[1] = 1; f5[2] = dis["battery"]; f5[3] = 0; f5[4] = 0
            f5[5] = dis["raw"] & 0xff; f5[6] = dis["raw"] >> 8; f5[7] = dis["prompt"]
        elif self.active_tab == "SpeedUp":
            f5[0] = 7; f5[1] = 1 if su["scores"] else 0
            f5[2] = su["raw"] % 100; f5[3] = su["raw"] // 100
            f4[1] = 1 if su["anim"] else 0
        # Indicators leaves frame5 (the visible screen) untouched.

        self.tab_state[self.payload_tab] = list(f5)
        if write:
            data = scenarios.encode(f)
            self.frames_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.frames_path.with_name(self.frames_path.name + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, self.frames_path)
            self.status_bottom.config(text=f"updated {time.strftime('%H:%M:%S')} - {self.active_tab} tab")
        return True

    def _apply_plan(self, f4, plan):
        f4[6] = (f4[6] & 0x3f) | ((plan["mode"] & 3) << 6)
        f4[4] = ((plan["day"] & 0x0f) << 4) | (plan["month"] & 0x0f)
        f4[0] = (f4[0] & ~0x40) | (((plan["day"] >> 4) & 1) << 6)
        f4[5] = plan["hour"] & 0x1f
        f4[6] = (f4[6] & 0xc0) | (plan["min"] & 0x3f)
        f4[7] = plan["safesoc"]


def main():
    selftest = "--selftest" in sys.argv[1:]
    no_start = "--no-start" in sys.argv[1:]

    root = tk.Tk()
    if selftest:
        root.withdraw()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "frames.bin"
            app = App(root, frames_path=path)
            # default drive has normal ADAS overlay on (b0=2, alertID 0),
            # power gauge visible, trip visible, regen Standard, OK/NORMAL on
            app.apply_all()
            f = load_frames_bin(path)
            assert f[5][0] == 2 and f[5][1] == 0
            assert (f[3][4] & 0x04) == 0 and (f[3][4] & 0x03) == 1
            assert (f[6][0] & 0x40) and (f[1][5] & 0x80) and (f[0][2] & 0x40)
            # edit drive fields
            app.speed.set(123); app.battery.set(42); app.parking_brake.set(True)
            app.avh.set("Green"); app.drive_mode.set("SPORT"); app.apply_all()
            f = load_frames_bin(path)
            assert f[0][1] == 123 and f[3][0] == 42
            assert f[1][2] & 1 and (f[1][7] >> 4) == 2
            assert (f[1][6] & 0x03) == 0x02 and not (f[0][2] & 0x40)
            app.cruise_speed.set(100); app.cruise_state.set("Grey (on, idle)")
            app.led_enums["accwait"].set("White/grey (on, idle)")
            app.ldw.set("Grey (on, idle)"); app.tja.set("Grey (on, idle)"); app.apply_all()
            f = load_frames_bin(path)
            assert f[4][3] == 100 and ((f[4][0] >> 4) & 3) == 1
            assert ((f[1][7] >> 0) & 3) == 1 and ((f[3][5] >> 2) & 3) == 3 and ((f[3][4] >> 4) & 3) == 2
            app.cruise_state.set("Green (active)"); app.apply_all()
            f = load_frames_bin(path); assert ((f[4][0] >> 4) & 3) == 2
            # Indicators tab edits LEDs without changing visible frame5
            app.notebook.select(TABS.index("Indicators")); app.on_tab_changed()
            app.led_vars["headlight"].set(True)
            app.led_enums["bsd"].set("On"); app.ldw.set("Green (active)"); app.apply_all()
            f = load_frames_bin(path)
            assert f[5][0] == 2 and f[1][0] & 1 and ((f[1][6] >> 6) & 3) == 2 and ((f[3][5] >> 2) & 3) == 1
            # Steering menu: ADAS off -> tyre card, then arrows, then another card
            app.notebook.select(TABS.index("Drive")); app.on_tab_changed()
            app.adas_enabled.set(False); app.apply_all()
            f = load_frames_bin(path); assert f[5][:3] == [0, 0, 0]
            app.menu_arrows.set(True); app.apply_all()
            f = load_frames_bin(path); assert f[5][:3] == [0, 0, 4]
            app.card_choice.set("Past 50 km (1)"); app.apply_all()
            f = load_frames_bin(path); assert f[5][:3] == [0, 1, 4]
            app.adas_enabled.set(True); app.adas_alert.set(0); app.apply_all()
            f = load_frames_bin(path); assert f[5][0] == 2 and f[5][1] == 0
            # Charging tab
            app.notebook.select(TABS.index("Charging")); app.on_tab_changed()
            app.chg_battery.set(77); app.chg_power_kw.set(45.6); app.apply_all()
            f = load_frames_bin(path)
            assert f[5][0] == 3 and f[5][1] == 1 and f[5][2] == 77 and f[5][4] == 200 and (f[5][3] >> 4) == 1
            app.notebook.select(TABS.index("Drive")); app.on_tab_changed()
            f = load_frames_bin(path); assert f[5][0] == 2 and f[5][1] == 0 and app.speed.get() == 123
            app.notebook.select(TABS.index("Charging")); app.on_tab_changed()
            f = load_frames_bin(path); assert f[5][0] == 3 and f[5][2] == 77
            print("gui selftest OK")
        root.destroy()
        return

    app = App(root)
    if not no_start and emu.running_pid() is None:
        app.status_top.config(text="Starting emulator (cocoa window)...")
        root.update_idletasks()
        import json
        spec = {"base": "blank", "frames": {}}
        for i, data in app.frames.items():
            if any(data):
                spec["frames"][str(i)] = "".join(f"{b:02x}" for b in data)
        start_json = emu.BUILD / "gui-start.json"
        start_json.write_text(json.dumps(spec))
        try:
            res = subprocess.run([sys.executable, str(HERE / "emu.py"), "start", "--display", "cocoa",
                                  "--scenario", str(start_json)], capture_output=True, text=True, check=True)
            app.status_bottom.config(text=(res.stdout.strip().splitlines() or ["emulator started"])[0])
        except subprocess.CalledProcessError as e:
            messagebox.showerror("Could not start emulator", (e.stderr or e.stdout or str(e)))
        app.update_top_status()
    root.mainloop()


if __name__ == "__main__":
    main()
