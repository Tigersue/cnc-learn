"""build123d CAD modeling, verification, STEP round-trip export, and 4-view rendering kit.

Recommended part script structure:
    SPEC = { ... }        # Drawing dimensions (note datum & '待确认' items)
    CHECKS = [ ... ]      # Verification rules (bbox_len, diameter_at_z, hex_af_at_z, volume)
    part = ...            # Build solid using turned_profile, hex_prism, obround_slot, cyl_hole
    res = verify(part, CHECKS)
    print(res["table"])
    if not res["all_ok"] or not res["is_valid"] or res["solid_count"] != 1:
        raise SystemExit(1)
    export_step_verified(part, out_step)
    render_views(part, out_png)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys
from typing import Any, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np

import build123d as bd
from OCP.BRep import BRep_Tool
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS


def _unwrap_shape(shape: Any) -> bd.Shape:
    if isinstance(shape, bd.BuildPart):
        return shape.part
    if isinstance(shape, bd.Shape):
        return shape
    raise TypeError(f"Unsupported shape type: {type(shape)}")


def _parse_axis(axis: str | Sequence[float]) -> bd.Vector:
    if isinstance(axis, str):
        key = axis.strip().upper()
        mapping = {
            "X": (1, 0, 0), "+X": (1, 0, 0), "-X": (-1, 0, 0),
            "Y": (0, 1, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0),
            "Z": (0, 0, 1), "+Z": (0, 0, 1), "-Z": (0, 0, -1),
        }
        if key not in mapping:
            raise ValueError(f"Unknown axis string: {axis!r}")
        return bd.Vector(*mapping[key])
    vec = bd.Vector(*axis)
    if vec.length < 1e-12:
        raise ValueError("Zero-length direction vector")
    return vec.normalized()


def turned_profile(pts: Sequence[tuple]) -> bd.Part:
    """Revolve a half-profile [(z, r), ...] 360 deg around +Z axis (in mm).

    Optional 3rd tuple item per vertex: ("chamfer", c) or ("arc", r) / ("fillet", r).
    Automatically closes start/end onto r=0 if omitted.
    """
    parsed: list[tuple[float, float, tuple[str, float] | None]] = []
    for item in pts:
        if len(item) == 2:
            z, r = float(item[0]), float(item[1])
            mod = None
        elif len(item) == 3:
            z, r = float(item[0]), float(item[1])
            mod = (str(item[2][0]).lower(), float(item[2][1])) if item[2] else None
        else:
            raise ValueError(f"Expected (z, r) or (z, r, mod), got {item!r}")
        if r < -1e-9:
            raise ValueError(f"Radius must be >= 0, got r={r} at z={z}")
        parsed.append((z, max(0.0, r), mod))

    if len(parsed) < 2:
        raise ValueError("Need at least 2 profile points")

    if parsed[0][1] > 1e-9:
        parsed.insert(0, (parsed[0][0], 0.0, None))
    if parsed[-1][1] > 1e-9:
        parsed.append((parsed[-1][0], 0.0, None))

    # Plane.XZ maps 2D (x, y) -> 3D (x, 0, y), so (r, z) becomes (r, 0, z).
    poly_pts = [(r, z) for z, r, _ in parsed]
    if math.hypot(poly_pts[0][0] - poly_pts[-1][0], poly_pts[0][1] - poly_pts[-1][1]) > 1e-9:
        poly_pts.append(poly_pts[0])

    with bd.BuildSketch(bd.Plane.XZ) as sk:
        with bd.BuildLine():
            bd.Polyline(*poly_pts)
        bd.make_face()
        for z, r, mod in parsed:
            if not mod:
                continue
            kind, val = mod
            target_v = None
            for v in sk.vertices():
                if math.hypot(v.X - r, v.Y - z) < 1e-5:
                    target_v = v
                    break
            if target_v is None:
                raise ValueError(f"Vertex ({z}, {r}) not found for {mod}")
            if kind in ("arc", "fillet"):
                bd.fillet(target_v, val)
            elif kind == "chamfer":
                bd.chamfer(target_v, val)
            else:
                raise ValueError(f"Unsupported profile modifier: {mod!r}")

    with bd.BuildPart() as bp:
        bd.add(sk.sketch)
        bd.revolve(axis=bd.Axis.Z, revolution_arc=360.0)
    return bp.part


def hex_prism(af: float, z0: float, length: float, angle_deg: float = 0.0) -> bd.Part:
    """Create a regular hexagonal prism along +Z with across-flats AF.

    At angle_deg=0, flat faces lie at y = +/- AF/2 (perpendicular to +Y).
    """
    if af <= 0 or abs(length) <= 1e-9:
        raise ValueError(f"Invalid hex_prism dimensions: af={af}, length={length}")
    z_start = min(z0, z0 + length)
    height = abs(length)
    radius = af / math.sqrt(3.0)
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY.offset(z_start)):
            bd.RegularPolygon(radius=radius, side_count=6, major_radius=True, rotation=angle_deg)
        bd.extrude(amount=height)
    return bp.part


def obround_slot(
    center: Sequence[float],
    length_total: float,
    width: float,
    depth: float,
    plane: str | bd.Plane = "XY",
    axis: str | Sequence[float] | None = None,
    angle_deg: float = 0.0,
) -> bd.Part:
    """Create an obround slot solid (center-to-center = length_total - width) extruded by depth.

    plane can be 'XY', 'XZ', 'YZ', '+/-X', '+/-Y', '+/-Z', or a build123d.Plane.
    If plane is a signed axis (e.g. '-Y'), extrudes along that direction from center.
    Override extrusion direction explicitly via `axis`.
    """
    if length_total < width:
        raise ValueError(f"length_total ({length_total}) must be >= width ({width})")
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])

    if isinstance(plane, bd.Plane):
        base_plane = bd.Plane(origin=(cx, cy, cz), x_dir=plane.x_dir, z_dir=plane.z_dir)
        extrude_dir = _parse_axis(axis) if axis is not None else plane.z_dir
    else:
        key = plane.strip().upper()
        if key in ("XY", "Z", "+Z"):
            base_plane = bd.Plane.XY
            default_dir = bd.Vector(0, 0, 1)
        elif key == "-Z":
            base_plane = bd.Plane.XY.rotated((180, 0, 0))
            default_dir = bd.Vector(0, 0, -1)
        elif key in ("XZ", "-Y"):
            base_plane = bd.Plane(origin=(0, 0, 0), x_dir=(0, 0, 1), z_dir=(0, -1, 0))
            default_dir = bd.Vector(0, -1, 0)
        elif key == "+Y":
            base_plane = bd.Plane(origin=(0, 0, 0), x_dir=(0, 0, 1), z_dir=(0, 1, 0))
            default_dir = bd.Vector(0, 1, 0)
        elif key in ("YZ", "+X"):
            base_plane = bd.Plane(origin=(0, 0, 0), x_dir=(0, 0, 1), z_dir=(1, 0, 0))
            default_dir = bd.Vector(1, 0, 0)
        elif key == "-X":
            base_plane = bd.Plane(origin=(0, 0, 0), x_dir=(0, 0, 1), z_dir=(-1, 0, 0))
            default_dir = bd.Vector(-1, 0, 0)
        else:
            raise ValueError(f"Unsupported plane: {plane!r}")
        base_plane = bd.Plane(origin=(cx, cy, cz), x_dir=base_plane.x_dir, z_dir=base_plane.z_dir)
        extrude_dir = _parse_axis(axis) if axis is not None else default_dir

    # Align extrusion with plane z_dir sign
    sign = 1.0 if extrude_dir.dot(base_plane.z_dir) >= 0 else -1.0
    with bd.BuildPart() as bp:
        with bd.BuildSketch(base_plane):
            bd.SlotOverall(length_total, width, rotation=angle_deg)
        bd.extrude(amount=sign * abs(depth))
    return bp.part


def cyl_hole(
    center: Sequence[float],
    dia: float,
    depth: float,
    axis: str | Sequence[float] = (0, 0, 1),
) -> bd.Part:
    """Create a cylinder solid starting at `center` and extending `depth` along `axis`."""
    if dia <= 0 or depth <= 0:
        raise ValueError(f"Invalid cyl_hole dimensions: dia={dia}, depth={depth}")
    dir_vec = _parse_axis(axis)
    pl = bd.Plane(origin=tuple(float(v) for v in center), z_dir=dir_vec)
    with bd.BuildPart() as bp:
        with bd.BuildSketch(pl):
            bd.Circle(dia / 2.0)
        bd.extrude(amount=depth)
    return bp.part


def _section_points_at_z(shape: bd.Shape, z: float, samples_per_edge: int = 65) -> list[tuple[float, float]]:
    try:
        sec = shape & bd.Plane.XY.offset(z)
    except Exception:
        return []
    pts: list[tuple[float, float]] = []
    edges = sec.edges() if hasattr(sec, "edges") else []
    ts = np.linspace(0.0, 1.0, samples_per_edge)
    for e in edges:
        try:
            for p in e.positions(ts):
                pts.append((float(p.X), float(p.Y)))
        except Exception:
            sp, ep = e.start_point(), e.end_point()
            pts.append((float(sp.X), float(sp.Y)))
            pts.append((float(ep.X), float(ep.Y)))
    verts = sec.vertices() if hasattr(sec, "vertices") else []
    for v in verts:
        pts.append((float(v.X), float(v.Y)))
    return pts


def _format_table(rows: list[dict[str, Any]]) -> str:
    header = "项目 | 图纸值 | 模型值 | 偏差 | 结果"
    sep = "--- | ---: | ---: | ---: | :---:"
    lines = [header, sep]
    for r in rows:
        exp_s = f"{r['expect']:.4f}" if isinstance(r["expect"], (int, float)) else str(r["expect"])
        act_s = f"{r['actual']:.4f}" if isinstance(r["actual"], (int, float)) else "EMPTY"
        diff_s = f"{r['diff']:+.4f}" if isinstance(r["diff"], (int, float)) else "-"
        lines.append(f"{r['name']} | {exp_s} | {act_s} | {diff_s} | {r['status']}")
    return "\n".join(lines)


def verify(shape: Any, checks: Sequence[dict[str, Any]] = (), tol: float = 0.01) -> dict[str, Any]:
    """Validate B-Rep topology, solid count, bbox, volume, and custom geometric checks."""
    s = _unwrap_shape(shape)
    is_valid = bool(BRepCheck_Analyzer(s.wrapped).IsValid())
    solids = s.solids()
    solid_count = len(solids)
    bb = s.bounding_box()
    bbox = {
        "xmin": float(bb.min.X), "xmax": float(bb.max.X),
        "ymin": float(bb.min.Y), "ymax": float(bb.max.Y),
        "zmin": float(bb.min.Z), "zmax": float(bb.max.Z),
    }
    volume = float(s.volume)

    results: list[dict[str, Any]] = []
    for idx, chk in enumerate(checks):
        ctype = chk["type"]
        name = chk.get("name", f"check_{idx + 1}")
        expect = float(chk["expect"])
        ctol = float(chk.get("tol", tol))
        actual: float | None = None

        if ctype == "bbox_len":
            ax = chk["axis"].lower()
            actual = bbox[f"{ax}max"] - bbox[f"{ax}min"]
        elif ctype == "bbox_min":
            ax = chk["axis"].lower()
            actual = bbox[f"{ax}min"]
        elif ctype == "bbox_max":
            ax = chk["axis"].lower()
            actual = bbox[f"{ax}max"]
        elif ctype == "volume":
            actual = volume
        elif ctype == "diameter_at_z":
            pts = _section_points_at_z(s, float(chk["z"]))
            if pts:
                actual = 2.0 * max(math.hypot(x, y) for x, y in pts)
        elif ctype == "hex_af_at_z":
            pts = _section_points_at_z(s, float(chk["z"]))
            if pts:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                actual = min(max(xs) - min(xs), max(ys) - min(ys))
        else:
            raise ValueError(f"Unknown check type: {ctype!r}")

        if actual is None:
            diff = None
            ok = False
        else:
            diff = actual - expect
            ok = abs(diff) <= ctol

        results.append({
            "name": name,
            "type": ctype,
            "expect": expect,
            "actual": actual,
            "diff": diff,
            "tol": ctol,
            "status": "OK" if ok else "NG",
        })

    all_ok = is_valid and (solid_count == 1) and all(r["status"] == "OK" for r in results)
    return {
        "is_valid": is_valid,
        "solid_count": solid_count,
        "bbox": bbox,
        "volume": volume,
        "checks": results,
        "all_ok": all_ok,
        "table": _format_table(results),
    }


def _ascii_tmp_step(out_path: pathlib.Path) -> pathlib.Path:
    digest = hashlib.sha1(str(out_path).encode("utf-8")).hexdigest()[:10]
    return pathlib.Path(f"/private/tmp/cadkit_{digest}.step")


def _read_step_shape(ascii_step_path: pathlib.Path) -> Any:
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(ascii_step_path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"STEPControl_Reader failed ({status}) on {ascii_step_path}")
    reader.TransferRoots()
    return reader.OneShape()


def _ocp_solid_count_and_volume(ocp_shape: Any) -> tuple[int, float]:
    count = 0
    exp = TopExp_Explorer(ocp_shape, TopAbs_SOLID)
    while exp.More():
        count += 1
        exp.Next()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(ocp_shape, props)
    return count, float(props.Mass())


def export_step_verified(shape: Any, out_path: str | pathlib.Path) -> pathlib.Path:
    """Write AP214 STEP to ASCII temp path, round-trip verify volume & solid count, then copy."""
    s = _unwrap_shape(shape)
    if not BRepCheck_Analyzer(s.wrapped).IsValid():
        raise RuntimeError("Refusing to export invalid B-Rep shape")

    target = pathlib.Path(out_path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_step = _ascii_tmp_step(target)

    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    writer = STEPControl_Writer()
    writer.Transfer(s.wrapped, STEPControl_AsIs)
    if writer.Write(str(tmp_step)) != IFSelect_RetDone:
        raise RuntimeError(f"STEPControl_Writer failed writing {tmp_step}")

    rt_shape = _read_step_shape(tmp_step)
    rt_solids, rt_vol = _ocp_solid_count_and_volume(rt_shape)
    orig_vol = float(s.volume)
    rel_diff = abs(rt_vol - orig_vol) / max(abs(orig_vol), 1e-12)
    if rt_solids != 1:
        raise RuntimeError(f"STEP round-trip expected 1 solid, got {rt_solids}")
    if rel_diff >= 1e-6:
        raise RuntimeError(f"STEP round-trip volume mismatch: orig={orig_vol}, rt={rt_vol}, rel={rel_diff}")

    target.write_bytes(tmp_step.read_bytes())
    return target


def _tessellate_triangles(ocp_shape: Any, lin_deflection: float = 0.05) -> np.ndarray:
    BRepMesh_IncrementalMesh(ocp_shape, lin_deflection, False, 0.3, True)
    to_face = getattr(TopoDS, "Face_s", None) or getattr(TopoDS, "Face")
    get_tri = getattr(BRep_Tool, "Triangulation_s", None) or getattr(BRep_Tool, "Triangulation")
    tris: list[list[list[float]]] = []
    exp = TopExp_Explorer(ocp_shape, TopAbs_FACE)
    while exp.More():
        face = to_face(exp.Current())
        loc = TopLoc_Location()
        mesh = get_tri(face, loc)
        if mesh is not None:
            trsf = loc.Transformation()
            rev = face.Orientation() == TopAbs_REVERSED
            for i in range(1, mesh.NbTriangles() + 1):
                t = mesh.Triangle(i)
                n1, n2, n3 = t.Get()
                if rev:
                    n2, n3 = n3, n2
                pts = []
                for idx in (n1, n2, n3):
                    p = mesh.Node(idx).Transformed(trsf)
                    pts.append([p.X(), p.Y(), p.Z()])
                tris.append(pts)
        exp.Next()
    if not tris:
        raise RuntimeError("No triangles generated during tessellation")
    return np.asarray(tris, dtype=float)


def render_views(shape: Any, png_path: str | pathlib.Path, dpi: int = 150) -> pathlib.Path:
    """Render 2x2 orthographic views (X-Z, Y-Z, X-Y, Isometric) with equal aspect ratio."""
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti SC", "STHeiti", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    s = _unwrap_shape(shape)
    tris = _tessellate_triangles(s.wrapped)
    bb = s.bounding_box()
    cx = 0.5 * (bb.min.X + bb.max.X)
    cy = 0.5 * (bb.min.Y + bb.max.Y)
    cz = 0.5 * (bb.min.Z + bb.max.Z)
    half = 0.58 * max(bb.size.X, bb.size.Y, bb.size.Z, 1.0)

    views = [
        ("正视 X-Z", 0, -90),
        ("侧视 Y-Z", 0, 0),
        ("端视 X-Y", 90, -90),
        ("等轴测 Iso", 25, -45),
    ]
    ls = LightSource(azdeg=315, altdeg=45)
    fig = plt.figure(figsize=(10, 8), dpi=dpi)
    for idx, (title, elev, azim) in enumerate(views, start=1):
        ax = fig.add_subplot(2, 2, idx, projection="3d")
        ax.set_proj_type("ortho")
        poly = Poly3DCollection(
            tris,
            facecolors="#9ecae1",
            edgecolors="#4a6b82",
            linewidths=0.08,
            shade=True,
            lightsource=ls,
        )
        ax.add_collection3d(poly)
        ax.set_xlim(cx - half, cx + half)
        ax.set_ylim(cy - half, cy + half)
        ax.set_zlim(cz - half, cz + half)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_xlabel("X")
        ax.set_ylabel("Y")
        ax.set_zlabel("Z")
        ax.set_title(title)

    out = pathlib.Path(png_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out, dpi=dpi)
    plt.close(fig)
    return out


def load_step_as_shape(step_path: str | pathlib.Path) -> bd.Shape:
    src = pathlib.Path(step_path).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"STEP file not found: {src}")
    tmp_step = _ascii_tmp_step(src)
    tmp_step.write_bytes(src.read_bytes())
    ocp_shape = _read_step_shape(tmp_step)
    return bd.Shape.cast(ocp_shape)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CAD modeling verification & rendering CLI.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ver = sub.add_parser("verify", help="Verify an existing STEP file.")
    p_ver.add_argument("--step", required=True, help="Path to STEP file.")
    p_ver.add_argument("--checks", help="JSON file containing list of check dicts.")
    p_ver.add_argument("--png", help="Optional output PNG path for 4-view render.")
    p_ver.add_argument("--tol", type=float, default=0.01, help="Default numeric tolerance (mm).")
    p_ver.add_argument("--json", action="store_true", help="Print full JSON result instead of summary.")

    args = parser.parse_args(argv)
    if args.cmd == "verify":
        shape = load_step_as_shape(args.step)
        checks = json.loads(pathlib.Path(args.checks).read_text(encoding="utf-8")) if args.checks else []
        res = verify(shape, checks, tol=args.tol)
        if args.png:
            render_views(shape, args.png)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            bb = res["bbox"]
            print(f"valid={res['is_valid']} solids={res['solid_count']} volume={res['volume']:.3f}")
            print(f"bbox: X[{bb['xmin']:.3f},{bb['xmax']:.3f}] Y[{bb['ymin']:.3f},{bb['ymax']:.3f}] Z[{bb['zmin']:.3f},{bb['zmax']:.3f}]")
            if checks:
                print(res["table"])
        return 0 if res["all_ok"] else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
