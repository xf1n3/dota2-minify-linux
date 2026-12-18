# Architecture: dota2-minify-linux (a rebuild of Dota2 Minify's features for Arch Linux)

## Stack

| layer | choice | why |
| --- | --- | --- |
| language | Python 3.11+ (Arch ships 3.14) | same ecosystem as the original modding API; mod scripts import `core`, `patch`, `helper`, `conditions`, `ui` |
| UI shell | pywebview 6 (GTK/WebKit2GTK) with automatic fallback to `--host` | native window where WebKit works on Arch; browser-app window via Chromium for Wayland/hybrid-GPU setups; one shared HTML/CSS/JS UI (no frontend build step) |
| UI frontend | plain ES5+ classic scripts (`icons.js`, `markdown.js`, `api.js`, `app.js`) + CSS custom properties | zero npm build needed at runtime, works from file:// (pywebview) and http:// (host mode), tiny bundle, easy to audit |
| host server | Python stdlib `ThreadingHTTPServer` bound to 127.0.0.1 | `--host` / tests / remote use; JSON API with per-process bearer token; static files only from the app dir |
| persistence | JSON/JSONC files under XDG data home (`config/`, `cache/`, `mods/`) | matches the original's file-based ecosystem and lets mods/plugins read the same files via the `core` API |
| database | none — not needed for a single-user desktop patcher | state fits in `config/minify_config.json`, `config/mods.json`, `cache/states.json` |
| auth / payments / email | none | local desktop tool |
| packaging | user-local `scripts/install.sh` (venv + wrapper + .desktop) and `PKGBUILD` for makepkg/AUR | stable permanent install on Arch without polluting system Python; PKGBUILD installs `/usr/bin/dota2-minify-linux` |
| external tools | ripgrep, Dota 2 resourcecompiler via Wine, Source2Viewer-CLI, optional ffmpeg/ImageMagick/zenity/chromium | only the ones needed for the chosen mods are used; auto-download with progress for rg/S2V |

Bundled Python libraries with permissive licenses are vendored inside the package (`minify_linux/vpk`, `minify_linux/jsonc`; MIT) so the PKGBUILD only depends on Arch repo packages (`python-typer`, `python-vdf`, `python-psutil`, `python-requests`, `python-defusedxml`, `python-pywebview` + GTK/WebKit).

## Data model (files instead of SQL)

```
config/minify_config.json     MainConfig: locale, output_locale, theme, patch_on_launch, fix_options, opt_into_rcs,
                              steam_id, apply_for_all, opt_out_vpk_metadata, non_chunked_vpk, steam_root,
                              steam_library, output_path, modconf{mod: {key: value}}, plugin keys, debug_env
config/mods.json              {mod_name: bool}, sorted; auto-filled when new mods appear
config/rescomproot/           extracted or downloaded Workshop Tools (resourcecompiler.exe + content/game dirs)
cache/states.json             window_size, system_theme_init, ignore_workshop_download, ignored_update,
                              announcements_seen[], community_installs{}, community_registry{}, d2pfx_installs{},
                              d2pfx{last_refresh}, legacy_paks_migrated, ...
cache/steam.inf               last patched Dota version (prelaunch compares it with game/dota/steam.inf)
cache/gamepakcontents.txt     cached listing of pak01_dir.vpk used by ripgrep for >> / ** blacklist rules
cache/plugins/<id>/...        registry.json, d2pfx mods.json/constants.json/releases-manifest.json
mods/<name>/                  manifest.json, notes.md, preview.*, files/, files_uncompiled/, blacklist.txt,
                              styling.css, xml.json, replacer.json, remap.json, script*.py, asset_pack.json
plugins/<folder>/             manifest.json, __main__.py, api.py/build_hook.py, ui/index.html, locales/*.json
themes/<name>.css             light.css, dark.css + community themes (classic Minify variable contract)
<language dir>/pakNN_dir.vpk  output artifact (+ pakNN_000.vpk chunks, optional maps/dota.vpk)
```

Access rules: everything runs as the invoking user; the only network-facing component is the localhost host server which rejects requests without its random token and refuses private/dunder method names. Registry archives are unpacked with path traversal + symlink rejection and a 5 GiB cap; theme installs refuse overwriting unmanaged files. Mod/plugin Python execution is trusted by design (same as upstream) and warned about in the UI/README.

## API

All methods are exposed both as `window.pywebview.api.<name>` (pywebview) and `POST /api {method,args,kwargs}` (host mode, requires `X-D2ML-Token`).

| method | does | who | input | output | flow |
| --- | --- | --- | --- | --- | --- |
| `get_version`, `is_frozen`, `is_debug_env`, `is_portable` | app metadata | UI | – | str/bool | startup |
| `get_state`, `set_state` | read/write `cache/states.json` | UI, plugins | key, default / key, value | any | startup, prompts |
| `get_mods`, `set_mods` | scan mods, list cards, persist toggles | UI | `{name: bool}` | list / bool | F01, F03 |
| `get_mod_details` | preview data-url, localized notes, methods (tree/code) | UI | name, lang | dict | F02 |
| `get_mods` / `get_mod_details` security | reject names outside mods dir, localized notes only | – | – | – | F02 |
| `start_patch`, `start_uninstall`, `is_patching` | background patch/uninstall with logs + downloads | UI | remove_everything? | `{status}` / bool | F03 |
| `get_logs`, `clear_logs`, `get_downloads` | terminal/poll state | UI | – | lists | F03 |
| `get_settings`, `set_setting`, `reset_native_settings`, `reset_mod_settings`, `run_mod_function` | schema + values from native/mod/plugin manifests; persist; reset; invoke `script_utility.py` function | UI | key, value, mod_name? | dict / bool | F04, F05 |
| `get_available_languages`, `get_current_locale`, `set_locale`, `get_localization`, `get_plugin_localization` | core + plugin i18n with English fallback | UI, plugins | lang | dict/list | F04, F07 |
| `get_available_game_languages`, `get_current_game_language`, `set_game_language` | output locale + output path sync | UI | lang | list/bool | F04 |
| `get_available_themes`, `get_theme_css` | theme list and CSS (path-sanitized) | UI, plugins | name | list/str | F04 |
| `get_steam_accounts` | accounts with Dota data sorted by login time | UI | – | list | F04 |
| `get_readme_content`, `open_url`, `open_config_directory`, `create_debug_zip`, `perform_update` | about/misc | UI | – | dict/bool | F06, S07 |
| `check_workshop_tools_needed`, `is_workshop_installed`, `extract_workshop_tools`, `download_workshop_tools` | toolkit detection/extraction/download | UI | – | bool | F06 |
| `get_legacy_mods`, `import_legacy_mods` | `mods_old_*` migration | UI | import_mods | dict | F06 |
| `get_plugin_tabs`, `get_plugin_content`, `call_plugin_api` | plugin tabs, themed iframe HTML, backend action dispatch | UI, iframes | plugin_id, action, params | list/str/any | F07 |
| `shutdown_host` | stop local server (host mode only) | UI | – | bool | S01 |
| pickers/alert (`pick_file`, `pick_files`, `pick_folder`, `pick_save_file`, `alert`) | native dialogs: pywebview → zenity → kdialog → tkinter | mod utility scripts | title, filters | path(s) | F05 |

CLI surface: `dota2-minify-linux` (launch UI; `--host`, `--no-window`, `--port`, `--version`), `patch` (`-c/-m/-n/--mods-string`), `prelaunch` (version check, prelaunch scripts, optional command launch), `config` (`-c/-e/-j/-p`), `mods` (`-m/-e/-j/-p`), `uninstall` (`-c/-m/-f`), `doctor`.

Background jobs / hooks: `patch.patcher()` runs synchronously in a worker thread for the UI (Steam restart waits/relaunches), `prelaunch` runs from Steam launch options, plugin hooks `on_initialize` / `on_pre_build` / `on_post_build` / `on_uninstall`, mod scripts per lifecycle step, community/D2PFX download progress events.

## The parts that bite

- **Linux compiler pipeline**: resourcecompiler is a Windows binary; we run it under `wine` with `WINEDEBUG=-all` and validate its "N compiled, M failed, K skipped" summary. Workshop tools are either extracted from Dota 2's DLC files or downloaded as a prebuilt zip into `config/rescomproot`; `constants.recalc_rescomp_dirs()` switches all compile paths atomically.
- **Steam launch options**: `localconfig.vdf` is rewritten with `vdf.dump(pretty=True)`. We add the prelaunch hook as a prefix before the *whole* original option string (so `gamemoderun %command% -vulkan` keeps working), verify idempotency, and only restart Steam when a check-only pass says a change is needed. `boot.vcfg` UILanguage is kept in sync with the resolved locale (English → `dutch`).
- **VPK v2 writer**: chunk rotation, tree byte-length assertions, archive MD5 sections and the 48-byte self-hash block are easy to get subtly wrong; verified by round-trip tests with the vendored `vpk` reader plus the real 401k-file Dota archive. Extensionless/dotfile names are kept as extensionless entries so the tree never contains empty names.
- **Concurrency / long tasks**: patch/uninstall run in a daemon thread; hosted mode polls logs/downloads/status every 450 ms; pywebview mode pushes JS events. A double PATCH returns `already_running`. `prelaunch` fails closed if Dota is running.
- **Archive/plugin trust**: community registry items are checked for SHA-512 (when provided), safe zip paths, no symlinks, 5 GiB limit, manifest shape, plugin id collisions; D2PFX install/update uses temp dirs and atomic swaps; theme install backs up and restores on failure.
- **Wayland/WebKit**: env defaults `GDK_BACKEND=x11`, `WEBKIT_DISABLE_DMABUF_RENDERER=1`; any pywebview import/init failure falls back to the Chromium app window (`--host`), then plain browser URL.
- **Original bugs fixed during rebuild**: `patch --mods-string` shadowed `patch.utils` with `core.utils` (AttributeError); replacer copied source basename instead of target name; repeated CSS injection duplicated rule bodies; prelaunch prefix moved `gamemoderun` after `%command%`; UI logged workshop warnings on every API call; settings JSON list was rejected by a dict-only config reader; plugin API lookup picked the synced data folder without `api.py`.
- **File size / big archives**: gamepakcontents listing is only rewritten when `steam.inf` changes; output packs stream files in 64 KiB chunks; embedded (non-chunked) VPK avoids holding the whole pak in memory.

## Build order

1. **Vertical slice**: `core` paths/config/steam + `vpk_utils.pack` + blacklist-only patcher + CLI `patch` + minimal UI shell with mod grid/PATCH/terminal → verify with synthetic Dota fixture and real dry run.
2. **Must-haves**: full mod engine (CSS/XML/replacer/remap/scripts/settings), 35 built-in mods with generated previews, Workshop tools handling, install/uninstall, Steam launch options + prelaunch, native/host UI screens S01–S04 & S07–S08, tests.
3. **Should-haves**: Community + D2PFX plugins with full backends/iframes, plugin SDK, localization (5 languages), themes, legacy import, debug zip, Arch packaging (install.sh/PKGBUILD/desktop), e2e suite + axe.
4. **Polish / fixes from testing**: offline error states, language live-refresh in plugin iframes, focus retention on mod toggle, contrast fixes, dark/light tokens, README/troubleshooting/AUR docs.
