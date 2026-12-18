"""Steam discovery, Dota 2 paths and launch option helpers (Arch Linux friendly)."""

import os
import shlex
import shutil
import sys

import vdf

from core import base, config, log, output, utils


# --------------------------------------------------------------------------- #
# launch argument helpers
# --------------------------------------------------------------------------- #
def remove_lang_args(arg_string):
    """Remove every ``-language <value>`` pair from launch options."""
    if not arg_string:
        return ""
    tokens = arg_string.split()
    cleaned = []
    skip_next = False
    for i, token in enumerate(tokens):
        if skip_next:
            skip_next = False
            continue
        if token == "-language":
            if i + 1 < len(tokens) and not tokens[i + 1].startswith(("-", "+")):
                skip_next = True
            continue
        cleaned.append(token)
    return " ".join(cleaned)


def remove_specific_lang_arg(arg_string, lang_to_remove):
    """Remove ``-language <lang_to_remove>`` only, keeping other languages."""
    if not arg_string:
        return ""
    tokens = arg_string.split()
    cleaned = []
    skip_next = False
    for i, token in enumerate(tokens):
        if skip_next:
            skip_next = False
            continue
        if token == "-language":
            if i + 1 < len(tokens) and not tokens[i + 1].startswith(("-", "+")):
                if tokens[i + 1] == lang_to_remove:
                    skip_next = True
                    continue
                cleaned.append(token)
                continue
            cleaned.append(token)
            continue
        cleaned.append(token)
    return " ".join(cleaned)


def _selected_steam_ids(accounts=None):
    accounts = accounts if accounts is not None else get_steam_accounts()
    if config.get("apply_for_all"):
        return [acc["id"] for acc in accounts]
    chosen = config.get("steam_id")
    if chosen:
        return [str(chosen)]
    if accounts:
        return [accounts[0]["id"]]
    return []


def _localconfig_path(steam_id):
    return os.path.join(str(config.get("steam_root") or ROOT), "userdata", str(steam_id), "config", "localconfig.vdf")


def _load_launch_options(data):
    try:
        apps = data["UserLocalConfigStore"]["Software"]["Valve"]["Steam"]["apps"]
        return apps[base.STEAM_DOTA_ID].get("LaunchOptions", ""), apps[base.STEAM_DOTA_ID]
    except (KeyError, TypeError, AttributeError):
        return None, None


def get_prelaunch_command() -> str:
    """Return the shell command that runs ``prelaunch`` for Steam launch options."""
    override = os.environ.get("D2ML_LAUNCH_CMD")
    if override:
        return override
    found = shutil.which("dota2-minify-linux")
    if found:
        return found
    local_bin = os.path.join(os.path.expanduser("~"), ".local", "bin", "dota2-minify-linux")
    if os.path.isfile(local_bin) and os.access(local_bin, os.X_OK):
        return local_bin
    usr_bin = "/usr/bin/dota2-minify-linux"
    if os.path.isfile(usr_bin) and os.access(usr_bin, os.X_OK):
        return usr_bin
    # running from a git checkout: use the repo-root launcher
    source_launcher = os.path.join(os.path.dirname(base.package_dir), "dota2-minify-linux")
    if os.path.isfile(source_launcher) and os.access(source_launcher, os.X_OK):
        return source_launcher
    if getattr(sys, "frozen", False):
        return sys.executable
    return f"{shlex.quote(sys.executable)} -m minify_linux"


def _prelaunch_prefix() -> str:
    cmd = get_prelaunch_command()
    if base.is_win:
        return f'"{cmd}" prelaunch'
    # escape double quotes inside the bash -c payload
    escaped = cmd.replace("\\", "\\\\").replace('"', '\\"')
    return f'bash -c "{escaped} prelaunch" &&'


def add_prelaunch_to_launch_options(check_only=False):
    """Prefix Dota 2 launch options with a prelaunch runner when patch_on_launch is on.

    Unlike the old prefix juggling this keeps wrappers and arguments in place, e.g.
    ``gamemoderun %command% -vulkan`` becomes
    ``bash -c "dota2-minify-linux prelaunch" && gamemoderun %command% -vulkan``.
    """
    if not config.get("patch_on_launch"):
        return False

    prefix = _prelaunch_prefix()
    accounts = get_steam_accounts()
    changed = False
    for steam_id in _selected_steam_ids(accounts):
        vdf_path = _localconfig_path(steam_id)
        if not os.path.exists(vdf_path):
            continue
        try:
            with utils.open_utf8R(vdf_path) as file:
                data = vdf.load(file)
        except Exception:
            log.write_warning(f"Could not read {vdf_path}")
            continue
        launch_options, app_entry = _load_launch_options(data)
        if app_entry is None:
            continue
        launch_options = launch_options or ""
        if launch_options.startswith(prefix):
            continue

        if "%command%" in launch_options:
            new_options = f"{prefix} {launch_options}"
        elif launch_options.strip():
            new_options = f"{prefix} %command% {launch_options.strip()}"
        else:
            new_options = f"{prefix} %command%"

        if new_options != launch_options:
            if check_only:
                return True
            app_entry["LaunchOptions"] = new_options
            try:
                with utils.open_utf8R(vdf_path, "w") as file:
                    vdf.dump(data, file, pretty=True)
            except Exception:
                log.write_warning(f"Could not write {vdf_path}")
                continue
            changed = True
    return changed


def ensure_language_arg(launch_options: str, locale: str) -> str:
    """Return launch options with exactly one ``-language <locale>`` argument.

    Steam on Linux executes launch options through ``/bin/sh -c`` whenever they
    use ``%command%``. Putting ``-language`` before environment assignments or a
    wrapper (e.g. ``-language dutch __NV_PRIME... gamemoderun %command%``) makes
    bash treat the string as its own command-line options and the game exits
    immediately. Keep the language argument after ``%command%`` in that case,
    and prepend it only for plain argument lists without ``%command%``.
    """
    cleaned = remove_lang_args(launch_options or "").strip()
    if "%command%" in cleaned:
        return f"{cleaned} -language {locale}".strip()
    return f"-language {locale} {cleaned}".strip()


def fix_launch_options(check_only=False):
    """Ensure every selected account uses ``-language <resolved locale>`` for Dota 2."""
    steam_ids = _selected_steam_ids()
    successful_ids = []
    locale = config.get_locale()
    for steam_id in steam_ids:
        vdf_path = _localconfig_path(steam_id)
        if not os.path.exists(vdf_path):
            continue
        try:
            with utils.open_utf8R(vdf_path) as file:
                if not check_only:
                    output.add_text("&checking_launch_options")
                data = vdf.load(file)
        except Exception:
            log.write_warning(f"Could not read {vdf_path}")
            continue
        launch_options, app_entry = _load_launch_options(data)
        if app_entry is None:
            continue
        launch_options = launch_options or ""
        expected_options = ensure_language_arg(launch_options, locale)
        if expected_options != launch_options:
            if check_only:
                return True
            user_name = "?"
            for user in get_steam_accounts():
                if user["id"] == steam_id:
                    user_name = user["name"]
                    break
            output.add_text("&discrepancy_launch_options", user_name, locale, indent=True)
            app_entry["LaunchOptions"] = expected_options
            try:
                with utils.open_utf8R(vdf_path, "w") as file:
                    vdf.dump(data, file, pretty=True)
            except Exception:
                log.write_warning(f"Could not write {vdf_path}")
                continue
            successful_ids.append(steam_id)
    return successful_ids


def remove_minify_lang():
    """Remove the ``-language <resolved>`` argument for the English (dutch) fallback."""
    successful_ids = []
    if config.get("output_locale") != "english":
        return successful_ids
    locale = config.get_locale()
    for steam_id in _selected_steam_ids():
        vdf_path = _localconfig_path(steam_id)
        if not os.path.exists(vdf_path):
            continue
        try:
            with utils.open_utf8R(vdf_path) as file:
                data = vdf.load(file)
        except Exception:
            continue
        launch_options, app_entry = _load_launch_options(data)
        if app_entry is None or not launch_options:
            continue
        if "-language" in launch_options:
            app_entry["LaunchOptions"] = remove_specific_lang_arg(launch_options, locale)
            try:
                with utils.open_utf8R(vdf_path, "w") as file:
                    vdf.dump(data, file, pretty=True)
                successful_ids.append(steam_id)
            except Exception:
                pass
    return successful_ids


def _boot_vcfg_path():
    return os.path.join(LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "cfg", "boot.vcfg")


def restore_boot_language():
    """Undo the dutch UI language fallback in boot.vcfg when switching back to English."""
    if config.get("output_locale") != "english":
        return False
    boot_vcfg_path = _boot_vcfg_path()
    if not os.path.exists(boot_vcfg_path):
        return False
    try:
        with utils.open_utf8R(boot_vcfg_path) as file:
            data = vdf.load(file)
    except Exception:
        log.write_warning("Error reading boot.vcfg")
        return False
    if not isinstance(data, dict) or data.get("boot", {}).get("UILanguage") != "dutch":
        return False
    data["boot"]["UILanguage"] = "english"
    try:
        with utils.open_utf8(boot_vcfg_path, "w") as file:
            vdf.dump(data, file, pretty=True)
    except Exception:
        log.write_warning("Error writing boot.vcfg")
        return False
    return True


def fix_boot_language(check_only=False):
    """Make boot.vcfg UILanguage match the resolved output locale."""
    locale = config.get_locale()
    boot_vcfg_path = _boot_vcfg_path()
    if not os.path.exists(boot_vcfg_path):
        return False
    try:
        with utils.open_utf8R(boot_vcfg_path) as file:
            data = vdf.load(file)
    except Exception:
        log.write_warning("Error reading boot.vcfg")
        return False
    if not isinstance(data, dict):
        return False
    if data.get("boot", {}).get("UILanguage") == locale:
        return False
    if check_only:
        return True
    data.setdefault("boot", {})["UILanguage"] = locale
    try:
        with utils.open_utf8(boot_vcfg_path, "w") as file:
            vdf.dump(data, file, pretty=True)
    except Exception:
        log.write_warning("Error writing boot.vcfg")
        return False
    return True


# --------------------------------------------------------------------------- #
# Steam / library discovery
# --------------------------------------------------------------------------- #
def find_library_from_vdf(steam_root):
    """Read libraryfolders.vdf and store the library that contains Dota 2."""
    try:
        if not steam_root or steam_root == ".":
            return False
        reg_path = os.path.join(steam_root, "config", "libraryfolders.vdf")
        if not os.path.exists(reg_path):
            # older Steam layout
            reg_path = os.path.join(steam_root, "steamapps", "libraryfolders.vdf")
        if not os.path.exists(reg_path):
            return False
        with utils.open_utf8R(reg_path) as dump:
            vdf_data = vdf.load(dump)
        paths = []
        folders = vdf_data.get("libraryfolders", {})
        if isinstance(folders, dict):
            for folder_key, folder in folders.items():
                if isinstance(folder, dict) and isinstance(folder.get("path"), str):
                    paths.append(folder["path"])
                elif isinstance(folder, str) and folder.startswith("/"):
                    paths.append(folder)
        for path in paths:
            if os.path.exists(os.path.join(path, base.DOTA_EXECUTABLE_PATH)) or os.path.exists(
                os.path.join(path, base.DOTA_EXECUTABLE_PATH_FALLBACK)
            ):
                config.set("steam_library", path)
                return True
        if isinstance(folders, dict):
            # library exists but Dota was not found in any entry; keep the first path as a hint
            if paths:
                config.set("steam_library", paths[0])
        return False
    except Exception:
        log.write_warning("Error reading libraryfolders.vdf")
        return False


def get_steam_root_path():
    """Find the Steam root: configured path first, then common Arch/Flatpak/default paths."""
    if os.environ.get("D2ML_DISABLE_STEAM") == "1":
        return ""
    steam_root = config.get("steam_root", "")
    if isinstance(steam_root, str) and steam_root and os.path.exists(steam_root):
        return steam_root
    found_path = ""
    if base.is_win:
        with utils.try_pass():
            import winreg

            hkey = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")
            steam_path = winreg.QueryValueEx(hkey, "InstallPath")[0]
            if os.path.exists(steam_path):
                found_path = steam_path
    if not found_path:
        for candidate in base.STEAM_DEFAULT_INSTALLATION_PATHS:
            if os.path.exists(candidate):
                found_path = candidate
                break
    if found_path:
        config.set("steam_root", found_path)
        config.set("steam_library", found_path)
        return found_path
    return ""


def _resolve_library(steam_root: str) -> str:
    library = config.get("steam_library", "")
    if isinstance(library, str) and library and (
        os.path.exists(os.path.join(library, base.DOTA_EXECUTABLE_PATH))
        or os.path.exists(os.path.join(library, base.DOTA_EXECUTABLE_PATH_FALLBACK))
    ):
        return library
    if steam_root and find_library_from_vdf(steam_root):
        resolved = config.get("steam_library", "")
        if isinstance(resolved, str):
            return resolved
    if isinstance(library, str) and library:
        return library
    return steam_root


# --------------------------------------------------------------------------- #
# Steam accounts
# --------------------------------------------------------------------------- #
BASE_STEAM_64 = (1 << 56) | (1 << 52) | (1 << 32)


def steam64_to_account_id(steam64) -> str:
    try:
        return str(int(steam64) & 0xFFFFFFFF)
    except (ValueError, TypeError):
        return str(steam64)


def account_id_to_steam64(account_id) -> int:
    try:
        return int(account_id) | BASE_STEAM_64
    except (ValueError, TypeError):
        return 0


def get_loginusers_data() -> dict:
    """Map 32-bit account id -> login info from loginusers.vdf."""
    user_map = {}
    if not ROOT:
        return user_map
    loginusers_path = os.path.join(ROOT, "config", "loginusers.vdf")
    if os.path.exists(loginusers_path):
        try:
            with utils.open_utf8R(loginusers_path) as f:
                data = vdf.load(f)
            users = data.get("users", {})
            if isinstance(users, dict):
                for s64_str, udata in users.items():
                    if not isinstance(udata, dict):
                        continue
                    acc_id = steam64_to_account_id(s64_str)
                    try:
                        ts = int(udata.get("Timestamp", 0))
                    except (ValueError, TypeError):
                        ts = 0
                    user_map[acc_id] = {
                        "steam64": s64_str,
                        "persona_name": str(udata.get("PersonaName", "")),
                        "account_name": str(udata.get("AccountName", "")),
                        "timestamp": ts,
                        "autologin": udata.get("AutoLogin") == "1",
                    }
        except Exception as e:
            log.write_warning(f"Error reading loginusers.vdf: {e}")
    return user_map


def get_steam_accounts():
    """Return all userdata accounts that have Dota 2 data, most recent first."""
    accounts = []
    if not ROOT or not os.path.exists(os.path.join(ROOT, "userdata")):
        return accounts
    loginusers_map = get_loginusers_data()
    try:
        user_ids = [
            x
            for x in os.listdir(os.path.join(ROOT, "userdata"))
            if x.isdigit() and os.path.isdir(os.path.join(ROOT, "userdata", x))
        ]
    except OSError:
        return accounts
    for user_id in user_ids:
        if not os.path.exists(os.path.join(ROOT, "userdata", user_id, base.STEAM_DOTA_ID)):
            continue
        login_info = loginusers_map.get(user_id, {})
        username = login_info.get("persona_name", "")
        account_name = login_info.get("account_name", "")
        timestamp = login_info.get("timestamp", 0)
        if not username:
            localconfig_path = os.path.join(ROOT, "userdata", user_id, "config", "localconfig.vdf")
            if os.path.exists(localconfig_path):
                try:
                    with utils.open_utf8R(localconfig_path) as f:
                        data = vdf.load(f)
                    friends = data.get("UserLocalConfigStore", {}).get("friends", {})
                    username = friends.get("PersonaName", "?") if isinstance(friends, dict) else "?"
                except Exception:
                    username = "?"
            else:
                username = "?"
        accounts.append(
            {"id": user_id, "name": username, "account_name": account_name, "timestamp": timestamp}
        )
    accounts.sort(key=lambda acc: acc["timestamp"], reverse=True)
    return accounts


ROOT = get_steam_root_path()
LIBRARY = _resolve_library(ROOT)
current_steam_id = config.get("steam_id")
if not current_steam_id and ROOT:
    for _account in get_steam_accounts():
        config.set("steam_id", _account["id"])
        current_steam_id = _account["id"]
        break

if base.is_linux:
    steam_executable_path = os.path.join(ROOT, "steam") if ROOT else "steam"
elif base.is_win:
    steam_executable_path = os.path.join(ROOT, "steam.exe") if ROOT else "steam.exe"
else:
    steam_executable_path = os.path.join(ROOT, "steam") if ROOT else "steam"


def dota_install_ready() -> bool:
    """True when the Dota 2 game pak can be resolved from the configured library."""
    try:
        from core import constants

        return bool(LIBRARY) and os.path.exists(constants.dota_game_pak_path)
    except Exception:
        return False
