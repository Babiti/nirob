# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
"""Read the person's own messages out of chat exports.

Supported: ChatGPT and Claude ``conversations.json`` exports. Only messages the person
sent are read; model replies are skipped, so they can never become entries.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MAX_IMPORT_BYTES = 512 * 1024 * 1024


class ImportFormatError(ValueError):
    pass


def load_json(path: Path) -> Any:
    size = path.stat().st_size
    if size > MAX_IMPORT_BYTES:
        raise ImportFormatError("the file is larger than 512 MB")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def detect(data: Any) -> str:
    if isinstance(data, dict) and data.get("format") == "nirob-ledger":
        return "nirob"
    if isinstance(data, list) and data and isinstance(data[0], dict):
        if "mapping" in data[0]:
            return "chatgpt"
        if "chat_messages" in data[0]:
            return "claude"
    raise ImportFormatError(
        "unrecognised file: expected a NiroB export or a ChatGPT or Claude conversations.json"
    )


def user_messages(data: Any, kind: str) -> list[tuple[str, str]]:
    if kind == "chatgpt":
        return list(_chatgpt(data))
    if kind == "claude":
        return list(_claude(data))
    raise ImportFormatError(f"{kind} files hold no chat messages")


def _chatgpt(data: list) -> Any:
    for conversation in data:
        nodes = (conversation or {}).get("mapping") or {}
        ordered = sorted(
            (n.get("message") for n in nodes.values() if isinstance(n, dict) and n.get("message")),
            key=lambda m: m.get("create_time") or 0,
        )
        for message in ordered:
            if (message.get("author") or {}).get("role") != "user":
                continue
            content = message.get("content") or {}
            if content.get("content_type") not in (None, "text"):
                continue  # skip uploaded files, images and tool results
            parts = [p for p in content.get("parts") or [] if isinstance(p, str)]
            text = "\n".join(parts).strip()
            if text:
                yield "chatgpt", text


def _claude(data: list) -> Any:
    for conversation in data:
        for message in (conversation or {}).get("chat_messages") or []:
            if message.get("sender") != "human":
                continue
            text = message.get("text") or ""
            if not text:
                blocks = message.get("content") or []
                text = "\n".join(
                    b.get("text", "")
                    for b in blocks
                    if isinstance(b, dict) and b.get("type") == "text"
                )
            text = text.strip()
            if text:
                yield "claude", text
