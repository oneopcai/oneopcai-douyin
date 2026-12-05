#!/usr/bin/env python3
"""把 OneOPCAI Clipper 的 profile 快照导入 Skill 的对标样本库。

Clipper 每次 profile 生成一个独立 JSON（不覆盖），本脚本把它转成按作品 ID 聚合的
采集历史 samples.json——同一作品每次采集追加一条，不覆盖旧数据，可连成趋势线。

兼容 0.2.2 与 0.2.3：0.2.3 新增 follower_count/total_liked/signature/avatar_url
（账号级）与 duration_seconds（作品级），旧版快照这些字段为 null。

    python3 import_profile.py <Clipper快照.json> <输出目录> \
        --account <操作账号alias> --benchmark-id <对标账号抖音号>

只用 Python 标准库。
"""
import datetime
import json
import os
import sys

from collect import account_from_args


def norm_stat(value):
    """统计值归一化：精确数字保留 int；缩写保留 display+precision，不猜真实值。"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, dict):
        return {
            "display": value.get("display"),
            "precision": value.get("precision"),
        }
    return {"display": str(value), "precision": "unknown"}


def main():
    acct = account_from_args()
    argv = list(sys.argv[1:])
    # account_from_args 已移除 --account <别名>，剩下两个位置参数
    if len(argv) < 2:
        raise SystemExit("用法: import_profile.py <快照.json> <输出目录> [--benchmark-id <抖音号>] [--account <别名>]")
    src, out_dir = argv[0], argv[1]

    benchmark_id = None
    if "--benchmark-id" in argv:
        i = argv.index("--benchmark-id")
        if i + 1 < len(argv):
            benchmark_id = argv[i + 1]
        else:
            raise SystemExit("--benchmark-id 后需要一个抖音号")

    if not os.path.isfile(src):
        raise SystemExit(f"快照文件不存在: {src}")

    snap = json.load(open(src, encoding="utf-8"))
    videos = snap.get("videos") or []
    # 对标账号抖音号：优先命令行指定，其次快照字段
    bid = benchmark_id or snap.get("douyin_id") or snap.get("sec_uid") or "unknown"
    imported_at = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds")

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "samples.json")
    data = {"account": acct, "benchmark_douyin_id": bid, "samples": {}}
    if os.path.isfile(path):
        try:
            old = json.load(open(path, encoding="utf-8"))
            if isinstance(old.get("samples"), dict):
                data["samples"] = old["samples"]
        except (json.JSONDecodeError, OSError):
            pass

    added = 0
    for v in videos:
        vid = str(v.get("id") or "")
        if not vid:
            continue
        rec = {
            "ts": v.get("collected_at") or imported_at,
            "imported_at": imported_at,
            "title": v.get("title"),
            "pinned": v.get("pinned"),
            "create_time": v.get("create_time"),
            "duration_seconds": v.get("duration_seconds"),  # 0.2.3 新增；部分作品为 null
            "digg": norm_stat(v.get("digg")),
            "comment": norm_stat(v.get("comment")),
            "collect": norm_stat(v.get("collect")),
            "share": norm_stat(v.get("share")),
            "source": "clipper-profile",
            "source_file": os.path.basename(src),
        }
        data["samples"].setdefault(vid, []).append(rec)  # 追加，不覆盖
        added += 1

    # 账号画像单独存一份，便于 profile.md 引用，也保留采集时间
    # 0.2.3 起新增粉丝/获赞/简介/头像；旧版快照这些字段为 null，不覆盖已有值
    account_info = {
        "collected_at": snap.get("collected_at") or imported_at,
        "douyin_id": snap.get("douyin_id"),
        "nickname": snap.get("nickname"),
        "sec_uid": snap.get("sec_uid"),
        "follower_count": norm_stat(snap.get("follower_count")),
        "total_liked": norm_stat(snap.get("total_liked")),
        "signature": snap.get("signature"),
        "avatar_url": snap.get("avatar_url"),
        "works_total": (snap.get("coverage") or {}).get("works_total"),
        "status": snap.get("status"),
        "stop_reason": snap.get("stop_reason"),
        "requested_count": snap.get("requested_count"),
        "source_file": os.path.basename(src),
    }
    data["account_info"] = account_info

    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"账号 {acct} / 对标 {bid}：导入 {added} 条作品样本 → {path}")
    print(f"快照状态: {snap.get('status')} | 作品总数: {account_info['works_total']}")


if __name__ == "__main__":
    main()
