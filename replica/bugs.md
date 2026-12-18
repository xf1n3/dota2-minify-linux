# Bugs found & fixed during the rebuild

All bugs below were reproduced in this repo, fixed, and covered by a regression test (unit or Playwright e2e). Only reproduced issues are listed.

### BUG-001: Built-in plugin API calls fail with "No API file found for plugin 'community' / 'd2pfx'"

- Severity: S1
- Flow / case: F07 / S05, S06
- Screen: S05, S06
- Steps: 1. open UI; 2. click Community tab (plugin iframe calls `call_plugin_api('community','get_catalogue')`).
- Expected: catalogue request reaches the plugin backend.
- Actual: HTTP 500 `{"error": "No API file (api.py or build_hook.py) found for plugin 'community'."}`; same for D2PFX.
- Evidence: Playwright diagnostics during UI bring-up; fixed by searching plugin roots for a folder that actually has `api.py`/`build_hook.py` (`PluginService._find_plugin_path(require_api=True)`). Covered by `tests/test_ui_api.py::test_plugin_tabs_content_and_api` and `e2e/specs/plugins.spec.js`.
- Status: fixed

### BUG-002: Settings screen only shows D2PFX settings; native and mod settings missing

- Severity: S1
- Flow / case: F04 / S04, F05
- Steps: 1. open UI; 2. Settings tab; 3. inspect schema from `/api get_settings`.
- Expected: Application settings (10), mod settings for enabled mods, plugin settings.
- Actual: only 3 plugin rows; `config.read_json_file` rejected the JSON array in `bin/settings.json` and returned `{}`.
- Evidence: `/tmp/opencode/ui-settings.png` vs `ui-settings2.png`; regression in `tests/test_ui_api.py::test_settings_include_native_mod_and_plugin_sections` and `e2e/specs/settings.spec.js`.
- Status: fixed (`read_json_file` accepts dict or list)

### BUG-003: `patch --mods-string` crashes with AttributeError on `parse_mods_string`

- Severity: S2
- Flow / case: F03 / F08
- Steps: run `dota2-minify-linux patch --mods-string "Remove Sprays"`.
- Expected: compiles only requested mods.
- Actual: crashlog `module 'core.utils' has no attribute 'parse_mods_string'` — `from patch import utils as patch_utils` resolved to `core.utils` because of a name shadow in `patch/__init__.py`.
- Evidence: original upstream module has the same shadowing pattern; regression `tests/test_patch_pipeline.py::test_mods_string_compiles_only_requested_mods` and `tests/test_cli.py::test_patch_accepts_number_and_mods_string`.
- Status: fixed (import alias `core_utils`)

### BUG-004: Prelaunch hook broke custom launch option wrappers

- Severity: S2
- Flow / case: F08 / launch options
- Steps: launch options `gamemoderun %command% -vulkan -novid`; enable patch_on_launch; patch.
- Expected: `gamemoderun %command% -vulkan -novid` stays a wrapper around the game.
- Actual (upstream approach): moved everything after `%command%`, producing `... && %command% gamemoderun -vulkan -novid` — breaks prime env vars and gamemoderun.
- Evidence: `tests/test_steam.py::test_add_prelaunch_keeps_wrappers_and_is_idempotent` expects `bash -c "dota2-minify-linux prelaunch" && gamemoderun %command% -vulkan ...`.
- Status: fixed (prefix is prepended before the whole original option string; `%command%` appended only when absent)

### BUG-005: Replacer copied the source filename instead of the target filename

- Severity: S2
- Flow / case: F03 / replacer.json
- Steps: map `sounds/ui/old.vsnd_c` → `sounds/ui/new.vsnd_c`, patch.
- Expected: output contains `old.vsnd_c` with new bytes.
- Actual: `shutil.copy(src, target_dir)` saved `new.vsnd_c` in the target directory; `old.vsnd_c` was missing.
- Evidence: `tests/test_patch_pipeline.py::test_patcher_builds_pak_with_blank_dropin_replacer_and_metadata`.
- Status: fixed (copy to full target path)

### BUG-006: VPK tree corruption for dotfiles / extensionless filenames

- Severity: S2
- Flow / case: F03 / VPK packing
- Steps: pack a folder containing `.hidden` or a file without extension; open with vendored VPK reader.
- Expected: readable archive.
- Actual: `UnicodeDecodeError` while parsing index because `.hidden` was split into empty name + `hidden` extension.
- Evidence: `tests/test_vpk_utils.py` (chunked/embedded round-trips); real Dota dry run 1,178-file pak opens cleanly.
- Status: fixed (`_split_name` only splits at a dot after index 0)

### BUG-007: Stylesheet injection duplicated rule bodies on repeated patches

- Severity: S3
- Flow / case: F03 / styling.css
- Steps: apply styles containing `@define` / `@keyframes` twice to the same CSS file.
- Expected: idempotent output.
- Actual: definitions were stripped at the start of each run and the whole style re-appended, duplicating `.NEW { ... }`.
- Evidence: `tests/test_styling_blacklist.py::test_apply_styles_to_file_replaces_defines_keyframes_and_dedupes`.
- Status: fixed (definitions/body split; only missing definitions appended when body exists)

### BUG-008: D2PFX and Community error banners were not localized on live language switch

- Severity: S3
- Flow / case: F07 / F04
- Steps: start offline, trigger error banner, change interface language to Russian in Settings.
- Expected: plugin iframe error text switches to Russian with the rest of the UI.
- Actual: D2PFX `#dp-error` stayed English (error string was localized once at failure time); Community raced depending on when the request failed.
- Evidence: `e2e/specs/plugins.spec.js::F07 plugin interfaces follow the interface language`.
- Status: fixed (errors stored as `{key, detail}` and rendered with the current dictionary)

### BUG-009: D2PFX offline failure looked like an empty catalogue

- Severity: S2
- Flow / case: F07 / S06
- Steps: open D2PFX with unreachable network.
- Expected: clear error banner + Retry.
- Actual: backend returned `[]` silently, UI showed "Select a category" with no error.
- Evidence: `e2e/specs/plugins.spec.js`, `tests/test_d2pfx_api.py`.
- Status: fixed (`get_categories`/`get_mods` raise a clear RuntimeError when `DataManager.load()` fails)

### BUG-010: Keyboard mod toggle lost focus after grid re-render

- Severity: S3
- Flow / case: F01 / F08 accessibility
- Steps: focus a mod switch, press Space.
- Expected: checkbox toggles and focus stays on the switch.
- Actual: optimistic re-render replaced the DOM node and focus jumped to `<body>`, so a second Space did nothing.
- Evidence: `e2e/specs/layout.spec.js::F08 keyboard only` asserts focus stays; `rememberModFocus`/`restoreModFocus` added.
- Status: fixed

### BUG-011: Terminal timestamps failed WCAG colour contrast

- Severity: S3
- Flow / case: F08 accessibility / S03
- Steps: run axe on the Terminal tab after logs exist.
- Expected: zero serious/critical violations.
- Actual: `.log-time` used 45% of terminal text colour → contrast 3.63:1 (needs 4.5:1 for 12.5px text).
- Evidence: axe diagnostic output; `e2e/specs/layout.spec.js::F08 settings and terminal pages have no serious axe accessibility violations`.
- Status: fixed (70% mix, also applied to `.terminal-empty`)

### BUG-012: Workshop tools warning repeated on every API refresh

- Severity: S4
- Flow / case: S03 / startup
- Steps: open UI without workshop tools; call `is_workshop_installed`/`get_mods` several times.
- Expected: one informational warning at startup.
- Actual: warning printed to terminal logs on each refresh because `is_compiler_found()` emitted output itself.
- Evidence: `/tmp/opencode/ui-server.log` before fix; unit tests assert quiet checks (`conditions.py`, `utils.setup_system`).
- Status: fixed

### BUG-013: Settings combo boxes showed raw lowercase values ("dark", "english", "en")

- Severity: S4
- Flow / case: F04 / S04
- Steps: open Settings tab.
- Expected: human labels (English, Русский, Dark, Turkish).
- Actual: raw config values shown (`dark`, `english`, `en`).
- Evidence: `e2e/specs/settings.spec.js` asserts option labels; `prettyOptionLabel()` added in `app.js`.
- Status: fixed

### BUG-014: Hosted-mode poll could re-enable PATCH before the backend started patching

- Severity: S2
- Flow / case: F03 / hosted `--host` mode
- Steps: click PATCH in `--host` mode; the 450 ms poll can run `is_patching` before the `start_patch` request is processed, see `false`, and clear the optimistic busy state.
- Expected: PATCH/UNINSTALL stay disabled until the worker actually finishes.
- Actual: flaky e2e failure where `#btn-patch` was already enabled right after clicking; a user could trigger a second patch/uninstall mid-run.
- Evidence: final e2e rerun failed `F03 core loop` at `expect(#btn-patch).toBeDisabled()` twice; fixed with `state.patchRequestPending` (poll ignores `false` until `start_patch`/`start_uninstall` resolves). `e2e/specs/patch.spec.js` passes.
- Status: fixed

## To check (not reproduced, listed for transparency)

- Native pywebview window startup on a live Hyprland/Wayland desktop (mocked in tests; `--host` path e2e-tested).
- Real resourcecompiler.exe under Wine with the Workshop Tools DLC (unit-tested with fake paths/zip; local Dota 2 has no tools DLC installed).
- Installing the project release asset `builtin-mod-assets.tar.gz` (helper tested with synthetic tar.gz; release workflow uploads the asset once published).
