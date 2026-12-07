import json
import subprocess
import unittest
from pathlib import Path

from sitecheck import assert_clean, skip_unless_numbers

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "_data"
RUBY = "/opt/homebrew/opt/ruby@3.3/bin/ruby"
NAMES = ["profile", "experience", "education", "projects", "recognition", "skills"]


def load(name):
    out = subprocess.run(
        [RUBY, "-ryaml", "-rjson", "-e", "puts JSON.dump(YAML.load_file(ARGV[0]))",
         str(DATA / f"{name}.yml")],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)


def raw_all():
    return "\n".join((DATA / f"{n}.yml").read_text(encoding="utf-8") for n in NAMES)


class DataTests(unittest.TestCase):
    def test_experience_titles_and_order(self):
        xp = load("experience")
        self.assertEqual(
            [e["title"] for e in xp],
            ["Artificial Intelligence Developer Intern", "Data Scientist",
             "Explore Intern", "Student Ambassador", "Growth Operations Analyst Intern"])
        orgs = [e["org"] for e in xp]
        for got, want in zip(orgs, ["RBC", "Cemex Ventures", "Microsoft",
                                    "Microsoft Learn Student Ambassadors", "DiDi"]):
            self.assertTrue(got.startswith(want), (got, want))

    def test_didi_from_linkedin(self):
        didi = load("experience")[4]
        self.assertEqual(didi["location"], "Mexico City")
        self.assertEqual(didi["start"], "Jun 2021")
        self.assertEqual(didi["end"], "Jan 2022")

    def test_rbc_numbers(self):
        rbc = load("experience")[0]
        self.assertIn("0.979", " ".join(rbc["bullets"]))
        self.assertNotIn("0.985", raw_all())
        self.assertNotIn("+3%", raw_all())

    def test_profile_contacts(self):
        p = load("profile")
        self.assertEqual(p["emails"], ["alvarolopez@cs.toronto.edu", "alvarod.911@gmail.com"])
        self.assertEqual(p["links"]["linkedin"], "https://www.linkedin.com/in/alvarolpzc")
        self.assertEqual(p["links"]["github"], "https://github.com/alvarolpz011")
        self.assertEqual(p["availability"], "Toronto · open to full-time roles from January 2027")

    def test_no_phone_anywhere_in_data(self):
        assert_clean(self, raw_all())
        skip_unless_numbers(self)

    def test_education_entries(self):
        ed = load("education")
        self.assertEqual([e["school"] for e in ed],
                         ["University of Toronto", "University of California, Berkeley",
                          "Tecnológico de Monterrey"])
        tec = ed[2]
        self.assertEqual(tec["degree"], "BSc, Data Science and Mathematics Engineering")
        self.assertIn("GPA 96.2/100", tec["details"])

    def test_recognition_items(self):
        titles = " | ".join(r["title"] for r in load("recognition"))
        for want in ["Vector Scholarship in AI", "Data Science Student Society",
                     "TeensInAI Global Hackathon", "BBC", "Academic Scholarship",
                     "CSC148", "Outstanding Student in Athletics"]:
            self.assertIn(want, titles)
        self.assertNotRegex(raw_all(), r"(?i)baccalaureate|\bIB\b")

    def test_skills_and_projects(self):
        s = load("skills")
        self.assertEqual(len(s["groups"]), 4)
        self.assertEqual([l["name"] for l in s["languages"]], ["Spanish", "English", "French"])
        self.assertEqual(len(load("projects")), 2)


if __name__ == "__main__":
    unittest.main()
