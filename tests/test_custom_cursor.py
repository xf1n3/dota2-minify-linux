import importlib.util
import os
from pathlib import Path

from core import base, config, steam


def _load_mod_script(filename):
    path = Path(base.builtin_mods_dir) / "Custom Cursor" / filename
    spec = importlib.util.spec_from_file_location(f"custom_cursor_{filename.replace('.', '_')}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_fake_dota(tmp_path):
    library = tmp_path / "Steam"
    dota_dir = library / "steamapps" / "common" / "dota 2 beta" / "game" / "dota"
    (dota_dir / "cfg").mkdir(parents=True)
    (dota_dir / "resource" / "cursor").mkdir(parents=True)
    return library, dota_dir


def test_update_autoexec_replaces_cursor_convars_and_keeps_other_lines(tmp_path):
    module = _load_mod_script("script.py")
    autoexec = tmp_path / "autoexec.cfg"
    autoexec.write_text(
        "fps_max 144\n"
        "// old cursor comment\n"
        "cl_auto_cursor_scale 1\n"
        "cl_cursor_scale 1.25\n"
        "mat_vsync 0\n",
        encoding="utf-8",
    )
    module.update_autoexec(str(autoexec), 2.25, False)
    text = autoexec.read_text(encoding="utf-8")
    assert "fps_max 144" in text and "mat_vsync 0" in text
    assert text.count("cl_cursor_scale") == 1
    assert text.count("cl_auto_cursor_scale") == 1
    assert "cl_auto_cursor_scale 0" in text
    assert "cl_cursor_scale 2.25" in text

    module.update_autoexec(str(autoexec), 1, True)
    text = autoexec.read_text(encoding="utf-8")
    assert text.count("cl_cursor_scale") == 1
    assert "cl_auto_cursor_scale 1" in text
    assert "cl_cursor_scale 1\n" in text


def test_resolve_theme_path_accepts_theme_root_and_cursors_folder(tmp_path):
    module = _load_mod_script("script.py")
    theme = tmp_path / "MyTheme"
    cursors = theme / "cursors"
    cursors.mkdir(parents=True)
    (cursors / "default").write_bytes(b"xcursor")
    assert module.resolve_theme_path(str(theme)) == str(cursors)
    assert module.resolve_theme_path(str(cursors)) == str(cursors)
    assert module.resolve_theme_path(str(tmp_path / "missing")) is None


def test_custom_cursor_updates_autoexec_and_keeps_cursor_files_without_theme(tmp_path, isolated_base, monkeypatch):
    module = _load_mod_script("script.py")
    library, dota_dir = _make_fake_dota(tmp_path)
    autoexec = dota_dir / "cfg" / "autoexec.cfg"
    autoexec.write_text("fps_max 144\ncl_cursor_scale 1.5\n", encoding="utf-8")
    cursor_file = dota_dir / "resource" / "cursor" / "cursor_default_vsz0.bmp"
    cursor_file.write_bytes(b"original")
    monkeypatch.setattr(steam, "LIBRARY", str(library))
    config.set_mod(
        "Custom Cursor",
        {"cursor_scale": 2.0, "auto_cursor_scale": False, "cursor_theme": "", "cursor_zoom": 1.0},
    )

    module.main()

    text = autoexec.read_text(encoding="utf-8")
    assert "fps_max 144" in text
    assert "cl_auto_cursor_scale 0" in text
    assert "cl_cursor_scale 2\n" in text
    assert cursor_file.read_bytes() == b"original"
    assert not (Path(base.base_dir) / "backup" / "Custom Cursor").exists()


def test_custom_cursor_generates_theme_backs_up_and_uninstall_restores(tmp_path, isolated_base, monkeypatch):
    module = _load_mod_script("script.py")
    uninstall = _load_mod_script("script_uninstall.py")
    library, dota_dir = _make_fake_dota(tmp_path)
    theme = tmp_path / "MyTheme"
    (theme / "cursors").mkdir(parents=True)
    (theme / "cursors" / "default").write_bytes(b"xcursor")
    cursor_dir = dota_dir / "resource" / "cursor"
    original = cursor_dir / "cursor_default_vsz0.bmp"
    original.write_bytes(b"valve")
    (dota_dir / "cfg" / "autoexec.cfg").write_text("", encoding="utf-8")
    monkeypatch.setattr(steam, "LIBRARY", str(library))
    config.set_mod(
        "Custom Cursor",
        {"cursor_scale": 1.5, "auto_cursor_scale": False, "cursor_theme": str(theme), "cursor_zoom": 1.0},
    )

    def fake_render(theme_dir, out_dir, zoom):
        os.makedirs(out_dir, exist_ok=True)
        (Path(out_dir) / "cursor_default_vsz0.bmp").write_bytes(b"generated")
        return True

    monkeypatch.setattr(module, "_render_cursor_bmps", fake_render)
    module.main()

    assert original.read_bytes() == b"generated"
    backup_file = Path(base.base_dir) / "backup" / "Custom Cursor" / "cursor_default_vsz0.bmp"
    assert backup_file.read_bytes() == b"valve"

    uninstall.main()
    assert original.read_bytes() == b"valve"
    assert not backup_file.exists()
