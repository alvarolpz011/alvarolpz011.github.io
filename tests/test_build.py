import unittest

import sitecheck
from sitecheck import REPO, page


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()

    def test_site_builds(self):
        self.assertIn("Alvaro Lopez", page("index.html").title)

    def test_excluded_dirs_not_published(self):
        self.assertFalse((REPO / "_site" / "tests").exists())
        self.assertFalse((REPO / "_site" / "scripts").exists())


if __name__ == "__main__":
    unittest.main()
