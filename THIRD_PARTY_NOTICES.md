# third-party notices

dota2-minify-linux is licensed under GPL-3.0-or-later (see `LICENSE`). It bundles or depends on the following third-party components:

| component | license | usage |
| --- | --- | --- |
| [vpk](https://github.com/ValvePython/vpk) 1.4.0 (vendored in `minify_linux/vpk`) | MIT | reading VPK archives; license in `minify_linux/vpk/LICENSE` |
| [json-with-comments](https://github.com/n-takumasa/json-with-comments) 1.3.0 (vendored in `minify_linux/jsonc`) | MIT | reading JSONC configs; license in `minify_linux/jsonc/LICENSE` |
| [typer](https://github.com/fastapi/typer) | MIT | CLI framework |
| [vdf](https://github.com/ValvePython/vdf) | MIT | Steam VDF files |
| [psutil](https://github.com/giampaolo/psutil) | BSD-3-Clause | process checks |
| [requests](https://github.com/psf/requests) | Apache-2.0 | downloads / catalogue queries |
| [defusedxml](https://github.com/tiran/defusedxml) | PSFL | safe XML parsing |
| [pywebview](https://pywebview.flowrl.com) | BSD-3-Clause | native WebView window (optional, system `python-pywebview`) |
| [ripgrep](https://github.com/BurntSushi/ripgrep) | Unlicense / MIT | blacklist directory/regex matching (system `ripgrep`) |
| [Source2Viewer-CLI](https://github.com/ValveResourceFormat/ValveResourceFormat) | MIT | decompiling compiled resources when Workshop Tools are used (downloaded on demand) |
| [Dota-Modding-Community workshoptools](https://github.com/Dota-Modding-Community/workshoptools) | see upstream | optional prebuilt resourcecompiler toolkit download |

## upstream and community data

- This project is an independent clean-room Linux rebuild inspired by [Dota2 Minify](https://github.com/Egezenn/dota2-minify) (GPL-3.0) by Egezenn and contributors. No upstream source files, UI code, copy or preview images are included.
- Built-in mod behavior, names and some manifest setting keys follow the upstream GPL-3.0 project so its mod ecosystem stays compatible; built-in mod manifests/notes/CSS/scripts here are rewritten fresh.
- The eight tiny compiled placeholder stubs in `minify_linux/assets/bin/blank-files/` are reused from the upstream repository (GPL-3.0) because blacklisting game files requires byte-compatible blank resources.
- Six compiled-asset mods (Dark Terrain, Tree Mod, Remove River, Revert Ping Sounds, Show NetWorth, Repopulate Unit Query HUD) fetch binary asset files on first use from the project's release asset `builtin-mod-assets.tar.gz`, which is built from the upstream GPL-3.0 repository, with the upstream repository tarball as fallback.
- Plugins talk to public third-party services: the Dota-Modding-Community registry, the D2PFX catalogue (h6rd/Dota2PornFxWeb with Hugging Face mirrors), Egezenn/OpenDotaGuides release assets and Egezenn/dota2-precompiled-grids release assets.
- Some compiled assets and placeholder resources originate from Dota 2 (Valve Corporation). This project is not affiliated with or endorsed by Valve Corporation.
