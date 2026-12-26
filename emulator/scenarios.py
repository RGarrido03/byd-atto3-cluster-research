#!/usr/bin/env python3
"""MCU frame scenarios for the driver-display emulator.

Each frame 0x00..0x0f is 8 data bytes; wire frame = id + 8 data + checksum
(checksum = id + sum(data), mod 256) as defined by Instrument::VerifyAndStore.

A JSON scenario file may have:
    {"base": "drive", "frames": {"5": [3, 1, 62, 0, 123, 2, 15, 0]}}
Values in "frames" can be an 8-integer list or a hex string with 16 hex digits
(spaces allowed). "base" defaults to "blank".
"""
from __future__ import annotations

import json
from pathlib import Path

FRAME_COUNT = 16


def blank():
    return {i: [0] * 8 for i in range(FRAME_COUNT)}


def drive():
    f = blank()
    # frame0: WorkMode 2 (BGD/BGL main background), 88 km/h, kW/metric/C,
    #         Normal mode (b2 bit6 -> m_LedNomal), 22 C, gear D, trip 12345
    f[0] = [0x02, 88, 0x40, 22, 0x03, 0x39, 0x30, 0x00]
    # frame1: position lamp (b1.1), OK LED (b5.7); no EV/HEV badge
    f[1] = [0x00, 0x02, 0x00, 0x00, 0x00, 0x80, 0x00, 0x00]
    # frame2: four tyres 230 (kPa; 11-bit raw = L + M<<8 + H<<10)
    f[2] = [230, 230, 230, 230, 0x00, 0x00, 0x00, 0x00]
    # frame3: battery 78%, oil mass 50, time 12:34, regen Standard
    #         (b4[1:0]=1), power gauge visible (b4 bit2=0), 3.2 kW (32 raw)
    f[3] = [78, 50, 12, 34, 0x01, 0x00, 32, 0x00]
    # frame4: show battery %, electric range 412 km (0x19c), SafeSOC 20;
    #         scheduled plan: explicit date 02/12 14:10 (b6[7:6]=2)
    f[4] = [0x84, 0x00, 0x9c, 0x00, 0x2c, 0x0e, 0x8a, 20]
    # frame5: informationMode 2 (ADAS overlay on main cluster), alertID 0
    #         (normal, no alert), time+distance enabled, TimeDis2, green
    #         distance zone, green lanes, ego car centred
    f[5] = [2, 0, 0x03, 1, 2, 1, 1, 0]
    # frame6: trip display enabled (b0 bit6), metric units, language byte b4=3
    f[6] = [0x40, 0, 0, 0, 3, 0, 0, 0]
    return f

def tyres():
    f = drive()
    # informationMode 0, infoID 0: tyre-pressure card, no ADAS overlay,
    # menu arrows hidden (first steering-wheel menu press)
    f[5] = [0, 0, 0, 0, 0, 0, 0, 0]
    return f


def tyres_menu():
    f = tyres()
    # second steering-wheel menu press: same tyre card with arrow hints on
    # (frame5.b2 = 0x04 satisfies whole-byte and b2&4 checks)
    f[5] = [0, 0, 0x04, 0, 0, 0, 0, 0]
    return f


def acc_idle():
    f = drive()
    # ICC/ACC on, idle (white/grey): 100 km/h grey set speed, ICC grey,
    # TJA grey, LDW grey
    f[4][3] = 100
    f[4][0] = (f[4][0] & ~0x30) | (1 << 4)
    f[1][7] = (f[1][7] & ~0x03) | 0x01
    f[3][4] = (f[3][4] & ~0x30) | (2 << 4)
    f[3][5] = (f[3][5] & ~0x0c) | (3 << 2)
    return f


def acc_active():
    f = acc_idle()
    # actively controlling (green): green set-speed digits, ICC green,
    # TJA green, LDW green
    f[4][0] = (f[4][0] & ~0x30) | (2 << 4)
    f[1][7] = (f[1][7] & ~0x03) | 0x02
    f[3][4] = (f[3][4] & ~0x30) | (1 << 4)
    f[3][5] = (f[3][5] & ~0x0c) | (1 << 2)
    return f


def acc_unavailable():
    f = drive()
    # unavailable/degraded (orange): ACC fault orange, TJA orange, LDW
    # orange; set-speed digits hidden (no orange set-speed asset)
    f[4][3] = 0
    f[4][0] = f[4][0] & ~0x30
    f[1][2] |= 0x10
    f[1][7] &= ~0x03
    f[3][4] = (f[3][4] & ~0x30) | (3 << 4)
    f[3][5] = (f[3][5] & ~0x0c) | (2 << 2)
    return f


def charging():
    f = drive()
    # frame5 class3 (charge) b1=1: 62%, time-known, power raw 123 -> 12.3 kW,
    # estimated 2 h 15 min, warm prompt 0
    f[5] = [3, 1, 62, 0x00, 123, 2, 15, 0]
    # frame1: charging indicator + charge connect
    f[1] = [0, 0x10, 0, 0x80, 0, 0, 0, 0]
    return f


def charge_connected():
    f = charging()
    f[5] = [3, 0, 62, 0, 0, 0, 0, 0]
    return f


def charge_wait():
    f = drive()
    # frame5 class3 b1=4 (wait/plan): battery 62%, plan=0, tomorrow=1,
    # month 12, date 10, start 12:45
    f[5] = [3, 4, 62, (12 << 4) | (1 << 2), 10, 12, 45, 0]
    f[1] = [0, 0x10, 0, 0x80, 0, 0, 0, 0]
    return f


def discharge():
    f = drive()
    # frame5 class5 b1=1 (V2L discharging): 45%, raw value 1000 -> 100.0 kWh
    f[5] = [5, 1, 45, 0, 0, 0xE8, 0x03, 0]
    f[1] = [0, 0, 0, 0, 0x01, 0, 0, 0]  # discharge LED (frame1.b4.0)
    return f


def adas_aeb():
    f = drive()
    # frame5 class2: AEB alarm 10, time+distance+override enabled, TimeDis2,
    # orange front zone, green lanes, ego car centred
    f[5] = [2, 10, 0x13, 1, 1, 1, 1, 0]
    return f


def alarm_door():
    f = drive()
    # frame5 class1 alertID 134: four doors + hatch/baggage + all belts
    f[5] = [1, 134, 0x0F, 0x1F, 0, 0, 0, 0]
    return f


def poweroff():
    f = drive()
    f[0][0] = 1  # WorkMode 1 is required for informationMode 4
    # frame5 class4: show all three (b1=0x07): drive time 12.0 h,
    # mileage 162 km, consumption 15.6 kWh
    f[5] = [4, 0x07, 120, 0, 162, 0, 156, 0]
    return f


def speedup():
    f = drive()
    f[4][1] = 1  # raw frame4.b1 starts/stops the road animation
    # frame5 class7: score sheet visible (b1.0), timer 05.45 s (b2=45, b3=5)
    f[5] = [7, 1, 45, 5, 0, 0, 0, 0]
    return f


PRESETS = {
    "blank": (blank, "all-zero valid frames (power-on/default 0 state)"),
    "drive": (drive, "main cluster + normal ADAS overlay (b0=2, alertID 0): BGD, 88 km/h, 32 kW, gear D, 78%, 412 km, 12:34, 22 C, ODO 12345, OK/NORMAL/Standard regen"),
    "tyres": (tyres, "main cluster + tyre-pressure card (infoMode 0, infoID 0, arrows off)"),
    "tyres_menu": (tyres_menu, "tyre-pressure card with up/down menu arrow hints (frame5.b2=0x04)"),
    "acc_idle": (acc_idle, "ACC/ICC on but idle (grey): 100 km/h grey set speed, ICC/TJA/LDW grey"),
    "acc_active": (acc_active, "ACC/ICC actively controlling (green): 100 km/h green set speed, ICC/TJA/LDW green"),
    "acc_unavailable": (acc_unavailable, "ACC/ADAS unavailable (orange): ACC fault + TJA/LDW orange, set speed hidden"),
    "charging": (charging, "charge screen (b0=3,b1=1): 62%, 12.3 kW, 2 h 15 min"),
    "charge_connected": (charge_connected, "charging connection screen (b0=3,b1=0)"),
    "charge_wait": (charge_wait, "charging plan/wait screen: tomorrow 12:45"),
    "discharge": (discharge, "V2L discharge screen: 45%, 100.0 kWh"),
    "adas_aeb": (adas_aeb, "ADAS/AEB overlay: AEB alarm, orange zone, green lanes"),
    "alarm_door": (alarm_door, "alarm 134: door/belt layout, all open"),
    "poweroff": (poweroff, "power-off journey: 12.0 h, 162 km, 15.6 kWh"),
    "speedup": (speedup, "SpeedUp/race screen with 42 ms road animation"),
}


def parse_bytes(value):
    if isinstance(value, str):
        s = value.replace(" ", "").replace(":", "").replace(",", "")
        if s.startswith("0x"):
            s = s[2:]
        if len(s) != 16:
            raise ValueError(f"hex frame must have 16 hex digits, got {value!r}")
        return [int(s[i:i + 2], 16) for i in range(0, 16, 2)]
    if isinstance(value, list) and len(value) == 8:
        out = []
        for b in value:
            if not isinstance(b, int) or not 0 <= b <= 255:
                raise ValueError(f"frame byte out of range: {b!r}")
            out.append(b)
        return out
    raise ValueError("frame bytes must be a list of 8 ints or a 16-digit hex string")


def encode(frames):
    """Return 16 * 9 wire bytes (data + additive checksum per frame)."""
    out = bytearray()
    for i in range(FRAME_COUNT):
        data = [int(b) & 0xFF for b in frames.get(i, [0] * 8)]
        if len(data) != 8:
            raise ValueError(f"frame {i} must have 8 bytes")
        checksum = (i + sum(data)) & 0xFF
        out += bytes(data) + bytes([checksum])
    return bytes(out)


def from_file(path):
    spec = json.loads(Path(path).read_text())
    base_name = spec.get("base", "blank")
    if base_name not in PRESETS:
        raise ValueError(f"unknown base preset {base_name!r}")
    frames = PRESETS[base_name][0]()
    for key, value in spec.get("frames", {}).items():
        fid = int(key, 0) if isinstance(key, str) else int(key)
        if not 0 <= fid < FRAME_COUNT:
            raise ValueError(f"frame id out of range: {fid}")
        frames[fid] = parse_bytes(value)
    return frames


def load(spec):
    """Load a preset name or a JSON scenario path."""
    if spec in PRESETS:
        return PRESETS[spec][0]()
    return from_file(spec)


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Encode cluster MCU frame scenarios")
    ap.add_argument("scenario", nargs="?", help="preset name or JSON scenario file")
    ap.add_argument("-o", "--output", help="write frames.bin (default: list preset)")
    ap.add_argument("--list", action="store_true", help="list presets")
    args = ap.parse_args()
    if args.list:
        for name, (_, desc) in PRESETS.items():
            print(f"{name:16} {desc}")
        return
    if not args.scenario:
        ap.error("scenario required unless --list is used")
    frames = load(args.scenario)
    if args.output:
        Path(args.output).write_bytes(encode(frames))
        print(f"wrote {args.output}")
    else:
        for i, data in frames.items():
            if any(data):
                print(f"frame{i:02x}: " + " ".join(f"{b:02x}" for b in data))


if __name__ == "__main__":
    main()
