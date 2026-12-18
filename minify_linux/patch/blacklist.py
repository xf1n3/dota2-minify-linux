"""blacklist.txt processing: replace game files with blank compiled placeholders."""

import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from core import base, constants, fs, log, utils
from patch import manifest_utils


def _search_pak(expression: str) -> list[str]:
    command = [
        constants.rg_exec_path,
        "--no-filename",
        "--no-line-number",
        "--color=never",
    ]
    if base.is_win:
        command.append("--crlf")
    command += [expression, base.gamepakcontents_file_dir]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if base.is_win else 0,
        )
    except (FileNotFoundError, OSError):
        return []
    return result.stdout.splitlines()


def process_dir(index, line, folder):
    """Resolve a ``>>dir``, ``**regex`` or ``*-regex`` line against the cached game VPK file list."""
    expression = line
    if expression.startswith(("**", "*-")):
        expression = expression[2:]
        pattern = expression
    elif expression.startswith(">>"):
        path = expression[2:].rstrip("/")
        # ``>>`` is a literal directory (or file) path, not a regex substring.
        # Anchor it so e.g. ``models/foo`` does not also match ``particles/models/foo``.
        expression = path + "/"
        pattern = re.escape(path) + r"(?:/|$)"
    else:
        pattern = expression
    data = _search_pak(pattern)
    if not data:
        log.write_warning(
            f"[Directory Not Found] Could not find '{expression}' in pak01_dir.vpk -> mods/{folder}/blacklist.txt [line: {index + 1}]"
        )
    return data


def process(blacklist_txt, folder, blank_file_extensions, mod_cfg=None, mod_settings=None):
    with utils.open_utf8(blacklist_txt) as file:
        raw_lines = file.readlines()

    settings = manifest_utils.get_effective_settings(mod_cfg, mod_settings)
    lines = manifest_utils.process_blacklist_lines(raw_lines, settings)

    blacklist_data = []
    blacklist_data_exclusions = set()
    blank_exts = tuple(blank_file_extensions)

    for index, line in enumerate(lines):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith((">>", "**")):
            blacklist_data.extend(process_dir(index, line, folder))
        elif line.startswith("*-"):
            blacklist_data_exclusions.update(process_dir(index, line, folder))
        elif line.startswith("--"):
            blacklist_data_exclusions.add(line[2:])
        else:
            if line.endswith(blank_exts):
                blacklist_data.append(line)
            else:
                log.write_warning(
                    f"[Invalid Extension] '{line}' in 'mods/{folder}/blacklist.txt' [line: {index + 1}] does not end in one of the valid extensions -> {blank_file_extensions}"
                )

    blacklist_data = list(
        dict.fromkeys(item for item in blacklist_data if item not in blacklist_data_exclusions)
    )
    blank_files = {
        extension: os.path.join(base.blank_files_dir, f"blank{extension}")
        for extension in blank_exts
    }

    def copy_blank_file(line):
        line = line.strip()
        path, extension = os.path.splitext(line)
        template = blank_files.get(extension)
        if not template or not os.path.isfile(template):
            # Directory/regex rules can match files with extensions we have no
            # blank placeholder for (e.g. .vsnap_c); leave them untouched.
            return
        fs.create_dirs(os.path.join(constants.minify_dota_compile_output_path, os.path.dirname(path)))
        shutil.copy(
            template,
            os.path.join(constants.minify_dota_compile_output_path, path + extension),
        )

    with ThreadPoolExecutor(max_workers=min(16, (os.cpu_count() or 4) + 4)) as executor:
        list(executor.map(copy_blank_file, blacklist_data))
