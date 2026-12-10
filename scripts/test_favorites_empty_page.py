"""Regression test: user favorites may return empty Items with non-empty ItemIds."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import favorites


def test_fetch_page_keeps_item_ids():
    favorites.call = lambda *a, **k: {"fake": True}
    favorites.payload = lambda d: {"Items": [], "ItemIds": ["1234567890123456789"],
                                   "Cursor": 100, "HasMore": True}
    items, ids, cursor, more = favorites.fetch_page(1)
    assert items == []
    assert ids == ["1234567890123456789"]
    assert cursor == 100 and more is True


def test_main_does_not_stop_at_empty_page():
    pages = [
        ([], ["1111111111111111111"], 200, True),
        ([{"ItemInfo": {"BaseInfo": {"Id": "2222222222222222222",
                                     "Desc": "second item", "CreateTime": 1700000000}}}],
         [], 100, False),
    ]
    favorites.fetch_page = lambda count, max_time=None: pages.pop(0)
    with tempfile.TemporaryDirectory() as d:
        sys.argv = ["favorites.py", d]
        favorites.main()
        path = os.path.join(d, "favorites.json")
        data = json.load(open(path, encoding="utf-8"))
        items = data["latest"]["items"]
        ids = {x["id"] for x in items}
        assert "1111111111111111111" in ids
        assert "2222222222222222222" in ids
        missing = [x for x in items if x["id"] == "1111111111111111111"][0]
        assert missing.get("details_missing") is True


if __name__ == "__main__":
    test_fetch_page_keeps_item_ids()
    test_main_does_not_stop_at_empty_page()
    print("OK: favorites empty-page ItemIds regression tests passed")
