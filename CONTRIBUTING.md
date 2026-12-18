# contributing

thanks for wanting to help with dota2-minify-linux. it is a clean-room linux rebuild of dota2-minify so keep these in mind:

- write your own code, copy and assets. do not paste code or screenshots from the upstream repository, its website or other projects
- keep the modding api compatible with the classic minify layout (`manifest.json`, `blacklist.txt`, `styling.css`, `xml.json`, `replacer.json`, `remap.json`, `script*.py`, `files/`, `files_uncompiled/`). community mods and plugins expect `core`, `patch`, `helper`, `conditions`, `ui` and `plugins` imports to work
- anything that needs internet (updates, catalogues, asset packs) must fail softly and leave the app usable offline

## dev setup

```bash
git clone https://github.com/xf1n3/dota2-minify-linux
cd dota2-minify-linux
python3 -m venv --system-site-packages .venv
uv pip install --python .venv/bin/python -e ".[dev]"
# or: .venv/bin/python -m pip install -e ".[dev]"
```

run from source with `./dota2-minify-linux` or `.venv/bin/python -m minify_linux`. on arch you can install the optional runtime packages from the README (`python-pywebview`, `python-gobject`, `webkit2gtk-4.1`, `ripgrep`, `wine`, ...)

## checks before a pr

```bash
.venv/bin/python -m pytest -q          # unit + integration tests
bash scripts/precommit.sh              # unit tests + e2e when e2e deps are installed
```

end-to-end tests use playwright against a fake Steam + Dota 2 fixture (`e2e/support/fake_dota.py`), so they never touch your real game:

```bash
cd e2e
npm install
npx playwright test
```

by default the e2e config uses `/usr/bin/chromium`; set `CHROMIUM_PATH=/path/to/chrome` or run `npx playwright install chromium` to use playwright's own browser

## regenerating bundled assets

- `scripts/generate_builtin_mods.py` regenerates the 35 built-in mod folders in `minify_linux/assets/mods` (manifests, notes, CSS/blacklists, scripts, generated preview cards)
- `scripts/gen_brand_assets.py` regenerates logo/icon/favicon (needs Pillow)
- `scripts/build.py --clean` builds wheel + sdist in `dist/`
- `scripts/build_asset_pack.py` builds the optional `builtin-mod-assets.tar.gz` release asset for the six compiled-asset mods. the app fetches it from the latest release and falls back to the upstream GPL repo tarball

## style

- python: ruff with the config in `pyproject.toml` (line length 120, imports sorted)
- ui: no build step, plain classic scripts + CSS variables from the theme contract. keep new colours in `themes/*.css` tokens or `styles.css` structural variables
- when adding a built-in mod, update `scripts/generate_builtin_mods.py` and rerun it instead of editing generated mod folders by hand

## reporting bugs

open an issue with the debug zip from the header bug button (`dota2-minify-linux_debug_*.zip`) or the output of `dota2-minify-linux doctor`, plus what you clicked, what you expected and what happened. mods and plugins can run python — never attach random mods/plugins you downloaded from strangers without saying so
