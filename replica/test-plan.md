# Test plan: dota2-minify-linux

Build: working tree (v2.0.2, commit before release)  Date: 2026-12-18  Env: local Arch Linux, isolated `D2ML_HOME` temp homes, fake Steam + Dota 2 fixtures, real Dota 2 dry run (read-only)

Totals: **100 pytest tests passing** (`tests/`, 13 modules) + **20 Playwright e2e tests passing** against the `--host` UI (`e2e/specs/`, 5 specs) + axe accessibility scans + **1 real-Dota dry run** (401,172-path archive → 1,178 blanked files in a valid pak, no writes to the game folder).

| case | flow | type | steps | expected | auto | result |
| --- | --- | --- | --- | --- | --- | --- |
| F01-H1 | browse mods | happy | open UI | 32 visible cards, 3 system mods hidden, meta "32 mods" | e2e `mods.spec.js` | pass |
| F01-E1 | search filter/clear | edge | search "sprays", clear buttons | 1 card, clear restores all | e2e `mods.spec.js` | pass |
| F01-E2 | no search results | edge | search "zzzz" | empty state title/body + clear action | e2e `mods.spec.js` | pass |
| F01-E3 | locked mods | edge | workshop tools missing | lock badge, disabled switch, details still open | e2e `mods.spec.js`, pytest `test_ui_api.py` | pass |
| F02-H1 | open details | happy | click Details on Misc Optimization | title, preview data-url, notes, 2 method pills | e2e `mods.spec.js` | pass |
| F02-E1 | switch method / tree | edge | click manifest pill; open tree mod | viewer switches to code; tree renders files | e2e `mods.spec.js` | pass |
| F02-E2 | close + focus restore | edge | Escape | modal closed, focus back on trigger | e2e `mods.spec.js`, `layout.spec.js` | pass |
| F02-N1 | traversal/nonexistent mod | negative | `../config`, missing name | empty safe result, no file leak | pytest `test_ui_api.py` | pass |
| F03-H1 | core patch loop | happy | enable Remove Sprays, PATCH | terminal opens, logs include install/compile/success, `pak66_dir.vpk` created | e2e `patch.spec.js` | pass |
| F03-H2 | pak contents | happy | inspect generated pak | blank `.vpcf_c` + `.vsnd_c` bytes, metadata markers, untouched files absent | e2e `patch.spec.js` + `inspect_pak.py` | pass |
| F03-E1 | copy / autoscroll / clear | edge | toolbar buttons | clipboard has log, toggle works, empty terminal placeholder | e2e `patch.spec.js` | pass |
| F03-E2 | uninstall cancel | edge | UNINSTALL → Cancel | modal closes, pak still exists | e2e `patch.spec.js` | pass |
| F03-H3 | uninstall confirm | happy | UNINSTALL → confirm | paks removed, success log, foreign paks kept | e2e `patch.spec.js`, pytest `test_patch_pipeline.py` | pass |
| F03-E3 | conflicts / dependencies | edge | both conflicting mods enabled; dependant enabled | abort with conflicts message; dependency auto-enabled | pytest `test_patch_pipeline.py` | pass |
| F03-E4 | single-file pak, pak number, mods-string | edge | non_chunked_vpk; -n 67; --mods-string gamma | one file, numbered pak, only requested mods + escapes/unknown errors | pytest `test_patch_pipeline.py`, `test_cli.py` | pass |
| F03-E5 | Dota missing / Dota running abort | negative | missing pak path; running check mocked | clear error message, no output; warning abort | pytest `test_patch_pipeline.py` | pass |
| F03-E6 | double PATCH | edge | second start while first runs | `already_running` | pytest `test_ui_api.py` | pass |
| F04-H1 | settings sections | happy | open Settings | Application settings (10 rows) + D2PFX settings (3 rows) | e2e `settings.spec.js` | pass |
| F04-H2 | theme live + persist | happy | choose Light, reload | `#minify-theme` light, select stays Light | e2e `settings.spec.js` | pass |
| F04-H3 | interface language ru live + persist | happy | select ru | headings/tabs/plugins Russian, persists after reload | e2e `settings.spec.js`, `plugins.spec.js` | pass |
| F04-E1 | output language persist | edge | select turkish, reload | value persisted, output path is dota_turkish | e2e + pytest `test_ui_api.py` | pass |
| F04-E2 | reset native settings | edge | change patch_on_launch, Reset | defaults restored + toast | e2e `settings.spec.js` | pass |
| F04-E3 | advanced block | edge | open details | steam_id/apply_for_all/metadata/non-chunked rows visible | e2e `settings.spec.js` | pass |
| F04-N1 | locales/theme fallback | negative | missing locale, `../evil` theme | English fallback, light theme | pytest `test_ui_api.py` | pass |
| F05-H1 | mod settings visibility | happy | enable Custom Fonts, open Settings | section appears, 2 rows, Calibri default | e2e `settings.spec.js` | pass |
| F05-E1 | persist + reset mod setting | edge | edit value, reload, Reset | value persisted then reset to default | e2e `settings.spec.js` | pass |
| F05-E3 | disable mod hides section | edge | untick Custom Fonts | section disappears | e2e `settings.spec.js` | pass |
| F05-E2 | plugin settings persist | edge | toggle Hide anime, reload | checked after reload | e2e `settings.spec.js` | pass |
| F05-H2 | action button function | happy | run_mod_function | `helper.exec_script_function` called; missing utility false | pytest `test_ui_api.py` | pass |
| F05-E4 | modconf storage + settings types | edge | parse all 9 types, modconf write/reset | defaults/step/min/max/force correct; reset removes modconf | pytest `test_ui_api.py` | pass |
| F06-H1 | about modal | happy | open About, switch License/README, close/Esc | license text, markdown, focus restored to trigger | e2e `modals.spec.js` | pass |
| F06-H2 | workshop prompt ignore/reopen | happy | first launch prompt, Don't ask again, reload, header icon, Later | ignored persists; header reopens; Later closes | e2e `modals.spec.js` | pass |
| F06-H3 | legacy mods import/discard | happy | startup with mods_old_1 | list shown, Import adds card (33), Discard removes folder (32) | e2e `modals.spec.js`, pytest `test_ui_api.py` | pass |
| F06-E1 | focus trap in modal | edge | Tab×10 inside modal, Esc | focus stays inside; closes; focus returns | e2e `modals.spec.js`, `layout.spec.js` | pass |
| F06-H4 | workshop tools extract/download/check | happy | fake tool dirs; mocked zip download | files copied, conditions updated, checks toggle by rescomp_override | pytest `test_ui_api.py` | pass |
| F07-H1 | Community offline error + Retry + API bridge | happy/edge | open tab with dead proxy | localized error banner, Retry returns error, iframe `parent.pywebview.api` works | e2e `plugins.spec.js` | pass |
| F07-H2 | D2PFX offline error + controls | happy/edge | open D2PFX with dead proxy | error banner, 5 sort options, disabled installed-only button, retry | e2e `plugins.spec.js` | pass |
| F07-E1 | plugin language live switch | edge | change locale ru/en in settings | both iframes titles/placeholders/errors follow | e2e `plugins.spec.js` | pass |
| F07-E2 | plugin tabs/content injection | edge | get_plugin_tabs/content | entry urls, base+theme CSS, CYCLE_TAB script, localization merged | pytest `test_ui_api.py` | pass |
| F07-E3 | community cache/reuse/fallback | edge | registry fetch then offline | cache reused & fallback on stale refresh; error w/o cache | pytest `test_community_registry.py` | pass |
| F07-H3 | community install/update/uninstall | happy | mocked archives for mod/plugin/theme | records, files, plugin runtime refresh, canonical theme CSS, reset theme | pytest `test_community_registry.py` | pass |
| F07-N1 | zip traversal/symlink/checksum/bad manifest/dup id/overwrite | negative | malicious archives & collisions | all rejected; no files written; unmanaged theme untouched | pytest `test_community_registry.py` | pass |
| F07-H4 | D2PFX install/update/toggle/uninstall | happy | fake catalogue + local files | folder name, manifest/notes/preview, atomic update, state toggle, cleanup | pytest `test_d2pfx_api.py` | pass |
| F07-E4 | D2PFX filters/search/sort/styles | edge | adult/anime/css tags, by:/tag:/sort:, A-Z/Z-A/new/old | expected filtering/order; load failure raises clear error | pytest `test_d2pfx_api.py` | pass |
| F07-H5 | D2PFX build hooks | happy | normal/priority/map/cursor mods | normal+map layer, cursor backup/restore, high priority override | pytest `test_d2pfx_api.py` | pass |
| F08-H1 | CLI patch/config/mods/uninstall/version/doctor | happy | CliRunner invocations | calls forwarded, JSON/path printed, invalid number exit 2 | pytest `test_cli.py` | pass |
| F08-E1 | prelaunch unchanged/changed version | edge | cached vs changed steam.inf | skip fast + prelaunch scripts; patch when changed | pytest `test_cli.py` | pass |
| F08-E2 | prelaunch extra args launch | edge | `prelaunch echo game` | Popen cwd=original cwd, exit code propagated | pytest `test_cli.py` | pass |
| F08-H2 | Steam launch options + boot.vcfg | happy | fake two accounts, all vs single, duplicates | `-language dutch` normalized, wrappers kept, check_only no write | pytest `test_steam.py` | pass |
| F08-E3 | prelaunch prefix idempotent/keep wrappers/no %command% | edge | repeated calls, gamemoderun, empty options | prefix once before existing options, `%command%` appended when missing | pytest `test_steam.py` | pass |
| F08-E4 | modding engine unit cases | edge | blacklist regex/exclusions/conditions, CSS idempotency, XML actions, VPK chunked/embedded, docs metadata, styling parse | all expected outputs | pytest `test_manifest_utils.py`, `test_vpk_utils.py`, `test_xml_utils.py`, `test_styling_blacklist.py` | pass |
| F08-E5 | 35 built-in mods/assets integrity | edge | folder set, notes en+ru, previews 640×360, manifests/settings, JSON/blacklist validity, sync idempotence, asset pack fetch | all 35 valid; user edits preserved; traversal ignored | pytest `test_builtin_mods.py` | pass |
| F08-E6 | host server auth/security | negative | POST without/wrong token, private method, unknown method | 403 / 500 errors; valid token returns result; favicon 200 | pytest `test_ui_api.py` | pass |
| F08-H3 | shared host server | happy | real `pak01_dir.vpk` dry run with 3 blacklist mods to /tmp | 0.7s, 1,178 files, 75 sprays, 1,081 base attack particles, 17 ambient sounds, valid pak | manual script + `inspect` | pass |
| F08-H4 | real UI with network (screenshots) | happy | host server with network | 36 D2PFX categories / 30 cards, community 9 packages loaded, zero page errors | capture script | pass |
| F08-E7 | wheel build & install | happy | build sdist+wheel, install wheel in venv, run entry point | 270 wheel files, 35 mods, `--version`/`doctor` work | manual | pass |
| F08-E8 | accessibility & mobile | edge | axe on Mods/Settings/Terminal; 390px viewport | zero serious/critical violations; no horizontal overflow; modal fits | e2e `layout.spec.js`, `mods.spec.js` | pass |

## Manual / not automated (to check by the user on the desktop)

- Native pywebview window on a real Hyprland/Wayland session: launch path is exercised here only by unit-style mocks and the `--host` fallback; run `dota2-minify-linux` once interactively to confirm the GTK window opens.
- Real Workshop Tools DLC extraction and Wine `resourcecompiler` compilation: the local Dota 2 install has no Workshop Tools DLC, so the compile pipeline is covered with fake tool paths and validators, not a real `resourcecompiler.exe` run. Install the toolkit via the app and patch a CSS/XML mod once.
- Actually launching Dota 2 after installing a pak and patching the user's real Steam launch options: avoided during testing (read-only real-VPK dry run only) to avoid touching the user's game/account. Run PATCH once from the UI and start Dota 2.
- First-use asset pack download from a published GitHub release (`builtin-mod-assets.tar.gz`): the helper is unit-tested with a synthetic tar.gz and the upstream fallback is the public codeload tarball; the project release asset is created by `.github/workflows/release.yml` once uploaded.
