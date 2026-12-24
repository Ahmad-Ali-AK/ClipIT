"""Lightweight JSON configuration management for ClipIT Win."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "clipit-win"
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "clipit-win"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULTS: dict[str, Any] = {
    "hotkey": "<Super>v",
    "max_items": 50,
    "max_text_bytes": 1_048_576,  # 1 MB
    "save_images": True,
    "auto_paste": True,
    "terminal_shift_paste": True,
    "theme": "dark",  # "dark", "light", or "auto"
    "open_at_cursor": True,
    "ignore_whitespace_only": True,
    "ignore_password_hints": True,
    "pinned_on_top": True,
    "paused": False,
    "show_tray": True,
}


class Config:
    def __init__(self, path: Path = CONFIG_FILE) -> None:
        self.path = path
        self.data: dict[str, Any] = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                for key, default in DEFAULTS.items():
                    if key in loaded and isinstance(loaded[key], type(default)):
                        self.data[key] = loaded[key]
        except Exception:
            # Keep defaults if config is corrupted
            pass

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any, save_now: bool = True) -> None:
        self.data[key] = value
        if save_now:
            self.save()
