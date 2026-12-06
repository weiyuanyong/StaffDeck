---
name: wechat_publish
description: 把结构化摘要发布到公众号草稿箱（正文纯文本 URL + 品牌封面 + 阅读原文汇总页）。
---

执行本包内的 `publish.py`，把要发布的摘要 JSON 作为第一个命令行参数传入。

输入 JSON 结构（与 feishu_push 相同）：

```json
{"title":"...","sections":[{"name":"AI 资讯","items":[{"title":"...","summary":"...","url":"..."}]}]}
```

- 自动完成：写草稿（标题 `【AI 资讯】YYYY/MM/DD`，正文纯文本 URL）→ 生成品牌封面 → 生成可点链接汇总页并部署到 www.youzhi.tech → 换封面 → 设「阅读原文」指向汇总页。
- 调用方式：`python publish.py '<上述 JSON>'`。
- 成功 stdout 输出 `{"ok":true,"draft_media_id":"...","summary_url":"...","date":"..."}`；失败 stderr 输出原因并返回非零退出码。
- 最后一步「预览/发布」需人工在公众号后台操作（个人订阅号发布接口已回收）。


## Failure and recovery contract
- Always execute publish.py; never substitute a direct draft/add call.
- Assets are prepared before creating a draft. Success requires cover and source URL readback verification.
- On nonzero exit or ok=false, report failure, not publication success.
- If draft_media_id is returned on failure, retry with the SAME digest and `--draft-media-id <id>`; never create another draft for this retry.
- If creation times out without a media ID, stop and inspect the draft box before retrying: the server may already have created it.
