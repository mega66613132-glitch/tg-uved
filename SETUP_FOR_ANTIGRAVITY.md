# Пошаговый гайд для агента Antigravity по настройке `tg-uved`

Твоя задача — помочь пользователю за 2–3 минуты поднять собственного Telegram-бота для уведомлений и подключить его к Antigravity (как MCP-сервер `tg-uved` и глобальное правило).

## Что уже есть в этой папке
- `tg_notify.py` — CLI-утилита и Python-модуль без внешних зависимостей (только stdlib Python 3).
- `mcp_server.py` — stdio MCP-сервер с инструментом `send_telegram_notification`.
- `tests/test_tg_notify.py` — юнит-тесты.
- `.env.example` — шаблон конфигурации (`TG_BOT_TOKEN`, `TG_CHAT_ID`).
- `antigravity-plugin/tg-uved/` — шаблоны глобального плагина правил (`plugin.json` и `rules/AGENTS.md`).
- `setup_antigravity.py` — скрипт, который прописывает MCP-сервер в `~/.gemini/config/mcp_config.json` и устанавливает плагин правил в `~/.gemini/config/plugins/tg-uved/`.

---

## Порядок действий (выполняй по шагам)

### Шаг 1. Проверка окружения и тестов
1. Убедись, что в системе установлен Python 3 (`python --version`).
2. Прогони тесты в корне этой папки:
   ```powershell
   python -m unittest discover -s tests
   ```
   (На macOS/Linux команда может быть `python3`).

### Шаг 2. Создание бота в Telegram и файла `.env`
1. Попроси пользователя:
   - Открыть в Telegram бота **@BotFather** (`https://t.me/BotFather`).
   - Отправить команду `/newbot`.
   - Придумать имя бота и username (должен заканчиваться на `bot`).
   - Скопировать выданный **токен** и прислать его или вставить в `.env`.
2. Если `.env` ещё не создан, скопируй `.env.example` в `.env` и запиши туда `TG_BOT_TOKEN=<токен_пользователя>`.
   *(Важно: `.env` уже добавлен в `.gitignore`, не публикуй его содержимое.)*

### Шаг 3. Получение `TG_CHAT_ID`
1. Попроси пользователя открыть созданного бота в Telegram и нажать **Start** (или отправить `/start`).
2. Запусти в терминале:
   ```powershell
   python tg_notify.py --get-chat-id
   ```
3. Возьми полученный `chat_id` и запиши его в `.env` в поле `TG_CHAT_ID=...`.

### Шаг 4. Проверка отправки уведомления
Отправь тестовое сообщение:
```powershell
python tg_notify.py "Привет! Бот успешно настроен." --title "TG_UVED" --level success
```
Убедись, что команда завершилась с кодом 0 и пользователь получил сообщение в Telegram.

### Шаг 5. Подключение к Antigravity (MCP + глобальное правило)
1. Сначала проверь установку в режиме `--dry-run`:
   ```powershell
   python setup_antigravity.py --dry-run
   ```
2. Если всё корректно, выполни установку:
   ```powershell
   python setup_antigravity.py
   ```
   Скрипт аккуратно добавит сервер `tg-uved` в `~/.gemini/config/mcp_config.json` (не удаляя другие серверы) и установит плагин правил в `~/.gemini/config/plugins/tg-uved/`.

### Шаг 6. Завершение
Сообщи пользователю, что всё готово, и попроси его **перезапустить Antigravity** (или обновить список MCP-серверов), чтобы инструмент `send_telegram_notification` стал доступен во всех проектах.
