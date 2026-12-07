"""Site-wide privacy, link, accessibility and SEO checks over the built site."""
import posixpath
import re
import unittest
from pathlib import Path
from unittest import mock

import sitecheck
from sitecheck import (SITE, assert_clean, find_forbidden, page, pdf_text, site_files,
                       skip_unless_numbers)

SITE_ORIGIN = "https://alvarolpz011.github.io"
CHECKED_FLOOR = 85  # real count today; raise when pages or links are added
SLUGS = ["ssm-quantization", "diffusion-view-repair"]


def html_pages():
    return [p.relative_to(SITE).as_posix() for p in site_files("html")]


class FindForbiddenTests(unittest.TestCase):
    def _numbers(self, **kw):
        return mock.patch.object(sitecheck, "private_numbers", return_value=kw)

    def test_flags_phone_in_any_format(self):
        with self._numbers(phone="5551234567"):
            for s in ["(555) 123-4567", "555 123 4567", "5551234567", "+1 555.123.4567",
                      "call 555-123-4567 now", "\uff15\uff15\uff15\uff11\uff12\uff13\uff14\uff15\uff16\uff17"]:
                with self.subTest(s=s):
                    self.assertEqual(find_forbidden(s), ["phone"])

    def test_partial_digits_not_flagged(self):
        with self._numbers(phone="5551234567"):
            self.assertEqual(find_forbidden("555 12"), [])
            self.assertEqual(find_forbidden("(555) 123-456"), [])

    def test_flags_student_number(self):
        with self._numbers(**{"student-number": "98765432101"}):
            self.assertEqual(find_forbidden("ID 9876 5432 101"), ["student-number"])
            self.assertEqual(find_forbidden("ID 9876 5432"), [])

    def test_private_file_loading(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "n.txt"
            f.write_text("phone=555-123-4567\n\nbad line\nstudent-number=98765432101\n")
            with mock.patch.dict(os.environ, {"SITE_PRIVATE_NUMBERS": str(f)}):
                self.assertEqual(sitecheck.private_numbers(),
                                 {"phone": "5551234567", "student-number": "98765432101"})
                self.assertEqual(find_forbidden("x (555) 123-4567"), ["phone"])
            with mock.patch.dict(os.environ, {"SITE_PRIVATE_NUMBERS": str(Path(d) / "missing")}):
                self.assertEqual(sitecheck.private_numbers(), {})
                self.assertEqual(find_forbidden("(555) 123-4567 0.985"), ["claim:0.985"])

    def test_flags_claims(self):
        self.assertEqual(find_forbidden("AUC of 0.985"), ["claim:0.985"])
        self.assertEqual(find_forbidden("a +3% PSNR gain"), ["claim:psnr-gain"])
        self.assertEqual(find_forbidden("improved PSNR by 3%"), ["claim:psnr-gain"])
        self.assertEqual(find_forbidden("PSNR 28.1, nothing else"), [])

    def test_clean_text(self):
        self.assertEqual(find_forbidden("Alvaro Lopez, 0.979, 66,901 examples"), [])


class QaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sitecheck.build()

    def test_no_forbidden_strings_in_html(self):
        files = site_files("html")
        self.assertTrue(files)
        for f in files:
            with self.subTest(f=f.relative_to(SITE).as_posix()):
                assert_clean(self, f.read_text(encoding="utf-8"))
        skip_unless_numbers(self)

    def test_no_forbidden_strings_in_pdfs(self):
        files = site_files("pdf")
        self.assertGreaterEqual(len(files), 2)
        for f in files:
            with self.subTest(f=f.relative_to(SITE).as_posix()):
                assert_clean(self, pdf_text(f))
        skip_unless_numbers(self)

    def test_internal_links_resolve(self):
        origin = SITE_ORIGIN
        checked = 0
        for path in html_pages():
            p = page(path)
            refs = list(p.links) + [src for src, _ in p.images]
            refs += re.findall(r'<(?:link|script|source)[^>]+(?:href|src)="([^"]+)"', p.raw)
            refs += re.findall(r'<meta[^>]+property="og:(?:url|image)"[^>]+content="([^"]+)"', p.raw)
            for ref in refs:
                if ref.startswith(origin):
                    ref = ref[len(origin):] or "/"
                if ref.startswith("//") or re.match(r"[a-z][a-z0-9+.-]*:", ref, re.I):
                    continue  # external or non-http (mailto:, https://elsewhere)
                target = ref.split("#")[0].split("?")[0]
                if not target:
                    continue  # fragment-only
                if not target.startswith("/"):
                    base = "/" + path.rsplit("/", 1)[0] + "/" if "/" in path else "/"
                    target = posixpath.normpath(posixpath.join(base, target))
                    if ref.split("#")[0].endswith("/"):
                        target += "/"
                rel = target.lstrip("/")
                f = SITE / (rel + "index.html" if target.endswith("/") else rel)
                checked += 1
                self.assertTrue(f.is_file(), f"{path}: {ref}")
        self.assertGreaterEqual(checked, CHECKED_FLOOR)

    def test_external_links_https(self):
        for path in html_pages():
            for ref in page(path).links:
                if re.match(r"[a-z][a-z0-9+.-]*:", ref, re.I) or ref.startswith("//"):
                    with self.subTest(path=path, ref=ref):
                        self.assertTrue(ref.startswith(("https://", "mailto:")), ref)

    def test_all_images_have_alt(self):
        total = 0
        for path in html_pages():
            pg = page(path)
            self.assertEqual(pg.alt_missing, [], f"{path}: image without alt attribute")
            for src, alt in pg.figure_images:
                self.assertTrue(alt.strip(), f"{path}: empty alt on figure {src}")
            total += len(pg.images)
        self.assertGreater(total, 0)

    def test_sitemap_and_seo(self):
        sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
        locs = re.findall(r"<loc>([^<]+)</loc>", sm)
        for want in ["/cv/"] + [f"/research/{s}/" for s in SLUGS]:
            self.assertTrue(any(l.endswith(want) for l in locs), want)
        for path in html_pages():
            if path == "404.html":
                continue
            with self.subTest(path=path):
                self.assertRegex(page(path).raw, r'<meta property="og:title"')


if __name__ == "__main__":
    unittest.main()
