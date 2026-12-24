"""System tray integration using Linux Mint's native XApp.StatusIcon (fallback Gtk.StatusIcon)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

try:
    gi.require_version("XApp", "1.0")
    from gi.repository import XApp

    HAS_XAPP = True
except Exception:
    XApp = None  # type: ignore
    HAS_XAPP = False

from .config import Config


class TrayIcon:
    def __init__(
        self,
        config: Config,
        icon_path: Path,
        on_toggle: Callable[[], None],
        on_settings: Callable[[], None],
        on_toggle_pause: Callable[[], None],
        on_clear_unpinned: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self.config = config
        self.icon_path = icon_path
        self.on_toggle = on_toggle
        self.on_settings = on_settings
        self.on_toggle_pause = on_toggle_pause
        self.on_clear_unpinned = on_clear_unpinned
        self.on_quit = on_quit

        self._menu = self._build_menu()
        self._xapp_icon = None
        self._gtk_icon = None
        self._create_icon()

    def _build_menu(self) -> Gtk.Menu:
        menu = Gtk.Menu()

        open_item = Gtk.MenuItem(label="Open Clipboard History (Win+V)")
        open_item.connect("activate", lambda *_: self.on_toggle())
        menu.append(open_item)

        menu.append(Gtk.SeparatorMenuItem())

        self.pause_item = Gtk.CheckMenuItem(label="Pause recording")
        self.pause_item.set_active(bool(self.config.get("paused", False)))
        self.pause_item.connect("toggled", self._on_pause_toggled)
        menu.append(self.pause_item)

        clear_item = Gtk.MenuItem(label="Clear unpinned history")
        clear_item.connect("activate", lambda *_: self.on_clear_unpinned())
        menu.append(clear_item)

        menu.append(Gtk.SeparatorMenuItem())

        settings_item = Gtk.MenuItem(label="Settings…")
        settings_item.connect("activate", lambda *_: self.on_settings())
        menu.append(settings_item)

        quit_item = Gtk.MenuItem(label="Quit")
        quit_item.connect("activate", lambda *_: self.on_quit())
        menu.append(quit_item)

        menu.show_all()
        return menu

    def _on_pause_toggled(self, item: Gtk.CheckMenuItem) -> None:
        want_paused = item.get_active()
        if bool(self.config.get("paused", False)) != want_paused:
            self.on_toggle_pause()

    def _create_icon(self) -> None:
        icon_name = str(self.icon_path) if self.icon_path.exists() else "edit-paste-symbolic"
        if HAS_XAPP:
            try:
                icon = XApp.StatusIcon()
                icon.set_name("clipit-win")
                icon.set_icon_name(icon_name)
                icon.set_tooltip_text("ClipIT Win — Press Win+V for clipboard history")
                icon.set_secondary_menu(self._menu)
                icon.connect("activate", self._on_xapp_activate)
                icon.set_visible(bool(self.config.get("show_tray", True)))
                self._xapp_icon = icon
                return
            except Exception:
                self._xapp_icon = None

        # Fallback: Gtk.StatusIcon
        icon = Gtk.StatusIcon()
        if self.icon_path.exists():
            icon.set_from_file(str(self.icon_path))
        else:
            icon.set_from_icon_name("edit-paste-symbolic")
        icon.set_tooltip_text("ClipIT Win — Press Win+V for clipboard history")
        icon.connect("activate", lambda *_: self.on_toggle())
        icon.connect("popup-menu", self._on_gtk_popup)
        icon.set_visible(bool(self.config.get("show_tray", True)))
        self._gtk_icon = icon

    def _on_xapp_activate(self, _icon: object, button: int, _time: int) -> None:
        if button == 1:
            self.on_toggle()

    def _on_gtk_popup(self, _icon: Gtk.StatusIcon, button: int, time: int) -> None:
        self._menu.popup(
            None, None, Gtk.StatusIcon.position_menu, _icon, button, time
        )

    def sync_state(self) -> None:
        paused = bool(self.config.get("paused", False))
        if self.pause_item.get_active() != paused:
            self.pause_item.set_active(paused)
        tooltip = (
            "ClipIT Win (Paused) — Press Win+V for history"
            if paused
            else "ClipIT Win — Press Win+V for clipboard history"
        )
        visible = bool(self.config.get("show_tray", True))
        if self._xapp_icon is not None:
            self._xapp_icon.set_tooltip_text(tooltip)
            self._xapp_icon.set_visible(visible)
        elif self._gtk_icon is not None:
            self._gtk_icon.set_tooltip_text(tooltip)
            self._gtk_icon.set_visible(visible)
