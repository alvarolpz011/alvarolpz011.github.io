import re
import unittest
from html.parser import HTMLParser

import sitecheck
from sitecheck import REPO, SITE, page
from test_data import load
from test_theme import _css, _media_body, _rules

COUNT_RE_SRC = r"^([^\d]*)(\d{1,3}(?:,\d{3})*|\d+)(\.\d+)?([^\d]*)$"
HIGHLIGHTS = [
    {"value": "5", "label": "roles, from DiDi to RBC"},
    {"value": "3", "label": "research projects"},
    {"value": "20.5%", "label": "fewer bits than uniform INT8 in my SSM quantization work"},
]


def countable(v: str) -> bool:
    """Mirror of COUNT_RE in assets/js/main.js."""
    return re.fullmatch(COUNT_RE_SRC, v) is not None


class _Tree(HTMLParser):
    """Tiny DOM: nodes are dicts {tag, attrs, children, text}."""
    VOID = {"meta", "link", "br", "img", "hr", "input"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = {"tag": "root", "attrs": {}, "children": []}
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        n = {"tag": tag, "attrs": dict(attrs), "children": []}
        self.stack[-1]["children"].append(n)
        if tag not in self.VOID:
            self.stack.append(n)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1]["children"].append(data)


def _tree(rel):
    t = _Tree()
    t.feed((SITE / rel).read_text(encoding="utf-8"))
    return t.root


def _classes(n):
    return set((n["attrs"].get("class") or "").split())


def _walk(n):
    yield n
    for c in n["children"]:
        if isinstance(c, dict):
            yield from _walk(c)


def _text(n):
    return "".join(c if isinstance(c, str) else _text(c) for c in n["children"])


def _stat_values(rel):
    return [_text(n) for n in _walk(_tree(rel)) if "stat-value" in _classes(n)]


class MotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()
        cls.css = _css()
        cls.js = (SITE / "assets" / "js" / "main.js").read_text(encoding="utf-8")
        cls.home = _tree("index.html")

    def test_highlights_data(self):
        self.assertEqual(load("profile")["highlights"], HIGHLIGHTS)
        self.assertEqual(int(HIGHLIGHTS[0]["value"]), len(load("experience")))
        n_research = len(list((REPO / "_research").glob("*.md")))
        self.assertEqual(int(HIGHLIGHTS[1]["value"]), n_research + len(load("in_progress")))

    def test_highlights_on_home(self):
        intro = next(n for n in _walk(self.home) if n["attrs"].get("id") == "intro")
        stats = [n for n in _walk(intro) if "stats" in _classes(n)]
        self.assertEqual(len(stats), 1)
        stat = [n for n in _walk(stats[0]) if "stat" in _classes(n)]
        self.assertEqual(len(stat), 3)
        vals = [_text(n) for n in _walk(stats[0]) if "stat-value" in _classes(n)]
        self.assertEqual(vals, [h["value"] for h in HIGHLIGHTS])

    def test_hero_name_words(self):
        h1s = [n for n in _walk(self.home) if n["tag"] == "h1"]
        self.assertEqual(len(h1s), 1)
        h1 = h1s[0]
        self.assertEqual(" ".join(_text(h1).split()), "Alvaro Lopez")
        self.assertLessEqual({"hero-name", "reveal"}, _classes(h1))
        words = [n for n in _walk(h1) if n["tag"] == "span" and "word" in _classes(n)]
        self.assertEqual(len(words), 2)
        for w in words:
            self.assertEqual([c for c in w["children"] if isinstance(c, dict)].__len__(), 1)
            self.assertEqual(len(w["children"]), 1)
            self.assertEqual(w["children"][0]["tag"], "span")

    def test_hero_line_decorative(self):
        intro = next(n for n in _walk(self.home) if n["attrs"].get("id") == "intro")
        kids = [c for c in intro["children"] if isinstance(c, dict)]
        links = next(i for i, k in enumerate(kids) if "intro-links" in _classes(k))
        after = kids[links + 1:]
        self.assertTrue(any("hero-line" in _classes(k) and k["attrs"].get("aria-hidden") == "true"
                            for k in after))

    def test_word_start_state_scoped(self):
        header = "@media screen and (prefers-reduced-motion: no-preference)"
        inside, pos = set(), 0
        while (pos := self.css.find(header, pos)) != -1:
            inside |= {sel for sel, _ in _rules(_media_body(self.css[pos:], header[7:]))}
            pos += len(header)
        seen = 0
        for sel, d in _rules(self.css):
            t = d.get("transform")
            if ".word" in sel and t and t != "none":
                seen += 1
                self.assertTrue(sel.startswith(".js "), sel)
                self.assertIn(sel, inside, f"{sel!r} outside the no-preference block")
        self.assertGreaterEqual(seen, 1)

    def test_countup_rule(self):
        for v in ["20.5%", "5.19", "5", "3", "0.979", "66,901"]:
            self.assertTrue(countable(v), v)
        for v in ["\u22120.41 to 0.86", "32.13 vs. 31.86", "21\u201328\u00d7", "Worse"]:
            self.assertFalse(countable(v), v)
        self.assertIn("/" + COUNT_RE_SRC + "/", self.js)
        pages = ["index.html", "research/ssm-quantization/index.html",
                 "research/diffusion-view-repair/index.html"]
        vals = [v for rel in pages for v in _stat_values(rel)]
        self.assertEqual([v for v in vals if countable(v)], ["5", "3", "20.5%", "20.5%", "5.19"])
        self.assertEqual([v for v in vals if not countable(v)],
                         ["\u22120.41 to 0.86", "32.13 vs. 31.86", "Worse"])
        self.assertTrue(all(countable(v) for v in _stat_values("index.html")))
        self.assertEqual(_stat_values("index.html"), [h["value"] for h in HIGHLIGHTS])

    def test_sr_only_defined(self):
        self.assertTrue(any(".sr-only" in sel for sel, _ in _rules(self.css)))


    def _np_selectors(self):
        header = "@media screen and (prefers-reduced-motion: no-preference)"
        inside, pos = set(), 0
        while (pos := self.css.find(header, pos)) != -1:
            inside |= {sel for sel, _ in _rules(_media_body(self.css[pos:], header[7:]))}
            pos += len(header)
        return inside

    def test_progress_bar_every_page(self):
        pages = sitecheck.site_files("html")
        self.assertTrue(pages)
        for f in pages:
            rel = f.relative_to(SITE).as_posix() if hasattr(f, "relative_to") else f
            body = next(c for c in _walk(_tree(rel)) if c["tag"] == "body")
            bars = [n for n in _walk(_tree(rel)) if "progress" in _classes(n)]
            self.assertEqual(len(bars), 1, rel)
            self.assertEqual(bars[0]["attrs"].get("aria-hidden"), "true", rel)
            self.assertIn(bars[0], body["children"], rel)

    def test_toggle_outline_token(self):
        d = next(d for sel, d in _rules(self.css) if sel == ".theme-toggle")
        self.assertIn("var(--muted)", d.get("border", ""))  # >= 3:1 non-text contrast

    def test_progress_css(self):
        d = next(d for sel, d in _rules(self.css) if sel == ".progress")
        self.assertEqual(d.get("position"), "fixed")
        self.assertIn("--accent", d.get("background", ""))
        self.assertIn("scaleX(var(--progress", d.get("transform", ""))
        printed = _media_body(self.css, "print")
        self.assertTrue(any(".progress" in sel and d.get("display") == "none"
                            for sel, d in _rules(printed)))

    def test_timeline_css(self):
        sels = [sel for sel, _ in _rules(self.css)]
        self.assertIn(".xp-list::before", sels)
        self.assertIn(".xp::before", sels)
        inside = self._np_selectors()
        unlit = [s for s in sels if ".xp::before" in s and ".is-lit" not in s and s != ".xp::before"]
        self.assertTrue(unlit)
        for s in unlit:
            self.assertTrue(s.startswith(".js "), s)
            self.assertIn(s, inside, s)
        self.assertIn(".js .xp-list::after", inside)

    def test_js_hooks(self):
        for token in ["'toggle'", "'resize'", "pointer: fine", "passive: true", "requestAnimationFrame"]:
            self.assertIn(token, self.js)

    def test_soon_tile_never_tilts(self):
        for sel, d in _rules(self.css):
            if ".tile-soon" in sel:
                self.assertNotIn("rotate", d, sel)
        self.assertIn("a.tile", self.js)

    def test_timeline_recomputes_after_open_animation(self):
        i = self.js.index("anim.onfinish")
        handler = self.js[i:self.js.index("};", i)]
        self.assertIn("schedule()", handler)


if __name__ == "__main__":
    unittest.main()
