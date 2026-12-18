"""Web UI backend: Api class, pywebview launcher and local HTTP host (--host)."""

import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlparse

import requests

from core import base, config, constants, fs, output, utils
from ui.services import ConfigService, DialogService, ModService, PatchService, PluginService


class Api:
    def __init__(self) -> None:
        self._host_shutdown: Any = None
        self.patch_service = PatchService()
        self.mod_service = ModService()
        self.config_service = ConfigService()
        self.plugin_service = PluginService()
        self.dialog_service = DialogService()
        try:
            from core import registry
            import plugins

            if not registry.get_plugins():
                plugins.initialize()
        except Exception:
            pass

    def set_window(self, window: Any) -> None:
        self.patch_service.set_window(window)

    def close(self) -> None:
        self.patch_service.close()

    def set_host_shutdown(self, callback: Any) -> None:
        self._host_shutdown = callback

    def shutdown_host(self) -> bool:
        if self._host_shutdown:
            self._host_shutdown()
        return True

    # ---- patching --------------------------------------------------------
    def start_patch(self) -> Dict[str, Any]:
        return self.patch_service.start_patch()

    def start_uninstall(self, remove_everything: bool = False) -> Dict[str, Any]:
        return self.patch_service.start_uninstall(remove_everything)

    def is_patching(self) -> bool:
        return self.patch_service.is_patching()

    def get_logs(self) -> List[Dict[str, Any]]:
        return self.patch_service.get_logs()

    def get_downloads(self) -> List[Dict[str, Any]]:
        return self.patch_service.get_downloads()

    def clear_logs(self) -> bool:
        return self.patch_service.clear_logs()

    # ---- mods ------------------------------------------------------------
    def get_mods(self, include_previews: bool = True) -> List[Dict[str, Any]]:
        return self.mod_service.get_mods(include_previews=bool(include_previews))

    def get_mod_details(self, mod_name: str, lang: str | None = None) -> Dict[str, Any]:
        return self.mod_service.get_mod_details(mod_name, lang)

    def set_mods(self, data: Dict[str, bool]) -> bool:
        return self.mod_service.set_mods(data)

    # ---- settings / localisation ----------------------------------------
    def get_available_languages(self) -> List[str]:
        return self.config_service.get_available_languages()

    def is_debug_env(self) -> bool:
        return self.config_service.is_debug_env()

    def is_frozen(self) -> bool:
        return bool(base.FROZEN)

    def get_version(self) -> str:
        return base.VERSION

    @staticmethod
    def is_portable() -> bool:
        return True

    def get_localization(self, lang: str = "en") -> Dict[str, str]:
        return self.config_service.get_localization(lang)

    def get_plugin_localization(self, plugin_id: str, lang: str = "en") -> Dict[str, str]:
        return self.plugin_service.get_localization(plugin_id, lang)

    def get_current_locale(self) -> str:
        return self.config_service.get_current_locale()

    def set_locale(self, lang: str) -> bool:
        return self.config_service.set_locale(lang)

    def get_available_game_languages(self) -> List[str]:
        return self.config_service.get_available_game_languages()

    def get_current_game_language(self) -> str:
        return self.config_service.get_current_game_language()

    def set_game_language(self, lang: str) -> bool:
        return self.config_service.set_game_language(lang)

    def get_steam_accounts(self) -> List[Dict[str, Any]]:
        return self.config_service.get_steam_accounts()

    def get_settings(self) -> Dict[str, Any]:
        return self.config_service.get_settings()

    def set_setting(self, key: str, value: Any, mod_name: str | None = None) -> bool:
        return self.config_service.set_setting(key, value, mod_name)

    def run_mod_function(self, mod_name: str, function_name: str) -> bool:
        return self.config_service.run_mod_function(mod_name, function_name)

    def reset_native_settings(self) -> bool:
        return self.config_service.reset_native_settings()

    def reset_mod_settings(self, mod_name: str) -> bool:
        return self.config_service.reset_mod_settings(mod_name)

    def get_available_themes(self) -> List[Dict[str, str]]:
        return self.config_service.get_available_themes()

    def get_theme_css(self, theme_name: str | None = None) -> str:
        return self.config_service.get_theme_css(theme_name)

    # ---- misc ------------------------------------------------------------
    def get_state(self, key: str, default: Any = None) -> Any:
        return utils.read_states().get(key, default)

    def set_state(self, key: str, value: Any) -> bool:
        utils.write_states(key, value)
        return True

    def open_url(self, url: str) -> bool:
        try:
            parsed = urlparse(str(url))
            if parsed.scheme in ("http", "https", "mailto"):
                webbrowser.open(str(url))
                return True
        except Exception:
            pass
        return False

    def open_config_directory(self) -> None:
        fs.open_thing(base.config_dir)

    def create_debug_zip(self) -> Dict[str, Any]:
        from core import log

        try:
            filename = log.create_debug_zip()
            return {"success": True, "file": filename}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_readme_content(self) -> Dict[str, Any]:
        try:
            readme = ""
            license_text = ""
            for candidate in (
                os.path.join(os.path.dirname(base.package_dir), "README.md"),
                os.path.join(base.assets_dir, "about.md"),
            ):
                if os.path.isfile(candidate):
                    with open(candidate, encoding="utf-8", errors="replace") as f:
                        readme = f.read()
                    break
            for candidate in (
                os.path.join(os.path.dirname(base.package_dir), "LICENSE"),
                os.path.join(base.assets_dir, "LICENSE.txt"),
            ):
                if os.path.isfile(candidate):
                    with open(candidate, encoding="utf-8", errors="replace") as f:
                        license_text = f.read()
                    break
            return {"success": True, "readme": readme, "license": license_text}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def perform_update(self, url: str = "") -> bool:
        webbrowser.open(base.github_latest)
        return False

    # ---- workshop tools --------------------------------------------------
    def check_workshop_tools_needed(self) -> bool:
        import conditions

        conditions.is_compiler_found()
        return bool(base.is_linux and not constants.rescomp_override and conditions.workshop_installed)

    def extract_workshop_tools(self) -> bool:
        import conditions
        import helper

        conditions.is_compiler_found()
        result = bool(helper.extract_workshop_tools())
        conditions.is_compiler_found()
        return result

    def is_workshop_installed(self) -> bool:
        import conditions

        return bool(conditions.is_compiler_found())

    def download_workshop_tools(self) -> bool:
        import conditions

        repo_url = "https://github.com/Dota-Modding-Community/workshoptools/releases/latest/download/resourcecompiler.zip"
        api_url = "https://api.github.com/repos/Dota-Modding-Community/workshoptools/releases/latest"
        download_url = repo_url
        try:
            resp = requests.get(api_url, headers={"User-Agent": "dota2-minify-linux"}, timeout=10)
            if resp.status_code == 200:
                for asset in resp.json().get("assets", []):
                    if str(asset.get("name", "")).endswith(".zip"):
                        download_url = asset.get("browser_download_url", repo_url)
                        break
        except Exception as e:
            from core import log

            log.write_warning(f"Could not query GitHub API for workshoptools release: {e}")

        cache_dir = os.path.join(base.cache_dir, "downloads")
        fs.create_dirs(cache_dir)
        zip_path = os.path.join(cache_dir, "workshoptools.zip")
        output.add_text(f"Downloading Workshop Tools from {download_url}...")
        success = fs.download_file(
            url=download_url, target_path=zip_path, name="workshoptools.zip", task_id="workshoptools", emit_progress=True
        )
        if not success or not os.path.exists(zip_path):
            output.add_text("Failed to download Workshop Tools.", msg_type="error")
            return False

        output.add_text("Expanding Workshop Tools to config/rescomproot...")
        target_dir = base.rescomp_override_dir
        fs.create_dirs(target_dir)
        if not fs.extract_archive(zip_path, target_dir):
            output.add_text("Failed to extract Workshop Tools archive.", msg_type="error")
            return False
        inner_dir = os.path.join(target_dir, "resourcecompiler")
        if os.path.isdir(inner_dir):
            for item in os.listdir(inner_dir):
                src = os.path.join(inner_dir, item)
                dst = os.path.join(target_dir, item)
                if os.path.exists(dst):
                    fs.remove_path(dst)
                fs.move_path(src, dst)
            fs.remove_path(inner_dir)
        fs.remove_path(zip_path)
        constants.recalc_rescomp_dirs()
        if (base.is_linux or base.is_mac) and os.path.exists(constants.dota_resource_compiler_path):
            try:
                st = os.stat(constants.dota_resource_compiler_path)
                os.chmod(constants.dota_resource_compiler_path, st.st_mode | 0o111)
            except OSError:
                pass
        compiler_exists = os.path.exists(constants.dota_resource_compiler_path)
        conditions.workshop_installed = compiler_exists
        if compiler_exists:
            output.add_text("Workshop Tools installed successfully!", msg_type="success")
            return True
        output.add_text(f"resourcecompiler.exe was not found at {constants.dota_resource_compiler_path}", msg_type="error")
        return False

    # ---- legacy mods -----------------------------------------------------
    def get_legacy_mods(self) -> List[str]:
        backup_dirs = sorted(path for path in Path(base.base_dir).glob("mods_old_*") if path.is_dir())
        entries: List[str] = []
        if backup_dirs:
            backup_dir = backup_dirs[-1]
            mods_dir = Path(base.mods_dir)
            entries.extend(
                f"{backup_dir.name}/{entry.name}"
                for entry in sorted(backup_dir.iterdir())
                if not (mods_dir / entry.name).exists()
            )
        return entries

    def import_legacy_mods(self, import_mods: bool = True) -> Dict[str, Any]:
        migrated = []
        discarded = []
        fs.create_dirs(base.mods_dir)
        backup_dirs = sorted(path for path in Path(base.base_dir).glob("mods_old_*") if path.is_dir())
        backup_dir = backup_dirs[-1] if backup_dirs else None
        if backup_dir:
            for source in sorted(backup_dir.iterdir()):
                destination = Path(base.mods_dir) / source.name
                try:
                    if not import_mods or destination.exists():
                        discarded.append(source.name)
                        fs.remove_path(str(source))
                    else:
                        shutil.move(str(source), str(destination))
                        migrated.append(source.name)
                except OSError:
                    discarded.append(source.name)
                    fs.remove_path(str(source))
            try:
                backup_dir.rmdir()
            except OSError:
                pass
            for stale_dir in backup_dirs[:-1]:
                fs.remove_path(str(stale_dir))
        return {"migrated": migrated, "discarded": discarded}

    # ---- plugins ---------------------------------------------------------
    def get_plugin_tabs(self) -> List[Dict[str, Any]]:
        return self.plugin_service.get_tabs(resolve_func=self._resolve_plugin_entry)

    def get_plugin_content(self, plugin_id: str) -> str:
        return self.plugin_service.get_content(plugin_id)

    def _resolve_plugin_entry(self, p_path: str) -> Optional[str]:
        return self.plugin_service._resolve_plugin_entry(p_path)

    def call_plugin_api(self, plugin_id: str, action: str, params: Dict[str, Any] = None) -> Any:
        return self.plugin_service.call_api(plugin_id, action, params)

    # ---- dialogs (for mod utility scripts) ------------------------------
    def pick_file(self, title: str = "Select File", file_types: List[str] | None = None) -> Optional[str]:
        return self.dialog_service.pick_file(title, tuple(file_types or ()))

    def pick_files(self, title: str = "Select Files", file_types: List[str] | None = None) -> List[str]:
        return self.dialog_service.pick_files(title, tuple(file_types or ()))

    def pick_folder(self, title: str = "Select Folder") -> Optional[str]:
        return self.dialog_service.pick_folder(title)

    def pick_save_file(self, title: str = "Save File", default_filename: str = "") -> Optional[str]:
        return self.dialog_service.pick_save_file(title, default_filename)

    def alert(self, msg: str, *args, msg_type: str = "info") -> None:
        self.dialog_service.alert(msg, *args, msg_type=msg_type)


# --------------------------------------------------------------------------- #
# native pywebview window
# --------------------------------------------------------------------------- #
def launch(host: bool = False, no_window: bool = False, port: int = 0) -> None:
    if not os.path.isfile(base.dist_index):
        output.add_text(
            f"Error: Web UI build file not found at '{base.dist_index}'. The installation is incomplete.",
            msg_type="error",
        )
        return

    if not host and base.is_linux and os.environ.get("WAYLAND_DISPLAY"):
        # WebKitGTK is forced through XWayland/software rendering on Wayland,
        # which makes the mod grid and scrolling noticeably laggy. Prefer the
        # Chromium app window there when one is available.
        if _find_app_browser():
            host = True

    if host:
        _open_in_browser(no_window=no_window, port=port)
        return

    try:
        import webview
    except Exception as exc:
        output.add_text(f"Native WebView is unavailable ({exc}); opening in a browser window instead.", msg_type="warning")
        _open_in_browser(no_window=no_window, port=port)
        return

    if base.is_win:
        os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--disable-gpu")
    debug_mode = bool(config.get("debug_env"))
    with utils.try_pass():
        webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
        webview.settings["ALLOW_FILE_URLS"] = True

    url = Path(base.dist_index).as_uri()
    states = utils.read_states()
    window_size = states.get("window_size", {}) if isinstance(states, dict) else {}
    initial_width = window_size.get("width", 1080)
    initial_height = window_size.get("height", 720)
    if not isinstance(initial_width, int) or initial_width < 700:
        initial_width = 1080
    if not isinstance(initial_height, int) or initial_height < 500:
        initial_height = 720

    api = Api()
    active_theme = config.get("theme", "light")
    theme_css = api.get_theme_css(active_theme)
    bg_color = api.config_service.extract_bg_color(theme_css)
    window = webview.create_window(
        title=base.TITLE,
        url=url,
        js_api=api,
        width=initial_width,
        height=initial_height,
        min_size=(700, 500),
        resizable=True,
        background_color=bg_color,
    )

    def _save_window_size(*args: Any, **kwargs: Any) -> None:
        w, h = None, None
        if len(args) >= 2:
            w, h = args[0], args[1]
        if kwargs:
            w = kwargs.get("width", w)
            h = kwargs.get("height", h)
        if isinstance(w, (int, float)) and isinstance(h, (int, float)):
            w_int, h_int = int(w), int(h)
            if w_int >= 700 and h_int >= 500:
                utils.write_states("window_size", {"width": w_int, "height": h_int})

    with utils.try_pass():
        window.events.resized += _save_window_size

    api.set_window(window)
    try:
        icon = base.favicon_file if os.path.exists(base.favicon_file) else None
        webview.start(debug=debug_mode, icon=icon)
    except Exception as e:
        api.close()
        output.add_text(f"WebView initialization failed, opening in browser: {e}", msg_type="warning")
        _open_in_browser(no_window=no_window, port=port)
        return
    api.close()


# --------------------------------------------------------------------------- #
# local HTTP host / browser app window
# --------------------------------------------------------------------------- #
def _find_app_browser() -> Optional[str]:
    candidates: List[str] = []
    if base.is_win:
        local = os.environ.get("LOCALAPPDATA", "")
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        for base_dir in (pf, pf86, local):
            candidates += [
                os.path.join(base_dir, "Chromium", "Application", "chrome.exe"),
                os.path.join(base_dir, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
                os.path.join(base_dir, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(base_dir, "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(base_dir, "Vivaldi", "Application", "vivaldi.exe"),
            ]
    elif base.is_mac:
        candidates = [
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
        ]
    elif base.is_linux:
        for name in (
            "chromium",
            "chromium-browser",
            "google-chrome",
            "google-chrome-stable",
            "brave-browser",
            "brave",
            "microsoft-edge-stable",
            "microsoft-edge",
            "vivaldi-stable",
            "vivaldi",
            "helium",
            "helium-browser",
            "opera",
        ):
            path = shutil.which(name)
            if path:
                candidates.append(path)
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def _resolve_browser_exe() -> Optional[str]:
    browser = config.get("browser_exec")
    if isinstance(browser, str) and browser.strip():
        exe = os.path.expanduser(browser.strip())
        for candidate in (exe, shutil.which(exe)):
            if candidate and os.path.isfile(candidate):
                return candidate
        output.add_text(f"Browser not found at '{browser}', trying auto-detection...", msg_type="warning")
    return _find_app_browser()


def _launch_app_window(url: str):
    exe = _resolve_browser_exe()
    if not exe:
        return None
    profile_dir = tempfile.mkdtemp(prefix="d2ml-browser-")
    try:
        process = subprocess.Popen(
            [
                exe,
                f"--app={url}",
                f"--user-data-dir={profile_dir}",
                "--window-size=1180,760",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-features=Translate",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        shutil.rmtree(profile_dir, ignore_errors=True)
        return None
    return process, profile_dir


def _host_file_urls(value: Any) -> Any:
    if isinstance(value, str) and value.startswith("file://"):
        try:
            path = unquote(urlparse(value).path)
            for root, prefix in ((base.themes_dir, "/themes/"), (base.plugins_dir, "/plugins/")):
                relative = os.path.relpath(path, root)
                if not relative.startswith(".."):
                    return prefix + relative.replace(os.sep, "/")
        except ValueError:
            pass
    if isinstance(value, list):
        return [_host_file_urls(item) for item in value]
    if isinstance(value, dict):
        return {key: _host_file_urls(item) for key, item in value.items()}
    return value


def _make_handler(api: Api, token: str):
    class LocalHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=base.web_dir, **kwargs)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send(self, status: int, content_type: str, payload: bytes, extra_headers: dict | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            for key, value in (extra_headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/favicon.ico":
                favicon = base.favicon_file if os.path.exists(base.favicon_file) else base.favicon_png
                try:
                    with open(favicon, "rb") as f:
                        payload = f.read()
                    ctype = "image/x-icon" if favicon.endswith(".ico") else "image/png"
                    self._send(200, ctype, payload)
                except OSError:
                    self.send_error(404)
                return
            if parsed.path in ("/", "/index.html"):
                index_path = os.path.join(base.web_dir, "index.html")
                try:
                    with open(index_path, encoding="utf-8") as f:
                        html = f.read()
                except OSError:
                    self.send_error(404)
                    return
                injection = f'<script>window.__D2ML_TOKEN__ = {json.dumps(token)};</script>'
                html = html.replace("</head>", injection + "\n</head>", 1)
                self._send(200, "text/html; charset=utf-8", html.encode("utf-8"))
                return
            if parsed.path.startswith("/themes/"):
                self.directory = base.themes_dir
                self.path = "/" + unquote(parsed.path[len("/themes/") :])
            elif parsed.path.startswith("/plugins/"):
                self.directory = base.plugins_dir
                self.path = "/" + unquote(parsed.path[len("/plugins/") :])
            super().do_GET()

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/api":
                self.send_error(404)
                return
            if self.headers.get("X-D2ML-Token", "") != token:
                self._send(403, "application/json", json.dumps({"error": "Forbidden"}).encode("utf-8"))
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 20 * 1024 * 1024:
                    raise ValueError("Request too large")
                request = json.loads(self.rfile.read(length) or b"{}")
                method_name = request.get("method", "")
                if not isinstance(method_name, str) or method_name.startswith("_") or not hasattr(api, method_name):
                    raise ValueError("Invalid API method")
                method = getattr(api, method_name)
                if not callable(method):
                    raise ValueError("Invalid API method")
                args = request.get("args", []) or []
                kwargs = request.get("kwargs", {}) or {}
                result = _host_file_urls(method(*args, **kwargs))
                payload = json.dumps({"result": result}).encode("utf-8")
                self._send(200, "application/json", payload)
            except Exception as error:
                payload = json.dumps({"error": str(error)}).encode("utf-8")
                self._send(500, "application/json", payload)

    return LocalHandler


def _start_local_server(directory: str, api: Api, port: int = 0, token: str | None = None):
    token = token or secrets.token_urlsafe(24)
    handler = _make_handler(api, token)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    serve_thread = threading.Thread(target=server.serve_forever, daemon=True, name="d2ml-http-server")
    server._serve_thread = serve_thread
    server._token = token
    serve_thread.start()
    return server


def _stop_local_server(server) -> None:
    try:
        server.shutdown()
        server.server_close()
    except Exception:
        pass
    serve_thread = getattr(server, "_serve_thread", None)
    if serve_thread is not None and serve_thread is not threading.current_thread():
        serve_thread.join(timeout=5)


def _open_in_browser(no_window: bool = False, port: int = 0) -> None:
    stop_event = threading.Event()
    api = Api()
    try:
        server = _start_local_server(base.web_dir, api, port=port)
    except OSError as exc:
        output.add_text(f"Could not start the local UI server: {exc}", msg_type="error")
        return
    api.set_host_shutdown(lambda: _request_host_shutdown(stop_event, server))
    url = f"http://127.0.0.1:{server.server_port}/index.html"
    print(f"UI available at: {url}", flush=True)

    app_window = None
    profile_dir = None
    if not no_window:
        launch_result = _launch_app_window(url)
        if launch_result:
            app_window, profile_dir = launch_result
        else:
            try:
                if not webbrowser.open(url):
                    output.add_text(f"Open {url} in your browser.", msg_type="warning")
            except Exception:
                output.add_text(f"Open {url} in your browser.", msg_type="warning")
    try:
        if app_window is not None:
            while app_window.poll() is None and not stop_event.is_set():
                stop_event.wait(0.5)
        else:
            while not stop_event.is_set():
                stop_event.wait(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        if app_window is not None and app_window.poll() is None:
            app_window.terminate()
            try:
                app_window.wait(timeout=5)
            except subprocess.TimeoutExpired:
                app_window.kill()
        if profile_dir:
            shutil.rmtree(profile_dir, ignore_errors=True)
        _stop_local_server(server)
        api.close()


def _request_host_shutdown(stop_event: threading.Event, server: ThreadingHTTPServer) -> None:
    stop_event.set()
    threading.Thread(target=_stop_local_server, args=(server,), daemon=True).start()


def is_webview2_installed() -> bool:
    """Kept for API compatibility; only relevant on Windows."""
    return True
