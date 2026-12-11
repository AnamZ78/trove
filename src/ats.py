"""Read public, unauthenticated job-board feeds (Greenhouse, Lever, Ashby).

These are the same JSON endpoints the companies publish for their own career
pages. No login, no form submission, no scraping of logged-in sites.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

USER_AGENT = "job-hunt-automation/1.0 (+https://github.com/AnamZ78/job-hunt-automation)"
TIMEOUT = 20


class FeedError(Exception):
    pass


@dataclass(frozen=True)
class Job:
    ats: str
    slug: str
    job_id: str
    title: str
    location: str
    url: str
    updated: str = ""


def _get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise FeedError(f"HTTP {e.code} for {url}") from e
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise FeedError(f"{type(e).__name__} for {url}: {e}") from e


def fetch_greenhouse(slug: str) -> list[Job]:
    data = _get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
    out = []
    for j in data.get("jobs", []):
        out.append(Job(
            ats="greenhouse", slug=slug, job_id=str(j.get("id")),
            title=(j.get("title") or "").strip(),
            location=((j.get("location") or {}).get("name") or "").strip(),
            url=j.get("absolute_url") or "",
            updated=j.get("updated_at") or "",
        ))
    return out


def fetch_lever(slug: str) -> list[Job]:
    data = _get_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    if not isinstance(data, list):
        raise FeedError(f"unexpected Lever payload for {slug}")
    out = []
    for j in data:
        out.append(Job(
            ats="lever", slug=slug, job_id=str(j.get("id")),
            title=(j.get("text") or "").strip(),
            location=((j.get("categories") or {}).get("location") or "").strip(),
            url=j.get("hostedUrl") or "",
            updated=str(j.get("createdAt") or ""),
        ))
    return out


def fetch_ashby(slug: str) -> list[Job]:
    data = _get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    out = []
    for j in data.get("jobs", []):
        out.append(Job(
            ats="ashby", slug=slug, job_id=str(j.get("id")),
            title=(j.get("title") or "").strip(),
            location=(j.get("location") or "").strip(),
            url=j.get("jobUrl") or "",
            updated=j.get("publishedAt") or "",
        ))
    return out


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}


def fetch_jobs(ats: str, slug: str) -> list[Job]:
    if ats not in FETCHERS:
        raise FeedError(f"unknown ats '{ats}'")
    return FETCHERS[ats](slug)
