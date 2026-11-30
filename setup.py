#!/usr/bin/env python3
"""Универсальный установщик MCP-сервера и правил tg-uved для Antigravity, Claude Code и Codex."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

MD_START = "<!-- tg-uved:start -->"
MD_END = "<!-- tg-uved:end -->"
TOML_START = "# >>> tg-uved:start"
TOML_END = "# <<< tg-uved:end"

SUPPORTED_TARGETS = ("antigravity", "claude", "codex")


def _python_command() -> str:
    return Path(sys.executable).resolve().as_posix() if sys.executable else "python"


def _mcp_server_arg(project_dir: Path) -> str:
    return (project_dir / "mcp_server.py").resolve().as_posix()


def _render_rules_markdown(project_dir: Path, include_mcp_note: bool = True) -> str:
    tg_notify_path = str((project_dir / "tg_notify.py").resolve())
    env_path = str((project_dir / ".env").resolve())
    readme_path = str((project_dir / "README.md").resolve())
    mcp_line = (
        "1. **Приоритетно** используй MCP-инструмент `send_telegram_notification` (сервер `tg-uved`).\n"
        if include_mcp_note
        else ""
    )
    cli_num = "2." if include_mcp_note else "1."

    return (
        "# Уведомления в Telegram при долгих задачах\n\n"
        "Когда ты выполняешь долгую, многоэтапную или фоновую задачу "
        "(например, крупный рефакторинг, долгую сборку/прогон тестов, исследование "
        "или серию шагов, занимающих заметное время), отправляй пользователю короткие уведомления в Telegram.\n\n"
        "## Как отправлять\n\n"
        f"{mcp_line}"
        f"{cli_num} Если MCP-сервер недоступен в текущей сессии, используй CLI-скрипт:\n"
        "   ```bash\n"
        f'   python "{tg_notify_path}" "Текст уведомления" --title "Название задачи" --level info\n'
        "   ```\n\n"
        "## Когда отправлять\n\n"
        '- **Старт / ключевой этап** (`level: "progress"`, `silent: true`) — '
        "при запуске действительно долгой задачи или переходе к крупному этапу (не спамь на каждом мелком шаге).\n"
        '- **Успешное завершение** (`level: "success"`) — когда долгая задача полностью выполнена, с кратким итогом.\n'
        '- **Блокер или ошибка** (`level: "warning"` или `"error"`) — '
        "если задача остановилась, упали тесты/сборка или требуется решение пользователя.\n\n"
        f"Если инструмент вернул ошибку отсутствия `TG_BOT_TOKEN` или `TG_CHAT_ID`, не прерывай основную работу — "
        f"просто напомни пользователю заполнить `{env_path}` по инструкции из `{readme_path}`."
    )


def _upsert_marked_block(existing: str, block_body: str, start_marker: str, end_marker: str) -> str:
    new_block = f"{start_marker}\n{block_body.strip()}\n{end_marker}"
    pattern = re.compile(
        rf"{re.escape(start_marker)}.*?{re.escape(end_marker)}",
        flags=re.DOTALL,
    )
    if pattern.search(existing):
        updated = pattern.sub(lambda _: new_block, existing, count=1)
        return updated.rstrip() + "\n"

    stripped = existing.rstrip()
    if not stripped:
        return new_block + "\n"
    return f"{stripped}\n\n{new_block}\n"


def _upsert_json_mcp_server(json_path: Path, project_dir: Path, dry_run: bool) -> Path:
    data: dict[str, Any] = {}
    if json_path.exists():
        raw = json_path.read_text(encoding="utf-8").strip()
        if raw:
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    f"Файл {json_path} содержит невалидный JSON: {exc}. "
                    "Исправьте его вручную перед запуском установки."
                ) from exc
            if not isinstance(data, dict):
                raise RuntimeError(f"Ожидался JSON-объект в {json_path}.")

    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
        data["mcpServers"] = servers
    elif not isinstance(servers, dict):
        raise RuntimeError(f"Поле mcpServers в {json_path} должно быть объектом.")

    servers["tg-uved"] = {
        "command": _python_command(),
        "args": [_mcp_server_arg(project_dir)],
    }

    if not dry_run:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return json_path


def install_antigravity(home_dir: Path, project_dir: Path, dry_run: bool = False) -> list[Path]:
    """Устанавливает MCP-сервер и плагин правил для Antigravity (~/.gemini/config)."""
    config_dir = home_dir / ".gemini" / "config"
    mcp_path = _upsert_json_mcp_server(config_dir / "mcp_config.json", project_dir, dry_run)

    template_dir = project_dir / "antigravity-plugin" / "tg-uved"
    plugin_json_src = template_dir / "plugin.json"
    agents_md_src = template_dir / "rules" / "AGENTS.md"
    if not plugin_json_src.is_file() or not agents_md_src.is_file():
        raise FileNotFoundError(
            f"Не найдены шаблоны плагина в {template_dir}. Проверьте целостность проекта."
        )

    plugin_dir = config_dir / "plugins" / "tg-uved"
    rules_dir = plugin_dir / "rules"
    agents_content = agents_md_src.read_text(encoding="utf-8")
    replacements = {
        "{{TG_NOTIFY_PATH}}": str((project_dir / "tg_notify.py").resolve()),
        "{{ENV_PATH}}": str((project_dir / ".env").resolve()),
        "{{README_PATH}}": str((project_dir / "README.md").resolve()),
    }
    for placeholder, value in replacements.items():
        agents_content = agents_content.replace(placeholder, value)

    if not dry_run:
        rules_dir.mkdir(parents=True, exist_ok=True)
        (plugin_dir / "plugin.json").write_text(
            plugin_json_src.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (rules_dir / "AGENTS.md").write_text(agents_content, encoding="utf-8")

    return [mcp_path, plugin_dir]


def install_claude(home_dir: Path, project_dir: Path, dry_run: bool = False) -> list[Path]:
    """Устанавливает MCP-сервер (~/.claude.json) и глобальное правило (~/.claude/CLAUDE.md) для Claude Code."""
    claude_json = _upsert_json_mcp_server(home_dir / ".claude.json", project_dir, dry_run)
    claude_md = home_dir / ".claude" / "CLAUDE.md"

    existing = claude_md.read_text(encoding="utf-8") if claude_md.is_file() else ""
    updated = _upsert_marked_block(existing, _render_rules_markdown(project_dir), MD_START, MD_END)

    if not dry_run:
        claude_md.parent.mkdir(parents=True, exist_ok=True)
        claude_md.write_text(updated, encoding="utf-8")

    return [claude_json, claude_md]


def install_codex(home_dir: Path, project_dir: Path, dry_run: bool = False) -> list[Path]:
    """Устанавливает MCP-сервер (~/.codex/config.toml) и глобальное правило (~/.codex/AGENTS.md) для Codex."""
    codex_dir = home_dir / ".codex"
    config_toml = codex_dir / "config.toml"
    agents_md = codex_dir / "AGENTS.md"

    toml_block = (
        "[mcp_servers.tg-uved]\n"
        f'command = "{_python_command()}"\n'
        f'args = ["{_mcp_server_arg(project_dir)}"]'
    )
    existing_toml = config_toml.read_text(encoding="utf-8") if config_toml.is_file() else ""

    if TOML_START in existing_toml and TOML_END in existing_toml:
        updated_toml = _upsert_marked_block(existing_toml, toml_block, TOML_START, TOML_END)
    else:
        # Заменяем существующую немаркированную секцию [mcp_servers.tg-uved], если пользователь добавлял её вручную
        sec_pattern = re.compile(
            r"(?ms)^\[mcp_servers\.tg-uved\]\s*\n.*?(?=^\[|\Z)"
        )
        marked = f"{TOML_START}\n{toml_block}\n{TOML_END}"
        if sec_pattern.search(existing_toml):
            updated_toml = sec_pattern.sub(lambda _: marked + "\n", existing_toml, count=1).rstrip() + "\n"
        else:
            updated_toml = _upsert_marked_block(existing_toml, toml_block, TOML_START, TOML_END)

    existing_md = agents_md.read_text(encoding="utf-8") if agents_md.is_file() else ""
    updated_md = _upsert_marked_block(existing_md, _render_rules_markdown(project_dir), MD_START, MD_END)

    if not dry_run:
        codex_dir.mkdir(parents=True, exist_ok=True)
        config_toml.write_text(updated_toml, encoding="utf-8")
        agents_md.write_text(updated_md, encoding="utf-8")

    return [config_toml, agents_md]


def detect_targets(home_dir: Path) -> list[str]:
    """Определяет, какие из поддерживаемых AI-агентов уже имеют папки конфигурации."""
    detected: list[str] = []
    if (home_dir / ".gemini").exists():
        detected.append("antigravity")
    if (home_dir / ".claude").exists() or (home_dir / ".claude.json").exists():
        detected.append("claude")
    if (home_dir / ".codex").exists():
        detected.append("codex")
    return detected or ["antigravity"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Установка MCP-сервера и правил tg-uved для Antigravity, Claude Code и Codex."
    )
    parser.add_argument(
        "--target",
        nargs="+",
        choices=[*SUPPORTED_TARGETS, "all", "auto"],
        default=["auto"],
        help="Целевые агенты: antigravity, claude, codex, all или auto (по умолчанию: auto).",
    )
    parser.add_argument(
        "--home-dir",
        type=Path,
        default=Path.home(),
        help="Домашняя директория пользователя (по умолчанию: ~).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Показать изменения без записи файлов.",
    )
    args = parser.parse_args(argv)

    home_dir = args.home_dir.expanduser().resolve()
    project_dir = Path(__file__).resolve().parent

    targets: list[str] = []
    for item in args.target:
        if item == "all":
            targets.extend(SUPPORTED_TARGETS)
        elif item == "auto":
            targets.extend(detect_targets(home_dir))
        else:
            targets.append(item)
    # Сохраняем порядок без дубликатов
    unique_targets = list(dict.fromkeys(targets))

    installers = {
        "antigravity": ("Antigravity", install_antigravity),
        "claude": ("Claude Code", install_claude),
        "codex": ("Codex CLI", install_codex),
    }

    prefix = "[DRY-RUN] " if args.dry_run else ""
    for key in unique_targets:
        label, fn = installers[key]
        paths = fn(home_dir=home_dir, project_dir=project_dir, dry_run=args.dry_run)
        joined = ", ".join(str(p) for p in paths)
        print(f"{prefix}{label}: настроено ({joined})")

    print("Перезапустите выбранного агента, чтобы инструмент send_telegram_notification стал доступен.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
