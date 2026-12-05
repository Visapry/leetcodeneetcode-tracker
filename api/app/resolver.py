"""Maps (site, site_slug) to the shared problem: key, number, title, difficulty."""
import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Optional

import httpx

log = logging.getLogger("resolver")
DIFFS = ("Easy", "Medium", "Hard")
DESC_RE = re.compile(r"Leetcode\s+(\d+)\.", re.I)


@dataclass
class Resolved:
    problem_key: str
    problem_number: Optional[int]
    title: Optional[str]
    difficulty: Optional[str]
    site_difficulty: Optional[str]


class UnresolvableDifficulty(Exception):
    pass


def parse_leetcode_number(html: str) -> Optional[int]:
    m = re.search(r'<meta[^>]+name=["\']description["\'][^>]*content=["\']([^"\']*)', html, re.I) or \
        re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*name=["\']description["\']', html, re.I)
    if not m:
        return None
    d = re.match(r"\s*Leetcode\s+(\d+)\.", m.group(1), re.I)
    return int(d.group(1)) if d else None


class Resolver:
    def __init__(self, index_path: str, extra_path: str, fetch=None):
        self.index_path, self.extra_path = index_path, extra_path
        self._fetch = fetch or self._http_fetch
        self.load()

    # -- loading -----------------------------------------------------------
    def load(self):
        idx = {"leetcode": {}, "neetcode": {}}
        if os.path.exists(self.index_path):
            with open(self.index_path, encoding="utf-8") as f:
                idx = json.load(f)
        extra = {"leetcode": {}, "neetcode": {}}
        if os.path.exists(self.extra_path):
            with open(self.extra_path, encoding="utf-8") as f:
                extra = json.load(f)
        self.leetcode = {**idx.get("leetcode", {}), **extra.get("leetcode", {})}
        self.neetcode = {**idx.get("neetcode", {}), **extra.get("neetcode", {})}
        self._extra = {"leetcode": extra.get("leetcode", {}), "neetcode": extra.get("neetcode", {})}
        self._by_number = {v["number"]: k for k, v in self.leetcode.items() if v.get("number") is not None}

    def _save_extra(self):
        os.makedirs(os.path.dirname(self.extra_path) or ".", exist_ok=True)
        with open(self.extra_path, "w", encoding="utf-8") as f:
            json.dump(self._extra, f, indent=2)

    @staticmethod
    def _http_fetch(url: str) -> str:
        r = httpx.get(url, timeout=5, headers={"User-Agent": "leetcode-tracker/0.1 (personal, self-hosted)"},
                      follow_redirects=True)
        r.raise_for_status()
        return r.text

    # -- resolving ---------------------------------------------------------
    def resolve(self, site, site_slug, title=None, difficulty=None, problem_number=None) -> Resolved:
        if site == "leetcode":
            return self._leetcode(site_slug, title, difficulty, problem_number)
        return self._neetcode(site_slug, title, difficulty)

    def _leetcode(self, slug, title, difficulty, number) -> Resolved:
        e = self.leetcode.get(slug)
        if e is None:
            if difficulty not in DIFFS:
                raise UnresolvableDifficulty(slug)
            e = {"number": number, "title": title, "difficulty": difficulty, "neetcode_id": None}
            self.leetcode[slug] = e
            self._extra["leetcode"][slug] = e
            if number is not None:
                self._by_number[number] = slug
            self._save_extra()
            log.warning("resolver fallback: leetcode slug %s not in index; added to index_extra", slug)
        return Resolved(slug, e.get("number"), e.get("title"), e["difficulty"], e["difficulty"])

    def _neetcode(self, nc_id, title, difficulty) -> Resolved:
        e = self.neetcode.get(nc_id)
        if e is None:
            e = self._live_lookup(nc_id)
        site_diff = difficulty if difficulty in DIFFS else (e or {}).get("difficulty")
        slug = (e or {}).get("leetcode_slug")
        if slug and slug in self.leetcode:
            lc = self.leetcode[slug]
            return Resolved(slug, lc.get("number"), lc.get("title"), lc["difficulty"], site_diff)
        # NeetCode-only (or fallback)
        d = (e or {}).get("difficulty") or (difficulty if difficulty in DIFFS else None)
        if d not in DIFFS:
            raise UnresolvableDifficulty(nc_id)
        t = (e or {}).get("title") or title
        return Resolved("nc:" + nc_id, None, t, d, d if e else (site_diff or d))

    def _live_lookup(self, nc_id):
        try:
            html = self._fetch(f"https://neetcode.io/problems/{nc_id}/question")
            n = parse_leetcode_number(html)
            if n is None:
                raise ValueError("no 'Leetcode N.' description")
            slug = self._by_number.get(n)
            if slug is None:
                raise ValueError(f"leetcode number {n} not in index")
            entry = {"leetcode_slug": slug, "title": self.leetcode[slug].get("title"),
                     "difficulty": self.leetcode[slug]["difficulty"]}
            self.neetcode[nc_id] = entry
            self._extra["neetcode"][nc_id] = entry
            self._save_extra()
            return entry
        except Exception as exc:  # never reject a solve because the index is stale
            log.warning("resolver fallback: neetcode id %s live lookup failed: %s", nc_id, exc)
            return None
