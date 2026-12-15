#!/usr/bin/env python3
"""scan_new_favorites.py 的离线单元测试（不联网、不调 Clipper）。"""
import datetime
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import scan_new_favorites as snf
from scan_new_favorites import (classify, fmt_time, load_state, note_already_downloaded)

NOTES = [
    {"id": "7300000000000000001", "kind": "note",
     "share_url": "https://www.douyin.com/note/7300000000000000001"},
    {"id": "7300000000000000002", "kind": "note",
     "share_url": "https://www.douyin.com/note/7300000000000000002"},
]


def us(year, month, day, hour=0, minute=0, second=0):
    return int(datetime.datetime(year, month, day, hour, minute, second, tzinfo=snf.TZ).timestamp() * 1e6)


def write_state(d, history):
    p = os.path.join(d, "favorites.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"history": history}, f)
    return p


class ScanNewFavoritesTest(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(classify("https://www.douyin.com/note/123", "123"), "note")
        self.assertEqual(classify("https://www.douyin.com/video/123", "123"), "video")
        self.assertEqual(classify("", "123"), "unknown")

    def test_fmt_time(self):
        self.assertIsNone(fmt_time(None))
        self.assertEqual(fmt_time(1700000000000000), "2023-11-15T06:13:20+08:00")

    def test_load_state(self):
        with tempfile.TemporaryDirectory() as d:
            p = write_state(d, [{"items": [
                {"id": "111", "cursor_us": 100},
                {"id": "222", "create_time": 200},
            ]}])
            known, since = load_state(p)
            self.assertEqual(known, {"111", "222"})
            # create_time 是发布时间（Unix 秒），不参与断点
            self.assertEqual(since, 100)

    def test_load_state_from_favorites_py(self):
        # favorites.py 的全量采集记录：条目只有发布时间，断点取采集开始的时间
        with tempfile.TemporaryDirectory() as d:
            p = write_state(d, [{"collected_at": "2026-12-10T10:00:00+08:00", "items": [
                {"id": "1", "title": "a", "create_time": 1796603746},
                {"id": "2", "title": "", "create_time": None, "details_missing": True,
                 "cursor_time_us": us(2026, 12, 7, 20)},
            ]}])
            known, since = load_state(p)
            self.assertEqual(known, {"1", "2"})
            self.assertEqual(since, us(2026, 12, 10, 10))

    def test_load_state_appended_rows(self):
        # 增量结果追加的记录带 cursor_us：断点取游标，不取它自己的 collected_at
        with tempfile.TemporaryDirectory() as d:
            p = write_state(d, [
                {"collected_at": "2026-12-10T10:00:00+08:00",
                 "items": [{"id": "1", "create_time": 1796603746}]},
                {"collected_at": "2026-12-15T23:30:00+08:00", "items": [
                    {"id": "2", "cursor_us": us(2026, 12, 15, 14)},
                    {"id": "3", "cursor_us": us(2026, 12, 15, 13)},
                ]},
            ])
            known, since = load_state(p)
            self.assertEqual(known, {"1", "2", "3"})
            self.assertEqual(since, us(2026, 12, 15, 14))

    def test_load_state_full_collection_after_appends(self):
        # 增量之后又全量采集了一次：断点取最近这次全量采集的时间
        with tempfile.TemporaryDirectory() as d:
            p = write_state(d, [
                {"items": [{"id": "2", "cursor_us": us(2026, 12, 15, 14)}]},
                {"collected_at": "2026-12-15T20:41:36+08:00",
                 "items": [{"id": "1", "create_time": 1796603746}]},
            ])
            known, since = load_state(p)
            self.assertEqual(known, {"1", "2"})
            self.assertEqual(since, us(2026, 12, 15, 20, 41, 36))

    def test_load_state_without_history(self):
        self.assertEqual(load_state(None), (set(), 0))
        with tempfile.TemporaryDirectory() as d:
            p = write_state(d, [{"items": [{"id": "9", "create_time": 1700000000}]}])
            self.assertEqual(load_state(p), ({"9"}, 0))

    def test_note_already_downloaded(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(note_already_downloaded(d, "123"))
            marker_dir = os.path.join(d, "notes", "douyin-123")
            os.makedirs(marker_dir)
            with open(os.path.join(marker_dir, "douyin-123.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            self.assertTrue(note_already_downloaded(d, "123"))

    def test_clipper_call_reads_json_after_log_lines(self):
        done = subprocess.CompletedProcess([], 0, stdout='提示：x\n[{"id": "j1"}]\n', stderr="")
        with mock.patch.object(snf.subprocess, "run", return_value=done):
            self.assertEqual(snf.clipper_call("c", ["history"]), [{"id": "j1"}])

    def test_clipper_call_one_shot_without_json(self):
        done = subprocess.CompletedProcess([], 0, stdout="汇总：共 1 条，成功 1 条，失败 0 条", stderr="")
        with mock.patch.object(snf.subprocess, "run", return_value=done):
            self.assertIsNone(snf.clipper_call("c", ["download", "u"], allow_no_json=True))

    def test_clipper_call_reports_failure(self):
        failed = subprocess.CompletedProcess(
            [], 1, stdout="", stderr="已有 OneOPCAI Clipper Desktop 在运行：请等它结束再运行")
        with mock.patch.object(snf.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "Desktop 在运行"):
                snf.clipper_call("c", ["--dir", "d", "download", "u"], allow_no_json=True)

    def test_download_notes_keeps_going_when_one_download_fails(self):
        calls = []

        def fake_call(clipper, args, timeout=120, allow_no_json=False):
            calls.append(args)
            if "download" in args:
                if args[-1].endswith("0002"):
                    raise subprocess.TimeoutExpired(cmd="oneopcai-clipper", timeout=900)
                return None  # 单次运行：只打印文本
            return [{"workId": "7300000000000000001", "state": "delivered",
                     "file": {"path": os.path.join("d", "notes", "douyin-7300000000000000001",
                                                    "douyin-7300000000000000001.json")}}]

        with mock.patch.object(snf, "clipper_call", side_effect=fake_call), \
                mock.patch.object(snf.time, "sleep"):
            jobs = snf.download_notes(NOTES, "d", "c", 5, False, True)
        self.assertEqual(calls[0], ["--dir", "d", "download", NOTES[0]["share_url"]])
        self.assertEqual(jobs[0]["state"], "delivered")
        self.assertTrue(jobs[0]["path"].endswith("douyin-7300000000000000001.json"))
        self.assertEqual(jobs[1]["state"], "failed")
        self.assertIn("timed out", jobs[1]["error"])

    def test_download_notes_when_history_fails(self):
        def fake_call(clipper, args, timeout=120, allow_no_json=False):
            if "download" in args:
                return {"id": "job-1", "workId": NOTES[0]["id"]}
            raise RuntimeError("Clipper 运行失败：history | 需要登录 AgentSchool")

        with mock.patch.object(snf, "clipper_call", side_effect=fake_call):
            jobs = snf.download_notes(NOTES[:1], "d", "c", 5, False, False)
        self.assertEqual(jobs[0]["state"], "failed")
        self.assertIn("需要登录", jobs[0]["error"])

    def test_download_notes_when_clipper_returns_no_task(self):
        with mock.patch.object(snf, "clipper_call", return_value=[]):
            jobs = snf.download_notes(NOTES[:1], "d", "c", 5, False, False)
        self.assertEqual(jobs[0]["state"], "failed")
        self.assertIn("不是任务", jobs[0]["error"])

    def test_download_notes_tracks_its_own_job_among_older_records(self):
        # Clipper 的 history 新的在前；同一作品有旧记录时，按任务 ID 跟自己这一次
        wid = NOTES[0]["id"]
        old = {"id": "job-old", "workId": wid, "state": "delivered", "file": {"path": "old"}}
        new = {"id": "job-new", "workId": wid, "state": "downloading"}
        done = dict(new, state="delivered", file={"path": "new"})
        polls = iter([[new, old], [done, old]])

        def fake_call(clipper, args, timeout=120, allow_no_json=False):
            return [new] if "download" in args else next(polls)

        with mock.patch.object(snf, "clipper_call", side_effect=fake_call), \
                mock.patch.object(snf.time, "sleep"):
            jobs = snf.download_notes(NOTES[:1], "d", "c", 60, False, False)
        self.assertEqual((jobs[0]["state"], jobs[0]["path"]), ("delivered", "new"))

    def test_download_notes_one_shot_takes_the_newest_record(self):
        wid = NOTES[0]["id"]
        old = {"id": "job-old", "workId": wid, "state": "delivered", "file": {"path": "old"}}
        new = {"id": "job-new", "workId": wid, "state": "delivered", "file": {"path": "new"}}

        def fake_call(clipper, args, timeout=120, allow_no_json=False):
            return None if "download" in args else [new, old]

        with mock.patch.object(snf, "clipper_call", side_effect=fake_call), \
                mock.patch.object(snf.time, "sleep"):
            jobs = snf.download_notes(NOTES[:1], "d", "c", 60, True, True)
        self.assertEqual((jobs[0]["job_id"], jobs[0]["state"], jobs[0]["path"]),
                         ("job-new", "delivered", "new"))

    def test_load_state_unreadable_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "favorites.json")
            with open(p, "w", encoding="utf-8") as f:
                f.write('{"history": [{"items": [')
            with self.assertRaises(SystemExit) as caught:
                load_state(p)
            self.assertIn("--state 读不了", str(caught.exception))
            self.assertIn("当成新增", str(caught.exception))

    def test_download_notes_timeout(self):
        def fake_call(clipper, args, timeout=120, allow_no_json=False):
            if "download" in args:
                return {"id": "job-1", "workId": NOTES[0]["id"]}
            return [{"id": "job-1", "workId": NOTES[0]["id"], "state": "downloading"}]

        with mock.patch.object(snf, "clipper_call", side_effect=fake_call), \
                mock.patch.object(snf.time, "sleep"):
            jobs = snf.download_notes(NOTES[:1], "d", "c", 0, False, False)
        self.assertEqual(jobs[0]["state"], "timeout")

    def test_resident_download_dir(self):
        running = subprocess.CompletedProcess(
            [], 0, stdout="OneOPCAI Clipper Desktop 0.4.2\n实例：运行中\n本次下载目录：D:\\dl\n", stderr="")
        idle = subprocess.CompletedProcess([], 0, stdout="实例：未运行\n下载目录：D:\\dl\n", stderr="")
        with mock.patch.object(snf.subprocess, "run", return_value=running):
            self.assertEqual(snf.resident_download_dir("c"), "D:\\dl")
        with mock.patch.object(snf.subprocess, "run", return_value=idle):
            self.assertIsNone(snf.resident_download_dir("c"))

    def test_plan_note_downloads(self):
        with mock.patch.object(snf.shutil, "which", return_value="clipper"), \
                mock.patch.object(snf, "resident_download_dir", return_value=None):
            self.assertEqual(snf.plan_note_downloads("c", os.path.join("w", "downloads")), (True, None))
        with mock.patch.object(snf.shutil, "which", return_value="clipper"), \
                mock.patch.object(snf, "resident_download_dir", return_value=os.path.abspath("w")):
            # 常驻实例的下载目录与 --download-dir 一致：不带 --dir，交给常驻实例
            self.assertEqual(snf.plan_note_downloads("c", "w"), (False, None))
        with mock.patch.object(snf.shutil, "which", return_value="clipper"), \
                mock.patch.object(snf, "resident_download_dir", return_value=os.path.abspath("other")):
            pass_dir, problem = snf.plan_note_downloads("c", "w")
            self.assertEqual(pass_dir, False)
            self.assertIn("oneopcai-clipper stop", problem)


if __name__ == "__main__":
    unittest.main()
