#!/usr/bin/env python3
"""拉取当前账号收藏的作品，串行游标翻页，记录采集时间戳。

抖音官方 douyin-open-cli 1.0.12 的 user favorites：
- Count 范围 1-30，服务端上限实测约 30；每页可能少于 Count，不等于没有更多
- 时间单位微秒，范围 [MinTime, MaxTime)
- 翻页：把本次返回的 Cursor 作为下一次的 --max-time，保持相同 MinTime，直到 HasMore=false

    python3 favorites.py <输出目录> [--account <别名>] [--count 30]

输出：<输出目录>/favorites.json，内容含 account、collected_at、采集历史 history。
每次运行追加一条采集记录，不覆盖旧数据（统计数据会随时间变化）。
只用 Python 标准库。
"""
import datetime
import json
import os
import sys

from collect import account_from_args, call, payload


def fetch_page(count, max_time=None):
    """拉一页收藏，返回 (items, item_ids, cursor, has_more)。

    官方接口偶发 Items 为空但 ItemIds 非空，ID 仍是有效收藏，不能静默漏掉。
    """
    args = ["user", "favorites", "--count", str(count)]
    if max_time is not None:
        args += ["--max-time", str(max_time)]
    d = call(*args)
    p = payload(d)
    items = p.get("Items") or []
    ids = [str(x) for x in (p.get("ItemIds") or []) if str(x)]
    return items, ids, p.get("Cursor"), bool(p.get("HasMore"))


def main():
    acct = account_from_args()  # 已从 sys.argv 移除 --account <别名>
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    count = 30
    if "--count" in sys.argv:
        i = sys.argv.index("--count")
        if i + 1 < len(sys.argv):
            count = int(sys.argv[i + 1])
            del sys.argv[i:i + 2]
        else:
            raise SystemExit("--count 后需要一个数字")
    if not 1 <= count <= 30:
        raise SystemExit("count 必须在 1-30 之间（官方接口限制）")

    ts = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds")

    all_items, seen = [], set()
    cursor, pages = None, 0
    last_cursor = None
    while pages < 20:  # 防止异常 HasMore 导致死循环
        items, item_ids, cursor, has_more = fetch_page(count, cursor)
        pages += 1
        new = 0
        for it in items:
            base = (it.get("ItemInfo") or {}).get("BaseInfo") or {}
            fid = str(base.get("Id") or "")
            if not fid or fid in seen:
                continue
            seen.add(fid)
            all_items.append({
                "id": fid,
                "title": (base.get("Desc") or "").replace("\n", " ").strip(),
                "create_time": base.get("CreateTime"),
            })
            new += 1
        # Items 为空但 ItemIds 非空时，ID 仍是有效收藏，先以占位记录保留
        for fid in item_ids:
            if fid in seen:
                continue
            seen.add(fid)
            all_items.append({
                "id": fid,
                "title": "",
                "create_time": None,
                "details_missing": True,
                "cursor_time_us": cursor,
            })
            new += 1
        # 空页但 HasMore=true 且游标前进是正常分页，继续翻；游标不动才停
        if not has_more or not cursor or cursor == last_cursor:
            break
        last_cursor = cursor
        # 游标作为下一次的 --max-time（官方规则）

    record = {
        "collected_at": ts,
        "account": acct,
        "count": len(all_items),
        "pages": pages,
        "items": all_items,
    }

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "favorites.json")
    history = []
    if os.path.isfile(path):
        try:
            old = json.load(open(path, encoding="utf-8"))
            history = old.get("history", [])
        except (json.JSONDecodeError, OSError):
            pass
    history.append(record)  # 追加，不覆盖

    json.dump({
        "account": acct,
        "history": history,
        "latest": record,
    }, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"账号 {acct}：收藏 {len(all_items)} 条（{pages} 页），采集时间 {ts}")
    print(f"输出：{path}")


if __name__ == "__main__":
    main()
