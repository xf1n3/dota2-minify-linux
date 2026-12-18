"""Test bootstrap: isolated data home, fake Steam root, no GUI/network side effects."""

import os
import sys
import tempfile

SESSION_HOME = tempfile.mkdtemp(prefix="d2ml-tests-")
os.environ["D2ML_HOME"] = SESSION_HOME
os.environ["D2ML_DISABLE_STEAM"] = "1"
os.environ["D2ML_NO_DIALOGS"] = "1"
os.environ.pop("DISPLAY", None)
os.environ.pop("WAYLAND_DISPLAY", None)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PACKAGE_DIR = os.path.join(ROOT, "minify_linux")
if PACKAGE_DIR not in sys.path:
    sys.path.insert(0, PACKAGE_DIR)

import minify_linux  # noqa: E402,F401  (adds package dir to sys.path)
from core import base, utils  # noqa: E402

utils.prepare_home()

from core import config  # noqa: E402

FAKE_STEAM = os.path.join(SESSION_HOME, "fake_steam")
os.makedirs(os.path.join(FAKE_STEAM, "userdata"), exist_ok=True)
os.makedirs(os.path.join(FAKE_STEAM, "config"), exist_ok=True)
config.write_json_file(
    base.main_config_file_dir,
    {"steam_root": FAKE_STEAM, "steam_library": FAKE_STEAM, "fix_options": False},
)

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def session_home():
    return SESSION_HOME


@pytest.fixture(scope="session")
def fake_steam_root():
    return FAKE_STEAM


@pytest.fixture(autouse=True)
def _chdir_home(monkeypatch):
    """Every test runs with cwd inside the data home and no accidental Steam launch fixes."""
    home = base.base_dir
    os.makedirs(home, exist_ok=True)
    monkeypatch.chdir(home)
    monkeypatch.setitem(os.environ, "D2ML_NO_DIALOGS", "1")
    yield


@pytest.fixture
def isolated_base(tmp_path, monkeypatch):
    """Point every writable base.* directory at a per-test temp tree."""
    root = tmp_path / "home"
    for name in ("config", "cache", "logs", "mods", "plugins", "themes", "backup"):
        (root / name).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(base, "base_dir", str(root))
    monkeypatch.setattr(base, "config_dir", str(root / "config"))
    monkeypatch.setattr(base, "cache_dir", str(root / "cache"))
    monkeypatch.setattr(base, "logs_dir", str(root / "logs"))
    monkeypatch.setattr(base, "mods_dir", str(root / "mods"))
    monkeypatch.setattr(base, "plugins_dir", str(root / "plugins"))
    monkeypatch.setattr(base, "themes_dir", str(root / "themes"))
    monkeypatch.setattr(base, "backup_dir", str(root / "backup"))
    monkeypatch.setattr(base, "main_config_file_dir", str(root / "config" / "minify_config.json"))
    monkeypatch.setattr(base, "mods_config_dir", str(root / "config" / "mods.json"))
    monkeypatch.setattr(base, "states_file_dir", str(root / "cache" / "states.json"))
    monkeypatch.setattr(base, "dota_steam_inf_cache", str(root / "cache" / "steam.inf"))
    monkeypatch.setattr(base, "gamepakcontents_file_dir", str(root / "cache" / "gamepakcontents.txt"))
    monkeypatch.setattr(base, "rescomp_override_dir", str(root / "config" / "rescomproot"))
    monkeypatch.setattr(base, "log_crashlog", str(root / "logs" / "crashlog.txt"))
    monkeypatch.setattr(base, "log_warnings", str(root / "logs" / "warnings.txt"))
    monkeypatch.setattr(base, "log_unhandled", str(root / "logs" / "unhandled.txt"))
    monkeypatch.setattr(base, "log_s2v", str(root / "logs" / "Source2Viewer-CLI.txt"))
    monkeypatch.setattr(base, "log_rescomp", str(root / "logs" / "resourcecompiler.txt"))
    monkeypatch.chdir(str(root))
    return root
