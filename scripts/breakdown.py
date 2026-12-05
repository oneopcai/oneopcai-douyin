#!/usr/bin/env python3
"""拆爆款：链接/口令/ID -> 元数据+四项互动+完整文稿+高赞评论。只读。

    python3 breakdown.py '<链接或口令或ID>' [--comments 100]
输出 JSON 到 stdout。
"""
import datetime
import json
import re
import sys
import urllib.error
import urllib.request

from collect import account_from_args, call, comments, payload, video_get, video_text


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
    n = int(sys.argv[sys.argv.index("--comments") + 1]) if "--comments" in sys.argv else 60

    g = video_get(vid)
    if not g["visible"]:
        print(json.dumps({"account": acct, "collected_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds"), "id": vid, "visible": False, "not_exist": g["not_exist"],
                          "note": "作品对 API 不可见，文稿和四大数据拿不到"}, ensure_ascii=False, indent=1))
        return

    text = video_text(vid)
    cs, total, dup = comments(vid, max_pages=max(1, n // 50 + 2))
    cs.sort(key=lambda c: -(c.get("digg") or 0))

    print(json.dumps({
        "account": acct,
        "collected_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds"),
        "id": vid,
        "visible": True,
        **g["info"],
        "transcript": text,
        "transcript_status": "ok" if text.strip() else "missing: 抖音没给这条生成文稿，只能按标题简介评论推测，要写明是推测",
        "transcript_chars_no_links": len(re.sub(r"https?://\S+", "", text)),
        "comment_total": total,
        "comments_sampled": len(cs),
        "comments_duplicate_skipped": dup,
        "top_comments": cs[:30],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
