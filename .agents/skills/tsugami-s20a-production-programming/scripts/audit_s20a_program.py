#!/usr/bin/env python3
"""
Tsugami S205A/S206A Dual-Channel ($1/$2) Production Calculator & Program Auditor.

Pure Python 3 standard library implementation (zero external dependencies).
Enforces Tsugami S205A/S206A (3281-LTQ0C-05) programming rules A1-A6 and
provides deterministic engineering calculations for mid-value, RPM/feed,
drill tip/blind-tap depth, and 60-degree thread/plating allowances.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# Machine limits from 3281-LTQ0C-05 §2.8.1 & §7.5.12 / §7.5.14
SPINDLE_MAX_RPM: dict[str, int] = {
    "main": 10000,
    "sub": 12000,
    "sub_ejector": 10000,
    "cross": 8000,
    "g184": 2000,
}

CUTTING_GCODES = {
    1, 2, 3, 32, 71, 72, 73, 74, 75, 76,
    83, 84, 85, 86, 87, 88, 89, 90, 92, 94,
    184, 186,
}
NON_CUTTING_GCODES = {0, 4, 28, 50, 80, 150, 300, 310}
THREADING_GCODES = {32, 76, 92}
MODAL_MOTION_GCODES = {0, 1, 2, 3, 32, 90, 92, 94}
AXIS_LETTERS = {"X", "Z", "U", "W", "Y", "V", "C", "H"}

TOKEN_RE = re.compile(r"/?[A-Za-z](?:[+-]?\d+(?:\.\d*)?|[+-]?\.\d+)")
O_PROG_RE = re.compile(r"^O(\d{4})$", re.IGNORECASE)
M9_CALL_RE = re.compile(r"^M9(\d{4})$", re.IGNORECASE)


@dataclass
class Token:
    letter: str
    raw_val: str
    optional: bool = False

    @property
    def raw(self) -> str:
        prefix = "/" if self.optional else ""
        return f"{prefix}{self.letter}{self.raw_val}"

    def as_int(self) -> int | None:
        if "." in self.raw_val:
            return None
        try:
            return int(self.raw_val)
        except ValueError:
            return None

    def as_float(self) -> float | None:
        try:
            return float(self.raw_val)
        except ValueError:
            return None


@dataclass
class ParsedBlock:
    line_no: int
    raw_line: str
    code_text: str
    tokens: list[Token] = field(default_factory=list)

    def g_codes(self) -> list[int]:
        out: list[int] = []
        for t in self.tokens:
            if t.letter == "G":
                val = t.as_int()
                if val is not None:
                    out.append(val)
        return out

    def m_tokens(self) -> list[Token]:
        return [t for t in self.tokens if t.letter == "M"]

    def m_codes(self) -> list[int]:
        out: list[int] = []
        for t in self.tokens:
            if t.letter == "M":
                val = t.as_int()
                if val is not None:
                    out.append(val)
        return out

    def get_tokens(self, letter: str) -> list[Token]:
        return [t for t in self.tokens if t.letter == letter]

    def get_float(self, letter: str) -> float | None:
        toks = self.get_tokens(letter)
        if not toks:
            return None
        return toks[-1].as_float()

    def has_letter(self, letter: str) -> bool:
        return any(t.letter == letter for t in self.tokens)


@dataclass
class Finding:
    rule_id: str
    severity: str  # "ERROR" | "WARNING"
    channel: str   # "$1" | "$2" | "BOTH"
    line: int | None
    code: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "channel": self.channel,
            "line": self.line,
            "code": self.code,
            "message": self.message,
        }


# ---------------------------------------------------------------------------
# Calculator subcommands
# ---------------------------------------------------------------------------

def run_calc_mid(args: argparse.Namespace) -> dict[str, Any]:
    if not (math.isfinite(args.max) and math.isfinite(args.min)):
        raise ValueError("--max and --min must be finite numbers.")
    if args.max < args.min:
        raise ValueError(f"--max ({args.max}) must be >= --min ({args.min}).")
    mid_val = round((args.max + args.min) / 2.0, 6)
    band = round(args.max - args.min, 6)
    feature = args.feature or "general"

    if feature == "od":
        wear_guidance = (
            "OD tool tip wear increases part diameter over a run. "
            "Target first-article at mid_value or slightly negative (-0.002 to -0.005 mm within band); "
            "adjust via OFFSET -> WEAR (typically negative X wear to cut smaller, verify sign on machine)."
        )
    elif feature == "id":
        wear_guidance = (
            "ID boring tool tip wear decreases bore diameter over a run. "
            "Target first-article at mid_value or slightly positive (+0.002 to +0.005 mm within band); "
            "adjust via OFFSET -> WEAR (typically positive X wear to bore larger, verify sign on machine)."
        )
    else:
        wear_guidance = (
            "OD wear drives diameter larger (bias first-article slightly below mid); "
            "ID wear drives bore smaller (bias first-article slightly above mid). "
            "Always tune via OFFSET -> WEAR rather than editing nominal NC coordinates."
        )

    return {
        "mode": "mid",
        "max": args.max,
        "min": args.min,
        "mid_value": mid_val,
        "tolerance_band": band,
        "feature": feature,
        "wear_guidance": wear_guidance,
    }


def run_calc_rpm(args: argparse.Namespace) -> dict[str, Any]:
    if not (math.isfinite(args.vc) and math.isfinite(args.dia)):
        raise ValueError("--vc and --dia must be finite numbers.")
    if args.dia <= 0:
        raise ValueError("--dia must be > 0.")
    if args.vc < 0:
        raise ValueError("--vc must be >= 0.")
    if args.fn is not None and (not math.isfinite(args.fn) or args.fn < 0):
        raise ValueError("--fn must be a finite number >= 0.")

    spindle = args.spindle
    max_rpm = SPINDLE_MAX_RPM[spindle]
    raw_rpm = (1000.0 * args.vc) / (math.pi * args.dia)
    clamped = raw_rpm > max_rpm
    rpm = min(int(round(raw_rpm)), max_rpm)
    vf = round(rpm * args.fn, 4) if args.fn is not None else None

    return {
        "mode": "rpm",
        "vc": args.vc,
        "dia": args.dia,
        "spindle": spindle,
        "max_rpm": max_rpm,
        "raw_rpm": round(raw_rpm, 2),
        "rpm": rpm,
        "clamped": clamped,
        "fn": args.fn,
        "vf": vf,
    }


def run_calc_drill(args: argparse.Namespace) -> dict[str, Any]:
    if not math.isfinite(args.dia) or args.dia <= 0:
        raise ValueError("--dia must be a finite number > 0.")
    tip_factor = 0.30 if args.angle == 118 else 0.18
    tip_comp = round(tip_factor * args.dia, 4)

    eff = args.eff_depth
    pitch = args.pitch
    blind = bool(args.blind)

    if blind and pitch is None:
        raise ValueError("--blind requires --pitch <mm> to compute blind tap drill clearance.")
    if pitch is not None and (not math.isfinite(pitch) or pitch <= 0):
        raise ValueError("--pitch must be a finite number > 0.")
    if eff is not None and (not math.isfinite(eff) or eff < 0):
        raise ValueError("--eff-depth must be a finite number >= 0.")

    straight_nominal: float | None = None
    straight_range: list[float] | None = None
    total_nominal: float | None = None
    total_range: list[float] | None = None
    ld_ratio: float | None = None
    peck_guidance = "Provide --eff-depth to compute L/D ratio and total drill tip depth."

    if eff is not None:
        ld_ratio = round(eff / args.dia, 2)
        if blind and pitch is not None:
            s_min = round(eff + 4.0 * pitch, 4)
            s_nom = round(eff + 5.0 * pitch, 4)
            s_max = round(eff + 6.0 * pitch, 4)
            straight_nominal = s_nom
            straight_range = [s_min, s_max]
            total_nominal = round(s_nom + tip_comp, 4)
            total_range = [round(s_min + tip_comp, 4), round(s_max + tip_comp, 4)]
        else:
            straight_nominal = round(eff, 4)
            total_nominal = round(eff + tip_comp, 4)

        if ld_ratio <= 3.0:
            peck_guidance = (
                f"L/D = {ld_ratio} <= 3D: standard drilling (use 0.3D-0.5D explicit G01 peck in SUS304/316)."
            )
        elif ld_ratio <= 5.0:
            peck_guidance = (
                f"L/D = {ld_ratio} (3D < L <= 5D): peck drilling required "
                "(0.5D-1.0D Al/Brass/Steel; 0.3D-0.5D SUS304/316; no bottom dwell; "
                "explicit G01 peck preferred per 3281-LTQ0C-05 §7.9.2)."
            )
        else:
            peck_guidance = (
                f"L/D = {ld_ratio} > 5D: deep-hole strategy required "
                "(1.5-2D pilot hole -> low-RPM entry -> internal-coolant drill + high-pressure oil §9.1)."
            )

    return {
        "mode": "drill",
        "dia": args.dia,
        "angle": args.angle,
        "tip_factor": tip_factor,
        "tip_comp": tip_comp,
        "eff_depth": eff,
        "blind": blind,
        "pitch": pitch,
        "straight_depth_nominal": straight_nominal,
        "straight_depth_range": straight_range,
        "total_depth_nominal": total_nominal,
        "total_depth_range": total_range,
        "ld_ratio": ld_ratio,
        "peck_guidance": peck_guidance,
    }


def run_calc_thread(args: argparse.Namespace) -> dict[str, Any]:
    if not (math.isfinite(args.dia) and math.isfinite(args.pitch) and math.isfinite(args.plating)):
        raise ValueError("--dia, --pitch, and --plating must be finite numbers.")
    if args.dia <= 0 or args.pitch <= 0:
        raise ValueError("--dia and --pitch must be > 0.")
    if args.plating < 0:
        raise ValueError("--plating must be >= 0.")

    d = args.dia
    p = args.pitch
    t = args.plating

    od_actual = round(d - 0.1 * p, 4)
    od_minor = round(d - 1.3 * p, 4)
    od_height = round(0.65 * p, 4)
    od_radial_cut = round(0.60 * p, 4)

    id_actual_major = round(d + 0.1 * p, 4)
    id_cut_drill = round(d - p, 4)
    id_cut_drill_alt = round(d - 0.9 * p, 4)
    id_form_min = round(d - 0.50 * p, 4)
    id_form_max = round(d - 0.45 * p, 4)

    od_comp = round(-2.0 * t, 6)
    id_comp = round(2.0 * t, 6)
    pitch_comp_60 = round(-4.0 * t, 6)

    result: dict[str, Any] = {
        "mode": "thread",
        "dia": d,
        "pitch": p,
        "od_actual": od_actual,
        "od_minor": od_minor,
        "od_thread_height": od_height,
        "od_radial_cut_from_actual": od_radial_cut,
        "id_actual_major": id_actual_major,
        "id_cut_tap_drill": id_cut_drill,
        "id_cut_tap_drill_alt": id_cut_drill_alt,
        "id_form_tap_drill_min": id_form_min,
        "id_form_tap_drill_max": id_form_max,
        "plating_t": t,
        "plating_od_comp": od_comp,
        "plating_id_comp": id_comp,
        "plating_pitch_dia_comp_60": pitch_comp_60,
    }
    if t > 0:
        result["pre_plating_od_actual"] = round(od_actual + od_comp, 4)
        result["pre_plating_od_minor"] = round(od_minor + od_comp, 4)
        result["pre_plating_id_tap_drill"] = round(id_cut_drill + id_comp, 4)
    return result


# ---------------------------------------------------------------------------
# NC Parsing & Subprogram Isolation
# ---------------------------------------------------------------------------

def strip_nc_comments(line: str) -> str:
    # Normalize full-width minus/semicolon just in case
    s = line.replace("－", "-").replace("；", ";")
    # Remove (...) comments cleanly
    out: list[str] = []
    depth = 0
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth > 0:
                depth -= 1
        elif depth == 0:
            out.append(ch)
    cleaned = "".join(out)
    # Strip ; EOB and trailing inline comment
    if ";" in cleaned:
        cleaned = cleaned.split(";", 1)[0]
    return cleaned.strip()


def tokenize_nc(code_text: str) -> list[Token]:
    tokens: list[Token] = []
    for m in TOKEN_RE.finditer(code_text):
        raw = m.group(0)
        optional = raw.startswith("/")
        body = raw[1:] if optional else raw
        letter = body[0].upper()
        val = body[1:]
        tokens.append(Token(letter=letter, raw_val=val, optional=optional))
    return tokens


def parse_lines_to_blocks(numbered_lines: list[tuple[int, str]]) -> list[ParsedBlock]:
    blocks: list[ParsedBlock] = []
    for line_no, raw_line in numbered_lines:
        code_text = strip_nc_comments(raw_line)
        if not code_text or code_text == "%":
            continue
        tokens = tokenize_nc(code_text)
        blocks.append(
            ParsedBlock(
                line_no=line_no,
                raw_line=raw_line.rstrip("\n"),
                code_text=code_text,
                tokens=tokens,
            )
        )
    return blocks


def _classify_heading(text: str) -> str | None:
    low = text.lower()
    has_1 = bool(re.search(r"(?<!\d)\$1\b|主轴侧|channel\s*1|\bch1\b", low))
    has_2 = bool(re.search(r"(?<!\d)\$2\b|副轴侧|背轴侧|channel\s*2|\bch2\b", low))
    if has_1 and not has_2:
        return "$1"
    if has_2 and not has_1:
        return "$2"
    return None


def _split_raw_channels(numbered_lines: list[tuple[int, str]]) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    ch1: list[tuple[int, str]] = []
    ch2: list[tuple[int, str]] = []
    current: str | None = None
    for line_no, raw in numbered_lines:
        stripped = strip_nc_comments(raw)
        if re.match(r"^\$1(?:\b|$)", stripped):
            current = "$1"
            continue
        if re.match(r"^\$2(?:\b|$)", stripped):
            current = "$2"
            continue
        if current == "$1":
            ch1.append((line_no, raw))
        elif current == "$2":
            ch2.append((line_no, raw))
    return ch1, ch2


def extract_channels_from_program(path: Path) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    numbered = list(enumerate(lines, start=1))

    # Check if raw NC file has top-level $1 / $2 markers outside Markdown fences
    has_fences = any(line.strip().startswith("```") for line in lines)
    if not has_fences:
        return _split_raw_channels(numbered)

    # Parse Markdown fences
    fences: list[tuple[str | None, str, list[tuple[int, str]]]] = []
    current_heading_ch: str | None = None
    in_fence = False
    fence_lang = ""
    fence_ch_hint: str | None = None
    fence_lines: list[tuple[int, str]] = []

    for line_no, line in numbered:
        s = line.strip()
        if not in_fence:
            if s.startswith("```"):
                in_fence = True
                fence_lang = s[3:].strip().lower()
                fence_ch_hint = current_heading_ch
                fence_lines = []
            else:
                if s.startswith("#") or s.startswith("**") or re.match(r"^\$[12]\b", s):
                    cls = _classify_heading(s)
                    if cls is not None:
                        current_heading_ch = cls
        else:
            if s.startswith("```"):
                fences.append((fence_ch_hint, fence_lang, fence_lines))
                in_fence = False
            else:
                fence_lines.append((line_no, line))

    # 1) Prefer any fence that itself contains both $1 and $2 markers
    for _, lang, flines in fences:
        if lang in {"mermaid", "bash", "sh", "shell", "python", "json", "yaml", "diff", "text"}:
            continue
        c1, c2 = _split_raw_channels(flines)
        if c1 and c2:
            return c1, c2

    # 2) Otherwise combine fences tagged to $1 and $2 headings
    ch1: list[tuple[int, str]] = []
    ch2: list[tuple[int, str]] = []
    nc_langs = {"", "nc", "gcode", "cnc", "fanuc", "iso"}
    for ch_hint, lang, flines in fences:
        if lang not in nc_langs:
            continue
        if ch_hint is None:
            continue
        # Ensure it actually contains NC-like tokens
        has_nc = any(
            re.search(r"\b(?:O\d{4}|G\d+|M\d+|T\d{2,4})\b", strip_nc_comments(txt), re.IGNORECASE)
            for _, txt in flines
        )
        if not has_nc:
            continue
        if ch_hint == "$1":
            ch1.extend(flines)
        elif ch_hint == "$2":
            ch2.extend(flines)

    if ch1 or ch2:
        return ch1, ch2

    # Fallback: try raw split even if stray backticks existed
    return _split_raw_channels(numbered)


def extract_single_channel(path: Path, channel_marker: str) -> list[tuple[int, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    out: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, start=1):
        stripped = strip_nc_comments(line)
        if stripped in {"$1", "$2"} or stripped == channel_marker:
            continue
        out.append((idx, line))
    return out


def isolate_primary_and_subprograms(
    blocks: list[ParsedBlock], channel: str
) -> tuple[list[ParsedBlock], list[str]]:
    """
    Isolate primary program blocks from auxiliary O9xxx subprograms (e.g., O9001-O9003
    after main M30 or standalone O9xxx..M99 blocks).
    """
    primary: list[ParsedBlock] = []
    subprograms: list[str] = []
    seen_main_m30 = False
    in_sub = False

    for blk in blocks:
        code_upper = blk.code_text.strip().upper()
        # Check O-number header
        o_match = None
        for part in code_upper.split():
            m = O_PROG_RE.match(part)
            if m:
                o_match = m.group(0).upper()
                break

        if o_match:
            o_num = int(o_match[1:])
            if seen_main_m30 or o_num >= 9000:
                in_sub = True
                subprograms.append(f"{channel}:{o_match}")
                continue
            else:
                in_sub = False

        if in_sub:
            m_codes = blk.m_codes()
            if 99 in m_codes:
                in_sub = False
            continue

        primary.append(blk)
        if 30 in blk.m_codes():
            seen_main_m30 = True

    return primary, subprograms


# ---------------------------------------------------------------------------
# Rule Checks A1 - A6
# ---------------------------------------------------------------------------

def _is_cutting_block(blk: ParsedBlock, modal_motion: int) -> bool:
    g_codes = blk.g_codes()
    if any(g in NON_CUTTING_GCODES for g in g_codes):
        # Note: if G00 is explicitly on the block alongside nothing cutting, non-cutting
        if not any(g in CUTTING_GCODES for g in g_codes):
            return False
    if any(g in CUTTING_GCODES for g in g_codes):
        return True
    if modal_motion in {1, 2, 3, 32, 90, 92, 94}:
        if any(blk.has_letter(ax) for ax in AXIS_LETTERS):
            return True
    return False


def _find_wait_codes(blocks: list[ParsedBlock]) -> list[tuple[int, str, ParsedBlock]]:
    waits: list[tuple[int, str, ParsedBlock]] = []
    for idx, blk in enumerate(blocks):
        for m in blk.m_codes():
            if 500 <= m <= 699:
                waits.append((idx, f"M{m}", blk))
    return waits


def _wait_rank_at(block_idx: int, wait_block_indices: list[int]) -> int:
    rank = 0
    for wi in wait_block_indices:
        if wi < block_idx:
            rank += 1
        else:
            break
    return rank


def audit_programs(
    ch1_lines: list[tuple[int, str]],
    ch2_lines: list[tuple[int, str]],
    max_main_rpm: int = 10000,
    max_sub_rpm: int = 12000,
) -> dict[str, Any]:
    findings: list[Finding] = []

    ch1_all = parse_lines_to_blocks(ch1_lines)
    ch2_all = parse_lines_to_blocks(ch2_lines)

    ch1_blocks, sub1 = isolate_primary_and_subprograms(ch1_all, "$1")
    ch2_blocks, sub2 = isolate_primary_and_subprograms(ch2_all, "$2")
    subprograms_isolated = sub1 + sub2

    if not ch1_blocks or not ch2_blocks:
        findings.append(
            Finding(
                rule_id="PARSE",
                severity="ERROR",
                channel="BOTH",
                line=None,
                code="",
                message=(
                    f"Both $1 and $2 non-empty NC blocks are required "
                    f"(found $1={len(ch1_blocks)} blocks, $2={len(ch2_blocks)} blocks)."
                ),
            )
        )
        return _build_report(findings, ch1_blocks, ch2_blocks, [], [], subprograms_isolated)

    # ------------------------------------------------------------------
    # Rule A1: Origin Reset & Header
    # ------------------------------------------------------------------
    m9_target: str | None = None
    has_g300 = False
    has_g150 = False
    for blk in ch1_blocks:
        for tok in blk.tokens:
            if tok.letter == "M":
                m_match = M9_CALL_RE.match(f"M{tok.raw_val}")
                if m_match and m9_target is None:
                    m9_target = m_match.group(1)
        g_codes = blk.g_codes()
        if 300 in g_codes:
            has_g300 = True
            if (blk.has_letter("X") or blk.has_letter("U")) and not blk.has_letter("T"):
                findings.append(
                    Finding(
                        rule_id="A1",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G300 with X/U requires T code on the same block (§7.5.11: 3010 T X ERROR).",
                    )
                )
        if 150 in g_codes:
            has_g150 = True

    if m9_target is None:
        findings.append(
            Finding(
                rule_id="A1",
                severity="ERROR",
                channel="$1",
                line=ch1_blocks[0].line_no,
                code=ch1_blocks[0].code_text,
                message="$1 primary program missing sub-spindle call M9xxxx (e.g. M90002).",
            )
        )
    if not has_g300:
        findings.append(
            Finding(
                rule_id="A1",
                severity="ERROR",
                channel="$1",
                line=ch1_blocks[0].line_no,
                code=ch1_blocks[0].code_text,
                message="$1 primary program missing G300 origin reset.",
            )
        )
    if not has_g150:
        findings.append(
            Finding(
                rule_id="A1",
                severity="ERROR",
                channel="$1",
                line=ch1_blocks[0].line_no,
                code=ch1_blocks[0].code_text,
                message="$1 primary program missing G150 Z1 work-coordinate setting.",
            )
        )

    ch2_o_num: str | None = None
    has_g310 = False
    for blk in ch2_blocks:
        for part in blk.code_text.split():
            om = O_PROG_RE.match(part)
            if om and ch2_o_num is None:
                ch2_o_num = om.group(1)
        g_codes = blk.g_codes()
        if 310 in g_codes:
            has_g310 = True
            if not blk.has_letter("Z"):
                findings.append(
                    Finding(
                        rule_id="A1",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G310 requires Z coordinate (§7.5.11: 3011 T Z ERROR).",
                    )
                )
            for t_tok in blk.get_tokens("T"):
                digits = re.sub(r"\D", "", t_tok.raw_val)
                valid_t = False
                if len(digits) == 4:
                    station = int(digits[:2])
                    if digits == "9900" or 31 <= station <= 34:
                        valid_t = True
                if not valid_t:
                    findings.append(
                        Finding(
                            rule_id="A1",
                            severity="ERROR",
                            channel="$2",
                            line=blk.line_no,
                            code=blk.code_text,
                            message=(
                                f"G310 T{t_tok.raw_val} invalid; only T9900 or T31xx-T34xx allowed "
                                "(§7.5.11: 3000 T COMMAND ALARM)."
                            ),
                        )
                    )

    if ch2_o_num is None:
        findings.append(
            Finding(
                rule_id="A1",
                severity="ERROR",
                channel="$2",
                line=ch2_blocks[0].line_no,
                code=ch2_blocks[0].code_text,
                message="$2 primary program missing Oxxxx program number.",
            )
        )
    elif m9_target is not None and ch2_o_num != m9_target:
        findings.append(
            Finding(
                rule_id="A1",
                severity="ERROR",
                channel="$2",
                line=ch2_blocks[0].line_no,
                code=ch2_blocks[0].code_text,
                message=f"$2 program O{ch2_o_num} does not match $1 call M9{m9_target}.",
            )
        )
    if not has_g310:
        findings.append(
            Finding(
                rule_id="A1",
                severity="ERROR",
                channel="$2",
                line=ch2_blocks[0].line_no,
                code=ch2_blocks[0].code_text,
                message="$2 primary program missing G310 origin reset.",
            )
        )

    # ------------------------------------------------------------------
    # Rule A2: Wait Code Pairing & Deadlock (M500-M699)
    # ------------------------------------------------------------------
    waits1 = _find_wait_codes(ch1_blocks)
    waits2 = _find_wait_codes(ch2_blocks)
    wait_codes1 = [w[1] for w in waits1]
    wait_codes2 = [w[1] for w in waits2]
    wait_idx1 = [w[0] for w in waits1]
    wait_idx2 = [w[0] for w in waits2]

    waits_matched = wait_codes1 == wait_codes2
    if not waits_matched:
        max_len = max(len(waits1), len(waits2))
        mismatch_reported = False
        for i in range(max_len):
            w1 = waits1[i] if i < len(waits1) else None
            w2 = waits2[i] if i < len(waits2) else None
            if w1 is None:
                findings.append(
                    Finding(
                        rule_id="A2",
                        severity="ERROR",
                        channel="$2",
                        line=w2[2].line_no,
                        code=w2[2].code_text,
                        message=f"Wait-code sequence mismatch at index {i}: $2 has extra {w2[1]} with no partner in $1.",
                    )
                )
                mismatch_reported = True
                break
            elif w2 is None:
                findings.append(
                    Finding(
                        rule_id="A2",
                        severity="ERROR",
                        channel="$1",
                        line=w1[2].line_no,
                        code=w1[2].code_text,
                        message=f"Wait-code sequence mismatch at index {i}: $1 has extra {w1[1]} with no partner in $2.",
                    )
                )
                mismatch_reported = True
                break
            elif w1[1] != w2[1]:
                findings.append(
                    Finding(
                        rule_id="A2",
                        severity="ERROR",
                        channel="BOTH",
                        line=w1[2].line_no,
                        code=f"$1:{w1[1]} vs $2:{w2[1]}",
                        message=(
                            f"Wait-code deadlock/order mismatch at pair #{i+1}: "
                            f"$1 line {w1[2].line_no} has {w1[1]} while $2 line {w2[2].line_no} has {w2[1]}."
                        ),
                    )
                )
                mismatch_reported = True
                break
        if not mismatch_reported:
            findings.append(
                Finding(
                    rule_id="A2",
                    severity="ERROR",
                    channel="BOTH",
                    line=None,
                    code="",
                    message=f"Wait-code sequences do not match: $1={wait_codes1} vs $2={wait_codes2}.",
                )
            )

    # ------------------------------------------------------------------
    # Channel 1 & Channel 2 Modal Tracking + Rules A3, A4, A5, A6
    # ------------------------------------------------------------------
    ch1_state = _audit_channel_1(ch1_blocks, max_main_rpm, findings)
    ch2_state = _audit_channel_2(ch2_blocks, max_sub_rpm, findings)

    # Cross-channel A3 & A4 checks
    _audit_cross_channel_sync(
        ch1_blocks,
        ch2_blocks,
        wait_idx1,
        wait_idx2,
        waits_matched,
        ch1_state,
        ch2_state,
        findings,
    )

    return _build_report(
        findings, ch1_blocks, ch2_blocks, wait_codes1, wait_codes2, subprograms_isolated
    )


def _extract_t_station(blk: ParsedBlock) -> tuple[bool, int | None]:
    """Return (saw_t_token, station_number_or_None_if_T0)."""
    t_toks = blk.get_tokens("T")
    if not t_toks:
        return False, None
    digits = re.sub(r"\D", "", t_toks[-1].raw_val)
    if not digits or digits in {"0", "00", "0000"}:
        return True, None
    if len(digits) == 4:
        return True, int(digits[:2])
    return True, int(digits)


FRONT_CROSS_LIVE_STATIONS = {1, 2, 3, 23, 24, 25, 26}


def _audit_channel_1(
    blocks: list[ParsedBlock],
    max_main_rpm: int,
    findings: list[Finding],
) -> dict[str, Any]:
    modal_motion = 0
    feed_mode = 99       # Power-on default G99 (§7.5.9 Note 3)
    css_mode = 97        # G97 RPM mode default
    c_axis_active = False
    main_spindle_on = False
    live_tool_on = False
    coolant_off_after_m05 = False
    active_t_station: int | None = None

    g84_active = False
    g84_line: int | None = None
    m29_ready = False
    m129_ready = False
    m129_s_ok = False
    m129_q_ok = False
    has_prior_g184_f = False

    # Sync / cutoff tracking
    m56_active = False
    m56_idx: int | None = None
    m57_idx: int | None = None
    m53_between_56_20 = False
    m54_active = False
    m20_idx: int | None = None
    m30_idx: int | None = None
    cutoff_blocks: list[tuple[int, ParsedBlock, float, float | None]] = []
    cutoff_reset_indices: list[int] = []
    m56_m57_windows: list[tuple[int, int]] = []

    current_x = 0.0
    current_z = 0.0
    current_f: float | None = None
    modal_f_raw: str | None = None
    modal_f_has_decimal = False

    for idx, blk in enumerate(blocks):
        g_codes = blk.g_codes()
        m_codes = blk.m_codes()

        saw_t, t_station = _extract_t_station(blk)
        if saw_t:
            if t_station is not None:
                active_t_station = t_station
                has_prior_g184_f = False
                cutoff_reset_indices.append(idx)
            else:
                active_t_station = None
                has_prior_g184_f = False

        # Track M05 / M09 -> M08 coolant rule (A4); M05/M09 wins over M08 on same block
        has_coolant_on = any(m in {8, 13, 14} for m in m_codes)
        has_coolant_off = (5 in m_codes) or (9 in m_codes)
        if has_coolant_off:
            coolant_off_after_m05 = True
        elif has_coolant_on:
            coolant_off_after_m05 = False

        # T + M00/M01 on same block (A6)
        if blk.has_letter("T") and (0 in m_codes or 1 in m_codes):
            findings.append(
                Finding(
                    rule_id="A6",
                    severity="ERROR",
                    channel="$1",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="T code and M00/M01 must not appear on the same block (§7.7).",
                )
            )

        # Feed mode (G98 / G99)
        if 98 in g_codes:
            feed_mode = 98
        if 99 in g_codes:
            feed_mode = 99

        # CSS mode (G96 / G97)
        if 96 in g_codes:
            css_mode = 96
        if 97 in g_codes:
            css_mode = 97

        # Motion mode update
        for g in g_codes:
            if g in MODAL_MOTION_GCODES:
                modal_motion = g
            elif g in {71, 72, 73, 74, 75, 76, 83, 84, 85, 86, 87, 88, 89, 184, 186}:
                modal_motion = g
            elif g == 80:
                if g84_active:
                    g84_active = False
                    g84_line = None
                modal_motion = 0

        # Track modal F
        f_toks = blk.get_tokens("F")
        if f_toks:
            modal_f_raw = f_toks[-1].raw_val
            modal_f_has_decimal = "." in modal_f_raw
            f_val = f_toks[-1].as_float()
            if f_val is not None:
                current_f = f_val
            if feed_mode == 98 and modal_f_has_decimal:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Under G98 (mm/min), F{modal_f_raw} must NOT contain a decimal point (§7.5.9 Note 2).",
                    )
                )

        # Track C-axis mode (M50 / M51)
        if 50 in m_codes:
            c_axis_active = True
            main_spindle_on = False
        if 51 in m_codes:
            c_axis_active = False
            has_prior_g184_f = False

        # Track spindle / live tool state & RPM caps
        s_val = blk.get_float("S")
        if any(m in {3, 4, 13, 14} for m in m_codes):
            if s_val is not None and s_val == 0:
                main_spindle_on = False
            else:
                main_spindle_on = True
            if s_val is not None and s_val > max_main_rpm:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Main spindle S{int(s_val)} exceeds max limit {max_main_rpm} min^-1.",
                    )
                )
        elif 5 in m_codes:
            main_spindle_on = False

        if 23 in m_codes or 24 in m_codes:
            live_tool_on = True
            if s_val is not None and s_val == 0:
                live_tool_on = False
            if s_val is not None and s_val > 8000:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Cross rotary tool S{int(s_val)} exceeds max limit 8000 min^-1 (§2.8.1).",
                    )
                )
        elif 25 in m_codes:
            live_tool_on = False
        elif s_val is not None and live_tool_on and 129 not in m_codes and 29 not in m_codes:
            if s_val == 0:
                live_tool_on = False
            elif s_val > 8000:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Cross rotary tool S{int(s_val)} exceeds max limit 8000 min^-1 (§2.8.1).",
                    )
                )
        elif s_val is not None and 129 not in m_codes and 29 not in m_codes and not any(m in {3, 4, 13, 14, 23, 24} for m in m_codes):
            if s_val == 0 and 50 not in g_codes and 96 not in g_codes:
                main_spindle_on = False
            # Enforce max_main_rpm on G50 S_ and standalone S_ even while G96 is active (skip G96 S_ Vc)
            if (50 in g_codes or 96 not in g_codes) and s_val > max_main_rpm:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Spindle speed S{int(s_val)} exceeds max limit {max_main_rpm} min^-1.",
                    )
                )

        # Rigid tap prep M29 (G84)
        if 29 in m_codes:
            m29_ready = True
            if s_val is not None and s_val > max_main_rpm:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"M29 S{int(s_val)} exceeds max main spindle limit {max_main_rpm} min^-1.",
                    )
                )

        # Cross rigid tap prep M129 (G184)
        if 129 in m_codes:
            m129_ready = True
            q_val = blk.get_float("Q")
            m129_q_ok = q_val in (0.0, -1.0)
            m129_s_ok = s_val is None or s_val <= 2000
            if active_t_station not in FRONT_CROSS_LIVE_STATIONS:
                t_desc = f"T{active_t_station:02d}" if active_t_station is not None else "None"
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=(
                            f"M129 requires an active front cross live-tool station (T01-T03 or T23-T26), "
                            f"not static/unknown station {t_desc} (§7.5.12 / §7.9.3)."
                        ),
                    )
                )
            if not m129_q_ok:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="M129 requires Q0 (CW) or Q-1 (CCW) (§7.5.12).",
                    )
                )
            elif active_t_station in {1, 3} and q_val != 0.0:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"T{active_t_station:02d} requires M129 Q0 (not Q{int(q_val) if q_val is not None else '?'}) (§7.5.12 / §7.9.3(2)).",
                    )
                )
            elif active_t_station == 2 and q_val != -1.0:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"T02 requires M129 Q-1 (not Q{int(q_val) if q_val is not None else '?'}) (§7.5.12 / §7.9.3(2)).",
                    )
                )
            if s_val is not None and s_val > 2000:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"M129 S{int(s_val)} exceeds cross rigid tapping max 2000 min^-1 (§7.5.12).",
                    )
                )

        # G84 check (A5)
        if 84 in g_codes:
            if not m29_ready:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G84 rigid tapping must be preceded by M29 (§7.9.2(2)).",
                    )
                )
            if feed_mode != 99:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G84 rigid tapping requires G99 (mm/rev) mode.",
                    )
                )
            g84_active = True
            g84_line = blk.line_no
            m29_ready = False
        elif g84_active and any(g in {0, 1, 2, 3, 28, 300} for g in g_codes):
            findings.append(
                Finding(
                    rule_id="A5",
                    severity="ERROR",
                    channel="$1",
                    line=g84_line or blk.line_no,
                    code=blk.code_text,
                    message="G84 rigid tapping cycle must be cancelled by G80 before subsequent motion.",
                )
            )
            g84_active = False

        # G184 / G186 check (A5)
        if 186 in g_codes:
            findings.append(
                Finding(
                    rule_id="A5",
                    severity="ERROR",
                    channel="$1",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="G186 is back-cross rigid tapping ($2 only); use G184 in $1 (§7.5.12 / §7.5.14).",
                )
            )
        if 184 in g_codes:
            if active_t_station not in FRONT_CROSS_LIVE_STATIONS:
                t_desc = f"T{active_t_station:02d}" if active_t_station is not None else "None"
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=(
                            f"G184 requires an active front cross live-tool station (T01-T03 or T23-T26), "
                            f"not {t_desc} (§7.5.12)."
                        ),
                    )
                )
            if not m129_ready:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G184 requires preceding M129 S.. Q0/Q-1 (§7.5.12).",
                    )
                )
            if feed_mode != 99:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G184 must be commanded in G99 (mm/rev) mode (§7.5.12 Note 4).",
                    )
                )
            is_repeat_g184 = (len(blk.tokens) == 1 and has_prior_g184_f)
            if not blk.has_letter("F") and not is_repeat_g184:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G184 requires F (thread pitch with decimal point) (§7.5.12).",
                    )
                )
            elif blk.has_letter("F"):
                has_prior_g184_f = True
            for req_letter in ("Q", "F"):
                for tok in blk.get_tokens(req_letter):
                    if "." not in tok.raw_val:
                        findings.append(
                            Finding(
                                rule_id="A5",
                                severity="ERROR",
                                channel="$1",
                                line=blk.line_no,
                                code=blk.code_text,
                                message=f"G184 {req_letter}{tok.raw_val} must include a decimal point (§7.5.12 Note 2).",
                            )
                        )
            m129_ready = False

        # Threading under G96 check (A5)
        if any(g in THREADING_GCODES for g in g_codes) and css_mode == 96:
            findings.append(
                Finding(
                    rule_id="A5",
                    severity="ERROR",
                    channel="$1",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="Threading (G92/G76/G32) is forbidden while G96 constant surface speed is active; switch to G97 (§7.5.8).",
                )
            )

        # Cutting block checks (A4 coolant after M05, A5 G99 stopped spindle, A6 inherited G98 decimal F)
        is_cut = _is_cutting_block(blk, modal_motion)
        if is_cut:
            is_rigid_tap = (84 in g_codes) or (184 in g_codes) or g84_active
            if feed_mode == 98 and not f_toks and modal_f_has_decimal and not is_rigid_tap and (4 not in g_codes):
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Cutting block under G98 (mm/min) inherits decimal F{modal_f_raw} from prior G99 mode (§7.5.9 Note 2).",
                    )
                )
            if coolant_off_after_m05:
                findings.append(
                    Finding(
                        rule_id="A4",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="Cutting block executed after M05/M09 without restoring coolant (M08 / /M08 / M13 / M14) (§7.4(1) Note 4).",
                    )
                )
                coolant_off_after_m05 = False  # report once per M05/M09 gap

            # G99 with stopped spindle / live tool (excluding rigid tapping G84/G184)
            if feed_mode == 99 and not is_rigid_tap:
                spindle_ok = (live_tool_on if c_axis_active else main_spindle_on) or m56_active
                if not spindle_ok:
                    findings.append(
                        Finding(
                            rule_id="A5",
                            severity="ERROR",
                            channel="$1",
                            line=blk.line_no,
                            code=blk.code_text,
                            message="G99 (mm/rev) cutting block commanded while spindle/live tool is stopped (§7.5.9 Note 1).",
                        )
                    )

        # Track X/Z position (excluding G300/G310/G150/G28/G50)
        if not any(g in {28, 50, 150, 300, 310} for g in g_codes):
            x_pos = blk.get_float("X")
            if x_pos is not None:
                current_x = x_pos
                if modal_motion == 0 and x_pos > 2.0:
                    cutoff_reset_indices.append(idx)
            u_pos = blk.get_float("U")
            if u_pos is not None:
                current_x += u_pos
            z_val = blk.get_float("Z")
            if z_val is not None:
                current_z = z_val
            w_val = blk.get_float("W")
            if w_val is not None:
                current_z += w_val
        elif 300 in g_codes:
            x_pos = blk.get_float("X")
            if x_pos is not None:
                current_x = x_pos

        # Sync chain state tracking (A3 & A4)
        if 56 in m_codes:
            m56_active = True
            m56_idx = idx
            m53_between_56_20 = False
        if 53 in m_codes and m56_active:
            m53_between_56_20 = True
        if 54 in m_codes:
            if not m56_active:
                findings.append(
                    Finding(
                        rule_id="A3",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="M54 (phase sync ON) must be nested inside M56..M57.",
                    )
                )
            m54_active = True
        if 55 in m_codes:
            m54_active = False

        if 11 in m_codes and m56_active:
            findings.append(
                Finding(
                    rule_id="A4",
                    severity="ERROR",
                    channel="$1",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="M11 (main collet open) is forbidden inside active M56..M57 sync window.",
                )
            )
        if 21 in m_codes and m56_active:
            findings.append(
                Finding(
                    rule_id="A4",
                    severity="ERROR",
                    channel="$1",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="M21 (sub collet open) is forbidden inside active M56..M57 sync window.",
                )
            )

        if 20 in m_codes:
            m20_idx = idx
            if not m56_active:
                findings.append(
                    Finding(
                        rule_id="A3",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="M20 (sub collet close) must follow M56 (spindle rotation sync ON).",
                    )
                )
            elif not m53_between_56_20:
                findings.append(
                    Finding(
                        rule_id="A3",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="Missing M53 (main/sub speed arrival confirm) between M56 and M20.",
                    )
                )

        # Cutoff feed blocks detection: G01 cutting X/U move at Z > 2.0 or inside M56..M57 / after M20, not C-axis
        if (
            is_cut
            and modal_motion == 1
            and not c_axis_active
            and not live_tool_on
            and (blk.has_letter("X") or blk.has_letter("U"))
            and (m56_active or (m20_idx is not None and m57_idx is None) or current_z > 2.0)
        ):
            x_val = current_x
            cutoff_blocks.append((idx, blk, x_val, current_f))
            if x_val <= 0.0:
                if not m56_active and m56_idx is None:
                    findings.append(
                        Finding(
                            rule_id="A3",
                            severity="ERROR",
                            channel="$1",
                            line=blk.line_no,
                            code=blk.code_text,
                            message="Cutoff feed to X <= 0 executed without preceding M56 spindle sync.",
                        )
                    )
                elif m56_active and not m53_between_56_20 and m20_idx is None:
                    findings.append(
                        Finding(
                            rule_id="A3",
                            severity="ERROR",
                            channel="$1",
                            line=blk.line_no,
                            code=blk.code_text,
                            message="Missing M53 speed arrival confirmation between M56 and cutoff.",
                        )
                    )

        if 57 in m_codes:
            if m54_active:
                findings.append(
                    Finding(
                        rule_id="A3",
                        severity="ERROR",
                        channel="$1",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="M54 (phase sync ON) must be closed by M55 before M57.",
                    )
                )
            if m56_idx is not None:
                m56_m57_windows.append((m56_idx, idx))
            m56_active = False
            m57_idx = idx

        if 30 in m_codes:
            m30_idx = idx

    # End-of-program checks for $1
    if g84_active:
        findings.append(
            Finding(
                rule_id="A5",
                severity="ERROR",
                channel="$1",
                line=g84_line,
                code="G84",
                message="G84 rigid tapping was not cancelled by G80 before M30.",
            )
        )
    if m54_active:
        findings.append(
            Finding(
                rule_id="A3",
                severity="ERROR",
                channel="$1",
                line=blocks[-1].line_no,
                code="M54",
                message="M54 phase sync was not closed by M55 before M30.",
            )
        )
    if m56_active:
        findings.append(
            Finding(
                rule_id="A3",
                severity="ERROR",
                channel="$1",
                line=blocks[m56_idx].line_no if m56_idx is not None else None,
                code="M56",
                message="M56 spindle sync was not closed by M57 before M30.",
            )
        )
    if m57_idx is not None and m30_idx is not None and m57_idx > m30_idx:
        findings.append(
            Finding(
                rule_id="A3",
                severity="ERROR",
                channel="$1",
                line=blocks[m57_idx].line_no,
                code=blocks[m57_idx].code_text,
                message="M57 must close M56 before M30.",
            )
        )

    # Check cutoff center feed step-down (A6) for blocks crossing below X < 2.0 down to X <= 0
    cutoff_x0_idx: int | None = None
    x0_candidates = [item for item in cutoff_blocks if item[2] <= 0.0]
    if x0_candidates:
        cutoff_x0_idx = x0_candidates[-1][0]
        # Scope strictly to the active cutoff pass: after the most recent of
        # M56, M20, or the last outer approach / tool change before cutoff_x0_idx
        start_boundaries = [r for r in cutoff_reset_indices if r < cutoff_x0_idx]
        if m56_idx is not None and m56_idx < cutoff_x0_idx:
            start_boundaries.append(m56_idx)
        if m20_idx is not None and m20_idx < cutoff_x0_idx:
            start_boundaries.append(m20_idx)
        pass_start = max(start_boundaries) if start_boundaries else 0
        pass_items = [
            item
            for item in cutoff_blocks
            if pass_start <= item[0] <= cutoff_x0_idx
        ]
        if not pass_items:
            pass_items = [x0_candidates[-1]]

        last_outer_feed: float | None = None
        for _, blk_c, x_c, f_c in pass_items:
            if x_c >= 2.0:
                # Treat X >= 2.0 strokes with cutting feed <= 0.12 mm/r as outer cutoff feed
                # (ignores fast pre-positioning G01 X16.0 F0.20 if a true outer cutoff feed follows)
                if f_c is not None and f_c <= 0.12:
                    last_outer_feed = f_c
            else:
                # Any cutting stroke crossing below X < 2.0 must drop feed
                if f_c is not None and f_c > 0.015 and (last_outer_feed is None or f_c > 0.6 * last_outer_feed + 1e-9):
                    outer_str = f"{last_outer_feed}" if last_outer_feed is not None else "N/A"
                    findings.append(
                        Finding(
                            rule_id="A6",
                            severity="ERROR",
                            channel="$1",
                            line=blk_c.line_no,
                            code=blk_c.code_text,
                            message=(
                                f"Cutoff crossing X < 2.0 to X{x_c} uses feed F{f_c} (> 0.015 mm/r and "
                                f"> 0.6x outer feed {outer_str}); step down center feed (§7.10.4(3))."
                            ),
                        )
                    )
                    break

    return {
        "m56_idx": m56_idx,
        "m57_idx": m57_idx,
        "m20_idx": m20_idx,
        "cutoff_x0_idx": cutoff_x0_idx,
        "m56_m57_windows": m56_m57_windows,
    }


def _audit_channel_2(
    blocks: list[ParsedBlock],
    max_sub_rpm: int,
    findings: list[Finding],
) -> dict[str, Any]:
    modal_motion = 0
    feed_mode = 99
    c_axis_active = False
    sub_spindle_on = False
    live_tool_on = False

    g84_active = False
    g84_line: int | None = None
    m29_ready = False
    m129_ready = False
    has_prior_g186_f = False

    m21_indices: list[int] = []
    retract_events: list[tuple[int, ParsedBlock]] = []
    current_z: float = 0.0
    modal_f_raw: str | None = None
    modal_f_has_decimal = False

    for idx, blk in enumerate(blocks):
        g_codes = blk.g_codes()
        m_codes = blk.m_codes()

        saw_t, t_station = _extract_t_station(blk)
        if saw_t:
            has_prior_g186_f = False

        if blk.has_letter("T") and (0 in m_codes or 1 in m_codes):
            findings.append(
                Finding(
                    rule_id="A6",
                    severity="ERROR",
                    channel="$2",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="T code and M00/M01 must not appear on the same block (§7.7).",
                )
            )

        if 96 in g_codes:
            findings.append(
                Finding(
                    rule_id="A5",
                    severity="ERROR",
                    channel="$2",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="G96 constant surface speed is NOT permitted in $2 (§7.5.8 Note 1).",
                )
            )

        if 98 in g_codes:
            feed_mode = 98
        if 99 in g_codes:
            feed_mode = 99

        for g in g_codes:
            if g in MODAL_MOTION_GCODES:
                modal_motion = g
            elif g in {71, 72, 73, 74, 75, 76, 83, 84, 85, 86, 87, 88, 89, 184, 186}:
                modal_motion = g
            elif g == 80:
                if g84_active:
                    g84_active = False
                    g84_line = None
                modal_motion = 0

        f_toks = blk.get_tokens("F")
        if f_toks:
            modal_f_raw = f_toks[-1].raw_val
            modal_f_has_decimal = "." in modal_f_raw
            if feed_mode == 98 and modal_f_has_decimal:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Under G98 (mm/min), F{modal_f_raw} must NOT contain a decimal point (§7.5.9 Note 2).",
                    )
                )

        if 50 in m_codes:
            c_axis_active = True
            sub_spindle_on = False
        if 51 in m_codes:
            c_axis_active = False
            has_prior_g186_f = False

        s_val = blk.get_float("S")
        if 103 in m_codes or 104 in m_codes:
            if s_val is not None and s_val == 0:
                sub_spindle_on = False
            else:
                sub_spindle_on = True
            if s_val is not None and s_val > max_sub_rpm:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Sub spindle S{int(s_val)} exceeds max limit {max_sub_rpm} min^-1.",
                    )
                )
        elif 105 in m_codes:
            sub_spindle_on = False

        if 23 in m_codes or 24 in m_codes:
            live_tool_on = True
            if s_val is not None and s_val == 0:
                live_tool_on = False
            if s_val is not None and s_val > 8000:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Back live tool S{int(s_val)} exceeds max limit 8000 min^-1.",
                    )
                )
        elif 25 in m_codes:
            live_tool_on = False
        elif s_val is not None and live_tool_on and 129 not in m_codes and 29 not in m_codes:
            if s_val == 0:
                live_tool_on = False
            elif s_val > 8000:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Back live tool S{int(s_val)} exceeds max limit 8000 min^-1.",
                    )
                )
        elif s_val is not None and 129 not in m_codes and 29 not in m_codes and 103 not in m_codes and 104 not in m_codes and 23 not in m_codes and 24 not in m_codes:
            if s_val == 0 and 50 not in g_codes and 96 not in g_codes:
                sub_spindle_on = False
            if (50 in g_codes or 96 not in g_codes) and s_val > max_sub_rpm:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Sub spindle S{int(s_val)} exceeds max limit {max_sub_rpm} min^-1.",
                    )
                )

        if 29 in m_codes:
            m29_ready = True
            if s_val is not None and s_val > max_sub_rpm:
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"M29 S{int(s_val)} exceeds max sub spindle limit {max_sub_rpm} min^-1.",
                    )
                )

        if 129 in m_codes:
            m129_ready = True
            q_val = blk.get_float("Q")
            if q_val not in (0.0, -1.0):
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="M129 requires Q0 (CW) or Q-1 (CCW) (§7.5.14).",
                    )
                )
            if s_val is not None and s_val > 2000:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"M129 S{int(s_val)} exceeds back rigid tapping max 2000 min^-1 (§7.5.14).",
                    )
                )

        if 84 in g_codes:
            if not m29_ready:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G84 rigid tapping must be preceded by M29 (§7.9.8(2)).",
                    )
                )
            if feed_mode != 99:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G84 rigid tapping requires G99 (mm/rev) mode.",
                    )
                )
            g84_active = True
            g84_line = blk.line_no
            m29_ready = False
        elif g84_active and any(g in {0, 1, 2, 3, 28, 310} for g in g_codes):
            findings.append(
                Finding(
                    rule_id="A5",
                    severity="ERROR",
                    channel="$2",
                    line=g84_line or blk.line_no,
                    code=blk.code_text,
                    message="G84 rigid tapping cycle must be cancelled by G80 before subsequent motion.",
                )
            )
            g84_active = False

        if 184 in g_codes:
            findings.append(
                Finding(
                    rule_id="A5",
                    severity="ERROR",
                    channel="$2",
                    line=blk.line_no,
                    code=blk.code_text,
                    message="G184 is main-spindle cross rigid tapping ($1 only); use G186 in $2 (§7.5.12 / §7.5.14).",
                )
            )
        if 186 in g_codes:
            if not m129_ready:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G186 requires preceding M129 S.. Q0/Q-1 (§7.5.14).",
                    )
                )
            if feed_mode != 99:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G186 must be commanded in G99 (mm/rev) mode (§7.5.14 Note 4).",
                    )
                )
            is_repeat_g186 = (len(blk.tokens) == 1 and has_prior_g186_f)
            if not blk.has_letter("F") and not is_repeat_g186:
                findings.append(
                    Finding(
                        rule_id="A5",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="G186 requires F (thread pitch with decimal point) (§7.5.14).",
                    )
                )
            elif blk.has_letter("F"):
                has_prior_g186_f = True
            for req_letter in ("Q", "F"):
                for tok in blk.get_tokens(req_letter):
                    if "." not in tok.raw_val:
                        findings.append(
                            Finding(
                                rule_id="A5",
                                severity="ERROR",
                                channel="$2",
                                line=blk.line_no,
                                code=blk.code_text,
                                message=f"G186 {req_letter}{tok.raw_val} must include a decimal point (§7.5.14 Note 2).",
                            )
                        )
            m129_ready = False

        is_cut = _is_cutting_block(blk, modal_motion)
        if is_cut:
            is_rigid_tap = (84 in g_codes) or (186 in g_codes) or g84_active
            if feed_mode == 98 and not f_toks and modal_f_has_decimal and not is_rigid_tap and (4 not in g_codes):
                findings.append(
                    Finding(
                        rule_id="A6",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message=f"Cutting block under G98 (mm/min) inherits decimal F{modal_f_raw} from prior G99 mode (§7.5.9 Note 2).",
                    )
                )
            if feed_mode == 99 and not is_rigid_tap:
                spindle_ok = live_tool_on if c_axis_active else sub_spindle_on
                if not spindle_ok:
                    findings.append(
                        Finding(
                            rule_id="A5",
                            severity="ERROR",
                            channel="$2",
                            line=blk.line_no,
                            code=blk.code_text,
                            message="G99 (mm/rev) cutting block commanded while sub spindle/live tool is stopped (§7.5.9 Note 1).",
                        )
                    )

        if 21 in m_codes:
            m21_indices.append(idx)

        z_val = blk.get_float("Z")
        w_val = blk.get_float("W")
        if 310 in g_codes:
            if z_val is not None:
                current_z = z_val
        elif not any(g in {28, 50, 150} for g in g_codes):
            if z_val is not None:
                current_z = z_val
            if w_val is not None:
                current_z += w_val
            if (z_val is not None and z_val >= 200.0) or (w_val is not None and (w_val >= 50.0 or current_z >= 200.0)) or (105 in m_codes):
                retract_events.append((idx, blk))
        elif 105 in m_codes:
            retract_events.append((idx, blk))

    if g84_active:
        findings.append(
            Finding(
                rule_id="A5",
                severity="ERROR",
                channel="$2",
                line=g84_line,
                code="G84",
                message="G84 rigid tapping was not cancelled by G80 before M30.",
            )
        )

    return {
        "m21_indices": m21_indices,
        "retract_events": retract_events,
    }


def _audit_cross_channel_sync(
    ch1_blocks: list[ParsedBlock],
    ch2_blocks: list[ParsedBlock],
    wait_idx1: list[int],
    wait_idx2: list[int],
    waits_matched: bool,
    ch1_state: dict[str, Any],
    ch2_state: dict[str, Any],
    findings: list[Finding],
) -> None:
    if not waits_matched:
        return

    # Check A4: $2 M21 inside $1 M56..M57 window
    for idx_56, idx_57 in ch1_state["m56_m57_windows"]:
        rank_56 = _wait_rank_at(idx_56, wait_idx1)
        rank_57 = _wait_rank_at(idx_57, wait_idx1)
        # Wait-intervals overlapping [M56, M57]:
        # If M56 is after wait k-1 and M57 is before wait m, $2 blocks with wait_rank in [rank_56, rank_57]
        # can execute concurrently with M56..M57!
        # Wait: what if M21 is BEFORE wait rank_56 (i.e. rank_21 < rank_56)? Safe!
        # What if M21 is AFTER wait rank_57 (rank_21 > rank_57)? Safe (after M57 wait)!
        for m21_idx in ch2_state["m21_indices"]:
            rank_21 = _wait_rank_at(m21_idx, wait_idx2)
            if rank_56 <= rank_21 <= rank_57:
                blk = ch2_blocks[m21_idx]
                findings.append(
                    Finding(
                        rule_id="A4",
                        severity="ERROR",
                        channel="$2",
                        line=blk.line_no,
                        code=blk.code_text,
                        message="M21 (sub collet open) executes concurrently inside $1 active M56..M57 pickoff/cutoff window.",
                    )
                )

    # Check A3: $2 post-cutoff retract (Z300.0 / M105) after M20 must occur AFTER
    # a matched wait code following $1 cutoff (X <= 0) and M57.
    m20_idx = ch1_state["m20_idx"]
    m57_idx = ch1_state["m57_idx"]
    cutoff_idx = ch1_state["cutoff_x0_idx"]

    if m20_idx is not None:
        rank_m20 = _wait_rank_at(m20_idx, wait_idx1)
        cutoff_done_idx = max(
            x for x in (cutoff_idx, m57_idx, m20_idx) if x is not None
        )
        # First wait code index in $1 strictly after cutoff_done_idx
        post_cutoff_wait_rank: int | None = None
        for wi_pos, w_blk_idx in enumerate(wait_idx1):
            if w_blk_idx > cutoff_done_idx:
                post_cutoff_wait_rank = wi_pos + 1  # rank AFTER this wait code
                break

        for r_idx, r_blk in ch2_state["retract_events"]:
            rank_r = _wait_rank_at(r_idx, wait_idx2)
            # Only check retracts that occur at/after the pickoff window (rank >= rank_m20)
            if rank_r >= rank_m20:
                if post_cutoff_wait_rank is None or rank_r < post_cutoff_wait_rank:
                    findings.append(
                        Finding(
                            rule_id="A3",
                            severity="ERROR",
                            channel="$2",
                            line=r_blk.line_no,
                            code=r_blk.code_text,
                            message=(
                                "$2 post-pickoff retract (Z>=200 / M105) occurs before a matched wait code "
                                "following $1 cutoff (X<=0) and M57 (§7.8 / §7.9.6)."
                            ),
                        )
                    )


def _build_report(
    findings: list[Finding],
    ch1_blocks: list[ParsedBlock],
    ch2_blocks: list[ParsedBlock],
    wait_codes1: list[str],
    wait_codes2: list[str],
    subprograms_isolated: list[str],
) -> dict[str, Any]:
    error_count = sum(1 for f in findings if f.severity == "ERROR")
    warning_count = sum(1 for f in findings if f.severity == "WARNING")
    status = "PASS" if error_count == 0 else "FAIL"
    return {
        "status": status,
        "error_count": error_count,
        "warning_count": warning_count,
        "summary": {
            "ch1_lines": len(ch1_blocks),
            "ch2_lines": len(ch2_blocks),
            "wait_codes_ch1": wait_codes1,
            "wait_codes_ch2": wait_codes2,
            "subprograms_isolated": subprograms_isolated,
        },
        "findings": [f.to_dict() for f in findings],
    }


def _format_human_calc(data: dict[str, Any]) -> str:
    mode = data["mode"]
    lines = [f"[CALC:{mode.upper()}]"]
    for k, v in data.items():
        if k == "mode":
            continue
        lines.append(f"  {k}: {v}")
    return "\n".join(lines)


def _format_human_audit(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"STATUS: {report['status']} (errors={report['error_count']}, warnings={report['warning_count']})",
        f"Channels: $1={s['ch1_lines']} blocks, $2={s['ch2_lines']} blocks",
        f"Wait codes ($1): {s['wait_codes_ch1']}",
        f"Wait codes ($2): {s['wait_codes_ch2']}",
    ]
    if s["subprograms_isolated"]:
        lines.append(f"Isolated subprograms: {s['subprograms_isolated']}")
    if report["findings"]:
        lines.append("Findings:")
        for f in report["findings"]:
            loc = f"{f['channel']} line {f['line']}" if f["line"] is not None else f["channel"]
            lines.append(f"  [{f['severity']}][{f['rule_id']}] {loc}: {f['message']}")
            if f["code"]:
                lines.append(f"      code: {f['code']}")
    else:
        lines.append("Findings: None (all rules A1-A6 satisfied).")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audit_s20a_program.py",
        description="Tsugami S205A/S206A engineering calculator and dual-channel NC program auditor.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # calc
    p_calc = sub.add_parser("calc", help="Deterministic engineering calculators")
    p_calc.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output JSON")
    calc_sub = p_calc.add_subparsers(dest="calc_mode", required=True)

    p_mid = calc_sub.add_parser("mid", help="Compute machining mid-value and wear bias")
    p_mid.add_argument("--max", type=float, required=True, help="Maximum limit dimension (mm)")
    p_mid.add_argument("--min", type=float, required=True, help="Minimum limit dimension (mm)")
    p_mid.add_argument("--feature", choices=["od", "id"], default=None, help="Feature type")
    p_mid.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output JSON")

    p_rpm = calc_sub.add_parser("rpm", help="Compute spindle RPM capped by machine limits and feed rate")
    p_rpm.add_argument("--vc", type=float, required=True, help="Surface speed Vc (m/min)")
    p_rpm.add_argument("--dia", type=float, required=True, help="Workpiece or tool diameter (mm)")
    p_rpm.add_argument("--fn", type=float, default=None, help="Feed per revolution fn (mm/rev)")
    p_rpm.add_argument(
        "--spindle",
        choices=list(SPINDLE_MAX_RPM.keys()),
        default="main",
        help="Spindle / rotary tool type",
    )
    p_rpm.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output JSON")

    p_drill = calc_sub.add_parser("drill", help="Compute drill tip compensation and blind tap depth")
    p_drill.add_argument("--dia", type=float, required=True, help="Drill diameter (mm)")
    p_drill.add_argument("--angle", type=int, choices=[118, 140], default=118, help="Drill point angle")
    p_drill.add_argument("--eff-depth", type=float, default=None, help="Effective thread/bore straight depth (mm)")
    p_drill.add_argument("--pitch", type=float, default=None, help="Thread pitch for blind tap clearance (mm)")
    p_drill.add_argument("--blind", action="store_true", help="Blind tapped hole mode (+4P..6P clearance)")
    p_drill.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output JSON")

    p_thread = calc_sub.add_parser("thread", help="Compute 60-degree thread dimensions and plating comp")
    p_thread.add_argument("--dia", type=float, required=True, help="Nominal thread diameter D (mm)")
    p_thread.add_argument("--pitch", type=float, required=True, help="Thread pitch P (mm)")
    p_thread.add_argument("--plating", type=float, default=0.0, help="Single-side plating thickness t (mm)")
    p_thread.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output JSON")

    # audit
    p_audit = sub.add_parser("audit", help="Audit Tsugami S205A/S206A $1/$2 program (Rules A1-A6)")
    p_audit.add_argument("--program", type=Path, default=None, help="Unified NC or Markdown file with $1/$2")
    p_audit.add_argument("--ch1", type=Path, default=None, help="$1 main-spindle NC file")
    p_audit.add_argument("--ch2", type=Path, default=None, help="$2 sub-spindle NC file")
    p_audit.add_argument("--max-main-rpm", type=int, default=10000, help="Main spindle max RPM (default 10000)")
    p_audit.add_argument("--max-sub-rpm", type=int, default=12000, help="Sub spindle max RPM (default 12000)")
    p_audit.add_argument("--json", action="store_true", default=False, help="Output JSON")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    use_json = bool(getattr(args, "json", False))

    if args.command == "calc":
        try:
            if args.calc_mode == "mid":
                data = run_calc_mid(args)
            elif args.calc_mode == "rpm":
                data = run_calc_rpm(args)
            elif args.calc_mode == "drill":
                data = run_calc_drill(args)
            elif args.calc_mode == "thread":
                data = run_calc_thread(args)
            else:
                parser.error(f"Unknown calc mode: {args.calc_mode}")
                return 2
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        if use_json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print(_format_human_calc(data))
        return 0

    if args.command == "audit":
        if args.program is not None and (args.ch1 is not None or args.ch2 is not None):
            print("Error: Specify either --program OR --ch1 and --ch2, not both.", file=sys.stderr)
            return 2
        if args.program is None and (args.ch1 is None or args.ch2 is None):
            print("Error: Must specify --program <file> OR both --ch1 <file> and --ch2 <file>.", file=sys.stderr)
            return 2

        try:
            if args.program is not None:
                if not args.program.is_file():
                    print(f"Error: File not found: {args.program}", file=sys.stderr)
                    return 2
                ch1_lines, ch2_lines = extract_channels_from_program(args.program)
            else:
                if not args.ch1.is_file() or not args.ch2.is_file():
                    print("Error: --ch1 or --ch2 file not found.", file=sys.stderr)
                    return 2
                ch1_lines = extract_single_channel(args.ch1, "$1")
                ch2_lines = extract_single_channel(args.ch2, "$2")
        except OSError as exc:
            print(f"Error reading input file: {exc}", file=sys.stderr)
            return 2

        report = audit_programs(
            ch1_lines,
            ch2_lines,
            max_main_rpm=args.max_main_rpm,
            max_sub_rpm=args.max_sub_rpm,
        )
        if use_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(_format_human_audit(report))
        return 0 if report["error_count"] == 0 else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
