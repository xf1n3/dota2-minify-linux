"""CLI entry point: GUI by default, headless commands for patching and automation."""

import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from core import base, utils

base.original_cwd = os.getcwd()
utils.prepare_home()

import json  # noqa: E402
import shlex  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from typing import Optional  # noqa: E402

import helper  # noqa: E402
import patch  # noqa: E402
import typer  # noqa: E402
import ui  # noqa: E402
from core import base, constants, mods_shared, utils  # noqa: E402
from core import config as _config  # noqa: E402

app = typer.Typer(
    name="dota2-minify-linux",
    help="Dota 2 mod patcher & toolkit for Arch Linux (GUI + CLI).",
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _version_callback(value: bool) -> None:
    if value:
        print(base.VERSION)
        raise typer.Exit()


def _resolve_path(path: str) -> str:
    if os.path.isabs(path):
        return path
    original_cwd = getattr(base, "original_cwd", None)
    return os.path.abspath(os.path.join(original_cwd, path)) if original_cwd else os.path.abspath(path)


def _apply_paths(config_path: Optional[str], mods_path: Optional[str]) -> None:
    if config_path:
        base.main_config_file_dir = _resolve_path(config_path)
    if mods_path:
        base.mods_config_dir = _resolve_path(mods_path)


def _ensure_mods_file() -> None:
    mods_shared.scan_mods()
    states = _config.read_json_file(base.mods_config_dir) if os.path.exists(base.mods_config_dir) else {}
    if any(mod not in states for mod in constants.mods_with_order):
        for mod in constants.mods_with_order:
            states.setdefault(mod, False)
        _config.write_json_file(base.mods_config_dir, dict(sorted(states.items())))


def _open_in_editor(file: str, editor: Optional[str]) -> None:
    if not os.path.exists(file):
        _config.write_json_file(file, {})
    if editor:
        editor_cmd = editor
    else:
        editor_cmd = os.environ.get("EDITOR") or os.environ.get("VISUAL") or "vi"
    result = subprocess.run([*shlex.split(editor_cmd), file])
    raise typer.Exit(result.returncode)


@app.callback(invoke_without_command=True)
def _main(
    ctx: typer.Context,
    version: bool = typer.Option(
        None,
        "--version",
        "-v",
        help="Print version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
    host: bool = typer.Option(
        False,
        "--host",
        help="Serve the UI on a local port and open it in an app window instead of the native WebView.",
    ),
    no_window: bool = typer.Option(
        False,
        "--no-window",
        help="With --host: only serve the UI (print the URL, do not open a window). Useful for testing/remote use.",
    ),
    port: int = typer.Option(
        0,
        "--port",
        min=0,
        max=65535,
        help="With --host: listen on this local port (0 picks a free port).",
    ),
):
    base.HEADLESS = ctx.invoked_subcommand is not None
    if ctx.invoked_subcommand not in ("config", "mods", "doctor"):
        utils.setup_system()

    if ctx.invoked_subcommand is None:
        ui.launch(host=host, no_window=no_window, port=port)


@app.command(name="patch")
def run_patch(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="Path to config file."),
    mods_path: Optional[str] = typer.Option(None, "--mods", "-m", help="Path to mods file."),
    number: int = typer.Option(
        66,
        "--number",
        "-n",
        min=0,
        max=99,
        help="Pak number for the output VPK (default: 66).",
    ),
    mods_string: Optional[str] = typer.Option(
        None,
        "--mods-string",
        help='Compile only these comma-separated mods, e.g. "foo,bar". Doesn\'t eval conditions.',
    ),
):
    """Build the language pak from the enabled mods."""
    _apply_paths(config_path, mods_path)
    print("Starting patch process...")
    patch.patcher(number=number, mods_string=mods_string)


@app.command(
    name="prelaunch",
    context_settings={
        "allow_extra_args": True,
        "ignore_unknown_options": True,
        "help_option_names": ["--help"],
    },
)
def run_prelaunch(
    ctx: typer.Context,
    config_path: Optional[str] = typer.Option(None, "--config", help="Path to config file."),
    mods_path: Optional[str] = typer.Option(None, "--mods", help="Path to mods file."),
):
    """Re-patch when Dota 2 updated, run prelaunch scripts, then optionally launch a command."""
    _apply_paths(config_path, mods_path)
    current_version = ""
    if os.path.exists(constants.dota_steam_inf_path):
        with utils.open_utf8R(constants.dota_steam_inf_path) as f:
            current_version = f.read()
    cached_version = ""
    if os.path.exists(base.dota_steam_inf_cache):
        with utils.open_utf8R(base.dota_steam_inf_cache) as f:
            cached_version = f.read()
    patch_ran = current_version != cached_version or not cached_version

    if patch_ran:
        print("Dota 2 version changed or first run. Starting patch...")
        patch.patcher()
        _config.set("last_patch_time", int(time.time()))
    else:
        print("Dota 2 version has not changed. Skipping patch.")
        any_ran = helper.bulk_exec_script("prelaunch")
        if any_ran:
            _config.set("last_patch_time", int(time.time()))

    if ctx and ctx.args:
        original_cwd = getattr(base, "original_cwd", None)
        game_cwd = (
            original_cwd
            if original_cwd and os.path.exists(original_cwd)
            else (os.path.dirname(ctx.args[0]) if os.path.dirname(ctx.args[0]) else None)
        )
        try:
            proc = subprocess.Popen(ctx.args, cwd=game_cwd)
        except Exception as e:
            print(f"Failed to launch game: {e}")
            raise typer.Exit(code=1)
        exit_code = proc.wait()
        raise typer.Exit(code=exit_code)


@app.command()
def config(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="Path to config file."),
    editor: Optional[str] = typer.Option(None, "--editor", "-e", help="Editor binary to use (defaults to $EDITOR)."),
    show: bool = typer.Option(False, "--json", "-j", help="Print contents."),
    print_path: bool = typer.Option(False, "--path", "-p", help="Print path."),
):
    """Show, edit or locate the main config file."""
    _apply_paths(config_path, None)
    if show:
        print(json.dumps(_config.read_json_file(base.main_config_file_dir), indent=2))
        return
    if print_path:
        print(base.main_config_file_dir)
        return
    _open_in_editor(base.main_config_file_dir, editor)


@app.command()
def mods(
    mods_path: Optional[str] = typer.Option(None, "--mods", "-m", help="Path to mods file."),
    editor: Optional[str] = typer.Option(None, "--editor", "-e", help="Editor binary to use (defaults to $EDITOR)."),
    show: bool = typer.Option(False, "--json", "-j", help="Print contents."),
    print_path: bool = typer.Option(False, "--path", "-p", help="Print path."),
):
    """Show, edit or locate the mods state file."""
    _apply_paths(None, mods_path)
    _ensure_mods_file()
    if show:
        print(json.dumps(_config.read_json_file(base.mods_config_dir), indent=2))
        return
    if print_path:
        print(base.mods_config_dir)
        return
    _open_in_editor(base.mods_config_dir, editor)


@app.command()
def uninstall(
    config_path: Optional[str] = typer.Option(None, "--config", "-c", help="Path to config file."),
    mods_path: Optional[str] = typer.Option(None, "--mods", "-m", help="Path to mods file."),
    force: bool = typer.Option(False, "--force", "-f", help="Wipe the contents of all language dirs."),
):
    """Remove the paks created by dota2-minify-linux."""
    _apply_paths(config_path, mods_path)
    if force:
        patch.unins.wipe()
    else:
        patch.unins.uninstall()


@app.command()
def doctor():
    """Print a quick environment report (Steam, Dota 2, tools) for troubleshooting."""
    import shutil as _shutil

    import conditions
    from core import log, steam

    conditions.is_compiler_found()
    conditions.check_binaries()
    print(f"{base.APP_NAME} {base.VERSION}")
    print(f"data home:      {base.base_dir}")
    print(f"config:         {base.main_config_file_dir}")
    print(f"mods:           {base.mods_dir}")
    print(f"steam root:     {steam.ROOT or '(not found)'}")
    print(f"steam library:  {steam.LIBRARY or '(not found)'}")
    print(f"dota pak:       {constants.dota_game_pak_path} ({'found' if os.path.exists(constants.dota_game_pak_path) else 'MISSING'})")
    print(f"output dir:     {helper.output_path}")
    print(f"wine:           {_shutil.which('wine') or 'MISSING'} (needed with workshop tools)")
    print(f"ripgrep:        {constants.rg_exec_path if conditions.check_binaries() else 'MISSING'}")
    print(f"workshop tools: {'found at ' + constants.dota_resource_compiler_path if conditions.workshop_installed else 'not installed'}")
    if conditions.workshop_installed:
        print(f"s2v:            {constants.s2v_exec_path}")
    accounts = steam.get_steam_accounts()
    account_text = ", ".join(f"{a['name']} ({a['id']})" for a in accounts) or "(none)"
    print(f"steam accounts: {account_text}")
    print(f"active account: {_config.get('steam_id', '(not set)')}")
    warnings = base.log_warnings
    if os.path.exists(warnings) and os.path.getsize(warnings):
        print(f"warnings log:   {warnings}")
    print("\nDiagnostics:\n" + log.build_diagnostics())


def main() -> None:
    app()


if __name__ == "__main__":
    main()
