#!/usr/bin/env bash
set -euo pipefail

# Stop running daemon if any
if command -v clipit-win >/dev/null 2>&1; then
  clipit-win --quit || true
fi

rm -rf "$HOME/.local/share/clipit-win-app"
rm -f "$HOME/.local/bin/clipit-win"
rm -f "$HOME/.local/share/icons/hicolor/scalable/apps/clipit-win.svg"
rm -f "$HOME/.local/share/applications/clipit-win.desktop"
rm -f "$HOME/.config/autostart/clipit-win.desktop"

if command -v gsettings >/dev/null 2>&1; then
  python3 - <<'PY'
import ast, subprocess
base = "org.cinnamon.desktop.keybindings"
try:
    raw = subprocess.check_output(["gsettings", "get", base, "custom-list"], text=True).strip()
    if raw.startswith("@as "):
        raw = raw[4:].strip()
    items = list(ast.literal_eval(raw)) if raw else []
    if "clipit-win" in items:
        items = [x for x in items if x != "clipit-win"]
        subprocess.run(["gsettings", "set", base, "custom-list", str(items)], check=True)
except Exception:
    pass
PY
fi

echo "ClipIT Win uninstalled."
echo "Note: your saved history in ~/.local/share/clipit-win and config in ~/.config/clipit-win were kept."
echo "Remove them manually if you want a complete wipe."
