import re
import unittest

import sitecheck
from sitecheck import assert_clean, skip_unless_numbers, page

TITLES = [
    "Artificial Intelligence Developer Intern",
    "Data Scientist",
    "Explore Intern",
    "Student Ambassador",
    "Growth Operations Analyst Intern",
]
SHORT = ["Hallucinations in risk commentary", "Timestep-aware SSM quantization",
         "Geometry-aware diffusion view repair"]


class CvTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()
        cls.p = page("cv/index.html")
        cls.css = (sitecheck.REPO / "assets" / "css" / "main.css").read_text()

    def test_cv_contents(self):
        t = self.p.text
        for want in ["Alvaro Lopez", "alvarolopez@cs.toronto.edu", "alvarod.911@gmail.com",
                     "Mexico City", "0.979", *TITLES, *SHORT]:
            self.assertIn(want, t)

    def test_cv_sections_and_no_reveal(self):
        for h in ["Summary", "Experience", "Research", "Education", "Skills", "Languages", "Recognition"]:
            self.assertIn(h, self.p.h2s)
        self.assertNotIn("reveal", self.p.classes)

    def test_cv_no_empty_separators(self):
        self.assertNotRegex(self.p.raw, r"\s·\s*<")

    def test_cv_no_forbidden(self):
        assert_clean(self, self.p.raw)
        skip_unless_numbers(self)

    def test_research_links_absolute_and_printed(self):
        res = [l for l in self.p.links if "/research/" in l]
        self.assertEqual(len(res), 2)  # RBC write-up is in progress, unlinked
        for l in res:
            self.assertTrue(l.startswith("https://"), l)
        block = self.css[self.css.index("@media print"):]
        self.assertNotRegex(block, r"\.cv-org a[^{]*::after")
        for sel in re.findall(r"([^{}]+)\{[^}]*content:\s*none", block):
            self.assertIn(".cv-contact", sel)  # only the self-describing contact links

    def test_print_button(self):
        self.assertIn("print-btn", self.p.classes)
        self.assertIn("window.print()", self.p.raw)

    def test_print_css_hides_chrome(self):
        i = self.css.index("@media print")
        block = self.css[i:]
        hide = re.search(r"([^{}]*)\{[^}]*display:\s*none", block)
        self.assertIsNotNone(hide)
        sel = " ".join(m.group(1) for m in re.finditer(r"([^{}]*)\{[^}]*display:\s*none", block))
        for want in [".site-header", ".print-btn", ".site-footer"]:
            self.assertIn(want, sel)
        self.assertRegex(block, r"background:\s*#fff")
        self.assertIn("animation: none", block)
        self.assertIn("transition: none", block)
        self.assertIn('a[href^="http"]::after', block)
        self.assertIn('content: " (" attr(href) ")"', block)
        self.assertNotRegex(block, r"opacity:\s*0(?![.\d])")


if __name__ == "__main__":
    unittest.main()
