#!/usr/bin/env python3
"""Small self-checks for the MCU scenario encoder."""
import json
import tempfile
import unittest
from pathlib import Path

import scenarios


class ScenarioTests(unittest.TestCase):
    def test_checksums_and_layout(self):
        data = scenarios.encode(scenarios.PRESETS["blank"][0]())
        self.assertEqual(len(data), 144)
        for i in range(16):
            frame = data[i * 9:(i + 1) * 9]
            self.assertEqual(frame[8], (i + sum(frame[:8])) & 0xFF)

    def test_drive_fields(self):
        f = scenarios.PRESETS["drive"][0]()
        self.assertEqual(f[0][0] & 3, 2)    # WorkMode 2 -> BGD background
        self.assertEqual(f[0][1], 88)       # speed
        self.assertEqual(f[0][2] & 0x40, 0x40)  # Normal mode LED
        self.assertEqual(f[0][4] & 7, 3)    # gear D
        self.assertEqual(f[1][5] & 0x80, 0x80)  # OK LED
        self.assertEqual(f[1][6] & 0x0c, 0) # no EV/HEV badge
        self.assertEqual(f[3][0], 78)       # battery %
        self.assertEqual(f[3][4] & 0x07, 1) # Standard regen + power gauge on
        self.assertEqual(f[5][0], 2)        # main + ADAS overlay
        self.assertEqual(f[5][1], 0)        # alertID 0 (normal)
        self.assertEqual(f[6][0] & 0x40, 0x40)  # trip display enabled
        self.assertEqual(f[6][4], 3)        # language byte (raw)

    def test_json_override(self):
        spec = {
            "base": "drive",
            "frames": {
                "0": "00 64 00 16 03 00 00 00",
                "5": [3, 1, 80, 0, 12, 4, 30, 0],
            },
        }
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.json"
            p.write_text(json.dumps(spec))
            f = scenarios.from_file(p)
        self.assertEqual(f[0], [0, 100, 0, 22, 3, 0, 0, 0])
        self.assertEqual(f[5], [3, 1, 80, 0, 12, 4, 30, 0])
        self.assertEqual(f[2][:4], [230, 230, 230, 230])

    def test_steering_menu_presets(self):
        t = scenarios.PRESETS["tyres"][0]()
        self.assertEqual(t[5][:3], [0, 0, 0])       # tyre card, no arrows
        m = scenarios.PRESETS["tyres_menu"][0]()
        self.assertEqual(m[5][:3], [0, 0, 0x04])    # tyre card + arrows

    def test_acc_set_speed_states(self):
        idle = scenarios.PRESETS["acc_idle"][0]()
        self.assertEqual(idle[4][3], 100)
        self.assertEqual((idle[4][0] >> 4) & 3, 1)   # grey
        self.assertEqual(idle[1][7] & 3, 1)           # ICC white/grey
        self.assertEqual((idle[3][4] >> 4) & 3, 2)    # TJA grey
        self.assertEqual((idle[3][5] >> 2) & 3, 3)    # LDW grey
        act = scenarios.PRESETS["acc_active"][0]()
        self.assertEqual((act[4][0] >> 4) & 3, 2)     # green digits
        self.assertEqual(act[1][7] & 3, 2)            # ICC green
        self.assertEqual((act[3][4] >> 4) & 3, 1)     # TJA green
        self.assertEqual((act[3][5] >> 2) & 3, 1)     # LDW green
        unav = scenarios.PRESETS["acc_unavailable"][0]()
        self.assertEqual(unav[4][0] & 0x30, 0)       # set speed hidden
        self.assertEqual(unav[1][2] & 0x10, 0x10)     # ACC fault orange
        self.assertEqual((unav[3][4] >> 4) & 3, 3)    # TJA orange
        self.assertEqual((unav[3][5] >> 2) & 3, 2)    # LDW orange


if __name__ == "__main__":
    unittest.main()
