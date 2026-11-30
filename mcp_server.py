#!/usr/bin/env python3
"""Лёгкий stdio MCP-сервер для отправки уведомлений в Telegram без внешних зависимостей."""

from __future__ import annotations

import json
import sys
from typing import Any

from tg_notify import ConfigError, TelegramAPIError, send_notification

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "tg-uved", "version": "1.0.0"}

TOOLS = [
    {
        "name": "send_telegram_notification",
        "description": (
            "Отправляет уведомление пользователю в Telegram о ходе или результате "
            "выполнения долгой задачи."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "Текст уведомления (поддерживается разбиение длинных сообщений).",
                },
                "title": {
                    "type": "string",
                    "description": "Необязательный заголовок уведомления (например, название проекта или этапа).",
                },
                "level": {
                    "type": "string",
                    "enum": ["info", "progress", "success", "warning", "error"],
                    "default": "info",
                    "description": "Уровень важности уведомления.",
                },
                "silent": {
                    "type": "boolean",
                    "default": False,
                    "description": "Отправить уведомление без звука.",
                },
            },
            "required": ["message"],
        },
    }
]


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_request(request: dict[str, Any]) -> dict[str, Any] | None:
    """Обрабатывает одно JSON-RPC 2.0 сообщение MCP."""
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params") or {}

    if req_id is None:
        return None

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOLS})

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "send_telegram_notification":
            return _jsonrpc_error(req_id, -32601, f"Неизвестный инструмент: {name}")

        try:
            responses = send_notification(
                message=str(args.get("message", "")),
                title=args.get("title"),
                level=str(args.get("level", "info")),
                silent=bool(args.get("silent", False)),
            )
            return _jsonrpc_result(
                req_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": f"Уведомление успешно отправлено в Telegram (частей: {len(responses)}).",
                        }
                    ],
                    "isError": False,
                },
            )
        except (ConfigError, TelegramAPIError, ValueError) as exc:
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": f"Ошибка отправки в Telegram: {exc}"}],
                    "isError": True,
                },
            )

    return _jsonrpc_error(req_id, -32601, f"Метод не поддерживается: {method}")


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            response = _jsonrpc_error(None, -32700, f"Невалидный JSON: {exc}")
        else:
            response = handle_request(request)

        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
