"""Small SDK for plugin backend APIs: a dict of action handlers with a decorator."""

import inspect
from typing import Any, Callable, Dict, Optional


class PluginRouter:
    """Register functions as plugin API actions and dispatch them by name.

    Usage::

        router = PluginRouter()

        @router.route("play_sound")
        def play_sound(params):
            return {"status": "playing"}

        def handle_api(action, params=None):
            return router.dispatch(action, params)
    """

    def __init__(self) -> None:
        self._routes: Dict[str, Callable] = {}

    def route(self, action_name: Optional[Any] = None) -> Callable:
        if callable(action_name):
            func = action_name
            self._routes[func.__name__] = func
            return func

        def decorator(func: Callable) -> Callable:
            name = action_name if action_name is not None else func.__name__
            self._routes[name] = func
            return func

        return decorator

    def dispatch(self, action: str, params: Optional[Dict[str, Any]] = None) -> Any:
        handler = self._routes.get(action)
        if not handler:
            return {"error": f"Unknown action '{action}'"}
        params = params or {}
        sig = inspect.signature(handler)
        if len(sig.parameters) == 0:
            return handler()
        return handler(params)

    def get_registered_actions(self) -> list:
        return list(self._routes.keys())
