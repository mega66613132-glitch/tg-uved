"""Юнит-тесты для tg_notify.py и mcp_server.py."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import mcp_server  # noqa: E402
import tg_notify  # noqa: E402


class TestConfigAndFormatting(unittest.TestCase):
    def test_load_env_file_parses_quotes_and_comments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(
                '# comment\nTG_BOT_TOKEN="123:abc"\nTG_CHAT_ID=\'999\'\nEMPTY=\n',
                encoding="utf-8",
            )
            parsed = tg_notify.load_env_file(env_file)
            self.assertEqual(parsed["TG_BOT_TOKEN"], "123:abc")
            self.assertEqual(parsed["TG_CHAT_ID"], "999")
            self.assertEqual(parsed["EMPTY"], "")

    def test_get_config_prefers_environment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("TG_BOT_TOKEN=file_tok\nTG_CHAT_ID=file_chat\n", encoding="utf-8")
            with patch.dict(os.environ, {"TG_BOT_TOKEN": "env_tok", "TG_CHAT_ID": "env_chat"}):
                token, chat_id = tg_notify.get_config(env_path=env_file)
                self.assertEqual((token, chat_id), ("env_tok", "env_chat"))

    def test_get_config_raises_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(tg_notify.ConfigError):
                    tg_notify.get_config(env_path=env_file)

    def test_format_message_escapes_html(self) -> None:
        formatted = tg_notify.format_message("a < b & c > d", title="Test <Title>", level="success")
        self.assertIn("✅ <b>Test &lt;Title&gt;</b>", formatted)
        self.assertIn("a &lt; b &amp; c &gt; d", formatted)

    def test_split_text_respects_limit(self) -> None:
        text = "line1\nline2\nline3\nline4"
        chunks = tg_notify.split_text(text, limit=12)
        self.assertTrue(all(len(c) <= 12 for c in chunks))
        self.assertEqual("\n".join(chunks), text)


class TestTelegramRequests(unittest.TestCase):
    def test_send_notification_posts_to_telegram(self) -> None:
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"ok": True, "result": {"message_id": 1}}).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp

        with patch.dict(os.environ, {"TG_BOT_TOKEN": "tok", "TG_CHAT_ID": "42"}):
            with patch("urllib.request.urlopen", return_value=mock_resp) as mock_open:
                res = tg_notify.send_notification("Готово", title="Сборка", level="success", silent=True)

        self.assertEqual(len(res), 1)
        req = mock_open.call_args[0][0]
        self.assertEqual(req.full_url, "https://api.telegram.org/bottok/sendMessage")
        payload = json.loads(req.data.decode("utf-8"))
        self.assertEqual(payload["chat_id"], "42")
        self.assertTrue(payload["disable_notification"])
        self.assertIn("Готово", payload["text"])

    def test_send_notification_http_error(self) -> None:
        err = urllib.error.HTTPError(
            url="https://api.telegram.org/bottok/sendMessage",
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=io.BytesIO(b'{"ok":false,"description":"Unauthorized"}'),
        )
        with patch.dict(os.environ, {"TG_BOT_TOKEN": "tok", "TG_CHAT_ID": "42"}):
            with patch("urllib.request.urlopen", side_effect=err):
                with self.assertRaises(tg_notify.TelegramAPIError):
                    tg_notify.send_notification("Привет")

    def test_fetch_chat_ids_deduplicates(self) -> None:
        updates = {
            "ok": True,
            "result": [
                {"message": {"chat": {"id": 100, "type": "private", "username": "alice"}}},
                {"message": {"chat": {"id": 100, "type": "private", "username": "alice"}}},
                {"message": {"chat": {"id": 200, "type": "group", "title": "Team"}}},
            ],
        }
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(updates).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp

        with patch.dict(os.environ, {"TG_BOT_TOKEN": "tok"}):
            with patch("urllib.request.urlopen", return_value=mock_resp):
                chats = tg_notify.fetch_chat_ids()

        self.assertEqual(len(chats), 2)
        self.assertEqual({c["id"] for c in chats}, {100, 200})


class TestMcpServer(unittest.TestCase):
    def test_initialize_and_tools_list(self) -> None:
        init_resp = mcp_server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "tg-uved")

        list_resp = mcp_server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertEqual(names, ["send_telegram_notification"])

    def test_tools_call_success(self) -> None:
        with patch("mcp_server.send_notification", return_value=[{"ok": True}]) as mock_send:
            resp = mcp_server.handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "send_telegram_notification",
                        "arguments": {"message": "Тест", "title": "MCP", "level": "info"},
                    },
                }
            )
        mock_send.assert_called_once_with(message="Тест", title="MCP", level="info", silent=False)
        self.assertFalse(resp["result"]["isError"])

    def test_tools_call_returns_error_on_config_error(self) -> None:
        with patch("mcp_server.send_notification", side_effect=tg_notify.ConfigError("no token")):
            resp = mcp_server.handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "send_telegram_notification", "arguments": {"message": "Тест"}},
                }
            )
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("no token", resp["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
