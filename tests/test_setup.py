import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import setup  # noqa: E402
import setup_antigravity  # noqa: E402


class TestSetupInstallers(unittest.TestCase):
    def test_install_antigravity_preserves_existing_servers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / ".gemini" / "config"
            cfg.mkdir(parents=True)
            (cfg / "mcp_config.json").write_text(
                json.dumps({"mcpServers": {"other": {"command": "node"}}}),
                encoding="utf-8",
            )

            setup.install_antigravity(home_dir=home, project_dir=PROJECT_DIR)

            parsed = json.loads((cfg / "mcp_config.json").read_text(encoding="utf-8"))
            self.assertIn("other", parsed["mcpServers"])
            self.assertIn("tg-uved", parsed["mcpServers"])

            agents_text = (cfg / "plugins" / "tg-uved" / "rules" / "AGENTS.md").read_text(
                encoding="utf-8"
            )
            self.assertNotIn("{{TG_NOTIFY_PATH}}", agents_text)
            self.assertIn("tg_notify.py", agents_text)

    def test_install_claude_preserves_config_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude").mkdir(parents=True)
            (home / ".claude.json").write_text(
                json.dumps({"mcpServers": {"keep": {"command": "echo"}}}),
                encoding="utf-8",
            )
            (home / ".claude" / "CLAUDE.md").write_text(
                "# My Rules\n\nAlways write tests.\n",
                encoding="utf-8",
            )

            setup.install_claude(home_dir=home, project_dir=PROJECT_DIR)
            setup.install_claude(home_dir=home, project_dir=PROJECT_DIR)

            parsed = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
            self.assertIn("keep", parsed["mcpServers"])
            self.assertIn("tg-uved", parsed["mcpServers"])

            claude_md = (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn("# My Rules", claude_md)
            self.assertEqual(claude_md.count(setup.MD_START), 1)

    def test_install_codex_preserves_toml_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            codex_dir = home / ".codex"
            codex_dir.mkdir(parents=True)
            (codex_dir / "config.toml").write_text(
                'model = "gpt-5"\n\n[mcp_servers.other]\ncommand = "npx"\n',
                encoding="utf-8",
            )
            (codex_dir / "AGENTS.md").write_text("# Global\n", encoding="utf-8")

            setup.install_codex(home_dir=home, project_dir=PROJECT_DIR)
            setup.install_codex(home_dir=home, project_dir=PROJECT_DIR)

            toml_text = (codex_dir / "config.toml").read_text(encoding="utf-8")
            self.assertIn('model = "gpt-5"', toml_text)
            self.assertIn("[mcp_servers.other]", toml_text)
            self.assertEqual(toml_text.count("[mcp_servers.tg-uved]"), 1)

            agents_text = (codex_dir / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("# Global", agents_text)
            self.assertEqual(agents_text.count(setup.MD_START), 1)

    def test_detect_targets_and_cli_all(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude").mkdir()
            (home / ".codex").mkdir()
            self.assertEqual(setup.detect_targets(home), ["claude", "codex"])

            rc = setup.main(["--home-dir", str(home), "--target", "all"])
            self.assertEqual(rc, 0)
            self.assertTrue((home / ".gemini" / "config" / "mcp_config.json").is_file())
            self.assertTrue((home / ".claude.json").is_file())
            self.assertTrue((home / ".codex" / "config.toml").is_file())

    def test_setup_antigravity_wrapper_dry_run(self) -> None:
        rc = setup_antigravity.main(["--dry-run"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
