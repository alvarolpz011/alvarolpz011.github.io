import re
import unittest

import sitecheck
from sitecheck import page

SECTIONS = ["intro", "experience", "research", "projects", "education", "recognition", "skills"]
TITLES = [
    "Artificial Intelligence Developer Intern",
    "Data Scientist",
    "Explore Intern",
    "Student Ambassador",
    "Growth Operations Analyst Intern",
]


class HomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()
        cls.p = page("index.html")

    def test_section_order(self):
        ids = [i for i in self.p.ids if i in SECTIONS]
        self.assertEqual(ids, SECTIONS)
        self.assertIn("contact", self.p.ids)

    def test_experience_rows(self):
        self.assertEqual(len(re.findall(r'<(?:details|div) class="xp[ "]', self.p.raw)), 5)
        self.assertEqual(self.p.raw.count('<details class="xp'), 4)
        empty = re.search(r'<div class="xp xp-empty">.*?</div>\s*</div>', self.p.raw, re.S)
        self.assertIsNotNone(empty)
        self.assertIn("Microsoft Learn Student Ambassadors", empty.group(0))
        self.assertNotIn("<details", empty.group(0))
        for t in TITLES:
            self.assertIn(t, self.p.raw)

    def test_contacts_literal(self):
        for e in ("alvarolopez@cs.toronto.edu", "alvarod.911@gmail.com"):
            self.assertIn(e, self.p.text)
            self.assertIn("mailto:" + e, self.p.links)
        self.assertIn("https://www.linkedin.com/in/alvarolpzc", self.p.links)
        self.assertIn("https://github.com/alvarolpz011", self.p.links)

    def test_cv_link(self):
        self.assertTrue(any(l.endswith("/cv/") for l in self.p.links))

    def test_reveal_classes_present(self):
        self.assertIn("reveal", self.p.classes)
        self.assertIn("rule", self.p.classes)

    def test_availability_line(self):
        self.assertIn("open to full-time roles from January 2027", self.p.text)

    def test_clean_title_and_empty_values(self):
        self.assertNotIn("MScAC graduate", self.p.title)
        self.assertIn("Alvaro Lopez", self.p.title)
        self.assertNotIn("<ul></ul>", self.p.raw.replace("\n", ""))
        self.assertNotIn(" · </", self.p.raw)

    def test_research_section_renders_without_tiles(self):
        self.assertIn("research", self.p.ids)
        self.assertIn("Research", self.p.h2s)


if __name__ == "__main__":
    unittest.main()
