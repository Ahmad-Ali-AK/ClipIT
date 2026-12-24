"""SQLite clipboard history store with disk-backed image caching."""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .config import DATA_DIR


@dataclass
class HistoryItem:
    id: int
    kind: str  # "text" or "image"
    content: str  # text content for "text", relative image filename for "image"
    preview: str  # short display snippet or dimensions label
    digest: str
    pinned: bool
    created_at: float
    byte_size: int
    width: int = 0
    height: int = 0
    thumb_path: Optional[str] = None
    image_path: Optional[str] = None


def format_time_ago(ts: float) -> str:
    diff = max(0, int(time.time() - ts))
    if diff < 10:
        return "just now"
    if diff < 60:
        return f"{diff}s ago"
    if diff < 3600:
        return f"{diff // 60}m ago"
    if diff < 86400:
        return f"{diff // 3600}h ago"
    days = diff // 86400
    if days == 1:
        return "yesterday"
    return f"{days}d ago"


def _make_preview(text: str, max_chars: int = 240) -> str:
    lines = text.strip().splitlines()
    compact = "\n".join(line.strip() for line in lines[:4] if line.strip())
    if not compact:
        compact = text.strip()
    if len(compact) > max_chars:
        return compact[: max_chars - 1] + "…"
    return compact


class HistoryStore:
    """Lightweight SQLite-backed clipboard history store."""

    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.data_dir = Path(data_dir)
        self.images_dir = self.data_dir / "images"
        self.db_path = self.data_dir / "history.db"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self.conn:
            self.conn.execute("PRAGMA journal_mode=WAL;")
            self.conn.execute("PRAGMA synchronous=NORMAL;")
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    content TEXT NOT NULL,
                    preview TEXT NOT NULL,
                    digest TEXT NOT NULL UNIQUE,
                    pinned INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    byte_size INTEGER NOT NULL DEFAULT 0,
                    width INTEGER NOT NULL DEFAULT 0,
                    height INTEGER NOT NULL DEFAULT 0,
                    thumb_name TEXT
                )
                """
            )
            self.conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_items_sort ON items (pinned DESC, created_at DESC)"
            )
            self.conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_items_created ON items (created_at DESC)"
            )

    def _row_to_item(self, row: sqlite3.Row) -> HistoryItem:
        thumb_path = None
        image_path = None
        if row["kind"] == "image":
            image_path = str(self.images_dir / row["content"])
            if row["thumb_name"]:
                thumb_path = str(self.images_dir / row["thumb_name"])
        return HistoryItem(
            id=int(row["id"]),
            kind=str(row["kind"]),
            content=str(row["content"]),
            preview=str(row["preview"]),
            digest=str(row["digest"]),
            pinned=bool(row["pinned"]),
            created_at=float(row["created_at"]),
            byte_size=int(row["byte_size"]),
            width=int(row["width"]),
            height=int(row["height"]),
            thumb_path=thumb_path,
            image_path=image_path,
        )

    def add_text(
        self,
        text: str,
        max_items: int = 50,
        max_bytes: int = 1_048_576,
        ignore_whitespace_only: bool = True,
    ) -> Optional[HistoryItem]:
        if not text:
            return None
        if ignore_whitespace_only and not text.strip():
            return None
        raw = text.encode("utf-8", errors="replace")
        if len(raw) > max_bytes:
            return None

        digest = hashlib.sha256(b"text:" + raw).hexdigest()
        now = time.time()
        preview = _make_preview(text)

        with self.conn:
            existing = self.conn.execute(
                "SELECT id, pinned FROM items WHERE digest = ?", (digest,)
            ).fetchone()
            if existing:
                self.conn.execute(
                    "UPDATE items SET created_at = ?, preview = ? WHERE id = ?",
                    (now, preview, existing["id"]),
                )
                item_id = int(existing["id"])
            else:
                cur = self.conn.execute(
                    """
                    INSERT INTO items (kind, content, preview, digest, pinned, created_at, byte_size)
                    VALUES ('text', ?, ?, ?, 0, ?, ?)
                    """,
                    (text, preview, digest, now, len(raw)),
                )
                item_id = int(cur.lastrowid)

        self.trim(max_items)
        return self.get_item(item_id)

    def add_image_bytes(
        self,
        png_bytes: bytes,
        width: int,
        height: int,
        thumb_png_bytes: Optional[bytes] = None,
        max_items: int = 50,
    ) -> Optional[HistoryItem]:
        if not png_bytes:
            return None
        digest = hashlib.sha256(b"img:" + png_bytes).hexdigest()
        now = time.time()
        filename = f"{digest[:20]}.png"
        thumb_name = f"{digest[:20]}_thumb.png" if thumb_png_bytes else None
        preview = f"Image ({width}×{height})"

        img_path = self.images_dir / filename
        if not img_path.exists():
            img_path.write_bytes(png_bytes)
        if thumb_name and thumb_png_bytes:
            t_path = self.images_dir / thumb_name
            if not t_path.exists():
                t_path.write_bytes(thumb_png_bytes)

        with self.conn:
            existing = self.conn.execute(
                "SELECT id FROM items WHERE digest = ?", (digest,)
            ).fetchone()
            if existing:
                self.conn.execute(
                    "UPDATE items SET created_at = ?, preview = ?, width = ?, height = ?, thumb_name = ? WHERE id = ?",
                    (now, preview, width, height, thumb_name, existing["id"]),
                )
                item_id = int(existing["id"])
            else:
                cur = self.conn.execute(
                    """
                    INSERT INTO items (kind, content, preview, digest, pinned, created_at, byte_size, width, height, thumb_name)
                    VALUES ('image', ?, ?, ?, 0, ?, ?, ?, ?, ?)
                    """,
                    (filename, preview, digest, now, len(png_bytes), width, height, thumb_name),
                )
                item_id = int(cur.lastrowid)

        self.trim(max_items)
        return self.get_item(item_id)

    def get_item(self, item_id: int) -> Optional[HistoryItem]:
        row = self.conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return self._row_to_item(row) if row else None

    def list_items(
        self,
        query: str = "",
        pinned_on_top: bool = True,
        limit: int = 200,
    ) -> list[HistoryItem]:
        order = "pinned DESC, created_at DESC" if pinned_on_top else "created_at DESC"
        q = query.strip()
        if q:
            like = f"%{q}%"
            rows = self.conn.execute(
                f"""
                SELECT * FROM items
                WHERE (kind = 'text' AND content LIKE ? COLLATE NOCASE)
                   OR preview LIKE ? COLLATE NOCASE
                ORDER BY {order}
                LIMIT ?
                """,
                (like, like, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                f"SELECT * FROM items ORDER BY {order} LIMIT ?", (limit,)
            ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def toggle_pin(self, item_id: int) -> bool:
        with self.conn:
            row = self.conn.execute(
                "SELECT pinned FROM items WHERE id = ?", (item_id,)
            ).fetchone()
            if not row:
                return False
            new_state = 0 if row["pinned"] else 1
            self.conn.execute(
                "UPDATE items SET pinned = ? WHERE id = ?", (new_state, item_id)
            )
            return bool(new_state)

    def delete_item(self, item_id: int) -> None:
        row = self.conn.execute(
            "SELECT kind, content, thumb_name FROM items WHERE id = ?", (item_id,)
        ).fetchone()
        if not row:
            return
        with self.conn:
            self.conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        if row["kind"] == "image":
            self._unlink_image_files(row["content"], row["thumb_name"])

    def clear_unpinned(self) -> int:
        rows = self.conn.execute(
            "SELECT kind, content, thumb_name FROM items WHERE pinned = 0"
        ).fetchall()
        with self.conn:
            cur = self.conn.execute("DELETE FROM items WHERE pinned = 0")
            count = cur.rowcount
        for row in rows:
            if row["kind"] == "image":
                self._unlink_image_files(row["content"], row["thumb_name"])
        return int(count)

    def clear_all(self) -> int:
        rows = self.conn.execute(
            "SELECT kind, content, thumb_name FROM items"
        ).fetchall()
        with self.conn:
            cur = self.conn.execute("DELETE FROM items")
            count = cur.rowcount
        for row in rows:
            if row["kind"] == "image":
                self._unlink_image_files(row["content"], row["thumb_name"])
        return int(count)

    def trim(self, max_items: int) -> None:
        max_items = max(5, int(max_items))
        rows = self.conn.execute(
            """
            SELECT id, kind, content, thumb_name FROM items
            WHERE pinned = 0
            ORDER BY created_at DESC
            LIMIT -1 OFFSET ?
            """,
            (max_items,),
        ).fetchall()
        if not rows:
            return
        ids = [(r["id"],) for r in rows]
        with self.conn:
            self.conn.executemany("DELETE FROM items WHERE id = ?", ids)
        for r in rows:
            if r["kind"] == "image":
                self._unlink_image_files(r["content"], r["thumb_name"])

    def _unlink_image_files(self, content: str, thumb_name: Optional[str]) -> None:
        for name in (content, thumb_name):
            if not name:
                continue
            p = self.images_dir / name
            try:
                if p.exists():
                    os.unlink(p)
            except OSError:
                pass

    def stats(self) -> tuple[int, int]:
        row = self.conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(pinned), 0) AS pinned FROM items"
        ).fetchone()
        return int(row["total"]), int(row["pinned"])

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
