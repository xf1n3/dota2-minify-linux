"""Output interface shared by the CLI, the web UI and mod scripts."""

RED = "\033[38;2;255;0;0m"
YELLOW = "\033[38;2;255;255;0m"
GREEN = "\033[38;2;0;255;0m"
RESET = "\033[0m"

_listeners = []
_download_listeners = []


def register_listener(callback):
    if callback not in _listeners:
        _listeners.append(callback)


def unregister_listener(callback):
    if callback in _listeners:
        _listeners.remove(callback)


def register_download_listener(callback):
    if callback not in _download_listeners:
        _download_listeners.append(callback)


def unregister_download_listener(callback):
    if callback in _download_listeners:
        _download_listeners.remove(callback)


def emit_download_progress(
    task_id: str, name: str, downloaded_bytes: int, total_bytes: int, status: str, error: str | None = None
):
    data = {
        "id": task_id,
        "name": name,
        "downloaded_bytes": downloaded_bytes,
        "total_bytes": total_bytes,
        "status": status,
        "error": error,
    }
    for listener in list(_download_listeners):
        try:
            listener(data)
        except Exception:
            pass


def format_text(text_or_id, *args) -> str:
    from core import localization

    text = text_or_id
    if isinstance(text_or_id, str) and text_or_id.startswith("&"):
        text = localization.localization_dict.get(text_or_id.replace("&", "", 1), text_or_id)
    if args:
        try:
            text = text.format(*args)
        except (IndexError, KeyError, ValueError):
            pass
    return text


def add_text(text_or_id, *args, msg_type: str | None = None, indent: bool = False, **kwargs):
    text = format_text(text_or_id, *args)

    if indent:
        indent_str = "   " if isinstance(indent, bool) else (" " * indent)
        text = "\n".join(f"{indent_str}{line}" if line else "" for line in text.split("\n"))

    prefix = ""
    if msg_type == "error":
        prefix = RED
    elif msg_type == "warning":
        prefix = YELLOW
    elif msg_type == "success":
        prefix = GREEN

    try:
        print(f"{prefix}{text}{RESET}", flush=True)
    except UnicodeEncodeError:
        print(f"{prefix}{text.encode('ascii', 'replace').decode('ascii')}{RESET}", flush=True)

    for listener in list(_listeners):
        try:
            listener(text, msg_type)
        except Exception:
            pass

    return None


def add_separator():
    print("-" * 50, flush=True)
    for listener in list(_listeners):
        try:
            listener("", "separator")
        except Exception:
            pass


def clean():
    for listener in list(_listeners):
        try:
            listener("", "clear")
        except Exception:
            pass
