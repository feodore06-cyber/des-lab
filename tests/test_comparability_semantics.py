import unittest
from unittest import mock

import columnmap
import comparability as c

ROW = {"feedstock": "oak sawdust"}


def item(definition, unit="%", method="Klason, 72% H2SO4", name="lignin_yield_pct"):
    return {"name": name, "unit": unit, "method": method, "definition": definition}


FULL = item("recovered lignin divided by dry biomass, times 100")


class ComparisonThatKeepsMeaningTests(unittest.TestCase):
    """Codex second review: token-based comparison erased meaning. These are the counter-examples."""

    def test_chinese_definitions_that_differ_are_not_equal(self):
        a = item("木质素质量除以生物质质量")
        b = item("蛋白质质量除以生物质质量")
        verdict = c.check(ROW, ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertIn("definitions are not worded the same", " ".join(verdict["reasons"]))

    def test_identical_chinese_definitions_still_compare(self):
        a = item("木质素质量除以生物质质量")
        verdict = c.check(ROW, ROW, a, dict(a), replicates=3)
        self.assertEqual(verdict["status"], c.DIRECTLY)
        self.assertIn("same definition", verdict["reasons"][0])

    def test_a_reversed_quotient_is_a_different_formula(self):
        a = item("mass a / mass b", unit="", method="")
        b = item("mass b / mass a", unit="", method="")
        verdict = c.check(ROW, ROW, a, b, replicates=3)
        self.assertNotEqual(verdict["status"], c.DIRECTLY)
        self.assertIn("definitions are not worded the same", " ".join(verdict["reasons"]))

    def test_word_order_alone_is_enough_to_differ(self):
        a = item("lignin per biomass")
        b = item("biomass per lignin")
        verdict = c.check(ROW, ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)

    def test_missing_units_on_both_sides_is_not_same_unit(self):
        a = item("recovered lignin divided by dry biomass", unit="", method="Klason")
        b = dict(a)
        verdict = c.check(ROW, ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertEqual(verdict["reasons"][0], "neither side states its unit")

    def test_missing_material_on_both_sides_is_not_same_material(self):
        a = item("recovered lignin divided by dry biomass")
        verdict = c.check({}, {}, a, dict(a), replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertIn("raw material is not stated", " ".join(verdict["reasons"]))

    def test_missing_methods_on_both_sides_is_not_same_method(self):
        a = item("recovered lignin divided by dry biomass", method="")
        verdict = c.check(ROW, ROW, a, dict(a), replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertIn("neither side states its measurement method", verdict["reasons"][0] if
                      "method" in verdict["reasons"][0] else " ".join(verdict["reasons"]))

    def test_a_fully_stated_pair_is_direct_and_the_reason_lists_only_checked_items(self):
        verdict = c.check(ROW, ROW, FULL, dict(FULL), replicates=3)
        self.assertEqual(verdict["status"], c.DIRECTLY)
        reason = verdict["reasons"][0]
        for word in ("definition", "unit", "raw material", "method", "replicates"):
            self.assertIn(word, reason)

    def test_one_sided_missing_metadata_is_reported_as_such(self):
        a = item("recovered lignin divided by dry biomass", unit="%")
        b = dict(a, unit="")
        verdict = c.check(ROW, ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertIn("one side does not state its unit", " ".join(verdict["reasons"]))


class AiHeaderGuardTests(unittest.TestCase):
    """The model must never give a name back to a header that carries no meaning."""

    def test_ai_naming_an_invalid_header_is_ignored(self):
        remote = [{"original": "nan", "key": "lignin_mg", "unit": "mg"}]
        with mock.patch.object(columnmap.ai, "normalise_columns", return_value=remote):
            result = columnmap.ai_suggest(["nan", "Temperature (°C)"], [])
        by_original = {entry["original"]: entry for entry in result}
        self.assertEqual(by_original["nan"]["name"], "")
        self.assertEqual(by_original["nan"]["unit"], "")
        self.assertEqual(by_original["Temperature (°C)"]["name"], "temperature_c")

    def test_ai_returning_an_invalid_key_is_ignored(self):
        remote = [{"original": "Unnamed: 2", "key": "unnamed_2", "unit": ""}]
        with mock.patch.object(columnmap.ai, "normalise_columns", return_value=remote):
            result = columnmap.ai_suggest(["Unnamed: 2"], [])
        self.assertEqual(result[0]["name"], "")


if __name__ == "__main__":
    unittest.main()
