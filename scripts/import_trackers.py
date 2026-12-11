"""One-time importer: merge the two Excel trackers into data/companies.csv.

Usage:
    python scripts/import_trackers.py <IT_Companies_Job_Tracker.xlsx> <Job_Target_Companies_Tracker.xlsx>

The Excel files are NOT stored in the repo (they are personal). Only the
normalised company list is written out.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import openpyxl

OUT = Path(__file__).resolve().parent.parent / "data" / "companies.csv"
FIELDS = ["name", "key", "region_group", "hq", "sector", "careers_url", "source", "ats", "ats_slug"]

# Sheets in the IT tracker that have a real company list (README/Master are skipped or merged)
IT_SHEETS = ["FAANG + MANGO", "Global MNC & IT", "UAE-Dubai", "Remote", "Startups (high pay)", "Fortune 500 (Top 100)"]

_SUFFIX = re.compile(r"\b(inc|ltd|limited|llc|corp|corporation|plc|group|co)\b")


def norm_key(name: str) -> str:
    """Stable dedupe key: 'Amazon (AWS)' and 'Amazon / AWS' both map to 'amazon'."""
    n = name.lower()
    n = re.sub(r"\(.*?\)", " ", n)          # drop parenthetical aliases
    n = n.split("/")[0]                     # 'Amazon / AWS' -> 'amazon'
    n = _SUFFIX.sub(" ", n)
    return re.sub(r"[^a-z0-9]", "", n)


def detect_ats(url: str) -> tuple[str, str]:
    """Return (ats, slug) for public job-board URLs we can read without login."""
    if not url:
        return "", ""
    p = urlparse(url)
    host = p.netloc.lower()
    parts = [x for x in p.path.split("/") if x]
    if host in ("boards.greenhouse.io", "job-boards.greenhouse.io") and parts:
        return "greenhouse", parts[0]
    if host == "jobs.lever.co" and parts:
        return "lever", parts[0]
    if host == "jobs.ashbyhq.com" and parts:
        return "ashby", parts[0]
    return "", ""


def is_search_link(url: str) -> bool:
    return "google.com/search" in (url or "")


def rows_from(ws):
    header = [str(c.value).strip() if c.value is not None else "" for c in ws[1]]
    for raw in ws.iter_rows(min_row=2, values_only=True):
        if not any(raw):
            continue
        yield dict(zip(header, raw))


def main(it_path: str, target_path: str) -> None:
    merged: dict[str, dict] = {}

    def add(name, region, hq, sector, url, source):
        name = (name or "").strip()
        if not name:
            return
        key = norm_key(name)
        if not key:
            return
        url = (url or "").strip()
        ats, slug = detect_ats(url)
        rec = merged.get(key)
        if rec is None:
            merged[key] = {
                "name": name, "key": key, "region_group": region or "", "hq": hq or "",
                "sector": sector or "", "careers_url": "" if is_search_link(url) else url,
                "source": source, "ats": ats, "ats_slug": slug,
            }
        else:
            rec["source"] = ";".join(sorted(set(rec["source"].split(";")) | {source}))
            if not rec["careers_url"] and url and not is_search_link(url):
                rec["careers_url"] = url
                rec["ats"], rec["ats_slug"] = ats, slug

    wb = openpyxl.load_workbook(it_path, data_only=True)
    for sheet in IT_SHEETS:
        ws = wb[sheet]
        for r in rows_from(ws):
            if sheet == "Fortune 500 (Top 100)":
                add(r.get("Company"), "Fortune 500", r.get("HQ state"), r.get("Industry"),
                    r.get("Careers link"), "IT:" + sheet)
            elif sheet == "UAE-Dubai":
                add(r.get("Company"), "UAE-Dubai", r.get("HQ / Location"), r.get("Sector"),
                    r.get("Careers link"), "IT:" + sheet)
            elif sheet == "Remote":
                add(r.get("Company"), "Remote", r.get("HQ / Location"), r.get("Sector"),
                    r.get("Careers link"), "IT:" + sheet)
            else:
                add(r.get("Company"), sheet, r.get("HQ"), r.get("Sector") or r.get("Group"),
                    r.get("Careers link"), "IT:" + sheet)

    wb2 = openpyxl.load_workbook(target_path, data_only=True)
    for r in rows_from(wb2["Companies"]):
        # The 'Website' column is a root domain, not a careers page, so no careers_url is taken from it.
        add(r.get("Company"), r.get("Category"), r.get("HQ / Region"), r.get("Sector"),
            "", "Target:Companies")

    # Overrides from the maintainer's hand-verified file win over anything inferred.
    overrides = Path(__file__).resolve().parent.parent / "config" / "ats_overrides.csv"
    if overrides.exists():
        with overrides.open(encoding="utf-8") as f:
            for o in csv.DictReader(f):
                k = norm_key(o["name"])
                if k in merged:
                    merged[k]["ats"], merged[k]["ats_slug"] = o["ats"], o["ats_slug"]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for rec in sorted(merged.values(), key=lambda x: x["name"].lower()):
            w.writerow(rec)

    with_ats = sum(1 for r in merged.values() if r["ats"])
    print(f"companies: {len(merged)} (unique after merge)")
    print(f"with a public ATS feed: {with_ats}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
