# Brand: dota2-minify-linux

## Name

`dota2-minify-linux` — mandated by the user for this clone (repo `xf1n3/dota2-minify-linux`, CLI `dota2-minify-linux`, package `dota2-minify-linux`). It is descriptive of the Linux rebuild; it intentionally references the upstream project for compatibility/credits.

Checks (screening only, not legal clearance):

| check | result |
| --- | --- |
| GitHub repo/handle `xf1n3/dota2-minify-linux` | to create/publish by user (auth pending); handle `xf1n3` belongs to the user |
| AUR package name | `dota2-minify-linux` — to submit; local `PKGBUILD` included |
| trademark / app stores | to run by user before any paid launch; this is a free GPL-3.0 desktop tool, not an app-store product |
| domain | not needed (no web service; GitHub repo + README only) |

Deviation from the generic Replica playbook: the name is fixed by the user rather than invented; upstream attribution URLs and asset-pack mirror URLs intentionally remain in code/docs (GPL attribution), while the original logo, palette and copy are replaced.

## Palette — “Arcane Violet”

Different family from the original's black/yellow brutalist look: cool indigo surface + deep violet accent + cyan highlight on the original logo mark.

| role | light | dark |
| --- | --- | --- |
| bg | `#f4f5fa` | `#0e1017` |
| surface | `#ffffff` | `#161925` |
| border | `#d3d8e8` | `#2c3247` |
| border-input | `#7d86a4` | `#646f94` |
| text | `#151929` | `#edf0fa` |
| text-muted | `#5d6580` | `#8f98b5` |
| accent | `#5238d6` | `#9a8cff` |
| on-accent | `#ffffff` | `#10121b` |
| danger | `#b42318` | `#ff7b72` |
| success | `#157347` | `#62d394` |
| highlight (logo gradient) | – | `#4fd6e8` |

Contrast report (`replica-design/contrast.py replica/design/tokens.json`): 9 pairs, 0 failing AA — text/bg 16.03, text/surface 17.46, muted/bg 5.30, muted/surface 5.77, on-accent/accent 7.25, accent/bg 6.66, danger/bg 6.04, success/bg 5.39, border-input/bg (UI) 4.02. Dark theme pairs measured manually: text/bg 16.69, muted/bg 6.63, muted/surface 6.11, accent/bg 6.85, on-accent/accent 6.73, border-input/input 3.65, danger/bg 7.54, success/bg 10.19. Axe e2e scans on Mods, Settings and Terminal report zero serious/critical contrast violations. Original brand colour `#ffd55e` is not used anywhere.

## Logo brief

- idea in one line: a sharp upward “minify” arrow/diamond rising out of a dark rounded tile with a cyan signal dot — cutting Dota 2's visual noise down to the essentials.
- mark type: symbol + wordmark (`dota2-minify-linux` set in UI bold sans; version chip beside it).
- must work at 16px (favicon) and 1024px app icon: mark is a bold geometric outline and a dot, no small text; tested at 64/256/512/1024px.
- deliverables present in repo: `packaging/dota2-minify-linux.png` (512px app icon, copy of `minify_linux/assets/bin/images/icon.png`), `logo.png` (256px), `favicon.png` (64px), `favicon.ico` (16/32/48/64), `docs/assets/logo.png`, source generator `scripts/gen_brand_assets.py`.
- must not resemble the original's mark: no shared shape/colour pair/letterform; original was only consulted to make sure we avoided its yellow/black styling; no original logo file is shipped.

## Voice

**direct, calm, lowercase** — not blunt, not salesy, not meme-heavy. It sounds like a maintainer explaining a tool to another Arch user: short sentences, real commands, no exclamation marks except in terminal success lines, no fake claims.

Do / Don't:
- do say exactly what happens to files; don't say “100% undetectable” or promise no bans.
- do show the copy-paste pacman/git commands; don't hide the prerequisites behind “just run it”.
- do name limits honestly (asset mods fetch binaries on first use, wine is required for resourcecompiler); don't pretend everything is bundled.
- do use lower-case headings and plain words like the user's other README; don't write marketing superlatives.
- do give attribution to upstream and mod authors; don't impersonate upstream, its community links or its logo.

10 most-seen strings (fresh wording, in `assets/locales/en.json`):
1. `button_patch` → **PATCH**; busy: **PATCHING...**
2. `app_tagline` → “Dota 2 mod patcher & toolkit for Arch Linux”
3. `mods_search_empty_title` → “Nothing matches that search”
4. `mods_search_empty_body` → “Try another name or clear the search box.”
5. `terminal_empty` → “Patching output will appear here.”
6. `success_terminal` → “Patch successful!”
7. `error_no_workshop_tools_found_terminal` → “Workshop Tools were not found in your game files. Mods that need them are disabled.”
8. `modal_workshop_download_message` → “Some mods need Dota 2's resourcecompiler to build HUD and interface changes. dota2-minify-linux can download a small prebuilt toolkit (~70 MB) and keep it in its config folder. Download it now?”
9. `failure_terminal` → “Patching failed!” (followed by “Check 'logs/crashlog.txt' for more info.”)
10. `modal_about_credits` → “A clean-room Linux rebuild inspired by Dota2 Minify by Egezenn and contributors. Mods, plugins and themes remain under their authors' licenses.”

## Sweep

`replica/brand.json` lists the original brand colour/domain/name markers as `avoid`. Because `dota2-minify` is part of the mandated project name and upstream URLs are kept for GPL attribution, an automated sweep reports those intentional matches (upstream credit links, asset-pack mirror, compatibility marker file names `minify_mods.json`/`minify_version.txt`). Every match was reviewed by hand: no original logo, screenshots, copy, CSS or preview art ships in `minify_linux/`; the only upstream-derived binaries are the eight tiny compiled placeholder stubs in `assets/bin/blank-files/` required for blacklist compatibility (credited in README).
