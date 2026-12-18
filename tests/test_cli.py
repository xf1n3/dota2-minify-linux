import json
import os
from unittest.mock import MagicMock

import minify_linux.__main__ as cli
from core import base
from typer.testing import CliRunner

runner = CliRunner()
app = cli.app


def test_version_prints_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert base.VERSION in result.output


def test_help_lists_commands():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("patch", "prelaunch", "config", "mods", "uninstall", "doctor"):
        assert command in result.output


def test_patch_calls_patcher(monkeypatch):
    mock_patcher = MagicMock()
    monkeypatch.setattr(cli.patch, "patcher", mock_patcher)
    result = runner.invoke(app, ["patch"])
    assert result.exit_code == 0, result.output
    mock_patcher.assert_called_once_with(number=66, mods_string=None)


def test_patch_accepts_number_and_mods_string(monkeypatch):
    mock_patcher = MagicMock()
    monkeypatch.setattr(cli.patch, "patcher", mock_patcher)
    result = runner.invoke(app, ["patch", "--number", "67", "--mods-string", "Dark Terrain,Stat Site Buttons"])
    assert result.exit_code == 0, result.output
    mock_patcher.assert_called_once_with(number=67, mods_string="Dark Terrain,Stat Site Buttons")


def test_patch_rejects_invalid_number(monkeypatch):
    mock_patcher = MagicMock()
    monkeypatch.setattr(cli.patch, "patcher", mock_patcher)
    result = runner.invoke(app, ["patch", "--number", "100"])
    assert result.exit_code == 2
    mock_patcher.assert_not_called()


def test_patch_resolves_paths_against_original_cwd(monkeypatch, tmp_path):
    mock_patcher = MagicMock()
    monkeypatch.setattr(cli.patch, "patcher", mock_patcher)
    monkeypatch.setattr(base, "main_config_file_dir", base.main_config_file_dir)
    monkeypatch.setattr(base, "mods_config_dir", base.mods_config_dir)
    monkeypatch.setattr(base, "original_cwd", str(tmp_path), raising=False)
    result = runner.invoke(app, ["patch", "-c", "cfg.json", "-m", "based.json"])
    assert result.exit_code == 0, result.output
    assert base.main_config_file_dir == str(tmp_path / "cfg.json")
    assert base.mods_config_dir == str(tmp_path / "based.json")


def test_uninstall_and_force(monkeypatch):
    unins = MagicMock()
    monkeypatch.setattr(cli.patch, "unins", unins)
    result = runner.invoke(app, ["uninstall"])
    assert result.exit_code == 0, result.output
    unins.uninstall.assert_called_once()
    unins.wipe.assert_not_called()
    result = runner.invoke(app, ["uninstall", "--force"])
    assert result.exit_code == 0, result.output
    unins.wipe.assert_called_once()


def test_config_json_and_path(monkeypatch, tmp_path):
    cfg_file = tmp_path / "minify_config.json"
    cfg_file.write_text(json.dumps({"locale": "en", "output_locale": "english"}), encoding="utf-8")
    monkeypatch.setattr(base, "main_config_file_dir", str(cfg_file))
    monkeypatch.setattr(base, "original_cwd", str(tmp_path), raising=False)
    result = runner.invoke(app, ["config", "-j"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"locale": "en", "output_locale": "english"}
    result = runner.invoke(app, ["config", "-p"])
    assert result.exit_code == 0
    assert result.output.strip() == str(cfg_file)
    result = runner.invoke(app, ["config", "-p", "-c", "minify_config.json"])
    assert result.exit_code == 0
    assert result.output.strip() == str(cfg_file)


def test_config_opens_editor(monkeypatch, tmp_path):
    cfg_file = tmp_path / "minify_config.json"
    monkeypatch.setattr(base, "main_config_file_dir", str(cfg_file))
    run_mock = MagicMock(return_value=MagicMock(returncode=0))
    monkeypatch.setattr(cli.subprocess, "run", run_mock)
    result = runner.invoke(app, ["config", "--editor", "nano"])
    assert result.exit_code == 0, result.output
    assert cfg_file.exists()
    run_mock.assert_called_once_with(["nano", str(cfg_file)])


def test_mods_json_and_path(monkeypatch, tmp_path):
    mods_file = tmp_path / "mods.json"
    mods_file.write_text(json.dumps({"Mod A": True, "Mod B": False}), encoding="utf-8")
    monkeypatch.setattr(base, "mods_config_dir", str(mods_file))
    monkeypatch.setattr(base, "original_cwd", str(tmp_path), raising=False)
    monkeypatch.setattr(cli, "_ensure_mods_file", lambda: None)
    result = runner.invoke(app, ["mods", "-j"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"Mod A": True, "Mod B": False}
    result = runner.invoke(app, ["mods", "-p", "-m", "mods.json"])
    assert result.exit_code == 0
    assert result.output.strip() == str(mods_file)


def test_prelaunch_skips_patch_when_version_unchanged(monkeypatch, tmp_path, capsys):
    steam_inf = tmp_path / "steam.inf"
    steam_inf.write_text("ClientVersion=1\n", encoding="utf-8")
    cache = tmp_path / "cache.inf"
    cache.write_text("ClientVersion=1\n", encoding="utf-8")
    calls = {"patcher": 0, "scripts": 0, "sets": []}
    monkeypatch.setattr(cli.constants, "dota_steam_inf_path", str(steam_inf))
    monkeypatch.setattr(base, "dota_steam_inf_cache", str(cache))
    monkeypatch.setattr(cli.patch, "patcher", lambda *a, **k: calls.__setitem__("patcher", calls["patcher"] + 1))

    orders = []

    def fake_bulk(order, *args, **kwargs):
        orders.append(order)
        return True

    monkeypatch.setattr(cli.helper, "bulk_exec_script", fake_bulk)
    monkeypatch.setattr(cli._config, "set", lambda k, v: calls["sets"].append((k, v)))
    result = runner.invoke(app, ["prelaunch"])
    assert result.exit_code == 0, result.output
    assert calls["patcher"] == 0
    assert "prelaunch" in orders
    assert any(k == "last_patch_time" for k, _ in calls["sets"])
    assert "has not changed" in result.output


def test_prelaunch_patches_on_version_change(monkeypatch, tmp_path):
    steam_inf = tmp_path / "steam.inf"
    steam_inf.write_text("ClientVersion=2\n", encoding="utf-8")
    cache = tmp_path / "cache.inf"
    cache.write_text("ClientVersion=1\n", encoding="utf-8")
    calls = []
    monkeypatch.setattr(cli.constants, "dota_steam_inf_path", str(steam_inf))
    monkeypatch.setattr(base, "dota_steam_inf_cache", str(cache))
    monkeypatch.setattr(cli.patch, "patcher", lambda *a, **k: calls.append("patch"))
    monkeypatch.setattr(cli._config, "set", lambda k, v: calls.append((k, v)))
    result = runner.invoke(app, ["prelaunch"])
    assert result.exit_code == 0, result.output
    assert calls[0] == "patch"
    assert "Starting patch" in result.output


def test_prelaunch_launches_extra_args(monkeypatch, tmp_path):
    steam_inf = tmp_path / "steam.inf"
    steam_inf.write_text("ClientVersion=1\n", encoding="utf-8")
    cache = tmp_path / "cache.inf"
    cache.write_text("ClientVersion=1\n", encoding="utf-8")
    monkeypatch.setattr(cli.constants, "dota_steam_inf_path", str(steam_inf))
    monkeypatch.setattr(base, "dota_steam_inf_cache", str(cache))
    monkeypatch.setattr(cli.helper, "bulk_exec_script", lambda *a, **k: False)
    monkeypatch.setattr(base, "original_cwd", str(tmp_path), raising=False)
    popen_calls = []

    class FakeProc:
        def wait(self):
            return 0

    def fake_popen(args, cwd=None):
        popen_calls.append((args, cwd))
        return FakeProc()

    monkeypatch.setattr(cli.subprocess, "Popen", fake_popen)
    result = runner.invoke(app, ["prelaunch", "echo", "game"])
    assert result.exit_code == 0, result.output
    assert popen_calls == [(["echo", "game"], str(tmp_path))]


def test_doctor_prints_environment():
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert "dota2-minify-linux" in result.output
    assert "data home:" in result.output
    assert "Diagnostics:" in result.output
    assert "=== OS ===" in result.output
