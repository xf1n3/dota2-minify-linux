import os

import pytest
import vdf

from core import base, config, steam


def _write_localconfig(steam_root, account_id, launch_options, persona="Tester"):
    path = os.path.join(str(steam_root), "userdata", str(account_id), "config", "localconfig.vdf")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {
        "UserLocalConfigStore": {
            "friends": {"PersonaName": persona},
            "Software": {"Valve": {"Steam": {"apps": {"570": {"LaunchOptions": launch_options}}}}},
        }
    }
    with open(path, "w", encoding="utf-8") as f:
        vdf.dump(data, f, pretty=True)
    os.makedirs(os.path.join(str(steam_root), "userdata", str(account_id), "570"), exist_ok=True)
    return path


def _read_launch(steam_root, account_id):
    path = os.path.join(str(steam_root), "userdata", str(account_id), "config", "localconfig.vdf")
    with open(path, encoding="utf-8") as f:
        data = vdf.load(f)
    return data["UserLocalConfigStore"]["Software"]["Valve"]["Steam"]["apps"]["570"]["LaunchOptions"]


@pytest.fixture
def steam_env(tmp_path, monkeypatch, isolated_base):
    root = tmp_path / "Steam"
    (root / "config").mkdir(parents=True)
    (root / "userdata").mkdir()
    dota_dir = root / "steamapps/common/dota 2 beta/game/dota"
    dota_dir.mkdir(parents=True)
    (dota_dir / "bin").mkdir(exist_ok=True)
    # account 111: english launch options; account 222: custom wrapper + duplicate language
    _write_localconfig(root, "111", "-novid -language english -console", persona="Alice")
    _write_localconfig(root, "222", "gamemoderun %command% -vulkan -language english -language russian", persona="Bob")
    # loginusers.vdf with timestamps
    logins = {
        "users": {
            str(steam.account_id_to_steam64("111")): {
                "AccountName": "alice",
                "PersonaName": "Alice",
                "Timestamp": "100",
            },
            str(steam.account_id_to_steam64("222")): {
                "AccountName": "bob",
                "PersonaName": "Bob",
                "Timestamp": "200",
            },
            str(steam.account_id_to_steam64("333")): {
                "AccountName": "nodota",
                "PersonaName": "NoDota",
                "Timestamp": "300",
            },
        }
    }
    with open(root / "config" / "loginusers.vdf", "w", encoding="utf-8") as f:
        vdf.dump(logins, f, pretty=True)
    os.makedirs(root / "userdata" / "333", exist_ok=True)

    monkeypatch.setattr(steam, "ROOT", str(root))
    monkeypatch.setattr(steam, "LIBRARY", str(root))
    config.write_json_file(
        base.main_config_file_dir,
        {"steam_root": str(root), "steam_library": str(root), "fix_options": False},
    )
    return root


def test_language_arg_helpers():
    assert steam.remove_lang_args("-novid -language english -console") == "-novid -console"
    assert steam.remove_lang_args("-language") == ""
    assert steam.remove_lang_args("") == ""
    assert steam.remove_specific_lang_arg("-language english -language russian -novid", "dutch") == (
        "-language english -language russian -novid"
    )
    assert steam.remove_specific_lang_arg("-language english -language russian -novid", "english") == (
        "-language russian -novid"
    )
    assert steam.ensure_language_arg("-novid -console", "dutch") == "-language dutch -novid -console"
    assert steam.ensure_language_arg("gamemoderun %command% -vulkan", "dutch") == (
        "gamemoderun %command% -vulkan -language dutch"
    )
    # env assignments + wrapper before %command% must stay at the start of the shell command
    wrapped = "__NV_PRIME_RENDER_OFFLOAD=1 gamemoderun %command% -vulkan -novid"
    assert steam.ensure_language_arg(wrapped, "dutch") == f"{wrapped} -language dutch"
    # legacy broken option gets moved after %command% instead of staying in front of the wrapper
    broken = "-language dutch __NV_PRIME_RENDER_OFFLOAD=1 gamemoderun %command% -vulkan -novid"
    assert steam.ensure_language_arg(broken, "dutch") == f"{wrapped} -language dutch"
    assert steam.ensure_language_arg(f"{wrapped} -language dutch", "dutch") == f"{wrapped} -language dutch"


def test_get_steam_accounts_and_id_conversions(steam_env):
    accounts = steam.get_steam_accounts()
    assert [a["id"] for a in accounts] == ["222", "111"]
    assert accounts[0]["name"] == "Bob"
    assert accounts[1]["name"] == "Alice"
    assert steam.steam64_to_account_id(str(steam.account_id_to_steam64("222"))) == "222"
    assert steam.steam64_to_account_id(steam.account_id_to_steam64("12345")) == "12345"
    assert steam.steam64_to_account_id("not-a-number") == "not-a-number"
    assert steam.account_id_to_steam64("invalid") == 0


def test_fix_launch_options_all_accounts(steam_env, monkeypatch):
    monkeypatch.setattr(config, "get", _wrapped_get({**config.read_json_file(base.main_config_file_dir), "apply_for_all": True, "output_locale": "english"}))
    assert steam.fix_launch_options(check_only=True) is True
    # check_only must not modify files
    assert "dutch" not in _read_launch(steam_env, "111")
    fixed = steam.fix_launch_options()
    assert set(fixed) == {"111", "222"}
    assert _read_launch(steam_env, "111") == "-language dutch -novid -console"
    assert _read_launch(steam_env, "222") == "gamemoderun %command% -vulkan -language dutch"
    assert steam.fix_launch_options(check_only=True) in (False, [])
    assert "dutch" in _read_launch(steam_env, "111")


def _wrapped_get(values):
    def _get(key, default=None):
        if key in values:
            return values[key]
        return default

    return _get


def test_fix_launch_options_single_account(steam_env, monkeypatch):
    monkeypatch.setattr(
        config,
        "get",
        _wrapped_get({"apply_for_all": False, "steam_id": "111", "output_locale": "russian"}),
    )
    fixed = steam.fix_launch_options()
    assert fixed == ["111"]
    assert _read_launch(steam_env, "111") == "-language russian -novid -console"
    assert _read_launch(steam_env, "222").endswith("-language russian")


def test_remove_minify_lang_only_for_english(steam_env, monkeypatch):
    cfg = {**config.read_json_file(base.main_config_file_dir), "apply_for_all": True, "output_locale": "english"}
    monkeypatch.setattr(config, "get", _wrapped_get(cfg))
    steam.fix_launch_options()
    assert _read_launch(steam_env, "111").startswith("-language dutch")
    steam.remove_minify_lang()
    assert _read_launch(steam_env, "111") == "-novid -console"
    assert _read_launch(steam_env, "222") == "gamemoderun %command% -vulkan"
    # non-english locales are left alone
    monkeypatch.setattr(config, "get", _wrapped_get({**cfg, "output_locale": "russian"}))
    steam.fix_launch_options()
    assert steam.remove_minify_lang() == []


def test_boot_vcfg_fix_and_restore(steam_env, monkeypatch):
    boot_path = steam_env / "steamapps/common/dota 2 beta/game/dota/cfg/boot.vcfg"
    boot_path.parent.mkdir(parents=True)
    with open(boot_path, "w", encoding="utf-8") as f:
        vdf.dump({"boot": {"AudioLanguage": "english", "UILanguage": "russian"}}, f, pretty=True)
    cfg = {"output_locale": "english"}
    monkeypatch.setattr(config, "get", _wrapped_get(cfg))
    assert steam.fix_boot_language(check_only=True) is True
    assert steam.fix_boot_language() is True
    with open(boot_path, encoding="utf-8") as f:
        assert vdf.load(f)["boot"]["UILanguage"] == "dutch"
    assert steam.fix_boot_language() is False
    assert steam.restore_boot_language() is True
    with open(boot_path, encoding="utf-8") as f:
        assert vdf.load(f)["boot"]["UILanguage"] == "english"
    assert steam.restore_boot_language() is False


def test_add_prelaunch_keeps_wrappers_and_is_idempotent(steam_env, monkeypatch):
    cfg = {**config.read_json_file(base.main_config_file_dir), "apply_for_all": True, "patch_on_launch": True}
    monkeypatch.setattr(config, "get", _wrapped_get(cfg))
    monkeypatch.setattr(steam, "get_prelaunch_command", lambda: "dota2-minify-linux")
    assert steam.add_prelaunch_to_launch_options(check_only=True) is True
    assert not _read_launch(steam_env, "111").startswith("bash -c")
    assert "%command%" not in _read_launch(steam_env, "111")
    assert steam.add_prelaunch_to_launch_options() is True
    expected = 'bash -c "dota2-minify-linux prelaunch" && gamemoderun %command% -vulkan -language english -language russian'
    assert _read_launch(steam_env, "222") == expected
    assert _read_launch(steam_env, "111") == 'bash -c "dota2-minify-linux prelaunch" && %command% -novid -language english -console'
    assert steam.add_prelaunch_to_launch_options(check_only=True) is False
    assert steam.add_prelaunch_to_launch_options() is False
    # second pass does not duplicate
    assert _read_launch(steam_env, "111").count("bash -c") == 1


def test_add_prelaunch_disabled_and_command_without_token(steam_env, monkeypatch):
    monkeypatch.setattr(config, "get", _wrapped_get({"apply_for_all": True, "patch_on_launch": False}))
    assert steam.add_prelaunch_to_launch_options() is False
    # no %command% token gets one appended after the prefix
    _write_localconfig(steam_env, "111", "-novid -console")
    monkeypatch.setattr(steam, "get_prelaunch_command", lambda: "/usr/bin/d2ml")
    monkeypatch.setattr(config, "get", _wrapped_get({"apply_for_all": False, "steam_id": "111", "patch_on_launch": True}))
    assert steam.add_prelaunch_to_launch_options() is True
    assert _read_launch(steam_env, "111") == 'bash -c "/usr/bin/d2ml prelaunch" && %command% -novid -console'


def test_get_prelaunch_command_priority(monkeypatch, tmp_path):
    monkeypatch.setenv("D2ML_LAUNCH_CMD", "/custom/prelaunch")
    assert steam.get_prelaunch_command() == "/custom/prelaunch"
    monkeypatch.delenv("D2ML_LAUNCH_CMD")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(steam.shutil, "which", lambda name: "/usr/bin/dota2-minify-linux")
    assert steam.get_prelaunch_command() == "/usr/bin/dota2-minify-linux"
    monkeypatch.setattr(steam.shutil, "which", lambda name: None)
    local_bin = tmp_path / ".local" / "bin" / "dota2-minify-linux"
    local_bin.parent.mkdir(parents=True)
    local_bin.write_text("#!/bin/sh\n", encoding="utf-8")
    local_bin.chmod(0o755)
    assert steam.get_prelaunch_command() == str(local_bin)
    local_bin.unlink()
    assert steam.get_prelaunch_command() == os.path.join(os.path.dirname(base.package_dir), "dota2-minify-linux")


def test_find_library_from_vdf_and_get_steam_root(tmp_path, monkeypatch, isolated_base):
    root = tmp_path / "SteamRoot"
    (root / "config").mkdir(parents=True)
    lib1 = tmp_path / "lib1"
    lib2 = tmp_path / "lib2"
    lib1.mkdir()
    dota_exe = lib2 / base.DOTA_EXECUTABLE_PATH
    dota_exe.parent.mkdir(parents=True)
    dota_exe.write_text("x", encoding="utf-8")
    vdf_data = {
        "libraryfolders": {
            "0": {"path": str(lib1)},
            "1": {"path": str(lib2)},
        }
    }
    with open(root / "config" / "libraryfolders.vdf", "w", encoding="utf-8") as f:
        vdf.dump(vdf_data, f, pretty=True)
    assert steam.find_library_from_vdf(str(root)) is True
    assert config.get("steam_library") == str(lib2)
    assert steam.find_library_from_vdf(str(tmp_path / "missing")) is False


def test_dota_install_ready_uses_library_pak(tmp_path, monkeypatch):
    from core import constants

    lib = tmp_path / "lib"
    lib.mkdir()
    pak = lib / "pak01_dir.vpk"
    pak.write_text("vpk", encoding="utf-8")
    monkeypatch.setattr(steam, "LIBRARY", str(lib))
    monkeypatch.setattr(constants, "dota_game_pak_path", str(pak))
    assert steam.dota_install_ready() is True
    pak.unlink()
    assert steam.dota_install_ready() is False
