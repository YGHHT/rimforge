"""rimforge:// deeplink 协议(SJMCL deeplink 对外协作语义,行为参考未复制源码)。

- 安装器注册 `rimforge://` 协议指向 exe;OS 用 deeplink 参数启动(或重启)进程。
- 第二实例发现桌面锁被占:把链接写入 data/deeplink.json 转发后退出。
- 运行中实例由 UI 轮询 take_pending 取走并消费(导入分享码等)。
"""

from __future__ import annotations

import json
import time
import urllib.parse
from pathlib import Path
from typing import Any

PENDING_FILE = "deeplink.json"


def store_pending(data_root: Path, url: str) -> None:
    """记录待消费的 deeplink;同秒内重复转发以最新为准。"""
    data_root = Path(data_root)
    data_root.mkdir(parents=True, exist_ok=True)
    payload = {"ts": time.time(), "url": url}
    (data_root / PENDING_FILE).write_text(json.dumps(payload), encoding="utf-8")


def take_pending(data_root: Path) -> str:
    """取走待消费的 deeplink(读后即删);无效/缺失返回空串。"""
    path = Path(data_root) / PENDING_FILE
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        url = str(payload.get("url") or "")
    except (OSError, ValueError):
        url = ""
    with_open = False
    try:
        path.unlink()
        with_open = True
    except OSError:
        pass
    if not with_open:
        return ""
    return url


def parse(url: str) -> dict[str, Any]:
    """解析 rimforge:// 链接;当前支持 import(分享码/清单文本)动作。"""
    text = str(url or "").strip()
    if not text.lower().startswith("rimforge://"):
        return {"action": None, "url": text}
    body = text[len("rimforge://"):]
    # 先剥 query 再取动作:兼容 rimforge://import?code=xxx 与 rimforge://import/xxx
    main, _, _query = body.partition("?")
    action, _, rest = main.partition("/")
    action = urllib.parse.unquote(action.strip()).strip().lower()
    if action == "import":
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(text).query)
        code = (query.get("code") or [""])[0] or urllib.parse.unquote(rest.strip())
        return {"action": "import", "code": code.strip(), "url": text}
    if action == "page":
        page = urllib.parse.unquote(rest.strip()).strip().lower()
        return {"action": "page", "page": page, "url": text}
    return {"action": None, "url": text}
