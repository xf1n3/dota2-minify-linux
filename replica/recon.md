# Recon map: Dota2 Minify → dota2-minify-linux (Arch Linux desktop app)

Scope: full functional clone of Dota2 Minify for Arch Linux — mod patcher engine, 35 built-in mods, modding toolkit/API, bundled Community + D2PFX plugins, native WebView/browser UI, CLI, prelaunch automation and a clean reversible install/uninstall flow. Windows/macOS installers are out of scope (Linux only, per the request).
For: xf1n3, published as `xf1n3/dota2-minify-linux` (GPL-3.0-or-later).
Date: 2026-12-18

## Sources

| # | source | URL | notes |
| --- | --- | --- | --- |
| 1 | upstream repository | https://github.com/Egezenn/dota2-minify | public GPL-3.0 source, used to study behaviour only; clone code/UI/assets written fresh |
| 2 | upstream README | https://github.com/Egezenn/dota2-minify#readme | feature list, mod table, dependencies, support links |
| 3 | upstream wiki: tutorial | https://github.com/Egezenn/dota2-minify/blob/main/docs/wiki/tutorial.md | install/run flow, workshop tools warning |
| 4 | upstream wiki: troubleshooting & FAQ | https://github.com/Egezenn/dota2-minify/blob/main/docs/wiki/troubleshooting_faq.md | workshop DLC, Wine, VAC notes, safety |
| 5 | upstream wiki: development | https://github.com/Egezenn/dota2-minify/blob/main/docs/wiki/development.md + development/*.md | mod folder layout, manifest settings, blacklist/CSS/XML/script API |
| 6 | upstream UI screenshots | https://github.com/Egezenn/dota2-minify/tree/main/docs/assets | reference layout only, stored in `replica/screens/` and never shipped |
| 7 | user's other project README | https://github.com/xf1n3/multitool-userbot | writing style/tone for the clone README (lowercase, direct, Arch commands) |
| 8 | community registry | https://github.com/Dota-Modding-Community/community | public registry consumed by the Community plugin |
| 9 | D2PFX data source | https://github.com/h6rd/Dota2PornFxWeb | public catalogue consumed by the D2PFX plugin |
| 10 | user's machine | local Steam + Dota 2 install (AppID 570, build 7035) | read-only dry run against real `pak01_dir.vpk` (401,172 paths) |

## Core loop

Pick mods in the grid → press PATCH → the engine collects blacklists/CSS/XML/replacers/scripts, compiles a single `pakXX_dir.vpk` into the selected Dota 2 language folder, safely fixes the Steam language launch option (and optionally hooks `prelaunch`), then UNINSTALL removes only the paks it created.

## Screens

| ID | screen | route / how to reach | purpose | key components | states seen |
| --- | --- | --- | --- | --- | --- |
| S01 | Mods | launch / Mods tab | browse, search, toggle mods, see enabled count | header, tabs, action icons, PATCH/UNINSTALL, search box, mod cards (preview, lock badge, always badge, switch, Details), empty state | loading, 32 mod cards, search results, empty search, locked/workshop mods, enabled/disabled |
| S02 | Mod details | Details button on a card | read localized notes, preview and inspect mod files | modal (xl), preview image, markdown notes, method pills with badges, tree viewer, code viewer, close | loading, loaded, no notes, empty file, code, tree |
| S03 | Terminal | Terminal tab / PATCH / UNINSTALL | live log output and status | status dot + text, autoscroll toggle, Copy, Clear, log lines with timestamps, empty state | idle, patching, success, warnings/errors, cleared, empty |
| S04 | Settings | Settings tab | app/mod/plugin settings, theme, languages, resets | toolbar + Refresh, section cards, reset buttons, rows (checkbox, combo, input, number, slider, color, list, button), advanced `<details>` | loading, native + mod + plugin sections, empty, advanced open/closed |
| S05 | Community plugin | Community tab | search/filter/install/update/uninstall registry packages | iframe, filters with counts, search, error banner + Retry, package cards (type/installed/update badges, Details/Install/Update/Uninstall confirm), details modal | loading, loaded, empty, offline error, busy actions, confirm uninstall |
| S06 | D2PFX plugin | D2PFX tab | browse cosmetic catalogue categories, filter/search/sort, manage installed mods | iframe, sidebar categories + search, title/description, search/sort/installed-only/refresh toolbar, mod cards, preview lightbox, error banner | loading, loaded (36 categories), empty, offline error, installed/disabled/update states |
| S07 | Modals | startup checks / header icons | about, workshop toolkit prompt, legacy mods, uninstall confirm, announcements, update | modal overlay/head/body/foot, tabs (README/License), check card, file list, focus trap, Escape/overlay close | open, loading, dismissed, ignore persisted, import/discard |
| S08 | Mobile / narrow layout | window resized to 390×844 | keep all core flows usable on narrow widths | single-column mod grid, wrapping header/actions, full-width settings controls, fitted modal | 390px and 1440px widths |

## Flows

```
F01 Browse, search and toggle mods
    S01 -> (search / clear / empty state / toggle) -> S01
    happy path clicks: 1 (toggle) | search: 1 input
    edge: case-insensitive search, no matches, locked mods (workshop missing), state persists across reloads, keyboard Space keeps focus after grid re-render

F02 Inspect mod details
    S01 -> S02 -> S01
    happy path clicks: 2 (Details, Close) or 1 + Esc
    edge: loading state, no preview/notes, vpk tree, empty file, large files scroll, localized notes, traversal-safe names, focus restored to trigger

F03 Patch, watch logs and uninstall (core loop)
    S01 (select) -> PATCH -> S03 (running/success) -> S03 copy/clear -> S01 UNINSTALL modal -> S03 (removed)
    happy path clicks: 2 (PATCH, UNINSTALL confirm)
    edge: already patching, Dota 2 running, no Dota installed, conflicts abort, missing binaries download, copy clipboard, modal Cancel keeps pak, foreign paks untouched, wipe option warning

F04 Application settings, theme and language
    S04 -> change theme/locale/output_locale/patch_on_launch/... -> persists across reload -> Reset restores defaults
    happy path clicks: 1 per setting
    edge: missing locale falls back to en, unsupported theme falls back to light, RU translations for all core keys, reset resets theme, advanced settings collapsed, output path matches locale (english -> dutch)

F05 Mod settings and action buttons
    S01 enable mod -> S04 mod section appears -> edit / reset / run function -> disable hides section
    happy path clicks: 2 (toggle mod, edit)
    edge: force settings stay visible when mod off, button actions surface failure in terminal/toast, values persist in modconf, plugin settings (D2PFX filters) persist

F06 Startup prompts and modals
    launch -> legacy mods import/discard (if mods_old_* exist) -> announcements -> update (frozen installs) -> workshop toolkit download prompt -> S07
    happy path clicks: 1 (Later / Don't ask again / Import / Discard)
    edge: ignored prompt stays ignored after reload, header workshop icon reopens prompt, focus trap, Escape disabled on non-dismissible legacy dialog, about README/license tabs

F07 Plugins
    S05 Community: open tab -> catalogue -> filter/search -> Details notes -> Install/Update/Uninstall -> refresh mods/theme/plugin tabs -> S01
    S06 D2PFX: open tab -> pick category -> search/sort/installed-only -> Install/Update/Remove/Enable/Disable -> S01
    happy path clicks: 2-4 per package
    edge: offline proxy shows localized error + Retry, wrong/duplicate plugin ids rejected, archive traversal/symlink rejected, checksum mismatch rejected, theme overwrite refused, language switch updates iframe text live, API bridge works from iframe

F08 CLI, prelaunch and permanent use
    dota2-minify-linux patch/prelaunch/uninstall/config/mods/doctor/--host
    happy path clicks: 0 (command line)
    edge: Dota version unchanged -> skip patch fast, version changed -> re-patch then launch args, --mods-string escapes & case-insensitivity, invalid pak number exit 2, custom -c/-m paths relative to original cwd, editor fallback, prelaunch keeps gamemoderun/prime wrappers, all-accounts vs active account, non-English untouched by remove_minify_lang
```

## Components

| component | variants | states | used on |
| --- | --- | --- | --- |
| Button | primary, danger-outline, danger, ghost, sm, icon-btn, link-btn | default, hover, focus-visible, active, disabled, busy | all |
| Tab bar | built-in tabs + dynamic plugin tabs | active, hover, focus, badge-less | S01–S06 |
| Mod card | active, off, locked, always | preview/placeholder, lock badge, Details, switch checked/unchecked/disabled, hover lift | S01 |
| Switch (checkbox) | on/off | focus-visible, disabled | S01, S04, modals |
| Search input | mods, community, d2pfx, categories | placeholder, value, focus ring, clear button | S01, S05, S06 |
| Modal | sm, md, lg, xl | overlay, focus trap, Escape, close X, footer actions, loading, scroll | S02, S07, plugins |
| Toasts | info, success, error | enter animation, auto-dismiss | all |
| Download stack | determinate, indeterminate, finished, error | progress %, bytes, dismiss | patching + plugins |
| Log viewer | terminal body | info/warning/error/success/separator, timestamps, empty, autoscroll | S03 |
| Setting rows | checkbox, combo, input, number, slider, color, list, button | default, changed, advanced, force hint, focus | S04 |
| Method pills + viewer | tree, code, empty | active, hover, switch | S02 |
| Markdown block | notes, alerts, code, lists, links | empty fallback | S02, S07 |
| Plugin iframe | community, d2pfx, third-party | loading, loaded, error, localized | S05, S06 |

## Inferred data model

```
ModManifest  folder, name?, always, visual, order, category, dependencies[], conflicts[], skip_workshop_check,
             settings[] {key,type,text,default,items?,min?,max?,step?,var_type?,advanced?,force?}, browser?
             evidence: S01/S04, upstream mod-structure docs, built-in mods      confidence: high

ModStates    {mod_name: bool}  (config/mods.json, sorted keys, auto-filled for new mods)
             evidence: CLI `mods -j`, S01 toggles                               confidence: high

MainConfig   locale, output_locale, theme, patch_on_launch, fix_options, opt_into_rcs, steam_id, apply_for_all,
             opt_out_vpk_metadata, non_chunked_vpk, steam_root, steam_library, output_path, modconf{}, debug_env,
             community_* / d2pfx_* plugin keys
             evidence: settings.json, CLI `config -j`, S04                      confidence: high

States       cache/states.json: window_size, system_theme_init, ignore_workshop_download, ignored_update,
             announcements_seen[], community_installs{}, community_registry{}, d2pfx_installs{}, d2pfx{}, ...
             evidence: UI init, plugin APIs                                     confidence: high

CommunityRecord  key "type:name" -> {type, name, repo, tag, path | files[], plugin_id?}
             evidence: Community plugin install/uninstall                        confidence: high

D2PFXRecord  key "category::name[::label]" -> {source_date, folder} + mod manifest {browser:"d2pfx", name, category,
             author, sender, links[], tags[], version, label, source_date, order?}
             evidence: D2PFX plugin install manifest/notes                       confidence: high

VPKArtifact  <language_dir>/pakNN_dir.vpk (+ pakNN_000.vpk... chunks), markers: minify_mods.json,
             minify_version.txt, steam.inf, optional minify_vpk_mods.txt / maps/dota.vpk
             evidence: S03 terminal, patcher output, uninstall marker check      confidence: high

PluginManifest  id, name, category_conflicts[], settings[]
             evidence: plugins/community|d2pfx/manifest.json                     confidence: high
```

Relationships: MainConfig 1-1 modconf; ModStates 1-n Mod folders; CommunityRecord 1-1 installed mod/plugin/theme folder; D2PFXRecord 1-1 D2PFX mod folder; Plugin tabs 1-n Plugin folders.

## Feature matrix

See `features.csv`. 51 rows: must 31, should 13, could 7 (5 of the could rows are deliberate `skip` rows: Windows/macOS builds, vendored binaries/original previews, upstream community/website, original brand, Windows updater). After excluding the 5 skip rows and 2 clone-only rows (Arch packaging, tests), `parity.py` scores 44 counted rows: 30/30 counted must-haves done, feature parity 100.0. See `parity.md` for details and honest deviations.

## Out of scope (cannot or should not be cloned)

- Windows installer / portable exe / macOS app bundle and code signing (this clone targets Arch Linux, as asked; CLI/engine still keep platform guards).
- Vendoring Valve-derived compiled mod binaries and the original screenshot/preview art (the six compiled-asset mods fetch their game assets on first use from the project asset pack or upstream GPL repo; previews, logo, icons and UI are original).
- Upstream community links (Discord, Telegram, BuyMeACoffee) and upstream website hosting — replaced with the clone's GitHub repo/docs/issues.
- Upstream's Windows auto-updater (own releases page is opened instead; AUR/git update flow documented).
- The original's brand identity/logo/assets (own Arcane Violet palette, own logo and copy; project name `dota2-minify-linux` is user-mandated).

## Size

Screens 8, flows 8, entities 8. Hard parts: running the real Dota VPK/S2V/resourcecompiler pipeline on Linux (Wine, Workshop Tools extraction/download), Steam `localconfig.vdf`/`boot.vcfg` mutation safely across accounts, sandboxing registry archives and plugin/mod Python execution, keeping VPK v2 chunker/readers byte-compatible, iframe plugin isolation/theme/localization messaging, Wayland/WebKit stability fallback. Size: L (built as a working vertical slice first, then expanded to full parity with 99 unit/integration + 20 Playwright e2e tests).
