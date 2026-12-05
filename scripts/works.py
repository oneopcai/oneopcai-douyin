#!/usr/bin/env python3
"""作品复盘：拉自己作品列表+逐条四大数据，出 CSV + summary + 当日快照。

    python3 works.py OUT_DIR

口径：只有赞/评/藏/转，没有播放量、完播率、涨粉。
"""
import csv
import datetime
import json
import os
import sys

from collect import account_from_args, call, payload, stats_of, video_get


def main():
    acct = account_from_args()  # 已把 --account <别名> 从 sys.argv 移除
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out_dir, exist_ok=True)

    d = call("video", "list", "--count", "30")
    p = payload(d)
    items = p.get("AwemeList") or []
    works = []
    for a in items:
        s = stats_of(a.get("ItemInfo", {}))
        works.append(s)

    # 逐条补全 StatisticsInfo（list 里没有四项数据）
    for w in works:
        g = video_get(w["id"])
        if g["info"]:
            w.update({k: g["info"][k] for k in ("digg", "comment", "share", "collect")})

    today = datetime.date.today().isoformat()
    snap_dir = os.path.join(out_dir, "snapshots")
    os.makedirs(snap_dir, exist_ok=True)

    csv_path = os.path.join(out_dir, "works.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "date", "title", "digg", "comment", "collect", "share",
                     "collect_per_digg", "comment_per_digg", "share_per_digg", "type"])
        for w in works:
            dtime = datetime.datetime.fromtimestamp(w["create_time"]).date().isoformat() if w.get("create_time") else ""
            dg = w["digg"] or 0
            cr = round((w["collect"] or 0) / dg, 3) if dg else 0
            cm = round((w["comment"] or 0) / dg, 3) if dg else 0
            sh = round((w["share"] or 0) / dg, 3) if dg else 0
            typ = "资料型" if cr >= 0.5 else ("讨论型" if cm >= 0.05 else ("传播型" if sh >= 0.05 else "普通"))
            wr.writerow([w["id"], dtime, w["title"], dg, w["comment"], w["collect"], w["share"],
                         cr, cm, sh, typ])

    total_digg = sum(w["digg"] or 0 for w in works)
    top3 = sum(w["digg"] or 0 for w in sorted(works, key=lambda x: -(x["digg"] or 0))[:3])
    summary = {
        "account": acct,
        "date": today,
        "count": len(works),
        "total_digg": total_digg,
        "top3_digg_share": round(top3 / total_digg, 3) if total_digg else 0,
        "口径": "互动结构分析，无播放量/完播率/涨粉。分型阈值：收藏/赞>=0.5资料型，评论/赞>=0.05讨论型，分享/赞>=0.05传播型。",
        "works": works,
    }
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    with open(os.path.join(snap_dir, f"{today}.csv"), "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "digg", "comment", "collect", "share"])
        for w in works:
            wr.writerow([w["id"], w["digg"], w["comment"], w["collect"], w["share"]])

    print(f"作品 {len(works)} 条，总赞 {total_digg}，头部3条占比 {summary['top3_digg_share']}")
    print(f"CSV: {csv_path}")
    print("提示：按主语分类（我做了个作品 / 你也能这样）由 agent 读 CSV 后手工判断")


if __name__ == "__main__":
    main()
