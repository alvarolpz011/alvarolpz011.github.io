# alvarolpz011.github.io

Personal site for Alvaro Lopez, built with Jekyll for GitHub Pages (plugins: `jekyll-seo-tag`, `jekyll-sitemap`).

## Preview

- Build: `scripts/build.sh` (output in `_site/`)
- Serve locally with live reload: `scripts/serve.sh`, then open http://127.0.0.1:4000/
- Test: `python3 -m unittest discover -s tests -v`

Prerequisites: `ruby@3.3` from Homebrew (the scripts add it to `PATH`), Bundler gems via `bundle install`, and Poppler (`brew install poppler`) for `pdftotext`, which the tests use to inspect the PDFs.

## Where content lives

- `_data/*.yml`: profile, experience, education, projects, recognition, skills. They feed both the homepage and the printable CV at `/cv/`.
- `_research/*.md`: one write-up per file, rendered at `/research/<slug>/`.
- `assets/css/main.css`, `assets/js/main.js`: plain CSS and JS (no SCSS, no build step).
- `assets/img/research/<slug>/`: figures. `assets/reports/<slug>.pdf`: downloadable reports.
- `_layouts/`, `_includes/`: page templates and partials.

## Add a research write-up

1. Create `_research/<slug>.md` with the front matter used by the existing files (`layout: writeup`, `title`, `short_title`, `context`, `date`, `order`, `people`, `tldr`, `tile_stat`, `tile_figure`, `stats`, `pdf`, `description`; `repo` is optional).
2. Use these H2s, in order: The problem, What I built, Results, What I learned. Add figures with `{% include figure.html src=... alt=... caption=... %}`.
3. Put figures (300 KB or less each) in `assets/img/research/<slug>/` and the report PDF in `assets/reports/<slug>.pdf`. Redact personal data from the PDF first.
4. Add the slug to `WRITEUP_CASES` in `tests/test_writeups.py` and to `SLUGS` in `tests/test_qa.py`, then run the tests.

## Privacy

Personal numbers (phone, student number) must not appear in the site, the PDFs or the tests, and they are not stored in this repository in any form. The privacy tests read them from a private file kept outside the repo:

- Default location: `../private/forbidden_numbers.txt` (the parent folder of the repo, which is not a git repo). Override with the `SITE_PRIVATE_NUMBERS` environment variable.
- Format: one `label=digits` pair per line (`phone=...`, `student-number=...`), digits only.
- `tests/sitecheck.py` (`find_forbidden`) loads it lazily and matches each value as a substring of the page's digits (any formatting, fullwidth digits included). If the file is missing, the personal-number checks are skipped with a message; the claim checks (such as the CV-only figures) still run.

Never copy that file, or its contents, into the repo.
