"""Public metadata and receipt integrity regressions."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import mcp_runtime as runtime
import qa_gate
import skill_catalog


class IntegrityTests(unittest.TestCase):
    def test_frontmatter(self):
        for path in [*ROOT.glob("skills/*/SKILL.md"), *ROOT.glob("plugins/*/skills/*/SKILL.md")]:
            with self.subTest(path=path):
                data = path.read_text(encoding="utf-8").split("---", 2)[1]
                for line in data.strip().splitlines():
                    if not line.startswith(("name: ", "description: ")):
                        continue
                    key, value = line.split(": ", 1)
                    if value.startswith('"'):
                        self.assertEqual(json.loads(value), skill_catalog._header(path)[0][key])
                    else:
                        self.assertNotIn(": ", value)
                        self.assertNotIn(" #", value)
                        self.assertNotIn(value[0], "[{&*!|>'%@`")
        try:
            import yaml
        except ImportError:
            return
        for path in ROOT.glob("skills/*/SKILL.md"):
            header = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])
            self.assertEqual(header["description"], skill_catalog._header(path)[0]["description"])
