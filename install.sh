#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="$HOME/.local/share/clipit-win-app"
BIN_DIR="$HOME/.local/bin"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
APPS_DIR="$HOME/.local/share/applications"
AUTOSTART_DIR="$HOME/.config/autostart"

echo "Installing ClipIT Win..."

mkdir -p "$INSTALL_DIR" "$BIN_DIR" "$ICON_DIR" "$APPS_DIR" "$AUTOSTART_DIR"

rm -rf "$INSTALL_DIR/clipit_win" "$INSTALL_DIR/assets"
cp -r "$SRC_DIR/clipit_win" "$INSTALL_DIR/"
cp -r "$SRC_DIR/assets" "$INSTALL_DIR/"
cp "$SRC_DIR/clipit-win" "$INSTALL_DIR/clipit-win"
chmod +x "$INSTALL_DIR/clipit-win"

ln -sf "$INSTALL_DIR/clipit-win" "$BIN_DIR/clipit-win"
cp "$SRC_DIR/assets/clipit-win.svg" "$ICON_DIR/clipit-win.svg"

cat > "$APPS_DIR/clipit-win.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ClipIT Win
Comment=Lightweight Windows 10 style clipboard manager with Win+V history
Exec=$BIN_DIR/clipit-win --toggle
Icon=clipit-win
Terminal=false
StartupNotify=false
Categories=Utility;
EOF

cat > "$AUTOSTART_DIR/clipit-win.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ClipIT Win
Comment=Lightweight Windows 10 style clipboard manager
Exec=$BIN_DIR/clipit-win
Icon=clipit-win
Terminal=false
StartupNotify=false
X-GNOME-Autostart-enabled=true
EOF

# Register Cinnamon custom keybinding for Super+V (Win+V) if gsettings is available
if command -v gsettings >/dev/null 2>&1; then
  python3 - "$BIN_DIR/clipit-win --toggle" <<'PY'
import sys
sys.path.insert(0, "$HOME/.local/share/clipit-win-app".replace("$HOME", __import__("os").path.expanduser("~")))
from clipit_win.hotkey import register_cinnamon_keybinding
ok = register_cinnamon_keybinding("<Super>v", sys.argv[1], "ClipIT Win Clipboard History")
print("Cinnamon Super+V shortcut registered." if ok else "Note: could not register Cinnamon shortcut automatically.")
PY
fi

echo ""
echo "Done! ClipIT Win is installed to $INSTALL_DIR"
echo "Run it now with:  $BIN_DIR/clipit-win &"
echo "Open history:     Win+V (Super+V) or $BIN_DIR/clipit-win --toggle"
echo "Uninstall with:   $SRC_DIR/uninstall.sh"
