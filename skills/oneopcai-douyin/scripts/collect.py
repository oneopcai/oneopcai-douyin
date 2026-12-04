#!/usr/bin/env python3
"""公共库：调 douyin-open-cli，解析它那套嵌套返回。只用标准库。

关键点（都是实测踩出来的）：
- 大整数 ID 必须用 Python int，不能用 JS Number（末尾精度丢失变 000）
- CLI 返回有的在 data.data，有的在 http_responses[].body，两处都要兜
- 解析从第一个 { 开始，忽略前后日志
"""
import json
import subprocess

import os

# 优先用 PATH 里的，找不到就用 Windows 安装默认路径（用户级 PATH 需重开终端才生效）
_EXE_CANDIDATES = [
    "douyin-open-cli",
    os.path.expandvars(r"%LOCALAPPDATA%\douyin-open-cli\bin\douyin-open-cli.exe"),
    os.path.expanduser("~/.local/bin/douyin-open-cli"),
]
EXE = next((p for p in _EXE_CANDIDATES if p != "douyin-open-cli" and os.path.isfile(p)), "douyin-open-cli")


def call(*args, timeout=120):
    r = subprocess.run([EXE, *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    out = r.stdout or ""
    i = out.find("{")
    if i < 0:
        raise RuntimeError(f"CLI 无 JSON 返回: {' '.join(args)} | {(r.stderr or out)[:200]}")
    return json.loads(out[i:])


def payload(d):
    """从 CLI 各版本返回里取出真正的业务 data dict。"""
    if not isinstance(d, dict):
        return {}
    data = d.get("data") or {}
    if isinstance(data, dict) and "http_responses" in data:
        for h in data.get("http_responses") or []:
            b = h.get("body")
            if isinstance(b, str):
                try:
                    b = json.loads(b)
                except Exception:
                    continue
            if isinstance(b, dict) and (b.get("data") or b.get("err_no") is not None):
                return b.get("data") or b
    inner = data.get("data") if isinstance(data, dict) else None
    return inner if isinstance(inner, dict) else data


def ok(d):
    return bool(d.get("ok")) and (d.get("data", {}).get("err_no") in (0, None))


def stats_of(video_info):
    # 兼容两种结构：video get 是 {ItemInfo:{BaseInfo,StatisticsInfo}}，
    # video list 的 AwemeList 项直接是 {BaseInfo,StatisticsInfo}
    if not isinstance(video_info, dict):
        video_info = {}
    ii = video_info.get("ItemInfo") or video_info
    st = ii.get("StatisticsInfo", {}) or {}
    base = ii.get("BaseInfo", {}) or {}
    return {
        "id": str(base.get("Id", "")),
        "title": (base.get("Desc") or "").replace("\n", " ").strip(),
        "create_time": base.get("CreateTime"),
        "digg": st.get("DiggCountI64", 0),
        "comment": st.get("CommentCountI64", 0),
        "share": st.get("ShareCountI64", 0),
        "collect": st.get("CollectCount", 0),
    }


def video_get(vid):
    d = call("video", "get", "--video-id", str(vid))
    p = payload(d)
    vi = p.get("VideoInfo") or {}
    v = vi.get(str(vid)) or (next(iter(vi.values())) if vi else None)
    return {
        "visible": bool(v),
        "not_exist": p.get("NotExistVideos") or [],
        "info": stats_of(v) if v else {},
    }


def video_text(vid):
    d = call("video", "text", "--video-id", str(vid))
    p = payload(d)
    return p.get("high_quality_text") or ""


def comments(vid, max_pages=100, page_size=50):
    """分页拉一级评论，返回 (列表, total, 警告)。按 cid 去重。"""
    all_c, seen = [], set()
    token, total, dup = "0", None, 0
    for _ in range(max_pages):
        d = call("comment", "list", "--video-id", str(vid),
                 "--page-size", str(page_size), "--page-token", str(token))
        p = payload(d)
        if total is None:
            total = p.get("total")
        cs = p.get("comments") or []
        for c in cs:
            cid = str(c.get("cid") or "")
            if cid and cid in seen:
                dup += 1
                continue
            seen.add(cid)
            all_c.append({
                "cid": cid, "text": c.get("text", ""),
                "digg": c.get("digg_count", 0),
                "reply_count": c.get("reply_count", 0),
                "time": c.get("create_time"),
            })
        if not p.get("has_more") or not cs:
            break
        nxt = p.get("cursor")
        if not nxt or str(nxt) == str(token):
            break
        token = str(nxt)
    return all_c, total, dup
