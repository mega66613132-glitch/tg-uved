<div align="center">

# 🤖 TG_UVED — Telegram-уведомления для Antigravity

**Лёгкий CLI-инструмент и stdio MCP-сервер для отправки уведомлений в Telegram от AI-агента — без единой внешней зависимости.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-0%20(stdlib%20only)-2ea44f?style=for-the-badge)](#)
[![MCP Server](https://img.shields.io/badge/MCP-stdio%20server-7c3aed?style=for-the-badge)](#возможности)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

</div>

---

## ✨ Зачем это нужно

Когда AI-агент (например, **Antigravity**) выполняет долгую задачу — крупный рефакторинг, сборку, прогон тестов или фоновое исследование — не нужно постоянно смотреть в экран. Агент сам пришлёт тебе короткое сообщение в Telegram:

- ⏳ **Этап / прогресс** (можно без звука `--silent`)
- ✅ **Успешное завершение** с кратким итогом
- ⚠️ **Предупреждение или блокер**, когда требуется твоё решение
- ❌ **Ошибка** при падении сборки или тестов
- ℹ️ **Информационное сообщение**

## 🚀 Возможности

- **Ноль внешних зависимостей** — работает на чистой стандартной библиотеке Python 3 (`urllib`, `json`, `html`, `argparse`). Не нужен `pip install`.
- **Готовый MCP-сервер (`mcp_server.py`)** — предоставляет агенту инструмент `send_telegram_notification`.
- **Глобальное правило для Antigravity** — учит агента автоматически уведомлять о важных этапах долгих задач.
- **Автоустановщик (`setup_antigravity.py`)** — сам аккуратно прописывает MCP-сервер в `~/.gemini/config/mcp_config.json` (не затирая другие серверы) и устанавливает плагин правил.
- **Безопасное форматирование и авторазбиение** — экранирует HTML и разбивает длинные тексты (> 4000 символов) на несколько сообщений.

---

## ⚡ Быстрый старт через Antigravity (1 минута)

1. **Склонируй репозиторий** в постоянную папку (не удаляй и не перемещай её после настройки — из неё будет запускаться MCP-сервер):
   ```bash
   git clone https://github.com/mega66613132-glitch/tg-uved.git
   ```
2. **Открой папку `tg-uved` в Antigravity**.
3. **Напиши агенту в чат:**
   > *«Помоги настроить такого же Telegram-бота и подключить его к Antigravity по инструкции в этой папке»*
4. Агент сам проверит Python, подскажет, как создать бота у `@BotFather`, узнает твой `chat_id`, проверит отправку и всё подключит.

---

## 🛠 Ручная настройка (2 минуты)

<details>
<summary><b>Пошаговая инструкция (нажмите, чтобы развернуть)</b></summary>

### 1. Создай бота в Telegram
- Открой [@BotFather](https://t.me/BotFather) и отправь команду `/newbot`.
- Придумай имя и username бота (должен заканчиваться на `bot`).
- Скопируй выданный **токен**.

### 2. Создай файл `.env`
Скопируй `.env.example` в `.env` и вставь свой токен:
```env
TG_BOT_TOKEN=123456789:ABCdef...
TG_CHAT_ID=
```

### 3. Узнай свой `chat_id`
- Найди своего нового бота в Telegram и нажми **Start** (`/start`).
- Выполни в папке проекта:
  ```bash
  python tg_notify.py --get-chat-id
  ```
- Впиши полученный `chat_id` в `.env` в поле `TG_CHAT_ID`.

### 4. Проверь отправку
```bash
python tg_notify.py "Привет! Бот успешно настроен." --title "TG_UVED" --level success
```

### 5. Подключи к Antigravity
```bash
python setup_antigravity.py
```
*(Для предварительной проверки без записи файлов можно добавить флаг `--dry-run`.)*

После этого **перезапусти Antigravity** — инструмент `send_telegram_notification` и глобальное правило уведомлений станут доступны во всех проектах.

</details>

---

## 💬 Примеры использования из CLI

```bash
# Уведомление об успешном завершении
python tg_notify.py "Сборка завершена без ошибок" --title "Backend" --level success

# Тихое уведомление о промежуточном этапе
python tg_notify.py "Шаг 2 из 4 выполнен" --title "Миграция" --level progress --silent

# Уведомление об ошибке
python tg_notify.py "Упали 2 интеграционных теста" --title "CI" --level error
```

Доступные уровни (`--level`): `info`, `progress`, `success`, `warning`, `error`.

---

## 📁 Структура проекта

```text
tg-uved/
├── tg_notify.py                 # CLI-утилита и модуль отправки в Telegram API
├── mcp_server.py                # stdio MCP-сервер (инструмент send_telegram_notification)
├── setup_antigravity.py         # Автоустановщик MCP-конфига и плагина правил
├── SETUP_FOR_ANTIGRAVITY.md     # Подробный гайд для AI-агента Antigravity
├── .env.example                 # Шаблон конфигурации (токен и chat_id)
├── .gemini/
│   └── GEMINI.md                # Контекст для автозапуска настройки в Antigravity
├── antigravity-plugin/
│   └── tg-uved/                 # Шаблон глобального плагина правил для Antigravity
├── tests/
│   └── test_tg_notify.py        # Юнит-тесты (unittest)
└── LICENSE                      # Лицензия MIT
```

## 🧪 Запуск тестов

```bash
python -m unittest discover -s tests -v
```

## 📄 Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
