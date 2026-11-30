#!/usr/bin/env python3
"""Обратно совместимая обёртка для установки tg-uved только в Antigravity."""

from __future__ import annotations

import argparse
from pathlib import Path

from setup import install_antigravity


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Установка MCP-сервера и плагина правил tg-uved в Antigravity."
    )
    parser.add_argument(
        "--gemini-config-dir",
        type=Path,
        default=Path.home() / ".gemini" / "config",
        help="Путь к папке конфигурации Gemini/Antigravity (по умолчанию: ~/.gemini/config).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Проверить действия без записи файлов.",
    )
    args = parser.parse_args(argv)

    project_dir = Path(__file__).resolve().parent
    gemini_config_dir = args.gemini_config_dir.expanduser().resolve()
    # Вычисляем home_dir так, чтобы <home_dir>/.gemini/config == gemini_config_dir если структура стандартная
    if gemini_config_dir.name == "config" and gemini_config_dir.parent.name == ".gemini":
        home_dir = gemini_config_dir.parent.parent
    else:
        home_dir = Path.home()

    mcp_path, plugin_dir = install_antigravity(
        home_dir=home_dir,
        project_dir=project_dir,
        dry_run=args.dry_run,
    )
    prefix = "[DRY-RUN] " if args.dry_run else ""
    print(f"{prefix}MCP-сервер tg-uved прописан в: {mcp_path}")
    print(f"{prefix}Плагин правил установлен в: {plugin_dir}")
    print("Перезапустите Antigravity (или обновите MCP-серверы), чтобы инструмент send_telegram_notification стал доступен.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
