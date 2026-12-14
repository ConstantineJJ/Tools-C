"""The complete appendix A plus independent activation and clause checks."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import mcp_runtime as m


def records(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


class RoutingTests(unittest.TestCase):
    def test_appendix(self):
        cases = records("routing_eval.json")
        self.assertEqual(len({case["prompt"] for case in cases}), 33)
        for case in cases:
            prompt = case["prompt"]
            with self.subTest(prompt=prompt):
                result = m.route_task(prompt)
                must = set(case["required"])
                self.assertLessEqual(must, set(result))
                self.assertFalse(set(case["forbidden"]).intersection(result), result)
                if "any_of" in case:
                    self.assertTrue(set(case["any_of"]).intersection(result), result)
                if "allowed_extra" in case:
                    self.assertLessEqual(set(result) - must, set(case["allowed_extra"]))
                if case.get("ordered"):
                    self.assertEqual([x for x in result if x != "visual-reference-reconstruction"][:2],
                                     case["required"])
                if case.get("candidates"):
                    response = m.context(m.ROOT, prompt)
                    self.assertFalse(response["ok"])
                    self.assertTrue(response["clarify"])
                    self.assertEqual(response["skills"], [])
                    self.assertTrue(1 <= len(response["candidates"]) <= 3)
                    self.assertTrue(all(c["reason"] for c in response["candidates"]))

    def test_core(self):
        for case in records("core_activation_cases.json")["cases"]:
            for key, positive in (("should_trigger", True), ("should_not_trigger", False)):
                for prompt in case[key]:
                    with self.subTest(prompt=prompt):
                        result = m.route_task(prompt)
                        self.assertEqual(case["skill"] in result, positive, result)
            edge = case["edge"]
            if not edge.get("needs_context"):
                with self.subTest(prompt=edge["prompt"]):
                    self.assertLessEqual(set(edge["expected"]), set(m.route_task(edge["prompt"])))

    def test_negated_clauses(self):
        for clause in ("не экспортируйте GLB", "не экспортировать GLB", "без GLB", "кроме GLB",
                       "don't export GLB", "do not export GLB", "skip GLB", "without GLB", "no GLB"):
            query = m.action_query("Добавь прыжок в Godot, " + clause + " и добавь сигнал")
            self.assertNotIn("glb", query)
            self.assertIn("сигнал", query)
            self.assertEqual(m.route_task(query), ["godot-gameplay-implementation"])

    def test_domain_boundaries(self):
        for prompt, owner in (("Добавь в Godot сигнал окончания анимации", "blender-animation"),
                              ("Почему машина на рампе?", "blender-roads-infrastructure"),
                              ("Сделай машину на крыше", "blender-architecture-environment")):
            self.assertNotIn(owner, m.route_task(prompt))
        self.assertIn("blender-architecture-environment", m.route_task("Сделай машину. Сделай крышу дома."))
        self.assertIn("blender-roads-infrastructure", m.route_task("Смоделируй рампу"))

    def test_tracked_context(self):
        path = "skills/blender-vehicle-modeling/references/tracked-locomotion.md"
        for prompt, tracked in (("Сделай модель танка", True), ("Смоделируй гусеничный трактор", True),
                                ("Model a tracked vehicle", True), ("Сделай седан", False),
                                ("Model a wheeled car", False), ("Сделай седан без гусениц", False),
                                ("Make a car for a race track", False)):
            with self.subTest(prompt=prompt):
                result = m.context(m.ROOT, prompt)
                self.assertIn("blender-vehicle-modeling", result["routing"]["owners"])
                self.assertTrue(result["ok"])
                content = "".join(s["content"] for s in result["skills"])
                self.assertEqual(content.count("SOURCE: " + path), int(tracked))
                self.assertEqual(path in result["receipts"], tracked)
        for task in ("Animation track", "гоночная трасса", "гусеница бабочки"):
            self.assertNotIn("blender-vehicle-modeling", m.route_task(task))
        task = "Сделай танк с гусеницами и башней с пушкой"
        partial = m.context(m.ROOT, task, max_chars=8000)
        self.assertFalse(partial["ok"])
        retry = m.context(m.ROOT, task, max_chars=200000, known_documents=partial["receipts"])
        self.assertTrue(retry["ok"])
        self.assertIn(path, retry["receipts"])
