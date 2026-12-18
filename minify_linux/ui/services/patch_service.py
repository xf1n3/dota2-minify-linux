"""Background patch/uninstall runner with log and download progress capture."""

import json
import threading
import time
from typing import Any, Dict, List

import patch
from core import base, output


class PatchService:
    def __init__(self) -> None:
        self._window: Any = None
        self._is_patching: bool = False
        self._logs: List[Dict[str, Any]] = []
        self._downloads: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

        output.register_listener(self._on_output_log)
        output.register_download_listener(self._on_download_progress)

    def close(self) -> None:
        output.unregister_listener(self._on_output_log)
        output.unregister_download_listener(self._on_download_progress)
        self._window = None

    def set_window(self, window: Any) -> None:
        self._window = window

    def _eval_js(self, script: str) -> None:
        if not self._window:
            return
        try:
            self._window.evaluate_js(script)
        except Exception:
            pass

    def _on_download_progress(self, data: Dict[str, Any]) -> None:
        with self._lock:
            self._downloads[data["id"]] = dict(data)
        self._eval_js(f"window.onDownloadProgress && window.onDownloadProgress({json.dumps(data)});")

    def get_downloads(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._downloads.values())

    def _on_output_log(self, text: str, msg_type: str | None) -> None:
        if msg_type == "clear":
            with self._lock:
                self._logs.clear()
            self._eval_js("window.onLogReceived && window.onLogReceived({text: '', type: 'clear'});")
            return
        log_entry = {"text": text, "type": msg_type or "info", "timestamp": time.strftime("%H:%M:%S")}
        with self._lock:
            self._logs.append(log_entry)
        self._eval_js(f"window.onLogReceived && window.onLogReceived({json.dumps(log_entry)});")

    def _push_status(self, status: bool) -> None:
        self._eval_js(f"window.onPatchStatusChange && window.onPatchStatusChange({'true' if status else 'false'});")

    def _run_task(self, task) -> None:
        try:
            task()
        except Exception as exc:  # keep the UI informed even on unexpected failures
            from core import log

            log.write_warning(f"Background task failed: {exc}")
        finally:
            self._is_patching = False
            self._push_status(False)

    def start_patch(self) -> Dict[str, Any]:
        if self._is_patching:
            return {"status": "already_running"}
        self._is_patching = True
        self._push_status(True)
        threading.Thread(target=self._run_task, args=(patch.patcher,), daemon=True).start()
        return {"status": "started"}

    def start_uninstall(self, remove_everything: bool = False) -> Dict[str, Any]:
        if self._is_patching:
            return {"status": "already_running"}
        self._is_patching = True
        self._push_status(True)
        task = patch.unins.wipe if remove_everything else patch.unins.uninstall
        threading.Thread(target=self._run_task, args=(task,), daemon=True).start()
        return {"status": "started"}

    def is_patching(self) -> bool:
        return self._is_patching

    def get_logs(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._logs)

    def clear_logs(self) -> bool:
        with self._lock:
            self._logs.clear()
        return True
