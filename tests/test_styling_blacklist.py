import os
import shutil

import pytest

import conditions
import helper
from core import base, config, constants
from patch import blacklist, styling


def test_apply_styles_to_file_replaces_defines_keyframes_and_dedupes(tmp_path):
    css_file = tmp_path / "style.css"
    css_file.write_text(
        "@define OLD: 1px;\n@define SHARED: red;\n@keyframes spin { from { opacity: 0; } to { opacity: 1; } }\n"
        "@keyframes keep { from { opacity: 0; } }\n.EXISTING { color: blue; }\n",
        encoding="utf-8",
    )
    style_one = "@define SHARED: green;\n@keyframes spin { from { transform: none; } }\n.NEW { color: red; }"
    style_two = ".OTHER { color: green; }"
    styling.apply_styles_to_file((str(css_file), [style_one, style_two]))
    content = css_file.read_text(encoding="utf-8")
    assert "OLD: 1px" in content
    assert "SHARED: red" not in content and "@define SHARED: green;" in content
    assert "opacity: 1" not in content and "transform: none" in content
    assert "@keyframes keep" in content
    assert content.count(".NEW { color: red; }") == 1
    assert ".OTHER { color: green; }" in content
    # applying the same styles again does not duplicate them
    styling.apply_styles_to_file((str(css_file), [style_one, style_two]))
    again = css_file.read_text(encoding="utf-8")
    assert again.count(".NEW { color: red; }") == 1
    assert again.count("@keyframes spin") == 1


def test_parse_styling_file_markers_conditions_and_extracts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    os.makedirs("vpk_build", exist_ok=True)
    css = tmp_path / "styling.css"
    css.write_text(
        "/* if:flag */\n"
        "/* c:panorama/styles/core_style */\n"
        ".Core { color: <&color>; }\n"
        "/* g:panorama/styles/game_style */\n"
        ".Game { margin: <&margin>; }\n"
        "/* endif */\n"
        "/* g:panorama/styles/empty */\n",
        encoding="utf-8",
    )
    cfg = {
        "settings": [
            {"key": "flag", "default": True},
            {"key": "color", "default": "red"},
            {"key": "margin", "default": "2px"},
        ]
    }
    dictionary = {}
    core_extracts, dota_extracts = [], []
    styling.parse_styling_file(str(css), cfg, "MyMod", {"margin": "4px"}, dictionary, core_extracts, dota_extracts)
    assert core_extracts == ["panorama/styles/core_style.vcss_c"]
    assert dota_extracts == ["panorama/styles/game_style.vcss_c"]
    values = list(dictionary.values())
    assert values[0][0] == "!panorama/styles/core_style"
    assert ".Core { color: red; }" in values[0][1]
    assert values[1][0] == "panorama/styles/game_style"
    assert ".Game { margin: 4px; }" in values[1][1]
    assert os.path.isdir("vpk_build/panorama/styles")
    # an empty block is ignored
    assert len(dictionary) == 2

    # with the condition off nothing is registered
    dictionary2 = {}
    styling.parse_styling_file(str(css), cfg, "MyMod", {"flag": False}, dictionary2, [], [])
    assert dictionary2 == {}


@pytest.fixture
def blacklist_env(tmp_path, monkeypatch, isolated_base):
    out = tmp_path / "compile_out"
    out.mkdir()
    gamepak = tmp_path / "gamepakcontents.txt"
    gamepak.write_text(
        "\n".join(
            [
                "sounds/ambient/a.vsnd_c",
                "sounds/ambient/b.vsnd_c",
                "particles/sprays/one.vpcf_c",
                "particles/sprays/two.vpcf_c",
                "particles/other/three.vpcf_c",
                "materials/test/tex.vtex_c",
                "panorama/styles/x.vcss_c",
                "models/props_nature/tree.vmdl_c",
                "models/props_nature/extra/leaf.vmat_c",
                "models/props_nature_extra/other.vmdl_c",
                "particles/models/props_nature/snapshot.vsnap_c",
                "sounds/items/river_paint.vsnd_c",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    rg = shutil.which("rg")
    if not rg:
        pytest.skip("ripgrep is required for blacklist tests")
    monkeypatch.setattr(constants, "rg_exec_path", rg)
    monkeypatch.setattr(constants, "rg_executable", rg)
    monkeypatch.setattr(constants, "minify_dota_compile_output_path", str(out))
    monkeypatch.setattr(base, "gamepakcontents_file_dir", str(gamepak))
    monkeypatch.setattr(base, "log_warnings", str(tmp_path / "warnings.txt"))
    return out, tmp_path


def test_blacklist_processes_literals_patterns_conditions_and_exclusions(blacklist_env):
    out, tmp_path = blacklist_env
    bl = tmp_path / "blacklist.txt"
    bl.write_text(
        "# comment\n"
        "#if:flag\n"
        "sounds/ambient/a.vsnd_c\n"
        "#endif\n"
        ">>particles/other\n"
        "**particles/sprays/.*\\.vpcf_c\n"
        "--particles/sprays/two.vpcf_c\n"
        "*-particles/sprays/one\\.vpcf_c\n"
        "panorama/styles/x.vcss_c\n"
        "invalid/not_blank.txt\n",
        encoding="utf-8",
    )
    cfg = {"settings": [{"key": "flag", "default": True}]}
    blacklist.process(str(bl), "TestMod", [".vsnd_c", ".vpcf_c", ".vtex_c", ".vcss_c"], mod_cfg=cfg, mod_settings={})
    copied = set()
    for root, _dirs, files in os.walk(out):
        for f in files:
            copied.add(os.path.relpath(os.path.join(root, f), out).replace("\\", "/"))
    assert "sounds/ambient/a.vsnd_c" in copied
    assert "particles/other/three.vpcf_c" in copied
    assert "particles/sprays/one.vpcf_c" not in copied  # excluded by *-
    assert "particles/sprays/two.vpcf_c" not in copied  # excluded by --
    assert "panorama/styles/x.vcss_c" in copied
    blank = os.path.join(base.blank_files_dir, "blank.vcss_c")
    assert open(os.path.join(out, "panorama/styles/x.vcss_c"), "rb").read() == open(blank, "rb").read()
    warnings = open(base.log_warnings, encoding="utf-8").read()
    assert "Invalid Extension" in warnings and "invalid/not_blank.txt" in warnings


def test_blacklist_anchors_directory_prefixes_and_handles_exact_file_targets(blacklist_env):
    out, tmp_path = blacklist_env
    bl = tmp_path / "blacklist.txt"
    bl.write_text(
        ">>models/props_nature\n"
        ">>sounds/items/river_paint.vsnd_c\n"
        "**particles/models/.*\\.vsnap_c\n",
        encoding="utf-8",
    )
    blacklist.process(
        str(bl),
        "TestMod",
        [".vsnd_c", ".vpcf_c", ".vtex_c", ".vcss_c", ".vmdl_c", ".vmat_c"],
        mod_cfg={},
        mod_settings={},
    )
    copied = set()
    for root, _dirs, files in os.walk(out):
        for f in files:
            copied.add(os.path.relpath(os.path.join(root, f), out).replace("\\", "/"))
    assert "models/props_nature/tree.vmdl_c" in copied
    assert "models/props_nature/extra/leaf.vmat_c" in copied
    assert "sounds/items/river_paint.vsnd_c" in copied
    # ">>models/props_nature" must not match "particles/models/..." or a sibling prefix.
    assert "particles/models/props_nature/snapshot.vsnap_c" not in copied
    assert "models/props_nature_extra/other.vmdl_c" not in copied
    # matched files with an unsupported extension are skipped cleanly
    assert not os.path.exists(base.log_warnings)


def test_minify_effects_keep_hero_attacks_and_tp_scrolls_visible(blacklist_env):
    out, tmp_path = blacklist_env
    gamepak = base.gamepakcontents_file_dir
    with open(gamepak, "a", encoding="utf-8") as f:
        f.write(
            "\n".join(
                [
                    "particles/base_attacks/ranged_hero.vpcf_c",
                    "particles/base_attacks/ranged_hero_trail.vpcf_c",
                    "particles/units/heroes/hero_axe/axe_base_attack.vpcf_c",
                    "particles/items2_fx/teleport_start.vpcf_c",
                    "particles/items2_fx/teleport_end.vpcf_c",
                    "particles/items2_fx/neutralitem_teleport.vpcf_c",
                    "particles/items2_fx/blink_dagger.vpcf_c",
                ]
            )
            + "\n"
        )
    extensions = helper.get_blank_file_extensions()

    def copied_files():
        found = set()
        for root, _dirs, files in os.walk(out):
            for name in files:
                found.add(os.path.relpath(os.path.join(root, name), out).replace("\\", "/"))
        return found

    attacks_bl = os.path.join(base.builtin_mods_dir, "Minify Base Attacks", "blacklist.txt")
    attacks_cfg = {"settings": [{"key": "hide_attack_projectiles", "default": False}]}
    blacklist.process(str(attacks_bl), "Minify Base Attacks", extensions, mod_cfg=attacks_cfg, mod_settings={})
    assert not copied_files()
    blacklist.process(
        str(attacks_bl), "Minify Base Attacks", extensions, mod_cfg=attacks_cfg,
        mod_settings={"hide_attack_projectiles": True},
    )
    assert "particles/base_attacks/ranged_hero.vpcf_c" in copied_files()
    assert "particles/units/heroes/hero_axe/axe_base_attack.vpcf_c" in copied_files()

    shutil.rmtree(out)
    os.makedirs(out)
    items_bl = os.path.join(base.builtin_mods_dir, "Minify Spells & Items", "blacklist.txt")
    items_cfg = {"settings": [{"key": "keep_teleport_effects", "default": True}]}
    blacklist.process(str(items_bl), "Minify Spells & Items", extensions, mod_cfg=items_cfg, mod_settings={})
    copied = copied_files()
    assert "particles/items2_fx/blink_dagger.vpcf_c" in copied
    assert "particles/items2_fx/teleport_start.vpcf_c" not in copied
    assert "particles/items2_fx/teleport_end.vpcf_c" not in copied
    assert "particles/items2_fx/neutralitem_teleport.vpcf_c" not in copied


def test_remove_foliage_keeps_ground_terrain_material_files(blacklist_env):
    out, tmp_path = blacklist_env
    with open(base.gamepakcontents_file_dir, "a", encoding="utf-8") as f:
        f.write(
            "\n".join(
                [
                    "materials/nature/blendgroundtograss003.vmat_c",
                    "materials/nature/sand001_color_psd_a55e371d.vtex_c",
                    "materials/nature/card_grass_default_001.vmat_c",
                    "materials/models/props_nature/rock_01.vmat_c",
                    "materials/models/props_tree/tree_oak_01.vmat_c",
                    "models/props_tree/tree_oak_01.vmdl_c",
                ]
            )
            + "\n"
        )
    bl = os.path.join(base.builtin_mods_dir, "Remove Foliage", "blacklist.txt")
    cfg = {"settings": [{"key": "remove_stairs", "default": True}]}
    blacklist.process(str(bl), "Remove Foliage", helper.get_blank_file_extensions(), mod_cfg=cfg, mod_settings={})
    copied = set()
    for root, _dirs, files in os.walk(out):
        for name in files:
            copied.add(os.path.relpath(os.path.join(root, name), out).replace("\\", "/"))
    assert "materials/nature/blendgroundtograss003.vmat_c" not in copied
    assert "materials/nature/sand001_color_psd_a55e371d.vtex_c" not in copied
    assert "materials/nature/card_grass_default_001.vmat_c" in copied
    assert "materials/models/props_nature/rock_01.vmat_c" in copied
    assert "materials/models/props_tree/tree_oak_01.vmat_c" not in copied
    assert "models/props_tree/tree_oak_01.vmdl_c" not in copied


def test_blacklist_condition_false_skips_block(blacklist_env):
    out, tmp_path = blacklist_env
    bl = tmp_path / "blacklist.txt"
    bl.write_text("#if:flag\nsounds/ambient/a.vsnd_c\n#endif\nsounds/ambient/b.vsnd_c\n", encoding="utf-8")
    cfg = {"settings": [{"key": "flag", "default": True}]}
    blacklist.process(str(bl), "TestMod", [".vsnd_c"], mod_cfg=cfg, mod_settings={"flag": False})
    assert not os.path.exists(out / "sounds/ambient/a.vsnd_c")
    assert os.path.exists(out / "sounds/ambient/b.vsnd_c")
