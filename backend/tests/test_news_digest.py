"""TDD 测试：AI 资讯摘要员工的两个 general_skill 脚本（fetch / push）。

覆盖纯逻辑：时间过滤、URL 去重、日期解析、飞书 post 内容构造。
网络 I/O（真实抓取/发送）由计划 Task 1 Step 4/5 的集成验证覆盖。
"""

import os
import sys
import datetime
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
FIXTURES = os.path.join(BACKEND, "app", "db", "seed_fixtures", "news_digest")

sys.path.insert(0, os.path.join(FIXTURES, "tech_news_fetch"))
sys.path.insert(0, os.path.join(FIXTURES, "feishu_push"))

import fetch  # noqa: E402
import push  # noqa: E402

UTC = datetime.timezone.utc


def dt(value: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(value)


class TestParseDatetime(unittest.TestCase):
    def test_iso8601_with_offset(self):
        got = fetch.parse_datetime("2026-11-30T08:00:00+08:00")
        self.assertEqual(got, dt("2026-11-30T00:00:00+00:00"))

    def test_iso8601_zulu(self):
        got = fetch.parse_datetime("2026-11-30T08:00:00Z")
        self.assertEqual(got, dt("2026-11-30T08:00:00+00:00"))

    def test_rfc2822(self):
        got = fetch.parse_datetime("Sun, 30 Nov 2026 08:00:00 GMT")
        self.assertEqual(got, dt("2026-11-30T08:00:00+00:00"))

    def test_unix_timestamp(self):
        got = fetch.parse_datetime(1764912000)
        self.assertEqual(got, datetime.datetime.fromtimestamp(1764912000, tz=UTC))

    def test_garbage_returns_none(self):
        self.assertIsNone(fetch.parse_datetime("not a date"))


class TestFilterByTime(unittest.TestCase):
    def _item(self, published_at):
        return {"title": "t", "url": "https://x/1", "source": "s", "published_at": published_at}

    def test_keeps_within_24h(self):
        now = dt("2026-11-30T08:30:00+00:00")
        items = [self._item("2026-11-30T07:30:00+00:00")]  # 1h ago
        self.assertEqual(len(fetch.filter_by_time(items, now)), 1)

    def test_drops_older_than_24h(self):
        now = dt("2026-11-30T08:30:00+00:00")
        items = [self._item("2026-11-29T07:00:00+00:00")]  # 25.5h ago
        self.assertEqual(fetch.filter_by_time(items, now), [])

    def test_drops_future(self):
        now = dt("2026-11-30T08:30:00+00:00")
        items = [self._item("2026-11-30T09:30:00+00:00")]
        self.assertEqual(fetch.filter_by_time(items, now), [])

    def test_drops_missing_timestamp(self):
        now = dt("2026-11-30T08:30:00+00:00")
        items = [{"title": "t", "url": "https://x/1", "source": "s", "published_at": None}]
        self.assertEqual(fetch.filter_by_time(items, now), [])

    def test_boundary_inclusive_at_24h(self):
        now = dt("2026-11-30T08:30:00+00:00")
        items = [self._item("2026-11-29T08:30:00+00:00")]  # exactly 24h ago
        self.assertEqual(len(fetch.filter_by_time(items, now)), 1)


class TestNormalizeUrl(unittest.TestCase):
    def test_strips_utm_and_trailing_slash(self):
        a = "https://example.com/post/?utm_source=x"
        b = "https://example.com/post"
        self.assertEqual(fetch.normalize_url(a), fetch.normalize_url(b))

    def test_lowercases_host(self):
        self.assertEqual(
            fetch.normalize_url("HTTPS://Example.COM/Path"),
            "https://example.com/path",
        )


class TestDedupByUrl(unittest.TestCase):
    def _item(self, url):
        return {"title": "t", "url": url, "source": "s", "published_at": "2026-11-30T00:00:00+00:00"}

    def test_duplicate_url_kept_once(self):
        items = [self._item("https://x/1"), self._item("https://x/1")]
        self.assertEqual(len(fetch.dedup_by_url(items)), 1)

    def test_utm_variant_deduped(self):
        items = [self._item("https://x/1?utm_source=a"), self._item("https://x/1")]
        self.assertEqual(len(fetch.dedup_by_url(items)), 1)

    def test_distinct_urls_kept(self):
        items = [self._item("https://x/1"), self._item("https://x/2")]
        self.assertEqual(len(fetch.dedup_by_url(items)), 2)


class TestBuildPostContent(unittest.TestCase):
    def test_structure(self):
        digest = {
            "title": "每日 AI 资讯摘要",
            "sections": [
                {
                    "name": "AI 资讯",
                    "items": [
                        {"title": "t1", "summary": "s1", "url": "https://u1"},
                        {"title": "t2", "summary": "s2", "url": "https://u2"},
                    ],
                }
            ],
        }
        post = push.build_post_content(digest)
        self.assertEqual(post["zh_cn"]["title"], "每日 AI 资讯摘要")
        content = post["zh_cn"]["content"]
        # 1 栏目标题段 + 2 条目段 = 3 段
        self.assertEqual(len(content), 3)
        # 栏目标题段
        self.assertEqual(content[0], [{"tag": "text", "text": "【AI 资讯】"}])
        # 第一条：文本行 + 链接行
        self.assertEqual(
            content[1],
            [
                {"tag": "text", "text": "1. t1 — s1"},
                {"tag": "a", "text": "🔗", "href": "https://u1"},
            ],
        )
        self.assertEqual(
            content[2],
            [
                {"tag": "text", "text": "2. t2 — s2"},
                {"tag": "a", "text": "🔗", "href": "https://u2"},
            ],
        )


if __name__ == "__main__":
    unittest.main()
