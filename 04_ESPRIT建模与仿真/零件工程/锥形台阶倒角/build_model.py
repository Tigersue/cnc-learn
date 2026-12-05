"""Build and verify the 3D B-Rep STEP model for 锥形台阶倒角.

Datum & Coordinate Convention:
    - Axisymmetric revolved solid around +Z (in mm).
    - Z = 0.00 at the small-end (Ø6) front end face; +Z extends toward the large-end (Ø16) face at Z = 35.00.
    - Axial span breakdown from Z0:
        1.45 (Ø6 end + R0.60) + 9.55 (C1 + Ø8) + 6.00 (0.24x45° bevel + taper to Ø12)
        + 10.00 (Ø12 + concave R0.50) + 8.00 (convex R0.50 + Ø16) = 35.00 mm.
    - Note on Ø9.56 -> Ø9.08 transition:
        No explicit C/R annotation is printed on the drawing for the taper small-end edge;
        modeled as a 0.24 x 45° bevel (Z=11.00 Ø9.08 -> Z=11.24 Ø9.56), giving a taper
        half-angle of 11.96° (total included angle 23.92°) to Ø12 at Z=17.00.
"""

from __future__ import annotations

import math
import pathlib
import sys

CADKIT_DIR = pathlib.Path("/Users/wanghu/.gemini/config/skills/esprit-parallels-com/scripts")
sys.path.insert(0, str(CADKIT_DIR))
import cadkit  # noqa: E402

SPEC = {
    "total_length": 35.00,
    "small_end_dia": 6.00,
    "small_end_fillet_r": 0.60,
    "small_end_to_c1_z": 1.45,
    "c1_chamfer": 1.00,
    "step_d8_dia": 8.00,
    "step_d8_span": 9.55,          # Z=1.45 to Z=11.00
    "taper_step_dia": 9.08,        # Vertical shoulder top at Z=11.00
    "taper_start_dia": 9.56,       # Taper small-end diameter after 0.24x45° bevel (Z=11.24)
    "taper_bevel_axial": 0.24,     # (9.56 - 9.08) / 2 = 0.24 mm (45° bevel)
    "taper_total_span": 6.00,      # Z=11.00 to Z=17.00
    "mid_dia": 12.00,
    "mid_len": 10.00,              # Z=17.00 to Z=27.00
    "shoulder_inner_fillet_r": 0.50,
    "shoulder_outer_fillet_r": 0.50,
    "large_dia": 16.00,
    "large_len": 8.00,             # Z=27.00 to Z=35.00
}


def _frustum_vol(r1: float, r2: float, length: float) -> float:
    return (math.pi * length / 3.0) * (r1 * r1 + r1 * r2 + r2 * r2)


def _convex_fillet_vol(r_center: float, fillet_r: float) -> float:
    return math.pi * (
        r_center * r_center * fillet_r
        + 2.0 * r_center * (math.pi * fillet_r * fillet_r / 4.0)
        + (2.0 / 3.0) * (fillet_r ** 3)
    )


def _concave_fillet_vol(r_center: float, fillet_r: float) -> float:
    return math.pi * (
        r_center * r_center * fillet_r
        - 2.0 * r_center * (math.pi * fillet_r * fillet_r / 4.0)
        + (2.0 / 3.0) * (fillet_r ** 3)
    )


Z_D8_END = SPEC["small_end_to_c1_z"] + SPEC["step_d8_span"]            # 11.00
Z_TAPER_START = Z_D8_END + SPEC["taper_bevel_axial"]                   # 11.24
Z_TAPER_END = Z_D8_END + SPEC["taper_total_span"]                      # 17.00
Z_SHOULDER = Z_TAPER_END + SPEC["mid_len"]                             # 27.00
Z_END = SPEC["total_length"]                                           # 35.00

R_D6 = SPEC["small_end_dia"] / 2.0                                     # 3.00
R_D8 = SPEC["step_d8_dia"] / 2.0                                       # 4.00
R_TAPER_STEP = SPEC["taper_step_dia"] / 2.0                            # 4.54
R_TAPER_START = SPEC["taper_start_dia"] / 2.0                          # 4.78
R_D12 = SPEC["mid_dia"] / 2.0                                          # 6.00
R_D16 = SPEC["large_dia"] / 2.0                                        # 8.00

EXPECTED_VOLUME = (
    _convex_fillet_vol(R_D6 - SPEC["small_end_fillet_r"], SPEC["small_end_fillet_r"])
    + _frustum_vol(R_D6, R_D6, SPEC["small_end_to_c1_z"] - SPEC["small_end_fillet_r"])
    + _frustum_vol(R_D6, R_D8, SPEC["c1_chamfer"])
    + _frustum_vol(R_D8, R_D8, Z_D8_END - (SPEC["small_end_to_c1_z"] + SPEC["c1_chamfer"]))
    + _frustum_vol(R_TAPER_STEP, R_TAPER_START, SPEC["taper_bevel_axial"])
    + _frustum_vol(R_TAPER_START, R_D12, Z_TAPER_END - Z_TAPER_START)
    + _frustum_vol(R_D12, R_D12, Z_SHOULDER - Z_TAPER_END - SPEC["shoulder_inner_fillet_r"])
    + _concave_fillet_vol(R_D12 + SPEC["shoulder_inner_fillet_r"], SPEC["shoulder_inner_fillet_r"])
    + _convex_fillet_vol(R_D16 - SPEC["shoulder_outer_fillet_r"], SPEC["shoulder_outer_fillet_r"])
    + _frustum_vol(R_D16, R_D16, Z_END - Z_SHOULDER - SPEC["shoulder_outer_fillet_r"])
)

CHECKS = [
    {"name": "总长 Z", "type": "bbox_len", "axis": "z", "expect": SPEC["total_length"]},
    {"name": "X 包围盒宽度 (Ø16)", "type": "bbox_len", "axis": "x", "expect": SPEC["large_dia"]},
    {"name": "Y 包围盒宽度 (Ø16)", "type": "bbox_len", "axis": "y", "expect": SPEC["large_dia"]},
    {"name": "Z 起点 (小端端面)", "type": "bbox_min", "axis": "z", "expect": 0.00},
    {"name": "Z 终点 (大端端面)", "type": "bbox_max", "axis": "z", "expect": SPEC["total_length"]},
    {"name": "小端外径 Ø6 (Z=1.00)", "type": "diameter_at_z", "z": 1.00, "expect": SPEC["small_end_dia"]},
    {"name": "C1 倒角中点直径 (Z=1.95)", "type": "diameter_at_z", "z": 1.95, "expect": 7.00},
    {"name": "台阶外径 Ø8 (Z=6.00)", "type": "diameter_at_z", "z": 6.00, "expect": SPEC["step_d8_dia"]},
    {"name": "锥前小斜肩中点 (Z=11.12)", "type": "diameter_at_z", "z": 11.12, "expect": 9.32},
    {"name": "锥面小端起径 Ø9.56 (Z=11.24)", "type": "diameter_at_z", "z": Z_TAPER_START, "expect": SPEC["taper_start_dia"]},
    {"name": "锥面中点直径 (Z=14.12)", "type": "diameter_at_z", "z": 14.12, "expect": 10.78},
    {"name": "中段外径 Ø12 (Z=22.00)", "type": "diameter_at_z", "z": 22.00, "expect": SPEC["mid_dia"]},
    {"name": "大端外径 Ø16 (Z=31.00)", "type": "diameter_at_z", "z": 31.00, "expect": SPEC["large_dia"]},
    {"name": "理论体积 (mm^3)", "type": "volume", "expect": EXPECTED_VOLUME, "tol": 0.05},
]


def build_part():
    profile = [
        (0.00, 0.00),
        (0.00, R_D6, ("fillet", SPEC["small_end_fillet_r"])),
        (SPEC["small_end_to_c1_z"], R_D6),
        (SPEC["small_end_to_c1_z"] + SPEC["c1_chamfer"], R_D8),
        (Z_D8_END, R_D8),
        (Z_D8_END, R_TAPER_STEP),
        (Z_TAPER_START, R_TAPER_START),
        (Z_TAPER_END, R_D12),
        (Z_SHOULDER, R_D12),
        (Z_SHOULDER, R_D16),
        (Z_END, R_D16),
        (Z_END, 0.00),
    ]
    part = cadkit.turned_profile(profile)
    # Apply R0.50 fillets at Z=27.00 shoulder (cadkit.turned_profile only matches z=0 modifiers).
    inner_edge = [
        e for e in part.edges()
        if abs(e.center().Z - Z_SHOULDER) < 1e-4 and abs(e.radius - R_D12) < 1e-4
    ]
    outer_edge = [
        e for e in part.edges()
        if abs(e.center().Z - Z_SHOULDER) < 1e-4 and abs(e.radius - R_D16) < 1e-4
    ]
    part = part.fillet(SPEC["shoulder_inner_fillet_r"], inner_edge)
    part = part.fillet(SPEC["shoulder_outer_fillet_r"], outer_edge)
    return part


def main() -> int:
    part = build_part()
    res = cadkit.verify(part, CHECKS)
    print(f"valid={res['is_valid']} solids={res['solid_count']} volume={res['volume']:.4f}")
    print(res["table"])
    if not res["all_ok"]:
        return 1

    part_dir = pathlib.Path(__file__).resolve().parent
    out_step_ws = part_dir / "锥形台阶倒角.step"
    out_step_shared = pathlib.Path("/Users/wanghu/Documents/ChatGPT/加工工序学习/output/锥形台阶倒角.step")
    out_png = part_dir / "锥形台阶倒角_四视图校验.png"

    cadkit.export_step_verified(part, out_step_ws)
    cadkit.export_step_verified(part, out_step_shared)
    cadkit.render_views(part, out_png)

    print(f"STEP exported (round-trip verified): {out_step_ws}")
    print(f"STEP exported (round-trip verified): {out_step_shared}")
    print(f"Preview rendered: {out_png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
