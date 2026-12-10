import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Installer(unittest.TestCase):
    def test_clean_install(self):
        script = Path(__file__).resolve().parents[1] / "install.py"
        for client in ("claude", "codex"):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "custom skills"
                call = [sys.executable, str(script), client, "--skills-dir", str(path)]
                subprocess.run(call + ["--dry-run"], check=True)
                self.assertFalse(path.exists())
                subprocess.run(call, check=True)
                skill = path / "whatsapp-assistant"
                self.assertTrue((skill / "SKILL.md").is_file())
                subprocess.run([sys.executable, str(skill / "scripts/assistant.py"), "check"], check=True)
                self.assertNotEqual(subprocess.run(call).returncode, 0)
