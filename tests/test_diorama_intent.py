"""Mixed-domain activation and end-of-list exclusions, without Blender."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import mcp_runtime as m

BRIEF = ("Воссоздай в Blender диораму по приложенному First_Drop.webp. "
         "Сохрани характер робота. Оставь основные части робота, лейку, каплю, "
         "горшок, растение и подставку отдельно редактируемыми. "
         "Создай геометрию, материалы, освещение и камеру. "
         "Не используй референс как готовую поверхность модели. "
         "Риг, анимация и запуск игры не требуются. Сделай экспорт .glb модели.")
DESIGN = 'visual-reference-reconstruction'
ROBOT = 'blender-robot-mechanism-modeling'
EXPORT = 'blender-export-validation'
PROPS = 'blender-props'
PLANT = 'blender-vegetation'


class MixedIntent(unittest.TestCase):
    def test_scoped_delivery(self):
        self.assertEqual(m.route_task(BRIEF),
                         [DESIGN, ROBOT, 'blender-pipeline', PROPS, PLANT, EXPORT])

    def test_postposed_exclusions(self):
        task = ("Воссоздай диораму робота с лейкой и ростком по референсу. "
                "Риг, анимация и экспорт не требуются.")
        self.assertEqual(m.route_task(task), [DESIGN, ROBOT, PROPS, PLANT])
        self.assertEqual(m.route_task(task + " Сделай экспорт в GLB.")[-1], EXPORT)
        self.assertNotIn(EXPORT, m.route_task("Создай робота, экспорт GLB не нужен."))

    def test_en(self):
        task = ("Create a diorama of a robot with a watering can and a seedling from a reference. "
                "Rigging, animation and export are not required.")
        self.assertEqual(m.route_task(task), [DESIGN, ROBOT, PROPS, PLANT])

    def test_stage_only_and_real_actions(self):
        self.assertEqual(m.route_task("Сделай экспорт робота с лейкой и растением в GLB."), [EXPORT])
        self.assertEqual(m.route_task("Проверь диораму робота с лейкой по референсу."), ['verification'])
        self.assertIn('blender-animation', m.route_task("Создай анимацию робота."))
        self.assertIn('blender-imported-asset-recovery',
                      m.route_task("Отдели лейку у импортированной модели робота."))
        self.assertEqual(m.route_task("Сделай лейку."), [PROPS])
        self.assertEqual(m.route_task("Сделай растение."), [PLANT])
        self.assertNotIn(ROBOT, m.route_task("Создай диораму с растением без робота."))
        self.assertEqual(m.route_task("Export model with a watering can and seedling to GLB."), [EXPORT])
