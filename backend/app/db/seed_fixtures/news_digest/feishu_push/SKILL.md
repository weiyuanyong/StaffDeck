---
name: feishu_push
description: 用飞书「ai-助理」把一条结构化摘要以富文本(post)私聊推送给韦元勇。
---

执行本包内的 `push.py`，把要推送的摘要 JSON 作为第一个命令行参数传入。

输入 JSON 结构：

```json
{"title":"...","sections":[{"name":"AI 资讯","items":[{"title":"...","summary":"...","url":"..."}]}]}
```

- 每栏目渲染为「栏目标题」+ 每条「序号. 标题 — 一句话摘要 + 链接」。
- 调用方式：`python push.py '<上述 JSON>'`。
- 成功 stdout 输出 `{"ok":true,"message_id":"..."}`；失败 stderr 输出原因并返回非零退出码。
