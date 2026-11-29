"""tech_news_fetch：抓取过去 24h 的 AI/前沿/Agent 框架(harness)/最新技术资讯。

纯逻辑（可单测）：normalize_url / parse_datetime / filter_by_time / dedup_by_url。
main()：网络抓取，stdout 输出 JSON 数组 [{title,url,source,published_at}]，
        仅含发布时间在 [now-24h, now] 且已按 URL 去重的条目。
"""

from __future__ import annotations

import datetime
import json
import ssl
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

UTC = datetime.timezone.utc
ATOM = "{http://www.w3.org/2005/Atom}"
UA = {"User-Agent": "Mozilla/5.0 (news-digest-fetcher)"}
TIMEOUT = 20


def normalize_url(url: str) -> str:
    """规范化 URL：小写 scheme/host/path、去 utm_*/fbclid 参数、去尾斜杠。"""
    url = (url or "").strip()
    if not url:
        return ""
    parts = urllib.parse.urlsplit(url)
    scheme = parts.scheme.lower()
    host = parts.netloc.lower()
    path = parts.path.lower()
    qs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() != "fbclid"
    ]
    query = urllib.parse.urlencode(qs)
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    if path == "":
        path = "/"
    return urllib.parse.urlunsplit((scheme, host, path, query, ""))


def parse_datetime(value):
    """解析各种时间格式，返回 timezone-aware UTC datetime；解析失败返回 None。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.datetime.fromtimestamp(value, tz=UTC)
        except (ValueError, OSError, OverflowError):
            return None
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    # 纯数字字符串视为 unix 时间戳
    try:
        ts = float(s)
        if ts > 0:
            return datetime.datetime.fromtimestamp(ts, tz=UTC)
    except ValueError:
        pass
    # ISO8601（含 Z 后缀）
    iso = s
    if iso.endswith("Z"):
        iso = iso[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except ValueError:
        pass
    # RFC2822（RSS pubDate）
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except (ValueError, TypeError):
        return None


def filter_by_time(items, now):
    """只保留发布时间在 [now-24h, now] 的条目；无/不可解析时间戳的丢弃。"""
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    now = now.astimezone(UTC)
    lower = now - datetime.timedelta(hours=24)
    out = []
    for it in items:
        pub = parse_datetime(it.get("published_at"))
        if pub is None:
            continue
        if lower <= pub <= now:
            out.append(it)
    return out


def dedup_by_url(items):
    """按规范化 URL 去重，先到先留。"""
    seen = set()
    out = []
    for it in items:
        key = normalize_url(it.get("url") or "")
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


# ---- 网络抓取（best-effort，单源失败不影响其它源）----


def _http_get(url: str, verify: bool = True) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    ctx = None if verify else ssl._create_unverified_context()
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as resp:
        return resp.read()


def _fetch_hackernews():
    now = datetime.datetime.now(tz=UTC)
    ts_from = int((now - datetime.timedelta(hours=24)).timestamp())
    items = []
    for q in ("AI", "LLM", "agent", "harness"):
        params = {
            "query": q,
            "tags": "story",
            "hitsPerPage": "30",
            "numericFilters": f"created_at_i>{ts_from}",
        }
        url = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode(params)
        data = json.loads(_http_get(url).decode("utf-8"))
        for h in data.get("hits", []):
            title = (h.get("title") or "").strip()
            link = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
            if title and link:
                items.append(
                    {
                        "title": title,
                        "url": link,
                        "source": "Hacker News",
                        "published_at": h.get("created_at_i"),
                    }
                )
    return items


def _fetch_arxiv():
    url = (
        "https://export.arxiv.org/api/query?search_query=cat:cs.AI"
        "&sortBy=submittedDate&sortOrder=descending&max_results=20"
    )
    # arXiv 证书链在本机 Python CA bundle 中缺失，只读公共 API，忽略校验
    root = ET.fromstring(_http_get(url, verify=False))
    items = []
    for e in root.iter(ATOM + "entry"):
        title = " ".join((e.findtext(ATOM + "title") or "").split())
        link = (e.findtext(ATOM + "id") or "").strip()
        pub = (e.findtext(ATOM + "published") or "").strip()
        if title and link:
            items.append({"title": title, "url": link, "source": "arXiv", "published_at": pub})
    return items


def _rss_items(url: str, source: str):
    root = ET.fromstring(_http_get(url))
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if title and link:
            items.append({"title": title, "url": link, "source": source, "published_at": pub})
    return items


def _fetch_github_blog():
    return _rss_items("https://github.blog/feed/", "GitHub Blog")


def _fetch_openai():
    return _rss_items("https://openai.com/news/rss.xml", "OpenAI/Codex")


def _fetch_sspai():
    return _rss_items("https://sspai.com/feed", "少数派")


def _fetch_claude_changelog():
    # CHANGELOG.md 的版本头不带日期，改用 GitHub commits API（按提交时间近似版本发布时间）
    url = (
        "https://api.github.com/repos/anthropics/claude-code/commits"
        "?path=CHANGELOG.md&per_page=5"
    )
    data = json.loads(_http_get(url).decode("utf-8"))
    items = []
    for c in data:
        commit = c.get("commit", {})
        msg = (commit.get("message") or "").splitlines()[0][:80]
        date = (commit.get("committer") or {}).get("date") or ""
        html = c.get("html_url") or ""
        if date and html:
            items.append(
                {
                    "title": f"Claude Code 更新: {msg}",
                    "url": html,
                    "source": "Claude Code",
                    "published_at": date,
                }
            )
    return items


SOURCES = [
    _fetch_hackernews,
    _fetch_arxiv,
    _fetch_github_blog,
    _fetch_openai,
    _fetch_sspai,
    _fetch_claude_changelog,
]


def main(argv=None) -> int:
    now = datetime.datetime.now(tz=UTC)
    raw = []
    for fn in SOURCES:
        try:
            raw.extend(fn())
        except Exception:
            continue  # 单源失败跳过
    items = dedup_by_url(filter_by_time(raw, now))
    for it in items:
        pub = parse_datetime(it.get("published_at"))
        it["published_at"] = pub.isoformat() if pub else None
    json.dump(items, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
