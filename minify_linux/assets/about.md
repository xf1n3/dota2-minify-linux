# dota2-minify-linux

Dota 2 mod patcher & toolkit rebuilt for Arch Linux with a native-feeling web UI and a full CLI.

## features

- **Patch without touching game files**: everything is packed into a single `pak66_dir.vpk` (chunked or single-file) in the selected language folder. Uninstalling removes only the paks this app created.
- **Mod toolkit**: blacklists with blank compiled placeholders, CSS styling injection, declarative XML edits, replacers, remaps, lifecycle scripts, drop-in `.vpk` mods, dependencies, conflicts and per-mod settings.
- **35 built-in mods**: performance, HUD, audio and visual tweaks, plus compiled-asset mods that fetch their binary assets on first use.
- **Community registry and D2PFX browser plugins**: install mods, themes and plugins from the community catalogue and browse cosmetic mod packs.
- **Arch-friendly**: native WebView or `--host` browser-app window, XDG data paths, wine-backed resourcecompiler, workspace/ripgrep detection, and automatic `prelaunch` re-patching through Steam launch options.
- **Localized and themeable**: English, Russian, Spanish, Turkish and Ukrainian UI, light/dark themes and community themes.

## credits

dota2-minify-linux is an independent Linux rebuild inspired by [Dota2 Minify](https://github.com/Egezenn/dota2-minify) by Egezenn and its contributors. Mod, plugin and theme definitions remain under their authors' licenses. Some compiled mod assets and placeholder resources originate from the Dota 2 modding community and Valve Corporation.

## license

GPL-3.0-or-later. See the License tab.
