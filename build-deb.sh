#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_NAME="clipit-win"
VERSION="1.0.2"
ARCH="all"
BUILD_ROOT="$(mktemp -d)"
STAGE="$BUILD_ROOT/${PKG_NAME}_${VERSION}_${ARCH}"
OUT_DEB="$SRC_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"

trap 'rm -rf "$BUILD_ROOT"' EXIT

echo "Building ${PKG_NAME}_${VERSION}_${ARCH}.deb..."

mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/usr/lib/$PKG_NAME" \
  "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps" \
  "$STAGE/etc/xdg/autostart"

# Application files
cp -r "$SRC_DIR/clipit_win" "$STAGE/usr/lib/$PKG_NAME/"
cp -r "$SRC_DIR/assets" "$STAGE/usr/lib/$PKG_NAME/"
find "$STAGE/usr/lib/$PKG_NAME" -type d -name "__pycache__" -exec rm -rf {} +

# Launcher in /usr/bin
cat > "$STAGE/usr/bin/$PKG_NAME" <<'EOF'
#!/usr/bin/env python3
"""System launcher for ClipIT Win clipboard manager."""

import sys

sys.path.insert(0, "/usr/lib/clipit-win")

from clipit_win.app import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
EOF
chmod 0755 "$STAGE/usr/bin/$PKG_NAME"

# Icon
cp "$SRC_DIR/assets/clipit-win.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/clipit-win.svg"
chmod 0644 "$STAGE/usr/share/icons/hicolor/scalable/apps/clipit-win.svg"

# Desktop entry (Menu)
cat > "$STAGE/usr/share/applications/clipit-win.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=ClipIT Win
Comment=Lightweight Windows 10 style clipboard manager with Win+V history
Exec=/usr/bin/clipit-win --toggle
Icon=clipit-win
Terminal=false
Categories=Utility;
StartupNotify=false
EOF
chmod 0644 "$STAGE/usr/share/applications/clipit-win.desktop"

# System-wide XDG autostart on login
cat > "$STAGE/etc/xdg/autostart/clipit-win.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=ClipIT Win
Comment=Lightweight Windows 10 style clipboard manager
Exec=/usr/bin/clipit-win
Icon=clipit-win
Terminal=false
StartupNotify=false
X-GNOME-Autostart-enabled=true
EOF
chmod 0644 "$STAGE/etc/xdg/autostart/clipit-win.desktop"

# DEBIAN/control
cat > "$STAGE/DEBIAN/control" <<EOF
Package: $PKG_NAME
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: Ahmad Ali <https://github.com/Ahmad-Ali-AK/ClipIT>
Homepage: https://github.com/Ahmad-Ali-AK/ClipIT
Depends: python3, python3-gi, gir1.2-gtk-3.0, gir1.2-keybinder-3.0, gir1.2-xapp-1.0, python3-pil, libxtst6
Description: Lightweight Windows 10 style clipboard manager for Linux Mint
 Event-driven clipboard history manager with dark/light Fluent popup,
 pinned items, image thumbnails, live search, auto-paste (including
 Ctrl+Shift+V for terminals), and Win+V (Super+V) global shortcut.
EOF
chmod 0644 "$STAGE/DEBIAN/control"

# DEBIAN/postinst
cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi

# Auto-register Win+V (Super+V) in Cinnamon for the installing user if possible
# Handles both sudo (SUDO_USER) and GUI installers like GDebi/pkexec (PKEXEC_UID).
TARGET_USER="${SUDO_USER:-}"
TARGET_UID=""
if [ -n "$TARGET_USER" ] && [ "$TARGET_USER" != "root" ]; then
    TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null || true)"
elif [ -n "${PKEXEC_UID:-}" ] && [ "$PKEXEC_UID" != "0" ]; then
    TARGET_UID="$PKEXEC_UID"
    TARGET_USER="$(id -nu "$PKEXEC_UID" 2>/dev/null || true)"
fi
if [ -n "$TARGET_USER" ] && [ -n "$TARGET_UID" ] && [ -S "/run/user/${TARGET_UID}/bus" ] && command -v gsettings >/dev/null 2>&1; then
    BUS_ADDR="unix:path=/run/user/${TARGET_UID}/bus"
    # Always overwrite any previous/stale custom keybinding to point to /usr/bin/clipit-win
    su - "$TARGET_USER" -c "DBUS_SESSION_BUS_ADDRESS='$BUS_ADDR' gsettings set org.cinnamon.desktop.keybindings.custom-keybinding:/org/cinnamon/desktop/keybindings/custom-keybindings/clipit-win/ command '/usr/bin/clipit-win --toggle'" >/dev/null 2>&1 || true
    su - "$TARGET_USER" -c "DBUS_SESSION_BUS_ADDRESS='$BUS_ADDR' python3 -c \"
import sys
sys.path.insert(0, '/usr/lib/clipit-win')
from clipit_win.hotkey import register_cinnamon_keybinding
register_cinnamon_keybinding('<Super>v', '/usr/bin/clipit-win --toggle', 'ClipIT Win Clipboard History')
\"" >/dev/null 2>&1 || true
fi

# Clean up stale user-level autostart pointing to missing ~/.local/bin/clipit-win
if [ -n "$TARGET_USER" ] && [ "$TARGET_USER" != "root" ]; then
    TARGET_HOME="$(eval echo "~$TARGET_USER")"
    USER_AUTO="$TARGET_HOME/.config/autostart/clipit-win.desktop"
    if [ -f "$USER_AUTO" ] && grep -q ".local/bin/clipit-win" "$USER_AUTO" 2>/dev/null && [ ! -e "$TARGET_HOME/.local/bin/clipit-win" ]; then
        rm -f "$USER_AUTO" || true
    fi
fi
exit 0
EOF
chmod 0755 "$STAGE/DEBIAN/postinst"

# DEBIAN/prerm
cat > "$STAGE/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "remove" ] && command -v clipit-win >/dev/null 2>&1; then
    clipit-win --quit >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 0755 "$STAGE/DEBIAN/prerm"

# Clean permissions on directories and files
chmod 0755 "$STAGE" "$STAGE/DEBIAN" "$STAGE/etc" "$STAGE/etc/xdg" "$STAGE/etc/xdg/autostart"
find "$STAGE/usr" -type d -exec chmod 0755 {} +
find "$STAGE/usr/lib/$PKG_NAME" -type f -exec chmod 0644 {} +

dpkg-deb --build --root-owner-group "$STAGE" "$OUT_DEB"
echo "Created: $OUT_DEB"
ls -lh "$OUT_DEB"
