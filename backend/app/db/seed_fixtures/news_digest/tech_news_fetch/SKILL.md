---
name: tech_news_fetch
description: 抓取过去 24 小时内的 AI 资讯/前沿技术/Agent 框架(harness)/最新技术，返回结构化列表（按发布时间 ≤24h 过滤、URL 去重）。
---

执行本包内的 `fetch.py`，把 stdout 的 JSON 数组作为结构化结果返回。

- 结果条目结构：`{"title","url","source","published_at"}`，`published_at` 为 ISO8601 UTC。
- 已按发布时间 `[now-24h, now]` 过滤；无/不可解析时间戳的条目已丢弃；已按规范化 URL 去重。
- 来源：量子位、极客公园、The Verge(AI)、arXiv(cs.AI)、GitHub Blog、OpenAI/Codex、少数派、Claude Code changelog。
- 时间口径 = 内容发布时间（RSS pubDate / Atom published），不用聚合器提交时间。
- 调用方式：`python fetch.py`，读 stdout 的 JSON 即为结果。
