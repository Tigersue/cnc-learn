#!/usr/bin/env python3
"""Analyze, orient along ESPRIT lathe -X axis, inspect B-Rep feature hints, and generate S206A job JSON."""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import shutil
import tempfile
from typing import Any

from build123d import Axis, export_step, import_step

PRESETS_PATH = pathlib.Path(__file__).resolve().parent.parent / "references" / "tsugami_s206a_cutting_presets.json"


def to_win_unc(path: pathlib.Path) -> str:
    resolved = path.expanduser().resolve()
    home = pathlib.Path.home().resolve()
    try:
        rel = resolved.relative_to(home)
    except ValueError as exc:
        raise ValueError(f"Path must be inside home directory for Parallels UNC mapping: {resolved}") from exc
    return "\\\\Mac\\Home\\" + "\\".join(rel.parts)


def detect_rotational_axis(part: Any) -> str:
    bb = part.bounding_box()
    dims = {"X": bb.size.X, "Y": bb.size.Y, "Z": bb.size.Z}
    candidates = []
    for axis, (a1, a2) in [("Z", ("X", "Y")), ("X", ("Y", "Z")), ("Y", ("X", "Z"))]:
        diff = abs(dims[a1] - dims[a2])
        if diff <= 0.1:
            candidates.append((diff, 0 if axis == "Z" else (1 if axis == "X" else 2), axis))
    if not candidates:
        return max(dims, key=lambda k: dims[k])
    candidates.sort()
    return candidates[0][2]


def orient_to_lathe_x(part: Any, front_end: str) -> tuple[Any, str, float, float]:
    axis = detect_rotational_axis(part)
    if front_end == "keep":
        bb = part.bounding_box()
        p = part.translate((-bb.max.X, -(bb.min.Y + bb.max.Y) / 2.0, -(bb.min.Z + bb.max.Z) / 2.0))
        bb = p.bounding_box()
        length = bb.size.X
        verts = list(p.vertices())
        r_lo = max((math.hypot(v.Y, v.Z) for v in verts if v.X <= bb.min.X + 0.12 * length), default=0.0)
        r_hi = max((math.hypot(v.Y, v.Z) for v in verts if v.X >= bb.max.X - 0.12 * length), default=0.0)
        return p, axis, r_hi, r_lo

    if axis == "Z":
        p = part.rotate(Axis.Y, 90)
    elif axis == "Y":
        p = part.rotate(Axis.Z, -90)
    else:
        p = part

    bb = p.bounding_box()
    p = p.translate((0.0, -(bb.min.Y + bb.max.Y) / 2.0, -(bb.min.Z + bb.max.Z) / 2.0))
    bb = p.bounding_box()
    length = bb.size.X
    if length <= 0:
        raise ValueError("Part X length must be positive")

    verts = list(p.vertices())
    lo_thresh = bb.min.X + 0.12 * length
    hi_thresh = bb.max.X - 0.12 * length
    r_lo = max((math.hypot(v.Y, v.Z) for v in verts if v.X <= lo_thresh), default=0.0)
    r_hi = max((math.hypot(v.Y, v.Z) for v in verts if v.X >= hi_thresh), default=0.0)

    use_min_as_front = (front_end == "min") or (front_end == "auto" and r_lo <= r_hi)
    if use_min_as_front:
        p = p.rotate(Axis.Y, 180)
        bb = p.bounding_box()
        p = p.translate((-bb.max.X, -(bb.min.Y + bb.max.Y) / 2.0, -(bb.min.Z + bb.max.Z) / 2.0))
        front_r, back_r = r_lo, r_hi
    else:
        p = p.translate((-bb.max.X, 0.0, 0.0))
        front_r, back_r = r_hi, r_lo

    return p, axis, front_r, back_r


def analyze_feature_hints(part: Any) -> dict[str, Any]:
    """Inspect oriented X-axis solid faces to flag flats, cross/eccentric holes, bores, and grooves."""
    non_axial_planes = 0
    off_axis_cyls = 0
    coaxial_bores = 0
    od_samples: list[tuple[float, float]] = []

    for f in part.faces():
        gname = f.geom_type.name
        if gname == "PLANE":
            n = f.normal_at()
            if abs(n.X) < 0.99:
                non_axial_planes += 1
        elif gname in ("CYLINDER", "CONE", "TORUS"):
            try:
                p = f.position_at(0.5, 0.5)
                n = f.normal_at(0.5, 0.5)
            except Exception:
                continue
            rp = math.hypot(p.Y, p.Z)
            rn = math.hypot(n.Y, n.Z)
            if gname == "CYLINDER":
                radial_cross = abs(p.Y * n.Z - p.Z * n.Y) / max(rp * rn, 1e-9) if rp > 1e-6 and rn > 1e-6 else 1.0
                if abs(n.X) >= 0.02 or radial_cross >= 0.05:
                    off_axis_cyls += 1
                    continue
                if p.Y * n.Y + p.Z * n.Z < -1e-4:
                    coaxial_bores += 1
                    continue
            else:
                # For cones/tori, check coaxiality via radial symmetry around X
                radial_cross = abs(p.Y * n.Z - p.Z * n.Y) / max(rp * rn, 1e-9) if rp > 1e-6 and rn > 1e-6 else 0.0
                if radial_cross >= 0.05:
                    off_axis_cyls += 1
                    continue
                if p.Y * n.Y + p.Z * n.Z < -1e-4 and abs(n.X) < 0.99:
                    coaxial_bores += 1
                    continue

            verts = list(f.vertices())
            if verts:
                xs = [v.X for v in verts]
                rs = [math.hypot(v.Y, v.Z) for v in verts]
                x_hi = max(xs)
                x_lo = min(xs)
                r_hi_end = max((math.hypot(v.Y, v.Z) for v in verts if abs(v.X - x_hi) < 1e-3), default=max(rs))
                r_lo_end = max((math.hypot(v.Y, v.Z) for v in verts if abs(v.X - x_lo) < 1e-3), default=max(rs))
                od_samples.append((-x_hi, r_hi_end))
                od_samples.append((-x_lo, r_lo_end))

    # Check if outer radius ever drops by >0.05 mm when advancing from X=0 toward X=-L (depth d=-X)
    has_od_undercut_or_groove = False
    if od_samples:
        od_samples.sort(key=lambda item: item[0])
        # Group by depth rounded to 0.01 mm and take max radius at each axial station
        by_depth: dict[float, float] = {}
        for d_val, r_val in od_samples:
            kd = round(d_val, 2)
            by_depth[kd] = max(by_depth.get(kd, 0.0), r_val)
        max_r_so_far = 0.0
        for kd in sorted(by_depth):
            r_cur = by_depth[kd]
            if r_cur < max_r_so_far - 0.05:
                has_od_undercut_or_groove = True
                break
            max_r_so_far = max(max_r_so_far, r_cur)

    is_pure_monotonic_od = (
        non_axial_planes == 0
        and off_axis_cyls == 0
        and coaxial_bores == 0
        and not has_od_undercut_or_groove
    )
    return {
        "has_non_axial_planes": non_axial_planes > 0,
        "non_axial_plane_count": non_axial_planes,
        "has_off_axis_cylinders": off_axis_cyls > 0,
        "off_axis_cylinder_count": off_axis_cyls,
        "has_coaxial_bores": coaxial_bores > 0,
        "coaxial_bore_count": coaxial_bores,
        "has_od_undercut_or_groove": has_od_undercut_or_groove,
        "is_pure_monotonic_od": is_pure_monotonic_od,
        "recommended_pipeline": "basic_4op_turn" if is_pure_monotonic_od else "setup_only_or_custom_ops",
    }


def choose_bar_diameter(d_max: float, std_list: list[float], min_rad_allow: float) -> float:
    req = d_max + 2.0 * min_rad_allow
    for d in std_list:
        if d >= req - 1e-6:
            return float(d)
    return float(math.ceil(req))


def css_to_rpm(css_m_min: float, dia_mm: float, max_rpm: int) -> int:
    raw = (1000.0 * css_m_min) / (math.pi * max(dia_mm, 1.0))
    rounded = int(round(raw / 50.0) * 50)
    return max(200, min(max_rpm, rounded))


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare STEP, feature hints, and S206A job JSON for ESPRIT 2019.")
    parser.add_argument("--step", required=True, help="Input .step file path.")
    parser.add_argument("--out-step", required=True, help="Output oriented .step path (under ~/Documents for VM).")
    parser.add_argument("--out-json", required=True, help="Output job spec JSON path.")
    parser.add_argument("--out-esp", default="", help="Target .esp path to save from ESPRIT.")
    parser.add_argument("--material", default="POM", help="Material preset key (POM, S45C, SUM, Brass, Aluminum, SUS304).")
    parser.add_argument("--bar-dia", type=float, default=None, help="Override bar diameter (mm).")
    parser.add_argument("--face-stock", type=float, default=None, help="Front facing stock allowance (mm).")
    parser.add_argument("--front-end", choices=["auto", "min", "max", "keep"], default="auto", help="Which end sits at X=0.")
    parser.add_argument("--speed-mode", choices=["preset", "CSS", "RPM"], default="preset", help="Override spindle speed mode.")
    parser.add_argument("--ops", choices=["basic_turn", "setup_only"], default="basic_turn", help="Emit 4-op basic turning or empty setup_only.")
    parser.add_argument("--ems-path", default="~/Documents/DP Technology/ESPRIT/Data/Technology/S206A新款.EMS")
    parser.add_argument("--etl-path", default="~/Documents/ChatGPT/加工工序学习/ESPRIT 设置备份/S206A_standard_tools.etl")
    parser.add_argument("--sim-prefix", default="sim", help="Prefix for GenerateImages frames.")
    parser.add_argument("--run-sim", action="store_true", help="Run GenerateImages simulation after build.")
    parser.add_argument("--force-new", action="store_true", help="Allow closing unsaved ESPRIT doc without error.")
    args = parser.parse_args()

    presets_data = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
    materials = presets_data["materials"]
    if args.material not in materials:
        raise KeyError(f"Unknown material '{args.material}'. Available: {list(materials.keys())}")
    mat = materials[args.material]
    defaults = presets_data["defaults"]

    src_step = pathlib.Path(args.step).expanduser().resolve()
    out_step = pathlib.Path(args.out_step).expanduser().resolve()
    out_json = pathlib.Path(args.out_json).expanduser().resolve()
    out_step.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)

    out_esp = src_step.with_name(f"{src_step.stem}_S206A仿真.esp") if not args.out_esp else pathlib.Path(args.out_esp).expanduser().resolve()

    raw = import_step(str(src_step))
    if len(raw.solids()) != 1 or not raw.is_valid:
        raise ValueError(f"Input STEP must be 1 valid solid (got {len(raw.solids())}, valid={raw.is_valid})")
    orig_vol = float(raw.volume)

    oriented, orig_axis, front_r, back_r = orient_to_lathe_x(raw, args.front_end)

    with tempfile.NamedTemporaryFile(suffix=".step", dir="/private/tmp", delete=False) as tf:
        tmp_step = pathlib.Path(tf.name)
    try:
        export_step(oriented, str(tmp_step))
        shutil.copy2(tmp_step, out_step)
    finally:
        tmp_step.unlink(missing_ok=True)

    check = import_step(str(out_step))
    if len(check.solids()) != 1 or not check.is_valid:
        raise ValueError("Round-trip STEP verification failed")
    rel_vol_err = abs(float(check.volume) - orig_vol) / max(orig_vol, 1e-9)
    if rel_vol_err > 1e-5:
        raise ValueError(f"Round-trip volume mismatch: {rel_vol_err}")

    bb = check.bounding_box()
    length = round(float(bb.size.X), 4)
    d_max = round(float(max(bb.size.Y, bb.size.Z)), 4)
    if not (-length - 0.005 <= bb.min.X and bb.max.X <= 0.005):
        raise ValueError(f"Unexpected oriented X range: [{bb.min.X}, {bb.max.X}]")

    hints = analyze_feature_hints(check)
    face_stock = float(args.face_stock if args.face_stock is not None else defaults["face_stock_mm"])
    bar_dia = float(
        args.bar_dia
        if args.bar_dia is not None
        else choose_bar_diameter(d_max, defaults["standard_bar_diameters_mm"], defaults["min_od_radial_allowance_mm"])
    )
    part_stock_len = round(length + face_stock, 3)
    stock_end_x = round(min(-100.0, -(length + 65.0)), 3)

    def resolve_op(kind: str, name: str, op_cfg: dict[str, Any]) -> dict[str, Any]:
        mode = op_cfg.get("speed_mode", mat["speed_mode"]) if args.speed_mode == "preset" else args.speed_mode
        max_rpm = int(mat["max_rpm"])
        css = int(op_cfg["css"])
        rpm = css_to_rpm(css, bar_dia, max_rpm)
        out: dict[str, Any] = {
            "kind": kind,
            "name": name,
            "tool_id": op_cfg["tool_id"],
            "speed_mode": mode,
            "css": css,
            "rpm": rpm,
            "max_rpm": max_rpm,
            "fpr": float(op_cfg["fpr"]),
        }
        if "doc" in op_cfg:
            out["doc"] = float(op_cfg["doc"])
        if kind == "lathe_rough_od":
            out["x_stock"] = float(mat["rough_x_stock"])
            out["z_stock"] = float(mat["rough_z_stock"])
            out["end_extension"] = float(mat["end_extension"])
        elif kind == "lathe_finish_od":
            out["end_extension"] = float(mat["end_extension"])
        return out

    operations: list[dict[str, Any]] = []
    if args.ops == "basic_turn":
        operations = [
            resolve_op("lathe_face", "1_端面车削", mat["face"]),
            resolve_op("lathe_rough_od", "2_粗车外圆", mat["rough_od"]),
            resolve_op("lathe_finish_od", "3_精车外圆", mat["finish_od"]),
            resolve_op("lathe_cutoff", "4_切断", mat["cutoff"]),
        ]

    job = {
        "source_step": str(src_step),
        "oriented_step": str(out_step),
        "step_win_path": to_win_unc(out_step),
        "out_esp": str(out_esp),
        "out_esp_win_path": to_win_unc(out_esp),
        "ems_win_path": to_win_unc(pathlib.Path(args.ems_path)),
        "etl_win_path": to_win_unc(pathlib.Path(args.etl_path)),
        "presets_meta": {
            "material": args.material,
            "material_label": mat["label"],
            "cutting_source": mat["source"],
        },
        "geometry": {
            "original_axis": orig_axis,
            "volume_mm3": round(float(check.volume), 3),
            "length_mm": length,
            "d_max_mm": d_max,
            "front_od_mm": round(2.0 * front_r, 3),
            "back_od_mm": round(2.0 * back_r, 3),
            "feature_hints": hints,
        },
        "stock": {
            "bar_dia_mm": bar_dia,
            "bar_radius_mm": round(bar_dia / 2.0, 4),
            "face_stock_mm": face_stock,
            "part_stock_length_mm": part_stock_len,
            "stock_end_x_mm": stock_end_x,
        },
        "operations": operations,
        "run_simulation": bool(args.run_sim) and len(operations) > 0,
        "sim_prefix": args.sim_prefix,
        "force_new": bool(args.force_new),
    }

    out_json.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"PREP_OK step={out_step} vol={job['geometry']['volume_mm3']} "
        f"L={length} Dmax={d_max} -> Bar=D{bar_dia} mat={args.material} "
        f"ops={len(operations)} pipeline={hints['recommended_pipeline']}"
    )
    if not hints["is_pure_monotonic_od"]:
        print(
            "WARNING: Complex features detected "
            f"(non_axial_planes={hints['non_axial_plane_count']}, "
            f"off_axis_cylinders={hints['off_axis_cylinder_count']}, "
            f"coaxial_bores={hints['coaxial_bore_count']}, "
            f"od_undercut_or_groove={hints['has_od_undercut_or_groove']}). "
            "Do NOT rely solely on basic 4-op OD turning; use --ops setup_only or add groove/hole/mill handlers!"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
