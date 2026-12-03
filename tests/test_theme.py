import re
import unittest

import theme


def contrast(hex_a: str, hex_b: str) -> float:
    def channel(value: str) -> float:
        value = int(value, 16) / 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    def luminance(hex_code: str) -> float:
        code = hex_code.lstrip("#")
        r, g, b = (channel(code[i:i + 2]) for i in (0, 2, 4))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((luminance(hex_a), luminance(hex_b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class ThemeGuardTests(unittest.TestCase):
    """Cheap guards for the things a CSS rewrite keeps getting wrong."""

    css = theme.CSS

    def test_a_button_hover_never_applies_to_a_disabled_button(self):
        for line in self.css.splitlines():
            stripped = line.strip()
            if "button" in stripped and ":hover" in stripped and stripped.endswith("{"):
                self.assertIn(":not(:disabled)", stripped, f"hover without guard: {stripped}")

    def test_focus_is_visible(self):
        self.assertIn("outline: 2px solid", self.css)
        self.assertNotIn("outline: none", self.css)

    def test_muted_text_passes_contrast_on_paper(self):
        muted = re.search(r"--bm-muted:\s*(#[0-9A-Fa-f]{6})", self.css).group(1)
        paper = re.search(r"--bm-paper:\s*(#[0-9A-Fa-f]{6})", self.css).group(1)
        self.assertGreaterEqual(round(contrast(muted, paper), 2), 4.5)

    def test_nothing_fades_the_page_in_from_zero(self):
        # an opacity animation that fails to run would leave the app invisible
        self.assertNotRegex(self.css, r"opacity:\s*0\s*;")
        self.assertNotIn("animation: fade", self.css)

    def test_inputs_pin_their_text_colour(self):
        self.assertIn("color: var(--bm-ink) !important", self.css)

    def test_motion_respects_the_reduced_motion_preference(self):
        self.assertIn("prefers-reduced-motion", self.css)


if __name__ == "__main__":
    unittest.main()
