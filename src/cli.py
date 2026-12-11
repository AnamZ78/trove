"""Trove command line.

  python3 trove.py search              fetch public feeds, match, save new jobs, write today's report
  python3 trove.py manual [--region X] list companies with no public feed, with careers links
  python3 trove.py list [--status S]   show saved jobs
  python3 trove.py mark KEY STATUS [--note "..."]   track applied / interview / rejected / skipped
  python3 trove.py prep KEY            draft an application from your profile (never submits)
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import store  # noqa: E402
from ats import FeedError, fetch_jobs  # noqa: E402
from matcher import matches  # noqa: E402

COMPANIES = ROOT / "data" / "companies.csv"
SEARCH = ROOT / "config" / "search.json"
PROFILE = ROOT / "config" / "profile.json"
REPORTS = ROOT / "reports"
QUEUE = ROOT / "queue"

# Fields a real application form normally asks for. Any that are null in profile.json are blocked.
REQUIRED_PROFILE_FIELDS = ["name", "email", "phone", "location", "work_authorization",
                           "notice_period", "expected_salary", "preferred_locations"]


def read_companies() -> list[dict]:
    with COMPANIES.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cmd_search(args) -> int:
    cfg = load_json(SEARCH)
    companies = [c for c in read_companies() if c["ats"]]
    db = store.load()
    errors: list[str] = []
    new_hits: list[dict] = []
    scanned = 0

    def fetch(c):
        try:
            return c, fetch_jobs(c["ats"], c["ats_slug"]), None
        except FeedError as e:
            return c, [], str(e)

    with ThreadPoolExecutor(max_workers=8) as pool:
        for c, jobs, err in pool.map(fetch, companies):
            if err:
                errors.append(f"{c['name']}: {err}")
                continue
            scanned += len(jobs)
            for j in jobs:
                if not matches(j.title, j.location, cfg):
                    continue
                key = store.job_key(j.ats, j.slug, j.job_id)
                record = {"company": c["name"], "title": j.title, "location": j.location,
                          "url": j.url, "ats": j.ats, "slug": j.slug}
                if store.add_new(db, key, record):
                    new_hits.append({"key": key, **record})

    store.save(db)
    manual = [c for c in read_companies() if not c["ats"]]
    report = write_report(new_hits, errors, scanned, len(companies), len(manual))
    print(f"scanned {scanned} open jobs across {len(companies)} verified boards")
    print(f"new matches: {len(new_hits)}   fetch errors: {len(errors)}   manual-check companies: {len(manual)}")
    print(f"report: {report}")
    return 0


def write_report(new_hits, errors, scanned, n_boards, n_manual) -> Path:
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"{date.today().isoformat()}.md"
    lines = [f"# Trove report {date.today().isoformat()}", "",
             f"- Open jobs scanned: {scanned} across {n_boards} verified boards",
             f"- New matches: {len(new_hits)}",
             f"- Companies needing a manual check (no public feed): {n_manual}",
             f"- Feed errors: {len(errors)}", ""]
    if new_hits:
        lines += ["## New matches", ""]
        for h in new_hits:
            lines.append(f"- **{h['company']}**: {h['title']} ({h['location']}) - {h['url']}  `{h['key']}`")
        lines.append("")
    if errors:
        lines += ["## Feed errors", ""] + [f"- {e}" for e in errors] + [""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def cmd_manual(args) -> int:
    rows = [c for c in read_companies() if not c["ats"]]
    if args.region:
        rows = [c for c in rows if args.region.lower() in c["region_group"].lower()]
    for c in sorted(rows, key=lambda r: r["name"].lower()):
        link = c["careers_url"] or "(no careers link in tracker - search for it)"
        print(f"{c['name']} | {c['region_group']} | {link}")
    print(f"\n{len(rows)} companies to check by hand")
    return 0


def cmd_list(args) -> int:
    db = store.load()
    items = [(k, v) for k, v in db.items() if not args.status or v["status"] == args.status]
    for k, v in sorted(items, key=lambda kv: kv[1]["first_seen"], reverse=True):
        print(f"{v['status']:<10} {v['first_seen']}  {v['company']} - {v['title']} ({v['location']})\n"
              f"           {v['url']}\n           key: {k}" + (f"\n           note: {v['note']}" if v.get("note") else ""))
    print(f"\n{len(items)} jobs")
    return 0


def cmd_mark(args) -> int:
    db = store.load()
    try:
        store.set_status(db, args.key, args.status, args.note or "")
    except (KeyError, ValueError) as e:
        print(f"error: {e}")
        return 1
    store.save(db)
    print(f"{args.key} -> {args.status}")
    return 0


def cmd_prep(args) -> int:
    db = store.load()
    if args.key not in db:
        print(f"unknown job key: {args.key}")
        return 1
    job = db[args.key]
    profile = load_json(PROFILE)
    missing = [f for f in REQUIRED_PROFILE_FIELDS if not profile.get(f)]
    draft = {
        "job_key": args.key,
        "company": job["company"],
        "title": job["title"],
        "url": job["url"],
        "candidate": {f: profile.get(f) for f in REQUIRED_PROFILE_FIELDS},
        "resume": "Anam_Resume.pdf (master)",
        "blocked_missing_profile_fields": missing,
        "note": "Custom questions on the real application form are not known until it is opened. "
                "Answer those by hand; do not invent answers.",
        "status": "blocked" if missing else "ready_for_review",
        "submitted": False,
    }
    QUEUE.mkdir(exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", args.key)
    out = QUEUE / f"{safe}.json"
    out.write_text(json.dumps(draft, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"draft: {out}")
    print(f"status: {draft['status']}")
    if missing:
        print("fill these in config/profile.json first: " + ", ".join(missing))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="trove")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("search", help="fetch public feeds, match, save, report")
    m = sub.add_parser("manual", help="companies without a public feed")
    m.add_argument("--region", help="filter by region group text")
    lst = sub.add_parser("list", help="show saved jobs")
    lst.add_argument("--status", choices=sorted(store.STATUSES))
    mk = sub.add_parser("mark", help="set a job's status")
    mk.add_argument("key")
    mk.add_argument("status", choices=sorted(store.STATUSES))
    mk.add_argument("--note")
    pr = sub.add_parser("prep", help="draft an application for review")
    pr.add_argument("key")
    args = p.parse_args(argv)
    return {"search": cmd_search, "manual": cmd_manual, "list": cmd_list,
            "mark": cmd_mark, "prep": cmd_prep}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
