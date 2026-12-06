"""wechat_publish：把结构化摘要发布到公众号草稿箱（正文纯文本 URL + 品牌封面 + 阅读原文汇总页）。

纯逻辑（可单测）：derive_date / build_markdown / build_items / _hostname。
main()：写草稿 → 生成封面 → 生成汇总页并部署 → 换封面 → 设阅读原文。
封面/汇总页/换封面/设阅读原文委托给 devops 脚本（用根 .venv python 跑，读 .env.dev）。
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(r"D:\mingjia\git\mingjia-ai")
ENV_DEV = REPO_ROOT / "apps" / "mingjia" / "backend" / "env" / ".env.dev"
COVER_DIR = REPO_ROOT / "devops" / "digital-employees" / "wechat-cover"
SUMMARY_DIR = REPO_ROOT / "devops" / "digital-employees" / "wechat-summary"
ROOT_PY = str(REPO_ROOT / ".venv" / "Scripts" / "python.exe")
DRAFT_URL = "http://mingjia.youzhi.tech/api/v1/wxmp/wechat/draft/add"


def _load_env_dev() -> dict:
    """解析 .env.dev 里的 `KEY = VALUE` 行。"""
    if not ENV_DEV.exists():
        return {}
    out = {}
    for line in ENV_DEV.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def derive_date(digest: dict, now: datetime.datetime | None = None) -> str:
    """从 digest.title 提取 YYYY/MM/DD；无则用今天（本地时区）。返回 'YYYY/MM/DD'。"""
    title = str(digest.get("title") or "")
    m = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", title)
    if m:
        y, mo, d = (int(m.group(i)) for i in (1, 2, 3))
        return f"{y:04d}/{mo:02d}/{d:02d}"
    now = now or datetime.datetime.now()
    return f"{now.year:04d}/{now.month:02d}/{now.day:02d}"


def _hostname(url: str) -> str:
    return (urllib.parse.urlsplit((url or "").strip()).netloc or "").lower()


def build_markdown(digest: dict) -> str:
    """正文 Markdown：首栏无标题（文章标题已覆盖），后续栏 `## 【name】`；每条「加粗标题 — 摘要 + 纯文本 URL」。"""
    blocks: list[str] = []
    for si, section in enumerate(digest.get("sections", [])):
        name = str(section.get("name") or "").strip()
        if si > 0 and name:
            blocks.append(f"## 【{name}】")
        for j, item in enumerate(section.get("items", []), start=1):
            title = (item.get("title") or "").strip()
            summary = (item.get("summary") or "").strip()
            url = (item.get("url") or "").strip()
            text = f"**{j}. {title}**" + (f" — {summary}" if summary else "")
            lines = [text]
            if url:
                lines.append(f"🔗 {url}")
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_items(digest: dict, date: str) -> dict:
    """汇总页 items.json 结构：{date, sections:[{name, items:[{title,url,desc,source}]}]}。"""
    sections = []
    for section in digest.get("sections", []):
        items = []
        for item in section.get("items", []):
            url = (item.get("url") or "").strip()
            items.append(
                {
                    "title": (item.get("title") or "").strip(),
                    "url": url,
                    "desc": (item.get("summary") or "").strip(),
                    "source": _hostname(url),
                }
            )
        sections.append({"name": (section.get("name") or "").strip(), "items": items})
    return {"date": date, "sections": sections}


def _write_draft(title: str, markdown: str, internal_token: str) -> str:
    """写草稿到 mingjia 后端，返回 media_id。"""
    body = json.dumps(
        {"title": title, "content": markdown, "cover_media_id": ""}, ensure_ascii=False
    ).encode("utf-8")
    req = urllib.request.Request(
        DRAFT_URL,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Internal-Token": internal_token,
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    data = payload.get("data") or {}
    media_id = data.get("media_id") or ""
    if payload.get("code") != 0 or not media_id:
        raise RuntimeError(f"写草稿失败: {payload}")
    return media_id


def _run(argv: list[str], timeout: int = 180) -> str:
    """跑一个 devops 脚本，返回 stdout；非零退出抛错（带 stderr）。"""
    proc = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(
            f"子进程失败({proc.returncode}): {' '.join(argv)}\n{proc.stderr[-800:]}"
        )
    return proc.stdout


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print(json.dumps({"ok": False, "error": "缺少摘要参数"}, ensure_ascii=False), file=sys.stderr)
        return 1
    media_id = ""
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("digest")
        parser.add_argument("--draft-media-id", default="")
        args = parser.parse_args(argv)
        media_id = args.draft_media_id
        digest = json.loads(args.digest)
        env = _load_env_dev()
        internal_token = env.get("WECHAT_DRAFT_INTERNAL_TOKEN", "")
        if not internal_token:
            raise RuntimeError("未在 .env.dev 找到 WECHAT_DRAFT_INTERNAL_TOKEN")

        date = derive_date(digest)
        title = f"【AI 资讯】{date}"

        with tempfile.TemporaryDirectory(prefix="wechat-publish-") as workdir:
            workdir = Path(workdir)

            # 2) 封面（Playwright 需根 .venv）
            cover_png = workdir / "cover.png"
            _run([ROOT_PY, str(COVER_DIR / "generate_cover.py"), "--date", date, "--out", str(cover_png)])

            # 3) 汇总页（渲染 + scp 部署）
            items_json = workdir / "items.json"
            items_json.write_text(json.dumps(build_items(digest, date), ensure_ascii=False), encoding="utf-8")
            out = _run([ROOT_PY, str(SUMMARY_DIR / "generate_summary.py"), "--items", str(items_json), "--deploy"])
            m = re.search(r"deployed:\s*(\S+)", out)
            if not m:
                raise RuntimeError(f"汇总页部署未返回 URL: {out[-300:]}")
            summary_url = m.group(1).strip()

            if not media_id:
                media_id = _write_draft(title, build_markdown(digest), internal_token)

            # 4) 换封面（保留 content_source_url）
            _run([ROOT_PY, str(COVER_DIR / "set_cover.py"), "--image", str(cover_png), "--draft-media-id", media_id])

            # 5) 设阅读原文
            _run([ROOT_PY, str(SUMMARY_DIR / "set_source_url.py"), "--draft-media-id", media_id, "--url", summary_url])

        print(
            json.dumps(
                {"ok": True, "draft_media_id": media_id, "summary_url": summary_url, "date": date},
                ensure_ascii=False,
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc), "draft_media_id": media_id, "resume_required": bool(media_id)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
