# Design system: dota2-minify-linux

Tokens live in `tokens.json` / `tokens.css` (light values, checked with `replica-design/contrast.py`: 9 pairs, 0 failing AA). The dark palette is the same roles in `minify_linux/assets/themes/dark.css`. Structural tokens (radii, spacing, shadows, motion) are defined in `minify_linux/assets/web/styles.css`; colours come only from theme variables, so community themes that target the classic Minify variable names (`--bg-primary`, `--accent`, `--card-bg`, ...) restyle the whole app.

## Palette (roles → light / dark)

| role | light | dark |
| --- | --- | --- |
| bg | `#f4f5fa` | `#0e1017` |
| surface | `#ffffff` | `#161925` |
| surface-2 / tertiary | `#e9ecf5` | `#1f2434` |
| border | `#d3d8e8` | `#2c3247` |
| border-input | `#7d86a4` (3.3:1 on bg) | `#646f94` (3.6:1 on input) |
| text | `#151929` | `#edf0fa` |
| text-secondary | `#434a63` | `#b6bdd4` |
| text-muted | `#5d6580` (5.3:1) | `#8f98b5` (6.1:1) |
| accent | `#5238d6` | `#9a8cff` |
| on-accent | `#ffffff` | `#10121b` |
| danger | `#b42318` | `#ff7b72` |
| success | `#157347` | `#62d394` |
| terminal-bg | `#10121a` | `#0a0c12` |

Type: Inter/Cantarell/Noto Sans (system fallback) for UI, JetBrains Mono/DejaVu Sans Mono for terminal/code. Scale used: 10/11 (badge, overline), 12–12.5 (meta, terminal), 13–14 (body, labels, buttons), 16–18 (modal/section titles), 20 (hero headings). Spacing: 4/6/8/10/12/14/16/18/20/24/28/32/48/64. Radius: 8 (sm controls), 10–12 (cards/buttons/inputs), 16 (modal), 999 (pills). Shadows: card, pop. Motion: 120/180 ms ease, loader spin/slide, pulse dot; `prefers-reduced-motion` collapses all animations.

## Components

**Button**
- variants: primary (accent fill), danger-outline (uninstall), danger (confirm destructive), ghost (tertiary/reset), sm, icon-btn (36×36 toolbar), link-btn (card Details), PATCH (large accent, min 132×40, letter-spacing .06em)
- states: default, hover (border accent + tertiary bg), active (accent fill / 1px press), focus-visible (2px ring, 2px offset), disabled (55% opacity, not-allowed), busy (icon spin + label changes, `aria` label kept)
- tokens: `--btn-bg`, `--btn-text`, `--btn-border`, `--accent`, `--accent-text`, radius 10 (8 for sm), font 13/650
- a11y: real `<button type="button">`, title+aria-label on icon buttons, text labels for tab buttons
- used on: all screens

**Tab bar**
- built-in tabs (Mods/Terminal/Settings) + dynamic plugin tabs in a pill container; active tab gets surface bg + accent icon; `role="tablist"`, `aria-selected`; Ctrl+Tab / Ctrl+Shift+Tab cycles; plugin iframes get `CYCLE_TAB` message for Ctrl+Tab inside frames
- used on: S01–S06

**Mod card**
- structure: `<article class="mod-card">` with a full-width thumbnail `<button class="mod-thumb">` (16:9 preview or initial-letter placeholder, badges overlay `aria-hidden` but included in the button's accessible name) + footer (name, Details button, 38×22 switch)
- variants: active (accent ring), off (dimmed/saturated-down preview), locked (lock badge "Needs workshop tools", disabled switch, thumb opens details), always (badge "Always on", disabled switch)
- states: hover lift + preview scale, focus-visible on thumb/Details/switch, optimistic toggle with focus restoration after grid re-render, empty grid state with clear-search action, placeholder for mods without preview
- tokens: `--card-bg`, `--card-border`, `--card-footer-bg`, `--card-preview-bg`, radius 12, shadow-card
- a11y: Space/Enter toggle via native checkbox; locked explains itself with text badge; axe `label-content-name-mismatch` clean
- used on: S01, S08

**Switch (checkbox)**
- 38×22 track, white knob 16px, accent when checked; real `<input type="checkbox">` overlaid at opacity 0 for native semantics + focus ring on `.track`; disabled state; used in Settings rows and mod cards
- used on: S01, S04, modals

**Search input**
- 40px height, 11px radius, leading search icon, optional clear button, focus accent border + 3px soft ring; used in mods toolbar, Community (no icon), D2PFX mods/categories
- states: placeholder, value, clear visible/hidden, no-results
- used on: S01, S05, S06

**Modal**
- overlay (backdrop blur, fade), panel width sm 560 / md 680 / lg 880 / xl 1040, max-height 88vh, head with icon+title+close, scrollable body, footer with actions right
- sizes/states: loading (spinner + loading label), content, error text, focus trap (Tab/Shift+Tab), Escape + overlay click when dismissible, non-dismissible legacy dialog, `data-autofocus` target, focus restored to trigger on close; body scroll locks by overflow (modal scrolls internally)
- used on: S02, S07, plugins, warnings

**Toast**
- bottom-left stack, icon + text, info/success/error border colours, 3.6 s auto-dismiss; `role="status"` on container; used for copied, reset, saved, errors, downloads finished/workshop status

**Download stack**
- bottom-right cards: name, close, progress bar (determinate %, indeterminate sliding bar), meta row bytes/status; states downloading/finished/error, auto-dismiss after 4 s; driven by pywebview JS events or host polling; used on: S03, Community/D2PFX installs, toolkit download, asset pack fetch

**Terminal / log viewer**
- dark terminal panel with toolbar (status dot idle/busy pulse, status text, spacer, auto-scroll checkbox, Copy, Clear) and scrollable body; log rows `[HH:MM:SS]` time (70% text = AA) + message in mono; types info/success/warning/error/separator; empty placeholder; multi-line wrapped via pre-wrap; `role="log" aria-live="polite"`; used on: S03

**Settings rows**
- section card with icon title + Reset (native/mod only), rows with label/hint left and control right; controls: checkbox switch, text input, select (humanized labels, raw values saved), number, range slider with value readout, colour picker + hex text (keeps 8-digit alpha suffix), list editor (remove/add), action button (plays icon + label, disables while running), `<details>` Advanced block inside native section; empty state when nothing to configure; buttons use labels from manifests localized with `&key`; used on: S04

**Method pills + viewer (mod details)**
- horizontal wrap pills with file icon, name, count badge (lines/files); active pill accent; viewer dark card with mono header + scrollable body: recursive `<details>` tree for directories, `<pre class="code-block">` for content, empty-file placeholder; used on: S02

**Markdown block**
- safe renderer (escapes HTML first, http/https/mailto links only, no remote images auto-load) for headings, bold/italic/strike, inline code, fenced code, lists, hr, blockquotes and GitHub alert variants NOTE/TIP/IMPORTANT/WARNING/CAUTION; used for mod notes, README in About, release notes, announcements; used on: S02, S07

**Plugin iframe**
- `srcdoc` iframe with transparent background, base CSS + active theme injected server-side, Ctrl+Tab relay script; parent messages: CYCLE_TAB (in), TAB_ACTIVE/LOCALE_CHANGED/MODS_UPDATED/SETTINGS_CHANGED (out), LOCALE_CHANGED/TAB_ACTIVE/SETTINGS_CHANGED/REFRESH_MODS/REFRESH_PLUGIN_TABS/REFRESH_THEME (in); iframe reaches backend through `window.parent.pywebview.api` (real in pywebview, fetch proxy in host mode); used on: S05, S06

**Empty states**
- centered icon, title, hint, optional clear/retry button; used for no mod search matches, empty settings (hidden when sections exist), plugin catalogue empty/error, offline errors with Retry, no installed mods, terminal empty text
- used on: S01, S03, S04, S05, S06

## Layout

- App shell: two-row header (brand+version+tagline + icon toolbar; tabs + UNINSTALL/PATCH) fixed top; panes fill remaining height (`100dvh`), each pane handles its own scroll so the header never scrolls away.
- Mod grid: `repeat(auto-fill, minmax(224px, 1fr))` (190px below 860px), max content region full width with 24px side padding; 1440px shows 5 columns, 390px shows 1 column with no horizontal overflow.
- Plugins: Community max-width 1380 centered grid; D2PFX 268px sidebar + fluid main grid (`minmax(218px, 1fr)`), stacked with horizontal category scroller below 820px.
- Modal breakpoints: 10px outer padding + internal 14px on ≤560px.
