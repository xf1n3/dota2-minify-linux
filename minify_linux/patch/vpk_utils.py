"""VPK reading, packing (VPK v2, chunked or single-file), metadata and minify pak detection."""

import binascii
import hashlib
import os
import shutil
import struct
import threading
from concurrent.futures import ThreadPoolExecutor

import vpk
from core import base, config, constants, fs, log, output, utils

DEFAULT_VPK_CHUNK_SIZE = 100 * 1024 * 1024
VPK_ARCHIVE_MD5_CHUNK_SIZE = 1024 * 1024
VPK_SIGNATURE = 0x55AA1234
VPK_VERSION = 2
EMBEDDED_ARCHIVE_INDEX = 0x7FFF
ENTRY_TERMINATOR = 0xFFFF


def _split_name(filename: str) -> tuple[str, str]:
    """Split a filename into (name, extension) the way VPK expects.

    Dotfiles (".hidden") and trailing-dot names have no extension and keep their
    whole name, because VPK entries cannot have an empty name.
    """
    index = filename.rfind(".")
    if 0 < index < len(filename) - 1:
        return filename[:index], filename[index + 1 :]
    return filename, " "


def _collect_tree(source_dir: str) -> dict:
    """Return {ext: {relpath: [(name, full_filename, abs_path), ...]}} in deterministic order."""
    tree: dict[str, dict[str, list[tuple[str, str, str]]]] = {}
    for root, dirs, files in os.walk(source_dir):
        dirs.sort()
        files.sort()
        rel = os.path.relpath(root, source_dir).replace("\\", "/")
        if rel == ".":
            rel = " "
        for filename in files:
            name, ext = _split_name(filename)
            tree.setdefault(ext, {}).setdefault(rel, []).append((name, filename, os.path.join(root, filename)))
    return tree


def _tree_length(tree: dict) -> int:
    total = 0
    for ext, relpaths in tree.items():
        total += len(ext.encode("utf-8")) + 2
        for relpath, entries in relpaths.items():
            total += len(relpath.encode("utf-8")) + 2
            for name, _full, _src in entries:
                total += len(name.encode("utf-8")) + 1 + 18
    return total + 1


def _build_tree_bytes(tree: dict, meta: dict) -> bytes:
    out = bytearray()
    for ext, relpaths in tree.items():
        out.extend(ext.encode("utf-8") + b"\x00")
        for relpath, entries in relpaths.items():
            out.extend(relpath.encode("utf-8") + b"\x00")
            for name, _full, src_path in entries:
                out.extend(name.encode("utf-8") + b"\x00")
                crc, archive_idx, offset, length = meta[src_path]
                out.extend(struct.pack("<IHHIIH", crc, 0, archive_idx, offset, length, ENTRY_TERMINATOR))
            out.extend(b"\x00")
        out.extend(b"\x00")
    out.extend(b"\x00")
    return bytes(out)


def _write_file_data(handle, path: str) -> tuple[int, int]:
    """Copy a file into handle in 64 KiB chunks; return (crc32, size)."""
    crc = 0
    size = 0
    with open(path, "rb") as src:
        while True:
            chunk = src.read(65536)
            if not chunk:
                break
            crc = binascii.crc32(chunk, crc)
            handle.write(chunk)
            size += len(chunk)
    return crc & 0xFFFFFFFF, size


def pack(source_dir, output_vpk_dir_path, chunk_size: int | None = DEFAULT_VPK_CHUNK_SIZE):
    """Pack ``source_dir`` into a VPK v2 archive (chunked per ``chunk_size`` or single-file)."""
    os.makedirs(os.path.dirname(os.path.abspath(output_vpk_dir_path)) or ".", exist_ok=True)
    base_name = os.path.splitext(output_vpk_dir_path)[0]
    chunk_prefix = base_name[:-4] if base_name.endswith("_dir") else base_name
    output_dir = os.path.dirname(output_vpk_dir_path) or "."
    prefix_filename = os.path.basename(chunk_prefix)

    # remove old chunks (and the old dir file) belonging to this prefix
    for item in os.listdir(output_dir):
        full = os.path.join(output_dir, item)
        if item.startswith(f"{prefix_filename}_") and item.endswith(".vpk") and os.path.isfile(full):
            fs.remove_path(full)

    tree = _collect_tree(source_dir)
    tree_length = _tree_length(tree)
    embedded = chunk_size is None
    data_start = 28 + tree_length
    meta: dict[str, tuple[int, int, int, int]] = {}

    current_chunk_idx = EMBEDDED_ARCHIVE_INDEX if embedded else 0
    current_chunk_size = 0
    current_chunk_file = None

    def open_chunk(idx: int):
        return open(f"{chunk_prefix}_{idx:03d}.vpk", "wb")

    try:
        if embedded:
            current_chunk_file = open(output_vpk_dir_path, "w+b")
            current_chunk_file.write(b"\x00" * data_start)
        else:
            current_chunk_file = open_chunk(current_chunk_idx)

        for ext, relpaths in tree.items():
            for relpath, entries in relpaths.items():
                for _name, _full, src_path in entries:
                    file_size = os.path.getsize(src_path)
                    if (
                        not embedded
                        and chunk_size is not None
                        and current_chunk_size > 0
                        and current_chunk_size + file_size > chunk_size
                    ):
                        current_chunk_file.close()
                        current_chunk_idx += 1
                        current_chunk_size = 0
                        current_chunk_file = open_chunk(current_chunk_idx)

                    offset = current_chunk_file.tell() if not embedded else current_chunk_file.tell() - data_start
                    crc, written = _write_file_data(current_chunk_file, src_path)
                    meta[src_path] = (crc, current_chunk_idx, offset, written)
                    current_chunk_size += written
        if not embedded:
            current_chunk_file.close()
            current_chunk_file = None
    finally:
        if current_chunk_file is not None:
            current_chunk_file.close()

    embed_chunk_length = current_chunk_size if embedded else 0

    # MD5 archive integrity entries (one per 1 MiB of each external chunk)
    archive_md5_entries = bytearray()
    if not embedded:
        for archive_idx in range(current_chunk_idx + 1):
            archive_path = f"{chunk_prefix}_{archive_idx:03d}.vpk"
            archive_size = os.path.getsize(archive_path)
            with open(archive_path, "rb") as archive_file:
                for offset in range(0, archive_size, VPK_ARCHIVE_MD5_CHUNK_SIZE):
                    data = archive_file.read(VPK_ARCHIVE_MD5_CHUNK_SIZE)
                    archive_md5_entries.extend(
                        struct.pack(
                            "<HHII16s", archive_idx, 0, offset, len(data), hashlib.md5(data).digest()
                        )
                    )

    tree_bytes = _build_tree_bytes(tree, meta)
    if len(tree_bytes) != tree_length:
        raise RuntimeError(f"VPK tree length mismatch: expected {tree_length}, got {len(tree_bytes)}")

    mode = "r+b" if embedded else "w+b"
    with open(output_vpk_dir_path, mode) as f:
        f.seek(0)
        f.write(
            struct.pack(
                "<3I4I",
                VPK_SIGNATURE,
                VPK_VERSION,
                tree_length,
                embed_chunk_length,
                len(archive_md5_entries),
                48,
                0,
            )
        )
        header_len = f.tell()
        f.write(tree_bytes)
        f.seek(header_len + tree_length + embed_chunk_length)
        f.write(archive_md5_entries)

        tree_checksum = hashlib.md5(tree_bytes).digest()
        archive_md5_checksum = hashlib.md5(archive_md5_entries).digest()

        data_length = header_len + tree_length + embed_chunk_length + len(archive_md5_entries)
        file_checksum = hashlib.md5()
        f.seek(0)
        remaining = data_length
        while remaining > 0:
            block = f.read(min(1024 * 1024, remaining))
            if not block:
                break
            file_checksum.update(block)
            remaining -= len(block)
        file_checksum.update(tree_checksum)
        file_checksum.update(archive_md5_checksum)

        f.seek(data_length)
        f.write(tree_checksum)
        f.write(archive_md5_checksum)
        f.write(file_checksum.digest())


def extract(vpk_to_extract_from, paths, path_to_extract_to=base.build_dir):
    """Extract selected paths from a VPK object into a directory (thread-safe)."""
    if isinstance(paths, str):
        paths = [paths]
    vpk_lock = threading.Lock()

    def extract_file(path):
        full_path = os.path.join(path_to_extract_to, path)
        if os.path.exists(full_path):
            return
        output.add_text("&extracting_terminal", path, indent=True)
        with vpk_lock:
            pakfile = vpk_to_extract_from.get_file(path)
        if pakfile:
            fs.create_dirs(os.path.dirname(full_path))
            pakfile.save(full_path)
        else:
            log.write_warning(f"File not found in VPK: {path}")

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(extract_file, paths))


def dump(vpk_obj, output_dir, check_exists=True):
    """Extract every file of a VPK object into ``output_dir``."""
    for filepath in list(vpk_obj):
        clean_path = filepath.strip().strip('"').strip("'").replace("\\", "/").lstrip("/")
        if not clean_path:
            continue
        full_path = os.path.join(output_dir, clean_path)
        if check_exists and os.path.exists(full_path):
            continue
        fs.create_dirs(os.path.dirname(full_path))
        vpk_obj.get_file(filepath).save(full_path)


def is_minify_pak(vpk_path):
    """True when the VPK contains the metadata markers written by this patcher."""
    marker_files = ["minify_mods.json", "minify_vpk_mods.txt", "minify_version.txt"]
    try:
        pak = vpk.open(vpk_path)
        pak_files = set(pak)
    except Exception:
        return False
    return not pak_files.isdisjoint(marker_files)


def dump_metadata(target_dir, mod_name=None, vpk_mods=None, extra_lists=None):
    """Write metadata markers into the pak staging directory."""
    if config.get("opt_out_vpk_metadata"):
        return
    os.makedirs(target_dir, exist_ok=True)
    if mod_name is None:
        if os.path.exists(base.mods_config_dir):
            shutil.copy(base.mods_config_dir, os.path.join(target_dir, "minify_mods.json"))
        else:
            with utils.open_utf8(os.path.join(target_dir, "minify_mods.json"), "w") as f:
                f.write("{}")
    else:
        with utils.open_utf8(os.path.join(target_dir, f"{mod_name}.txt"), "w"):
            pass

    if vpk_mods:
        with utils.open_utf8(os.path.join(target_dir, "minify_vpk_mods.txt"), "w") as f:
            f.write("\n".join(vpk_mods))
    if extra_lists:
        for filename, lines in extra_lists.items():
            with utils.open_utf8(os.path.join(target_dir, filename), "w") as f:
                f.write("\n".join(lines))

    with utils.open_utf8(os.path.join(target_dir, "minify_version.txt"), "w") as f:
        f.write(base.VERSION)

    if os.path.exists(constants.dota_steam_inf_path):
        shutil.copy(constants.dota_steam_inf_path, os.path.join(target_dir, "steam.inf"))
