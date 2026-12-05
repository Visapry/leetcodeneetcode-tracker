"""Builds index/problems.json mapping LeetCode and NeetCode problem ids. Re-runnable; caches pages."""
import hashlib, json, pathlib, re, sys, time, datetime
import httpx

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "scripts" / ".cache"
OUT = ROOT / "index" / "problems.json"
UA = {"User-Agent": "leetcode-tracker-index-builder/0.1 (personal, self-hosted; low rate)"}
DIFF = {1: "Easy", 2: "Medium", 3: "Hard"}
KNOWN = {"duplicate-integer": "contains-duplicate", "two-integer-sum": "two-sum",
         "find-duplicate-integer": "find-the-duplicate-number", "concatenation-of-array": "concatenation-of-array"}
client = httpx.Client(headers=UA, timeout=30, follow_redirects=True)
_last = [0.0]


def cached(url, name, throttle=False, json_out=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(name.encode()).hexdigest()[:16] + "_" + re.sub(r"\W+", "_", name)[:60])
    if f.exists():
        txt = f.read_text(encoding="utf-8")
    else:
        if throttle:
            wait = 1.0 - (time.time() - _last[0])
            if wait > 0:
                time.sleep(wait)
        r = client.get(url)
        _last[0] = time.time()
        r.raise_for_status()
        txt = r.text
        f.write_text(txt, encoding="utf-8")
    return json.loads(txt) if json_out else txt


LOCAL_LC = ROOT / "leetcodeProblemsAll.txt"  # saved by hand from a browser; the endpoint 403s scripts


def leetcode_table():
    if LOCAL_LC.exists():
        data = json.loads(LOCAL_LC.read_text(encoding="utf-8-sig"))
    else:
        data = cached("https://leetcode.com/api/problems/all/", "lc_all", json_out=True)
    t = {}
    for p in data["stat_status_pairs"]:
        s = p["stat"]
        t[s["question__title_slug"]] = {"number": s["frontend_question_id"], "title": s["question__title"],
                                         "difficulty": DIFF[p["difficulty"]["level"]], "neetcode_id": None}
    return t


def sitemap_ids():
    ids, seen = [], set()
    todo = ["https://neetcode.io/sitemap.xml"]
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        x = cached(u, "sitemap_" + u)
        todo += [m for m in re.findall(r"<loc>\s*([^<\s]+\.xml)\s*</loc>", x)]
        ids += re.findall(r"/problems/([^/<\s]+)", x)
    return sorted(set(ids))


def meta_description(html):
    m = (re.search(r'<meta[^>]+name=["\']description["\'][^>]*content=["\']([^"\']*)', html, re.I)
         or re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*name=["\']description["\']', html, re.I))
    return m.group(1) if m else None


def parse_page(html, by_number):
    """-> (leetcode_slug or None, title or None) ; raises ValueError if no description."""
    d = meta_description(html)
    if d is None:
        raise ValueError("no meta description")
    m = re.match(r"\s*Leetcode\s+(\d+)\.\s*(.*)", d, re.I)
    if m:
        slug = by_number.get(int(m.group(1)))
        if slug is None:
            raise ValueError(f"leetcode number {m.group(1)} unknown")
        return slug, None
    return None, None


def page_title(html):
    m = re.search(r"<title>([^<]*)</title>", html, re.I)
    if not m:
        return None
    return re.split(r"\s+[-|]\s+", m.group(1).strip())[0] or None


def page_difficulty(html):
    m = re.search(r'"difficulty"\s*:\s*"(Easy|Medium|Hard)"', html) or \
        re.search(r'difficulty[^A-Za-z]{1,40}(Easy|Medium|Hard)', html, re.I)
    return m.group(1).capitalize() if m else None


def main():
    lc = leetcode_table()
    by_number = {v["number"]: k for k, v in lc.items()}
    by_title = {}
    for k, v in lc.items():
        by_title.setdefault(v["title"].lower(), []).append(k)
    ids = sitemap_ids()
    print(f"{len(lc)} leetcode problems, {len(ids)} neetcode ids")
    nc, failed = {}, []
    for i, pid in enumerate(ids, 1):
        try:
            html = cached(f"https://neetcode.io/problems/{pid}/question", "nc_" + pid, throttle=True)
            slug, _ = parse_page(html, by_number)
            if slug:
                e = {"leetcode_slug": slug, "title": lc[slug]["title"], "difficulty": lc[slug]["difficulty"]}
                lc[slug]["neetcode_id"] = pid
            else:
                d = page_difficulty(html)
                t = page_title(html)
                # NeetCode pages for some LeetCode problems say "Leetcode undefined.": match by slug, else unique title
                slug = pid if pid in lc else None
                if slug is None and len(by_title.get((t or "").lower(), [])) == 1:
                    slug = by_title[t.lower()][0]
                if slug:
                    nc[pid] = {"leetcode_slug": slug, "title": lc[slug]["title"], "difficulty": lc[slug]["difficulty"]}
                    lc[slug]["neetcode_id"] = pid
                    continue
                if d is None or t is None:
                    raise ValueError("neetcode-only problem without parsable title/difficulty")
                e = {"leetcode_slug": None, "title": t, "difficulty": d}
            nc[pid] = e
        except Exception as exc:
            failed.append((pid, str(exc)))
        if i % 25 == 0:
            print(f"  {i}/{len(ids)}")
    # cross-check against neetcode-gh list
    try:
        site = cached("https://raw.githubusercontent.com/neetcode-gh/leetcode/main/.problemSiteData.json",
                      "problemSiteData", json_out=True)
        theirs = {re.sub(r"/$", "", p.get("link", "")).split("/")[-1] for p in site}
        mine = {v["leetcode_slug"] for v in nc.values() if v["leetcode_slug"]}
        print(f"cross-check: {len(theirs - mine)} slugs in neetcode-gh list not mapped by us; "
              f"{len(mine - theirs)} mapped by us not in their list")
    except Exception as exc:
        print("cross-check skipped:", exc)
    bad = [(k, v) for k, v in KNOWN.items() if nc.get(k, {}).get("leetcode_slug") != v]
    if bad:
        print("KNOWN PAIRS WRONG:", bad)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"built_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                               "leetcode": lc, "neetcode": nc}, indent=1), encoding="utf-8")
    only = [k for k, v in nc.items() if v["leetcode_slug"] is None]
    print(f"NeetCode ids: {len(ids)} | mapped: {len(nc) - len(only)} | neetcode-only: {len(only)} | failed: {len(failed)}")
    for pid, why in failed:
        print("  FAILED", pid, why)
    return 1 if (len(failed) > 0.05 * max(len(ids), 1) or bad) else 0


if __name__ == "__main__":
    sys.exit(main())
