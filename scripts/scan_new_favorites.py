#!/usr/bin/env python3
"""增量扫描账号收藏，产出可直接交给下载 / 工作台流程的新作品清单。

为什么需要这个脚本：
- `favorites.py` 负责「全量采集 + 追加历史」，但每次继续上次断点都要临时写扫描脚本。
- 官方 `user favorites` 偶发 `Items=[]` 但 `ItemIds` 非空，必须把 ItemIds 里的作品也收进来。
- 图文作品和视频要分流：图文用 OneOPCAI Clipper 下载，但不加入个人音视频工作台。

用法示例：
    # 从已有 favorites.json 推断已知 ID 和断点（推荐）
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

退出码：0 正常；1 有图文下载 failed 或 timeout（结果 JSON 照常写出）。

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
    p.add_argument("--state", help="已有 favorites.json，用于推断已知 ID 和断点")
    p.add_argument("--since", type=int, help="起始断点（收藏时间，微秒）；传了就覆盖 --state 推断值")
    p.add_argument("--count", type=int, default=1, help="每页条数 1-30，默认 1（能抓空页 ItemIds）")
    p.add_argument("--max-pages", type=int, default=200, help="最多翻多少页，默认 200")
    p.add_argument("--output", help="结果 JSON 路径；不传则输出到 stdout")
    p.add_argument("--download-notes", action="store_true", help="下载新增图文作品")
    p.add_argument("--download-dir", default="downloads",
                   help="Clipper 下载目录，默认 ./downloads；常驻实例在运行时须与它的下载目录一致")
    p.add_argument("--clipper", default="oneopcai-clipper", help="oneopcai-clipper 可执行文件路径")
    p.add_argument("--note-wait", type=int, default=900, help="等待图文下载完成的最长秒数，默认 900")
    p.add_argument("--force-notes", action="store_true", help="已下载过的图文也重新下载")
    return p.parse_args()


def iso_us(text):
    """ISO 时间（favorites.py 的 collected_at）转微秒；解析不了返回 None。"""
    try:
        dt = datetime.datetime.fromisoformat(str(text))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    return int(dt.timestamp() * 1e6)


def load_state(path):
    """从 favorites.json 推断已知 ID 和断点（收藏时间，微秒）。

    收藏按收藏时间倒序，断点是「上次扫到哪」。它只从两处来：
    - 增量结果追加进历史的记录：条目带 cursor_us（那一页的收藏时间游标），取其中最大的；
    - favorites.py 的全量采集记录：条目没有 cursor_us，取它的 collected_at（采集开始的时间，
      之前的收藏都已收进已知 ID）。
    作品的 create_time 是发布时间（Unix 秒），和收藏时间不是一个量，不能当断点。
    """
    known, since = set(), 0
    if not path:
        return known, since
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise SystemExit(f"--state 读不了：{path}（{e}）。它可能在写入时被中断，修好再运行；"
                         "去掉 --state 会把扫到的作品都当成新增。")
    if not isinstance(data, dict):
        raise SystemExit(f"--state 读不了：{path} 的内容不是一个 JSON 对象。")
    for rec in data.get("history", []):
        cursors, appended = [], False
        for it in rec.get("items") or []:
            if it.get("id"):
                known.add(str(it["id"]))
            for key in ("cursor_us", "cursor_time_us", "cursor"):
                if it.get(key):
                    try:
                        cursors.append(int(it[key]))
                    except (TypeError, ValueError):
                        pass
            appended = appended or "cursor_us" in it
        if appended:
            bound = max(cursors, default=0)
        else:
            bound = max([iso_us(rec.get("collected_at")) or 0] + cursors)
        since = max(since, bound)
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
    """调 Clipper 并解析 JSON；运行失败时抛 RuntimeError，带上它给出的原因。

    常驻实例接管的命令返回任务 JSON。不带常驻实例的单次 download 会等下载结束，
    只打印文本汇总：退出码为 0 时 allow_no_json=True 返回 None，由调用方去 history
    里按作品 ID 找回任务。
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
    if allow_no_json and r.returncode == 0:
        return None
    raise RuntimeError(f"Clipper 运行失败：{' '.join(args)} | {(r.stderr or out).strip()[:300]}")


def note_already_downloaded(download_dir, work_id):
    marker = os.path.join(download_dir, "notes", f"douyin-{work_id}", f"douyin-{work_id}.json")
    return os.path.isfile(marker)


def same_dir(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def resident_download_dir(clipper):
    """常驻实例在运行时返回它的下载目录，没在运行返回 None。

    status 只读本机，不需要 Chrome 和网络；输出是文本，按「实例：」「本次下载目录：」两行读。
    """
    try:
        r = subprocess.run([clipper, "status"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = [ln.strip() for ln in (r.stdout or "").splitlines()]
    state = next((ln.split("：", 1)[1] for ln in lines if ln.startswith("实例：")), "")
    if not state.startswith(("运行中", "启动中", "正在运行")):
        return None
    return next((ln.split("：", 1)[1].strip() for ln in lines if ln.startswith("本次下载目录：")), None)


def plan_note_downloads(clipper, download_dir):
    """下载前的核对，返回 (下载时带不带 --dir, 不能下载的原因)。

    常驻实例只认自己的下载目录：带 --dir 的 download 不会交给它，单次运行又抢不到它占着的
    实例锁。所以常驻实例在运行时，只有目录与它一致才下载（不带 --dir，交给它）；
    没有常驻实例时才带 --dir 单次运行。
    """
    if not shutil.which(clipper) and not os.path.isfile(clipper):
        return True, f"找不到 oneopcai-clipper：{clipper}（可用 --clipper 指定路径）"
    resident_dir = resident_download_dir(clipper)
    if resident_dir is None:
        return True, None
    if same_dir(resident_dir, download_dir):
        return False, None
    return False, (f"常驻实例在运行，下载目录是 {resident_dir}，与 --download-dir"
                   f"（{os.path.abspath(download_dir)}）不同。把 --download-dir 换成常驻实例的目录，"
                   "或先 oneopcai-clipper stop 停掉常驻实例再运行。")


def download_notes(notes, download_dir, clipper, wait_seconds, force, pass_dir=True):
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
        try:
            # 单次运行会一直等到这条下载结束，给它的时限与等待下载的时限相同
            command = (["--dir", download_dir] if pass_dir else []) + ["download", url]
            submitted = clipper_call(clipper, command, timeout=wait_seconds, allow_no_json=True)
            if submitted is None:
                # 单次运行只打印文本；从 history 找回这个任务。history 新的在前，取第一条
                hist = clipper_call(clipper, ["history"], timeout=120)
                matches = [x for x in (hist or [])
                           if str(x.get("workId")) == wid or wid in (x.get("permalink") or "")]
                newest = matches[0] if matches else {}
                work_id = newest.get("workId") or wid
                job_id = newest.get("id")
            else:
                items = submitted if isinstance(submitted, list) else [submitted]
                if not items or not isinstance(items[0], dict):
                    raise RuntimeError(f"Clipper 返回的不是任务：{' '.join(command)}")
                work_id = items[0].get("workId") or wid
                job_id = items[0].get("id")
        except (subprocess.TimeoutExpired, RuntimeError, OSError) as e:
            # 一条图文的问题记在这条上，其余图文和扫描结果照常产出
            jobs.append({"id": wid, "state": "failed", "error": str(e)})
            continue
        jobs.append({"id": wid, "state": "submitted", "job_id": job_id,
                     "work_id": work_id, "path": None})
    pending = [j for j in jobs if j.get("state") == "submitted"]
    deadline = time.time() + wait_seconds
    error = None
    while pending and error is None and time.time() < deadline:
        try:
            hist = clipper_call(clipper, ["history"], timeout=120)
        except (subprocess.TimeoutExpired, RuntimeError, OSError) as e:
            error = str(e)
            break
        if not isinstance(hist, list):
            error = "Clipper history 返回的不是任务列表"
            break
        # history 新的在前：同一作品有多条记录时按任务 ID 取，取不到再取最新的那条
        by_id = {x.get("id"): x for x in hist}
        by_work = {}
        for x in hist:
            by_work.setdefault(str(x.get("workId")), x)
        still = []
        for j in pending:
            h = (by_id.get(j["job_id"]) if j.get("job_id") else None) \
                or by_work.get(str(j.get("work_id"))) or {}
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
        if error is None:
            j["state"] = "timeout"
        else:
            j["state"], j["error"] = "failed", error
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
        pass_dir, problem = plan_note_downloads(args.clipper, args.download_dir)
        if problem:
            print(f"图文没有下载：{problem}", file=sys.stderr)
            note_downloads = [{"id": n["id"], "state": "failed", "error": problem} for n in notes]
        else:
            try:
                note_downloads = download_notes(notes, args.download_dir, args.clipper,
                                                args.note_wait, args.force_notes, pass_dir)
            except Exception as e:  # 下载阶段的任何问题都不该让扫描结果丢掉
                note_downloads = [{"id": n["id"], "state": "failed", "error": str(e)} for n in notes]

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
    lost = [j for j in note_downloads if j["state"] in ("failed", "timeout")]
    if lost:
        print(f"图文下载有 {len(lost)} 条没有完成，原因见 note_downloads", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
