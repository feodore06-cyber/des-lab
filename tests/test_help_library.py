import unittest

import help_library


class HelpLibraryTests(unittest.TestCase):
    def test_every_software_has_tasks_and_steps(self):
        for name, entry in help_library.SOFTWARE.items():
            self.assertTrue(entry["tasks"], name)
            for task, steps in entry["tasks"].items():
                self.assertGreaterEqual(len(steps), 2, f"{name} / {task}")

    def test_origin_and_mestrenova_are_covered(self):
        self.assertIn("Origin", help_library.SOFTWARE)
        self.assertIn("MestReNova", help_library.SOFTWARE)
        self.assertTrue(help_library.task_names("Origin"))

    def test_tips_for_one_task_do_not_leak_another(self):
        steps = help_library.tips("Origin", "Add error bars")
        self.assertTrue(any("error" in step.lower() for step in steps))
        self.assertFalse(any("Export" in step for step in steps))

    def test_unknown_software_returns_nothing_instead_of_raising(self):
        self.assertEqual(help_library.tips("Nope"), [])
        self.assertEqual(help_library.task_names("Nope"), [])

    def test_the_general_rules_warn_about_version_specific_menus(self):
        joined = " ".join(help_library.GENERAL_RULES).lower()
        self.assertIn("version", joined)


if __name__ == "__main__":
    unittest.main()
