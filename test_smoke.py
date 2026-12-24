"""Smoke tests for ClipIT Win core modules."""

import tempfile
from pathlib import Path

from clipit_win.config import Config
from clipit_win.storage import HistoryStore
from clipit_win.x11_paste import X11Helper


def test_config() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Config(Path(tmp) / "config.json")
        assert cfg.get("hotkey") == "<Super>v"
        cfg.set("max_items", 75)
        cfg.set("theme", "light")

        reloaded = Config(Path(tmp) / "config.json")
        assert reloaded.get("max_items") == 75
        assert reloaded.get("theme") == "light"
    print("test_config OK")


def test_storage() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        store = HistoryStore(Path(tmp))

        # Ignore whitespace-only
        assert store.add_text("   \n\t  ") is None

        a = store.add_text("Hello world")
        b = store.add_text("Second clip")
        assert a and b

        # Dedup moves existing item to top
        a2 = store.add_text("Hello world")
        assert a2 and a2.id == a.id
        items = store.list_items()
        assert [i.content for i in items] == ["Hello world", "Second clip"]

        # Pin survives clear_unpinned
        assert store.toggle_pin(b.id) is True
        removed = store.clear_unpinned()
        assert removed == 1
        items = store.list_items()
        assert len(items) == 1 and items[0].content == "Second clip" and items[0].pinned

        # Trim respects max_items and never deletes pinned
        for n in range(10):
            store.add_text(f"clip {n}", max_items=5)
        total, pinned = store.stats()
        assert pinned == 1
        assert total == 6  # 1 pinned + 5 unpinned

        # Search
        matches = store.list_items(query="clip 9")
        assert len(matches) == 1 and matches[0].content == "clip 9"

        # Image storage & cleanup on delete
        img_item = store.add_image_bytes(
            png_bytes=b"\x89PNG\r\n\x1a\nfake",
            width=100,
            height=50,
            thumb_png_bytes=b"\x89PNG\r\n\x1a\nthumb",
            max_items=50,
        )
        assert img_item is not None
        assert img_item.image_path and Path(img_item.image_path).exists()
        assert img_item.thumb_path and Path(img_item.thumb_path).exists()
        store.delete_item(img_item.id)
        assert not Path(img_item.image_path).exists()
        assert not Path(img_item.thumb_path).exists()

        store.close()
    print("test_storage OK")


def test_x11_init() -> None:
    helper = X11Helper()
    print(f"test_x11_init OK (available={helper.available})")
    helper.close()


if __name__ == "__main__":
    test_config()
    test_storage()
    test_x11_init()
    print("ALL SMOKE TESTS PASSED")
