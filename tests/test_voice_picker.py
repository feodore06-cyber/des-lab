import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class VoicePickerTests(unittest.TestCase):
    def test_persona_names_are_leon_and_ada(self):
        html = (ROOT / "voice_assistant.py").read_text(encoding="utf-8")
        self.assertIn("Leon · 沉稳男声", html)
        self.assertIn("Ada · 从容女声", html)
        self.assertNotIn("Alden", html)

    def test_the_voice_list_is_filtered_by_persona_and_language(self):
        js = (ROOT / "voice_assistant.js").read_text(encoding="utf-8")
        block = js[js.index("function voices()"):js.index("function listen()")]
        self.assertIn("sameLang", block)
        self.assertIn("sameGender", block)
        # no fallback to every voice on the machine
        self.assertNotIn("const list = same.length ? same : all", block)

    def test_prompts_use_the_persona_names(self):
        assistant = (ROOT / "lab_assistant.py").read_text(encoding="utf-8")
        self.assertIn("You are Leon", assistant)
        self.assertIn("You are Ada", assistant)


if __name__ == "__main__":
    unittest.main()
