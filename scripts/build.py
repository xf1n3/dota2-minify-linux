#!/usr/bin/env python3
"""Build a wheel and sdist for dota2-minify-linux.

Usage:
    python scripts/build.py            # uses `python -m build` if available, else `uv build`
    python scripts/build.py --clean    # remove dist/ first
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", action="store_true", help="remove dist/ before building")
    args = parser.parse_args()
    dist = ROOT / "dist"
    if args.clean and dist.exists():
        shutil.rmtree(dist)
    probe = subprocess.run([sys.executable, "-m", "build", "--version"], capture_output=True)
    if probe.returncode == 0:
        cmd = [sys.executable, "-m", "build", "--outdir", "dist", "."]
    elif shutil.which("uv") is not None:
        cmd = ["uv", "build", "--out-dir", "dist"]
    else:
        print("Neither the 'build' package nor 'uv' is available.", file=sys.stderr)
        print("Install one with: sudo pacman -S python-build   (or: pacman -S uv)", file=sys.stderr)
        return 1
    print("+", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
