"""Lightweight X11 helper using ctypes (libX11 + libXtst).

Provides:
- Active window capture & focus restoration
- Detecting terminal emulators (so we can send Ctrl+Shift+V instead of Ctrl+V)
- Synthesizing Ctrl+V / Ctrl+Shift+V with zero external binary dependencies (no xdotool!)
"""

from __future__ import annotations

import ctypes
import ctypes.util
from typing import Optional

TERMINAL_CLASSES = {
    "gnome-terminal",
    "gnome-terminal-server",
    "xfce4-terminal",
    "mate-terminal",
    "tilix",
    "kitty",
    "alacritty",
    "konsole",
    "terminator",
    "xterm",
    "uxterm",
    "urxvt",
    "rxvt",
    "wezterm",
    "wezterm-gui",
    "foot",
    "st",
    "st-256color",
    "guake",
    "yakuake",
    "tilda",
    "tabby",
    "hyper",
    "warp",
    "org.gnome.console",
    "kgx",
}

# X11 constants
_RevertToParent = 2
_CurrentTime = 0
_AnyPropertyType = 0

# KeySyms
_XK_Control_L = 0xFFE3
_XK_Control_R = 0xFFE4
_XK_Shift_L = 0xFFE1
_XK_Shift_R = 0xFFE2
_XK_Alt_L = 0xFFE9
_XK_Alt_R = 0xFFEA
_XK_Super_L = 0xFFEB
_XK_Super_R = 0xFFEC
_XK_v = 0x0076
_XK_V = 0x0056


class _XClassHint(ctypes.Structure):
    _fields_ = [
        ("res_name", ctypes.c_char_p),
        ("res_class", ctypes.c_char_p),
    ]


class X11Helper:
    def __init__(self) -> None:
        self.available = False
        self._x11 = None
        self._xtst = None
        self._display = None
        self._init_libs()

    def _init_libs(self) -> None:
        try:
            x11_name = ctypes.util.find_library("X11") or "libX11.so.6"
            xtst_name = ctypes.util.find_library("Xtst") or "libXtst.so.6"
            x11 = ctypes.CDLL(x11_name)
            xtst = ctypes.CDLL(xtst_name)

            # X11 function signatures (critical for 64-bit safety)
            x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            x11.XOpenDisplay.restype = ctypes.c_void_p

            x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
            x11.XCloseDisplay.restype = ctypes.c_int

            x11.XFlush.argtypes = [ctypes.c_void_p]
            x11.XFlush.restype = ctypes.c_int

            x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
            x11.XSync.restype = ctypes.c_int

            x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            x11.XDefaultRootWindow.restype = ctypes.c_ulong

            x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
            x11.XInternAtom.restype = ctypes.c_ulong

            x11.XGetWindowProperty.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ulong,
                ctypes.c_ulong,
                ctypes.c_long,
                ctypes.c_long,
                ctypes.c_int,
                ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_void_p),
            ]
            x11.XGetWindowProperty.restype = ctypes.c_int

            x11.XFree.argtypes = [ctypes.c_void_p]
            x11.XFree.restype = ctypes.c_int

            x11.XGetInputFocus.argtypes = [
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_int),
            ]
            x11.XGetInputFocus.restype = ctypes.c_int

            x11.XSetInputFocus.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ulong,
                ctypes.c_int,
                ctypes.c_ulong,
            ]
            x11.XSetInputFocus.restype = ctypes.c_int

            x11.XGetClassHint.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ulong,
                ctypes.POINTER(_XClassHint),
            ]
            x11.XGetClassHint.restype = ctypes.c_int

            x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            x11.XKeysymToKeycode.restype = ctypes.c_ubyte

            x11.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char * 32]
            x11.XQueryKeymap.restype = ctypes.c_int

            xtst.XTestFakeKeyEvent.argtypes = [
                ctypes.c_void_p,
                ctypes.c_uint,
                ctypes.c_int,
                ctypes.c_ulong,
            ]
            xtst.XTestFakeKeyEvent.restype = ctypes.c_int

            display = x11.XOpenDisplay(None)
            if not display:
                return

            self._x11 = x11
            self._xtst = xtst
            self._display = display
            self._net_active = x11.XInternAtom(display, b"_NET_ACTIVE_WINDOW", 0)
            self.available = True
        except Exception:
            self.available = False

    def get_active_window(self) -> int:
        if not self.available:
            return 0
        try:
            root = self._x11.XDefaultRootWindow(self._display)
            actual_type = ctypes.c_ulong()
            actual_format = ctypes.c_int()
            nitems = ctypes.c_ulong()
            bytes_after = ctypes.c_ulong()
            prop = ctypes.c_void_p()

            status = self._x11.XGetWindowProperty(
                self._display,
                root,
                self._net_active,
                0,
                1,
                0,
                _AnyPropertyType,
                ctypes.byref(actual_type),
                ctypes.byref(actual_format),
                ctypes.byref(nitems),
                ctypes.byref(bytes_after),
                ctypes.byref(prop),
            )
            if status == 0 and prop.value and nitems.value > 0:
                win = ctypes.cast(prop, ctypes.POINTER(ctypes.c_ulong)).contents.value
                self._x11.XFree(prop)
                if win:
                    return int(win)
            if prop.value:
                self._x11.XFree(prop)

            focus = ctypes.c_ulong()
            revert = ctypes.c_int()
            self._x11.XGetInputFocus(
                self._display, ctypes.byref(focus), ctypes.byref(revert)
            )
            return int(focus.value) if focus.value > 1 else 0
        except Exception:
            return 0

    def get_window_class(self, window_id: int) -> tuple[str, str]:
        if not self.available or not window_id:
            return ("", "")
        try:
            hint = _XClassHint()
            if self._x11.XGetClassHint(self._display, window_id, ctypes.byref(hint)):
                res_name = hint.res_name.decode("utf-8", "ignore").lower() if hint.res_name else ""
                res_class = hint.res_class.decode("utf-8", "ignore").lower() if hint.res_class else ""
                if hint.res_name:
                    self._x11.XFree(ctypes.cast(hint.res_name, ctypes.c_void_p))
                if hint.res_class:
                    self._x11.XFree(ctypes.cast(hint.res_class, ctypes.c_void_p))
                return (res_name, res_class)
        except Exception:
            pass
        return ("", "")

    def is_terminal_window(self, window_id: int) -> bool:
        res_name, res_class = self.get_window_class(window_id)
        return (res_name in TERMINAL_CLASSES) or (res_class in TERMINAL_CLASSES)

    def _release_if_pressed(self, keysyms: list[int], keymap: bytes) -> None:
        for ks in keysyms:
            kc = int(self._x11.XKeysymToKeycode(self._display, ks))
            if kc == 0:
                continue
            byte_idx = kc >> 3
            bit_mask = 1 << (kc & 7)
            if byte_idx < 32 and (keymap[byte_idx] & bit_mask):
                self._xtst.XTestFakeKeyEvent(self._display, kc, 0, _CurrentTime)

    def focus_and_paste(
        self,
        window_id: int,
        terminal_shift_paste: bool = True,
    ) -> bool:
        """Restore focus to window_id (if valid) and synthesize Ctrl+V (or Ctrl+Shift+V)."""
        if not self.available:
            return False
        try:
            use_shift = False
            if window_id:
                use_shift = terminal_shift_paste and self.is_terminal_window(window_id)
                self._x11.XSetInputFocus(
                    self._display, window_id, _RevertToParent, _CurrentTime
                )
                self._x11.XSync(self._display, 0)

            # Release any modifier keys still physically held (e.g., Super or V from Win+V)
            keymap = (ctypes.c_char * 32)()
            self._x11.XQueryKeymap(self._display, keymap)
            self._release_if_pressed(
                [
                    _XK_Super_L,
                    _XK_Super_R,
                    _XK_Alt_L,
                    _XK_Alt_R,
                    _XK_Shift_L,
                    _XK_Shift_R,
                    _XK_Control_L,
                    _XK_Control_R,
                    _XK_v,
                ],
                bytes(keymap),
            )
            self._x11.XSync(self._display, 0)

            ctrl_kc = int(self._x11.XKeysymToKeycode(self._display, _XK_Control_L))
            shift_kc = int(self._x11.XKeysymToKeycode(self._display, _XK_Shift_L))
            v_kc = int(self._x11.XKeysymToKeycode(self._display, _XK_v))
            if not ctrl_kc or not v_kc:
                return False

            self._xtst.XTestFakeKeyEvent(self._display, ctrl_kc, 1, _CurrentTime)
            if use_shift and shift_kc:
                self._xtst.XTestFakeKeyEvent(self._display, shift_kc, 1, _CurrentTime)
            self._xtst.XTestFakeKeyEvent(self._display, v_kc, 1, _CurrentTime)
            self._xtst.XTestFakeKeyEvent(self._display, v_kc, 0, _CurrentTime)
            if use_shift and shift_kc:
                self._xtst.XTestFakeKeyEvent(self._display, shift_kc, 0, _CurrentTime)
            self._xtst.XTestFakeKeyEvent(self._display, ctrl_kc, 0, _CurrentTime)

            self._x11.XFlush(self._display)
            return True
        except Exception:
            return False

    def close(self) -> None:
        if self._display and self._x11:
            try:
                self._x11.XCloseDisplay(self._display)
            except Exception:
                pass
            self._display = None
            self.available = False
