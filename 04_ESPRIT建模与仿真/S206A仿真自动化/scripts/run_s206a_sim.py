#!/usr/bin/env python3
"""One-click orchestrator: prep STEP -> build S206A ESPRIT .esp -> run simulation & export PNG previews."""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

CAD_PY = pathlib.Path.home() / ".venvs" / "cad" / "bin" / "python"
SKILL_SCRIPTS = pathlib.Path(__file__).resolve().parent
STAGING_DIR = pathlib.Path.home() / "Documents" / "esprit_agent_tmp"


def main() -> int:
    parser = argparse.ArgumentParser(description="One-click Tsugami S206A turning + ESPRIT 2019 simulation.")
    parser.add_argument("--step", required=True, help="Input .step path.")
    parser.add_argument("--material", default="POM", help="POM | S45C | SUM | Brass | Aluminum | SUS304")
    parser.add_argument("--bar-dia", type=float, default=None, help="Override bar diameter (mm).")
    parser.add_argument("--face-stock", type=float, default=None, help="Front facing stock allowance (mm).")
    parser.add_argument("--front-end", choices=["auto", "min", "max", "keep"], default="auto")
    parser.add_argument("--ops", choices=["basic_turn", "setup_only"], default="basic_turn")
    parser.add_argument("--speed-mode", choices=["preset", "CSS", "RPM"], default="preset")
    parser.add_argument("--out-esp", default="", help="Output .esp path.")
    parser.add_argument("--simulate", action="store_true", help="Run GenerateImages simulation & convert PNGs.")
    parser.add_argument("--preview-dir", default="/private/tmp/esprit_sim_preview", help="Local PNG output folder.")
    parser.add_argument("--sim-prefix", default="s206a", help="Frame filename prefix.")
    parser.add_argument("--timeout", type=int, default=180, help="ESPRIT PowerShell timeout (s).")
    parser.add_argument("--force-new", action="store_true", help="Allow replacing unsaved open ESPRIT doc.")
    args = parser.parse_args()

    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    staged_step = STAGING_DIR / "s206a_part_lathe.step"
    staged_json = STAGING_DIR / "s206a_job.json"

    prep_cmd = [
        str(CAD_PY),
        str(SKILL_SCRIPTS / "prep_lathe_step.py"),
        "--step", args.step,
        "--out-step", str(staged_step),
        "--out-json", str(staged_json),
        "--material", args.material,
        "--front-end", args.front_end,
        "--ops", args.ops,
        "--speed-mode", args.speed_mode,
        "--sim-prefix", args.sim_prefix,
    ]
    if args.bar_dia is not None:
        prep_cmd.extend(["--bar-dia", str(args.bar_dia)])
    if args.face_stock is not None:
        prep_cmd.extend(["--face-stock", str(args.face_stock)])
    if args.out_esp:
        prep_cmd.extend(["--out-esp", args.out_esp])
    if args.simulate and args.ops == "setup_only":
        print("Note: --ops setup_only skips simulation frame export (0 operations yet).")
    elif args.simulate:
        prep_cmd.append("--run-sim")
    if args.force_new:
        prep_cmd.append("--force-new")

    print("==> Step 1: Preparing oriented STEP and Tsugami cutting spec...")
    subprocess.run(prep_cmd, check=True)

    print("==> Step 2: Building S206A ESPRIT document & running COM workflow...")
    ps_cmd = [
        sys.executable,
        str(SKILL_SCRIPTS / "esprit_ps.py"),
        "--file", str(SKILL_SCRIPTS / "esprit_s206a_turn_sim.ps1"),
        "--timeout", str(args.timeout),
    ]
    subprocess.run(ps_cmd, check=True)

    if args.simulate and args.ops != "setup_only":
        print("==> Step 3: Converting BMP simulation frames to PNG...")
        preview_dir = pathlib.Path(args.preview_dir)
        preview_dir.mkdir(parents=True, exist_ok=True)
        conv_code = (
            "import pathlib; from PIL import Image; "
            f"src=pathlib.Path({str(STAGING_DIR)!r}); dst=pathlib.Path({str(preview_dir)!r}); "
            f"files=sorted(src.glob({(args.sim_prefix + '*.bmp')!r})); "
            "[Image.open(p).save(dst/(p.stem+'.png')) or print('PNG:', dst/(p.stem+'.png')) for p in files]"
        )
        subprocess.run([str(CAD_PY), "-c", conv_code], check=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
