# dota2-minify-linux

dota 2 mod patcher & toolkit rebuilt for arch linux (made with ai). same idea as the original [dota2-minify](https://github.com/Egezenn/dota2-minify) but rewritten from scratch as a clean-room linux port with a webview ui, a full cli, all 36 built-in mods, plugins and themes

it packs everything into a single `pak66_dir.vpk` inside your selected language folder (for example `game/dota_dutch` or `game/dota_russian`), never touches the original game archives, and uninstalls cleanly

## what it does

- patches mods into one `pak66_dir.vpk` (chunked or single-file), cleanly reversible
- 36 built-in mods: fps/particle optimizations, muted ambience, custom background image/video, custom fonts, custom hero grids, opendotaguides builds, hud tools and more
- full modding engine: `blacklist.txt` blank placeholders, `styling.css` css injection, `xml.json` declarative panorama edits, `replacer.json`, `remap.json`, drop-in `.vpk` mods, lifecycle python scripts, dependencies, conflicts and per-mod settings
- plugin support: bundled **Community** registry browser and **D2PFX** cosmetic catalogue browser, plus custom plugins and themes
- gui (native webview, or `--host` browser app window for wayland/gtk problems) and cli
- english, russian, spanish, turkish and ukrainian interface, light/dark themes and community theme support
- arch-friendly: automatic steam library detection, xdg data folders, wine-backed `resourcecompiler`, auto `prelaunch` re-patching when dota 2 updates

![mods screen](docs/assets/screenshot-mods.png)

## what you need first

- arch linux (endeavour, cachyos, manjaro and other arch-based distros should work too)
- steam + dota 2 installed (native steam, `~/.steam/steam` and the flatpak path are detected automatically)
- `python` (3.11 or newer) and these arch packages:

```bash
sudo pacman -S --needed python python-defusedxml python-psutil python-requests python-typer \
  python-vdf python-pywebview python-gobject python-cairo webkit2gtk-4.1 gtk3 ripgrep xdg-utils \
  python-hatchling
```

optional tools (you only need the ones for features you use):

| package | what it is for |
| --- | --- |
| `wine` | needed to run dota 2's `resourcecompiler.exe` for hud/css/xml mods |
| `ffmpeg` | convert custom background video (mp4 -> webm) |
| `imagemagick` | convert custom background image (jpg/webp -> png) |
| `zenity` | native file picker fallback when using `--host` |
| `chromium` | app window for `--host` mode (any chromium based browser works) |

```bash
sudo pacman -S --needed wine ffmpeg imagemagick zenity chromium
```

## install

pick one of the three options below. option 1 is the easiest and needs no sudo (after installing the packages above)

### option 1: per-user installer (recommended)

```bash
git clone https://github.com/xf1n3/dota2-minify-linux
cd dota2-minify-linux
./scripts/install.sh
```

what the script does:

- copies the app to `~/.local/share/dota2-minify-linux-app` and creates a private virtualenv there (with `--system-site-packages`, so pacman packages are reused and the install works offline)
- installs the launcher to `~/.local/bin/dota2-minify-linux`
- installs the desktop entry and icon so it shows up in your app launcher
- your mods, settings, cache and logs live in `~/.local/share/dota2-minify-linux`

if `~/.local/bin` is not in your `PATH`, add this to `~/.bashrc` or `~/.zshrc`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

then run it:

```bash
dota2-minify-linux
```

to remove the app later: `./scripts/uninstall.sh` (your mods/config stay), or `./scripts/uninstall.sh --purge` to delete the data folder too

### option 2: system-wide arch package (PKGBUILD / AUR style)

from a checkout (needs the `makedepends` from the PKGBUILD, `makepkg` fetches the git tag):

```bash
git clone https://github.com/xf1n3/dota2-minify-linux
cd dota2-minify-linux
makepkg -si
```

or if the package is published on the AUR:

```bash
yay -S dota2-minify-linux
```

this installs `/usr/bin/dota2-minify-linux`, the desktop entry, the icon and the license file. your data still goes to `~/.local/share/dota2-minify-linux`

### option 3: running from source (development)

```bash
git clone https://github.com/xf1n3/dota2-minify-linux
cd dota2-minify-linux
python3 -m venv --system-site-packages venv
source venv/bin/activate
pip install -e .
./dota2-minify-linux
```

or with `uv`:

```bash
uv venv --system-site-packages .venv
uv pip install --python .venv/bin/python -e .
./dota2-minify-linux
```

both `python3 -m minify_linux` and `./dota2-minify-linux` work

## first run

run `dota2-minify-linux` or `dota2-minify-linux doctor` to check everything:

```
dota2-minify-linux 2.0.2
data home:      /home/you/.local/share/dota2-minify-linux
steam root:     /home/you/.local/share/Steam
steam library:  /home/you/.local/share/Steam
dota pak:       .../dota 2 beta/game/dota/pak01_dir.vpk (found)
wine:           /usr/bin/wine (needed with workshop tools)
workshop tools: not installed
steam accounts: YourName (123456789)
```

on the first launch the app:

1. copies the built-in mods, themes and plugin assets into `~/.local/share/dota2-minify-linux`
2. picks light or dark theme based on your system (you can change it in settings)
3. may ask to download the workshop toolkit (~70 mb). it is needed for hud/css/xml mods (they show as "needs workshop tools" and are grayed out until then). click **later** if you only use performance/sound/blacklist mods, or **download toolkit** to get it. `wine` is required to use it on linux

basic flow:

1. open the **Mods** tab, search and tick the mods you want. click **Details** to read notes and inspect the mod files
2. press **PATCH** (the terminal tab opens and shows progress)
3. the app builds `pak66_dir.vpk` in the right language folder and updates your dota 2 launch option automatically (it may restart steam once)
4. if something looks wrong, press **UNINSTALL** to remove every pak the app created

> mods with a lock badge need workshop tools (hud/css/xml). compiled-asset mods like dark terrain, tree mod, remove river, revert ping sounds, show networth and repopulate unit query hud download their binary game assets on first patch (from the project asset pack, with the upstream gpl repo as fallback) and cache them locally

## running permanently and stable use

the patcher is on-demand, so "permanent" means: install it once, let steam call it before every dota 2 launch, and it keeps your mods working after every dota 2 update

### step 1: install with option 1 or 2 above

that gives you a permanent launcher: `dota2-minify-linux` for cli/prelaunch and `dota2-minify-linux` in your desktop app launcher

### step 2: turn on automatic re-patching

open **Settings** and enable:

- **Re-patch automatically when Dota 2 launches** (`patch_on_launch`)
- keep **Manage the Dota 2 language launch option** (`fix_options`) enabled (default)

press **PATCH** once while those are enabled. the app writes this into your dota 2 launch options:

```
bash -c "/home/you/.local/bin/dota2-minify-linux prelaunch" && <your original launch options>
```

for example if your launch options were `gamemoderun %command% -vulkan -novid`, they become:

```
bash -c "/home/you/.local/bin/dota2-minify-linux prelaunch" && gamemoderun %command% -vulkan -novid
```

your `gamemoderun`, prime offload env vars and game arguments stay in place. if you installed from the PKGBUILD, `/usr/bin/dota2-minify-linux` is used instead

what happens on every dota 2 launch:

1. steam runs `dota2-minify-linux prelaunch` before the game
2. it reads `steamapps/common/dota 2 beta/game/dota/steam.inf` and compares it with its cached copy
3. if dota 2 updated (or this is the first run), it re-patches all enabled mods automatically, then launches the game
4. if nothing changed, it skips the patch in under a second, runs prelaunch scripts (for example guides/grids update checks), and launches the game
5. if steam already runs the game, close dota 2 first — the patcher refuses to build while `dota2` is running

you do not need to keep any background service running. if you ever want to remove the hook, open dota 2 properties in steam and delete `bash -c "... prelaunch" &&` from launch options, or just run `dota2-minify-linux uninstall`

### step 3: useful permanent-use commands

install/update from git (when you pull a newer version):

```bash
cd dota2-minify-linux
git pull
./scripts/install.sh
```

run a manual patch from terminal:

```bash
dota2-minify-linux patch
```

check environment:

```bash
dota2-minify-linux doctor
```

uninstall paks (keeps the app):

```bash
dota2-minify-linux uninstall
```

uninstall everything including paks and language folder contents:

```bash
dota2-minify-linux uninstall --force
```

### if native webview has issues on wayland / hybrid gpu

some wayland/hyprland/nvidia setups have gtk webkit problems. if the window is blank or crashes, run the browser-app window instead:

```bash
dota2-minify-linux --host
```

or serve only and open the url in any browser:

```bash
dota2-minify-linux --host --no-window --port 8080
# then open http://127.0.0.1:8080/index.html
```

the native launcher already sets `GDK_BACKEND=x11` and `WEBKIT_DISABLE_DMABUF_RENDERER=1` on wayland automatically

## cli commands

```
dota2-minify-linux                         launch the ui (native webview, falls back to browser)
dota2-minify-linux --host                  serve ui locally and open it in an app window
dota2-minify-linux --host --no-window --port 8080   serve only (useful for remote/headless/testing)
dota2-minify-linux --version               print version
dota2-minify-linux patch                   build the pak from enabled mods
dota2-minify-linux patch -n 66 -c cfg.json -m mods.json --mods-string "Remove Sprays"
dota2-minify-linux prelaunch               re-patch if dota version changed + run prelaunch scripts
dota2-minify-linux config -j               show main config json
dota2-minify-linux config -p               print config path
dota2-minify-linux config -e               edit config in $EDITOR
dota2-minify-linux mods -j                 show mod toggle states
dota2-minify-linux mods -m mymods.json -p  resolve custom mods file path
dota2-minify-linux uninstall               remove paks created by this app
dota2-minify-linux uninstall --force       also wipe all language folders (dangerous)
dota2-minify-linux doctor                  print steam/dota/tools diagnostics
```

## built-in mods (36)

system mods: `#base` (credits panel), `#English Fix` (english localization through `dota_dutch`), `#DevTools` (panorama xml inspector)

| mod | what it does |
| --- | --- |
| Auto Accept Match | automatically accepts the match (delay slider in settings → Minify section) |
| Custom Background Image | use your png/jpg/webp as menu/dashboard/pregame background |
| Custom Background Video | use your mp4/webm as animated dashboard background |
| Custom Fonts | replace dota ui fonts with a system font name or your own ttf/otf |
| Custom Cursor | edit cursor size, auto-scale, Xcursor theme and art zoom in mod settings |
| Custom Hero Grids | import hero grids from the public dota2-precompiled-grids project |
| OpenDotaGuides Guides | install opendotaguides item builds (updates on prelaunch) |
| Minify Base Attacks | trim base attack effects (projectile hiding is opt-in and off by default) |
| Minify Spells & Items | trim ability, item and econ particle effects while keeping TP scroll visuals |
| Misc Optimization | disable courier, world ambient and event particles |
| Mute Ambient Sounds | mute looping ambient soundscapes |
| Mute Default Announcer | mute the default announcer |
| Mute Default Kill Spree Sounds | mute default kill streak lines |
| Mute Taunt Sounds | mute taunt sounds |
| Mute Voice Line Sounds | mute hero chatter, optionally all hero voice lines |
| Remove Pings | mute ping sounds and hide ping particles |
| Remove Sprays | hide sprays and spray sound |
| Remove Weather Effects | disable rain particles and thunder ambience |
| Remove Foliage | remove foliage, rocks, debris, wildlife and clutter |
| Remove Hero Renders | hide 3d hero/cosmetic renders in menus |
| Remove Main Menu Background | hide the main menu background scene |
| Remove Showcases | remove profile showcases and transitions |
| Reposition & Rescale HUD | move/rescale chat, top bar, minimap, lower hud and more |
| Revamp Hero Grid Layout | bigger hero grid with configurable spacing |
| Transparent HUD | translucent hud panels with 4 configurable colors |
| User Styles | 17 optional ui tweaks (portraits, filters, ads, transitions...) |
| Repopulate Unit Query HUD | richer unit query panel (compiled assets fetched on first use) |
| Stat Site Buttons | dotabuff/opendota/stratz buttons on post-game, profile and shop |
| Dark Terrain | dark high-contrast map terrain (assets fetched on first use) |
| Tree Mod | simpler tree models (assets fetched on first use) |
| Remove River | remove river visuals/materials/sounds (assets fetched on first use) |
| Revert Ping Sounds | restore older ping sounds (assets fetched on first use) |
| Show NetWorth | show net worth in the quick stats hud (assets fetched on first use) |

## your own mods, plugins and themes

drop a mod folder or a `.vpk` file into `~/.local/share/dota2-minify-linux/mods` and press **Refresh** in settings. mods use the classic minify layout: `manifest.json`, `notes.md`, `preview.*`, `blacklist.txt`, `styling.css`, `xml.json`, `replacer.json`, `remap.json`, `files/`, `files_uncompiled/`, and `script*.py` hooks (initial, loop, after_decompile, after_recompile, after_patch, prelaunch, uninstall, utility). the python module layout (`core`, `patch`, `helper`, `conditions`, `ui`) and plugin api (`plugins/<id>/manifest.json`, `__main__.py`, `api.py`, `ui/index.html`, `locales/`) match the upstream modding api closely

you can also install packages from the **Community** tab or browse cosmetic packs in the **D2PFX** tab. plugins and themes placed in `~/.local/share/dota2-minify-linux/plugins` and `themes` are picked up on refresh

> mods and plugins can run python code. only install ones you trust

## data layout

```
~/.local/share/dota2-minify-linux/
├── config/          minify_config.json, mods.json, rescomproot (workshop toolkit)
├── cache/           steam.inf, gamepakcontents.txt, states.json, plugin caches, packs/
├── logs/            warnings.txt, crashlog.txt, Source2Viewer-CLI.txt, resourcecompiler.txt
├── mods/            built-in mods + your mods
├── plugins/         community/d2pfx assets + your plugins
├── themes/          light.css, dark.css + community themes
└── backup/          font, localization, guides and cursor backups for uninstall
```

override the data folder with `D2ML_HOME=/some/path dota2-minify-linux` if you want it elsewhere. the app never edits original game files: it only writes a new pak into the language folder and optionally fixes the launch option / `boot.vcfg` ui language

## troubleshooting

- **mods are grayed out and say "needs workshop tools"** — you need `resourcecompiler`. use **Download toolkit** in the app (needs `wine`), or install Dota 2 Workshop Tools DLC in steam. on linux, if workshop tools are detected in game files the app asks to extract the needed files to `config/rescomproot` before patching
- **"Dota 2 was not found in your Steam library"** — run `dota2-minify-linux config -e` and set `"steam_root"` and `"steam_library"`, then run `dota2-minify-linux doctor`. steam shortcuts/other libraries are read from `libraryfolders.vdf`
- **blank window / webview crash on wayland or nvidia** — run `dota2-minify-linux --host` (chromium app window) or use `--host --no-window --port 8080` and open the printed url
- **patching fails** — check the terminal tab and `logs/warnings.txt` / `logs/crashlog.txt`. the bug button in the header creates a `dota2-minify-linux_debug_*.zip` with logs and diagnostics to attach to an issue
- **first patch failed while downloading dependencies** — `ripgrep` should be installed from pacman; `Source2Viewer-CLI` is only downloaded when workshop tools are active. check that github is reachable or use a vpn
- **asset mods show nothing after first patch offline** — those six compiled-asset mods fetch their binary files on first patch from the project asset pack or upstream github. connect once; they are cached in `cache/packs/`
- **launch options look wrong** — check Dota 2 → Properties → Launch Options. the app prefixes `bash -c "dota2-minify-linux prelaunch" &&` and keeps the rest of your options. remove that prefix manually or press Uninstall to restore
- **dota 2 refuses to start / files check** — verify game files in steam, then re-patch. uninstall removes only paks containing this app's metadata markers, never other files (unless you tick "remove everything" / use `--force`)
- **english language** — dota 2 has no `dota_english` override folder, so the app uses `dota_dutch` with `#English Fix` and sets `-language dutch` (this is the standard modding trick, same as upstream)
- **old mods from a previous minify install** — folders named `mods_old_*` in the data folder are detected on launch and offered for import

## development and tests

```bash
python3 -m venv --system-site-packages .venv
uv pip install --python .venv/bin/python -e ".[dev]"
# or: .venv/bin/python -m pip install -e ".[dev]"

.venv/bin/python -m pytest            # 100 unit/integration tests
bash scripts/precommit.sh             # unit + e2e

# e2e (playwright, uses system chromium by default)
cd e2e
npm install
npx playwright test                   # 20 tests

# build wheel + sdist
.venv/bin/python scripts/build.py --clean
```

`scripts/generate_builtin_mods.py` regenerates the built-in mod definitions and preview cards. `scripts/build_asset_pack.py` rebuilds the optional `builtin-mod-assets.tar.gz` release asset for the six compiled-asset mods. `scripts/gen_brand_assets.py` generates the logo/icon/favicon

## credits & license

this is an independent linux rebuild inspired by [Dota2 Minify](https://github.com/Egezenn/dota2-minify) by [Egezenn](https://github.com/Egezenn) and its contributors. mod ideas come from the original project and its mod authors (robbyz512, Egezenn, ZerdacK, MeGaNeKoS and others). the community registry plugin uses the public Dota-Modding-Community registry, D2PFX uses the public h6rd/Dota2PornFxWeb catalogue, OpenDotaGuides and precompiled hero grids come from their public Egezenn repositories, and the workshop toolkit package comes from Dota-Modding-Community/workshoptools. some compiled mod assets and placeholder resource stubs originate from the Dota 2 modding community and Valve Corporation

contents of this repository are licensed under GPL-3.0-or-later, see [LICENSE](LICENSE)
