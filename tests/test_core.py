import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from matcher import matches  # noqa: E402
import store  # noqa: E402
import ats  # noqa: E402

CFG = {
    "titles_include": ["python", "backend", "data engineer"],
    "titles_exclude": ["staff", "intern", "partner"],
    "locations_include": ["dubai", "india"],
    "remote_regions_ok": ["india", "global", "worldwide"],
    "remote_ok": True,
}


def test_matches_relevant_title_and_location():
    assert matches("Python Developer", "Bengaluru, India", CFG)


def test_rejects_excluded_title():
    assert not matches("Python Intern", "Remote", CFG)


def test_rejects_unrelated_title():
    assert not matches("Sales Manager", "Dubai", CFG)


def test_rejects_unknown_location_conservatively():
    assert not matches("Backend Engineer", "", CFG)


def test_country_locked_remote_is_rejected():
    assert not matches("Backend Engineer", "Remote - USA", CFG)
    assert not matches("Backend Engineer", "US - Remote", CFG)
    assert matches("Backend Engineer", "Remote - Global", CFG)


def test_whole_word_title_match():
    assert not matches("Learning & Development Partner - Data Engineering Business", "India", CFG)
    assert matches("Data Engineer", "India", CFG)


def test_seniority_excluded_with_real_config():
    import json
    real = json.loads((Path(__file__).resolve().parent.parent / "config" / "search.json").read_text())
    assert not matches("Staff Backend Engineer", "India", real)
    assert not matches("Engineering Manager, Backend", "India", real)
    assert matches("Python Developer", "Bengaluru, India", real)


def test_store_add_is_idempotent_and_status_validated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "SEEN", tmp_path / "seen.json")
    db = {}
    assert store.add_new(db, "k1", {"company": "X", "title": "t", "location": "l", "url": "u"})
    assert not store.add_new(db, "k1", {"company": "X", "title": "t", "location": "l", "url": "u"})
    store.set_status(db, "k1", "applied", "via careers page")
    assert db["k1"]["status"] == "applied" and db["k1"]["note"] == "via careers page"
    with pytest.raises(ValueError):
        store.set_status(db, "k1", "auto-submitted")
    with pytest.raises(KeyError):
        store.set_status(db, "nope", "applied")
    store.save(db)
    assert store.load()["k1"]["status"] == "applied"


def test_detect_nothing_for_unknown_board_host():
    # Feed parsing is covered by live runs; this just confirms the unknown-ATS guard.
    with pytest.raises(ats.FeedError):
        ats.fetch_jobs("workday", "x")
