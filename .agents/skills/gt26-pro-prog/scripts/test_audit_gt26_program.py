#!/usr/bin/env python3
"""Unit tests for GT26 III audit_gt26_program.py (pure stdlib, Python 3.8+)."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_gt26_program as aud  # noqa: E402


CLEAN_DUAL_PROGRAM = """
(通道 1 +A)
O2601
G800 A16 B48 C20 D15 E0.1 F0.1
G801 A2200 B2 C15 D97 E800 F0.03
G802 A0.3 B0.3 C0.3 D0.3 E1
G803 A2 B0
M9000
M10
M82
/M08
G900
M9001
M9002
G910
M9003
N1 M120
G913
G930
M9004
G912
M9005
G90 G95 G18 G40
M103 S1200 P1
G92 S3000
G96 S50
G0 X13.0 Z1.0 T110 D0
G1 G42 X11.991 Z0.0 F0.05
G1 Z-26.0 F0.06
G40
G97 S800
G0 X17.0
G78 P020060 Q500 R0.03
G78 X10.0 Z-10.0 P650 Q200 F1.0
M105
G0 X0.0 Y0.0 Z2.0 T350 D0
M29 S300 P1
G98 G84 Z-8.0 P100 F0.8
G80
M9200
G97
G0 Y0 T220 D0 M103 S800 P1
G911
M9201
G915
M9202
G1 G95 X2.0 F0.03
G1 X-1.0 F0.012
M9203
M121
M9204
M09
M105
M9205
M0
M9206
M99 P1
M2

(通道 2 +B)
O2602
M9000
M10
G900
M9001
G28 W0
G28 U0 V0
M9002
G919
M9003
N1 M120
M9004
G55
M9005
/M08
G90 G95 G18 G40
M404 S800 P4
G0 X17.0 Z2.0 T510 D0
G1 Z0.0 F0.05
G1 X-1.0 F0.04
G0 Z2.0
M405
M11
M84
G4 X1.0
M85
M9200
M9201
G0 X0 Z2 T400 M404 S800 P4
M418
G924
M9202
M9203
G95
G28 W0
M121
M9204
M405
M9205
M0
M9206
M99 P1
M2
"""


class TestGT26AuditAndCalc(unittest.TestCase):
    def test_clean_dual_channel_program_passes(self) -> None:
        res = aud.audit_program_text(CLEAN_DUAL_PROGRAM, is_markdown=False)
        self.assertEqual(res["status"], "PASS", msg=res["findings"])
        self.assertEqual(res["errors"], 0)
        self.assertEqual(res["warnings"], 0)
        self.assertEqual(res["ch1"]["waits"], res["ch2"]["waits"])

    def test_tsugami_g300_g99_g92_m500_x2_firewall(self) -> None:
        bad = """
(通道 1 +A)
O2610
G300 X-2.0 Z50.0 T0808
G99 G01 X10.0 F0.05
G92 X9.5 Z10.0 F1.0
M500
M30
(通道 2 +B)
O2611
G310 Z300.0 T9900
G00 X2=20.0 Z2=300.0
M500
M30
"""
        res = aud.audit_program_text(bad, is_markdown=False)
        self.assertEqual(res["status"], "FAIL")
        msgs = " ".join(f["message"] for f in res["findings"])
        self.assertIn("G300", msgs)
        self.assertIn("G99", msgs)
        self.assertIn("G92", msgs)
        self.assertIn("M500", msgs)
        self.assertIn("X2/Y2/Z2/C2", msgs)

    def test_m600_fake_wait_vs_valid_hp_pump(self) -> None:
        fake_wait = """
(通道 1 +A)
O2612
M600
M30
(通道 2 +B)
O2613
M600
M30
"""
        res = aud.audit_program_text(fake_wait)
        self.assertGreater(res["errors"], 0)
        self.assertTrue(any("M600–M617" in f["message"] for f in res["findings"]))

        valid_hp = """
(通道 1 +A)
O2614
M45
M600
M30
(通道 2 +B)
O2615
M45
M600
M30
"""
        res_ok = aud.audit_program_text(valid_hp)
        self.assertFalse(any("M600–M617" in f["message"] for f in res_ok["findings"]))

    def test_wait_mismatch_missing_g80_and_rpm_cap(self) -> None:
        bad = """
(通道 1 +A)
O2620
/M08
M9000
M1103 S8000 P11
M29 S300 P11
G98 G88 X-5.0 P100 F0.7
G00 X20.0
G96 S100
G78 X8 Z-10 P600 Q200 F1.0
M9001
M2
(通道 2 +B)
O2621
M9000
M2
"""
        res = aud.audit_program_text(bad)
        ids = {f["rule_id"] for f in res["findings"] if f["severity"] == "ERROR"}
        self.assertIn("G3", ids)
        self.assertIn("G4", ids)
        self.assertIn("G5", ids)

    def test_macro_availability_warnings(self) -> None:
        prog = """
(通道 1 +A)
O2630
/M08
G925 X16 Y0 Z-10 T310 B60
G961 A2 B30 F100 X5 Y5
M2
"""
        res = aud.audit_program_text(prog, has_b_axis=False)
        self.assertTrue(any("G925" in f["message"] for f in res["findings"]))
        self.assertTrue(any("G961" in f["message"] for f in res["findings"]))

    def test_calc_subcommands_cli(self) -> None:
        script = Path(__file__).resolve().parent / "audit_gt26_program.py"
        out_mid = subprocess.check_output(
            [sys.executable, str(script), "calc", "mid", "--nom", "12.0", "--upper", "0", "--lower", "-0.018", "--feature", "od"],
            text=True,
        )
        self.assertAlmostEqual(json.loads(out_mid)["mid_value"], 11.991, places=4)

        out_rpm = subprocess.check_output(
            [sys.executable, str(script), "calc", "rpm", "--vc", "150", "--dia", "4.0", "--spindle", "s11", "--fn", "0.05"],
            text=True,
        )
        rpm_data = json.loads(out_rpm)
        self.assertEqual(rpm_data["recommended_rpm"], 6000)
        self.assertTrue(rpm_data["was_capped"])

        out_drill = subprocess.check_output(
            [sys.executable, str(script), "calc", "drill", "--dia", "4.2", "--depth", "12.0", "--angle", "118", "--tap-pitch", "0.8"],
            text=True,
        )
        drill_data = json.loads(out_drill)
        self.assertAlmostEqual(drill_data["gt26_program_z"], -13.26, places=2)


if __name__ == "__main__":
    unittest.main()
