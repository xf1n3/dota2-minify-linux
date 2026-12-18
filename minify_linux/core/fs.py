"""Filesystem helpers with user-friendly error handling."""

import os
import shlex
import shutil
import stat
import subprocess
import tarfile
import time
import zipfile
from typing import Optional

import requests

from core import base, log, output, utils


def open_thing(path: str, args: str = ""):
    """Open files or directories with their registered desktop application."""
    try:
        if args:
            if base.is_win:
                os.startfile(path, arguments=args)  # type: ignore[attr-defined]
                return
            if os.access(path, os.X_OK) and os.path.isfile(path):
                subprocess.Popen([path] + shlex.split(args), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            path = os.path.dirname(path) or "."

        opener = "xdg-open" if not base.is_mac else "open"
        if shutil.which(opener) is None:
            output.add_text("&open_thing_fail", path, msg_type="error")
            return
        subprocess.Popen([opener, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (FileNotFoundError, OSError):
        output.add_text("&open_thing_fail", path, msg_type="error")


def move_path(src: str, dst: str):
    """shutil.move with a permission fallback."""
    try:
        shutil.move(src, dst)
    except PermissionError:
        try:
            for path in (src, dst):
                if not os.path.exists(path):
                    continue
                if os.path.isdir(path):
                    for root, _, filenames in os.walk(path):
                        os.chmod(root, os.stat(root).st_mode | stat.S_IWUSR)
                        for filename in filenames:
                            filepath = os.path.join(root, filename)
                            os.chmod(filepath, os.stat(filepath).st_mode | stat.S_IWUSR)
                else:
                    os.chmod(path, os.stat(path).st_mode | stat.S_IWUSR)
            return move_path(src, dst)
        except Exception:
            log.write_warning()
    except FileNotFoundError:
        print(f"Skipped move of: {src} (not found)")


def remove_path(*paths: str):
    """rmtree/remove that also copes with read-only files."""
    try:
        for path in paths:
            try:
                if os.path.islink(path) or os.path.isfile(path):
                    os.remove(path)
                elif os.path.isdir(path):
                    shutil.rmtree(path)
            except FileNotFoundError:
                pass
    except PermissionError:
        try:
            for path in paths:
                if not os.path.exists(path):
                    continue
                if os.path.isdir(path):
                    for root, _, filenames in os.walk(path):
                        os.chmod(root, os.stat(root).st_mode | stat.S_IWUSR)
                        for filename in filenames:
                            filepath = os.path.join(root, filename)
                            os.chmod(filepath, os.stat(filepath).st_mode | stat.S_IWUSR)
                else:
                    os.chmod(path, os.stat(path).st_mode | stat.S_IWUSR)
            return remove_path(*paths)
        except Exception:
            log.write_warning()


def create_dirs(*paths: str):
    for path in paths:
        if path:
            os.makedirs(path, exist_ok=True)


def backup_directory(source: str, backup: str):
    """Move the contents of source into backup (no-op when backup exists)."""
    if os.path.exists(backup):
        return
    create_dirs(backup)
    if not os.path.isdir(source):
        return
    for name in os.listdir(source):
        move_path(os.path.join(source, name), os.path.join(backup, name))


def restore_directory(source: str, backup: str):
    """Restore contents from backup into source, then remove the backup."""
    if not os.path.exists(backup):
        return
    create_dirs(source)
    for name in os.listdir(source):
        remove_path(os.path.join(source, name))
    for name in os.listdir(backup):
        move_path(os.path.join(backup, name), os.path.join(source, name))
    remove_path(backup)
    parent = os.path.dirname(backup)
    if os.path.exists(parent) and not os.listdir(parent):
        remove_path(parent)


def download_file(
    url: str,
    target_path: str,
    progress_tag: Optional[str] = None,
    name: Optional[str] = None,
    emit_progress: bool = True,
    task_id: Optional[str] = None,
    timeout: float = 30.0,
    retries: int = 1,
) -> bool:
    """Download a URL to target_path using a .part file, with retries and progress events."""
    file_name = name or os.path.basename(target_path)
    task_id = task_id or target_path
    part_path = target_path + ".part"
    parent = os.path.dirname(os.path.abspath(target_path))
    create_dirs(parent)

    last_report = 0.0
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, stream=True, timeout=timeout, headers={"User-Agent": "dota2-minify-linux"}) as response:
                response.raise_for_status()
                total_size = int(response.headers.get("content-length", 0) or 0)
                downloaded = 0
                remove_path(part_path)
                if emit_progress:
                    output.emit_download_progress(task_id, file_name, 0, total_size, "downloading")
                with open(part_path, "wb") as f:
                    for chunk in response.iter_content(chunk_size=65536):
                        if not chunk:
                            continue
                        f.write(chunk)
                        downloaded += len(chunk)
                        now = time.time()
                        if now - last_report >= 0.15:
                            if emit_progress:
                                output.emit_download_progress(task_id, file_name, downloaded, total_size, "downloading")
                            if progress_tag:
                                d_mb = downloaded / (1024 * 1024)
                                t_mb = total_size / (1024 * 1024)
                                msg = f"Downloading: {d_mb:.2f}/{t_mb:.2f} MB" if total_size > 0 else f"Downloading: {d_mb:.2f} MB"
                                output.add_text(msg)
                            last_report = now

            if emit_progress:
                output.emit_download_progress(task_id, file_name, downloaded, total_size, "finished")
            if progress_tag:
                d_mb = downloaded / (1024 * 1024)
                t_mb = total_size / (1024 * 1024)
                msg = f"Downloading: {d_mb:.2f}/{t_mb:.2f} MB" if total_size > 0 else f"Downloading: {d_mb:.2f} MB"
                output.add_text(msg)
            remove_path(target_path)
            move_path(part_path, target_path)
            return os.path.exists(target_path)
        except Exception as e:
            remove_path(part_path)
            if emit_progress:
                output.emit_download_progress(task_id, file_name, 0, 0, "error", error=str(e))
            if attempt < retries:
                output.add_text(f"Download attempt {attempt}/{retries} failed for {target_path}: {e}", msg_type="error")
                time.sleep(1.0)
            else:
                output.add_text(
                    f"Failed to download {target_path} after {retries} attempts: {e}", msg_type="error"
                )
    return False


def extract_archive(archive_path: str, extract_dir: str = ".", target_file: Optional[str] = None) -> bool:
    """Extract a zip or tar.gz safely; optionally only one member."""
    try:
        if archive_path.endswith(".zip"):
            with zipfile.ZipFile(archive_path) as zip_ref:
                if target_file:
                    zip_ref.extract(target_file, path=extract_dir)
                else:
                    root = os.path.abspath(extract_dir)
                    for info in zip_ref.infolist():
                        name = info.filename.replace("\\", "/")
                        target = os.path.abspath(os.path.join(root, name))
                        if os.path.commonpath([root, target]) != root:
                            continue
                        zip_ref.extract(info, path=extract_dir)
        elif archive_path.endswith((".tar.gz", ".tgz")):
            with tarfile.open(archive_path, "r:gz") as tar:
                extract_dir_abs = os.path.abspath(extract_dir)
                safe_members = []
                for member in tar.getmembers():
                    member_path = os.path.abspath(os.path.join(extract_dir_abs, member.name))
                    if os.path.commonpath([extract_dir_abs, member_path]) == extract_dir_abs and not (
                        member.issym() or member.islnk()
                    ):
                        safe_members.append(member)
                if target_file:
                    for member in safe_members:
                        if member.name == target_file:
                            if hasattr(tarfile, "data_filter"):
                                tar.extract(member, path=extract_dir, filter="data")
                            else:
                                tar.extract(member, path=extract_dir)
                            break
                else:
                    if hasattr(tarfile, "data_filter"):
                        tar.extractall(path=extract_dir, members=safe_members, filter="data")
                    else:
                        tar.extractall(path=extract_dir, members=safe_members)
        else:
            output.add_text(f"Unsupported archive format: {archive_path}", msg_type="error")
            return False
        return True
    except Exception as e:
        output.add_text(f"Extraction failed: {e}", msg_type="error")
        return False


def get_file_type(path: str) -> Optional[str]:
    """Detect common media formats from magic bytes, falling back to the extension."""
    try:
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            header = f.read(16)
        if header.startswith(b"\x89PNG\r\n\x1a\n"):
            return ".png"
        if header.startswith(b"\xff\xd8\xff"):
            return ".jpg"
        if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
            return ".webp"
        if header.startswith(b"\x1a\x45\xdf\xa3"):
            return ".webm"
        if header[4:8] == b"ftyp":
            return ".mp4"
        if header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
            return ".gif"
    except OSError:
        return None
    basename = os.path.basename(path)
    dot_index = basename.find(".")
    if dot_index != -1:
        return basename[dot_index:]
    return basename
