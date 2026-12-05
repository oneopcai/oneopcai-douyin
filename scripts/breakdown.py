#!/usr/bin/env python3
"""拆作品：链接/口令/ID -> 作品 ID + 完整文稿。只读。

抖音官方 douyin-open-cli 1.0.12 起：
- video text 可用（完整文稿）
- video get / comment list 命令已移除，四大数据与评论不再从这里拿
- 四大数据可用 works.py（自己的作品，video list 返回 StatisticsInfo）

    python3 breakdown.py '<链接或口令或ID>' [--account <别名>]

输出 JSON 到 stdout。
"""
import datetime
import json
import re
import sys
import urllib.error
import urllib.request

from collect import account_from_args, video_text


def resolve(s):
    s = s.strip()
    if re.fullmatch(r"\d{15,20}", s):
        return s
    m = re.search(r"https?://[^\s，。]+", s)
    url = m.group(0) if m else s
    for pat in (r"/(?:video|note|share/video|share/note)/(\d{15,20})",
                r"modal_id=(\d{15,20})", r"item_ids?=(\d{15,20})"):
        if mm := re.search(pat, url):
            return mm.group(1)
    if "v.douyin.com" in url:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None

        try:
            urllib.request.build_opener(NoRedirect).open(req, timeout=15)
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location", "")
            for pat in (r"/(?:video|note)/(\d{15,20})", r"modal_id=(\d{15,20})"):
                if mm := re.search(pat, loc):
                    return mm.group(1)
    raise SystemExit(f"认不出作品ID：{s[:80]}")


def main():
    acct = account_from_args()
    vid = resolve(sys.argv[1])

    text, text_status = video_text(vid)
    ts = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds")

    status_note = {
        "ok": "",
        "not_self": "video text 只能查自己的视频——这是别人账号的作品，拿不到文稿不是因为没有文稿",
        "no_text": "该视频没有可用文稿（可能是纯音乐/纯画面），只能按标题推测，要写明是推测",
        "error": "video text 调用失败，按实际错误说明，不要当成没有文稿",
    }[text_status]

    print(json.dumps({
        "account": acct,
        "collected_at": ts,
        "id": vid,
        "transcript": text,
        "transcript_status": text_status,
        "transcript_note": status_note,
        "transcript_chars_no_links": len(re.sub(r"https?://\S+", "", text)),
        "note": "1.0.12 起视频四大数据与评论无法从 CLI 获取；四大数据仅自己的作品可用 works.py 拿",
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
