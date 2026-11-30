#!/usr/bin/env python3
"""Автоматическая регистрация MCP-сервера tg-uved и плагина правил в Antigravity (~/.gemini/config)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def install_mcp_config(
    gemini_config_dir: Path,
    project_dir: Path,
    dry_run: bool = False,
) -> Path:
    """Добавляет или обновляет запись tg-uved в mcp_config.json без потери других серверов."""
    mcp_config_path = gemini_config_dir / "mcp_config.json"
    data: dict[str, Any] = {}

    if mcp_config_path.exists():
        raw = mcp_config_path.read_text(encoding="utf-8").strip()
        if raw:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    f"Файл {mcp_config_path} содержит невалидный JSON: {exc}. "
                    "Исправьте его вручную перед запуском установки."
                ) from exc
            if not isinstance(data, dict):
                raise RuntimeError(f"Ожидался JSON-объект в {mcp_config_path}.")

    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
        data["mcpServers"] = servers
    elif not isinstance(servers, dict):
        raise RuntimeError(f"Поле mcpServers в {mcp_config_path} должно быть объектом.")

    mcp_server_path = (project_dir / "mcp_server.py").resolve().as_posix()
    python_cmd = Path(sys.executable).resolve().as_posix() if sys.executable else "python"
    servers["tg-uved"] = {
        "command": python_cmd,
        "args": [mcp_server_path],
    }

    if not dry_run:
        mcp_config_path.parent.mkdir(parents=True, exist_ok=True)
        mcp_config_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return mcp_config_path


def install_plugin(
    gemini_config_dir: Path,
    project_dir: Path,
    dry_run: bool = False,
) -> Path:
    """Устанавливает плагин tg-uved с глобальным правилом AGENTS.md."""
    template_dir = project_dir / "antigravity-plugin" / "tg-uved"
    plugin_json_src = template_dir / "plugin.json"
    agents_md_src = template_dir / "rules" / "AGENTS.md"

    if not plugin_json_src.is_file() or not agents_md_src.is_file():
        raise FileNotFoundError(
            f"Не найдены шаблоны плагина в {template_dir}. Проверьте целостность архива."
        )

    target_dir = gemini_config_dir / "plugins" / "tg-uved"
    target_rules_dir = target_dir / "rules"

    agents_content = agents_md_src.read_text(encoding="utf-8")
    replacements = {
        "{{TG_NOTIFY_PATH}}": str((project_dir / "tg_notify.py").resolve()),
        "{{ENV_PATH}}": str((project_dir / ".env").resolve()),
        "{{README_PATH}}": str((project_dir / "README.md").resolve()),
    }
    for placeholder, value in replacements.items():
        agents_content = agents_content.replace(placeholder, value)

    if not dry_run:
        target_rules_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "plugin.json").write_text(
            plugin_json_src.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (target_rules_dir / "AGENTS.md").write_text(agents_content, encoding="utf-8")

    return target_dir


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

    mcp_path = install_mcp_config(
        gemini_config_dir=gemini_config_dir,
        project_dir=project_dir,
        dry_run=args.dry_run,
    )
    plugin_dir = install_plugin(
        gemini_config_dir=gemini_config_dir,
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
