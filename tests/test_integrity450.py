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

    def test_fingerprints(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for name in ("skills", "docs", "tools", ".tooling", "adapters", "plugins", "tests"):
                shutil.copytree(ROOT / name, root / name)
            shutil.copyfile(ROOT / "manifest.json", root / "manifest.json")
            shutil.copyfile(ROOT / "README.md", root / "README.md")
            before = runtime.fingerprints(root)
            path = "skills/godot-runtime-evidence/SKILL.md"
            with (root / path).open("a", encoding="utf-8") as stream:
                stream.write("\nChange\n")
            after = runtime.fingerprints(root)
            self.assertNotEqual(before["catalog_digest"], after["catalog_digest"])
            self.assertEqual([p for p, h in before["documents"].items() if h != after["documents"][p]], [path])
            self.assertEqual(sum(p.endswith("/SKILL.md") for p in before["documents"]), 34)
            self.assertIn("tools/mcp_runtime.py", before["router_sha256"])

    def test_invalid_png(self):
        with tempfile.TemporaryDirectory() as work:
            image = Path(work) / "fake.png"
            image.write_bytes(b"plain text")
            item = dict(path=image.name, sha256=hashlib.sha256(image.read_bytes()).hexdigest())
            with self.assertRaises(ValueError):
                qa_gate.verify_artifact(item, "capture", work)
            from test_qa_freshness import png
            image.write_bytes(png())
            item["sha256"] = hashlib.sha256(image.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "resolution"):
                qa_gate.verify_artifact(item, "capture", work, resolution=[512, 512])

    def test_current_policy(self):
        self.assertNotIn("blind", (ROOT / "skills/verification/SKILL.md").read_text(encoding="utf-8").lower())
        for path in ("README.md", "plugins/tools-c/skills/tools-c/SKILL.md"):
            self.assertNotIn("Tools_C Light", (ROOT / path).read_text(encoding="utf-8"))
        self.assertIn("released in 4.4.5", (ROOT / "skills/blender-assembly-fit/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("18 operations", (ROOT / "docs/tools-c-plugin.md").read_text(encoding="utf-8"))

    def test_release_version(self):
        def read(name):
            return (ROOT / name).read_text(encoding="utf-8")
        version = json.loads(read("manifest.json"))["version"]
        for file in ("plugins/tools-c/plugin.json", "plugins/tools-c/.codex-plugin/plugin.json"):
            self.assertEqual(json.loads(read(file))["version"], version)
        self.assertEqual(read("README.md").splitlines()[0], "# Tools_C " + version)
        self.assertIn("Tools_C architecture " + version, read(".tooling/profile.md"))
        self.assertEqual(read("docs/architecture-v4.md").splitlines()[0], "# Tools_C architecture " + version)
        self.assertTrue(read("docs/release-v" + version + ".md").startswith("# Tools_C " + version))
