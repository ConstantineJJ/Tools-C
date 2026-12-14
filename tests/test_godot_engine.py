"""Exercise the CLI in disposable projects. Opt in with TOOLS_C_GODOT."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = os.environ.get("TOOLS_C_GODOT")
POSITION = {"at_frame": 1, "property": "position", "value": [8, 2]}


@unittest.skipUnless(ENGINE, "TOOLS_C_GODOT not set")
class EngineTests(unittest.TestCase):
    def run_case(self, fixture="scenario_min", expected=0, flags=(), **changes):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            project = folder / "game"
            shutil.copytree(ROOT / "tests/fixtures/godot" / fixture, project)
            data = dict(scene="res://main.tscn", frames=3, assertions=[POSITION])
            data.update(changes)
            (project / "case.json").write_text(json.dumps(data), encoding="utf-8")
            cmd = [sys.executable, "-B", str(ROOT / "tools/engine_check.py"),
                   "--godot", ENGINE, "--project", str(project), "--logs", str(folder / "logs"),
                   "--parse-gate", "--scenario", "case.json", "--require-l3", *flags]
            proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=180)
            self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
            rows = json.loads(proc.stdout)
            if os.environ.get("TOOLS_C_TEST_REPORT"):
                with open(os.environ["TOOLS_C_TEST_REPORT"], "a", encoding="utf-8") as report:
                    print(json.dumps([self.id(), data, cmd, proc.returncode, rows]), file=report)
            if expected == 0:
                self.assertEqual([r["status"] for r in rows[:3]], ["PASS"] * 3, rows)
            return rows

    def test_scenario(self):
        self.run_case()
        for change in (dict(assertions=[]), dict(assertions=[dict(POSITION, at_frame=-1)]),
                       dict(assertions=[dict(POSITION, exists=True)]),
                       dict(steps=[dict(frame=8, action="call", method="hide")])):
            with self.subTest(change=change):
                rows = self.run_case(expected=1, **change)
                self.assertEqual(rows[0]["code"], "E_SCENARIO")
                self.assertNotIn("command", rows[0])
        rows = self.run_case(expected=1, assertions=[dict(POSITION, value=[999, 2])])
        self.assertEqual(rows[2]["status"], "FAIL")
        for step in (dict(frame=1, action="call", method="absent"),
                     dict(frame=1, action="tap", name="absent")):
            rows = self.run_case(expected=1, steps=[step])
            result = json.loads(rows[2]["evidence"][0].split(" ", 1)[1])
            self.assertEqual(result["steps_applied"], 0)
            self.assertTrue(result["steps_failed"])
            self.assertFalse(result["passed"])

    def test_jump(self):
        for actions in (("tap",), ("press", "release")):
            with self.subTest(actions=actions):
                rows = self.run_case("jump_tap", frames=10,
                              steps=[dict(frame=f, action=a, name="jump")
                                     for f, a in zip((5, 7), actions)],
                              assertions=[dict(at_frame=6, property="velocity:y", op="<", value=0)])

                report = json.loads(rows[2]["evidence"][0].split(" ", 1)[1])
                self.assertEqual(report["input_events"], 2)
                self.assertEqual(report["steps_applied"], len(actions))

    def test_uid(self):
        rows = self.run_case("moved_uid")
        result = json.loads(rows[1]["evidence"][0].split(" ", 1)[1])
        self.assertEqual(result["stale_paths"][0]["resolved"], "res://after.gd")

    def test_accepted_error(self):
        rows = self.run_case("known_error", expected=1)
        self.assertTrue(any("KNOWN" in str(row.get("errors")) for row in rows))
        rows = self.run_case("known_error", flags=["--accept-error", "^ERROR: KNOWN$", "--accept-reason", "fixture"])
        self.assertEqual(sum(r.get("accepted_error_count", 0) for r in rows), 1)
