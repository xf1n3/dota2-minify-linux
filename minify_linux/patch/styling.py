"""Panorama CSS injection: parse ``/* c:path */`` / ``/* g:path */`` blocks and patch styles."""

import os
import re

from core import base, fs, utils
from patch import manifest_utils

_BLOCK_MARKER_RE = re.compile(r"/\*\s*([cg]):(.*?)\s*\*/")
_DEFINE_RE = re.compile(r"@define\s+([\w-]+)\s*:")
_KEYFRAME_RE = re.compile(r"@keyframes\s+(?:'|\")?([\w\s-]+)(?:'|\")?")


def _find_braced_block_end(text: str, search_from: int) -> int | None:
    """Return the index right after the closing brace of a block, handling nesting."""
    open_brace_index = text.find("{", search_from)
    if open_brace_index == -1:
        return None
    depth = 1
    cursor = open_brace_index + 1
    while depth > 0 and cursor < len(text):
        next_open = text.find("{", cursor)
        next_close = text.find("}", cursor)
        if next_close == -1:
            return None
        if next_open != -1 and next_open < next_close:
            depth += 1
            cursor = next_open + 1
        else:
            depth -= 1
            cursor = next_close + 1
    return cursor if depth == 0 else None


def _remove_braced_block(text: str, start_pattern: str) -> str:
    """Remove every ``@keyframes name { ... }`` block (handles nested braces)."""
    while True:
        match = re.search(start_pattern, text)
        if not match:
            break
        block_end = _find_braced_block_end(text, match.end())
        if block_end is None:
            break
        text = text[: match.start()] + text[block_end:]
    return text


def _split_style_definitions(style: str) -> tuple[list[str], str]:
    """Split a style into its @define/@keyframes chunks and the remaining rule body."""
    define_names = list(dict.fromkeys(_DEFINE_RE.findall(style)))
    keyframe_names = list(dict.fromkeys(k.strip() for k in _KEYFRAME_RE.findall(style)))
    chunks: list[str] = []
    body = style
    for define_name in define_names:
        pattern = rf"@define\s+{re.escape(define_name)}\s*:\s*.*?(?:;|$)"
        for match in re.finditer(pattern, body, flags=re.DOTALL):
            chunks.append(match.group(0).strip())
        body = re.sub(pattern, "", body, flags=re.DOTALL)
    for keyframe_name in keyframe_names:
        start_pattern = rf"@keyframes\s+(?:'|\")?{re.escape(keyframe_name)}(?:'|\")?"
        while True:
            match = re.search(start_pattern, body)
            if not match:
                break
            block_end = _find_braced_block_end(body, match.end())
            if block_end is None:
                break
            chunks.append(body[match.start() : block_end].strip())
            body = body[: match.start()] + body[block_end:]
    return chunks, body.strip()


def apply_styles_to_file(item):
    """Merge injected styles into a decompiled ``.css`` file, replacing duplicate defines/keyframes.

    Definitions (@define / @keyframes) with the same name are removed from the existing
    file first so the injected versions win. Running this twice with the same styles is
    idempotent: if a style's rule body is already present, only its definitions are added.
    """
    file_path, styles_to_apply = item
    with utils.open_utf8(file_path) as file:
        content = file.read()

    new_defines = set()
    new_keyframes = set()
    for style in styles_to_apply:
        new_defines.update(_DEFINE_RE.findall(style))
        new_keyframes.update(k.strip() for k in _KEYFRAME_RE.findall(style))

    for define_name in new_defines:
        pattern = rf"@define\s+{re.escape(define_name)}\s*:\s*.*?(?:;|$)"
        content = re.sub(pattern, "", content, flags=re.DOTALL)

    for keyframe_name in new_keyframes:
        start_pattern = rf"@keyframes\s+(?:'|\")?{re.escape(keyframe_name)}(?:'|\")?"
        content = _remove_braced_block(content, start_pattern)

    appended: list[str] = []
    working = content
    for style in styles_to_apply:
        if not style.strip() or style in working:
            continue
        defs, body = _split_style_definitions(style)
        if body and body in working:
            # rules are already there from a previous run: only restore stripped definitions
            missing_defs = [chunk for chunk in defs if chunk not in working]
            if missing_defs:
                joined = "\n".join(missing_defs)
                appended.append(joined)
                working += "\n" + joined
            continue
        appended.append(style)
        working += "\n" + style

    with utils.open_utf8(file_path, "w") as file:
        file.write(content)
        if appended:
            file.write("\n" + "\n".join(appended))


def parse_styling_file(styling_css, mod_cfg, folder, mod_settings, styling_dictionary, core_extracts, dota_extracts):
    """Read a mod's styling.css, expand conditions/variables and register target stylesheets."""
    with utils.open_utf8(styling_css) as file:
        content = file.read()

    settings = manifest_utils.get_effective_settings(mod_cfg, mod_settings)
    content = manifest_utils.process_css_content(content, settings)

    matches = list(_BLOCK_MARKER_RE.finditer(content))
    for i, match in enumerate(matches):
        indicator = match.group(1)
        path = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        style = content[start:end].strip()
        if not style:
            continue
        path = f"!{path}" if indicator == "c" else path
        styling_dictionary[f"styling-css-{folder}-{i}"] = (path, style)

    for key, (path_indicator, _style) in styling_dictionary.items():
        if not key.startswith(f"styling-css-{folder}-"):
            continue
        sanitized_path = path_indicator[1:] if path_indicator.startswith("!") else path_indicator
        fs.create_dirs(os.path.join(base.build_dir, os.path.dirname(sanitized_path)))
        if path_indicator.startswith("!"):
            core_extracts.append(f"{sanitized_path}.vcss_c")
        else:
            dota_extracts.append(f"{sanitized_path}.vcss_c")
