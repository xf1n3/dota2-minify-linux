import json
import os
import shutil

import pytest
import vpk

import conditions
import helper
import patch as patch_mod
from pathlib import Path

from core import base, config, constants, localization, mods_shared, output
from patch import unins, vpk_utils


def _write_mod(mods_dir, name, files, manifest=None, states=None):
    from pathlib import Path

    folder = Path(mods_dir) / name
    folder.mkdir(parents=True, exist_ok=True)
    if manifest is not None:
        (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for rel, content in files.items():
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    if states is not None:
        states[name] = True


@pytest.fixture
def fake_dota(tmp_path, monkeypatch, isolated_base):
    root = tmp_path / "dota_lib"
    game = root / "steamapps/common/dota 2 beta/game"
    dota_dir = game / "dota"
    core_dir = game / "core"
    dota_dir.mkdir(parents=True)
    core_dir.mkdir(parents=True)

    game_src = tmp_path / "game_src"
    (game_src / "sounds/ambient/soundscapes").mkdir(parents=True)
    (game_src / "particles/sprays").mkdir(parents=True)
    (game_src / "sounds/ui").mkdir(parents=True)
    (game_src / "sounds/ambient/soundscapes/bats01.vsnd_c").write_bytes(b"BATS")
    (game_src / "particles/sprays/spray1.vpcf_c").write_bytes(b"SPRAY")
    (game_src / "particles/sprays/keep.vpcf_c").write_bytes(b"KEEP")
    (game_src / "sounds/ui/old.vsnd_c").write_bytes(b"OLD")
    (game_src / "sounds/ui/new.vsnd_c").write_bytes(b"NEWCONTENT")
    (game_src / "panorama/layout").mkdir(parents=True)
    (game_src / "panorama/layout/test.xml").write_text("<root><Panel id='A'/></root>", encoding="utf-8")
    vpk_utils.pack(str(game_src), str(dota_dir / "pak01_dir.vpk"), chunk_size=None)

    core_src = tmp_path / "core_src"
    (core_src / "panorama/styles").mkdir(parents=True)
    (core_src / "panorama/styles/core.css").write_text("A {}", encoding="utf-8")
    vpk_utils.pack(str(core_src), str(core_dir / "pak01_dir.vpk"), chunk_size=None)

    steam_inf = dota_dir / "steam.inf"
    steam_inf.write_text("ClientVersion=1234\nServerVersion=1234\n", encoding="utf-8")

    out_dir = game / "dota_russian"
    out_dir.mkdir(parents=True)
    compile_in = root / "content/dota_addons/minify"
    compile_out = game / "dota_addons/minify"
    tools_required = root / "content/dota_dutch"

    monkeypatch.setattr(constants, "dota_game_pak_path", str(dota_dir / "pak01_dir.vpk"))
    monkeypatch.setattr(constants, "dota_core_pak_path", str(core_dir / "pak01_dir.vpk"))
    monkeypatch.setattr(constants, "dota_steam_inf_path", str(steam_inf))
    monkeypatch.setattr(constants, "dota_resource_compiler_path", str(root / "missing_resourcecompiler.exe"))
    monkeypatch.setattr(constants, "game_resource_compiler_path", str(root / "missing_resourcecompiler.exe"))
    monkeypatch.setattr(constants, "minify_dota_compile_input_path", str(compile_in))
    monkeypatch.setattr(constants, "minify_dota_compile_output_path", str(compile_out))
    monkeypatch.setattr(constants, "minify_dota_tools_required_path", str(tools_required))
    monkeypatch.setattr(constants, "minify_dota_possible_language_output_paths", [str(out_dir)])
    monkeypatch.setattr(constants, "minify_default_dota_pak_output_path", str(out_dir))
    monkeypatch.setattr(constants, "recalc_rescomp_dirs", lambda: None)
    monkeypatch.setattr(constants, "rg_executable", "rg")
    monkeypatch.setattr(constants, "s2v_executable", "Source2Viewer-CLI")
    monkeypatch.setattr(conditions, "workshop_installed", False)
    monkeypatch.setattr(conditions, "is_dota_running", lambda *a, **k: False)
    monkeypatch.setattr(helper, "output_path", str(out_dir))
    monkeypatch.setattr(patch_mod, "_apply_launch_option_fixes", lambda: None)
    localization.load_headless()

    cfg = {
        "output_locale": "russian",
        "output_path": str(out_dir),
        "fix_options": False,
        "theme": "light",
        "locale": "en",
    }
    config.write_json_file(base.main_config_file_dir, cfg)
    config.write_json_file(base.mods_config_dir, {})
    return {
        "root": root,
        "game": game,
        "dota_dir": dota_dir,
        "core_dir": core_dir,
        "out_dir": out_dir,
        "compile_in": compile_in,
        "compile_out": compile_out,
        "tools_required": tools_required,
        "steam_inf": steam_inf,
    }


def _prepare_mods(env):
    mods_dir = base.mods_dir
    states = {}
    _write_mod(
        mods_dir,
        "Alpha",
        {
            "blacklist.txt": "sounds/ambient/soundscapes/bats01.vsnd_c\n**particles/sprays/.*\\.vpcf_c\n--particles/sprays/keep.vpcf_c\n",
            "files/alpha.txt": "hello alpha",
            "manifest.json": json.dumps({"settings": [{"key": "flag", "default": True}]}),
        },
        manifest=None,
        states=states,
    )
    beta_src = os.path.join(mods_dir, "_beta_src")
    os.makedirs(os.path.join(beta_src, "custom"), exist_ok=True)
    with open(os.path.join(beta_src, "custom", "drop.txt"), "w", encoding="utf-8") as f:
        f.write("dropped")
    vpk_utils.pack(beta_src, os.path.join(mods_dir, "Beta.vpk"), chunk_size=None)
    shutil.rmtree(beta_src)
    states["Beta.vpk"] = True
    _write_mod(
        mods_dir,
        "Gamma",
        {
            "files/gamma.txt": "hello gamma",
            "replacer.json": json.dumps({"sounds/ui/old.vsnd_c": "sounds/ui/new.vsnd_c"}),
            "script.py": "import os\nfrom core import constants\n"
            "def main():\n    os.makedirs(constants.minify_dota_compile_output_path, exist_ok=True)\n    "
            "open(os.path.join(constants.minify_dota_compile_output_path, 'script_ran.txt'), 'w').write('yes')\n"
            "    return True\n",
        },
        states=states,
    )
    config.write_json_file(base.mods_config_dir, states)
    mods_shared.scan_mods()
    return states


def test_patcher_builds_pak_with_blank_dropin_replacer_and_metadata(fake_dota, capsys):
    _prepare_mods(fake_dota)
    patch_mod.patcher(number=66)
    out_pak = fake_dota["out_dir"] / "pak66_dir.vpk"
    assert out_pak.exists(), capsys.readouterr().out
    assert (fake_dota["out_dir"] / "pak66_000.vpk").exists()

    pak = vpk.open(str(out_pak))
    names = set(pak)
    blank_dir = base.blank_files_dir
    assert pak["sounds/ambient/soundscapes/bats01.vsnd_c"].read() == open(
        os.path.join(blank_dir, "blank.vsnd_c"), "rb"
    ).read()
    assert pak["particles/sprays/spray1.vpcf_c"].read() == open(
        os.path.join(blank_dir, "blank.vpcf_c"), "rb"
    ).read()
    assert "particles/sprays/keep.vpcf_c" not in names
    assert pak["custom/drop.txt"].read() == b"dropped"
    assert pak["alpha.txt"].read() == b"hello alpha"
    assert pak["gamma.txt"].read() == b"hello gamma"
    assert pak["script_ran.txt"].read() == b"yes"
    assert pak["sounds/ui/old.vsnd_c"].read() == b"NEWCONTENT"
    for marker in ("minify_mods.json", "minify_version.txt", "steam.inf"):
        assert marker in names
    assert pak["minify_version.txt"].read().decode() == base.VERSION
    assert pak["steam.inf"].read().decode().startswith("ClientVersion=1234")

    # compile workspace and temporary language addon folders are cleaned up
    assert not os.path.exists(fake_dota["compile_in"])
    assert not os.path.exists(fake_dota["compile_out"])
    assert not os.path.exists(os.path.join(base.base_dir, "vpk_build"))
    # caches updated
    assert os.path.exists(base.dota_steam_inf_cache)
    assert os.path.exists(base.gamepakcontents_file_dir)


def test_mods_string_compiles_only_requested_mods(fake_dota):
    _prepare_mods(fake_dota)
    patch_mod.patcher(number=67, mods_string="gamma")
    pak = vpk.open(str(fake_dota["out_dir"] / "pak67_dir.vpk"))
    assert "gamma.txt" in pak and "script_ran.txt" in pak
    assert "alpha.txt" not in pak and "custom/drop.txt" not in pak
    assert pak["sounds/ui/old.vsnd_c"].read() == b"NEWCONTENT"
    # unknown mods do not build anything
    patch_mod.patcher(number=68, mods_string="does-not-exist")
    assert not (fake_dota["out_dir"] / "pak68_dir.vpk").exists()


def test_non_chunked_vpk_is_single_file(fake_dota):
    _prepare_mods(fake_dota)
    config.set("non_chunked_vpk", True)
    patch_mod.patcher(number=69)
    assert (fake_dota["out_dir"] / "pak69_dir.vpk").exists()
    assert not (fake_dota["out_dir"] / "pak69_000.vpk").exists()
    pak = vpk.open(str(fake_dota["out_dir"] / "pak69_dir.vpk"))
    assert "alpha.txt" in pak


def test_conflicts_abort_patch(fake_dota, capsys):
    mods_dir = Path(base.mods_dir)
    (mods_dir / "ConfA").mkdir()
    (mods_dir / "ConfA" / "manifest.json").write_text(json.dumps({"conflicts": ["ConfB"]}), encoding="utf-8")
    (mods_dir / "ConfB").mkdir()
    config.write_json_file(base.mods_config_dir, {"ConfA": True, "ConfB": True})
    mods_shared.scan_mods()
    patch_mod.patcher(number=70)
    out = capsys.readouterr().out
    assert not (fake_dota["out_dir"] / "pak70_dir.vpk").exists()
    assert "Conflicts detected" in out


def test_dependency_enables_required_mod(fake_dota):
    mods_dir = Path(base.mods_dir)
    (mods_dir / "Dependant").mkdir()
    (mods_dir / "Dependant" / "manifest.json").write_text(
        json.dumps({"dependencies": ["Requirement"]}), encoding="utf-8"
    )
    (mods_dir / "Requirement").mkdir()
    config.write_json_file(base.mods_config_dir, {"Dependant": True, "Requirement": False})
    mods_shared.scan_mods()
    patch_mod.patcher(number=71)
    assert config.read_json_file(base.mods_config_dir).get("Requirement") is True


def test_uninstall_removes_only_created_paks_and_runs_hooks(fake_dota):
    mods_dir = Path(base.mods_dir)
    states = {}
    marker = os.path.join(base.config_dir, "uninstall_ran.txt")
    _write_mod(
        mods_dir,
        "UninstallHook",
        {"script_uninstall.py": "import os\nfrom core import base\n"
         "def main():\n    open(os.path.join(base.config_dir, 'uninstall_ran.txt'), 'w').write('ok')\n    return True\n"},
        states=states,
    )
    config.write_json_file(base.mods_config_dir, {**states, "UninstallHook": False})
    mods_shared.scan_mods()
    patch_mod.patcher(number=66)
    out_dir = fake_dota["out_dir"]
    assert (out_dir / "pak66_dir.vpk").exists()
    foreign = out_dir / "pak70_dir.vpk"
    foreign.write_text("not a minify pak", encoding="utf-8")
    foreign_chunk = out_dir / "pak70_000.vpk"
    foreign_chunk.write_text("chunk", encoding="utf-8")
    maps_dir = out_dir / "maps"
    maps_dir.mkdir()
    vpk_utils.pack(str(fake_dota["core_dir"]), str(maps_dir / "dota.vpk"), chunk_size=None)

    unins.uninstall()
    assert not (out_dir / "pak66_dir.vpk").exists()
    assert not (out_dir / "pak66_000.vpk").exists()
    assert foreign.exists() and foreign_chunk.exists()
    assert os.path.exists(marker)
    # foreign maps dir survives because it is not a minify pak
    assert (maps_dir / "dota.vpk").exists()


def test_uninstall_removes_minify_maps_and_wipe(fake_dota, monkeypatch, capsys):
    out_dir = fake_dota["out_dir"]
    maps_dir = out_dir / "maps"
    maps_src = fake_dota["root"] / "maps_src"
    maps_src.mkdir()
    (maps_src / "minify_version.txt").write_text(base.VERSION, encoding="utf-8")
    vpk_utils.pack(str(maps_src), str(maps_dir / "dota.vpk") if maps_dir.mkdir() is None else "", chunk_size=None)
    assert vpk_utils.is_minify_pak(str(maps_dir / "dota.vpk"))
    unins.uninstall()
    assert not maps_dir.exists()

    # wipe deletes the whole language folder
    other = fake_dota["root"] / "dota_lang_wipe"
    other.mkdir()
    (other / "manual.txt").write_text("x", encoding="utf-8")
    monkeypatch.setattr(constants, "minify_dota_possible_language_output_paths", [str(other)])
    unins.wipe()
    assert not other.exists()


def test_patcher_aborts_when_dota_missing(fake_dota, monkeypatch, capsys):
    monkeypatch.setattr(constants, "dota_game_pak_path", str(fake_dota["root"] / "nope/pak01_dir.vpk"))
    patch_mod.patcher(number=80)
    out = capsys.readouterr().out
    assert not (fake_dota["out_dir"] / "pak80_dir.vpk").exists()
    assert "Dota 2 was not found" in out or "not found" in out.lower()


def test_explicit_vpk_mods_and_order(fake_dota):
    # a .vpk mod with the same file as a later folder mod keeps the folder mod's version
    env = fake_dota
    mods_dir = Path(base.mods_dir)
    src = env["root"] / "base_vpk_src"
    (src / "custom").mkdir(parents=True)
    (src / "custom/conflict.txt").write_text("from vpk", encoding="utf-8")
    vpk_utils.pack(str(src), os.path.join(mods_dir, "BaseLayer.vpk"), chunk_size=None)
    _write_mod(mods_dir, "Override", {"files/custom/conflict.txt": "from folder"})
    config.write_json_file(base.mods_config_dir, {"BaseLayer.vpk": True, "Override": True})
    mods_shared.scan_mods()
    patch_mod.patcher(number=72)
    pak = vpk.open(str(env["out_dir"] / "pak72_dir.vpk"))
    assert pak["custom/conflict.txt"].read() == b"from folder"
