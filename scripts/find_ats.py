"""Find public job-board slugs for companies that do not have one in the sheets.

Rule (deliberately strict to avoid matching the wrong company):
  a board is accepted only if its slug EXACTLY equals the company's normalised
  name key (e.g. 'Anthropic' -> boards.greenhouse.io/anthropic), the feed answers
  HTTP 200, and it has at least one open job right now.

Accepted mappings are written to config/ats_overrides.csv so a human can read
and delete any line. Re-run scripts/import_trackers.py afterwards.

Usage: python scripts/find_ats.py <IT_Companies_Job_Tracker.xlsx> <Job_Target_Companies_Tracker.xlsx>
"""

from __future__ import annotations

import csv
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ats import FeedError, fetch_jobs  # noqa: E402

COMPANIES = ROOT / "data" / "companies.csv"
OVERRIDES = ROOT / "config" / "ats_overrides.csv"
ATS_ORDER = ["greenhouse", "lever", "ashby"]


def probe(row: dict) -> tuple[dict, str, int] | None:
    key = row["key"]
    if len(key) < 3:
        return None
    for ats in ATS_ORDER:
        try:
            jobs = fetch_jobs(ats, key)
        except FeedError:
            continue
        if jobs:
            return row, ats, len(jobs)
    return None


def main() -> None:
    with COMPANIES.open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if not r["ats"]]
    print(f"probing {len(rows)} companies without a feed ...")
    accepted = []
    with ThreadPoolExecutor(max_workers=16) as pool:
        for res in pool.map(probe, rows):
            if res:
                accepted.append(res)
    OVERRIDES.parent.mkdir(parents=True, exist_ok=True)
    with OVERRIDES.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "ats", "ats_slug", "open_jobs_at_verify"])
        for row, ats, n in sorted(accepted, key=lambda x: x[0]["name"].lower()):
            w.writerow([row["name"], ats, row["key"], n])
    print(f"accepted {len(accepted)} verified boards -> {OVERRIDES}")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "import_trackers.py"), *sys.argv[1:]], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main()
