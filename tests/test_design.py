import re
import unittest

import sitecheck
from sitecheck import REPO, SITE, page


def _css() -> str:
    return (SITE / "assets" / "css" / "main.css").read_text(encoding="utf-8")


def _rule_blocks(css: str):
    """Yield (selector, body) for every innermost rule block, ignoring comments."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield " ".join(m.group(1).split()), m.group(2)


class DesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()

    def test_head_assets(self):
        raw = page("index.html").raw
        self.assertIn("/assets/css/main.css", raw)
        self.assertIn("/assets/js/main.js", raw)
        self.assertIn("favicon.svg", raw)
        self.assertIn("classList.add('js')", raw)
        self.assertIn("og:title", raw)  # {% seo %} output

    def test_css_modes(self):
        css = _css()
        self.assertIn("prefers-color-scheme: dark", css)
        self.assertIn("prefers-reduced-motion: reduce", css)
        self.assertEqual(css.count("@font-face"), 2)
        self.assertIn("--accent: #b4532a", css)
        self.assertNotIn("backdrop-filter", css)
        self.assertIsNone(re.search(r"font-family:[^;]*\bInter\b", css))

    def test_reveal_hidden_only_under_js_class(self):
        hidden = [
            (sel, body)
            for sel, body in _rule_blocks(_css())
            if re.search(r"opacity:\s*0(?![.\d])", body)
        ]
        self.assertTrue(hidden, "expected at least one hidden reveal state")
        for sel, _ in hidden:
            for part in sel.split(","):
                self.assertTrue(
                    part.strip().startswith(".js "),
                    f"opacity:0 outside .js scope: {part.strip()!r}",
                )

    def test_all_content_hiding_rules_scoped_under_js(self):
        # With JS off (or failing) nothing may be hidden: opacity 0, visibility
        # hidden/collapse, display none on reveal elements, and the transform
        # start states of .reveal/.rule all live under the html.js class.
        # (Print and reduced-motion rules only ever reset to visible.)
        start_transform = re.compile(r"transform:\s*(?!none\b)(?!scaleX\(1\))[^;]+")
        checked = 0
        for sel, body in _rule_blocks(_css()):
            hides = re.search(r"visibility:\s*(hidden|collapse)", body)
            reveal_sel = re.search(r"\.(reveal|rule)\b", sel) and not re.search(
                r"\.is-visible", sel)
            moves = reveal_sel and start_transform.search(body)
            hides_display = reveal_sel and re.search(r"display:\s*none", body)
            if hides or moves or hides_display:
                checked += 1
                for part in sel.split(","):
                    self.assertTrue(
                        part.strip().startswith(".js "),
                        f"hiding rule outside .js scope: {part.strip()!r}",
                    )
        self.assertGreaterEqual(checked, 2)  # .js .reveal and .js .rule start states

    def test_no_horizontal_overflow_guard(self):
        css = _css()
        self.assertRegex(css, r"overflow-wrap:\s*(anywhere|break-word)")
        img_rules = [b for s, b in _rule_blocks(css) if re.search(r"(^|[\s,])img\b", s)]
        self.assertTrue(any(re.search(r"max-width:\s*100%", b) for b in img_rules))

    def test_404_exists(self):
        p = page("404.html")
        self.assertIn("/", p.links)
        self.assertIn("404", p.text)

    def test_fonts_and_favicon_published(self):
        fonts = sorted(p.name for p in (SITE / "assets" / "fonts").glob("*.woff2"))
        self.assertEqual(len(fonts), 2, fonts)
        css = _css()
        for name in fonts:
            self.assertIn(name, css)
        self.assertTrue((SITE / "assets" / "img" / "favicon.svg").is_file())
        licenses = list((REPO / "assets" / "fonts").glob("*OFL*.txt"))
        self.assertEqual(len(licenses), 2, licenses)

    def test_js_small_and_guarded(self):
        js = (SITE / "assets" / "js" / "main.js").read_bytes()
        self.assertLess(len(js), 8 * 1024)
        self.assertIn(b"IntersectionObserver", js)

    def test_no_unused_theme_stylesheet(self):
        self.assertFalse((SITE / "assets" / "css" / "style.css").exists())
        self.assertEqual(
            [p.name for p in sitecheck.site_files("css")], ["main.css"]
        )


if __name__ == "__main__":
    unittest.main()
