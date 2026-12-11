# Trove

A daily job-discovery tool. It reads public job-board feeds (Greenhouse, Lever, Ashby) for the companies in the target list, matches new openings against a search config, and writes a daily report.

## What it does and does not do
- Reads only public, unauthenticated job feeds. It does not log in to LinkedIn, Naukri, or any other site, and it does not scrape pages that block bots.
- Companies without a public feed are listed as manual checks, with their careers links.
- Applications are never submitted automatically. Each match is drafted into a review queue, and an application is only sent after a person approves it.
- Personal data (`config/profile.json`) is kept out of git.

## Manual use
```
python3 trove.py search                      # fetch public feeds, match, save new jobs, write reports/YYYY-MM-DD.md
python3 trove.py list                        # saved jobs with status
python3 trove.py list --status new
python3 trove.py manual --region UAE         # companies with no public feed, with careers links
python3 trove.py prep <job-key>              # draft an application in queue/ (blocked if profile is incomplete)
python3 trove.py mark <job-key> applied --note "applied via careers page"
```
Your personal state (`data/seen.json`, `config/profile.json`) is gitignored. Edit `config/search.json` to change roles and locations.

## Tests
```
python3 -m pytest -q tests
```

## Layout
- `scripts/import_trackers.py`: builds `data/companies.csv` from the trackers.
- `scripts/find_ats.py`: finds verified public job boards; accepted matches go to `config/ats_overrides.csv`.
- `src/ats.py`: reads the public job-board feeds.
- `config/search.json`: roles and locations to match.
- `src/cli.py`, `src/matcher.py`, `src/store.py`: the commands, matching rules, and local state.
- `trove.py`: entry point.
