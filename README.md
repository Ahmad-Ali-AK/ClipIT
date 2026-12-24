# ClipIT Win

A lightweight **Windows 10-style clipboard manager with history** built specifically for **Linux Mint (Cinnamon / X11)** using only pre-installed system libraries (`Python 3`, `GTK3`, `Keybinder3`, `XApp`, `SQLite`, `libX11`/`libXtst`) — no `xdotool`, no `xclip`, no Electron, and zero background polling.

## Features
- **Windows 10 Fluent popup** (`360×460`, dark & light themes, rounded acrylic-style cards)
- **Open with `Win+V` (`Super+V`)** via `Keybinder3` + optional Cinnamon custom keybinding fallback
- **Instant auto-paste** (`Enter` or click) using `libXtst` — automatically uses `Ctrl+Shift+V` inside terminal emulators!
- **Copy without pasting** (`Ctrl+Enter` or `Ctrl+Click`)
- **Pin items** (`Alt+P` or pin button) so they survive **Clear all** and max-history pruning
- **Image history** stored on disk as PNG with compact thumbnails (keeps RAM usage low)
- **Live search** — just start typing when the popup is open (or press `Ctrl+F`)
- **Password-manager hint skipping** (`x-kde-passwordManagerHint`) and configurable max history/size
- **Low resource usage**: event-driven via GTK clipboard `owner-change` signal, SQLite WAL storage

## Quick Start

### Option 1: Install the `.deb` package
```bash
sudo apt install ./clipit-win_1.0.1_all.deb
clipit-win &
```
To rebuild the `.deb` package anytime after edits:
```bash
./build-deb.sh
```

### Option 2: User-local install (no sudo)
```bash
chmod +x install.sh
./install.sh
~/.local/bin/clipit-win &
```

### Option 3: Run directly from this folder
```bash
chmod +x clipit-win
./clipit-win &
```

## Keyboard Shortcuts (Inside Popup)
| Shortcut | Action |
|---|---|
| `Win+V` (`Super+V`) | Toggle clipboard history popup near cursor |
| `↑` / `↓` | Move selection |
| `Enter` / Click | Copy & auto-paste into previous window |
| `Ctrl+Enter` / `Ctrl+Click` | Copy only (do not auto-paste) |
| `Alt+P` | Pin / Unpin selected item |
| `Delete` | Remove selected item |
| `Ctrl+F` or type any letter | Search history |
| `Esc` | Clear search or close popup |

## CLI Flags
- `clipit-win` — Start background daemon (or toggle if already running)
- `clipit-win --toggle` — Toggle popup in running daemon
- `clipit-win --settings` — Open Settings dialog
- `clipit-win --quit` — Quit background daemon

## Uninstall
```bash
./uninstall.sh
```
