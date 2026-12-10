import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Guided(unittest.TestCase):
    def test_setup_resume_and_conflict(self):
        for client, root in (("codex", ".agents"), ("claude", ".claude")):
            with self.subTest(client=client), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                env = dict(os.environ, HOME=tmp, USERPROFILE=tmp)
                script = Path(__file__).resolve().parents[1] / "guided.py"
                def run(*args):
                    return subprocess.run([sys.executable, "-B", str(script), client, *args],
                                          cwd=home, env=env, capture_output=True, text=True)
                self.assertEqual(run("--dry-run").returncode, 0)
                self.assertFalse((home / root).exists())
                skill = home / root / "skills/whatsapp-assistant/SKILL.md"
                for _ in range(2):
                    result = run()
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('"live": "unverified"', result.stdout)
                    self.assertTrue(skill.is_file())
                skill.write_text("custom", encoding="utf8")
                self.assertNotEqual(run().returncode, 0)
                self.assertEqual(skill.read_text(encoding="utf8"), "custom")
