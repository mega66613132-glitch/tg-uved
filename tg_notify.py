#!/usr/bin/env python3
"""Утилита и модуль для отправки уведомлений в Telegram без внешних зависимостей."""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

TELEGRAM_API_BASE = "https://api.telegram.org"
MAX_MESSAGE_LENGTH = 4000
DEFAULT_TIMEOUT = 10

LEVEL_ICONS = {
    "info": "ℹ️",
    "progress": "⏳",
    "success": "✅",
    "warning": "⚠️",
    "error": "❌",
}


class ConfigError(RuntimeError):
    """Ошибка конфигурации Telegram-бота (отсутствует токен или chat_id)."""


class TelegramAPIError(RuntimeError):
    """Ошибка при обращении к Telegram Bot API."""


def load_env_file(env_path: Path) -> dict[str, str]:
    """Читает пары KEY=VALUE из файла .env без внешних библиотек."""
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        if key:
            values[key] = val
    return values


def get_config(
    env_path: Path | None = None,
    require_chat_id: bool = True,
) -> tuple[str, str]:
    """Возвращает (bot_token, chat_id) из окружения или файла .env."""
    default_env = Path(__file__).resolve().parent / ".env"
    file_vars = load_env_file(env_path or default_env)

    token = (os.environ.get("TG_BOT_TOKEN") or file_vars.get("TG_BOT_TOKEN") or "").strip()
    chat_id = (os.environ.get("TG_CHAT_ID") or file_vars.get("TG_CHAT_ID") or "").strip()

    if not token:
        raise ConfigError(
            "Не задан TG_BOT_TOKEN. Укажите его в переменной окружения или в файле .env "
            f"({env_path or default_env})."
        )
    if require_chat_id and not chat_id:
        raise ConfigError(
            "Не задан TG_CHAT_ID. Узнайте его командой `python tg_notify.py --get-chat-id` "
            f"и добавьте в {env_path or default_env}."
        )
    return token, chat_id


def format_message(message: str, title: str | None = None, level: str = "info") -> str:
    """Форматирует уведомление в безопасный HTML для Telegram."""
    normalized_level = level.lower().strip() if level else "info"
    icon = LEVEL_ICONS.get(normalized_level, LEVEL_ICONS["info"])
    escaped_body = html.escape(message.strip())

    if title and title.strip():
        escaped_title = html.escape(title.strip())
        return f"{icon} <b>{escaped_title}</b>\n\n{escaped_body}"
    return f"{icon} {escaped_body}"


def split_text(text: str, limit: int = MAX_MESSAGE_LENGTH) -> list[str]:
    """Разбивает длинный текст на части не длиннее limit символов."""
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, limit)
        if split_at <= 0:
            split_at = limit
        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip("\n")
    return [chunk for chunk in chunks if chunk]


def _telegram_request(
    token: str,
    method: str,
    payload: dict[str, Any] | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Выполняет HTTP-запрос к Telegram Bot API."""
    url = f"{TELEGRAM_API_BASE}/bot{token}/{method}"
    headers = {"Content-Type": "application/json; charset=utf-8"}
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise TelegramAPIError(f"Telegram API вернул HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise TelegramAPIError(f"Ошибка сети при обращении к Telegram API: {exc.reason}") from exc

    parsed = json.loads(raw)
    if not parsed.get("ok"):
        raise TelegramAPIError(f"Ошибка Telegram API: {parsed.get('description', raw)}")
    return parsed


def send_notification(
    message: str,
    title: str | None = None,
    level: str = "info",
    silent: bool = False,
    env_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Отправляет уведомление в Telegram. Возвращает список ответов API."""
    if not message or not message.strip():
        raise ValueError("Текст уведомления не может быть пустым.")

    token, chat_id = get_config(env_path=env_path, require_chat_id=True)
    formatted = format_message(message=message, title=title, level=level)
    chunks = split_text(formatted)

    results: list[dict[str, Any]] = []
    for chunk in chunks:
        payload = {
            "chat_id": chat_id,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_notification": bool(silent),
        }
        results.append(_telegram_request(token=token, method="sendMessage", payload=payload))
    return results


def fetch_chat_ids(env_path: Path | None = None) -> list[dict[str, Any]]:
    """Получает список чатов из последних обновлений бота (getUpdates)."""
    token, _ = get_config(env_path=env_path, require_chat_id=False)
    data = _telegram_request(token=token, method="getUpdates")

    chats: dict[int, dict[str, Any]] = {}
    for update in data.get("result", []):
        msg = update.get("message") or update.get("edited_message") or update.get("channel_post")
        if not msg:
            continue
        chat = msg.get("chat") or {}
        cid = chat.get("id")
        if cid is not None:
            chats[cid] = {
                "id": cid,
                "type": chat.get("type", "unknown"),
                "username": chat.get("username"),
                "title": chat.get("title") or chat.get("first_name"),
            }
    return list(chats.values())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Отправка уведомлений в Telegram.")
    parser.add_argument("message", nargs="?", help="Текст уведомления")
    parser.add_argument("-t", "--title", help="Заголовок уведомления")
    parser.add_argument(
        "-l",
        "--level",
        choices=sorted(LEVEL_ICONS.keys()),
        default="info",
        help="Уровень важности уведомления (по умолчанию: info)",
    )
    parser.add_argument(
        "-s",
        "--silent",
        action="store_true",
        help="Отправить без звука (disable_notification=true)",
    )
    parser.add_argument(
        "--get-chat-id",
        action="store_true",
        help="Показать chat_id пользователей/чатов, писавших боту",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.get_chat_id:
            chats = fetch_chat_ids()
            if not chats:
                print("Обновлений не найдено. Напишите боту /start в Telegram и повторите команду.")
                return 0
            print("Найденные чаты:")
            for chat in chats:
                label = chat.get("username") or chat.get("title") or "без имени"
                print(f"  chat_id={chat['id']} (type={chat['type']}, name={label})")
            return 0

        if not args.message:
            parser.error("Укажите текст сообщения или флаг --get-chat-id.")

        responses = send_notification(
            message=args.message,
            title=args.title,
            level=args.level,
            silent=args.silent,
        )
        print(f"Отправлено сообщений: {len(responses)}")
        return 0
    except (ConfigError, TelegramAPIError, ValueError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
