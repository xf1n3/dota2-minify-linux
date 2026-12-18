# Parity report: dota2-minify-linux vs Dota2 Minify

Date: 2026-12-18
Tools: `replica-diff/parity.py replica/features.csv`, `replica-diff/imgdiff.py` (structure-only layout diff, ignores colour)

## Verdict

**Shippable (Arch Linux desktop parity)** — all counted must-haves are done, feature parity **100.0 / 100** on the weighted matrix (44 counted rows: 30 must, 9 should, 5 could after excluding upstream-only/platform rows), 5 `skip` rows are deliberate clean-room/scope choices, 100 pytest + 20 Playwright e2e tests green, axe scans clean on Mods/Settings/Terminal, one real-Dota dry run passed.

Honest notes where this is a rebuild, not a byte-for-byte fork:

- Built-in mods use fresh manifests/notes/CSS/scripts and compact directory/regex blacklists that target the same effect rather than copying the upstream curated lists line for line; the six compiled-asset mods fetch their game binary files on first use (release asset → upstream GPL tarball fallback) instead of vendoring Valve-derived binaries.
- UI is a fresh design (Arcane Violet palette, own layout/copy/icons/preview cards) so the structural layout diff against the upstream screenshots is intentionally low; behaviour parity is what is scored above.
- Platform scope is Arch Linux only (Windows installer/macOS bundle skipped by request); CLI/engine keep original platform guards.
- Upstream community links/website/Windows auto-updater are replaced with this repo's GitHub pages/releases.

## Feature parity

```
python3 .opencode/skills/replica-diff/parity.py replica/features.csv
Parity: 100.0 / 100
features 100.0  (44 counted, must-haves 30 of 30 done)
core patching 100.0 (17) · modding engine 100.0 (11) · built-in mods 100.0 (5) · experience 100.0 (7) · plugins 100.0 (3) · cli 100.0 (1)
Missing: nothing. Every counted feature is done.
```

Left out on purpose (`skip`, not scored): Windows/macOS builds, vendoring Valve-derived compiled assets/original previews, upstream Discord/Telegram/BuyMeACoffee/website hosting, original logo/brand identity, upstream Windows auto-updater. Extra rows not in the original (not scored): Arch packaging (install.sh/PKGBUILD/desktop/icon) and test suites.

## Layout diff (structure, colour ignored)

Reference screenshots are the public upstream docs screenshots saved in `replica/screens/` (never shipped); clone screenshots are 1440×900 captures of the live `--host` UI in `replica/clone-screens/`.

| screen | original | clone | layout score | reading |
| --- | --- | --- | --- | --- |
| mods grid | `screens/original-mods.png` (1920×1080) | `clone-screens/S01-mods.png` | **30.6** different | original shows a different window/content composition; clone is 11% taller with two-row header, search toolbar and 5-column card grid. Diff: `diffs/S01.png` |
| settings | `screens/original-settings.png` | `clone-screens/S03-settings.png` | **16.7** different | clone groups settings into full-width cards with a top toolbar; original pane uses a different split. Diff: `diffs/S03.png` |
| details | `screens/original-details.png` | `clone-screens/S02-mod-details.png` | **6.4** different | clone shows preview → notes → method pills → viewer in one scrollable modal; original uses a different modal layout. Diff: `diffs/S02.png` |

Layout parity was not chased: the Replica method says parity is "does the same job", and the design system deliberately gives the clone its own palette, typography, spacing and logo. Screens S04–S07 (terminal, community, d2pfx, mobile) have no direct upstream reference screenshots in the repo and were checked against the recon map instead.

## Behaviour diff (walked through both apps)

| flow | original does | clone does | fix or keep |
| --- | --- | --- | --- |
| Prelaunch launch option | moves tokens after `%command%` into the prefix (`gamemoderun` ends up after `%command%`) | prefixes the whole original option string, keeping wrappers/args intact; appends `%command%` only if missing | **keep clone fix** (documented BUG-004) |
| Replacer | copies source file into target directory preserving source basename | copies to exact target path | **keep clone fix** (BUG-005) |
| CSS injection repeated | duplicates rule bodies sharing @define/@keyframes names across runs | idempotent: detects body present, restores definitions only | **keep clone fix** (BUG-007) |
| `patch --mods-string` | crashes due to `utils` shadowing | works with escapes and case-insensitive names | **keep clone fix** (BUG-003) |
| Settings JSON list | upstream config loader accepts it | clone now accepts dict/list in `read_config_file` | **keep** (BUG-002) |
| Offline plugins | D2PFX returns empty list silently; errors can stay in old language | clear error banner + Retry, localized via key/detail on live language switch | **keep clone improvement** (BUG-008/009) |
| Prelaunch native command | uses `sys.executable prelaunch` on Linux (wrong for a CLI wrapper) | resolves `dota2-minify-linux` launcher (`which`, `~/.local/bin`, `/usr/bin`, repo launcher) automatically | **keep clone fix** |
| Steam account selection | falls back to `None` path when steam_id unset | selects all accounts when `apply_for_all`, else configured id, else first account with Dota data | **keep** |
| Core loop clicks | select mod → PATCH → logs → UNINSTALL confirm | same (2 clicks for patch+uninstall) | parity |
| Plugins | Community/D2PFX tabs via iframes and pywebview API bridge | same pattern; custom plugin UIs built with same backend APIs/actions and parent messaging | parity (fresh UI code) |
| Data location | config/mods inside app directory | XDG data home (`~/.local/share/dota2-minify-linux`), `D2ML_HOME` override; environment/CLI/plugin APIs unchanged | intentional Arch improvement, documented |
| Built-in compiled-asset mods | binary assets vendored in repo | first-use download from release asset / upstream GPL tarball, cached locally | intentional clean-room trade-off, documented |

## Top five things to do next

1. Push repo + tag `v2.0.2` and run the release workflow so `builtin-mod-assets.tar.gz` exists on the latest release (asset mods then skip the upstream fallback).
2. Submit `PKGBUILD` to the AUR (`dota2-minify-linux`) once the tag is live.
3. Manually verify the native GTK pywebview window and a real Workshop Tools/Wine `resourcecompiler` compile on a desktop with the DLC.
4. Publish the community registry / upstream repo release notes so announcements.json can carry real entries.
5. Consider upstreaming the generic engine fixes (VPK dotfile handling, idempotent CSS injection, `--mods-string` import shadow) as separate PRs/notes to Dota2 Minify if desired (keep clone attribution clean).
