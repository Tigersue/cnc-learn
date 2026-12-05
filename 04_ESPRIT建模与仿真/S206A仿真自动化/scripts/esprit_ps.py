"""Run short PowerShell/COM snippets in Parallels Windows 11 VM (32-bit by default)."""

import argparse
import base64
import os
import pathlib
import subprocess
import sys

PS32 = r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe"
PS64 = "powershell.exe"
STAGING_DIR = pathlib.Path.home() / "Documents" / "esprit_agent_tmp"


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute PowerShell in Parallels Windows 11.")
    parser.add_argument("script", nargs="?", help="Short PowerShell script (< 2 KB recommended).")
    parser.add_argument("--file", dest="file_path", help="Local .ps1 file to stage via ~/Documents/esprit_agent_tmp/ and run.")
    parser.add_argument("--vm", default="Windows 11", help="Parallels VM name.")
    parser.add_argument("--timeout", type=int, default=25, help="Command timeout in seconds.")
    parser.add_argument("--64", dest="use_64", action="store_true", help="Use 64-bit PowerShell instead of 32-bit.")
    args = parser.parse_args()

    if bool(args.script) == bool(args.file_path):
        parser.error("Provide exactly one of positional 'script' or '--file'.")

    if args.file_path:
        src = pathlib.Path(args.file_path).expanduser().resolve()
        if not src.is_file():
            raise FileNotFoundError(f"PowerShell script not found: {src}")
        STAGING_DIR.mkdir(parents=True, exist_ok=True)
        staged = STAGING_DIR / src.name
        staged.write_bytes(src.read_text(encoding="utf-8").encode("utf-8-sig"))
        win_path = rf"\\Mac\Home\Documents\esprit_agent_tmp\{src.name}"
        payload = f"iex (([IO.File]::ReadAllText('{win_path}',[Text.Encoding]::UTF8)).TrimStart([char]0xFEFF))"
    else:
        payload = args.script

    ps_exe = PS64 if args.use_64 else os.environ.get("ES_PS_EXE", PS32)
    full_script = (
        "$ErrorActionPreference = 'Stop'; "
        "$ProgressPreference = 'SilentlyContinue'; "
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
        + payload
    )
    encoded = base64.b64encode(full_script.encode("utf-16le")).decode("ascii")
    cmd = [
        "prlctl", "exec", args.vm, "--current-user",
        ps_exe, "-NoLogo", "-NoProfile", "-NonInteractive", "-Sta", "-EncodedCommand", encoded,
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, timeout=args.timeout, check=False)
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
