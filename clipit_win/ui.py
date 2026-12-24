"""Windows 10 Fluent-inspired frameless clipboard history popup (GTK3)."""

from __future__ import annotations

from typing import Callable, Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

from .config import Config
from .storage import HistoryItem, HistoryStore, format_time_ago

POPUP_WIDTH = 360
POPUP_HEIGHT = 460

DARK_CSS = """
window#clipit-popup {
    background-color: #202020;
    border: 1px solid #3c3c3c;
    border-radius: 8px;
}
#clipit-header {
    padding: 12px 14px 8px 14px;
    background-color: #202020;
}
#clipit-title {
    color: #f3f3f3;
    font-size: 16px;
    font-weight: 700;
}
.clipit-header-btn {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #c8c8c8;
    padding: 4px 8px;
    font-size: 12px;
    min-height: 24px;
    min-width: 24px;
    box-shadow: none;
}
.clipit-header-btn:hover {
    background-color: #333333;
    color: #ffffff;
}
.clipit-clear-btn {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #60cdff;
    padding: 4px 8px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}
.clipit-clear-btn:hover {
    background-color: #2e3b44;
    color: #8adcff;
}
#clipit-search-box {
    padding: 0 12px 8px 12px;
}
#clipit-search {
    background-color: #2b2b2b;
    color: #f3f3f3;
    border: 1px solid #404040;
    border-bottom: 2px solid #0078d4;
    border-radius: 4px;
    padding: 5px 8px;
    font-size: 12.5px;
    caret-color: #f3f3f3;
    box-shadow: none;
}
#clipit-scroll {
    background-color: #202020;
}
#clipit-list {
    background-color: transparent;
    padding: 2px 10px 10px 10px;
}
row.clipit-row {
    background-color: #2b2b2b;
    border: 1px solid #353535;
    border-left: 3px solid transparent;
    border-radius: 6px;
    margin-bottom: 6px;
    padding: 0;
}
row.clipit-row:hover {
    background-color: #333333;
    border-color: #464646;
}
row.clipit-row:selected {
    background-color: #363636;
    border-color: #4f4f4f;
    border-left: 3px solid #0078d4;
}
row.clipit-row.pinned {
    border-left: 3px solid #60cdff;
}
row.clipit-row.pinned:selected {
    border-left: 3px solid #0078d4;
}
.clipit-card-inner {
    padding: 8px 8px 8px 10px;
}
.clipit-text {
    color: #eaeaea;
    font-size: 12.5px;
}
.clipit-meta {
    color: #9a9a9a;
    font-size: 10.5px;
}
.clipit-pin-badge {
    color: #60cdff;
    font-size: 10px;
    font-weight: 700;
}
.clipit-img-badge {
    background-color: #1f1f1f;
    color: #b8b8b8;
    border-radius: 3px;
    padding: 1px 5px;
    font-size: 10px;
}
.clipit-action-btn {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #a8a8a8;
    padding: 2px 4px;
    min-width: 22px;
    min-height: 22px;
    font-size: 12px;
    box-shadow: none;
}
.clipit-action-btn:hover {
    background-color: #474747;
    color: #ffffff;
}
.clipit-action-btn.danger:hover {
    background-color: #6e2b2b;
    color: #ff9c9c;
}
.clipit-action-btn.active-pin {
    color: #60cdff;
}
#clipit-empty {
    color: #9c9c9c;
    font-size: 13px;
    padding: 36px 24px;
}
#clipit-footer {
    padding: 6px 12px 8px 12px;
    border-top: 1px solid #2f2f2f;
    background-color: #1c1c1c;
}
#clipit-footer-hint {
    color: #888888;
    font-size: 10.5px;
}
#clipit-paused-banner {
    background-color: #4a3519;
    color: #ffd591;
    font-size: 11px;
    padding: 4px 12px;
    border-radius: 4px;
    margin: 0 12px 6px 12px;
}
"""

LIGHT_CSS = """
window#clipit-popup {
    background-color: #f3f3f3;
    border: 1px solid #d0d0d0;
    border-radius: 8px;
}
#clipit-header {
    padding: 12px 14px 8px 14px;
    background-color: #f3f3f3;
}
#clipit-title {
    color: #1a1a1a;
    font-size: 16px;
    font-weight: 700;
}
.clipit-header-btn {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #444444;
    padding: 4px 8px;
    font-size: 12px;
    min-height: 24px;
    min-width: 24px;
    box-shadow: none;
}
.clipit-header-btn:hover {
    background-color: #e2e2e2;
    color: #000000;
}
.clipit-clear-btn {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #0067c0;
    padding: 4px 8px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}
.clipit-clear-btn:hover {
    background-color: #dce9f5;
    color: #004e98;
}
#clipit-search-box {
    padding: 0 12px 8px 12px;
}
#clipit-search {
    background-color: #ffffff;
    color: #1a1a1a;
    border: 1px solid #cfcfcf;
    border-bottom: 2px solid #0078d4;
    border-radius: 4px;
    padding: 5px 8px;
    font-size: 12.5px;
    box-shadow: none;
}
#clipit-scroll {
    background-color: #f3f3f3;
}
#clipit-list {
    background-color: transparent;
    padding: 2px 10px 10px 10px;
}
row.clipit-row {
    background-color: #ffffff;
    border: 1px solid #e1e1e1;
    border-left: 3px solid transparent;
    border-radius: 6px;
    margin-bottom: 6px;
    padding: 0;
}
row.clipit-row:hover {
    background-color: #f9f9f9;
    border-color: #c8c8c8;
}
row.clipit-row:selected {
    background-color: #eef5fc;
    border-color: #a9cce8;
    border-left: 3px solid #0078d4;
}
row.clipit-row.pinned {
    border-left: 3px solid #0078d4;
}
.clipit-card-inner {
    padding: 8px 8px 8px 10px;
}
.clipit-text {
    color: #1a1a1a;
    font-size: 12.5px;
}
.clipit-meta {
    color: #6b6b6b;
    font-size: 10.5px;
}
.clipit-pin-badge {
    color: #0067c0;
    font-size: 10px;
    font-weight: 700;
}
.clipit-img-badge {
    background-color: #efefef;
    color: #555555;
    border-radius: 3px;
    padding: 1px 5px;
    font-size: 10px;
}
.clipit-action-btn {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #666666;
    padding: 2px 4px;
    min-width: 22px;
    min-height: 22px;
    font-size: 12px;
    box-shadow: none;
}
.clipit-action-btn:hover {
    background-color: #e4e4e4;
    color: #111111;
}
.clipit-action-btn.danger:hover {
    background-color: #fde7e9;
    color: #c42b1c;
}
.clipit-action-btn.active-pin {
    color: #0067c0;
}
#clipit-empty {
    color: #666666;
    font-size: 13px;
    padding: 36px 24px;
}
#clipit-footer {
    padding: 6px 12px 8px 12px;
    border-top: 1px solid #e0e0e0;
    background-color: #eaeaea;
}
#clipit-footer-hint {
    color: #5e5e5e;
    font-size: 10.5px;
}
#clipit-paused-banner {
    background-color: #fff4ce;
    color: #795000;
    font-size: 11px;
    padding: 4px 12px;
    border-radius: 4px;
    margin: 0 12px 6px 12px;
}
"""


def _resolve_theme(theme_pref: str) -> str:
    if theme_pref in ("dark", "light"):
        return theme_pref
    settings = Gtk.Settings.get_default()
    if settings is not None:
        if settings.get_property("gtk-application-prefer-dark-theme"):
            return "dark"
        theme_name = str(settings.get_property("gtk-theme-name") or "").lower()
        if "dark" in theme_name or "noir" in theme_name:
            return "dark"
    return "dark"


class ClipboardPopup(Gtk.Window):
    def __init__(
        self,
        config: Config,
        store: HistoryStore,
        on_select: Callable[[HistoryItem, bool], None],
        on_open_settings: Callable[[], None],
    ) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config = config
        self.store = store
        self.on_select = on_select
        self.on_open_settings = on_open_settings

        self._items_by_row: dict[Gtk.ListBoxRow, HistoryItem] = {}
        self._css_provider = Gtk.CssProvider()
        self._search_visible = False
        self._suppress_focus_out = False

        self.set_name("clipit-popup")
        self.set_title("Clipboard")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_accept_focus(True)
        self.set_focus_on_map(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_default_size(POPUP_WIDTH, POPUP_HEIGHT)
        self.set_size_request(POPUP_WIDTH, POPUP_HEIGHT)
        self.set_app_paintable(True)
        self.stick()

        screen = self.get_screen()
        if screen is not None:
            visual = screen.get_rgba_visual()
            if visual is not None and screen.is_composited():
                self.set_visual(visual)
            Gtk.StyleContext.add_provider_for_screen(
                screen, self._css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        self.apply_theme()
        self._build_ui()

        self.connect("key-press-event", self._on_key_press)
        self.connect("focus-out-event", self._on_focus_out)
        self.connect("delete-event", self._on_delete_event)

    def apply_theme(self) -> None:
        mode = _resolve_theme(str(self.config.get("theme", "dark")))
        css = DARK_CSS if mode == "dark" else LIGHT_CSS
        self._css_provider.load_from_data(css.encode("utf-8"))

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        header.set_name("clipit-header")

        title = Gtk.Label(label="Clipboard")
        title.set_name("clipit-title")
        title.set_xalign(0.0)
        header.pack_start(title, True, True, 0)

        self.search_toggle_btn = Gtk.Button(label="⌕")
        self.search_toggle_btn.set_tooltip_text("Search history (Ctrl+F)")
        self.search_toggle_btn.get_style_context().add_class("clipit-header-btn")
        self.search_toggle_btn.set_can_focus(False)
        self.search_toggle_btn.connect("clicked", lambda *_: self.toggle_search())
        header.pack_end(self.search_toggle_btn, False, False, 0)

        self.settings_btn = Gtk.Button(label="⚙")
        self.settings_btn.set_tooltip_text("Settings")
        self.settings_btn.get_style_context().add_class("clipit-header-btn")
        self.settings_btn.set_can_focus(False)
        self.settings_btn.connect("clicked", self._on_settings_clicked)
        header.pack_end(self.settings_btn, False, False, 0)

        self.clear_btn = Gtk.Button(label="Clear all")
        self.clear_btn.set_tooltip_text("Clear all unpinned items")
        self.clear_btn.get_style_context().add_class("clipit-clear-btn")
        self.clear_btn.set_can_focus(False)
        self.clear_btn.connect("clicked", self._on_clear_all)
        header.pack_end(self.clear_btn, False, False, 0)

        root.pack_start(header, False, False, 0)

        # Paused banner
        self.paused_banner = Gtk.Label(label="⏸ Clipboard recording is paused")
        self.paused_banner.set_name("clipit-paused-banner")
        self.paused_banner.set_no_show_all(True)
        root.pack_start(self.paused_banner, False, False, 0)

        # Search box (hidden until toggled or user types)
        self.search_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.search_box.set_name("clipit-search-box")
        self.search_box.set_no_show_all(True)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_name("clipit-search")
        self.search_entry.set_placeholder_text("Search clipboard history…")
        self.search_entry.connect("search-changed", self._on_search_changed)
        self.search_entry.connect("activate", self._on_search_activate)
        self.search_box.pack_start(self.search_entry, True, True, 0)
        root.pack_start(self.search_box, False, False, 0)

        # Scrollable list area
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_name("clipit-scroll")
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self.listbox = Gtk.ListBox()
        self.listbox.set_name("clipit-list")
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.set_activate_on_single_click(False)
        self.listbox.connect("row-activated", self._on_row_activated)
        self.listbox.connect("button-release-event", self._on_list_button_release)
        self.scroll.add(self.listbox)

        self.empty_label = Gtk.Label()
        self.empty_label.set_name("clipit-empty")
        self.empty_label.set_line_wrap(True)
        self.empty_label.set_justify(Gtk.Justification.CENTER)
        self.empty_label.set_no_show_all(True)

        stack_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        stack_box.pack_start(self.scroll, True, True, 0)
        stack_box.pack_start(self.empty_label, True, True, 0)
        root.pack_start(stack_box, True, True, 0)

        # Compact footer hint
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        footer.set_name("clipit-footer")
        hint = Gtk.Label(label="Enter: paste  •  Ctrl+Enter: copy  •  Alt+P: pin  •  Del: remove")
        hint.set_name("clipit-footer-hint")
        hint.set_xalign(0.0)
        footer.pack_start(hint, True, True, 0)
        self.count_label = Gtk.Label(label="")
        self.count_label.set_name("clipit-footer-hint")
        footer.pack_end(self.count_label, False, False, 0)
        root.pack_end(footer, False, False, 0)

    def _on_delete_event(self, *args: object) -> bool:
        self.hide()
        return True

    def _on_focus_out(self, *args: object) -> bool:
        if self._suppress_focus_out:
            return False
        # Delay slightly so clicking action buttons doesn't dismiss immediately
        GLib.timeout_add(80, self._check_hide_after_focus_out)
        return False

    def _check_hide_after_focus_out(self) -> bool:
        if not self.get_visible():
            return False
        if not self.is_active() and not self._suppress_focus_out:
            self.hide()
        return False

    def _on_settings_clicked(self, *args: object) -> None:
        self._suppress_focus_out = True
        self.hide()
        self._suppress_focus_out = False
        self.on_open_settings()

    def _on_clear_all(self, *args: object) -> None:
        self.store.clear_unpinned()
        self.refresh_list()

    def toggle_search(self, show: Optional[bool] = None) -> None:
        target = (not self._search_visible) if show is None else show
        self._search_visible = target
        if target:
            self.search_box.show_all()
            self.search_entry.grab_focus()
        else:
            self.search_entry.set_text("")
            self.search_box.hide()
            self.listbox.grab_focus()

    def _on_search_changed(self, *args: object) -> None:
        self.refresh_list()

    def _on_search_activate(self, *args: object) -> None:
        row = self.listbox.get_selected_row()
        if row is not None:
            self._activate_row(row, paste=True)

    def _on_row_activated(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        self._activate_row(row, paste=True)

    def _on_list_button_release(
        self, _widget: Gtk.Widget, event: Gdk.EventButton
    ) -> bool:
        if event.button != 1:
            return False
        row = self.listbox.get_row_at_y(int(event.y))
        if row is None:
            return False
        # Ignore clicks on child action buttons (they handle themselves)
        ctrl_held = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        self.listbox.select_row(row)
        self._activate_row(row, paste=not ctrl_held)
        return True

    def _activate_row(self, row: Gtk.ListBoxRow, paste: bool = True) -> None:
        item = self._items_by_row.get(row)
        if item is None:
            return
        self.hide()
        self.on_select(item, paste)

    def _on_key_press(self, _widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
        keyval = event.keyval
        state = event.state
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(state & Gdk.ModifierType.MOD1_MASK)

        if keyval == Gdk.KEY_Escape:
            if self._search_visible and self.search_entry.get_text():
                self.search_entry.set_text("")
                return True
            self.hide()
            return True

        if ctrl and keyval in (Gdk.KEY_f, Gdk.KEY_F):
            self.toggle_search(True)
            return True

        if keyval == Gdk.KEY_Down:
            self._move_selection(1)
            return True

        if keyval == Gdk.KEY_Up:
            self._move_selection(-1)
            return True

        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            row = self.listbox.get_selected_row()
            if row is not None:
                self._activate_row(row, paste=not ctrl)
            return True

        if keyval == Gdk.KEY_Delete and not self.search_entry.has_focus():
            row = self.listbox.get_selected_row()
            if row is not None and row in self._items_by_row:
                item = self._items_by_row[row]
                self.store.delete_item(item.id)
                self.refresh_list()
            return True

        if alt and keyval in (Gdk.KEY_p, Gdk.KEY_P):
            row = self.listbox.get_selected_row()
            if row is not None and row in self._items_by_row:
                item = self._items_by_row[row]
                self.store.toggle_pin(item.id)
                self.refresh_list()
            return True

        # Start searching automatically when typing printable characters
        if (
            not ctrl
            and not alt
            and not self.search_entry.has_focus()
        ):
            char = Gdk.keyval_to_unicode(keyval)
            if char >= 32 and char != 127:
                self.toggle_search(True)
                self.search_entry.set_text(self.search_entry.get_text() + chr(char))
                self.search_entry.set_position(-1)
                return True

        return False

    def _move_selection(self, delta: int) -> None:
        children = self.listbox.get_children()
        if not children:
            return
        current = self.listbox.get_selected_row()
        if current is None:
            idx = 0
        else:
            try:
                idx = children.index(current) + delta
            except ValueError:
                idx = 0
        idx = max(0, min(len(children) - 1, idx))
        target = children[idx]
        self.listbox.select_row(target)
        # Ensure selected row scrolls into view
        alloc = target.get_allocation()
        vadj = self.scroll.get_vadjustment()
        if vadj is not None:
            top = alloc.y
            bottom = alloc.y + alloc.height
            cur = vadj.get_value()
            page = vadj.get_page_size()
            if top < cur:
                vadj.set_value(max(0, top - 6))
            elif bottom > cur + page:
                vadj.set_value(bottom - page + 8)

    def _build_row(self, item: HistoryItem) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        ctx = row.get_style_context()
        ctx.add_class("clipit-row")
        if item.pinned:
            ctx.add_class("pinned")

        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        outer.get_style_context().add_class("clipit-card-inner")

        # Content column
        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        content_box.set_hexpand(True)

        if item.kind == "image" and item.thumb_path:
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    item.thumb_path, 250, 96, True
                )
                img = Gtk.Image.new_from_pixbuf(pixbuf)
                img.set_halign(Gtk.Align.START)
                content_box.pack_start(img, False, False, 0)
            except Exception:
                lbl = Gtk.Label(label=item.preview)
                lbl.set_xalign(0.0)
                lbl.get_style_context().add_class("clipit-text")
                content_box.pack_start(lbl, False, False, 0)
            badge = Gtk.Label(label=f"{item.width}×{item.height} px")
            badge.get_style_context().add_class("clipit-img-badge")
            badge.set_halign(Gtk.Align.START)
            content_box.pack_start(badge, False, False, 0)
        else:
            lbl = Gtk.Label(label=item.preview)
            lbl.set_xalign(0.0)
            lbl.set_yalign(0.0)
            lbl.set_line_wrap(True)
            lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            lbl.set_lines(3)
            lbl.set_max_width_chars(38)
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            lbl.get_style_context().add_class("clipit-text")
            content_box.pack_start(lbl, False, False, 0)

        # Metadata row
        meta_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        if item.pinned:
            pin_badge = Gtk.Label(label="PINNED")
            pin_badge.get_style_context().add_class("clipit-pin-badge")
            meta_row.pack_start(pin_badge, False, False, 0)

        time_str = format_time_ago(item.created_at)
        if item.kind == "text":
            extra = f"{len(item.content)} chars"
        else:
            kb = max(1, item.byte_size // 1024)
            extra = f"{kb} KB"
        meta = Gtk.Label(label=f"{time_str} · {extra}")
        meta.set_xalign(0.0)
        meta.get_style_context().add_class("clipit-meta")
        meta_row.pack_start(meta, False, False, 0)
        content_box.pack_start(meta_row, False, False, 0)

        outer.pack_start(content_box, True, True, 0)

        # Action buttons column (Pin & Delete)
        actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        actions.set_valign(Gtk.Align.START)

        pin_btn = Gtk.Button(label="📌" if item.pinned else "📍")
        pin_btn.set_tooltip_text("Unpin item" if item.pinned else "Pin item")
        pin_btn.set_can_focus(False)
        pin_btn.get_style_context().add_class("clipit-action-btn")
        if item.pinned:
            pin_btn.get_style_context().add_class("active-pin")
        pin_btn.connect("clicked", self._make_pin_handler(item.id))
        pin_btn.connect("button-release-event", lambda *_: True)
        actions.pack_start(pin_btn, False, False, 0)

        del_btn = Gtk.Button(label="✕")
        del_btn.set_tooltip_text("Delete item")
        del_btn.set_can_focus(False)
        del_btn.get_style_context().add_class("clipit-action-btn")
        del_btn.get_style_context().add_class("danger")
        del_btn.connect("clicked", self._make_delete_handler(item.id))
        del_btn.connect("button-release-event", lambda *_: True)
        actions.pack_start(del_btn, False, False, 0)

        outer.pack_end(actions, False, False, 0)
        row.add(outer)
        return row

    def _make_pin_handler(self, item_id: int) -> Callable[..., None]:
        def _handler(*_args: object) -> None:
            self.store.toggle_pin(item_id)
            self.refresh_list()

        return _handler

    def _make_delete_handler(self, item_id: int) -> Callable[..., None]:
        def _handler(*_args: object) -> None:
            self.store.delete_item(item_id)
            self.refresh_list()

        return _handler

    def refresh_list(self) -> None:
        # Clear existing rows
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        self._items_by_row.clear()

        if self.config.get("paused", False):
            self.paused_banner.show()
        else:
            self.paused_banner.hide()

        query = self.search_entry.get_text() if self._search_visible else ""
        items = self.store.list_items(
            query=query,
            pinned_on_top=bool(self.config.get("pinned_on_top", True)),
            limit=int(self.config.get("max_items", 50)) + 100,
        )

        total, pinned = self.store.stats()
        self.count_label.set_text(
            f"{total} item{'s' if total != 1 else ''}"
            + (f" ({pinned} pinned)" if pinned else "")
        )

        if not items:
            if query.strip():
                self.empty_label.set_text(f"No matches for “{query.strip()}”")
            else:
                self.empty_label.set_text(
                    "Your clipboard history is empty.\nCopy text or images to see them here."
                )
            self.scroll.hide()
            self.empty_label.show()
            return

        self.empty_label.hide()
        self.scroll.show()

        for item in items:
            row = self._build_row(item)
            self._items_by_row[row] = item
            self.listbox.add(row)

        self.listbox.show_all()
        first = self.listbox.get_row_at_index(0)
        if first is not None:
            self.listbox.select_row(first)

    def _position_near_cursor(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            self.set_position(Gtk.WindowPosition.CENTER)
            return
        seat = display.get_default_seat()
        if seat is None:
            self.set_position(Gtk.WindowPosition.CENTER)
            return
        pointer = seat.get_pointer()
        if pointer is None:
            self.set_position(Gtk.WindowPosition.CENTER)
            return

        _screen, px, py = pointer.get_position()
        monitor = display.get_monitor_at_point(px, py)
        if monitor is None:
            monitor = display.get_primary_monitor()
        if monitor is None:
            self.move(px, py)
            return

        work = monitor.get_workarea()
        if not self.config.get("open_at_cursor", True):
            # Center on active monitor
            x = work.x + (work.width - POPUP_WIDTH) // 2
            y = work.y + (work.height - POPUP_HEIGHT) // 2
            self.move(x, y)
            return

        margin = 12
        x = px + 8
        y = py + 8
        if x + POPUP_WIDTH > work.x + work.width - margin:
            x = work.x + work.width - POPUP_WIDTH - margin
        if y + POPUP_HEIGHT > work.y + work.height - margin:
            y = work.y + work.height - POPUP_HEIGHT - margin
        if x < work.x + margin:
            x = work.x + margin
        if y < work.y + margin:
            y = work.y + margin
        self.move(int(x), int(y))

    def popup_show(self) -> None:
        self.apply_theme()
        self.toggle_search(False)
        self.refresh_list()
        self._position_near_cursor()
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.show_all()
        # Respect no_show_all banners/search
        if not self.config.get("paused", False):
            self.paused_banner.hide()
        if not self._search_visible:
            self.search_box.hide()
        if self._items_by_row:
            self.empty_label.hide()
        else:
            self.scroll.hide()
        # Force immediate raise & focus with a fresh X11 timestamp so Cinnamon
        # never demotes the popup to a blinking taskbar button.
        gdk_win = self.get_window()
        if gdk_win is not None:
            try:
                gdk_win.set_skip_taskbar_hint(True)
                gdk_win.set_skip_pager_hint(True)
                gdk_win.raise_()
                gdk_win.focus(Gdk.CURRENT_TIME)
            except Exception:
                pass
        self.present_with_time(Gdk.CURRENT_TIME)
        self.grab_focus()
        if self._items_by_row:
            self.listbox.grab_focus()
