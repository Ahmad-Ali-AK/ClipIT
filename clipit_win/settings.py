"""Compact Settings dialog for ClipIT Win."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from . import APP_NAME, AUTHOR, DEDICATION, GITHUB_URL, VERSION
from .config import Config
from .hotkey import register_cinnamon_keybinding

AUTOSTART_PATH = Path.home() / ".config" / "autostart" / "clipit-win.desktop"


def is_autostart_enabled() -> bool:
    return AUTOSTART_PATH.exists()


def set_autostart_enabled(enabled: bool, exec_cmd: str) -> None:
    if enabled:
        AUTOSTART_PATH.parent.mkdir(parents=True, exist_ok=True)
        content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP_NAME}\n"
            "Comment=Lightweight Windows 10 style clipboard manager\n"
            f"Exec={exec_cmd}\n"
            "Icon=clipit-win\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
        AUTOSTART_PATH.write_text(content, encoding="utf-8")
    else:
        try:
            if AUTOSTART_PATH.exists():
                AUTOSTART_PATH.unlink()
        except OSError:
            pass


class SettingsDialog(Gtk.Dialog):
    def __init__(
        self,
        config: Config,
        exec_cmd: str,
        on_saved: Callable[[], None],
        initial_tab: int = 0,
    ) -> None:
        super().__init__(
            title=f"{APP_NAME} Settings",
            flags=Gtk.DialogFlags.DESTROY_WITH_PARENT,
        )
        self.config = config
        self.exec_cmd = exec_cmd
        self.on_saved = on_saved
        self.set_default_size(420, -1)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)

        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        save_btn = self.add_button("Save", Gtk.ResponseType.OK)
        save_btn.get_style_context().add_class("suggested-action")

        area = self.get_content_area()
        area.set_spacing(8)
        area.set_border_width(10)

        notebook = Gtk.Notebook()
        area.add(notebook)

        # --- General tab ---
        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        grid.set_border_width(12)
        notebook.append_page(grid, Gtk.Label(label="General"))

        row = 0

        # Hotkey
        lbl = Gtk.Label(label="Open history shortcut:")
        lbl.set_xalign(0.0)
        self.hotkey_entry = Gtk.Entry()
        self.hotkey_entry.set_text(str(self.config.get("hotkey", "<Super>v")))
        self.hotkey_entry.set_tooltip_text(
            "GTK accelerator format, e.g. <Super>v or <Control><Alt>v"
        )
        grid.attach(lbl, 0, row, 1, 1)
        grid.attach(self.hotkey_entry, 1, row, 1, 1)
        row += 1

        # Theme
        lbl = Gtk.Label(label="Theme:")
        lbl.set_xalign(0.0)
        self.theme_combo = Gtk.ComboBoxText()
        self.theme_combo.append("dark", "Dark (Windows 10)")
        self.theme_combo.append("light", "Light (Windows 10)")
        self.theme_combo.append("auto", "Match system theme")
        self.theme_combo.set_active_id(str(self.config.get("theme", "dark")))
        grid.attach(lbl, 0, row, 1, 1)
        grid.attach(self.theme_combo, 1, row, 1, 1)
        row += 1

        # Max history items
        lbl = Gtk.Label(label="Max history items:")
        lbl.set_xalign(0.0)
        adj = Gtk.Adjustment(
            value=int(self.config.get("max_items", 50)),
            lower=10,
            upper=500,
            step_increment=10,
            page_increment=50,
        )
        self.max_spin = Gtk.SpinButton(adjustment=adj, climb_rate=1, digits=0)
        grid.attach(lbl, 0, row, 1, 1)
        grid.attach(self.max_spin, 1, row, 1, 1)
        row += 1

        # Checkboxes
        self.auto_paste_chk = Gtk.CheckButton(label="Auto-paste when selecting an item")
        self.auto_paste_chk.set_active(bool(self.config.get("auto_paste", True)))
        grid.attach(self.auto_paste_chk, 0, row, 2, 1)
        row += 1

        self.term_paste_chk = Gtk.CheckButton(
            label="Use Ctrl+Shift+V inside terminal windows"
        )
        self.term_paste_chk.set_active(
            bool(self.config.get("terminal_shift_paste", True))
        )
        grid.attach(self.term_paste_chk, 0, row, 2, 1)
        row += 1

        self.images_chk = Gtk.CheckButton(label="Save copied images to history")
        self.images_chk.set_active(bool(self.config.get("save_images", True)))
        grid.attach(self.images_chk, 0, row, 2, 1)
        row += 1

        self.cursor_chk = Gtk.CheckButton(label="Open popup near mouse cursor")
        self.cursor_chk.set_active(bool(self.config.get("open_at_cursor", True)))
        grid.attach(self.cursor_chk, 0, row, 2, 1)
        row += 1

        self.tray_chk = Gtk.CheckButton(label="Show tray icon")
        self.tray_chk.set_active(bool(self.config.get("show_tray", True)))
        grid.attach(self.tray_chk, 0, row, 2, 1)
        row += 1

        self.autostart_chk = Gtk.CheckButton(label="Start automatically at login")
        self.autostart_chk.set_active(is_autostart_enabled())
        grid.attach(self.autostart_chk, 0, row, 2, 1)
        row += 1

        # Cinnamon keybinding helper button
        cinn_btn = Gtk.Button(label="Bind shortcut in Cinnamon Keyboard Settings")
        cinn_btn.set_tooltip_text(
            "Registers a Cinnamon custom keybinding calling clipit-win --toggle (recommended if Win+V conflicts)"
        )
        cinn_btn.connect("clicked", self._on_bind_cinnamon)
        grid.attach(cinn_btn, 0, row, 2, 1)
        row += 1

        self.status_lbl = Gtk.Label(label=f"{APP_NAME} v{VERSION}")
        self.status_lbl.set_xalign(0.0)
        self.status_lbl.set_opacity(0.65)
        grid.attach(self.status_lbl, 0, row, 2, 1)

        # --- About tab ---
        about_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        about_box.set_border_width(20)
        about_box.set_halign(Gtk.Align.CENTER)
        about_box.set_valign(Gtk.Align.CENTER)

        title_lbl = Gtk.Label()
        title_lbl.set_markup(f"<span size='x-large' weight='bold'>{APP_NAME}</span>")
        about_box.pack_start(title_lbl, False, False, 0)

        ver_lbl = Gtk.Label(label=f"Version {VERSION}")
        ver_lbl.set_opacity(0.75)
        about_box.pack_start(ver_lbl, False, False, 0)

        desc_lbl = Gtk.Label(
            label="Lightweight Windows 10 style clipboard manager\nwith history for Linux Mint."
        )
        desc_lbl.set_justify(Gtk.Justification.CENTER)
        about_box.pack_start(desc_lbl, False, False, 4)

        author_lbl = Gtk.Label()
        author_lbl.set_markup(f"Created by <b>{AUTHOR}</b>")
        about_box.pack_start(author_lbl, False, False, 2)

        link_btn = Gtk.LinkButton.new_with_label(GITHUB_URL, GITHUB_URL)
        link_btn.set_halign(Gtk.Align.CENTER)
        about_box.pack_start(link_btn, False, False, 0)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        about_box.pack_start(sep, False, False, 6)

        ded_lbl = Gtk.Label()
        ded_lbl.set_markup(f"<b>{DEDICATION}</b>")
        ded_lbl.set_justify(Gtk.Justification.CENTER)
        about_box.pack_start(ded_lbl, False, False, 2)

        notebook.append_page(about_box, Gtk.Label(label="About"))

        self.connect("response", self._on_response)
        self.show_all()
        if initial_tab in (0, 1):
            notebook.set_current_page(initial_tab)

    def _on_bind_cinnamon(self, _btn: Gtk.Button) -> None:
        binding = self.hotkey_entry.get_text().strip() or "<Super>v"
        ok = register_cinnamon_keybinding(
            binding=binding,
            command=f"{self.exec_cmd} --toggle",
            name=f"{APP_NAME} Clipboard History",
        )
        if ok:
            self.status_lbl.set_text(f"Registered {binding} in Cinnamon keybindings.")
        else:
            self.status_lbl.set_text("Could not update Cinnamon keybindings.")

    def _on_response(self, _dialog: Gtk.Dialog, response_id: int) -> None:
        if response_id == Gtk.ResponseType.OK:
            hotkey = self.hotkey_entry.get_text().strip() or "<Super>v"
            self.config.set("hotkey", hotkey, save_now=False)
            self.config.set(
                "theme", self.theme_combo.get_active_id() or "dark", save_now=False
            )
            self.config.set("max_items", int(self.max_spin.get_value()), save_now=False)
            self.config.set(
                "auto_paste", self.auto_paste_chk.get_active(), save_now=False
            )
            self.config.set(
                "terminal_shift_paste", self.term_paste_chk.get_active(), save_now=False
            )
            self.config.set("save_images", self.images_chk.get_active(), save_now=False)
            self.config.set(
                "open_at_cursor", self.cursor_chk.get_active(), save_now=False
            )
            self.config.set("show_tray", self.tray_chk.get_active(), save_now=False)
            self.config.save()
            set_autostart_enabled(self.autostart_chk.get_active(), self.exec_cmd)
            self.on_saved()
        self.destroy()
