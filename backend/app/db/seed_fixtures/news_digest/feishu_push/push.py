"""feishu_push：把结构化摘要以飞书 post 富文本推送到指定 open_id。

纯逻辑（可单测）：build_post_content。
main()：取 tenant_access_token → 发 post 消息。
密钥通过环境变量注入（FEISHU_APP_SECRET），提交版不含明文。
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request

APP_ID = os.environ.get("FEISHU_APP_ID", "cli_ab83371939f85bb5")
APP_SECRET = os.environ.get("FEISHU_APP_SECRET", "")
RECEIVE_ID = os.environ.get("FEISHU_RECEIVE_ID", "ou_811d0964c463731ddaf7277df56cfb10")

TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
SEND_URL = "https://open.feishu.cn/open-apis/im/v1/messages"


def build_post_content(digest: dict) -> dict:
    """构造飞书 post 内容：每个栏目一个标题段 + 每条一个「文本 + 链接」段。"""
    title = digest.get("title", "")
    content = []
    for section in digest.get("sections", []):
        name = section.get("name", "")
        content.append([{"tag": "text", "text": f"【{name}】"}])
        for j, item in enumerate(section.get("items", []), start=1):
            text = f"{j}. {item.get('title', '')} — {item.get('summary', '')}"
            content.append(
                [
                    {"tag": "text", "text": text},
                    {"tag": "a", "text": "🔗", "href": item.get("url", "")},
                ]
            )
    return {"zh_cn": {"title": title, "content": content}}


def get_tenant_access_token(app_id: str, app_secret: str) -> str:
    body = json.dumps({"app_id": app_id, "app_secret": app_secret}).encode("utf-8")
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/json; charset=utf-8"}
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("code") != 0:
        raise RuntimeError(f"token error: {data.get('code')} {data.get('msg')}")
    return data["tenant_access_token"]


def send_post(token: str, receive_id: str, post_content: dict) -> str:
    body = {
        "receive_id": receive_id,
        "msg_type": "post",
        "content": json.dumps(post_content, ensure_ascii=False),
    }
    req = urllib.request.Request(
        SEND_URL + "?receive_id_type=open_id",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {token}",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("code") != 0:
        raise RuntimeError(f"send error: {data.get('code')} {data.get('msg')}")
    return data.get("data", {}).get("message_id", "")


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print(json.dumps({"ok": False, "error": "缺少摘要参数"}, ensure_ascii=False), file=sys.stderr)
        return 1
    if not APP_SECRET:
        print(json.dumps({"ok": False, "error": "未注入 FEISHU_APP_SECRET"}, ensure_ascii=False), file=sys.stderr)
        return 1
    try:
        digest = json.loads(argv[0])
        token = get_tenant_access_token(APP_ID, APP_SECRET)
        message_id = send_post(token, RECEIVE_ID, build_post_content(digest))
        print(json.dumps({"ok": True, "message_id": message_id}, ensure_ascii=False))
        return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
