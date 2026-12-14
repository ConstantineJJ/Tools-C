import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_plugin import build


@unittest.skipUnless((ROOT / ".git").exists(), "git archive requires a checkout")
class BuildTests(unittest.TestCase):
    def test_packages(self):
        manifest = json.loads(subprocess.check_output(["git", "show", "HEAD:manifest.json"], cwd=ROOT))
        with tempfile.TemporaryDirectory() as work:
            for target in ("codex", "claude"):
                path = build(target, work)
                self.assertIn(manifest["version"], path.name)
                with ZipFile(path) as archive:
                    names = archive.namelist()
                    self.assertFalse(any(n.startswith(("dist/", ".local/", "reports/", "tasks/"))
                                         or n.endswith(".app.json") for n in names))
                    actual = {n for n in names if n.startswith("skills/") and n.endswith("/SKILL.md")}
                    expected = {s["path"] for s in manifest["skills"]} if target == "claude" else {"skills/tools-c/SKILL.md"}
                    self.assertEqual(actual, expected)
                    for name in actual:
                        front = archive.read(name).decode().split("---", 2)[1]
                        for line in front.splitlines():
                            if line.startswith("description: "):
                                value = line.split(": ", 1)[1]
                                if value.startswith('"'):
                                    self.assertTrue(json.loads(value))
                                else:
                                    self.assertNotIn(": ", value)
                                    self.assertNotIn(" #", value)
                    metadata = json.loads(archive.read(f".{target}-plugin/plugin.json"))
                    self.assertEqual(metadata["version"], manifest["version"])
                    self.assertEqual(metadata["name"], "tools-c")
