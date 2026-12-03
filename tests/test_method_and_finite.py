import math
import unittest

import columnmap
import comparability as c
import comparison


class MethodAndDefinitionTests(unittest.TestCase):
    """A different measurement method must never be reported as "same method"."""

    ROW = {"feedstock": "oak sawdust"}

    def items(self, method, definition, name="yield", unit="%"):
        return {"name": name, "unit": unit, "method": method, "definition": definition}

    def test_different_methods_are_a_caveat_not_a_direct_comparison(self):
        a = self.items("Klason, 72% H2SO4", "recovered lignin / dry biomass x100, correction A")
        b = self.items("TAPPI T222 gravimetric", "recovered lignin / dry biomass x100, correction B")
        verdict = c.check(self.ROW, self.ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertTrue(any("method" in reason for reason in verdict["reasons"]))

    def test_method_alone_is_enough_to_downgrade(self):
        a = self.items("Klason", "recovered lignin / dry biomass x100")
        b = dict(a, method="TAPPI T222")
        verdict = c.check(self.ROW, self.ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertIn("measurement methods differ", " ".join(verdict["reasons"]))

    def test_different_definition_wording_is_reported(self):
        a = self.items("Klason", "recovered lignin / dry biomass x100, correction A")
        b = self.items("Klason", "recovered lignin / dry biomass x100, correction B")
        verdict = c.check(self.ROW, self.ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertTrue(any("definitions" in reason for reason in verdict["reasons"]))

    def test_identical_items_are_directly_comparable_and_the_reason_is_accurate(self):
        a = self.items("Klason", "recovered lignin / dry biomass x100")
        verdict = c.check(self.ROW, self.ROW, a, dict(a), replicates=3)
        self.assertEqual(verdict["status"], c.DIRECTLY)
        reason = verdict["reasons"][0]
        self.assertIn("method", reason)
        self.assertIn("replicate", reason)

    def test_the_reason_no_longer_claims_a_method_it_did_not_read(self):
        a = {"name": "yield", "unit": "%", "definition": "recovered / dry biomass"}
        b = {"name": "yield", "unit": "%", "definition": "recovered / dry biomass",
             "method": "TAPPI"}
        verdict = c.check(self.ROW, self.ROW, a, b, replicates=3)
        self.assertEqual(verdict["status"], c.CAVEATS)
        self.assertNotIn("same method", " ".join(verdict["reasons"]))


class FiniteStatisticsTests(unittest.TestCase):
    def test_nan_and_infinity_are_not_counted_as_measurements(self):
        stats = comparison.replicate_stats([1.0, float("nan"), float("inf"), 3.0])
        self.assertEqual(stats["n"], 2)
        self.assertAlmostEqual(stats["mean"], 2.0)
        self.assertTrue(math.isfinite(stats["sd"]))

    def test_all_invalid_returns_no_statistics(self):
        stats = comparison.replicate_stats([float("nan"), float("inf")])
        self.assertEqual(stats["n"], 0)
        self.assertIsNone(stats["mean"])

    def test_relative_difference_refuses_non_finite_input(self):
        self.assertIsNone(comparison.relative_difference(1.0, float("nan")))
        self.assertIsNone(comparison.relative_difference(float("inf"), 1.0))

    def test_unit_conversion_refuses_non_finite_input(self):
        self.assertIsNone(comparison.convert(float("nan"), "h", "min"))


class InvalidHeaderTests(unittest.TestCase):
    def test_headers_without_meaning_get_no_name(self):
        for header in ("nan", "NaN", "None", "Unnamed: 3", "Unnamed", "", "   ", "123", "Unnamed: 0"):
            self.assertEqual(columnmap.suggest(header)["name"], "", header)

    def test_a_real_header_still_gets_its_name(self):
        self.assertEqual(columnmap.suggest("Temperature (°C)")["name"], "temperature_c")


if __name__ == "__main__":
    unittest.main()
