"""Regression tests for the two collisions found in the English mapping test."""

import unittest

import columnmap


class MappingCollisionTests(unittest.TestCase):
    def test_yield_and_recovery_do_not_collapse(self):
        yield_item = columnmap.suggest("Lignin yield (%)")
        recovery_item = columnmap.suggest("Lignin recovery (%)")
        self.assertEqual(yield_item["name"], "lignin_yield_pct")
        self.assertEqual(recovery_item["name"], "lignin_recovery_pct")
        self.assertNotEqual(yield_item["name"], recovery_item["name"])

    def test_reaction_time_and_milling_time_do_not_collapse(self):
        reaction = columnmap.suggest("Reaction time (min)")
        milling = columnmap.suggest("Milling time (min)")
        self.assertEqual(reaction["name"], "time_min")
        self.assertEqual(milling["name"], "milling_time_min")

    def test_chinese_recovery_wins_over_the_generic_lignin_word(self):
        self.assertEqual(columnmap.suggest("木质素回收率 (%)")["name"], "lignin_recovery_pct")

    def test_stirring_speed_is_its_own_variable(self):
        self.assertEqual(columnmap.suggest("Stirring speed (rpm)")["name"], "stir_rpm")


if __name__ == "__main__":
    unittest.main()
