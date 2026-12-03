import datetime
import json
import unittest
from unittest import mock

import ai


class NormaliseColumnsFallbackTests(unittest.TestCase):
    """A malformed or un-serialisable request must never raise; it falls back to local rules."""

    def config(self):
        return {"key": "test", "base": "https://example.invalid/v1", "model": "test-model"}

    def test_a_date_in_the_samples_does_not_raise(self):
        with mock.patch.object(ai, "settings", return_value=self.config()), \
                mock.patch.object(ai.urllib.request, "urlopen",
                                  side_effect=OSError("offline")):
            self.assertEqual(ai.normalise_columns(["Date"], [[datetime.date(2026, 1, 1)]]), [])

    def test_null_choices_fall_back_instead_of_raising(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return b"{}"

        body = {"choices": None}

        def fake_urlopen(*_args, **_kwargs):
            response = Response()
            response.read = lambda: json.dumps(body).encode()
            return response

        with mock.patch.object(ai, "settings", return_value=self.config()), \
                mock.patch.object(ai.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(ai.json, "load", return_value=body):
            self.assertEqual(ai.normalise_columns(["pH"]), [])

    def test_a_valid_answer_is_parsed(self):
        body = {"choices": [{"message": {"content": json.dumps(
            [{"original": "pH", "key": "ph", "unit": "", "data_type": "number",
              "role": "independent"}])}}]}

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return b""

        with mock.patch.object(ai, "settings", return_value=self.config()), \
                mock.patch.object(ai.urllib.request, "urlopen", return_value=Response()), \
                mock.patch.object(ai.json, "load", return_value=body):
            result = ai.normalise_columns(["pH"])
        self.assertEqual(result[0]["key"], "ph")


if __name__ == "__main__":
    unittest.main()
