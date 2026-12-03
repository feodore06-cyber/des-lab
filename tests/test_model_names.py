import unittest
from unittest import mock

import columnmap


class ModelNameRulesTests(unittest.TestCase):
    """What the model says about a header is followed, but an invalid header stays unnamed."""

    def ask(self, reply, columns):
        with mock.patch.object(columnmap.ai, "normalise_columns", return_value=reply):
            return columnmap.ai_suggest(columns, [])

    def test_an_explicit_empty_key_is_honoured(self):
        result = self.ask([{"original": "Temperature", "key": ""}], ["Temperature"])
        self.assertEqual(result[0]["name"], "")
        self.assertEqual(result[0]["confidence"], "low")

    def test_a_real_name_is_used_and_marked_high(self):
        result = self.ask([{"original": "Temperature (°C)", "key": "temperature_c",
                            "unit": "°C"}], ["Temperature (°C)"])
        self.assertEqual(result[0]["name"], "temperature_c")
        self.assertEqual(result[0]["confidence"], "high")

    def test_a_blank_header_is_never_named(self):
        result = self.ask([{"original": "", "key": "temperature"}], [""])
        self.assertEqual(result[0]["name"], "")

    def test_a_model_name_for_an_unnamed_column_is_ignored(self):
        result = self.ask([{"original": "Unnamed: 3", "key": "temperature"}], ["Unnamed: 3"])
        self.assertEqual(result[0]["name"], "")

    def test_no_model_answer_keeps_the_local_rules(self):
        result = self.ask([], ["Temperature (°C)"])
        self.assertEqual(result[0]["name"], "temperature_c")


if __name__ == "__main__":
    unittest.main()
