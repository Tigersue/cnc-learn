#!/usr/bin/env python3
"""
Tornos Swiss XT32 3-Channel (+A / +B / +C, G-Code System C) Calculator & Program Auditor.

Pure Python 3.8+ standard library implementation (zero external dependencies).
Grounded in Tornos Swiss XT32 manuals (299001_zh, 299009_zh - 2/25; 299005_zh - 11/24):
- Enforces X1-X6 rules including the dual Tsugami System-A & GT26 III contamination firewall.
- Supports 3-channel M9000 P123/P12/P13/P23 wait-mask pairing & G920/G921 axis transfer checks.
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


# Verified XT32 RPM limits from 技术说明 §3.1.7–3.1.8, §3.1.18–3.1.20 (PDF P127–128, P135–137)
# & §2.4.6 (PDF P37): S1/S4/GB max 8000 rpm; S11/S12/S21 2:3 kit -> 6000 rpm, 1:2 kit -> 8000 rpm; S41/S51 -> 8000 rpm.
SPINDLE_MAX_RPM_STD = {
    "s1": 8000,
    "s4": 8000,
    "gb": 8000,
    "s11": 6000,
    "s12": 6000,
    "s21": 6000,
    "s41": 8000,
    "s51": 8000,
}

# Verified XT32 §6.1 (prog:34 image) macro availability tags
MACROS_STANDARD_X = {
    800, 801, 802, 803,
    900, 904, 910, 911, 912, 913, 915, 917, 918, 919, 920, 921, 924, 930,
    954, 983, 984, 985, 989, 990,
}
MACROS_OPTION_O = {933, 939, 960, 962, 965, 980}
MACROS_TISIS_P = {
    806, 810, 922, 923,
    961, 963, 964, 966, 971, 972, 973, 974, 975, 976, 977, 978, 981, 982,
}

CANNED_CYCLES = {"81", "82", "83", "83.6", "84", "84.2", "85", "87", "87.6", "88", "89"}
RIGID_TAP_CYCLES = {"84", "84.2", "88"}
THREADING_GCODES = {"21", "33", "34", "78", "933", "978"}
CUTTING_GCODES = {
    "1", "2", "3", "20", "21", "24", "33", "34",
    "71", "72", "73", "74", "75", "76", "77", "78",
    "81", "82", "83", "83.6", "84", "84.2", "85", "87", "87.6", "88", "89",
}
TSUGAMI_ORIGIN_GCODES = {"150", "300", "310"}

# Z2-only axis sync/overlap M-codes (9-axis only: M330/331 Z1->Z2, M336/337 Z4->Z2, M360/361 Z1->Z2, M362/363 Z2->Z4)
Z2_SYNC_MCODES = {330, 331, 336, 337, 360, 361, 362, 363}

TOKEN_RE = re.compile(r"/?[A-Za-z](?:[+-]?\d+(?:\.\d*)?|[+-]?\.\d+)")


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
                if "." in t.raw_val:
                    try:
                        out.append(f"{float(t.raw_val):g}")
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
    channel: str   # "+A(CH1)" | "+B(CH2)" | "+C(CH3)" | "ALL"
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
    Split 3-channel XT32 input (+A/CH1, +B/CH2, +C/CH3) from plain NC or Markdown.
    """
    lines = text.splitlines()
    ch_lines: dict[str, list[tuple[int, str]]] = {"CH1": [], "CH2": [], "CH3": []}
    current_ch: Optional[str] = None
    in_any_fence = False
    parse_fence = False
    ch_has_code = {"CH1": False, "CH2": False, "CH3": False}

    ch1_hdr_re = re.compile(r"(?:\+A\b|通道\s*1|CH\s*1\b|CHANNEL\s*1\b|\$1\b|主加工通道)", re.I)
    ch2_hdr_re = re.compile(r"(?:\+B\b|通道\s*2|CH\s*2\b|CHANNEL\s*2\b|\$2\b)", re.I)
    ch3_hdr_re = re.compile(r"(?:\+C\b|通道\s*3|CH\s*3\b|CHANNEL\s*3\b|\$3\b|辅助加工通道|副主轴通道)", re.I)
    fence_re = re.compile(r"^\s*```(.*)$")

    def match_hdr(s: str) -> Optional[str]:
        m3 = bool(ch3_hdr_re.search(s))
        m2 = bool(ch2_hdr_re.search(s))
        m1 = bool(ch1_hdr_re.search(s))
        if sum([m1, m2, m3]) == 1:
            return "CH3" if m3 else ("CH2" if m2 else "CH1")
        return None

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
                    hdr = match_hdr(stripped)
                    if hdr:
                        current_ch = hdr
                continue
        else:
            if stripped.startswith("(") or stripped.startswith("#") or stripped.startswith("//"):
                hdr = match_hdr(stripped)
                if hdr:
                    current_ch = hdr
                    continue
            if re.match(r"^(?:O|:)\d{4}\b", stripped, re.I):
                if current_ch is None:
                    current_ch = "CH1"
                elif current_ch == "CH1" and ch_has_code["CH1"]:
                    current_ch = "CH2"
                elif current_ch == "CH2" and ch_has_code["CH2"]:
                    current_ch = "CH3"

        target = current_ch or "CH1"
        ch_lines[target].append((idx, raw))
        if strip_comments(raw):
            ch_has_code[target] = True

    return ch_lines


def find_prog_header(blocks: list[ParsedBlock]) -> Optional[str]:
    for b in blocks[:5]:
        for tok in b.tokens:
            if tok.letter == "O":
                return f"O{tok.raw_val}"
        m = re.match(r"^[:O](\d{4})\b", b.code_text.strip(), re.I)
        if m:
            return f"O{m.group(1)}"
    return None


def parse_wait_mask(p_val: Optional[float], active_chs: list[str]) -> set[str]:
    """Parse M9000 P123/P12/P13/P23 mask; omitted P defaults to all active channels."""
    if p_val is None:
        return set(active_chs)
    p_str = str(int(round(p_val)))
    targets: set[str] = set()
    for ch_digit in p_str:
        if ch_digit in ("1", "2", "3"):
            targets.add(f"CH{ch_digit}")
    return targets if targets else set(active_chs)


def is_valid_xt32_m5xx(m_codes: list[int]) -> bool:
    """
    XT32 uses multi-word M500/M502/M531/M532 commands (e.g., M531 M1 M1, M532 M11 M1,
    M500 M41 M1, M502 M1 M1). Bare Tsugami wait codes like M500..M599 alone are invalid.
    """
    if len(m_codes) < 2:
        return False
    head = m_codes[0]
    if head == 500 and m_codes[1] in (41, 42, 43, 44):
        return True
    if head == 502 and m_codes[1] == 1:
        return True
    if head == 531 and (m_codes[1] == 1 or 11 <= m_codes[1] <= 18):
        return True
    if head == 532 and (m_codes[1] == 1 or 11 <= m_codes[1] <= 14):
        return True
    return False


def audit_channel(
    ch_key: str,
    ch_label: str,
    raw_lines: list[tuple[int, str]],
    active_chs: list[str],
    nine_axis: bool,
    has_s12: bool,
    non_gb: bool,
    pulley_1_2: bool,
    findings: list[Finding],
) -> dict[str, Any]:
    blocks: list[ParsedBlock] = []
    for lno, raw in raw_lines:
        blk = tokenize_block(lno, raw)
        if blk:
            blocks.append(blk)

    wait_events: list[tuple[int, int, str, set[str]]] = []  # (line_no, wait_num, raw_str, mask_chs)
    gt26_m600_candidates: list[tuple[int, int]] = []
    g920_calls: list[tuple[int, Optional[float]]] = []
    g921_rels: list[tuple[int, Optional[float]]] = []

    feed_mode = "G95"
    speed_mode = "G97"
    active_plane = "G18"
    comp_mode: Optional[str] = None
    active_cycle: Optional[str] = None
    coolant_on = False
    has_xt32_hp = False
    rigid_tap_armed = False
    catcher_unverified = False
    if ch_key == "CH1":
        last_spindle_target = "s1"
    elif ch_key == "CH2":
        last_spindle_target = "s21"
    else:
        last_spindle_target = "s4"

    saw_g800 = False
    saw_g803 = None
    saw_g800_h = False
    saw_g900 = False
    saw_g806 = False
    saw_g922_or_923 = False

    prog_id = find_prog_header(blocks)
    if prog_id:
        m = re.search(r"(\d+)$", prog_id)
        if m:
            num = int(m.group(1))
            if not (1000 <= num <= 8999):
                findings.append(
                    Finding(
                        "X1",
                        "WARNING",
                        ch_label,
                        blocks[0].line_no if blocks else None,
                        prog_id,
                        f"编程 §8.1 建议主程序号使用 O1000–O8999（当前为 {prog_id}）。",
                    )
                )
    elif blocks:
        findings.append(
            Finding(
                "X1",
                "WARNING",
                ch_label,
                blocks[0].line_no,
                blocks[0].code_text,
                "未检测到 O1000–O8999 程序号头。",
            )
        )

    s_cap_live = 8000 if pulley_1_2 else 6000

    for blk in blocks:
        g_strs = blk.g_strs()
        g_ints = blk.g_ints()
        m_codes = blk.m_codes()

        if 800 in g_ints:
            saw_g800 = True
            if blk.has_letter("H"):
                saw_g800_h = True
        if 803 in g_ints:
            saw_g803 = blk.get_float("A")
        if 806 in g_ints:
            saw_g806 = True
        if 900 in g_ints:
            saw_g900 = True
        if 922 in g_ints or 923 in g_ints:
            saw_g922_or_923 = True
        if 920 in g_ints:
            g920_calls.append((blk.line_no, blk.get_float("Q")))
        if 921 in g_ints:
            g921_rels.append((blk.line_no, blk.get_float("Q")))

        # Rule X1: 8-axis vs 9-axis (Z2) check
        if not nine_axis:
            if any(mc in Z2_SYNC_MCODES for mc in m_codes) or re.search(r"\bZ2(?=\s*=|\s+[+-]?\d)", blk.code_text, re.I):
                findings.append(
                    Finding(
                        "X1",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        "检测到 Z2 轴或 Z2 同步指令！标准 8 轴 XT32 不含 Z2 轴（仅 9 轴版含 Z2，可用 --nine-axis 确认）。",
                    )
                )

        # Rule X2: Dual cross-machine firewall (Tsugami System A & GT26 III)
        for gs in g_strs:
            if gs in TSUGAMI_ORIGIN_GCODES:
                findings.append(
                    Finding(
                        "X2",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"检测到津上指令 G{gs}！Tornos XT32 不支持 G300/G310/G150，请使用 G800–G803/G900/G915 体系。",
                    )
                )
            if gs == "925":
                findings.append(
                    Finding(
                        "X2",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        "检测到 GT26 B II 轴宏 G925！Tornos XT32 无 B II 轴，请勿把 GT26 程序混入 XT32。",
                    )
                )

        if ("98" in g_strs or "99" in g_strs) and not any(g in CANNED_CYCLES for g in g_strs):
            used = "G98" if "98" in g_strs else "G99"
            findings.append(
                Finding(
                    "X2",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"检测到系统 A 进给指令 {used}！XT32 G代码系统 C 中每分/每转进给请使用 G94 / G95（G98/G99 仅用于 G81–G89 固定循环返回平面）。",
                )
            )

        if "92" in g_strs and (blk.has_letter("F") or (blk.has_letter("X") and blk.has_letter("Z"))):
            findings.append(
                Finding(
                    "X2",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    "检测到系统 A 螺纹循环用法 G92 X/Z/F！XT32 系统 C 中 G92 仅用于主轴最高限速（G92 S_），螺纹请使用 G78 / G21 / G33 / G34。",
                )
            )

        # Tsugami sub-spindle X2/Z2 leakage check on Channel 3 (+C / S4)
        if ch_key == "CH3" and re.search(r"\b[XYZC]2(?=\s*=|\s+[+-]?\d)", blk.code_text, re.I):
            findings.append(
                Finding(
                    "X2",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    "通道 3 副主轴侧检测到 X2/Y2/Z2/C2 轴字！XT32 副主轴轴号为 X4/Y4/Z4/C4（X2/Y2/Z2 属于通道 2 主刀台 2）。",
                )
            )

        # Coolant & XT32 HP pump (M531 / M532) tracking
        if 8 in m_codes:
            coolant_on = True
        if 9 in m_codes:
            coolant_on = False
        if m_codes and m_codes[0] in (531, 532):
            has_xt32_hp = True
            if len(m_codes) >= 3 and m_codes[-1] == 1:
                coolant_on = True
        if m_codes and m_codes[0] == 821:
            coolant_on = True

        # GT26 HP coolant codes (M45-M48, M600-M617)
        for mc in m_codes:
            if mc in (45, 46, 47, 48):
                findings.append(
                    Finding(
                        "X2",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"检测到 GT26 高压泵代码 M{mc}！XT32 高压泵阀请使用 M531（15–60 bar）或 M532（120–340 bar）。",
                    )
                )
            elif 600 <= mc <= 617:
                gt26_m600_candidates.append((blk.line_no, mc))

        # Wait codes M9000-M9999 & Tsugami M500-M599 check (allowing valid XT32 M500/M502/M531/M532 multi-word)
        if any(500 <= mc <= 599 for mc in m_codes):
            if not is_valid_xt32_m5xx(m_codes):
                bad_m = next(mc for mc in m_codes if 500 <= mc <= 599)
                findings.append(
                    Finding(
                        "X2",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"检测到独立 M{bad_m}（疑似津上等待码 M500–M599）！XT32 通道等待码为 M9000–M9xxx（带 P123/P12/P13/P23 掩码）。",
                    )
                )

        for mc in m_codes:
            if 9000 <= mc <= 9999:
                mask = parse_wait_mask(blk.get_float("P"), active_chs)
                wait_events.append((blk.line_no, mc, f"M{mc}", mask))

        # Front workpiece catcher M811 M6 Mx -> must be followed by M811 M7 before next M811 M6 (prog:80)
        if len(m_codes) >= 2 and m_codes[0] == 811:
            if m_codes[1] == 6:
                if catcher_unverified:
                    findings.append(
                        Finding(
                            "X5",
                            "ERROR",
                            ch_label,
                            blk.line_no,
                            blk.code_text,
                            "前侧工件抓取器连续调用 M811 M6 而缺少中间 M811 M7 位置检查！（编程 §6.21 P80 红线：未到达前禁止调用新位置）。",
                        )
                    )
                catcher_unverified = True
            elif m_codes[1] == 7:
                catcher_unverified = False

        # Spindle/live-tool selection and RPM limits (Rule X5)
        if any(m in m_codes for m in (103, 104)):
            last_spindle_target = "s1"
        elif any(m in m_codes for m in (403, 404)):
            last_spindle_target = "s4"
        elif any(m in m_codes for m in (1003, 1004)):
            last_spindle_target = "gb"
        elif any(m in m_codes for m in (1103, 1104)):
            last_spindle_target = "s11"
        elif any(m in m_codes for m in (2103, 2104)):
            last_spindle_target = "s21"
        elif any(m in m_codes for m in (4103, 4104)):
            last_spindle_target = "s41"

        p_val = blk.get_float("P")
        if blk.has_letter("P") and any(
            m in m_codes for m in (29, 103, 104, 129, 403, 404, 429, 1003, 1004, 1103, 1104, 1129, 2103, 2104, 2129, 4103, 4104, 4129)
        ):
            if p_val == 1:
                last_spindle_target = "s1"
            elif p_val == 4:
                last_spindle_target = "s4"
            elif p_val == 11:
                last_spindle_target = "s11"
            elif p_val == 12:
                last_spindle_target = "s12"
            elif p_val == 21:
                last_spindle_target = "s21"
            elif p_val == 41:
                last_spindle_target = "s41"
            elif p_val == 51:
                last_spindle_target = "s51"

        if last_spindle_target == "s12" and not has_s12:
            findings.append(
                Finding(
                    "X1",
                    "WARNING",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    "使用了 S12（P12）驱动器，但未指定 --has-s12；请核实机台是否选配 S12（590-3010）。",
                )
            )

        if "96" in g_strs:
            speed_mode = "G96"
        if "97" in g_strs:
            speed_mode = "G97"
        if "94" in g_strs:
            feed_mode = "G94"
        if "95" in g_strs:
            feed_mode = "G95"

        is_macro_block = any(g >= 800 for g in g_ints)
        if blk.has_letter("S") and not is_macro_block:
            s_val = blk.get_float("S")
            if s_val is not None and (
                speed_mode == "G97"
                or "92" in g_strs
                or any(m in m_codes for m in (29, 129, 429, 1129, 2129, 4129, 103, 104, 403, 404, 1003, 1004, 1103, 1104, 2103, 2104, 4103, 4104))
            ):
                if not ("96" in g_strs and "92" not in g_strs):
                    if last_spindle_target in ("s11", "s12", "s21"):
                        cap = s_cap_live
                    else:
                        cap = SPINDLE_MAX_RPM_STD.get(last_spindle_target, 8000)
                    if s_val > cap:
                        findings.append(
                            Finding(
                                "X5",
                                "ERROR",
                                ch_label,
                                blk.line_no,
                                blk.code_text,
                                f"转速 S{s_val:g} 超出 XT32 {last_spindle_target.upper()} 最高限值 {cap} rpm（技术 §3.1）。",
                            )
                        )

        # Plane & Nose-R tracking (Rule X4)
        for g_pl in ("17", "18", "19"):
            if g_pl in g_strs:
                active_plane = f"G{g_pl}"

        if "41" in g_strs:
            comp_mode = "G41"
        elif "42" in g_strs:
            comp_mode = "G42"
        if "40" in g_strs:
            comp_mode = None

        has_tool_change = blk.has_letter("T") and not is_macro_block and not any(g in CANNED_CYCLES for g in g_strs)
        has_wait = any(9000 <= mc <= 9999 for mc in m_codes)
        if (has_tool_change or has_wait) and comp_mode is not None:
            findings.append(
                Finding(
                    "X4",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"换刀或通道等待前未取消刀尖半径补偿 {comp_mode}（缺少 G40）。",
                )
            )

        if any(m in m_codes for m in (29, 129, 429, 1129, 2129, 4129)):
            rigid_tap_armed = True

        cyc_here = [g for g in g_strs if g in CANNED_CYCLES]
        if cyc_here:
            active_cycle = f"G{cyc_here[-1]}"
            if cyc_here[-1] in RIGID_TAP_CYCLES and not rigid_tap_armed:
                findings.append(
                    Finding(
                        "X5",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"刚性攻丝 {active_cycle} 前缺少 M29/Mx29（编程 §7.3 要求先停主轴并执行 M29 S_ P_）。",
                    )
                )
        elif active_cycle is not None:
            if "80" in g_strs:
                active_cycle = None
                rigid_tap_armed = False
            elif any(g in ("0", "1", "2", "3", "28") for g in g_strs) or has_tool_change or has_wait:
                findings.append(
                    Finding(
                        "X4",
                        "ERROR",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"固定循环 {active_cycle} 后未用 G80 取消即执行定位/换刀/同步。",
                    )
                )
                active_cycle = None
                rigid_tap_armed = False

        thr_here = [g for g in g_strs if g in THREADING_GCODES]
        if thr_here and speed_mode == "G96":
            findings.append(
                Finding(
                    "X5",
                    "ERROR",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"螺纹加工 G{thr_here[0]} 时严禁处于 G96 恒线速模式，必须先执行 G97。",
                )
            )

        if any(g in ("20", "21", "24", "78") for g in g_strs) and active_plane != "G18":
            findings.append(
                Finding(
                    "X4",
                    "WARNING",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    f"车削/螺纹指令时当前平面为 {active_plane}，切换 G17/G19 铣削后应恢复 G18。",
                )
            )

        if any(g in CUTTING_GCODES for g in g_strs) and not is_macro_block and not coolant_on:
            findings.append(
                Finding(
                    "X5",
                    "WARNING",
                    ch_label,
                    blk.line_no,
                    blk.code_text,
                    "切削指令执行时冷却液（M08 / /M08 / M531 / M532 / M821）未激活！XT32 严禁无切削液干切（操作 §2.19.2）。",
                )
            )

        # Rule X6: Tornos Macro availability (prog §6.1 P34)
        for gi in g_ints:
            if gi in MACROS_OPTION_O:
                findings.append(
                    Finding(
                        "X6",
                        "WARNING",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"G{gi} 在编程 §6.1（PDF P34）中标为选配（o），上机前须在 T-MI ADV 选项管理核实。",
                    )
                )
            elif gi in MACROS_TISIS_P:
                findings.append(
                    Finding(
                        "X6",
                        "WARNING",
                        ch_label,
                        blk.line_no,
                        blk.code_text,
                        f"G{gi} 在编程 §6.1（PDF P34）中标为仅 TISIS postpro 可用（p），请核实实机 NC 是否已授权该宏。",
                    )
                )

    if comp_mode is not None:
        findings.append(
            Finding("X4", "ERROR", ch_label, blocks[-1].line_no if blocks else None, comp_mode, f"通道结束时仍未取消刀尖补偿 {comp_mode}（缺少 G40）。")
        )
    if active_cycle is not None:
        findings.append(
            Finding("X4", "ERROR", ch_label, blocks[-1].line_no if blocks else None, active_cycle, f"通道结束时固定循环 {active_cycle} 仍未用 G80 取消。")
        )
    if active_plane != "G18":
        findings.append(
            Finding("X4", "WARNING", ch_label, blocks[-1].line_no if blocks else None, active_plane, f"通道结束时平面仍为 {active_plane}，建议恢复 G18。")
        )

    if non_gb and ch_key == "CH1":
        if saw_g803 == 2.0:
            findings.append(
                Finding("X1", "ERROR", ch_label, None, "G803 A2", "指定了 --non-gb 无导套模式，但程序中 G803 A2 为旋转导套（无导套应为 A3 / A3.1）。")
            )
        if saw_g800 and not saw_g800_h:
            findings.append(
                Finding("X1", "WARNING", ch_label, None, "G800", "无导套模式下 G800 需指定 H（主轴夹头长度，编程 §6.2）。")
            )

    return {
        "blocks": len(blocks),
        "prog_id": prog_id,
        "wait_events": wait_events,
        "gt26_m600": gt26_m600_candidates,
        "has_xt32_hp": has_xt32_hp,
        "saw_g800": saw_g800,
        "saw_g900": saw_g900,
        "saw_g806": saw_g806,
        "saw_g922_or_923": saw_g922_or_923,
        "g920_calls": g920_calls,
        "g921_rels": g921_rels,
    }


def audit_program_text(
    text: str,
    is_markdown: bool = False,
    nine_axis: bool = False,
    has_s12: bool = False,
    non_gb: bool = False,
    pulley_1_2: bool = False,
) -> dict[str, Any]:
    channels = extract_channels_from_text(text, is_markdown=is_markdown)
    findings: list[Finding] = []

    non_empty_chs = [ck for ck in ("CH1", "CH2", "CH3") if any(strip_comments(r) for _, r in channels[ck])]
    if not non_empty_chs:
        non_empty_chs = ["CH1"]

    labels = {"CH1": "+A(CH1)", "CH2": "+B(CH2)", "CH3": "+C(CH3)"}
    res: dict[str, Any] = {}
    for ck in ("CH1", "CH2", "CH3"):
        res[ck] = audit_channel(
            ck,
            labels[ck],
            channels[ck],
            non_empty_chs,
            nine_axis=nine_axis,
            has_s12=has_s12,
            non_gb=non_gb,
            pulley_1_2=pulley_1_2,
            findings=findings,
        )

    # Full multi-channel init check
    if len(non_empty_chs) >= 2:
        missing_g900 = [labels[ck] for ck in non_empty_chs if not res[ck]["saw_g900"]]
        if not res["CH1"]["saw_g800"] or missing_g900:
            findings.append(
                Finding(
                    "X1",
                    "WARNING",
                    "ALL",
                    None,
                    "G800/G900",
                    "完整多通道生产程序通常包含 G800–G803 变量块与各活动通道的 G900 初始化（编程 §4.1）。",
                )
            )

    # Check G806 (CH1) dependency if G922/G923 used in CH3 (prog:80)
    if res["CH3"]["saw_g922_or_923"] and not res["CH1"]["saw_g806"]:
        findings.append(
            Finding(
                "X5",
                "WARNING",
                "+C(CH3)",
                None,
                "G922/G923",
                "通道 3 调用了 G922/G923 前侧收集宏，建议先在通道 1 调用 G806 参数初始化（编程 §6.21 P80）。",
            )
        )

    # Check G920 / G921 cross-channel axis transfer pairing
    total_920 = sum(len(res[ck]["g920_calls"]) for ck in non_empty_chs)
    total_921 = sum(len(res[ck]["g921_rels"]) for ck in non_empty_chs)
    if total_920 != total_921:
        findings.append(
            Finding(
                "X3",
                "ERROR",
                "ALL",
                None,
                f"G920={total_920} vs G921={total_921}",
                f"跨通道调轴宏 G920（{total_920} 次）与释放轴宏 G921（{total_921} 次）不成对！（编程 §6.18–6.19）。",
            )
        )

    # GT26 M600-M617 leakage check
    for ck in non_empty_chs:
        if res[ck]["gt26_m600"]:
            ln, mc = res[ck]["gt26_m600"][0]
            findings.append(
                Finding(
                    "X2",
                    "ERROR",
                    labels[ck],
                    ln,
                    f"M{mc}",
                    f"检测到 GT26 高压阀代码 M{mc}（M600–M617）！XT32 高压泵阀请用 M531/M532，等待码请用 M9000–M9xxx。",
                )
            )

    # Rule X3: 3-channel M9000-M9999 wait-mask pairing
    # For each channel ck, extract the sequence of wait codes in which ck participates.
    # Then for every pair of channels (ci, cj), the subsequence of waits involving BOTH ci and cj
    # must match identically!
    if len(non_empty_chs) >= 2:
        per_ch_seq: dict[str, list[tuple[int, int, set[str]]]] = {}
        for ck in non_empty_chs:
            seq = []
            for ln, mc, _, mask in res[ck]["wait_events"]:
                if ck not in mask:
                    findings.append(
                        Finding(
                            "X3",
                            "ERROR",
                            labels[ck],
                            ln,
                            f"M{mc}",
                            f"通道 {ck} 出现 M{mc} 但 P 掩码仅包含 {sorted(mask)}，不包含自身通道（将导致不同步/死锁）！",
                        )
                    )
                seq.append((ln, mc, mask))
            per_ch_seq[ck] = seq

        for i in range(len(non_empty_chs)):
            for j in range(i + 1, len(non_empty_chs)):
                ci, cj = non_empty_chs[i], non_empty_chs[j]
                seq_i = [(mc, tuple(sorted(mask))) for _, mc, mask in per_ch_seq[ci] if cj in mask]
                seq_j = [(mc, tuple(sorted(mask))) for _, mc, mask in per_ch_seq[cj] if ci in mask]
                if seq_i != seq_j:
                    w_i = [f"M{mc}(P{''.join(x[-1] for x in m)})" for mc, m in seq_i]
                    w_j = [f"M{mc}(P{''.join(x[-1] for x in m)})" for mc, m in seq_j]
                    findings.append(
                        Finding(
                            "X3",
                            "ERROR",
                            "ALL",
                            None,
                            f"{ci} vs {cj}",
                            f"多通道 M9xxx 等待掩码序列不匹配！{labels[ci]}={w_i}，{labels[cj]}={w_j}。",
                        )
                    )

    errors = [f for f in findings if f.severity == "ERROR"]
    warnings = [f for f in findings if f.severity == "WARNING"]
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": len(errors),
        "warnings": len(warnings),
        "ch1": {"blocks": res["CH1"]["blocks"], "prog_id": res["CH1"]["prog_id"], "waits": [x[2] for x in res["CH1"]["wait_events"]]},
        "ch2": {"blocks": res["CH2"]["blocks"], "prog_id": res["CH2"]["prog_id"], "waits": [x[2] for x in res["CH2"]["wait_events"]]},
        "ch3": {"blocks": res["CH3"]["blocks"], "prog_id": res["CH3"]["prog_id"], "waits": [x[2] for x in res["CH3"]["wait_events"]]},
        "findings": [f.to_dict() for f in findings],
    }


def cmd_calc_mid(args: argparse.Namespace) -> dict[str, Any]:
    max_d = args.nom + args.upper
    min_d = args.nom + args.lower
    mid = (max_d + min_d) / 2.0
    band = max_d - min_d
    if args.feature == "od":
        bias_note = "外圆刀尖磨损变短 -> 工件外径变大；首件瞄中值或 -0.002~0.005 mm；WEAR 直径模式输入负值往中心深切。"
        target_rec = round(mid - min(0.003, band * 0.15), 4)
    elif args.feature == "id":
        bias_note = "内孔镗刀磨损变短 -> 孔径变小；首件瞄中值或 +0.002~0.005 mm；WEAR 直径模式输入正值向外扩孔。"
        target_rec = round(mid + min(0.003, band * 0.15), 4)
    else:
        bias_note = "长度尺寸瞄准中值；若由 +C 修面控制，调修面刀 Z WEAR（注意 -Z 进给方向）。"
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
    if args.spindle in ("s11", "s12", "s21"):
        cap = 8000 if args.pulley_1_2 else 6000
    else:
        cap = SPINDLE_MAX_RPM_STD[args.spindle]
    capped_rpm = min(int(round(raw_rpm)), cap)
    res: dict[str, Any] = {
        "spindle": args.spindle.upper(),
        "vc_m_min": args.vc,
        "diameter_mm": args.dia,
        "theoretical_rpm": round(raw_rpm, 1),
        "xt32_max_rpm": cap,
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
        strategy = "L<=3D：定点后直接钻削或短退屑（XT32 G83 或显式 G01）"
    elif ld_ratio <= 5.0:
        strategy = "3D<L<=5D：啄钻（不锈钢步距 0.3–0.5D 且孔底无停留；铝/碳钢 0.5–1.0D）"
    else:
        strategy = "L>5D：内冷深孔合金钻 + 高压油（M531/M532）+ 1.5–2D 引导孔低速进入"
    out: dict[str, Any] = {
        "diameter_mm": args.dia,
        "effective_straight_depth_mm": args.depth,
        "point_angle_deg": args.angle,
        "tip_compensation_mm": tip_h,
        "total_drill_depth_mm": total_z,
        "xt32_program_z": -total_z,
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

    p_audit = sub.add_parser("audit", help="Audit XT32 3-channel (+A/+B/+C) NC or Markdown file")
    p_audit.add_argument("--program", required=True, type=Path)
    p_audit.add_argument("--json", action="store_true")
    p_audit.add_argument("--nine-axis", action="store_true")
    p_audit.add_argument("--has-s12", action="store_true")
    p_audit.add_argument("--non-gb", action="store_true")
    p_audit.add_argument("--pulley-1-2", action="store_true")

    p_calc = sub.add_parser("calc", help="Deterministic engineering calculators")
    calc_sub = p_calc.add_subparsers(dest="calc_cmd", required=True)

    pm = calc_sub.add_parser("mid", help="Mid-value & directional WEAR bias")
    pm.add_argument("--nom", required=True, type=float)
    pm.add_argument("--upper", required=True, type=float)
    pm.add_argument("--lower", required=True, type=float)
    pm.add_argument("--feature", choices=["od", "id", "len"], default="od")

    pr = calc_sub.add_parser("rpm", help="Spindle/live-tool RPM capped to XT32 limits")
    pr.add_argument("--vc", required=True, type=float)
    pr.add_argument("--dia", required=True, type=float)
    pr.add_argument("--spindle", choices=sorted(SPINDLE_MAX_RPM_STD.keys()), default="s1")
    pr.add_argument("--fn", type=float, default=None)
    pr.add_argument("--pulley-1-2", action="store_true")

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
    res = audit_program_text(
        text,
        is_markdown=is_md,
        nine_axis=args.nine_axis,
        has_s12=args.has_s12,
        non_gb=args.non_gb,
        pulley_1_2=args.pulley_1_2,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"STATUS: {res['status']} (errors={res['errors']}, warnings={res['warnings']})")
        print(f"  +A(CH1): blocks={res['ch1']['blocks']}, prog={res['ch1']['prog_id']}, waits={res['ch1']['waits']}")
        print(f"  +B(CH2): blocks={res['ch2']['blocks']}, prog={res['ch2']['prog_id']}, waits={res['ch2']['waits']}")
        print(f"  +C(CH3): blocks={res['ch3']['blocks']}, prog={res['ch3']['prog_id']}, waits={res['ch3']['waits']}")
        for f in res["findings"]:
            loc = f"L{f['line']}" if f["line"] else "-"
            print(f"  [{f['severity']}][{f['rule_id']}][{f['channel']} {loc}] {f['message']} | `{f['code']}`")
    return 0 if res["errors"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
