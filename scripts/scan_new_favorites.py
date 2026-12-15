#!/usr/bin/env python3
"""增量扫描账号收藏，产出可直接交给下载 / 工作台流程的新作品清单。

为什么需要这个脚本：
- `favorites.py` 负责「全量采集 + 追加历史」，但每次继续上次断点都要临时写扫描脚本。
- 官方 `user favorites` 偶发 `Items=[]` 但 `ItemIds` 非空，必须把 ItemIds 里的作品也收进来。
- 图文作品和视频要分流：图文用 OneOPCAI Clipper 下载，但不加入个人音视频工作台。

用法示例：
    # 从已有 favorites.json 推断已知 ID 和最后游标（推荐）
    python3 scan_new_favorites.py --account <账号别名> \
        --state <工作目录>/<账号别名>/interests/favorites.json \
        --output <工作目录>/<账号别名>/interests/new.json

    # 只给时间戳断点（微秒），不依赖状态文件
    python3 scan_new_favorites.py --account <账号别名> --since 1700000000000000 \
        --output new.json

    # 同时把新增图文作品下载到指定目录（已存在则跳过）
    python3 scan_new_favorites.py --account <账号别名> \
        --state <工作目录>/<账号别名>/interests/favorites.json \
        --download-notes --download-dir <工作目录>/<账号别名>/downloads \
        --output new.json

输出 JSON 字段：
- items：本次扫到的全部作品，含 is_new / kind / share_url / download_url / cursor_us
- new_items：仅新增作品
- videos：新增视频（可交给 Clipper + 个人音视频工作台）
- notes：新增图文（交给 Clipper 下载，但不进工作台）
- note_downloads：`--download-notes` 时的下载任务状态

只用 Python 标准库。
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import time

from collect import account, set_account
from favorites import fetch_page

TZ = datetime.timezone(datetime.timedelta(hours=8))


def parse_args():
    p = argparse.ArgumentParser(description="增量扫描抖音收藏，分流视频与图文")
    p.add_argument("--account", help="账号别名；不传则用 douyin-open-cli 默认登录态")
    p.add_argument("--state", help="已有 favorites.json，用于推断已知 ID 和最后游标")
    p.add_argument("--since", type=int, help="起始游标（微秒）；传了就覆盖 --state 推断值")
    p.add_argument("--count", type=int, default=1, help="每页条数 1-30，默认 1（能抓空页 ItemIds）")
    p.add_argument("--max-pages", type=int, default=200, help="最多翻多少页，默认 200")
    p.add_argument("--output", help="结果 JSON 路径；不传则输出到 stdout")
    p.add_argument("--download-notes", action="store_true", help="下载新增图文作品")
    p.add_argument("--download-dir", default="downloads", help="Clipper 下载目录，默认 ./downloads")
    p.add_argument("--clipper", default="oneopcai-clipper", help="oneopcai-clipper 可执行文件路径")
    p.add_argument("--note-wait", type=int, default=900, help="等待图文下载完成的最长秒数，默认 900")
    p.add_argument("--force-notes", action="store_true", help="已下载过的图文也重新下载")
    return p.parse_args()


def load_state(path):
    known, since = set(), 0
    if not path:
        return known, since
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for rec in data.get("history", []):
        for it in rec.get("items") or []:
            if it.get("id"):
                known.add(str(it["id"]))
            for key in ("cursor_us", "cursor_time_us", "cursor"):
                if it.get(key):
                    try:
                        since = max(since, int(it[key]))
                    except (TypeError, ValueError):
                        pass
            if it.get("create_time"):
                try:
                    since = max(since, int(it["create_time"]))
                except (TypeError, ValueError):
                    pass
    return known, since


def fmt_time(us):
    if not us:
        return None
    try:
        return datetime.datetime.fromtimestamp(int(us) / 1e6, TZ).isoformat(timespec="seconds")
    except (OSError, OverflowError, ValueError):
        return None


def classify(url, work_id):
    if url and "/note/" in url:
        return "note"
    if url:
        return "video"
    return "unknown"


def scan(account_alias, since, count, max_pages):
    set_account(account_alias)
    seen, rows, cursor = set(), [], None
    truncated = False
    for _ in range(max_pages):
        items, ids, c, more = fetch_page(count, cursor)
        candidates = []
        for it in items:
            base = (it.get("ItemInfo") or {}).get("BaseInfo") or {}
            share = ((it.get("ItemInfo") or {}).get("ShareInfo") or {}).get("Url") or ""
            candidates.append((str(base.get("Id") or ""),
                               (base.get("Desc") or "").replace("\n", " ").strip(),
                               share))
        for fid in ids:
            if not any(fid == x[0] for x in candidates):
                candidates.append((str(fid), "", ""))
        for fid, title, share in candidates:
            if not fid or fid in seen:
                continue
            seen.add(fid)
            download_url = share or (f"https://www.douyin.com/video/{fid}"
                                     if classify(share, fid) != "note" else "")
            rows.append({
                "id": fid,
                "title": title,
                "kind": classify(share, fid),
                "share_url": share,
                "download_url": download_url,
                "details_missing": not bool(title),
                "cursor_us": int(c) if c else None,
                "cursor_time": fmt_time(c),
            })
        if not more or not c or c < since or c == cursor:
            break
        cursor = c
    else:
        truncated = True
    return rows, truncated


def clipper_call(clipper, args, timeout=120, allow_no_json=False):
    """调 Clipper 并解析 JSON。

    `serve` 模式下命令返回 JSON；不带 serve 的单次运行可能只打印日志并直接下载，
    此时 allow_no_json=True 返回 None，由调用方去 history 里按作品 ID 找回任务。
    """
    r = subprocess.run([clipper, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    out = r.stdout or ""
    starts = sorted({x for x in (out.find("{"), out.find("[")) if x >= 0})
    decoder = json.JSONDecoder()
    for start in starts:
        try:
            return decoder.raw_decode(out[start:])[0]
        except json.JSONDecodeError:
            continue
    if allow_no_json:
        return None
    raise RuntimeError(f"Clipper 无 JSON 返回: {' '.join(args)} | {(r.stderr or out)[:200]}")


def note_already_downloaded(download_dir, work_id):
    marker = os.path.join(download_dir, "notes", f"douyin-{work_id}", f"douyin-{work_id}.json")
    return os.path.isfile(marker)


def download_notes(notes, download_dir, clipper, wait_seconds, force):
    jobs = []
    for n in notes:
        wid = n["id"]
        if not force and note_already_downloaded(download_dir, wid):
            jobs.append({"id": wid, "state": "already_downloaded", "path": None})
            continue
        url = n.get("share_url") or n.get("download_url")
        if not url:
            jobs.append({"id": wid, "state": "skipped_no_url", "path": None})
            continue
        submitted = clipper_call(clipper, ["--dir", download_dir, "download", url],
                                 timeout=300, allow_no_json=True)
        if submitted is None:
            # 单次运行（无 serve）可能只输出日志；从 history 按作品 ID/永久链接找最新任务。
            hist = clipper_call(clipper, ["history"], timeout=120)
            matches = [x for x in (hist or [])
                       if str(x.get("workId")) == wid or wid in (x.get("permalink") or "")]
            latest = matches[-1] if matches else {}
            work_id = latest.get("workId") or wid
            job_id = latest.get("id")
        else:
            items = submitted if isinstance(submitted, list) else [submitted]
            work_id = items[0].get("workId") or wid
            job_id = items[0].get("id")
        jobs.append({"id": wid, "state": "submitted", "job_id": job_id,
                     "work_id": work_id, "path": None})
    pending = [j for j in jobs if j.get("state") == "submitted"]
    deadline = time.time() + wait_seconds
    while pending and time.time() < deadline:
        hist = clipper_call(clipper, ["history"], timeout=120)
        if not isinstance(hist, list):
            break
        by_work = {str(x.get("workId")): x for x in hist}
        still = []
        for j in pending:
            h = by_work.get(str(j.get("work_id"))) or {}
            state = h.get("state")
            if state in ("delivered", "failed", "cancelled"):
                j["state"] = state
                j["path"] = (h.get("file") or {}).get("path")
                j["error"] = h.get("error")
            else:
                still.append(j)
        pending = still
        if pending:
            time.sleep(5)
    for j in pending:
        j["state"] = "timeout"
    return jobs


def main():
    args = parse_args()
    if not 1 <= args.count <= 30:
        raise SystemExit("--count 必须在 1-30 之间（官方接口限制）")
    known, state_since = load_state(args.state)
    since = args.since if args.since is not None else state_since
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True) if args.output else None

    rows, truncated = scan(args.account, since, args.count, args.max_pages)
    for r in rows:
        r["is_new"] = r["id"] not in known
    new_items = [r for r in rows if r["is_new"]]
    videos = [r for r in new_items if r["kind"] in ("video", "unknown")]
    notes = [r for r in new_items if r["kind"] == "note"]

    note_downloads = []
    if args.download_notes and notes:
        if not shutil.which(args.clipper) and not os.path.isfile(args.clipper):
            raise SystemExit(f"找不到 oneopcai-clipper：{args.clipper}（可用 --clipper 指定路径）")
        note_downloads = download_notes(notes, args.download_dir, args.clipper,
                                        args.note_wait, args.force_notes)

    result = {
        "account": account(),
        "scanned_at": datetime.datetime.now(TZ).isoformat(timespec="seconds"),
        "since_us": since,
        "since_time": fmt_time(since),
        "known_count": len(known),
        "scanned_count": len(rows),
        "new_count": len(new_items),
        "video_count": len(videos),
        "note_count": len(notes),
        "truncated": truncated,
        "items": rows,
        "new_items": new_items,
        "videos": videos,
        "notes": notes,
        "note_downloads": note_downloads,
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        print(text)
    print(f"账号 {account()}：扫描 {len(rows)} 条，新增 {len(new_items)} 条"
          f"（视频 {len(videos)} / 图文 {len(notes)}）"
          + (f"，注意：已达 {args.max_pages} 页上限" if truncated else ""), file=sys.stderr)
    if args.output:
        print(f"输出：{args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
