# Trove

A daily job-discovery tool. It reads public job-board feeds (Greenhouse, Lever, Ashby) for the companies in the target list, matches new openings against a search config, and writes a daily report.

## What it does and does not do
- Reads only public, unauthenticated job feeds. It does not log in to LinkedIn, Naukri, or any other site, and it does not scrape pages that block bots.
- Companies without a public feed are listed as manual checks, with their careers links.
- Applications are never submitted automatically. Each match is drafted into a review queue, and an application is only sent after a person approves it.
- Personal data (`config/profile.json`) is kept out of git.

## Layout
- `scripts/import_trackers.py`: builds `data/companies.csv` from the trackers.
- `scripts/find_ats.py`: finds verified public job boards; accepted matches go to `config/ats_overrides.csv`.
- `src/ats.py`: reads the public job-board feeds.
- `config/search.json`: roles and locations to match.
