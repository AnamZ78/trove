"""Decide whether a job matches the search config. Conservative by design:
an opening with no location, a title that doesn't clearly fit, or a remote role
restricted to another country is not matched."""

from __future__ import annotations

import re


def _has_term(text: str, term: str) -> bool:
    # Whole-word match, so "data engineer" does not match "Data Engineering Business".
    return re.search(rf"\b{re.escape(term)}\b", text) is not None


def matches(title: str, location: str, cfg: dict) -> bool:
    t = (title or "").lower()
    loc = (location or "").lower()
    if not t or not loc:
        return False
    if any(_has_term(t, x) for x in cfg.get("titles_exclude", [])):
        return False
    if not any(_has_term(t, x) for x in cfg.get("titles_include", [])):
        return False
    # Named places (e.g. Bengaluru, Dubai) are always fine.
    if any(_has_term(loc, x) for x in cfg.get("locations_include", [])):
        return True
    # Remote is accepted only when the listing says it is open to you, not a country-locked remote.
    if "remote" in loc:
        return any(_has_term(loc, x) for x in cfg.get("remote_regions_ok", []))
    return False
