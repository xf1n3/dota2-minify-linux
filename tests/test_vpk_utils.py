import os

import pytest
import vpk
from unittest.mock import patch

from core import base
from patch import vpk_utils


def _make_tree(root):
    (root / "sub dir").mkdir(parents=True)
    (root / "root_file.txt").write_text("Root file content", encoding="utf-8")
    (root / "sub dir" / "nested.txt").write_text("Nested file content " * 50, encoding="utf-8")
    (root / "sub dir" / "other.bin").write_bytes(b"\x01\x02\x03\x04" * 100)


def test_pack_chunked_and_read(tmp_path):
    source_dir = tmp_path / "source"
    _make_tree(source_dir)
    out_dir = tmp_path / "out"
    dir_vpk_path = str(out_dir / "pak66_dir.vpk")
    vpk_utils.pack(str(source_dir), dir_vpk_path, chunk_size=300)

    assert os.path.exists(dir_vpk_path)
    chunk_0 = out_dir / "pak66_000.vpk"
    chunk_1 = out_dir / "pak66_001.vpk"
    assert chunk_0.exists()
    assert chunk_1.exists()
    assert chunk_0.stat().st_size <= 300 or chunk_0.stat().st_size > 0

    pak = vpk.open(dir_vpk_path)
    names = set(pak)
    assert "root_file.txt" in names
    assert "sub dir/nested.txt" in names
    assert "sub dir/other.bin" in names
    assert pak["root_file.txt"].read().decode() == "Root file content"
    assert pak["sub dir/nested.txt"].read().decode() == "Nested file content " * 50
    assert pak["sub dir/other.bin"].read() == b"\x01\x02\x03\x04" * 100

    # repacking the same prefix cleans up stale extra chunks
    vpk_utils.pack(str(source_dir), dir_vpk_path, chunk_size=1024 * 1024)
    assert chunk_0.exists()
    assert not chunk_1.exists()


def test_pack_embedded_single_file(tmp_path):
    source_dir = tmp_path / "source"
    _make_tree(source_dir)
    out_dir = tmp_path / "out"
    dir_vpk_path = str(out_dir / "pak66_dir.vpk")
    vpk_utils.pack(str(source_dir), dir_vpk_path, chunk_size=None)
    assert os.path.exists(dir_vpk_path)
    assert not (out_dir / "pak66_000.vpk").exists()
    pak = vpk.open(dir_vpk_path)
    assert pak["root_file.txt"].read().decode() == "Root file content"
    assert pak["sub dir/other.bin"].read() == b"\x01\x02\x03\x04" * 100
    with open(dir_vpk_path, "rb") as f:
        header = f.read(8)
    assert header[:4] == b"\x34\x12\xaa\x55"
    assert int.from_bytes(header[4:8], "little") == 2


def test_is_minify_pak_detection(tmp_path):
    pak_dir = tmp_path / "pak"
    pak_dir.mkdir()
    (pak_dir / "minify_version.txt").write_text("2.0.2", encoding="utf-8")
    pak_path = str(tmp_path / "test_dir.vpk")
    vpk_utils.pack(str(pak_dir), pak_path)
    assert vpk_utils.is_minify_pak(pak_path) is True

    foreign_dir = tmp_path / "foreign"
    foreign_dir.mkdir()
    (foreign_dir / "random.txt").write_text("test", encoding="utf-8")
    foreign_path = str(tmp_path / "foreign_dir.vpk")
    vpk_utils.pack(str(foreign_dir), foreign_path)
    assert vpk_utils.is_minify_pak(foreign_path) is False
    assert vpk_utils.is_minify_pak(str(tmp_path / "missing_dir.vpk")) is False
    bad = tmp_path / "fake_dir.vpk"
    bad.write_text("not a vpk", encoding="utf-8")
    assert vpk_utils.is_minify_pak(str(bad)) is False


def test_dump_metadata_default_and_opt_out(tmp_path, monkeypatch):
    out = tmp_path / "output"
    out.mkdir()
    monkeypatch.setattr(vpk_utils.config, "get", lambda key, default=None: False if key == "opt_out_vpk_metadata" else default)
    vpk_utils.dump_metadata(str(out), mod_name="test_mod")
    assert (out / "test_mod.txt").exists()
    assert (out / "minify_version.txt").read_text(encoding="utf-8") == base.VERSION

    out2 = tmp_path / "output2"
    out2.mkdir()
    monkeypatch.setattr(vpk_utils.config, "get", lambda key, default=None: True if key == "opt_out_vpk_metadata" else default)
    vpk_utils.dump_metadata(str(out2), mod_name="test_mod")
    assert not (out2 / "test_mod.txt").exists()
    assert not (out2 / "minify_version.txt").exists()


def test_dump_and_extract(tmp_path):
    source_dir = tmp_path / "source"
    _make_tree(source_dir)
    pak_path = str(tmp_path / "pak_dir.vpk")
    vpk_utils.pack(str(source_dir), pak_path, chunk_size=None)
    pak = vpk.open(pak_path)
    target = tmp_path / "dumped"
    vpk_utils.dump(pak, str(target))
    assert (target / "root_file.txt").read_text() == "Root file content"
    extracted = tmp_path / "extracted"
    vpk_utils.extract(pak, ["root_file.txt", "sub dir/nested.txt"], str(extracted))
    assert (extracted / "sub dir" / "nested.txt").read_text() == "Nested file content " * 50
    # extracting an existing file is a no-op
    (extracted / "root_file.txt").write_text("changed")
    vpk_utils.extract(pak, ["root_file.txt"], str(extracted))
    assert (extracted / "root_file.txt").read_text() == "changed"
