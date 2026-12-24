"""Main ClipIT Win application daemon and single-instance IPC."""

from __future__ import annotations

import hashlib
import os
import shutil
import signal
import socket
import sys
import threading
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from . import APP_ID, APP_NAME
from .config import Config
from .hotkey import (
    HotkeyManager,
    get_cinnamon_keybinding_command,
    is_cinnamon_keybinding_registered,
    register_cinnamon_keybinding,
)
from .settings import SettingsDialog
from .storage import HistoryItem, HistoryStore
from .tray import TrayIcon
from .ui import ClipboardPopup
from .x11_paste import X11Helper

PASSWORD_HINT_TARGETS = {
    "x-kde-passwordManagerHint",
    "application/x-nspasteboard-concealed-type",
}


def _socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime and Path(runtime).is_dir():
        return Path(runtime) / f"{APP_ID}.sock"
    return Path("/tmp") / f"{APP_ID}-{os.getuid()}.sock"


def send_ipc_command(cmd: str) -> bool:
    sock_path = _socket_path()
    if not sock_path.exists():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            s.connect(str(sock_path))
            s.sendall(cmd.encode("utf-8"))
        return True
    except OSError:
        return False


def _resolve_exec_cmd() -> str:
    which = shutil.which(APP_ID)
    if which:
        return which
    candidate = Path(__file__).resolve().parent.parent / APP_ID
    if candidate.exists():
        return str(candidate)
    return f"{sys.executable} -m clipit_win"


def _resolve_icon_path() -> Path:
    here = Path(__file__).resolve().parent.parent / "assets" / f"{APP_ID}.svg"
    if here.exists():
        return here
    system_icon = Path("/usr/share/icons/hicolor/scalable/apps") / f"{APP_ID}.svg"
    if system_icon.exists():
        return system_icon
    return Path.home() / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg"


class ClipItApp:
    def __init__(self, start_hidden: bool = True) -> None:
        self.config = Config()
        self.store = HistoryStore()
        self.x11 = X11Helper()
        self.clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)

        self._last_written_digest: Optional[str] = None
        self._last_active_window: int = 0
        self._ipc_sock: Optional[socket.socket] = None
        self._ipc_running = True
        self._settings_dialog: Optional[SettingsDialog] = None
        self._exec_cmd = _resolve_exec_cmd()

        self.popup = ClipboardPopup(
            config=self.config,
            store=self.store,
            on_select=self._on_item_selected,
            on_open_settings=self.open_settings,
        )

        self.hotkey = HotkeyManager(on_trigger=lambda: GLib.idle_add(self.toggle_popup))
        hotkey_str = str(self.config.get("hotkey", "<Super>v"))
        self.hotkey.bind(hotkey_str)

        # Ensure Cinnamon Super+V keybinding exists and points to a valid executable
        # (automatically repairs stale paths like ~/.local/bin/clipit-win after .deb install).
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        if "cinnamon" in desktop:
            desired_cmd = f"{self._exec_cmd} --toggle"
            current_cmd = get_cinnamon_keybinding_command() if is_cinnamon_keybinding_registered() else None
            current_bin = current_cmd.split()[0] if current_cmd else ""
            needs_update = (
                not current_cmd
                or not current_bin
                or not Path(current_bin).exists()
                or (self._exec_cmd == "/usr/bin/clipit-win" and current_cmd != desired_cmd)
            )
            if needs_update:
                register_cinnamon_keybinding(
                    binding=hotkey_str,
                    command=desired_cmd,
                    name=f"{APP_NAME} Clipboard History",
                )

        self.tray = TrayIcon(
            config=self.config,
            icon_path=_resolve_icon_path(),
            on_toggle=self.toggle_popup,
            on_settings=self.open_settings,
            on_toggle_pause=self.toggle_pause,
            on_clear_unpinned=self.clear_unpinned,
            on_quit=self.quit,
        )

        self.clipboard.connect("owner-change", self._on_clipboard_owner_change)
        self._start_ipc_server()

        # Capture current clipboard once at startup if store is empty
        total, _ = self.store.stats()
        if total == 0:
            GLib.idle_add(self._capture_clipboard)

        if not start_hidden:
            GLib.idle_add(self.toggle_popup)

    def _start_ipc_server(self) -> None:
        sock_path = _socket_path()
        try:
            if sock_path.exists():
                sock_path.unlink()
        except OSError:
            pass

        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.bind(str(sock_path))
            sock.listen(5)
            sock.settimeout(0.5)
            self._ipc_sock = sock
        except OSError:
            return

        def _serve() -> None:
            while self._ipc_running and self._ipc_sock is not None:
                try:
                    conn, _ = self._ipc_sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                try:
                    data = conn.recv(64).decode("utf-8", errors="ignore").strip()
                    if data == "toggle":
                        GLib.idle_add(self.toggle_popup)
                    elif data == "show":
                        GLib.idle_add(self.show_popup)
                    elif data == "settings":
                        GLib.idle_add(self.open_settings)
                    elif data == "quit":
                        GLib.idle_add(self.quit)
                finally:
                    conn.close()

        t = threading.Thread(target=_serve, daemon=True)
        t.start()

    def _on_clipboard_owner_change(self, _cb: Gtk.Clipboard, _event: object) -> None:
        if self.config.get("paused", False):
            return
        # Small delay so source app finishes offering targets cleanly
        GLib.timeout_add(40, self._capture_clipboard)

    def _has_password_hint(self) -> bool:
        if not self.config.get("ignore_password_hints", True):
            return False
        try:
            ok, targets = self.clipboard.wait_for_targets()
            if ok and targets:
                names = {t.name() for t in targets}
                if names & PASSWORD_HINT_TARGETS:
                    return True
        except Exception:
            pass
        return False

    def _capture_clipboard(self) -> bool:
        if self.config.get("paused", False):
            return False
        if self._has_password_hint():
            return False

        try:
            text = self.clipboard.wait_for_text()
            if text is not None:
                digest = hashlib.sha256(
                    b"text:" + text.encode("utf-8", errors="replace")
                ).hexdigest()
                if digest == self._last_written_digest:
                    self._last_written_digest = None
                    return False
                self.store.add_text(
                    text,
                    max_items=int(self.config.get("max_items", 50)),
                    max_bytes=int(self.config.get("max_text_bytes", 1_048_576)),
                    ignore_whitespace_only=bool(
                        self.config.get("ignore_whitespace_only", True)
                    ),
                )
                return False

            if self.config.get("save_images", True):
                pixbuf = self.clipboard.wait_for_image()
                if pixbuf is not None:
                    self._capture_pixbuf(pixbuf)
        except Exception:
            pass
        return False

    def _capture_pixbuf(self, pixbuf: GdkPixbuf.Pixbuf) -> None:
        ok, png_bytes = pixbuf.save_to_bufferv("png", [], [])
        if not ok or not png_bytes:
            return
        digest = hashlib.sha256(b"img:" + png_bytes).hexdigest()
        if digest == self._last_written_digest:
            self._last_written_digest = None
            return

        w = pixbuf.get_width()
        h = pixbuf.get_height()
        max_tw, max_th = 300, 120
        scale = min(max_tw / max(1, w), max_th / max(1, h), 1.0)
        if scale < 1.0:
            thumb = pixbuf.scale_simple(
                max(1, int(w * scale)),
                max(1, int(h * scale)),
                GdkPixbuf.InterpType.BILINEAR,
            )
        else:
            thumb = pixbuf
        t_ok, thumb_bytes = thumb.save_to_bufferv("png", [], []) if thumb else (False, b"")

        self.store.add_image_bytes(
            png_bytes=png_bytes,
            width=w,
            height=h,
            thumb_png_bytes=thumb_bytes if t_ok else None,
            max_items=int(self.config.get("max_items", 50)),
        )

    def show_popup(self) -> None:
        if not self.popup.get_visible():
            self._last_active_window = self.x11.get_active_window()
        self.popup.popup_show()

    def toggle_popup(self) -> None:
        if self.popup.get_visible():
            self.popup.hide()
        else:
            self.show_popup()

    def _on_item_selected(self, item: HistoryItem, paste: bool) -> None:
        # Put item back onto clipboard and record guard digest
        if item.kind == "text":
            self._last_written_digest = item.digest
            self.clipboard.set_text(item.content, -1)
            self.clipboard.store()
        elif item.kind == "image" and item.image_path:
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file(item.image_path)
                self._last_written_digest = item.digest
                self.clipboard.set_image(pixbuf)
                self.clipboard.store()
            except Exception:
                return

        if paste and self.config.get("auto_paste", True):
            target_win = self._last_active_window
            # Allow popup window to unmap & focus to settle before synthesizing Ctrl+V
            GLib.timeout_add(
                110,
                lambda: self._do_paste(target_win),
            )

    def _do_paste(self, target_win: int) -> bool:
        self.x11.focus_and_paste(
            target_win,
            terminal_shift_paste=bool(self.config.get("terminal_shift_paste", True)),
        )
        return False

    def toggle_pause(self) -> None:
        new_val = not bool(self.config.get("paused", False))
        self.config.set("paused", new_val)
        self.tray.sync_state()
        if self.popup.get_visible():
            self.popup.refresh_list()

    def clear_unpinned(self) -> None:
        self.store.clear_unpinned()
        if self.popup.get_visible():
            self.popup.refresh_list()

    def open_settings(self) -> None:
        if self._settings_dialog is not None and self._settings_dialog.get_visible():
            self._settings_dialog.present()
            return
        dlg = SettingsDialog(
            config=self.config,
            exec_cmd=self._exec_cmd,
            on_saved=self._on_settings_saved,
        )
        dlg.connect("destroy", lambda *_: setattr(self, "_settings_dialog", None))
        self._settings_dialog = dlg

    def _on_settings_saved(self) -> None:
        self.hotkey.bind(str(self.config.get("hotkey", "<Super>v")))
        self.store.trim(int(self.config.get("max_items", 50)))
        self.popup.apply_theme()
        self.tray.sync_state()

    def quit(self) -> None:
        self._ipc_running = False
        if self._ipc_sock is not None:
            try:
                self._ipc_sock.close()
            except OSError:
                pass
            sock_path = _socket_path()
            try:
                if sock_path.exists():
                    sock_path.unlink()
            except OSError:
                pass
        self.hotkey.unbind()
        self.x11.close()
        self.store.close()
        Gtk.main_quit()

    def run(self) -> None:
        signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(self.quit))
        signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(self.quit))
        Gtk.main()


def main(argv: Optional[list[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if "--toggle" in args:
        if send_ipc_command("toggle"):
            return 0
        # If daemon isn't running yet, start it and show popup
        app = ClipItApp(start_hidden=False)
        app.run()
        return 0

    if "--show" in args:
        if send_ipc_command("show"):
            return 0
        app = ClipItApp(start_hidden=False)
        app.run()
        return 0

    if "--settings" in args:
        if send_ipc_command("settings"):
            return 0
        app = ClipItApp(start_hidden=True)
        GLib.idle_add(app.open_settings)
        app.run()
        return 0

    if "--quit" in args:
        send_ipc_command("quit")
        return 0

    # Prevent duplicate daemon instances
    if send_ipc_command("toggle"):
        print(f"{APP_NAME} is already running (toggled popup).")
        return 0

    app = ClipItApp(start_hidden=True)
    app.run()
    return 0
