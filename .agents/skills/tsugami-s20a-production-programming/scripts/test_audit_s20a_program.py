#!/usr/bin/env python3
"""Black-box acceptance and regression test suite for tsugami-s20a-production-programming.

Tests:
1. Skill structure & agy-customizations compliance (SKILL.md <= 220 lines, frontmatter, links).
2. `audit_s20a_program.py calc` subcommand (mid, rpm, drill, thread).
3. `audit_s20a_program.py audit` subcommand:
   - Positive test on examples/sus304-sensor-shaft-e2e.md
   - Positive tests on golden $1/$2 programs, optional `/`-prefixed blocks, and auxiliary O9001 subprogram
   - 20+ negative fault-injection cases covering Rules A1-A6
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Iterable


SKILL_DIR = Path("/Users/wanghu/.agents/skills/tsugami-s20a-production-programming")
SKILL_MD = SKILL_DIR / "SKILL.md"
AUDIT_SCRIPT = SKILL_DIR / "scripts" / "audit_s20a_program.py"
E2E_EXAMPLE = SKILL_DIR / "examples" / "sus304-sensor-shaft-e2e.md"

GOLDEN_CH1 = """\
%
O0001 (S205A GOLDEN BASELINE CH1);
M90002;
/M61;
G40 G00 T0 /M08;
M11;
G300 X-2.0 Z55.0 T0808;
G150 Z-0.1;
M10;
G99 G00 X120.0 Z-1.0;
M500;
(ROUGH & FINISH OD TURN);
N10 T0404 M03 S3500;
G50 S4500;
G96 S140 M08;
G00 X17.0 Z-1.0;
G01 Z0.0 F0.15;
G01 X-0.4 F0.06;
G00 X12.6 Z-0.5;
G01 Z26.0 F0.08;
G00 X17.0 Z-1.0;
G97 S3000;
G00 X12.0 Z0.0;
G01 Z26.0 F0.04;
G00 X120.0 T0;
(AXIAL RIGID TAP M4x0.7);
N20 T1212 M03 S800;
M08;
G00 X0.0 Z-2.5;
M29 S800;
G84 Z10.0 R1.0 P500 F0.7;
G80;
G00 Z-5.0 T0;
(EXTERNAL THREAD M10x1.0);
N30 T0505 M03 S1200;
G97 S1200 M08;
G00 X12.0 Z-3.0;
M34;
G92 X9.4 Z10.0 F1.0;
X8.9;
X8.7;
M35;
G00 X120.0 T0;
(CROSS RIGID TAP M3x0.5 ON T02);
N40 T0202 M03 S0;
M08;
M50;
G28 H0;
G99 X17.0 Z29.0;
M82;
M129 S800 Q-1;
G184 X7.0 R17.0 Q1.5 F0.5;
M83;
M51;
G00 X120.0 T0;
(CUTOFF & PICKOFF SYNC);
M595;
N50 T0808 M03 S2500;
M08;
G00 X17.0 Z48.15;
M596;
M56;
M53;
M20;
G99 G01 X2.0 F0.04;
G01 X-2.0 F0.012;
M57;
M597;
M95;
/M92;
M96;
M11;
G00 X-2.0 Z-0.1 T0 M97;
M599;
M30;
%
"""

GOLDEN_CH2 = """\
%
O0002 (S205A GOLDEN BASELINE CH2);
G40 G00 T0;
G310 Z300.0 T9900;
M500;
(BACK FACE & BORE);
N10 T3131 M103 S2500;
G99 G00 X18.0 Z-1.0;
G01 X-0.4 F0.05;
G00 X18.0 Z10.0 T0;
(BACK RIGID TAP M5x0.8);
N20 T3232 M103 S800;
G00 X0.0 Z-3.0;
M29 S800;
G84 Z10.0 R-1.0 P500 F0.8;
G80;
G00 Z50.0 T0;
(PICKOFF & RETRACT);
M595;
N100 T9999 M21;
M103 S2500;
M596;
G00 Z20.0;
G98 G01 Z0 F3000;
M597;
G00 Z300.0 M105 T0;
M599;
M30;
%
"""


def run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(AUDIT_SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def iter_numbers(obj: Any) -> Iterable[float]:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        yield float(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from iter_numbers(v)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            yield from iter_numbers(item)


def extract_frontmatter(text: str) -> tuple[str, str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, re.DOTALL)
    if not match:
        raise AssertionError("SKILL.md must begin with valid YAML frontmatter delimited by ---")
    return match.group(1), match.group(2)


def parse_simple_yaml_frontmatter(fm: str) -> dict[str, str]:
    """Parse name and description (including >-, |, or quoted scalars) with stdlib only."""
    result: dict[str, str] = {}
    lines = fm.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in (">-", ">", "|-", "|"):
            buf: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or lines[i].strip() == ""):
                if lines[i].strip():
                    buf.append(lines[i].strip())
                i += 1
            result[key] = " ".join(buf)
            continue
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        result[key] = val
        i += 1
    return result


class TestSkillStructureAndCompliance(unittest.TestCase):
    def test_skill_md_exists_and_line_budget(self) -> None:
        self.assertTrue(SKILL_MD.is_file(), f"Missing {SKILL_MD}")
        lines = SKILL_MD.read_text(encoding="utf-8").splitlines()
        self.assertGreater(len(lines), 10, "SKILL.md unexpectedly empty")
        self.assertLessEqual(len(lines), 220, f"SKILL.md has {len(lines)} lines (> 220 limit)")

    def test_skill_md_frontmatter_and_third_person_description(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        fm_raw, _ = extract_frontmatter(text)
        fm = parse_simple_yaml_frontmatter(fm_raw)
        self.assertEqual(fm.get("name"), "tsugami-s20a-production-programming")
        desc = fm.get("description", "")
        self.assertGreater(len(desc), 30, "Frontmatter description too short")
        self.assertRegex(desc, r"S205A|S206A", "Description should name Tsugami S205A/S206A")
        self.assertNotRegex(
            desc,
            r"\b(I|I'm|we|our|my)\b",
            f"Description must use third-person voice, got: {desc!r}",
        )

    def test_relative_links_resolve_to_nonempty_files(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        _, body = extract_frontmatter(text)
        links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", body)
        self.assertTrue(links, "SKILL.md should link to references/, scripts/, or examples/")
        for raw_target in links:
            target = raw_target.split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (SKILL_DIR / target).resolve()
            self.assertTrue(resolved.is_file(), f"Broken relative link in SKILL.md: {raw_target} -> {resolved}")
            self.assertGreater(resolved.stat().st_size, 0, f"Linked file is empty: {resolved}")

    def test_expected_architecture_files_exist(self) -> None:
        expected = [
            SKILL_DIR / "SKILL.md",
            SKILL_DIR / "references" / "workflow-and-iron-laws.md",
            SKILL_DIR / "references" / "materials-and-troubleshooting.md",
            SKILL_DIR / "references" / "tsugami-s20a-program-rules.md",
            AUDIT_SCRIPT,
            E2E_EXAMPLE,
        ]
        for path in expected:
            self.assertTrue(path.is_file(), f"Missing architecture file: {path}")
            self.assertGreater(path.stat().st_size, 0, f"Empty architecture file: {path}")


class TestCalcSubcommand(unittest.TestCase):
    def assert_has_approx(self, data: Any, target: float, places: int = 2, msg: str = "") -> None:
        nums = list(iter_numbers(data))
        self.assertTrue(
            any(abs(n - target) <= 10 ** (-places) for n in nums),
            f"{msg}: expected ~{target} in {data}",
        )

    def test_calc_mid_od_and_id(self) -> None:
        res_od = run_cli(["calc", "mid", "--max", "12.0", "--min", "11.982", "--feature", "od", "--json"])
        self.assertEqual(res_od.returncode, 0, res_od.stderr or res_od.stdout)
        data_od = json.loads(res_od.stdout)
        self.assert_has_approx(data_od, 11.991, places=3, msg="OD midpoint")
        self.assertRegex(json.dumps(data_od, ensure_ascii=False), r"wear|较大|larger|大|偏下|negative|磨耗")

        res_id = run_cli(["calc", "mid", "--max", "4.25", "--min", "4.20", "--feature", "id", "--json"])
        self.assertEqual(res_id.returncode, 0, res_id.stderr or res_id.stdout)
        data_id = json.loads(res_id.stdout)
        self.assert_has_approx(data_id, 4.225, places=3, msg="ID midpoint")
        self.assertRegex(json.dumps(data_id, ensure_ascii=False), r"wear|较小|smaller|小|偏上|positive|磨耗")

        res_bad = run_cli(["calc", "mid", "--max", "10.0", "--min", "12.0", "--json"])
        self.assertNotEqual(res_bad.returncode, 0, "Expected non-zero exit when max < min")

    def test_calc_rpm_formula_and_spindle_caps(self) -> None:
        # Uncapped: 1000 * 100 / (pi * 10) = 3183.09886, vf = 3183 * 0.05 = 159.15
        res = run_cli(["calc", "rpm", "--vc", "100", "--dia", "10", "--fn", "0.05", "--spindle", "main", "--json"])
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)
        data = json.loads(res.stdout)
        expected_n = 1000.0 * 100.0 / (math.pi * 10.0)
        self.assert_has_approx(data, round(expected_n), places=0, msg="Uncapped RPM")
        self.assert_has_approx(data, round(expected_n) * 0.05, places=0, msg="Uncapped vf")

        caps = [
            ("main", 10000),
            ("sub", 12000),
            ("sub_ejector", 10000),
            ("cross", 8000),
            ("g184", 2000),
        ]
        for spindle, cap in caps:
            with self.subTest(spindle=spindle):
                r = run_cli([
                    "calc", "rpm",
                    "--vc", "200",
                    "--dia", "3",
                    "--fn", "0.05",
                    "--spindle", spindle,
                    "--json",
                ])
                self.assertEqual(r.returncode, 0, r.stderr or r.stdout)
                d = json.loads(r.stdout)
                self.assertEqual(d.get("max_rpm"), cap)
                self.assertEqual(d.get("rpm"), cap)
                self.assertTrue(d.get("clamped"))
                self.assert_has_approx(d, cap * 0.05, places=1, msg=f"{spindle} capped vf")

    def test_calc_drill_tip_comp_and_blind_tap_clearance(self) -> None:
        res_118 = run_cli(["calc", "drill", "--dia", "4.0", "--angle", "118", "--json"])
        self.assertEqual(res_118.returncode, 0, res_118.stderr or res_118.stdout)
        self.assert_has_approx(json.loads(res_118.stdout), 1.20, places=2, msg="118 deg tip comp")

        res_140 = run_cli(["calc", "drill", "--dia", "4.2", "--angle", "140", "--json"])
        self.assertEqual(res_140.returncode, 0, res_140.stderr or res_140.stdout)
        self.assert_has_approx(json.loads(res_140.stdout), 0.756, places=2, msg="140 deg tip comp")

        res_blind = run_cli([
            "calc", "drill",
            "--dia", "4.2",
            "--angle", "118",
            "--eff-depth", "8.0",
            "--pitch", "0.8",
            "--blind",
            "--json",
        ])
        self.assertEqual(res_blind.returncode, 0, res_blind.stderr or res_blind.stdout)
        data_blind = json.loads(res_blind.stdout)
        # Straight depth range [8.0 + 4*0.8 = 11.2, 8.0 + 6*0.8 = 12.8], tip comp = 1.26
        self.assert_has_approx(data_blind, 1.26, places=2, msg="4.2mm 118deg tip comp")
        nums = list(iter_numbers(data_blind))
        self.assertTrue(any(abs(n - 11.2) < 0.05 for n in nums), f"Blind tap clearance lower bound missing in {data_blind}")

    def test_calc_thread_od_id_and_plating_precomp(self) -> None:
        # 60 deg OD/ID/form & plating pre-comp (t=0.005)
        res_od = run_cli([
            "calc", "thread",
            "--dia", "10.0",
            "--pitch", "1.0",
            "--plating", "0.005",
            "--json",
        ])
        self.assertEqual(res_od.returncode, 0, res_od.stderr or res_od.stdout)
        d_od = json.loads(res_od.stdout)
        self.assert_has_approx(d_od, 9.90, places=2, msg="OD major D-0.1P")
        self.assert_has_approx(d_od, 8.70, places=2, msg="OD minor D-1.3P")
        self.assert_has_approx(d_od, 0.65, places=2, msg="OD tooth height 0.65P")
        self.assert_has_approx(d_od, -0.010, places=3, msg="OD plating comp -2t")
        self.assert_has_approx(d_od, 0.010, places=3, msg="ID plating comp +2t")
        self.assert_has_approx(d_od, -0.020, places=3, msg="Pitch dia plating comp -4t")

        # ID cutting & forming M5x0.8
        res_m5 = run_cli([
            "calc", "thread",
            "--dia", "5.0",
            "--pitch", "0.8",
            "--plating", "0.005",
            "--json",
        ])
        self.assertEqual(res_m5.returncode, 0, res_m5.stderr or res_m5.stdout)
        d_m5 = json.loads(res_m5.stdout)
        self.assert_has_approx(d_m5, 5.08, places=2, msg="ID major D+0.1P")
        self.assert_has_approx(d_m5, 4.20, places=2, msg="ID cut drill D-P")
        self.assert_has_approx(d_m5, 4.28, places=2, msg="ID cut drill D-0.9P")
        self.assert_has_approx(d_m5, 4.60, places=2, msg="ID form drill min D-0.5P")
        self.assert_has_approx(d_m5, 4.64, places=2, msg="ID form drill max D-0.45P")

    def test_calc_invalid_inputs_exit_2_without_traceback(self) -> None:
        bad_invocations = [
            ["calc", "mid", "--max", "nan", "--min", "10.0", "--json"],
            ["calc", "rpm", "--vc", "inf", "--dia", "10.0", "--json"],
            ["calc", "rpm", "--vc", "100.0", "--dia", "10.0", "--fn", "-0.05", "--json"],
            ["calc", "drill", "--dia", "4.2", "--eff-depth", "8.0", "--blind", "--json"],
        ]
        for args in bad_invocations:
            with self.subTest(args=args):
                res = run_cli(args)
                self.assertEqual(res.returncode, 2, f"Expected exit 2 for {args}, got {res.returncode}: {res.stderr}")
                self.assertNotIn("Traceback", res.stderr + res.stdout)


class TestAuditSubcommandPositive(unittest.TestCase):
    def run_audit_pair(self, ch1: str, ch2: str, extra: list[str] | None = None) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "ch1.nc"
            p2 = Path(tmp) / "ch2.nc"
            p1.write_text(ch1, encoding="utf-8")
            p2.write_text(ch2, encoding="utf-8")
            return run_cli(["audit", "--ch1", str(p1), "--ch2", str(p2), *(extra or [])])

    def test_e2e_sus304_sensor_shaft_passes(self) -> None:
        res = run_cli(["audit", "--program", str(E2E_EXAMPLE), "--json"])
        self.assertEqual(res.returncode, 0, f"E2E example failed audit:\n{res.stdout}\n{res.stderr}")
        payload = json.loads(res.stdout)
        status = str(payload.get("status", "")).upper()
        self.assertEqual(status, "PASS", f"Expected PASS for E2E example, got: {payload}")
        errors = [f for f in payload.get("findings", []) if str(f.get("severity", "ERROR")).upper() == "ERROR"]
        self.assertEqual(errors, [], f"Expected 0 errors on E2E example, got: {errors}")

    def test_golden_ch1_ch2_baseline_passes(self) -> None:
        res = self.run_audit_pair(GOLDEN_CH1, GOLDEN_CH2, ["--json"])
        self.assertEqual(res.returncode, 0, f"Golden baseline failed:\n{res.stdout}\n{res.stderr}")
        payload = json.loads(res.stdout)
        self.assertEqual(str(payload.get("status", "")).upper(), "PASS")

    def test_optional_slash_blocks_and_aux_o9001_subprogram_isolated(self) -> None:
        ch1_with_aux = GOLDEN_CH1.rstrip() + "\n\nO9001 (AUX BAR FEED SUBPROGRAM);\nM580;\nG00 Z0.0;\nM99;\n%\n"
        ch2_with_aux = GOLDEN_CH2.rstrip() + "\n\nO9002 (AUX EJECT SUBPROGRAM);\nM585;\nG00 Z300.0;\nM99;\n%\n"
        res = self.run_audit_pair(ch1_with_aux, ch2_with_aux, ["--json"])
        self.assertEqual(res.returncode, 0, f"Optional/O9001 case failed:\n{res.stdout}\n{res.stderr}")
        payload = json.loads(res.stdout)
        self.assertEqual(str(payload.get("status", "")).upper(), "PASS")
        self.assertEqual(payload.get("error_count", 0), 0)
        isolated = payload.get("summary", {}).get("subprograms_isolated")
        if isolated is not None:
            self.assertTrue(isolated, f"Expected O9001/O9002 to be reported as isolated: {payload}")

    def test_unified_markdown_program_with_markers_passes(self) -> None:
        unified = f"# Test Program\n\n## $1 主轴程序\n```nc\n{GOLDEN_CH1}```\n\n## $2 副轴程序\n```nc\n{GOLDEN_CH2}```\n"
        with tempfile.TemporaryDirectory() as tmp:
            prog = Path(tmp) / "prog.md"
            prog.write_text(unified, encoding="utf-8")
            res = run_cli(["audit", "--program", str(prog), "--json"])
        self.assertEqual(res.returncode, 0, f"Unified markdown program failed:\n{res.stdout}\n{res.stderr}")

    def test_cutoff_x2_boundary_outer_approach_passes(self) -> None:
        # BUG-AUD-1: X2.0 outer approach F0.05 -> X-2.0 F0.020 (0.4x outer feed <= 0.6x) must PASS
        ch1_x2_boundary = GOLDEN_CH1.replace(
            "G99 G01 X2.0 F0.04;\nG01 X-2.0 F0.012;",
            "G99 G01 X2.0 F0.05;\nG01 X-2.0 F0.020;",
        )
        res = self.run_audit_pair(ch1_x2_boundary, GOLDEN_CH2, ["--json"])
        self.assertEqual(res.returncode, 0, f"X2.0 boundary cutoff failed:\n{res.stdout}\n{res.stderr}")
        payload = json.loads(res.stdout)
        self.assertEqual(str(payload.get("status", "")).upper(), "PASS")

    def test_physical_s20a_t07_cutoff_and_t23_cross_passes(self) -> None:
        # Ch.4 physical S205A/S206A comb (§4.3.9.1/3): T01-T07 static OD (T07 cutoff) + T23-T26 cross live
        ch1_phys = (
            GOLDEN_CH1
            .replace("G300 X-2.0 Z55.0 T0808;", "G300 X-2.0 Z55.0 T0707;")
            .replace("N10 T0404 M03 S3500;", "N10 T0101 M03 S3500;")
            .replace("N40 T0202 M03 S0;", "N40 T2323 M03 S0;")
            .replace("M129 S800 Q-1;", "M129 S800 Q0;")
            .replace("N50 T0808 M03 S2500;", "N50 T0707 M03 S2500;")
        )
        res = self.run_audit_pair(ch1_phys, GOLDEN_CH2, ["--json"])
        self.assertEqual(res.returncode, 0, f"Physical T07/T23 case failed:\n{res.stdout}\n{res.stderr}")
        payload = json.loads(res.stdout)
        self.assertEqual(str(payload.get("status", "")).upper(), "PASS")
        self.assertEqual(payload.get("error_count", 0), 0)


class TestAuditSubcommandNegativeFaultInjection(unittest.TestCase):
    def assert_fault_fails(
        self,
        ch1: str,
        ch2: str,
        expected_regex: str,
        extra: list[str] | None = None,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "ch1.nc"
            p2 = Path(tmp) / "ch2.nc"
            p1.write_text(ch1, encoding="utf-8")
            p2.write_text(ch2, encoding="utf-8")
            res = run_cli(["audit", "--ch1", str(p1), "--ch2", str(p2), "--json", *(extra or [])])
        self.assertNotEqual(res.returncode, 0, f"Expected audit failure ({expected_regex}), but got exit 0:\n{res.stdout}")
        combined = f"{res.stdout}\n{res.stderr}"
        self.assertRegex(combined, expected_regex, f"Expected diagnostic matching /{expected_regex}/, got:\n{combined}")
        payload = json.loads(res.stdout)
        self.assertEqual(str(payload.get("status", "")).upper(), "FAIL")
        self.assertGreaterEqual(payload.get("error_count", 0), 1)
        findings = payload.get("findings", [])
        self.assertTrue(findings, f"Expected non-empty findings in {payload}")
        self.assertTrue(
            any(f.get("line") is not None for f in findings),
            f"Expected line-referenced findings in {payload}",
        )

    # Rule A1: Origin Reset & Header
    def test_a1_g300_with_x_missing_t(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("G300 X-2.0 Z55.0 T0808;", "G300 X-2.0 Z55.0;")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A1|G300|T")

    def test_a1_g310_missing_z(self) -> None:
        bad_ch2 = GOLDEN_CH2.replace("G310 Z300.0 T9900;", "G310 T9900;")
        self.assert_fault_fails(GOLDEN_CH1, bad_ch2, r"A1|G310|Z")

    def test_a1_g310_invalid_t0100(self) -> None:
        bad_ch2 = GOLDEN_CH2.replace("G310 Z300.0 T9900;", "G310 Z300.0 T0100;")
        self.assert_fault_fails(GOLDEN_CH1, bad_ch2, r"A1|G310|T0100|T9900")

    def test_a1_missing_g150(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("G150 Z-0.1;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A1|G150")

    # Rule A2: Wait Code Pairing & Deadlock
    def test_a2_wait_code_missing_partner(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M500;\n", "M500;\nM510;\n")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A2|M510|wait")

    def test_a2_wait_code_out_of_order_crossing(self) -> None:
        bad_ch2 = GOLDEN_CH2.replace("M595;", "M596_TMP;").replace("M596;", "M595;").replace("M596_TMP;", "M596;")
        self.assert_fault_fails(GOLDEN_CH1, bad_ch2, r"A2|M595|M596|order|wait")

    # Rule A3: Pickoff & Cutoff Sync Chain
    def test_a3_missing_m53_before_m20_cutoff(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M53;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A3|M53")

    def test_a3_missing_m56_before_m20_cutoff(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M56;\n", "").replace("M57;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A3|M56")

    def test_a3_unclosed_m56_without_m57(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M57;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A3|M57|M56")

    def test_a3_ch2_retract_before_post_cutoff_wait(self) -> None:
        bad_ch2 = GOLDEN_CH2.replace(
            "M597;\nG00 Z300.0 M105 T0;",
            "G00 Z300.0 M105 T0;\nM597;",
        )
        self.assert_fault_fails(GOLDEN_CH1, bad_ch2, r"A3|Z300|retract|M597|M57")

    # Rule A4: Collet & Coolant Safety
    def test_a4_m11_inside_active_m56_m57(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M53;\n", "M53;\nM11;\n")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A4|M11|M56")

    def test_a4_m21_inside_active_m56_m57(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M53;\n", "M53;\nM21;\n")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A4|M21|M56")

    def test_a4_ch1_cutting_after_m05_without_coolant(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace(
            "G00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
            "M05;\nM03 S2000;\nG01 X11.0 F0.05;\nG00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
        )
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A4|M08|coolant|M05")

    # Rule A5: Threading, Tapping & Feed/CSS Modal Safety
    def test_a5_g92_threading_while_g96_active(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("G97 S1200 M08;\n", "M08;\n").replace("G97 S3000;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G96|G92|G97")

    def test_a5_g76_threading_while_g96_active(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace(
            "G97 S1200 M08;\nG00 X12.0 Z-3.0;\nM34;\nG92 X9.4 Z10.0 F1.0;\nX8.9;\nX8.7;\nM35;",
            "M08;\nG00 X12.0 Z-3.0;\nG76 P010060 Q100 R0.05;\nG76 X8.7 Z10.0 P650 Q200 F1.0;",
        ).replace("G97 S3000;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G96|G76|G97")

    def test_a5_g96_forbidden_in_ch2(self) -> None:
        bad_ch2 = GOLDEN_CH2.replace("N10 T3131 M103 S2500;", "N10 T3131 M103 S2500;\nG50 S3000;\nG96 S120;")
        self.assert_fault_fails(GOLDEN_CH1, bad_ch2, r"A5|G96|\$2|ch2")

    def test_a5_g84_missing_m29(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M29 S800;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|M29|G84")

    def test_a5_g84_missing_g80_cancel(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("G80;\n", "")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G80|G84")

    def test_a5_g184_integer_q_missing_decimal(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("G184 X7.0 R17.0 Q1.5 F0.5;", "G184 X7.0 R17.0 Q2 F0.5;")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G184|Q|decimal")

    def test_a5_g184_integer_f_missing_decimal(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("G184 X7.0 R17.0 Q1.5 F0.5;", "G184 X7.0 R17.0 Q1.5 F1;")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G184|F|decimal")

    def test_a5_g184_rpm_exceeds_2000(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace("M129 S800 Q-1;", "M129 S2500 Q-1;")
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G184|2000|S2500|RPM")

    def test_a5_g99_cutting_with_spindle_stopped(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace(
            "G00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
            "M05;\nM08;\nG99 G01 X11.0 F0.05;\nM03 S3000;\nG00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
        )
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G99|stopped|spindle|M05")

    # Rule A6: G98 / T-Code / RPM / Cutoff Feed Checks
    def test_a6_g98_decimal_f(self) -> None:
        bad_ch2 = GOLDEN_CH2.replace("G98 G01 Z0 F3000;", "G98 G01 Z0 F3000.0;")
        self.assert_fault_fails(GOLDEN_CH1, bad_ch2, r"A6|G98|F|decimal")

    def test_a6_t_code_with_m00_and_m01(self) -> None:
        bad_m00 = GOLDEN_CH1.replace("N10 T0404 M03 S3500;", "N10 T0404 M00;")
        self.assert_fault_fails(bad_m00, GOLDEN_CH2, r"A6|T|M00")

        bad_m01 = GOLDEN_CH1.replace("N10 T0404 M03 S3500;", "N10 T0404 M01;")
        self.assert_fault_fails(bad_m01, GOLDEN_CH2, r"A6|T|M01")

    def test_a6_rpm_exceeds_ch1_and_cross_limits(self) -> None:
        bad_ch1_rpm = GOLDEN_CH1.replace("N10 T0404 M03 S3500;", "N10 T0404 M03 S10500;")
        self.assert_fault_fails(bad_ch1_rpm, GOLDEN_CH2, r"A6|10000|10500|RPM")

        bad_cross_rpm = GOLDEN_CH1.replace(
            "G00 X120.0 T0;\n(CUTOFF & PICKOFF SYNC);",
            "N45 T0101 M23 S8500;\nM08;\nG98 G01 X5.0 F120;\nG00 X120.0 M25 T0;\nG99;\n(CUTOFF & PICKOFF SYNC);",
        )
        self.assert_fault_fails(bad_cross_rpm, GOLDEN_CH2, r"A6|8000|8500|cross|RPM")

    def test_a6_cutoff_center_feed_without_stepdown(self) -> None:
        bad_cutoff = GOLDEN_CH1.replace(
            "G99 G01 X2.0 F0.04;\nG01 X-2.0 F0.012;",
            "G99 G01 X-2.0 F0.04;",
        )
        self.assert_fault_fails(bad_cutoff, GOLDEN_CH2, r"A6|cutoff|feed|step")

        # BUG-AUD-1: pre-cutoff fast G01 X16.0 F0.20 must not mask missing slowdown (X2.0 F0.04 -> X-2.0 F0.04)
        bad_masked = GOLDEN_CH1.replace(
            "G99 G01 X2.0 F0.04;\nG01 X-2.0 F0.012;",
            "G99 G01 X16.0 F0.20;\nG01 X2.0 F0.04;\nG01 X-2.0 F0.04;",
        )
        self.assert_fault_fails(bad_masked, GOLDEN_CH2, r"A6|cutoff|feed|step")

        # BUG-AUD-1: intermediate X1.5 F0.04 before X-2.0 F0.012 crossed X2.0 at F0.04
        bad_cross_early = GOLDEN_CH1.replace(
            "G99 G01 X2.0 F0.04;\nG01 X-2.0 F0.012;",
            "G99 G01 X15.0 F0.04;\nG01 X1.5 F0.04;\nG01 X-2.0 F0.012;",
        )
        self.assert_fault_fails(bad_cross_early, GOLDEN_CH2, r"A6|cutoff|feed|step")

    # Gate 2 Regression Tests (Minor-2, BUG-AUD-2..BUG-AUD-5)
    def test_a5_g184_station_and_q_polarity_regression(self) -> None:
        for static_t in ("T0505", "T0606"):
            bad_station = GOLDEN_CH1.replace("N40 T0202 M03 S0;", f"N40 {static_t} M03 S0;")
            self.assert_fault_fails(bad_station, GOLDEN_CH2, r"A5|G184|M129|T01|T02|T03")

        bad_q_on_t02 = GOLDEN_CH1.replace("M129 S800 Q-1;", "M129 S800 Q0;")
        self.assert_fault_fails(bad_q_on_t02, GOLDEN_CH2, r"A5|G184|M129|Q-1|Q0")

        for cross_t in ("T0101", "T0303"):
            bad_q_on_t01_t03 = GOLDEN_CH1.replace("N40 T0202 M03 S0;", f"N40 {cross_t} M03 S0;")
            self.assert_fault_fails(bad_q_on_t01_t03, GOLDEN_CH2, r"A5|G184|M129|Q-1|Q0")

    def test_a6_g50_and_standalone_s_under_g96_rpm_limit(self) -> None:
        bad_g50 = GOLDEN_CH1.replace("G50 S4500;", "G50 S15000;")
        self.assert_fault_fails(bad_g50, GOLDEN_CH2, r"A6|10000|15000|RPM")

        bad_standalone_s = GOLDEN_CH1.replace("G96 S140 M08;", "G96 S140 M08;\nS15000;")
        self.assert_fault_fails(bad_standalone_s, GOLDEN_CH2, r"A6|10000|15000|RPM")

    def test_a6_g98_inheriting_decimal_f_from_g99(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace(
            "G01 Z26.0 F0.04;",
            "G99 G01 X10.0 F0.05;\nG98 G01 X8.0;\nG99;\nG01 Z26.0 F0.04;",
        )
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A6|G98|F|decimal")

    def test_a3_ch2_incremental_w_retract_before_post_cutoff_wait(self) -> None:
        bad_ch2 = GOLDEN_CH2.replace(
            "M597;\nG00 Z300.0 M105 T0;",
            "G00 W292.0 M105 T0;\nM597;\nG00 Z300.0;",
        )
        self.assert_fault_fails(GOLDEN_CH1, bad_ch2, r"A3|retract|W292|Z300|M597|M57")

    def test_a5_g184_and_g186_missing_f(self) -> None:
        bad_g184 = GOLDEN_CH1.replace("G184 X7.0 R17.0 Q1.5 F0.5;", "G184 X7.0 R17.0 Q1.5;")
        self.assert_fault_fails(bad_g184, GOLDEN_CH2, r"A5|G184|F")

        bad_g186 = GOLDEN_CH2.replace(
            "G00 Z50.0 T0;",
            "M129 S800 Q0;\nG186 Y5.0 R10.0 Q1.5;\nG00 Z50.0 T0;",
        )
        self.assert_fault_fails(GOLDEN_CH1, bad_g186, r"A5|G186|F")

    def test_a5_standalone_s0_stops_spindle_for_g99(self) -> None:
        bad_ch1 = GOLDEN_CH1.replace(
            "G00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
            "S0;\nG99 G01 X11.0 F0.05;\nM03 S3000;\nG00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
        )
        self.assert_fault_fails(bad_ch1, GOLDEN_CH2, r"A5|G99|stopped|spindle|S0")

    def test_a4_m09_and_same_block_m08_m05_coolant_off(self) -> None:
        bad_m09 = GOLDEN_CH1.replace(
            "G00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
            "M09;\nG01 X11.0 F0.05;\nG00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
        )
        self.assert_fault_fails(bad_m09, GOLDEN_CH2, r"A4|M08|coolant|M09")

        bad_same_block = GOLDEN_CH1.replace(
            "G00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
            "M08 M05;\nM03 S2000;\nG01 X11.0 F0.05;\nG00 X120.0 T0;\n(AXIAL RIGID TAP M4x0.7);",
        )
        self.assert_fault_fails(bad_same_block, GOLDEN_CH2, r"A4|M08|coolant|M05")


if __name__ == "__main__":
    unittest.main()
