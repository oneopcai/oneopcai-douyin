#!/usr/bin/env python3
"""scan_new_favorites.py 的离线单元测试（不联网、不调 Clipper）。"""
import json
import os
import tempfile
import unittest

from scan_new_favorites import classify, fmt_time, load_state, note_already_downloaded


class ScanNewFavoritesTest(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(classify("https://www.douyin.com/note/123", "123"), "note")
        self.assertEqual(classify("https://www.douyin.com/video/123", "123"), "video")
        self.assertEqual(classify("", "123"), "unknown")

    def test_fmt_time(self):
        self.assertIsNone(fmt_time(None))
        self.assertTrue(fmt_time(1797315070778785).startswith("2026-12-15"))

    def test_load_state(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "favorites.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"history": [{"items": [
                    {"id": "111", "cursor_us": 100},
                    {"id": "222", "create_time": 200},
                ]}]}, f)
            known, since = load_state(p)
            self.assertEqual(known, {"111", "222"})
            self.assertEqual(since, 200)

    def test_note_already_downloaded(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(note_already_downloaded(d, "123"))
            marker_dir = os.path.join(d, "notes", "douyin-123")
            os.makedirs(marker_dir)
            with open(os.path.join(marker_dir, "douyin-123.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            self.assertTrue(note_already_downloaded(d, "123"))


if __name__ == "__main__":
    unittest.main()
