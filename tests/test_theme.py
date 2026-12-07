import re
import unittest
from html.parser import HTMLParser

import sitecheck
from sitecheck import SITE, page

DARK_SEL = ':root:not([data-theme="light"])'
DARK_CHOICE = ':root[data-theme="dark"]'


def _css() -> str:
    css = (SITE / "assets" / "css" / "main.css").read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _media_body(css: str, header: str) -> str:
    """Return the text inside the first @media block whose header contains `header`."""
    start = css.index("@media " + header)
    i = css.index("{", start) + 1
    depth, j = 1, i
    while depth:
        depth += {"{": 1, "}": -1}.get(css[j], 0)
        j += 1
    return css[i:j - 1]


def _decls(body: str) -> dict:
    out = {}
    for d in body.split(";"):
        if ":" in d:
            k, v = d.split(":", 1)
            out[k.strip()] = " ".join(v.split())
    return out


def _rules(css: str):
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield " ".join(m.group(1).split()), _decls(m.group(2))


def _rule(css: str, selector: str) -> dict:
    for sel, d in _rules(css):
        if sel == selector:
            return d
    raise AssertionError(f"no rule for {selector}")


class _Buttons(HTMLParser):
    def __init__(self):
        super().__init__()
        self.buttons = []

    def handle_starttag(self, tag, attrs):
        if tag == "button" and "theme-toggle" in (dict(attrs).get("class") or "").split():
            self.buttons.append(dict(attrs))


class ThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()

    def test_head_applies_stored_theme_before_css(self):
        raw = page("index.html").raw
        i = raw.index("localStorage.getItem('theme')")
        self.assertLess(i, raw.index("/assets/css/main.css"))
        self.assertRegex(raw[:i].rsplit("<script", 1)[1], r"try\s*\{")

    def test_toggle_on_every_page(self):
        for rel in ["index.html", "cv/index.html",
                    "research/ssm-quantization/index.html",
                    "research/diffusion-view-repair/index.html", "404.html"]:
            p = _Buttons()
            p.feed(page(rel).raw)
            self.assertEqual(len(p.buttons), 1, rel)
            b = p.buttons[0]
            self.assertEqual(b.get("type"), "button", rel)
            self.assertIn("hidden", b, rel)
            self.assertEqual(b.get("aria-pressed"), "false", rel)
            self.assertTrue(b.get("title"), rel)
            self.assertTrue((b.get("aria-label") or "").strip(), rel)

    def test_dark_tokens_identical_for_system_and_choice(self):
        css = _css()
        system = _rule(_media_body(css, "(prefers-color-scheme: dark)"), DARK_SEL)
        choice = _rule(css, DARK_CHOICE)
        system.pop("color-scheme", None)
        choice.pop("color-scheme", None)
        self.assertEqual(system, choice)
        self.assertEqual(system.get("--accent"), "#d98a5f")
        self.assertEqual(system.get("--paper"), "#1a1714")

    def test_light_choice_overrides_dark_system(self):
        css = _css()
        self.assertEqual(_rule(css, ':root[data-theme="light"]').get("color-scheme"), "light")
        self.assertEqual(_rule(css, DARK_CHOICE).get("color-scheme"), "dark")

    def test_print_forces_light_tokens(self):
        d = None
        for sel, decl in _rules(_media_body(_css(), "print")):
            if ":root" in sel.split(",")[0] and "--paper" in decl:
                d = decl
                sels = [x.strip() for x in sel.split(",")]
        self.assertIsNotNone(d, "no :root token rule in @media print")
        # must out-specify both dark rules, including with no data-theme attribute
        self.assertIn(':root:not([data-theme="light"])', sels)
        self.assertIn(":root[data-theme]", sels)
        self.assertIn(d["--paper"], ("#faf8f4", "#fff", "#ffffff"))
        self.assertEqual(d["--ink"], "#1d1b18")

    def test_js_persists_choice_safely(self):
        js = (SITE / "assets" / "js" / "main.js").read_text(encoding="utf-8")
        self.assertIn("setItem('theme'", js)
        total = js.count("localStorage")
        guarded = len(re.findall(r"try\s*\{[^}]*localStorage[^}]*\}", js))
        self.assertEqual(total, guarded)

    def test_theme_code_runs_before_intersection_observer_return(self):
        js = (SITE / "assets" / "js" / "main.js").read_text(encoding="utf-8")
        self.assertLess(js.index("theme-toggle"),
                        js.index("!('IntersectionObserver' in window)"))


if __name__ == "__main__":
    unittest.main()
