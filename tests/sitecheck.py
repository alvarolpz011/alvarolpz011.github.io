"""Test helpers: build the site and inspect the generated HTML (stdlib only)."""
import os
import re
import subprocess
import unicodedata
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "_site"

_built = False


def build() -> None:
    """Run scripts/build.sh once per process; raise on failure."""
    global _built
    if _built:
        return
    result = subprocess.run(
        [str(REPO / "scripts" / "build.sh")], cwd=REPO, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"build failed ({result.returncode})\n{result.stdout}\n{result.stderr}"
        )
    _built = True


@dataclass
class Page:
    title: str = ""
    text: str = ""
    ids: list = field(default_factory=list)
    links: list = field(default_factory=list)
    images: list = field(default_factory=list)
    figure_images: list = field(default_factory=list)
    alt_missing: list = field(default_factory=list)
    classes: set = field(default_factory=set)
    h2s: list = field(default_factory=list)
    raw: str = ""


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.page = Page()
        self._text = []
        self._skip = 0
        self._in_title = False
        self._title = []
        self._h2 = None
        self._figure = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.page.ids.append(a["id"])
        if a.get("class"):
            self.page.classes.update(a["class"].split())
        if tag == "a" and a.get("href") is not None:
            self.page.links.append(a["href"])
        if tag == "img" and a.get("src") is not None:
            self.page.images.append((a["src"], a.get("alt") or ""))
            if "alt" not in a:
                self.page.alt_missing.append(a["src"])
            if self._figure:
                self.page.figure_images.append((a["src"], a.get("alt") or ""))
        if tag == "figure":
            self._figure += 1
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "h2":
            self._h2 = []

    def handle_endtag(self, tag):
        if tag == "figure" and self._figure:
            self._figure -= 1
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag == "h2" and self._h2 is not None:
            self.page.h2s.append(" ".join("".join(self._h2).split()))
            self._h2 = None

    def handle_data(self, data):
        if self._in_title:
            self._title.append(data)
            return
        if self._skip:
            return
        self._text.append(data)
        if self._h2 is not None:
            self._h2.append(data)


def page(path: str) -> Page:
    raw = (SITE / path).read_text(encoding="utf-8")
    p = _Parser()
    p.feed(raw)
    p.close()
    p.page.title = " ".join("".join(p._title).split())
    p.page.text = re.sub(r"\s+", " ", " ".join(p._text)).strip()
    p.page.raw = raw
    return p.page


def site_files(ext: str) -> list:
    if not ext.startswith("."):
        ext = "." + ext
    return sorted(p for p in SITE.rglob(f"*{ext}") if p.is_file())


def pdf_text(path) -> str:
    p = Path(path)
    if not p.is_absolute():
        p = REPO / p
    return subprocess.run(
        ["pdftotext", str(p), "-"], capture_output=True, text=True, check=True
    ).stdout


# Personal numbers (phone, student number) are never stored in the repository.
# They live in a private file outside it: one `label=digits` pair per line.
# Override the location with the SITE_PRIVATE_NUMBERS environment variable.
DEFAULT_PRIVATE_NUMBERS = Path(REPO).parent / "private" / "forbidden_numbers.txt"


def private_numbers() -> dict:
    """label -> digits from the private file, or {} when the file is absent."""
    path = Path(os.environ.get("SITE_PRIVATE_NUMBERS") or DEFAULT_PRIVATE_NUMBERS)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    out = {}
    for line in lines:
        label, sep, digits = line.partition("=")
        digits = re.sub(r"\D", "", digits)
        if sep and label.strip() and digits:
            out[label.strip()] = digits
    return out


def skip_unless_numbers(testcase) -> None:
    """Skip the calling test when the private numbers file is missing."""
    if not private_numbers():
        testcase.skipTest(
            "private numbers file not found (set SITE_PRIVATE_NUMBERS or create "
            f"{DEFAULT_PRIVATE_NUMBERS}); personal-number checks not run"
        )


def assert_clean(testcase, text: str) -> None:
    """Assert text has no forbidden content (claims always; numbers if available)."""
    testcase.assertEqual(find_forbidden(text), [])


_PSNR_GAIN = re.compile(
    r"\+\s?3\s?%\s*PSNR|(improv\w*|gain\w*|increas\w*)[^.]{0,40}PSNR[^.]{0,20}3\s?%"
)


def _digits(text: str) -> str:
    """Every digit in text (fullwidth and other Unicode digits mapped to ASCII)."""
    out = []
    for ch in text:
        d = unicodedata.digit(ch, None)
        if d is not None:
            out.append(str(d))
    return "".join(out)


def find_forbidden(text: str) -> list:
    """Labels of forbidden content: private numbers (if the file exists) and claims."""
    found = []
    digits = _digits(text)
    for label, value in private_numbers().items():
        if value in digits:
            found.append(label)
    if "0.985" in text:
        found.append("claim:0.985")
    if _PSNR_GAIN.search(text):
        found.append("claim:psnr-gain")
    return found
