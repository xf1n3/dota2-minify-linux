"""Helpers shared by the patch pipeline and mod scripts."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath

import vpk
from core import base, config, constants, fs, log, mods_shared, output, utils
from patch import manifest_utils, validators

compiler_filepicker_path = ""
output_path = config.get("output_path", constants.minify_default_dota_pak_output_path)


def sync_output_path():
    """Pick the Dota language folder for the configured output locale."""
    global output_path
    locale = config.get_locale()
    matching = [lang for lang in constants.minify_dota_possible_language_output_paths if locale in os.path.basename(lang)]
    if matching:
        output_path = matching[0]
    elif locale == "dutch":
        output_path = constants.minify_default_dota_pak_output_path
    else:
        output_path = os.path.join(
            os.path.dirname(constants.minify_default_dota_pak_output_path), f"dota_{locale}"
        )
    config.set("output_path", output_path)
    return output_path


sync_output_path()


ASSET_PACK_SOURCES = [
    (
        "builtin-mod-assets.tar.gz",
        "https://github.com/xf1n3/dota2-minify-linux/releases/latest/download/builtin-mod-assets.tar.gz",
    ),
    (
        "upstream-dota2-minify.tar.gz",
        "https://codeload.github.com/Egezenn/dota2-minify/tar.gz/refs/heads/main",
    ),
]


def ensure_mod_asset_pack(script_file: str) -> bool:
    """Fetch compiled mod assets listed in asset_pack.json on first use.

    The repository ships only text definitions for compiled-asset mods. Their
    binary files (compiled models, textures, sounds, layout overrides) live in a
    release asset pack with the upstream GPL repository as a fallback mirror.
    """
    mod_dir = os.path.dirname(os.path.abspath(script_file))
    meta_path = os.path.join(mod_dir, "asset_pack.json")
    if not os.path.isfile(meta_path):
        return True
    meta = config.read_json_file(meta_path)
    mod_name = meta.get("mod") or os.path.basename(mod_dir)
    target_dir = os.path.join(mod_dir, meta.get("target", "files"))
    marker = os.path.join(mod_dir, ".asset_pack_ready")

    def _target_has_files() -> bool:
        if not os.path.isdir(target_dir):
            return False
        for _root, _dirs, files in os.walk(target_dir):
            if files:
                return True
        return False

    if os.path.exists(marker) and _target_has_files():
        return True
    if _target_has_files():
        with utils.open_utf8(marker, "w") as handle:
            handle.write("existing\n")
        return True

    cache_dir = os.path.join(base.cache_dir, "packs")
    fs.create_dirs(cache_dir)
    archive_path = None
    for filename, url in ASSET_PACK_SOURCES:
        candidate = os.path.join(cache_dir, filename)
        if os.path.isfile(candidate) and os.path.getsize(candidate) > 1024:
            archive_path = candidate
            break
        output.add_text(f"-> Downloading built-in mod assets for {mod_name}...")
        if fs.download_file(url, candidate, name=f"Built-in assets ({mod_name})", task_id=f"asset-pack:{mod_name}", timeout=60, retries=1):
            archive_path = candidate
            break
        fs.remove_path(candidate)
    if not archive_path:
        log.write_warning(
            f"Could not download the asset pack for '{mod_name}'. Blacklist/CSS parts still work; retry with internet access."
        )
        return False

    license_dir = os.path.join(base.cache_dir, "packs", "license")
    fs.create_dirs(license_dir)
    marker_token = f"mods/{mod_name}/"
    extracted = 0
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                name = member.name.replace("\\", "/")
                idx = name.find(marker_token)
                if idx == -1:
                    continue
                rel = name[idx + len(marker_token) :]
                parts = PurePosixPath(rel).parts
                if not parts or any(part in ("", ".", "..") for part in parts) or rel.startswith("/"):
                    continue
                dest = os.path.join(mod_dir, *parts)
                if not os.path.abspath(dest).startswith(os.path.abspath(mod_dir) + os.sep):
                    continue
                fs.create_dirs(os.path.dirname(dest))
                source = tar.extractfile(member)
                if source is None:
                    continue
                with open(dest, "wb") as out:
                    shutil.copyfileobj(source, out)
                extracted += 1
    except Exception as exc:
        log.write_warning(f"Failed to extract built-in mod assets for '{mod_name}': {exc}")
        fs.remove_path(archive_path)
        return False

    if not extracted:
        log.write_warning(f"The asset pack does not contain files for '{mod_name}'.")
        return False
    with utils.open_utf8(marker, "w") as handle:
        handle.write("asset-pack-v1\n")
    output.add_text(f"-> Asset pack ready for {mod_name} ({extracted} files)", msg_type="success")
    return True


def get_blank_file_extensions():
    extensions = []
    if os.path.isdir(base.blank_files_dir):
        for file in os.listdir(base.blank_files_dir):
            extensions.append(os.path.splitext(file)[1])
    return extensions


def compile():  # noqa: A001 - matches mod API name
    """Run Dota 2's resourcecompiler (through wine on Linux) on the compile input folder."""
    os.makedirs(os.path.dirname(base.log_rescomp), exist_ok=True)
    command = [
        constants.dota_resource_compiler_path,
        "-i",
        constants.minify_dota_compile_input_path + "/*",
        "-r",
    ]
    if not base.is_win:
        command.insert(0, "wine")
    env = os.environ.copy()
    env.setdefault("WINEDEBUG", "-all")
    with open(base.log_rescomp, "wb") as file:
        try:
            rescomp = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=env,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if base.is_win else 0,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(f"resourcecompiler could not be started: {exc}") from exc
        file.write(rescomp.stdout or b"")
        validators.resourcecompiler(rescomp.returncode, rescomp.stdout or b"")


def compile_assets(input_path=None, output_path=None, pak_path=None):
    """Compile a folder containing images/XML with resourcecompiler and optionally pack it."""
    if compiler_filepicker_path:
        input_path = compiler_filepicker_path
        output_path = os.path.join(input_path, os.pardir, "#Minify_compiled")
        output.clean()
    if not output_path:
        output_path = os.path.join(input_path or "", os.pardir, "#Minify_compiled")
    if not input_path or not os.path.exists(input_path):
        output.add_text("&compile_no_path")
        return

    img_list = [str(f.relative_to(input_path)) for f in Path(input_path).rglob("*.png") if f.is_file()]
    output.add_text("&compile_init", input_path)
    fs.remove_path(constants.minify_dota_compile_input_path, output_path)
    fs.create_dirs(constants.minify_dota_compile_input_path)
    with utils.open_utf8(os.path.join(input_path, "ref.xml"), "w") as file:
        file.write(create_img_ref_xml(img_list))
    for item in os.listdir(input_path):
        src = os.path.join(input_path, item)
        dst = os.path.join(constants.minify_dota_compile_input_path, item)
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        elif os.path.isfile(src):
            shutil.copy(src, dst)
    compile()
    fs.create_dirs(constants.minify_dota_compile_output_path)
    shutil.copytree(constants.minify_dota_compile_output_path, output_path, dirs_exist_ok=True)
    fs.remove_path(
        constants.minify_dota_compile_input_path,
        constants.minify_dota_compile_output_path,
        os.path.join(input_path, "ref.xml"),
        os.path.join(output_path, "ref.vxml_c"),
    )
    fs.create_dirs(constants.minify_dota_tools_required_path)
    output.add_text("&compile_successful", output_path)
    if pak_path:
        vpk_file = vpk.new(output_path)
        vpk_file.save(pak_path)
        output.add_text("&compile_created_pak", pak_path)


def extract_workshop_tools() -> bool:
    """Copy the minimum files needed for resourcecompiler into config/rescomproot."""
    output.clean()
    fs.remove_path(base.rescomp_override_dir)
    fails = 0
    for i, path in enumerate(constants.dota_tools_paths):
        if os.path.exists(path):
            if os.path.isdir(path):
                shutil.copytree(path, constants.dota_tools_extraction_paths[i])
            else:
                fs.create_dirs(os.path.dirname(constants.dota_tools_extraction_paths[i]))
                shutil.copy(path, constants.dota_tools_extraction_paths[i])
        else:
            output.add_text(f"Extraction of {path} failed", msg_type="error")
            fails += 1
    if fails:
        return False
    constants.recalc_rescomp_dirs()
    if os.path.exists(constants.dota_resource_compiler_path):
        import conditions

        conditions.workshop_installed = True
        output.add_text("Extracted workshop tools successfully.")
        return True
    output.add_text(f"Extraction of {constants.dota_resource_compiler_path} failed", msg_type="error")
    return False


def create_img_ref_xml(img_path_list):
    xml_list = [f'\t\t\t<Image src="file://{img_path}" />' for img_path in img_path_list]
    return (
        "<root>\n"
        '    <Panel class="AddonLoadingRoot">\n'
        + "\n".join(xml_list)
        + "\n    </Panel>\n</root>\n"
    )


def _prepare_script_import(script_path: str, mod_name: str, suffix: str):
    mod_dir = os.path.dirname(script_path)
    cfg = manifest_utils.get_mod(mod_dir)
    if cfg.get("browser"):
        log.write_warning(f"Python script execution is disabled for browser mods: {mod_name}")
        return None
    script_dir = os.path.dirname(script_path)
    if script_dir in sys.path:
        sys.path.remove(script_dir)
    sys.path.insert(0, script_dir)
    sys.modules.pop("script", None)
    module_name = mod_name.replace(" ", "").replace("#", "").lower() + f"_{suffix}"
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def exec_script(script_path, mod_name, order_name, _terminal_output=True):
    """Execute a mod lifecycle script and call its ``main()`` if present."""
    if not os.path.exists(script_path):
        return None
    module = _prepare_script_import(script_path, mod_name, f"{order_name}_script")
    if module is None:
        return None
    main_func = getattr(module, "main", None)
    if callable(main_func):
        if _terminal_output:
            output.add_text("&script_execution", mod_name, order_name, indent=True)
        result = main_func()
        if _terminal_output:
            output.add_text("&script_success", mod_name, order_name, msg_type="success", indent=True)
        return result
    log.write_warning("&script_no_main", mod_name, order_name, indent=True)
    return None


def bulk_exec_script(order_name, terminal_output=True, mods=None):
    """Run ``script_<order>.py`` hooks for the relevant mods."""
    bulk_name = f"script_{order_name}.py"
    any_ran = False
    mod_names = constants.mods_with_order
    if mods is not None:
        mod_names = [mod for mod in mod_names if mod in mods]

    for mod_name in mod_names:
        root = os.path.join(base.mods_dir, mod_name)
        script_path = os.path.join(root, bulk_name)
        if not os.path.isfile(script_path) or mods_shared.is_ignored_folder(mod_name):
            continue
        cfg = manifest_utils.get_mod(root)
        if cfg.get("browser"):
            continue
        always = cfg.get("always", False)
        if mods is None and not (always or order_name in ["initial", "uninstall"] or mods_shared.get_state(mod_name)):
            continue
        result = exec_script(script_path, mod_name, order_name, _terminal_output=terminal_output)
        if result:
            any_ran = True
    return any_ran


def exec_script_function(script_path, mod_name, function_name="main"):
    """Call a named function from ``script_utility.py`` (bound to button settings)."""
    if not os.path.exists(script_path):
        log.write_warning(f"Script file not found: {script_path}")
        return None
    module = _prepare_script_import(script_path, mod_name, "utility")
    if module is None:
        return None
    func = getattr(module, function_name, None)
    if callable(func):
        return func()
    log.write_warning(f"Function '{function_name}' not found in {script_path}")
    return None
