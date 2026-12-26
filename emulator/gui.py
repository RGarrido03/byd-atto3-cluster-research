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

TABS = ["Drive", "Charging", "Charge wait", "ADAS/AEB", "Alarm", "Power-off", "Discharge", "SpeedUp"]
PRESET_BY_TAB = {
    "Charging": "charging",
    "Charge wait": "charge_wait",
    "ADAS/AEB": "adas_aeb",
    "Alarm": "alarm_door",
    "Power-off": "poweroff",
    "Discharge": "discharge",
    "SpeedUp": "speedup",
}
TAB_MODE = {
    "Drive": (0, 0), "Charging": (3, 1), "Charge wait": (3, 4),
    "ADAS/AEB": (2, 10), "Alarm": (1, 134), "Power-off": (4, 7),
    "Discharge": (5, 1), "SpeedUp": (7, 1),
}


def clamp(v, lo, hi):
    return max(lo, min(hi, int(v)))


def load_frames_bin(path):
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    if len(raw) != 144:
        return None
    out = {}
    for i in range(16):
        out[i] = list(raw[i * 9:i * 9 + 8])
    return out


class App:
    def __init__(self, root, frames_path=None):
        self.root = root
        self.frames_path = Path(frames_path) if frames_path else emu.SHARE / "frames.bin"
        self.updating = False
        self.pending = None
        self.tab_state = {}
        frames = load_frames_bin(self.frames_path) or scenarios.drive()
        self.frames = {i: list(frames.get(i, [0] * 8)) for i in range(16)}
        self.active_tab = self.tab_for_frames()
        self.tab_state[self.active_tab] = list(self.frames[5])

        root.title("BYD cluster emulator - MCU control")
        root.geometry("820x590")
        root.minsize(760, 540)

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
            return "ADAS/AEB"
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
            return [0] * 8
        preset = PRESET_BY_TAB[tab]
        return list(scenarios.PRESETS[preset][0]()[5])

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

        # shared/main cluster
        self.speed = iv()
        self.gear = sv("P")
        self.cabin_temp = iv()
        self.power_unit = sv("kW")
        self.power_val = iv()
        self.temp_unit = sv("°C")
        self.trip_mode = sv("ODO")
        self.trip_value = iv()
        self.background = bv(True)
        self.light_theme = bv(False)
        self.battery = iv()
        self.show_battery = bv(True)
        self.range_km = iv()
        self.clock_hour = iv()
        self.clock_min = iv()
        self.tyre_fl = iv(); self.tyre_fr = iv(); self.tyre_bl = iv(); self.tyre_br = iv()
        self.badge = sv("None")
        self.position_lamp = bv(True)
        # charging + plan (shared SafeSOC/plan with charge-wait)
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
        # ADAS/AEB
        self.adas_alert = iv()
        self.adas_time_en = bv(False)
        self.adas_dist_en = bv(False)
        self.adas_override = bv(False)
        self.adas_time_val = iv()
        self.adas_dist_val = iv()
        self.adas_left = iv(); self.adas_right = iv()
        self.adas_car = sv("centre")
        # Alarm
        self.alarm_id = iv()
        self.alarm_b2 = iv(); self.alarm_b3 = iv(); self.alarm_b4 = iv()
        # Power-off
        self.po_time_en = bv(True); self.po_mileage_en = bv(True); self.po_cons_en = bv(True)
        self.po_time_h = dv()
        self.po_km = iv()
        self.po_kwh = dv()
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

    def _combo(self, parent, row, col, label, var, values, width=9):
        ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=(8, 4), pady=3)
        cb = ttk.Combobox(parent, textvariable=var, values=values, state="readonly", width=width)
        cb.grid(row=row, column=col + 1, sticky="w", padx=(0, 8), pady=3)
        return cb

    def _check(self, parent, row, col, label, var, colspan=2):
        cb = ttk.Checkbutton(parent, text=label, variable=var)
        cb.grid(row=row, column=col, columnspan=colspan, sticky="w", padx=8, pady=3)
        return cb

    def _section(self, parent, row, col, text, colspan=4):
        ttk.Label(parent, text=text, font=("TkDefaultFont", 10, "bold")).grid(
            row=row, column=col, columnspan=colspan, sticky="w", padx=8, pady=(8, 2))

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
            self._build_tab(name, fr)

        self.status_bottom = ttk.Label(self.root, text="", anchor="w")
        self.status_bottom.pack(fill="x", padx=8, pady=(2, 6))

        # Select initial tab before binding the event.
        self.notebook.select(TABS.index(self.active_tab))
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_changed)
        self.update_top_status()

    def _build_tab(self, name, fr):
        if name == "Drive":
            left = ttk.LabelFrame(fr, text="Cluster"); left.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            right = ttk.LabelFrame(fr, text="Trip / units / tyres / LEDs"); right.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
            fr.columnconfigure(0, weight=1); fr.columnconfigure(1, weight=1)
            r = 0
            self._spin(left, r, 0, "Speed (km/h)", self.speed, 0, 240); r += 1
            self._combo(left, r, 0, "Gear", self.gear, ["P", "R", "N", "D"], 5); r += 1
            self._spin(left, r, 0, "Cabin temp", self.cabin_temp, -40, 85); r += 1
            self._combo(left, r, 0, "Power unit", self.power_unit, ["kW", "HP"], 5); r += 1
            self._spin(left, r, 0, "Power gauge", self.power_val, 0, 255); r += 1
            self._combo(left, r, 0, "Temp unit", self.temp_unit, ["°C", "°F"], 5); r += 1
            self._check(left, r, 0, "Show battery % LED", self.show_battery); r += 1
            self._spin(left, r, 0, "Battery %", self.battery, 0, 100); r += 1
            self._spin(left, r, 0, "Range (km)", self.range_km, 0, 999); r += 1
            self._spin(left, r, 0, "Clock hour", self.clock_hour, 0, 23); r += 1
            self._spin(left, r, 0, "Clock minute", self.clock_min, 0, 59); r += 1
            self._check(left, r, 0, "Main background (BGD/BGL, WorkMode 2)", self.background, 2); r += 1
            self._check(left, r, 0, "Light/day background + theme (BGL)", self.light_theme, 2); r += 1

            r = 0
            self._combo(right, r, 0, "Trip mode", self.trip_mode, ["ODO", "Trip A", "Trip B"], 7); r += 1
            self._spin(right, r, 0, "Trip value", self.trip_value, 0, 9999999, width=10); r += 1
            self._spin(right, r, 0, "Tyre FL (kPa)", self.tyre_fl, 0, 1021); r += 1
            self._spin(right, r, 0, "Tyre FR (kPa)", self.tyre_fr, 0, 1021); r += 1
            self._spin(right, r, 0, "Tyre BL (kPa)", self.tyre_bl, 0, 1021); r += 1
            self._spin(right, r, 0, "Tyre BR (kPa)", self.tyre_br, 0, 1021); r += 1
            self._combo(right, r, 0, "Powertrain badge", self.badge, ["None", "EV", "HEV"], 6); r += 1
            self._check(right, r, 0, "Position lamp icon", self.position_lamp); r += 1
            ttk.Label(right, text="Fully-EV cars use badge = None\n(the original Launcher draws EV/HEV\nonly if frame1.b6 bits 2/3 are set).",
                      foreground="#666").grid(row=r, column=0, columnspan=2, sticky="w", padx=8, pady=(10, 4))

        elif name == "Charging":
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
        elif name == "ADAS/AEB":
            l = ttk.LabelFrame(fr, text="ADAS / AEB overlay (frame5.b0=2)"); l.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
            r = 0
            self._spin(l, r, 0, "alertID (1-9 alarm, 10 AEB, 11 takeover)", self.adas_alert, 0, 11); r += 1
            self._check(l, r, 0, "Time interval enabled (b2.0)", self.adas_time_en, 2); r += 1
            self._check(l, r, 0, "Distance zone enabled (b2.1)", self.adas_dist_en, 2); r += 1
            self._check(l, r, 0, "Override / take-over (b2.4)", self.adas_override, 2); r += 1
            self._spin(l, r, 0, "TimeDis (0..3, 4=hide)", self.adas_time_val, 0, 4); r += 1
            self._spin(l, r, 0, "Distance zone (0..3, 4=hide)", self.adas_dist_val, 0, 4); r += 1
            self._spin(l, r, 0, "Left lane (0..3, 4=hide)", self.adas_left, 0, 4); r += 1
            self._spin(l, r, 0, "Right lane (0..3, 4=hide)", self.adas_right, 0, 4); r += 1
            self._combo(l, r, 0, "Ego car position", self.adas_car, ["centre", "left", "right", "hide"], 8); r += 1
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

    def _plan_widgets(self, p):
        r = 0
        self._spin(p, r, 0, "SafeSOC % (frame4.b7)", self.plan_safesoc, 0, 100); r += 1
        self._combo(p, r, 0, "Plan date mode", self.plan_mode, ["Today", "Tomorrow", "Explicit date", "Hidden"], 12); r += 1
        self._spin(p, r, 0, "Plan month", self.plan_month, 1, 12); r += 1
        self._spin(p, r, 0, "Plan day", self.plan_day, 1, 31); r += 1
        self._spin(p, r, 0, "Plan hour", self.plan_hour, 0, 23); r += 1
        self._spin(p, r, 0, "Plan minute", self.plan_min, 0, 59); r += 1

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
        self.tab_state = {"Drive": list(self.frames[5])}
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
        # Commit current tab edits before swapping frame5 payloads.
        self.apply_all(write=False)
        self.tab_state[self.active_tab] = list(self.frames[5])
        self.active_tab = new
        first_visit = new not in self.tab_state
        if first_visit:
            self.tab_state[new] = self.default_payload(new)
            if new == "SpeedUp":
                self.frames[4][1] = 1  # start road animation on first visit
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
            self.temp_unit.set("°F" if (f0[2] & 0x10) else "°C")
            tm = (f0[4] >> 3) & 7
            self.trip_mode.set({0: "ODO", 1: "ODO", 2: "ODO", 3: "Trip A", 4: "Trip B"}.get(tm, "ODO"))
            self.trip_value.set(f0[5] | (f0[6] << 8) | (f0[7] << 16))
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

            # charging / wait fields from raw frame5 bytes
            self.chg_battery.set(f5[2])
            raw = ((f5[3] >> 4) << 8) | f5[4]
            self.chg_power_kw.set(round(raw / 10.0, 1))
            self.chg_time_known.set(not (f5[3] & 0x01))
            self.chg_hours.set(f5[5])
            self.chg_mins.set(f5[6])
            self.chg_power_minus.set(bool(f5[3] & 0x02))
            self.chg_prompt.set(f5[7])
            # plan fields from frame4
            self.plan_safesoc.set(f4[7])
            self.plan_mode.set(["Today", "Tomorrow", "Explicit date", "Hidden"][(f4[6] >> 6) & 3])
            self.plan_month.set(f4[4] & 0x0f or 1)
            self.plan_day.set(((f4[0] >> 6) & 1) << 4 | ((f4[4] >> 4) & 0x0f) or 1)
            self.plan_hour.set(f4[5] & 0x1f)
            self.plan_min.set(f4[6] & 0x3f)
            self.wait_mode.set(["Today", "Tomorrow", "Explicit date", "Hidden"][(f5[3] >> 2) & 3])
            self.wait_month.set((f5[3] >> 4) & 0x0f or 1)
            self.wait_day.set(f5[4] or 1)
            self.wait_hour.set(f5[5]); self.wait_min.set(f5[6])

            self.adas_alert.set(f5[1]); self.adas_time_en.set(bool(f5[2] & 1))
            self.adas_dist_en.set(bool(f5[2] & 2)); self.adas_override.set(bool(f5[2] & 0x10))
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
        """Read Tk vars and update frames (active tab's frame5 fields only)."""
        self.pending = None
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
            plan = {
                "safesoc": clamp(self.plan_safesoc.get(), 0, 100),
                "mode": ["Today", "Tomorrow", "Explicit date", "Hidden"].index(self.plan_mode.get()),
                "month": clamp(self.plan_month.get(), 1, 12),
                "day": clamp(self.plan_day.get(), 1, 31),
                "hour": clamp(self.plan_hour.get(), 0, 23),
                "min": clamp(self.plan_min.get(), 0, 59),
            }
            # Values for the active tab are validated before touching frames.
            if self.active_tab == "Charging":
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
            elif self.active_tab == "ADAS/AEB":
                adas = {
                    "alert": clamp(self.adas_alert.get(), 0, 11),
                    "time_en": bool(self.adas_time_en.get()), "dist_en": bool(self.adas_dist_en.get()),
                    "override": bool(self.adas_override.get()),
                    "time": clamp(self.adas_time_val.get(), 0, 4),
                    "dist": clamp(self.adas_dist_val.get(), 0, 4),
                    "left": clamp(self.adas_left.get(), 0, 4),
                    "right": clamp(self.adas_right.get(), 0, 4),
                    "car": ["centre", "left", "right", "hide"].index(self.adas_car.get()),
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
        wm = 1 if self.active_tab == "Power-off" else (2 if self.background.get() else 0)
        f0[0] = (f0[0] & ~0x03) | wm
        f0[1] = speed
        mag = abs(cabin)
        f0[3] = (0x80 if cabin < 0 else 0) | (mag & 0x7f)
        b2 = f0[2] & ~0x14
        if self.power_unit.get() == "HP": b2 |= 0x04
        if self.temp_unit.get() == "°F": b2 |= 0x10
        f0[2] = b2
        f0[4] = (f0[4] & ~0x3f) | gear | (trip_code << 3)
        f0[5] = trip & 0xff; f0[6] = (trip >> 8) & 0xff; f0[7] = (trip >> 16) & 0xff

        lamp = 0x02 if self.position_lamp.get() else 0
        f1[1] = (f1[1] & ~0x02) | lamp
        badge = {"None": 0, "EV": 0x04, "HEV": 0x08}[self.badge.get()]
        f1[6] = (f1[6] & ~0x0c) | badge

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
        f6[1] = pwr & 0xff; f6[2] = (pwr >> 8) & 0xff

        f4[0] = (f4[0] & ~(0x80 | 0x08 | 0x04 | 0x02 | 0x40)) | (
            (0x80 if self.show_battery.get() else 0) |
            ((range_km >> 8 & 0x03) << 2) |
            (0x02 if self.light_theme.get() else 0))
        f4[2] = range_km & 0xff

        # ---- active screen frame5 fields ----
        if self.active_tab == "Drive":
            f5[0] = 0; f5[1] = 0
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
        elif self.active_tab == "ADAS/AEB":
            f5[0] = 2; f5[1] = adas["alert"]
            f5[2] = (1 if adas["time_en"] else 0) | (2 if adas["dist_en"] else 0) | (0x10 if adas["override"] else 0)
            f5[3] = adas["time"]; f5[4] = adas["dist"]; f5[5] = adas["left"]; f5[6] = adas["right"]
            f5[7] = adas["car"]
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

        self.tab_state[self.active_tab] = list(f5)
        if write:
            data = scenarios.encode(f)
            self.frames_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.frames_path.with_name(self.frames_path.name + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, self.frames_path)
            self.status_bottom.config(text=f"updated {time.strftime('%H:%M:%S')} - {self.active_tab} screen")
        return True

    def _apply_plan(self, f4, plan):
        mode = plan["mode"]
        f4[6] = (f4[6] & 0x3f) | ((mode & 3) << 6)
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
            app.speed.set(123); app.battery.set(42); app.apply_all()
            f = load_frames_bin(path)
            assert f[0][1] == 123 and f[3][0] == 42
            # switch tab and edit charge values
            idx = TABS.index("Charging")
            app.notebook.select(idx)
            app.updating = False
            app.on_tab_changed()
            app.chg_battery.set(77); app.chg_power_kw.set(45.6); app.apply_all()
            f = load_frames_bin(path)
            assert f[5][0] == 3 and f[5][1] == 1 and f[5][2] == 77 and f[5][4] == 200 and (f[5][3] >> 4) == 1
            # ADAS tab and switch back preserves charge payload in tab_state
            app.notebook.select(TABS.index("ADAS/AEB")); app.on_tab_changed()
            app.adas_alert.set(10); app.adas_left.set(2); app.apply_all()
            f = load_frames_bin(path); assert f[5][0] == 2 and f[5][5] == 2
            app.notebook.select(idx); app.on_tab_changed()
            assert app.frames[5][2] == 77 and app.chg_battery.get() == 77
            print("gui selftest OK")
        root.destroy()
        return

    app = App(root)
    if not no_start and emu.running_pid() is None:
        app.status_top.config(text="Starting emulator (cocoa window)...")
        root.update_idletasks()
        spec = {"base": "blank", "frames": {}}
        for i, data in app.frames.items():
            if any(data):
                spec["frames"][str(i)] = "".join(f"{b:02x}" for b in data)
        start_json = emu.BUILD / "gui-start.json"
        start_json.write_text(__import__("json").dumps(spec))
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
