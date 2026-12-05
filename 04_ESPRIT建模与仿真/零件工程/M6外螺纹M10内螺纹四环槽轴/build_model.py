"""Parametric B-Rep model for M6x1.0 / M10x1.25 4-ring-groove stepped shaft.

Datum: Z = 0.000 at M6x1.0 front end face; +Z points toward M10x1.25 back end (Z = 35.000).
"""

from __future__ import annotations

import pathlib
import sys

SCRIPTS_DIR = "/Users/wanghu/.gemini/config/skills/esprit-parallels-com/scripts"
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from cadkit import export_step_verified, render_views, turned_profile, verify  # noqa: E402

SPEC = {
    "total_length": 35.000,
    "front_section_length": 11.400,
    "rear_grooved_length": 18.600,
    "main_ring_width": 5.000,
    "m6_od": 6.000,
    "m6_tip_chamfer": 1.000,
    "neck_od": 4.000,
    "neck_width": 2.000,
    "cone_end_od": 6.770,
    "cone_angle_deg": 45.0,  # 225° - 180° = 45° half-angle
    "flange_d13_od": 13.000,
    "flange_d13_len": 1.130,
    "main_od": 16.000,
    "main_chamfer": 0.300,
    "groove_od": 12.000,
    "groove_width": 2.500,
    "rib_width": 2.500,
    "rear_flange_width": 1.100,
    "edge_fillet_r": 0.500,  # R0.50 * 9
    "m10_tap_drill_dia": 8.800,  # Standard M10x1.25 tap drill (10 - 1.25 -> 8.75..8.80)
    "m10_depth": 10.000,
    "m10_chamfer": 0.800,
}

# Axial Z stations from front M6 tip (Z=0) to back M10 end (Z=35.0)
z_c1_end = SPEC["m6_tip_chamfer"]  # 1.000
z_d13_end = SPEC["front_section_length"]  # 11.400
z_d13_start = z_d13_end - SPEC["flange_d13_len"]  # 10.270
cone_dz = (SPEC["cone_end_od"] - SPEC["neck_od"]) / 2.0  # 1.385 (45 deg)
z_neck_end = z_d13_start - cone_dz  # 8.885
z_neck_start = z_neck_end - SPEC["neck_width"]  # 6.885
bevel_dz = (SPEC["m6_od"] - SPEC["neck_od"]) / 2.0  # 1.000 (45 deg)
z_m6_end = z_neck_start - bevel_dz  # 5.885

z_main_end = z_d13_end + SPEC["main_ring_width"]  # 16.400
z_g1_end = z_main_end + SPEC["groove_width"]  # 18.900
z_r1_end = z_g1_end + SPEC["rib_width"]  # 21.400
z_g2_end = z_r1_end + SPEC["groove_width"]  # 23.900
z_r2_end = z_g2_end + SPEC["rib_width"]  # 26.400
z_g3_end = z_r2_end + SPEC["groove_width"]  # 28.900
z_r3_end = z_g3_end + SPEC["rib_width"]  # 31.400
z_g4_end = z_r3_end + SPEC["groove_width"]  # 33.900
z_back = SPEC["total_length"]  # 35.000 (33.900 + 1.100)

r_m6 = SPEC["m6_od"] / 2.0
r_neck = SPEC["neck_od"] / 2.0
r_cone_end = SPEC["cone_end_od"] / 2.0
r_d13 = SPEC["flange_d13_od"] / 2.0
r_d16 = SPEC["main_od"] / 2.0
r_d12 = SPEC["groove_od"] / 2.0
r_bore = SPEC["m10_tap_drill_dia"] / 2.0
r_bore_cs = r_bore + SPEC["m10_chamfer"]
z_bore_bottom = z_back - SPEC["m10_depth"]  # 25.000
z_bore_cs_start = z_back - SPEC["m10_chamfer"]  # 34.200
r_fil = SPEC["edge_fillet_r"]

profile_pts = [
    (0.000, 0.000),
    (0.000, r_neck),
    (z_c1_end, r_m6),
    (z_m6_end, r_m6),
    (z_neck_start, r_neck),
    (z_neck_end, r_neck),
    (z_d13_start, r_cone_end),
    (z_d13_start, r_d13, ("fillet", r_fil)),   # R0.50 #9
    (z_d13_end, r_d13),
    (z_d13_end, r_d16, ("chamfer", SPEC["main_chamfer"])),
    (z_main_end, r_d16, ("fillet", r_fil)),    # R0.50 #8
    (z_main_end, r_d12),
    (z_g1_end, r_d12),
    (z_g1_end, r_d16, ("fillet", r_fil)),      # R0.50 #7
    (z_r1_end, r_d16, ("fillet", r_fil)),      # R0.50 #6
    (z_r1_end, r_d12),
    (z_g2_end, r_d12),
    (z_g2_end, r_d16, ("fillet", r_fil)),      # R0.50 #5
    (z_r2_end, r_d16, ("fillet", r_fil)),      # R0.50 #4
    (z_r2_end, r_d12),
    (z_g3_end, r_d12),
    (z_g3_end, r_d16, ("fillet", r_fil)),      # R0.50 #3
    (z_r3_end, r_d16, ("fillet", r_fil)),      # R0.50 #2
    (z_r3_end, r_d12),
    (z_g4_end, r_d12),
    (z_g4_end, r_d16, ("fillet", r_fil)),      # R0.50 #1
    (z_back, r_d16),
    (z_back, r_bore_cs),
    (z_bore_cs_start, r_bore),
    (z_bore_bottom, r_bore),
    (z_bore_bottom, 0.000),
]

part = turned_profile(profile_pts)

CHECKS = [
    {"name": "总长 Z", "type": "bbox_len", "axis": "Z", "expect": 35.000},
    {"name": "最大外径 X", "type": "bbox_len", "axis": "X", "expect": 16.000},
    {"name": "最大外径 Y", "type": "bbox_len", "axis": "Y", "expect": 16.000},
    {"name": "M6大径(Z3.5)", "type": "diameter_at_z", "z": 3.500, "expect": 6.000},
    {"name": "退刀槽径(Z7.885)", "type": "diameter_at_z", "z": 7.885, "expect": 4.000},
    {"name": "Ø13台阶(Z10.8)", "type": "diameter_at_z", "z": 10.800, "expect": 13.000},
    {"name": "主环外径(Z14.0)", "type": "diameter_at_z", "z": 14.000, "expect": 16.000},
    {"name": "环槽1底径(Z17.65)", "type": "diameter_at_z", "z": 17.650, "expect": 12.000},
    {"name": "凸筋1外径(Z20.15)", "type": "diameter_at_z", "z": 20.150, "expect": 16.000},
    {"name": "环槽3底径(Z27.65)", "type": "diameter_at_z", "z": 27.650, "expect": 12.000},
    {"name": "后端法兰(Z34.5)", "type": "diameter_at_z", "z": 34.500, "expect": 16.000},
]


def main() -> int:
    here = pathlib.Path(__file__).resolve().parent
    out_step = here / "M6外螺纹M10内螺纹四环槽轴.step"
    out_png = here / "M6外螺纹M10内螺纹四环槽轴_四视图校验.png"

    res = verify(part, CHECKS)
    print(f"valid={res['is_valid']} solids={res['solid_count']} volume={res['volume']:.3f}")
    print(res["table"])
    if not res["all_ok"]:
        raise SystemExit(1)

    export_step_verified(part, out_step)
    render_views(part, out_png)
    print(f"STEP_OK={out_step}")
    print(f"PNG_OK={out_png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
