#!/usr/bin/env python3
"""Unit tests for XT32 audit_xt32_program.py (pure stdlib, Python 3.8+)."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_xt32_program as aud  # noqa: E402


CLEAN_3CH_PROGRAM = """
(通道 1 +A)
O3201
G800 A20 B54 C9 D15 E0.1 F0.1
G801 A2200 B2 C15 D97 E750 F0.03
G802 A0.3 B0.3 C0.3 D0.3 E1
G803 A2 B20
M9000 P123
M10
M82
/M08
G900
M9001 P123
G28 U0
M9002 P123
M9003 P123
M9004 P123
G910
M9005 P123
N1 M120
G913
G930
M9006 P123
G912
M9007 P12
G90 G95 G18 G40
M103 S1200 P1
G92 S3000
G96 S50
G0 X16.5 Z1.0 T110 D0
G1 G42 X15.991 Z0.0 F0.05
G1 Z-26.0 F0.06
G40
G97 S800
G0 X22.0
G78 P020060 Q500 R0.03
G78 X10.375 Z-12.0 P750 Q200 F1.25
M105
M9200 P12
G97
G911
M9201 P123
G915
M9202 P13
G1 G95 X2.0 F0.03
G1 X-1.0 F0.012
M9203 P13
M121
M9205 P123
M09
M105
M9206 P123
M0
M9207 P123
M99 P1
M2

(通道 2 +B)
O3202
M9000 P123
M10
G900
M9001 P123
G28 U0
M9002 P123
M9003 P123
M9004 P123
M9005 P123
N1 M120
M9006 P123
M9007 P12
/M08
G90 G95 G18 G40
G0 X0.0 Y0 Z2.0 T240 D0 G97 S600
G1 Z-3.0 F0.04
G0 Z2.0
G28 U0
M9200 P12
G0 Y0 T220 D0
M9201 P123
M9204 P23
G28 U0 V0
M121
M9205 P123
M9206 P123
M0
M9207 P123
M99 P1
M2

(通道 3 +C)
O3203
M9000 P123
M10
G900
M9001 P123
M9002 P123
G28 W0
M9003 P123
G28 U0 V0
M9004 P123
G919
M9005 P123
N1 M120
M9006 P123
G55
/M08
G90 G95 G18 G40
M404 S800 P4
G0 X21.0 Z2.0 T550 D0
G1 Z0.0 F0.05
G1 X-1.0 F0.04
G0 Z2.0
M405
G0 X0.0 Y0 T480 D0
M29 S250 P4
G98 G84 Z-10.0 P100 F1.0
G80
M11
M84
G4 X1.0
M85
M9201 P123
G0 X0 Z2 T400 M404 S800 P4
M418
G924
M9202 P13
M9203 P13
M95
M9204 P23
G28 W0
M121
M9205 P123
M405
M9206 P123
M0
M9207 P123
M99 P1
M2
"""


class TestXT32AuditAndCalc(unittest.TestCase):
    def test_clean_3ch_program_passes(self) -> None:
        res = aud.audit_program_text(CLEAN_3CH_PROGRAM, is_markdown=False)
        self.assertEqual(res["status"], "PASS", msg=res["findings"])
        self.assertEqual(res["errors"], 0)
        self.assertEqual(res["warnings"], 0)

    def test_valid_xt32_multiword_m5xx_vs_bare_tsugami_m500(self) -> None:
        valid_hp = """
(通道 1 +A)
O3210
M531 M1 M1
M531 M11 M1
M532 M1 M1
M532 M11 M1
M500 M41 M1
M502 M1 M1
G01 X10.0 F0.05
M2
"""
        res_ok = aud.audit_program_text(valid_hp)
        self.assertEqual(res_ok["errors"], 0, msg=res_ok["findings"])

        bare_m500 = """
(通道 1 +A)
O3211
M500
M510
M2
"""
        res_bad = aud.audit_program_text(bare_m500)
        self.assertEqual(res_bad["status"], "FAIL")
        self.assertTrue(any("M500" in f["message"] for f in res_bad["findings"]))

    def test_dual_firewall_tsugami_and_gt26_leaks(self) -> None:
        bad = """
(通道 1 +A)
O3220
G300 X-2.0 Z50.0 T0808
G99 G01 X10.0 F0.05
G92 X9.5 Z10.0 F1.0
G925 X16 Y0 Z-10 T310 B60
M45
M600
M2
(通道 3 +C)
O3221
G310 Z300.0 T9900
G00 X2=20.0 Z2=300.0
M2
"""
        res = aud.audit_program_text(bad)
        self.assertEqual(res["status"], "FAIL")
        msgs = " ".join(f["message"] for f in res["findings"])
        for kw in ("G300", "G99", "G92", "G925", "M45", "M600", "X4/Y4/Z4/C4"):
            self.assertIn(kw, msgs)

    def test_3ch_wait_mask_mismatch_and_deadlock(self) -> None:
        bad_waits = """
(通道 1 +A)
O3230
M9000 P123
M9001 P12
M2
(通道 2 +B)
O3231
M9000 P123
M9001 P13
M2
(通道 3 +C)
O3232
M9000 P123
M2
"""
        res = aud.audit_program_text(bad_waits)
        self.assertEqual(res["status"], "FAIL")
        self.assertTrue(any(f["rule_id"] == "X3" and f["severity"] == "ERROR" for f in res["findings"]))

    def test_eight_vs_nine_axis_z2_and_rpm_and_catcher(self) -> None:
        bad = """
(通道 1 +A)
O3240
/M08
M1103 S7500 P11
M29 S300 P11
G98 G88 X-5.0 P100 F0.7
G00 X20.0
G96 S100
G78 X8 Z-10 P600 Q200 F1.0
M2
(通道 2 +B)
O3241
/M08
M330
G00 Z2=-5.0
M2
(通道 3 +C)
O3242
/M08
M404 S9000 P4
M811 M6 M1
M811 M6 M2
M2
"""
        res_8 = aud.audit_program_text(bad, nine_axis=False, pulley_1_2=False)
        self.assertEqual(res_8["status"], "FAIL")
        msgs = " ".join(f["message"] for f in res_8["findings"])
        self.assertIn("Z2", msgs)
        self.assertIn("6000 rpm", msgs)
        self.assertIn("8000 rpm", msgs)
        self.assertIn("M811 M7", msgs)
        self.assertIn("G80", msgs)
        self.assertIn("G96", msgs)

        # When nine_axis=True and pulley_1_2=True, S11 7500 and Z2 pass those specific checks
        res_9 = aud.audit_program_text(
            "(通道 1 +A)\nO3243\n/M08\nM1103 S7500 P11\nM2\n(通道 2 +B)\nO3244\n/M08\nM330\nG00 Z2=-5.0\nM2",
            nine_axis=True,
            pulley_1_2=True,
        )
        self.assertEqual(res_9["errors"], 0, msg=res_9["findings"])

    def test_e2e_example_markdown_passes(self) -> None:
        ex_path = Path(__file__).resolve().parents[1] / "examples/sus304-precision-valve-shaft-e2e.md"
        res = aud.audit_program_text(ex_path.read_text(encoding="utf-8"), is_markdown=True)
        self.assertEqual(res["status"], "PASS", msg=res["findings"])
        self.assertEqual(res["errors"], 0)
        self.assertEqual(res["warnings"], 0)

    def test_calc_subcommands_cli(self) -> None:
        script = Path(__file__).resolve().parent / "audit_xt32_program.py"
        out_mid = subprocess.check_output(
            [sys.executable, str(script), "calc", "mid", "--nom", "16.0", "--upper", "0", "--lower", "-0.018", "--feature", "od"],
            text=True,
        )
        self.assertAlmostEqual(json.loads(out_mid)["mid_value"], 15.991, places=4)

        out_rpm_std = subprocess.check_output(
            [sys.executable, str(script), "calc", "rpm", "--vc", "150", "--dia", "4.0", "--spindle", "s11", "--fn", "0.05"],
            text=True,
        )
        rpm_std = json.loads(out_rpm_std)
        self.assertEqual(rpm_std["recommended_rpm"], 6000)
        self.assertTrue(rpm_std["was_capped"])

        out_rpm_12 = subprocess.check_output(
            [sys.executable, str(script), "calc", "rpm", "--vc", "150", "--dia", "4.0", "--spindle", "s11", "--pulley-1-2"],
            text=True,
        )
        rpm_12 = json.loads(out_rpm_12)
        self.assertEqual(rpm_12["recommended_rpm"], 8000)

        out_drill = subprocess.check_output(
            [sys.executable, str(script), "calc", "drill", "--dia", "5.0", "--depth", "15.0", "--angle", "118", "--tap-pitch", "1.0"],
            text=True,
        )
        drill_data = json.loads(out_drill)
        self.assertAlmostEqual(drill_data["xt32_program_z"], -16.5, places=2)


if __name__ == "__main__":
    unittest.main()
