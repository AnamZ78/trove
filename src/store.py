"""Local state: every job seen, its status, and your notes. Stored in data/seen.json."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEN = ROOT / "data" / "seen.json"
STATUSES = {"new", "applied", "interview", "rejected", "skipped"}


def load() -> dict:
    if SEEN.exists():
        return json.loads(SEEN.read_text(encoding="utf-8"))
    return {}


def save(db: dict) -> None:
    SEEN.parent.mkdir(parents=True, exist_ok=True)
    SEEN.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")


def job_key(ats: str, slug: str, job_id: str) -> str:
    return f"{ats}:{slug}:{job_id}"


def add_new(db: dict, key: str, record: dict) -> bool:
    """Insert a job if unseen. Returns True when it was new."""
    if key in db:
        return False
    db[key] = {**record, "first_seen": date.today().isoformat(), "status": "new", "note": ""}
    return True


def set_status(db: dict, key: str, status: str, note: str = "") -> None:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {sorted(STATUSES)}")
    if key not in db:
        raise KeyError(f"unknown job key: {key}")
    db[key]["status"] = status
    db[key]["updated"] = date.today().isoformat()
    if note:
        db[key]["note"] = note
