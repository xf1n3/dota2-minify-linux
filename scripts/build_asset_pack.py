#!/usr/bin/env python3
"""Build the optional `builtin-mod-assets.tar.gz` release asset.

The repository intentionally does not vendor Valve-derived compiled game assets.
Six built-in mods (Dark Terrain, Tree Mod, Remove River, Revert Ping Sounds,
Show NetWorth, Repopulate Unit Query HUD) instead declare an asset_pack.json
and fetch their binary files on first use. The first mirror is this project's
`assets-v1` GitHub release asset created by this script; the second mirror is
the upstream GPL repository tarball.

Usage:
    python scripts/build_asset_pack.py [--upstream-url URL] [--out dist/builtin-mod-assets.tar.gz]

The script downloads the upstream repository tarball, keeps only the `files/`
directories of those six mods (plus their preview/notes metadata is NOT
included - previews in this repo are original), and writes a tar.gz with paths
like `mods/<Mod Name>/files/...` that helper.ensure_mod_asset_pack() can read.
"""

import argparse
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = "https://codeload.github.com/Egezenn/dota2-minify/tar.gz/refs/heads/main"
ASSET_MODS = [
    "Dark Terrain",
    "Tree Mod",
    "Remove River",
    "Revert Ping Sounds",
    "Show NetWorth",
    "Repopulate Unit Query HUD",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upstream-url", default=UPSTREAM)
    parser.add_argument("--out", default=str(ROOT / "dist" / "builtin-mod-assets.tar.gz"))
    args = parser.parse_args()

    print("downloading", args.upstream_url)
    request = urllib.request.Request(args.upstream_url, headers={"User-Agent": "dota2-minify-linux-asset-pack"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            source_bytes = response.read()
    except Exception as exc:
        print(f"failed to download upstream repository: {exc}", file=sys.stderr)
        return 1
    print(f"downloaded {len(source_bytes) / (1024 * 1024):.1f} MiB")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    total = 0
    with tarfile.open(out_path, "w:gz") as out_tar:
        with tarfile.open(fileobj=io.BytesIO(source_bytes), mode="r:gz") as src_tar:
            for member in src_tar:
                if not member.isfile():
                    continue
                name = member.name.replace("\\", "/")
                for mod in ASSET_MODS:
                    marker = f"/mods/{mod}/files/"
                    idx = name.find(marker)
                    if idx == -1:
                        continue
                    rel = name[idx + len(marker) :]
                    arcname = f"mods/{mod}/files/{rel}"
                    extracted = src_tar.extractfile(member)
                    if extracted is None:
                        continue
                    data = extracted.read()
                    info = tarfile.TarInfo(arcname)
                    info.size = len(data)
                    info.mtime = member.mtime
                    out_tar.addfile(info, io.BytesIO(data))
                    count += 1
                    total += len(data)
                    break
    if not count:
        print("no files matched the upstream mod folders; nothing written", file=sys.stderr)
        out_path.unlink(missing_ok=True)
        return 1
    print(f"wrote {out_path} ({count} files, {total / (1024 * 1024):.1f} MiB uncompressed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
