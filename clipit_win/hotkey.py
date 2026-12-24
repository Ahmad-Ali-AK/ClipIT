"""Global hotkey binding via Keybinder3 + Cinnamon custom keybinding helper."""

from __future__ import annotations

import ast
import subprocess
from typing import Callable, Optional

try:
    import gi

    gi.require_version("Keybinder", "3.0")
    from gi.repository import Keybinder

    HAS_KEYBINDER = True
except Exception:
    Keybinder = None  # type: ignore
    HAS_KEYBINDER = False


class HotkeyManager:
    def __init__(self, on_trigger: Callable[[], None]) -> None:
        self.on_trigger = on_trigger
        self.current_binding: Optional[str] = None
        self.bound = False
        if HAS_KEYBINDER:
            try:
                Keybinder.init()
            except Exception:
                pass

    def _callback(self, keystring: str, user_data: object = None) -> None:
        self.on_trigger()

    def bind(self, keystring: str) -> bool:
        self.unbind()
        if not keystring:
            return False
        if not HAS_KEYBINDER:
            return False
        try:
            ok = bool(Keybinder.bind(keystring, self._callback, None))
            if ok:
                self.current_binding = keystring
                self.bound = True
            return ok
        except Exception:
            self.bound = False
            return False

    def unbind(self) -> None:
        if HAS_KEYBINDER and self.current_binding and self.bound:
            try:
                Keybinder.unbind(self.current_binding)
            except Exception:
                pass
        self.current_binding = None
        self.bound = False


def register_cinnamon_keybinding(
    binding: str = "<Super>v",
    command: str = "clipit-win --toggle",
    name: str = "ClipIT Win Clipboard History",
) -> bool:
    """Register a Cinnamon custom keybinding via gsettings (user-level, reversible)."""
    slot_id = "clipit-win"
    base_schema = "org.cinnamon.desktop.keybindings"
    slot_schema = f"org.cinnamon.desktop.keybindings.custom-keybinding:/org/cinnamon/desktop/keybindings/custom-keybindings/{slot_id}/"
    try:
        res = subprocess.run(
            ["gsettings", "get", base_schema, "custom-list"],
            capture_output=True,
            text=True,
            check=True,
        )
        raw = res.stdout.strip()
        if raw.startswith("@as "):
            raw = raw[4:].strip()
        items = list(ast.literal_eval(raw)) if raw else []
        if slot_id not in items:
            items.append(slot_id)
            subprocess.run(
                ["gsettings", "set", base_schema, "custom-list", str(items)],
                check=True,
            )

        subprocess.run(["gsettings", "set", slot_schema, "name", name], check=True)
        subprocess.run(["gsettings", "set", slot_schema, "command", command], check=True)
        subprocess.run(
            ["gsettings", "set", slot_schema, "binding", f"['{binding}']"],
            check=True,
        )
        return True
    except Exception:
        return False


def get_cinnamon_keybinding_command() -> Optional[str]:
    """Return the currently configured command for the clipit-win Cinnamon keybinding."""
    slot_id = "clipit-win"
    slot_schema = f"org.cinnamon.desktop.keybindings.custom-keybinding:/org/cinnamon/desktop/keybindings/custom-keybindings/{slot_id}/"
    try:
        res = subprocess.run(
            ["gsettings", "get", slot_schema, "command"],
            capture_output=True,
            text=True,
            check=True,
        )
        raw = res.stdout.strip()
        if len(raw) >= 2 and raw[0] in ("'", '"') and raw[-1] == raw[0]:
            return raw[1:-1]
        return raw or None
    except Exception:
        return None


def is_cinnamon_keybinding_registered() -> bool:
    """Return True if the clipit-win custom keybinding slot already exists in Cinnamon."""
    slot_id = "clipit-win"
    base_schema = "org.cinnamon.desktop.keybindings"
    try:
        res = subprocess.run(
            ["gsettings", "get", base_schema, "custom-list"],
            capture_output=True,
            text=True,
            check=True,
        )
        raw = res.stdout.strip()
        if raw.startswith("@as "):
            raw = raw[4:].strip()
        items = list(ast.literal_eval(raw)) if raw else []
        return slot_id in items
    except Exception:
        return False


def remove_cinnamon_keybinding() -> bool:
    """Remove the ClipIT Win custom keybinding from Cinnamon."""
    slot_id = "clipit-win"
    base_schema = "org.cinnamon.desktop.keybindings"
    try:
        res = subprocess.run(
            ["gsettings", "get", base_schema, "custom-list"],
            capture_output=True,
            text=True,
            check=True,
        )
        raw = res.stdout.strip()
        if raw.startswith("@as "):
            raw = raw[4:].strip()
        items = list(ast.literal_eval(raw)) if raw else []
        if slot_id in items:
            items = [x for x in items if x != slot_id]
            subprocess.run(
                ["gsettings", "set", base_schema, "custom-list", str(items)],
                check=True,
            )
        return True
    except Exception:
        return False
