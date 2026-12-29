#!/usr/bin/env python3
"""
Tornos Swiss GT 26 III Dual-Channel (+A / +B, G-Code System C) Calculator & Program Auditor.

Pure Python 3.8+ standard library implementation (zero external dependencies).
Grounded in Tornos Swiss GT 26 III manuals (298841_zh, 298679_zh, 298762_zh - 5/24):
- Enforces G1-G6 rules including the Tsugami System-A contamination firewall.
- Provides deterministic engineering calculations (mid, rpm, drill, thread).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


# Verified GT26 III RPM limits from 技术说明 §3.1.7–3.1.8, §3.1.15–3.1.18 (PDF P119–P128)
SPINDLE_MAX_RPM = {
    "s1": 10000,
    "s4": 10000,
    "gb": 10000,
    "s11": 6000,
    "s21": 6000,
    "s51": 6000,
    "b1": 9000,
}

# Verified GT26 §5.1 (prog:26) macro availability tags
MACROS_STANDARD_X = {
    800, 801, 802, 803, 805,
    900, 904, 910, 911, 912, 913, 915, 917, 918, 919, 924, 930,
    940, 941, 942, 954, 977, 982, 983, 984, 985, 989, 990,
}
MACROS_OPTION_O = {925, 933, 939, 960, 962, 965, 980}
MACROS_TISIS_P = {
    907, 908, 943, 945, 947, 948, 949,
    961, 963, 964, 971, 972, 973, 974, 975, 976, 981,
}

CANNED_CYCLES = {"81", "82", "83", "83.6", "84", "84.2", "85", "87", "87.6", "88", "89"}
RIGID_TAP_CYCLES = {"84", "84.2", "88"}
THREADING_GCODES = {"21", "33", "34", "78", "933"}
CUTTING_GCODES = {
    "1", "2", "3", "20", "21", "24", "33", "34",
    "71", "72", "73", "74", "75", "76", "77", "78",
    "81", "82", "83", "83.6", "84", "84.2", "85", "87", "87.6", "88", "89",
}
TSUGAMI_ORIGIN_GCODES = {"150", "300", "310"}

TOKEN_RE = re.compile(r"/?[A-Za-z](?:[+-]?\d+(?:\.\d*)?|[+-]?\.\d+)")
PROG_O_RE = re.compile(r"^[O:](\d{4})$", re.IGNORECASE)


@dataclass
class Token:
    letter: str
    raw_val: str
    optional: bool = False

    @property
    def raw(self) -> str:
        prefix = "/" if self.optional else ""
        return f"{prefix}{self.letter}{self.raw_val}"

    def as_int(self) -> Optional[int]:
        if "." in self.raw_val:
            return None
        try:
            return int(self.raw_val)
        except ValueError:
            return None

    def as_float(self) -> Optional[float]:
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

    def g_strs(self) -> list[str]:
        out: list[str] = []
        for t in self.tokens:
            if t.letter == "G":
                # Normalize G01 -> "1", G83.6 -> "83.6"
                if "." in t.raw_val:
                    try:
                        val_f = float(t.raw_val)
                        s = f"{val_f:g}"
                        out.append(s)
                    except ValueError:
                        out.append(t.raw_val)
                else:
                    iv = t.as_int()
                    out.append(str(iv) if iv is not None else t.raw_val)
        return out

    def g_ints(self) -> list[int]:
        out: list[int] = []
        for t in self.tokens:
            if t.letter == "G":
                iv = t.as_int()
                if iv is not None:
                    out.append(iv)
        return out

    def m_tokens(self) -> list[Token]:
        return [t for t in self.tokens if t.letter == "M"]

    def m_codes(self) -> list[int]:
        out: list[int] = []
        for t in self.tokens:
            if t.letter == "M":
                iv = t.as_int()
                if iv is not None:
                    out.append(iv)
        return out

    def get_tokens(self, letter: str) -> list[Token]:
        return [t for t in self.tokens if t.letter == letter]

    def get_float(self, letter: str) -> Optional[float]:
        toks = self.get_tokens(letter)
        return toks[-1].as_float() if toks else None

    def has_letter(self, letter: str) -> bool:
        return any(t.letter == letter for t in self.tokens)


@dataclass
class Finding:
    rule_id: str
    severity: str  # "ERROR" | "WARNING"
    channel: str   # "+A(CH1)" | "+B(CH2)" | "BOTH"
    line: Optional[int]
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


def strip_comments(line: str) -> str:
    """Strip FANUC/Tornos parenthesized comments (...), (#...#), and ;/% markers."""
    s = line.strip()
    if not s or s.startswith("%"):
        return ""
    s = re.sub(r"\([^)]*\)", " ", s)
    s = s.split(";")[0].strip()
    return s


def tokenize_block(line_no: int, raw_line: str) -> Optional[ParsedBlock]:
    code = strip_comments(raw_line)
    if not code:
        return None
    # Strip leading N-sequence number unless needed, keep tokens
    tokens: list[Token] = []
    for m in TOKEN_RE.finditer(code):
        tok = m.group(0)
        opt = tok.startswith("/")
        body = tok[1:] if opt else tok
        tokens.append(Token(letter=body[0].upper(), raw_val=body[1:], optional=opt))
    if not tokens:
        return None
    return ParsedBlock(line_no=line_no, raw_line=raw_line.rstrip(), code_text=code, tokens=tokens)


def extract_channels_from_text(text: str, is_markdown: bool) -> dict[str, list[tuple[int, str]]]:
    """
    Split dual-channel GT26 input (+A / Channel 1 vs +B / Channel 2) from plain NC or Markdown.
    """
    lines = text.splitlines()
    ch1: list[tuple[int, str]] = []
    ch2: list[tuple[int, str]] = []
    current_ch: Optional[str] = None
    in_any_fence = False
    parse_fence = False
    ch1_has_code = False

    ch1_hdr_re = re.compile(r"(?:\+A\b|通道\s*1|CH\s*1\b|CHANNEL\s*1\b|\$1\b|主加工通道)", re.I)
    ch2_hdr_re = re.compile(r"(?:\+B\b|通道\s*2|CH\s*2\b|CHANNEL\s*2\b|\$2\b|辅助加工通道|副主轴通道)", re.I)
    fence_re = re.compile(r"^\s*```(.*)$")

    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if is_markdown:
            fm = fence_re.match(stripped)
            if fm:
                if not in_any_fence:
                    in_any_fence = True
                    lang = fm.group(1).strip().lower()
                    parse_fence = lang in ("", "nc", "gcode", "cnc", "txt", "text")
                else:
                    in_any_fence = False
                    parse_fence = False
                continue
            if not (in_any_fence and parse_fence):
                if not in_any_fence and stripped.startswith("#"):
                    if ch2_hdr_re.search(stripped):
                        current_ch = "CH2"
                    elif ch1_hdr_re.search(stripped):
                        current_ch = "CH1"
                continue
        else:
            if stripped.startswith("(") or stripped.startswith("#") or stripped.startswith("//"):
                if ch2_hdr_re.search(stripped) and not ch1_hdr_re.search(stripped):
                    current_ch = "CH2"
                    continue
                if ch1_hdr_re.search(stripped) and not ch2_hdr_re.search(stripped):
                    current_ch = "CH1"
                    continue
            if re.match(r"^(?:O|:)\d{4}\b", stripped, re.I):
                if current_ch is None:
                    current_ch = "CH1"
                elif current_ch == "CH1" and ch1_has_code:
                    current_ch = "CH2"

        if current_ch == "CH2":
            ch2.append((idx, raw))
        else:
            ch1.append((idx, raw))
            if strip_comments(raw):
                ch1_has_code = True

    return {"CH1": ch1, "CH2": ch2}


def find_prog_header(blocks: list[ParsedBlock]) -> Optional[str]:
    for b in blocks[:5]:
        for tok in b.tokens:
            if tok.letter == "O":
                return f"O{tok.raw_val}"
        m = re.match(r"^[:O](\d{4})\b", b.code_text.strip(), re.I)
        if m:
            return f"O{m.group(1)}"
    return None


def audit_channel(
    ch_label: str,
    raw_lines: list[tuple[int, str]],
    has_b_axis: bool,
    non_gb: bool,
    findings: list[Finding],
) -> dict[str, Any]:
    blocks: list[ParsedBlock] = []
    for lno, raw in raw_lines:
        blk = tokenize_block(lno, raw)
        if blk:
            blocks.append(blk)

    wait_codes: list[tuple[int, int, str]] = []  # (line_no, wait_num, raw_str)
    tsugami_wait_candidates: list[tuple[int, int, str]] = []  # M500..M599 or M600..M617

    # Modal states
    feed_mode = "G95"  # System C power-on default: synchronous mm/rev
    speed_mode = "G97"
    active_plane = "G18"
    comp_mode: Optional[str] = None
    active_cycle: Optional[str] = None
    coolant_on = False
    has_hp_pump = False
    rigid_tap_armed = False
    last_spindle_target = "s1" if ch_label == "+A(CH1)" else "s4"
    saw_g800 = False
    saw_g803 = None
    saw_g800_h = False
    saw_g900 = False

    prog_id = find_prog_header(blocks)
    if prog_id:
        m = re.search(r"(\d+)$", prog_id)
        if m:
            num = int(m.group(1))
            if not (1000 <= num <= 8999):
                findings.append(
                    Finding(
                        "G1",
                        "WARNING",
                        ch_label,
                        blocks[0].line_no if blocks else None,
                        prog_id,
                        f"编程 §7.1 建议主程序号使用 O1000–O8999（当前为 {prog_id}）。",
                    )
                )
    elif blocks:
        findings.append(
            Finding(
                "G1",
                "WARNING",
                ch_label,
                blocks[0].line_no,
                blocks[0].code_text,
                "未检测到 O1000–O8999 程序号头。",
            )
        )

    for blk in blocks:
        g_strs = blk.g_strs()
        g_ints = blk.g_ints()
        m_codes = blk.m_codes()

        # Track initialization macros
        if 800 in g_ints:
            saw_g800 = True
            if blk.has_letter("H"):
                saw_g800_h = True
        if 803 in g_ints:
            saw_g803 = blk.get_float("A")
        if 900 in g_ints:
            saw_g900 = True
        if 908 in g_ints:
            coolant_on = True

        # Rule G2: Tsugami System-A contamination firewall
        for gs in g_strs:
            if gs in TSUGAMI_ORIGIN_GCODES:
                findings.append(
                    Finding(
                        "G2",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"检测到津上指令 G{gs}！Tornos GT26 III 不支持 G300/G310/G150，请使用 G800–G803/G900/G915 体系。",
                    )
                )

        # G98/G99 on non-canned-cycle block -> System-A feed mode leakage
        if ("98" in g_strs or "99" in g_strs) and not any(g in CANNED_CYCLES for g in g_strs):
            # Ignore M99 P1 (M code, not G99) and ignore if only G80/canned cycle setup?
            # In GT26 System C, feed mode is G94 (mm/min) / G95 (mm/rev); G98/G99 are ONLY for canned cycles!
            used = "G98" if "98" in g_strs else "G99"
            findings.append(
                Finding(
                    "G2",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"检测到系统 A 进给指令 {used}！GT26 G代码系统 C 中每分/每转进给请使用 G94 / G95（G98/G99 仅用于 G81–G89 固定循环返回平面）。",
                )
            )

        # G92 with X/Z/F -> Tsugami threading cycle leakage (valid GT26 G92 S_ is RPM clamp!)
        if "92" in g_strs and (blk.has_letter("F") or (blk.has_letter("X") and blk.has_letter("Z"))):
            findings.append(
                Finding(
                    "G2",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    "检测到系统 A 螺纹循环用法 G92 X/Z/F！GT26 系统 C 中 G92 仅用于主轴最高限速（G92 S_），螺纹请使用 G78 / G21 / G33 / G34。",
                )
            )

        # Check Tsugami sub-spindle axes X2/Y2/Z2/C2 (without false-positiving Z2.0 / X2.0 / G0 Z2)
        if re.search(r"\b[XYZC]2(?=\s*=|\s+[+-]?\d)", blk.code_text, re.I):
            findings.append(
                Finding(
                    "G2",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    "检测到 X2/Y2/Z2/C2 轴字！GT26 副主轴轴号为 X4/Y4/Z4/C4（非 X2/Y2/Z2/C2）。",
                )
            )

        # Coolant & HP pump tracking
        if 8 in m_codes:
            coolant_on = True
        if 9 in m_codes:
            coolant_on = False
        if 45 in m_codes or 47 in m_codes:
            has_hp_pump = True
            coolant_on = True
        if 46 in m_codes or 48 in m_codes:
            has_hp_pump = False

        # Collect M9000-M9999 wait codes & detect Tsugami M500-M599 / M600-M617 wait leakage
        for mc in m_codes:
            if 9000 <= mc <= 9999:
                wait_codes.append((blk.line_no, mc, f"M{mc}"))
            elif 500 <= mc <= 599:
                findings.append(
                    Finding(
                        "G2",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"检测到 M{mc}（津上等待码范围 M500–M599）！GT26 双通道等待码为 M9000–M9xxx。",
                    )
                )
            elif 600 <= mc <= 617:
                tsugami_wait_candidates.append((blk.line_no, mc, f"M{mc}"))

        # Track spindle/live-tool selection and RPM limits (Rule G5)
        if any(m in m_codes for m in (103, 104)):
            last_spindle_target = "s1"
        elif any(m in m_codes for m in (403, 404)):
            last_spindle_target = "s4"
        elif any(m in m_codes for m in (1103, 1104)):
            last_spindle_target = "s11"
        elif any(m in m_codes for m in (2103, 2104)):
            last_spindle_target = "s21"
        elif any(m in m_codes for m in (5103, 5104)):
            last_spindle_target = "s51"

        p_val = blk.get_float("P")
        if blk.has_letter("P") and any(m in m_codes for m in (29, 103, 104, 403, 404, 1103, 1104, 2103, 2104, 5103, 5104)):
            if p_val == 1:
                last_spindle_target = "s1"
            elif p_val == 4:
                last_spindle_target = "s4"
            elif p_val == 11:
                last_spindle_target = "s11"
            elif p_val == 21:
                last_spindle_target = "s21"
            elif p_val == 51:
                last_spindle_target = "s51"

        # Update speed mode (G96/G97)
        if "96" in g_strs:
            speed_mode = "G96"
        if "97" in g_strs:
            speed_mode = "G97"
        if "94" in g_strs:
            feed_mode = "G94"
        if "95" in g_strs:
            feed_mode = "G95"

        # Check RPM limit when S is commanded (skip G801/G800/G925 macro arguments!)
        is_macro_block = any(g >= 800 for g in g_ints)
        if blk.has_letter("S") and not is_macro_block:
            s_val = blk.get_float("S")
            # Only check RPM if G97 (or explicit Mx03/Mx04/M29 spindle speed, not G96 surface speed m/min)
            if s_val is not None and (speed_mode == "G97" or "92" in g_strs or 29 in m_codes or any(m in m_codes for m in (103, 104, 403, 404, 1103, 1104, 2103, 2104, 5103, 5104))):
                if not ("96" in g_strs and "92" not in g_strs):
                    cap = SPINDLE_MAX_RPM.get(last_spindle_target, 10000)
                    if s_val > cap:
                        findings.append(
                            Finding(
                                "G5",
                                "ERROR",
                                ch_label,
                                blk.line_no,
                                blk.code_text,
                                f"转速 S{s_val:g} 超出 GT26 {last_spindle_target.upper()} 最高限值 {cap} rpm（技术 §3.1）。",
                            )
                        )

        # Plane tracking (Rule G4)
        for g_pl in ("17", "18", "19"):
            if g_pl in g_strs:
                active_plane = f"G{g_pl}"

        # Nose-R compensation tracking (Rule G4)
        if "41" in g_strs:
            comp_mode = "G41"
        elif "42" in g_strs:
            comp_mode = "G42"
        if "40" in g_strs:
            comp_mode = None

        # Tool change / wait code hygiene for comp & canned cycles
        has_tool_change = blk.has_letter("T") and not is_macro_block and not any(g in CANNED_CYCLES for g in g_strs)
        has_wait = any(9000 <= mc <= 9999 for mc in m_codes)
        if (has_tool_change or has_wait) and comp_mode is not None:
            findings.append(
                Finding(
                    "G4",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"换刀或通道等待前未取消刀尖半径补偿 {comp_mode}（缺少 G40）。",
                )
            )

        # Rigid tapping arming (M29 / M129 / M429 / M1129)
        if any(m in m_codes for m in (29, 129, 429, 1129)):
            rigid_tap_armed = True

        # Canned cycles (G80 cancellation & M29 rigid tap check)
        cyc_here = [g for g in g_strs if g in CANNED_CYCLES]
        if cyc_here:
            active_cycle = f"G{cyc_here[-1]}"
            if cyc_here[-1] in RIGID_TAP_CYCLES and not rigid_tap_armed:
                findings.append(
                    Finding(
                        "G5",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"刚性攻丝 {active_cycle} 前缺少 M29（编程 §6.4 要求先停主轴并执行 M29 S_ P_）。",
                    )
                )
        elif active_cycle is not None:
            if "80" in g_strs:
                active_cycle = None
                rigid_tap_armed = False
            elif any(g in ("0", "1", "2", "3", "28") for g in g_strs) or has_tool_change or has_wait:
                findings.append(
                    Finding(
                        "G4",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"固定循环 {active_cycle} 后未用 G80 取消即执行定位/换刀/同步。",
                    )
                )
                active_cycle = None
                rigid_tap_armed = False

        # Threading must use G97 (not G96)
        thr_here = [g for g in g_strs if g in THREADING_GCODES]
        if thr_here and speed_mode == "G96":
            findings.append(
                Finding(
                    "G5",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"螺纹加工 G{thr_here[0]} 时严禁处于 G96 恒线速模式，必须先执行 G97。",
                )
            )

        # Plane check before turning cycles or G20/G21/G24/G78
        if any(g in ("20", "21", "24", "78") for g in g_strs) and active_plane != "G18":
            findings.append(
                Finding(
                    "G4",
                    "WARNING",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"车削/螺纹指令时当前平面为 {active_plane}，切换 G17/G19 铣削后应恢复 G18。",
                )
            )

        # Dry-cut check (Rule G5)
        if any(g in CUTTING_GCODES for g in g_strs) and not is_macro_block and not coolant_on:
            findings.append(
                Finding(
                    "G5",
                    "WARNING",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    "切削指令执行时冷却液（M08 / /M08 / G908）未激活！GT26 严禁无切削液干切（操作 §2.19.2）。",
                )
            )

        # Rule G6: Tornos Macro availability (x / o / p from prog §5.1 P26)
        for gi in g_ints:
            if gi == 925 and not has_b_axis:
                findings.append(
                    Finding(
                        "G6",
                        "WARNING",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        "使用了 B II 轴选配宏 G925（编程 §5.1 标为 o 选配）；如实机未装 B II 轴将无法运行（可用 --has-b-axis 确认）。",
                    )
                )
            elif gi in MACROS_OPTION_O and gi != 925:
                findings.append(
                    Finding(
                        "G6",
                        "WARNING",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"G{gi} 在编程 §5.1（PDF P26）中标为选配（o），上机前须在 T-MI ADV 选项管理核实。",
                    )
                )
            elif gi in MACROS_TISIS_P:
                findings.append(
                    Finding(
                        "G6",
                        "WARNING",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"G{gi} 在编程 §5.1（PDF P26）中标为仅 TISIS postpro 可用（p），请核实实机 NC 是否已授权该宏。",
                    )
                )

    # End-of-channel hygiene checks
    if comp_mode is not None:
        findings.append(
            Finding("G4", "ERROR", ch_label, blocks[-1].line_no if blocks else None, comp_mode, f"通道结束时仍未取消刀尖补偿 {comp_mode}（缺少 G40）。")
        )
    if active_cycle is not None:
        findings.append(
            Finding("G4", "ERROR", ch_label, blocks[-1].line_no if blocks else None, active_cycle, f"通道结束时固定循环 {active_cycle} 仍未用 G80 取消。")
        )
    if active_plane != "G18":
        findings.append(
            Finding("G4", "WARNING", ch_label, blocks[-1].line_no if blocks else None, active_plane, f"通道结束时平面仍为 {active_plane}，建议恢复 G18。")
        )

    if non_gb and ch_label == "+A(CH1)":
        if saw_g803 == 2.0:
            findings.append(
                Finding("G1", "ERROR", ch_label, None, "G803 A2", "指定了 --non-gb 无导套模式，但程序中 G803 A2 为动力导套（无导套应为 A3 / A3.1）。")
            )
        if saw_g800 and not saw_g800_h:
            findings.append(
                Finding("G1", "WARNING", ch_label, None, "G800", "无导套模式下 G800 需指定 H（主轴夹头长度，编程 §5.2）。")
            )

    return {
        "blocks": len(blocks),
        "prog_id": prog_id,
        "wait_codes": wait_codes,
        "tsugami_m600": tsugami_wait_candidates,
        "has_hp_pump": has_hp_pump,
        "saw_g800": saw_g800,
        "saw_g900": saw_g900,
    }


def audit_program_text(
    text: str,
    is_markdown: bool = False,
    has_b_axis: bool = False,
    non_gb: bool = False,
) -> dict[str, Any]:
    channels = extract_channels_from_text(text, is_markdown=is_markdown)
    findings: list[Finding] = []

    res1 = audit_channel("+A(CH1)", channels["CH1"], has_b_axis, non_gb, findings)
    res2 = audit_channel("+B(CH2)", channels["CH2"], has_b_axis, non_gb, findings)

    # Check initialization framework if full dual-channel program
    if res1["blocks"] > 0 and res2["blocks"] > 0:
        if not res1["saw_g800"] or not res1["saw_g900"] or not res2["saw_g900"]:
            findings.append(
                Finding(
                    "G1",
                    "WARNING",
                    "BOTH",
                    None,
                    "G800/G900",
                    "完整双通道生产程序通常包含 G800–G803 变量块与双通道 G900 初始化（编程 §4.1, §6.8.3）。",
                )
            )

    # Check M600-M617 used as fake Tsugami wait codes across both channels
    c1_m6 = [x[1] for x in res1["tsugami_m600"]]
    c2_m6 = [x[1] for x in res2["tsugami_m600"]]
    if c1_m6 and c1_m6 == c2_m6 and not (res1["has_hp_pump"] or res2["has_hp_pump"]):
        findings.append(
            Finding(
                "G2",
                "ERROR",
                "BOTH",
                res1["tsugami_m600"][0][0],
                f"M{c1_m6[0]}",
                f"双通道以相同顺序出现 {['M'+str(x) for x in c1_m6]} 且未开启 M45/M47 高压泵！在 GT26 上 M600–M617 是高压冷却阀，等待码必须使用 M9000–M9xxx。",
            )
        )

    # Rule G3: Dual-channel M9000-M9999 wait code pairing
    w1 = [x[1] for x in res1["wait_codes"]]
    w2 = [x[1] for x in res2["wait_codes"]]
    if (w1 or w2) and w1 != w2:
        findings.append(
            Finding(
                "G3",
                "ERROR",
                "BOTH",
                None,
                f"CH1={len(w1)} vs CH2={len(w2)}",
                f"双通道 M9xxx 等待码序列不匹配！+A={[f'M{x}' for x in w1]}，+B={[f'M{x}' for x in w2]}。",
            )
        )

    errors = [f for f in findings if f.severity == "ERROR"]
    warnings = [f for f in findings if f.severity == "WARNING"]
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": len(errors),
        "warnings": len(warnings),
        "ch1": {"blocks": res1["blocks"], "prog_id": res1["prog_id"], "waits": [x[2] for x in res1["wait_codes"]]},
        "ch2": {"blocks": res2["blocks"], "prog_id": res2["prog_id"], "waits": [x[2] for x in res2["wait_codes"]]},
        "findings": [f.to_dict() for f in findings],
    }


def cmd_calc_mid(args: argparse.Namespace) -> dict[str, Any]:
    max_d = args.nom + args.upper
    min_d = args.nom + args.lower
    mid = (max_d + min_d) / 2.0
    band = max_d - min_d
    if args.feature == "od":
        bias_note = "外圆刀尖磨损变短 -> 工件外径变大；首件瞄中值或 -0.002~0.005 mm；Wear 直径模式输入负值往中心深切。"
        target_rec = round(mid - min(0.003, band * 0.15), 4)
    elif args.feature == "id":
        bias_note = "内孔镗刀磨损变短 -> 孔径变小；首件瞄中值或 +0.002~0.005 mm；Wear 直径模式输入正值向外扩孔。"
        target_rec = round(mid + min(0.003, band * 0.15), 4)
    else:
        bias_note = "长度尺寸瞄准中值；若由 +B 修面控制，调修面刀 Z Wear（注意 -Z 进给方向）。"
        target_rec = round(mid, 4)
    return {
        "feature": args.feature,
        "nominal": args.nom,
        "max": round(max_d, 4),
        "min": round(min_d, 4),
        "bandwidth": round(band, 4),
        "mid_value": round(mid, 4),
        "recommended_first_article_target": target_rec,
        "wear_note": bias_note,
    }


def cmd_calc_rpm(args: argparse.Namespace) -> dict[str, Any]:
    raw_rpm = (1000.0 * args.vc) / (math.pi * args.dia)
    cap = SPINDLE_MAX_RPM[args.spindle]
    capped_rpm = min(int(round(raw_rpm)), cap)
    res: dict[str, Any] = {
        "spindle": args.spindle.upper(),
        "vc_m_min": args.vc,
        "diameter_mm": args.dia,
        "theoretical_rpm": round(raw_rpm, 1),
        "gt26_max_rpm": cap,
        "recommended_rpm": capped_rpm,
        "was_capped": raw_rpm > cap,
    }
    if args.fn is not None:
        res["fn_mm_rev"] = args.fn
        res["vf_mm_min_g94"] = round(capped_rpm * args.fn, 2)
    return res


def cmd_calc_drill(args: argparse.Namespace) -> dict[str, Any]:
    tip_factor = 0.30 if args.angle == 118 else 0.18
    tip_h = round(tip_factor * args.dia, 3)
    total_z = round(args.depth + tip_h, 3)
    ld_ratio = round(args.depth / args.dia, 2)
    if ld_ratio <= 3.0:
        strategy = "L<=3D：定点后直接钻削或短退屑（GT26 G83 或显式 G01）"
    elif ld_ratio <= 5.0:
        strategy = "3D<L<=5D：啄钻（不锈钢步距 0.3–0.5D 且孔底无停留；铝/碳钢 0.5–1.0D）"
    else:
        strategy = "L>5D：内冷深孔合金钻 + 高压油 + 1.5–2D 引导孔低速进入"
    out: dict[str, Any] = {
        "diameter_mm": args.dia,
        "effective_straight_depth_mm": args.depth,
        "point_angle_deg": args.angle,
        "tip_compensation_mm": tip_h,
        "total_drill_depth_mm": total_z,
        "gt26_program_z": -total_z,
        "L_over_D": ld_ratio,
        "strategy": strategy,
    }
    if args.tap_pitch is not None:
        p = args.tap_pitch
        min_straight = round(args.depth + 2.5 * p + 2.5 * p, 3)
        out["blind_tap_min_straight_mm"] = min_straight
        out["blind_tap_total_drill_mm"] = round(min_straight + tip_h, 3)
        out["blind_tap_program_z"] = -round(min_straight + tip_h, 3)
    return out


def cmd_calc_thread(args: argparse.Namespace) -> dict[str, Any]:
    d = args.dia
    p = args.pitch
    t = args.plating_t or 0.0
    out: dict[str, Any] = {"nominal_dia_mm": d, "pitch_mm": p, "kind": args.kind}
    if args.kind == "ext":
        pre_od = d - 0.1 * p
        minor = d - 1.3 * p
        radial_h = 0.60 * p
        out["pre_turn_od_mm"] = round(pre_od, 4)
        out["minor_dia_mm"] = round(minor, 4)
        out["nominal_thread_height_mm"] = round(0.65 * p, 4)
        out["radial_cut_depth_from_pre_od_mm"] = round(radial_h, 4)
        out["recommended_chamfer_od_min_mm"] = round(minor - 0.2, 3)
        if t > 0:
            out["plating_t_mm"] = t
            out["pre_plate_od_mm"] = round(pre_od - 2 * t, 4)
            out["pre_plate_pitch_dia_offset_mm"] = round(-4 * t, 4)
    elif args.kind == "int_cut":
        tap_drill = d - p
        out["tap_drill_standard_mm"] = round(tap_drill, 4)
        out["tap_drill_stainless_upper_bias_mm"] = round(d - 0.92 * p, 4)
        out["actual_major_mm"] = round(d + 0.1 * p, 4)
        if t > 0:
            out["plating_t_mm"] = t
            out["pre_plate_tap_drill_mm"] = round(tap_drill + 2 * t, 4)
    else:
        tap_drill_lo = d - 0.50 * p
        tap_drill_hi = d - 0.45 * p
        out["forming_tap_drill_range_mm"] = [round(tap_drill_lo, 4), round(tap_drill_hi, 4)]
        out["note"] = "挤压丝锥底孔必须复核丝锥厂家样本并使用高极压纯切削油与方驱刚性夹头！"
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="Audit GT26 dual-channel (+A/+B) NC or Markdown file")
    p_audit.add_argument("--program", required=True, type=Path)
    p_audit.add_argument("--json", action="store_true")
    p_audit.add_argument("--has-b-axis", action="store_true")
    p_audit.add_argument("--non-gb", action="store_true")

    p_calc = sub.add_parser("calc", help="Deterministic engineering calculators")
    calc_sub = p_calc.add_subparsers(dest="calc_cmd", required=True)

    pm = calc_sub.add_parser("mid", help="Mid-value & directional wear bias")
    pm.add_argument("--nom", required=True, type=float)
    pm.add_argument("--upper", required=True, type=float)
    pm.add_argument("--lower", required=True, type=float)
    pm.add_argument("--feature", choices=["od", "id", "len"], default="od")

    pr = calc_sub.add_parser("rpm", help="Spindle/live-tool RPM capped to GT26 limits")
    pr.add_argument("--vc", required=True, type=float)
    pr.add_argument("--dia", required=True, type=float)
    pr.add_argument("--spindle", choices=sorted(SPINDLE_MAX_RPM.keys()), default="s1")
    pr.add_argument("--fn", type=float, default=None)

    pd = calc_sub.add_parser("drill", help="Drill tip compensation and -Z depth")
    pd.add_argument("--dia", required=True, type=float)
    pd.add_argument("--depth", required=True, type=float)
    pd.add_argument("--angle", choices=[118, 140], type=int, default=118)
    pd.add_argument("--tap-pitch", type=float, default=None)

    pt = calc_sub.add_parser("thread", help="60-deg thread & plating pre-compensation")
    pt.add_argument("--dia", required=True, type=float)
    pt.add_argument("--pitch", required=True, type=float)
    pt.add_argument("--kind", choices=["ext", "int_cut", "int_form"], default="ext")
    pt.add_argument("--plating-t", type=float, default=0.0)

    args = parser.parse_args()

    if args.cmd == "calc":
        if args.calc_cmd == "mid":
            out = cmd_calc_mid(args)
        elif args.calc_cmd == "rpm":
            out = cmd_calc_rpm(args)
        elif args.calc_cmd == "drill":
            out = cmd_calc_drill(args)
        else:
            out = cmd_calc_thread(args)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    text = args.program.read_text(encoding="utf-8")
    is_md = args.program.suffix.lower() in (".md", ".markdown")
    res = audit_program_text(text, is_markdown=is_md, has_b_axis=args.has_b_axis, non_gb=args.non_gb)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"STATUS: {res['status']} (errors={res['errors']}, warnings={res['warnings']})")
        print(f"  +A(CH1): blocks={res['ch1']['blocks']}, prog={res['ch1']['prog_id']}, waits={res['ch1']['waits']}")
        print(f"  +B(CH2): blocks={res['ch2']['blocks']}, prog={res['ch2']['prog_id']}, waits={res['ch2']['waits']}")
        for f in res["findings"]:
            loc = f"L{f['line']}" if f["line"] else "-"
            print(f"  [{f['severity']}][{f['rule_id']}][{f['channel']} {loc}] {f['message']} | `{f['code']}`")
    return 0 if res["errors"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
