#!/usr/bin/env python3
"""公共库：调 douyin-open-cli，解析它那套嵌套返回。只用标准库。

关键点（都是实测踩出来的）：
- 大整数 ID 必须用 Python int，不能用 JS Number（末尾精度丢失变 000）
- CLI 返回有的在 data.data，有的在 http_responses[].body，两处都要兜
- 解析从第一个 { 开始，忽略前后日志
"""
import json
import subprocess
import sys

import os

# 优先用 PATH 里的，找不到就用 Windows 安装默认路径（用户级 PATH 需重开终端才生效）
_EXE_CANDIDATES = [
    "douyin-open-cli",
    os.path.expandvars(r"%LOCALAPPDATA%\douyin-open-cli\bin\douyin-open-cli.exe"),
    os.path.expanduser("~/.local/bin/douyin-open-cli"),
]
EXE = next((p for p in _EXE_CANDIDATES if p != "douyin-open-cli" and os.path.isfile(p)), "douyin-open-cli")

# 账号隔离：设置别名后，所有 CLI 调用经 douyin-account.py <别名> 转发，
# 用该别名独立的凭据目录。默认 None = 直接用官方 CLI 的 default 登录态。
_ACCOUNT = None


def set_account(alias):
    """设置后续所有 CLI 调用使用的账号别名（None/default = 官方默认登录态）。"""
    global _ACCOUNT
    _ACCOUNT = alias if alias and alias != "default" else None


def account():
    """当前账号别名（用于写进产出数据，标明来源）。"""
    return _ACCOUNT or "default"


def account_from_args(argv=None):
    """从 argv 里取 --account <别名> 并设置；返回别名。各脚本入口调用一次。"""
    argv = list(sys.argv[1:] if argv is None else argv)
    alias = None
    if "--account" in argv:
        i = argv.index("--account")
        if i + 1 < len(argv):
            alias = argv[i + 1]
            del argv[i:i + 2]
        else:
            raise SystemExit("--account 后需要一个别名")
    set_account(alias)
    # 从全局 sys.argv 移除 --account <别名>，让各脚本的位置参数解析不受影响
    if "--account" in sys.argv:
        i = sys.argv.index("--account")
        del sys.argv[i:i + 2]
    return account()


def call(*args, timeout=120):
    if _ACCOUNT:
        # 经隔离脚本转发：python douyin-account.py <别名> <官方CLI命令>
        wrapper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "douyin-account.py")
        cmd = [sys.executable, wrapper, _ACCOUNT, *args]
    else:
        cmd = [EXE, *args]
    r = subprocess.run(cmd, capture_output=True, text=True,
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


def video_text(vid):
    """拿完整文稿。返回 (文稿, 状态)：status 为 ok / not_self / no_text / error。

    原始返回嵌套两层：data.err_no + data.data.high_quality_text。
    payload() 会剥掉外层，这里直接读原始返回以保留 err_no（权限错误靠它区分）。
    """
    d = call("video", "text", "--video-id", str(vid))
    outer = d.get("data") if isinstance(d, dict) else {}
    p = outer if isinstance(outer, dict) else {}
    err_no = p.get("err_no")
    if err_no not in (0, None):
        msg = p.get("err_msg") or ""
        # 28001007 + "只能查自己的视频" = 权限限制，不是视频没有文稿
        if err_no == 28001007 and "只能查自己" in msg:
            return "", "not_self"
        if err_no == 28001007:
            return "", "no_text"
        return "", "error"
    inner = p.get("data") if isinstance(p.get("data"), dict) else {}
    text = inner.get("high_quality_text") or ""
    return text, ("ok" if text.strip() else "no_text")
