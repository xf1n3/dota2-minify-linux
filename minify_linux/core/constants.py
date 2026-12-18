"""Paths and version constants that depend on the local Dota 2 / Steam install."""

import os

from core import base, mods_shared, steam

DOTA_DIR = os.path.join("steamapps", "common", "dota 2 beta")
GAME_DIR = os.path.join(DOTA_DIR, "game")

rescomp_override = os.path.exists(base.rescomp_override_dir)


def _library() -> str:
    return steam.LIBRARY or base.STEAM_DEFAULT_INSTALLATION_PATH


def _compile_paths(lib: str):
    minify_input = os.path.join(lib, DOTA_DIR, "content", "dota_addons", "minify")
    minify_output = os.path.join(lib, GAME_DIR, "dota_addons", "minify")
    game_rescomp = os.path.join(lib, GAME_DIR, "bin", "win64", "resourcecompiler.exe")
    return minify_input, minify_output, game_rescomp


game_resource_compiler_path = os.path.join(_library(), GAME_DIR, "bin", "win64", "resourcecompiler.exe")
minify_dota_compile_input_path, minify_dota_compile_output_path, _ = _compile_paths(_library())
dota_resource_compiler_path = game_resource_compiler_path


def recalc_rescomp_dirs():
    """Switch compiler paths to config/rescomproot when the extracted tools exist."""
    global minify_dota_compile_input_path, minify_dota_compile_output_path, dota_resource_compiler_path, rescomp_override
    global game_resource_compiler_path
    lib = _library()
    rescomp_override = os.path.exists(base.rescomp_override_dir)
    game_rescomp = os.path.join(lib, GAME_DIR, "bin", "win64", "resourcecompiler.exe")
    game_resource_compiler_path = game_rescomp
    if rescomp_override and not os.path.exists(game_rescomp):
        minify_dota_compile_input_path = os.path.join(base.rescomp_override_dir, "content", "dota_addons", "minify")
        minify_dota_compile_output_path = os.path.join(base.rescomp_override_dir, "game", "dota_addons", "minify")
        dota_resource_compiler_path = os.path.join(
            base.rescomp_override_dir, "game", "bin", "win64", "resourcecompiler.exe"
        )
    else:
        minify_dota_compile_input_path = os.path.join(lib, DOTA_DIR, "content", "dota_addons", "minify")
        minify_dota_compile_output_path = os.path.join(lib, GAME_DIR, "dota_addons", "minify")
        dota_resource_compiler_path = game_rescomp


recalc_rescomp_dirs()

minify_dota_tools_required_path = os.path.join(_library(), DOTA_DIR, "content", "dota_dutch")
minify_default_dota_pak_output_path = os.path.join(_library(), GAME_DIR, "dota_dutch")

minify_dota_possible_language_output_paths = [
    os.path.join(_library(), GAME_DIR, f"dota_{lang}")
    for lang in (
        "brazilian", "bulgarian", "czech", "danish", "dutch", "finnish", "french", "german", "greek",
        "hungarian", "italian", "japanese", "koreana", "latam", "norwegian", "polish", "portuguese",
        "romanian", "russian", "schinese", "spanish", "swedish", "tchinese", "thai", "turkish",
        "ukrainian", "vietnamese",
    )
]

LOCALE_ALIASES = {"english": "dutch"}
LOCALE_MOD_REQUIREMENTS = {"english": ["#English Fix"]}


def resolve_locale(locale):
    return LOCALE_ALIASES.get(locale, locale)


minify_output_list = [
    "english", "brazilian", "bulgarian", "czech", "danish", "dutch", "finnish", "french", "german", "greek",
    "hungarian", "italian", "japanese", "koreana", "latam", "norwegian", "polish", "portuguese", "romanian",
    "russian", "schinese", "spanish", "swedish", "tchinese", "thai", "turkish", "ukrainian", "vietnamese",
]

## base game
dota2_executable = os.path.join(_library(), base.DOTA_EXECUTABLE_PATH)
dota2_tools_executable = os.path.join(_library(), base.DOTA_TOOLS_EXECUTABLE_PATH)
dota_game_pak_path = os.path.join(_library(), GAME_DIR, "dota", "pak01_dir.vpk")
dota_core_pak_path = os.path.join(_library(), GAME_DIR, "core", "pak01_dir.vpk")
dota_steam_inf_path = os.path.join(_library(), GAME_DIR, "dota", "steam.inf")

dota_tools_paths = [
    os.path.join(_library(), GAME_DIR, "bin"),
    os.path.join(_library(), GAME_DIR, "core"),
    os.path.join(_library(), GAME_DIR, "dota", "bin"),
    os.path.join(_library(), GAME_DIR, "dota", "tools"),
    os.path.join(_library(), GAME_DIR, "dota", "gameinfo.gi"),
]
dota_tools_extraction_paths = [
    os.path.join(base.rescomp_override_dir, "game", "bin"),
    os.path.join(base.rescomp_override_dir, "game", "core"),
    os.path.join(base.rescomp_override_dir, "game", "dota", "bin"),
    os.path.join(base.rescomp_override_dir, "game", "dota", "tools"),
    os.path.join(base.rescomp_override_dir, "game", "dota", "gameinfo.gi"),
]

s2v_cli_ver = "21.1"
rg_ver = "15.2.0"

s2v_executable = "Source2Viewer-CLI"
rg_executable = "rg"

if base.MACHINE in ("aarch64", "arm64"):
    s2v_latest = f"https://github.com/ValveResourceFormat/ValveResourceFormat/releases/download/{s2v_cli_ver}/cli-linux-arm64.zip"
elif base.MACHINE in ("armv7l", "arm"):
    s2v_latest = f"https://github.com/ValveResourceFormat/ValveResourceFormat/releases/download/{s2v_cli_ver}/cli-linux-arm.zip"
else:
    s2v_latest = f"https://github.com/ValveResourceFormat/ValveResourceFormat/releases/download/{s2v_cli_ver}/cli-linux-x64.zip"

if base.MACHINE in ("aarch64", "arm64"):
    rg_latest = f"https://github.com/BurntSushi/ripgrep/releases/download/{rg_ver}/ripgrep-{rg_ver}-aarch64-unknown-linux-gnu.tar.gz"
elif base.MACHINE in ("armv7l", "arm"):
    rg_latest = f"https://github.com/BurntSushi/ripgrep/releases/download/{rg_ver}/ripgrep-{rg_ver}-armv7-unknown-linux-gnueabihf.tar.gz"
elif base.ARCHITECTURE == "32bit":
    rg_latest = f"https://github.com/BurntSushi/ripgrep/releases/download/{rg_ver}/ripgrep-{rg_ver}-i686-unknown-linux-gnu.tar.gz"
else:
    rg_latest = f"https://github.com/BurntSushi/ripgrep/releases/download/{rg_ver}/ripgrep-{rg_ver}-x86_64-unknown-linux-musl.tar.gz"

rg_exec_path = os.path.join(".", rg_executable)
s2v_exec_path = os.path.join(".", s2v_executable)

mods_shared.scan_mods()
mods_alphabetical = mods_shared.mods_alphabetical
mods_with_order = mods_shared.mods_with_order
visually_unavailable_mods = mods_shared.visually_unavailable_mods
visually_available_mods = mods_shared.visually_available_mods
mod_dependencies_list = mods_shared.mod_dependencies_list
mod_conflicts_list = mods_shared.mod_conflicts_list
