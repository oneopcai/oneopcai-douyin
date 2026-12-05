#!/usr/bin/env python3
"""标签情报：查某标签近 N 天有无新作品，判断是否活跃。

    python3 tags.py '关键词' [--days 7] [--count 5]
"""
import datetime
import json
import sys

from collect import account_from_args, call, payload


def main():
    acct = account_from_args()
    kw = sys.argv[1]
    days = 7
    count = 5
    if "--days" in sys.argv:
        days = int(sys.argv[sys.argv.index("--days") + 1])
    if "--count" in sys.argv:
        count = int(sys.argv[sys.argv.index("--count") + 1])
    if days not in (0, 1, 7, 180):
        print(f"--days 只接受 0/1/7/180，收到 {days}", file=sys.stderr)
        sys.exit(2)

    d = call("search", "video", "--keyword", kw, "--count", str(count), "--publish-time", str(days))
    p = payload(d)
    vids = p.get("video_list") or []
    dates = []
    rows = []
    for v in vids:
        ts = v.get("create_time")
        dt = datetime.datetime.fromtimestamp(ts).strftime("%m-%d") if ts else "?"
        dates.append(dt)
        rows.append({
            "date": dt,
            "id": str(v.get("item_id")),
            "author": v.get("nickname"),
            "title": (v.get("title") or "").replace("\n", " ")[:100],
            "digg": (v.get("statistics") or {}).get("digg_count"),
        })
    print(json.dumps({
        "account": acct,
        "keyword": kw,
        "days": days,
        "sample_count": len(rows),
        "dates": dates,
        "active": len(rows) > 0,
        "note": "近7天有当天/前一天新作品=活跃；零作品=活动可能结束，只当分类标签用",
        "items": rows,
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
