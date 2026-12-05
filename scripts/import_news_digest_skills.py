"""创建「AI 资讯摘要员」员工 + 三个 general_skill + 每天 08:30 定时任务。

用法（在 backend 目录下用 venv python 运行）：
    cd apps/digital-employees/backend
    .venv/Scripts/python.exe ../scripts/import_news_digest_skills.py

前置：CLI 已登录（staffdeck auth login，默认 local profile，admin/admin）。
幂等：员工按名称查重复用（persona_prompt 每次更新）；skill 按 slug 走 import（后端更新已存在项）；
      定时任务按 title 查重复用（prompt 每次更新）。

密钥：feishu_push 的 app_secret 在导入时内联进 DB 中的 push.py（提交版仍是环境变量占位，不含明文）。
      来源优先级：环境变量 FEISHU_APP_SECRET > 外层 devops/digital-employees/digital-employees-service.ps1。
"""

from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "backend")
FIXTURES = os.path.join(BACKEND, "app", "db", "seed_fixtures", "news_digest")
OUTER_PS1 = os.path.join(
    HERE, "..", "..", "..", "devops", "digital-employees", "digital-employees-service.ps1"
)

from staffdeck.client import StaffDeck  # noqa: E402
from staffdeck.profiles import ProfileStore  # noqa: E402

AGENT_NAME = "AI 资讯摘要员"
TASK_TITLE = "每日 AI 资讯摘要"
AGENT_PERSONA = (
    "你是「AI 资讯摘要员」，每天定时抓取过去 24 小时内的 AI 资讯、前沿技术、Agent 框架(harness)、最新技术，"
    "整理成结构化摘要并通过飞书推送。职责："
    "1) 调用 tech_news_fetch 技能抓取过去24小时内容，失败则重试1次；"
    "2) 把结果按四个栏目归类（AI 资讯 / 前沿技术 / Harness 框架 / 最新技术），每栏3~5条；"
    "3) 每条含标题、一句话摘要、原始链接；"
    "4) 严格只保留发布时间在24小时内、无时间戳丢弃、URL 去重；"
    "5) 组装成 JSON {title, sections:[{name, items:[{title,summary,url}]}]}，调用 feishu_push 技能推送给韦元勇；"
    "6) 再用同一份 JSON 调用 wechat_publish 技能，发布到公众号草稿箱（自动生成品牌封面与阅读原文汇总页）；"
    "7) 若最终抓取失败，用 feishu_push 推送「今日摘要生成失败：<原因>」，此时不调用 wechat_publish。"
)
TASK_PROMPT = (
    "调用 tech_news_fetch 抓取过去24小时内容；失败则重试1次。"
    "成功后按四栏目（AI资讯 / 前沿技术 / Harness框架 / 最新技术）各3~5条总结，每条含标题、一句话摘要、链接。"
    "组装成 {title, sections:[{name, items:[{title,summary,url}]}]}，先调用 feishu_push 推送，"
    "再用同一份 JSON 调用 wechat_publish 发布到公众号草稿箱。"
    "若抓取仍失败，用 feishu_push 推送「今日摘要生成失败：<原因>」，且不调用 wechat_publish。"
)


def read(pkg: str, path: str) -> str:
    with open(os.path.join(FIXTURES, pkg, path), encoding="utf-8") as f:
        return f.read()


def _load_feishu_secret() -> str:
    env = os.environ.get("FEISHU_APP_SECRET", "").strip()
    if env:
        return env
    try:
        text = open(OUTER_PS1, encoding="utf-8").read()
        m = re.search(r"FeishuAppSecret\s*=\s*'([^']+)'", text)
        if m:
            return m.group(1).strip()
    except OSError:
        pass
    return ""


def _inject_secret(push_py: str, secret: str) -> str:
    if not secret:
        return push_py
    return push_py.replace('os.environ.get("FEISHU_APP_SECRET", "")', json.dumps(secret))


def skill_body(slug: str, name: str, description: str, files: list[tuple[str, str]]) -> dict:
    return {
        "name": name,
        "slug": slug,
        "description": description,
        "status": "published",
        "files": [{"path": p, "content": c} for p, c in files],
    }


def _list_items(data) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("agents", "items", "scheduled_tasks", "data"):
            v = data.get(key)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                inner = _list_items(v)
                if inner:
                    return inner
    return []


def main() -> int:
    profile = ProfileStore("local").load()
    if not profile:
        print("未登录：请先 `staffdeck auth login`", file=sys.stderr)
        return 1
    secret = _load_feishu_secret()
    print(f"[secret] {'已从环境变量/ps1 读取（长度 ' + str(len(secret)) + '）' if secret else '未找到！推送会失败'}")

    with StaffDeck(base_url=profile["base_url"], api_key=profile["api_key"]) as client:
        # 1) 员工（查重复用）
        agent_id = None
        for a in _list_items(client.agents.list().data):
            if isinstance(a, dict) and a.get("name") == AGENT_NAME:
                agent_id = a.get("id")
        if agent_id:
            print(f"[agent] 复用已存在: {agent_id}，更新 persona_prompt")
            etag = client.agents.get(agent_id).etag or ""
            r = client.agents.update(agent_id, {"persona_prompt": AGENT_PERSONA}, if_match=etag)
            print(f"[agent] 更新 persona: status={r.status_code}")
        else:
            r = client.agents.create(
                {
                    "name": AGENT_NAME,
                    "source_mode": "blank",
                    "description": "每天 08:30 抓取过去24h的AI资讯/前沿技术/Agent框架(harness)/最新技术，总结后经飞书推送并发布公众号草稿",
                    "persona_prompt": AGENT_PERSONA,
                }
            )
            agent_id = (r.data or {}).get("id")
            print(f"[agent] 新建: {agent_id} (status={r.status_code})")
        if not agent_id:
            print("创建员工失败", file=sys.stderr)
            return 1

        # 2) 两个 general_skill（幂等：slug 存在则后端更新）
        push_py = _inject_secret(read("feishu_push", "push.py"), secret)
        for slug, name, desc, files in [
            (
                "tech_news_fetch",
                "tech_news_fetch",
                "抓取过去24小时的AI资讯/前沿技术/Agent框架(harness)/最新技术，≤24h过滤+URL去重",
                [("SKILL.md", read("tech_news_fetch", "SKILL.md")), ("fetch.py", read("tech_news_fetch", "fetch.py"))],
            ),
            (
                "feishu_push",
                "feishu_push",
                "用飞书「ai-助理」把结构化摘要以post富文本私聊推送给韦元勇",
                [("SKILL.md", read("feishu_push", "SKILL.md")), ("push.py", push_py)],
            ),
            (
                "wechat_publish",
                "wechat_publish",
                "把结构化摘要发布到公众号草稿箱（正文纯文本URL+品牌封面+阅读原文汇总页）",
                [
                    ("SKILL.md", read("wechat_publish", "SKILL.md")),
                    ("publish.py", read("wechat_publish", "publish.py")),
                ],
            ),
        ]:
            r = client.skills.create(agent_id, skill_body(slug, name, desc, files))
            d = r.data or {}
            print(f"[skill] {slug}: status={r.status_code} id={d.get('id') or d.get('slug')}")

        # 3) 定时任务（幂等：按 title 查重）
        existing_task = None
        for t in _list_items(client.scheduled_tasks.list(agent_id).data):
            if isinstance(t, dict) and t.get("title") == TASK_TITLE:
                existing_task = t.get("id")
        if existing_task:
            print(f"[task] 已存在，更新 prompt: {existing_task}")
            r = client.scheduled_tasks.update(agent_id, existing_task, {"prompt": TASK_PROMPT})
            print(f"[task] 更新 prompt: status={r.status_code}")
        else:
            r = client.scheduled_tasks.create(
                agent_id,
                {
                    "title": TASK_TITLE,
                    "prompt": TASK_PROMPT,
                    "schedule_type": "daily",
                    "schedule": {"time": "08:30"},
                    "timezone": "Asia/Shanghai",
                    "misfire_policy": "coalesce",
                    "status": "active",
                },
            )
            d = r.data or {}
            print(f"[task] status={r.status_code} id={d.get('id')} next_run_at={d.get('next_run_at')}")

    print(f"\nAGENT_ID={agent_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
