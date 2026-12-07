import re
import unittest
from urllib.parse import urlparse

import sitecheck
from sitecheck import REPO, SITE, assert_clean, find_forbidden, skip_unless_numbers, page, pdf_text

H2S = ["The problem", "What I built", "Results", "What I learned"]
MAX_FIGURE_BYTES = 300 * 1024

# (slug, strings that must appear in the write-up's visible text).
# Later write-ups append their own case here.
WRITEUP_CASES = [
    (
        "ssm-quantization",
        ["MambaVision", "INT4", "INT8", "https://github.com/alvarolpz011/csc2210_project"],
    ),
    (
        "diffusion-view-repair",
        ["Artifact Propagation", "Mohammadreza Tavasoli Naeini", "Oleksii Nakhod",
         "T2I-Adapter"],
    ),
]


def _site_path(href: str):
    """Map a root-relative href to the file Jekyll wrote for it."""
    path = urlparse(href).path
    target = SITE / path.lstrip("/")
    if path.endswith("/"):
        target = target / "index.html"
    return target


def _stat_cards(raw: str) -> int:
    """Elements whose class attribute has the exact token `stat` (not `stats`)."""
    return sum(
        1 for cls in re.findall(r'class="([^"]*)"', raw) if "stat" in cls.split()
    )


class WriteupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()

    def _page(self, slug):
        return page(f"research/{slug}/index.html")

    def test_writeup_structure(self):
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                p = self._page(slug)
                self.assertEqual(p.h2s, H2S)
                self.assertIn("tldr", p.classes)
                self.assertIn("stat", p.classes)
                self.assertIn(_stat_cards(p.raw), (2, 3))

    def test_writeup_content(self):
        for slug, must_contain in WRITEUP_CASES:
            with self.subTest(slug=slug):
                text = self._page(slug).text
                for s in must_contain:
                    self.assertIn(s, text)

    def test_writeup_figures(self):
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                p = self._page(slug)
                self.assertGreaterEqual(len(p.images), 1)
                for src, alt in p.images:
                    self.assertTrue(alt.strip(), f"empty alt on {src}")
                    f = _site_path(src)
                    self.assertTrue(f.is_file(), f"missing image {src}")
                    self.assertLessEqual(f.stat().st_size, MAX_FIGURE_BYTES, src)
                # figures and their captions come through figure.html
                self.assertIn("<figcaption>", p.raw)
                self.assertIn('loading="lazy"', p.raw)

    def test_writeup_pdf_link(self):
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                p = self._page(slug)
                pdfs = [l for l in p.links if urlparse(l).path.endswith(".pdf")]
                self.assertIn(f"/assets/reports/{slug}.pdf", pdfs)
                for l in pdfs:
                    self.assertTrue(_site_path(l).is_file(), f"missing {l}")

    def test_tile_on_home(self):
        home = page("index.html")
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                self.assertIn(f"/research/{slug}/", home.links)

    def test_back_link_and_context(self):
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                p = self._page(slug)
                self.assertIn("/#research", p.links)

    def test_draft_marker_in_source_not_in_html(self):
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                src = (REPO / "_research" / f"{slug}.md").read_text(encoding="utf-8")
                self.assertIn("draft for Alvaro to review", src)
                self.assertNotIn("draft for Alvaro", self._page(slug).raw)

    def test_prev_next_never_links_to_self(self):
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                p = self._page(slug)
                self.assertNotIn(f"/research/{slug}/", p.links)

    def test_no_forbidden_claims(self):
        for slug, _ in WRITEUP_CASES:
            with self.subTest(slug=slug):
                raw = self._page(slug).raw
                assert_clean(self, raw)
        skip_unless_numbers(self)

    def test_difix_no_psnr_gain_claim(self):
        # The CV's "+3% PSNR" gain is ruled out; the write-up tells the report's
        # actual finding (Artifact Propagation) instead.
        text = self._page("diffusion-view-repair").text
        self.assertNotIn("claim:psnr-gain", find_forbidden(text))


class ReportPdfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()

    def test_ssm_pdf_redacted(self):
        text = pdf_text(SITE / "assets/reports/ssm-quantization.pdf")
        self.assertNotIn("student-number", find_forbidden(text))
        self.assertIn("Timestep-Aware Mixed-Precision Quantization", text)
        self.assertTrue("Álvaro" in text or "Alvaro" in text)
        skip_unless_numbers(self)


class InProgressTests(unittest.TestCase):
    """The RBC write-up is unpublished until the report is finished."""
    SLUG = "hallucination-detection"

    @classmethod
    def setUpClass(cls):
        sitecheck.build()

    def test_no_page_pdf_or_figures(self):
        self.assertFalse((SITE / "research" / self.SLUG).exists())
        self.assertFalse((SITE / "assets" / "reports" / f"{self.SLUG}.pdf").exists())
        self.assertFalse((SITE / "assets" / "img" / "research" / self.SLUG).exists())
        self.assertFalse((REPO / "_research" / f"{self.SLUG}.md").exists())

    def test_placeholder_on_home_without_link(self):
        home = page("index.html")
        self.assertIn("Hallucinations in risk commentary", home.text)
        self.assertIn("In progress", home.text)
        self.assertFalse([l for l in home.links if self.SLUG in l])
        self.assertRegex(home.raw, r'<div class="tile tile-soon reveal" style="--i: \d+">')

    def test_placeholder_on_cv_without_link(self):
        cv = page("cv/index.html")
        self.assertIn("Hallucinations in risk commentary", cv.text)
        self.assertIn("In progress", cv.text)
        self.assertFalse([l for l in cv.links if self.SLUG in l])

    def test_report_numbers_not_on_site(self):
        for rel in ["index.html", "cv/index.html"]:
            with self.subTest(page=rel):
                t = page(rel).text
                for s in ["0.984", "Industry supervisors", "/research/hallucination-detection"]:
                    self.assertNotIn(s, t)


class TileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()
        cls.raw = page("index.html").raw

    def test_tiles_reveal_with_stagger(self):
        tiles = re.findall(r'<a class="([^"]*\btile\b[^"]*)"[^>]*>', self.raw)
        self.assertTrue(tiles)
        for cls in tiles:
            self.assertIn("reveal", cls.split())
        self.assertRegex(self.raw, r'<a class="tile reveal"[^>]*style="--i: \d+"')


if __name__ == "__main__":
    unittest.main()
