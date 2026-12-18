# Build log

Date: 2026-12-18. Stack: Python package `minify_linux` (core/patch/ui/plugins) + no-build classic JS/CSS UI + pywebview/HTTP host. Build order followed `architecture.md`: vertical slice → must-haves → should-haves → polish/tests/docs.

| item | date | status | notes / what was harder than expected |
| --- | --- | --- | --- |
| recon map + feature matrix | 2026-12-18 | done | studied upstream repo docs/wiki/tests and user's README style; 51 matrix rows |
| architecture + data model | 2026-12-18 | done | file-based state instead of SQL; documented Api/CLI surface and bite points |
| design tokens + light/dark themes + contrast | 2026-12-18 | done | Arcane Violet palette; contrast.py 9/9 pass; input borders darkened to exceed 3:1 in both themes; classic Minify theme contract kept |
| brand: name/palette/logo brief/voice | 2026-12-18 | done | Pillow generator for logo/icon/favicon/preview cards; upstream name references documented as user-mandated/credits |
| core: base/config/fs/utils/localization/log/registry/steam/constants | 2026-12-18 | done | XDG data home + fake-steam isolation for tests; launch-option helpers rebuilt with wrapper-preserving prefix |
| CLI `__main__.py` (patch/prelaunch/config/mods/uninstall/doctor/--host) | 2026-12-18 | done | added `--no-window/--port` for host server mode and `doctor` diagnostic command |
| patch pipeline + vpk_utils/xml/styling/blacklist/replacer/remap/validators/unins | 2026-12-18 | done | fresh VPK v2 writer; fixed idempotent CSS, replacer destination, mods-string import shadow; 15 pipeline tests |
| built-in mod generator (35 mods + previews) | 2026-12-18 | done | fresh compact blacklists/CSS/scripts; 6 compiled-asset mods fetch assets via `helper.ensure_mod_asset_pack` from release asset/upstream gzip tarball |
| helper/conditions (wine compile, script runner, asset pack, workshop extraction) | 2026-12-18 | done | Windows resourcecompiler invoked via Wine; validators parse compile summaries |
| plugins: Community + D2PFX backends & build hooks | 2026-12-18 | done | safe zip/checksum/theme canonicalization; D2PFX catalogue with GitHub/HF/release fallbacks + map/cursor/VPK priority hooks; offline error surfaced clearly |
| S01 Mods grid | 2026-12-18 | done | 32 visible cards, search/empty state, locked/always badges, keyboard focus retained after toggle, axe clean |
| S02 Mod details modal | 2026-12-18 | done | xl modal, markdown notes with alerts, method pills, tree + code viewer, focus restore; 5 e2e checks |
| S03 Terminal | 2026-12-18 | done | status dot/text, autoscroll, copy/clear, timestamp contrast fix, live events + host polling |
| S04 Settings | 2026-12-18 | done | native/mod/plugin sections, 9 control types, advanced block, resets, humanized combo labels, persisted changes |
| S05 Community plugin iframe | 2026-12-18 | done | filter counts, search, cards/badges/actions, details modal, confirm uninstall, localized error+retry; 9 packages loaded live and offline e2e covered |
| S06 D2PFX plugin iframe | 2026-12-18 | done | 36 categories / 30+ cards live, sidebar search, sort/search/installed-only/refresh, lightbox, enable/disable/remove/update, build hooks tested |
| S07 Modals (about/workshop/legacy/uninstall/announcements/update) | 2026-12-18 | done | focus trap, Escape/overlay, ignore persistence, legacy import/discard, README+license tabs |
| S08 Mobile/narrow + accessibility | 2026-12-18 | done | 390px single-column grid, no horizontal overflow, modal fits; axe zero serious/critical on Mods/Settings/Terminal |
| e2e Playwright suite | 2026-12-18 | done | 20 tests/5 specs with fake Steam+Dota fixture and offline dead-proxy; system chromium |
| unit/integration pytest suite | 2026-12-18 | done | 100 tests / 13 modules: engine, VPK, XML, CSS, steam VDF, CLI, UI API, registry, D2PFX, built-ins, plugins |
| packaging: install.sh/uninstall.sh/PKGBUILD/desktop/icon/build.py | 2026-12-18 | done | user-local offline-capable venv install + system PKGBUILD; wheel built (270 entries) and entry point verified |
| README (user style) + CONTRIBUTING + THIRD_PARTY_NOTICES + workflows | 2026-12-18 | done | matches multitool-userbot README tone; permanent-use prelaunch instructions + troubleshooting; CI/release workflows |
| real Dota 2 dry run + live screenshots | 2026-12-18 | done | 401,172 real game paths → 1,178 blanked files in 0.7s, pak opens; no writes to game folder; screenshots captured from live host server |
| GitHub push | 2026-12-18 | blocked | local git repo + tag prepared; no valid GitHub credentials in environment (`gh` token missing/invalid, ssh key rejected) — awaiting user auth |
