# LeetCode + NeetCode Revision Tracker

A Tampermonkey userscript times each problem and posts accepted solves to a local FastAPI backend (Postgres). A provisioned Grafana dashboard reads them.

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) (running) and [Node.js 20+](https://nodejs.org/). Python 3.9+ is only needed to rebuild the problem index.

```sh
git clone <this repo> && cd leetcodeGrafana
./install.sh
```

On Windows run it from Git Bash. The script is safe to re-run and walks you through everything below: it creates `.env` (asking for your name and generating the passwords and API key), starts the stack, builds the userscript, guides you through installing it in your browser, and then waits for your first solve to confirm it works. The sections below describe the same steps by hand.

## Manual setup

### 1. Configure and start the stack

```sh
cp .env.example .env        # then edit USER_NAME and replace every "change-me" value
docker compose up -d --build
```

- Grafana: http://localhost:3000 (user `admin`, password `GRAFANA_ADMIN_PASSWORD`). The dashboard is provisioned.
- API: http://localhost:8000 (`/healthz`). All ports bind to `127.0.0.1`; Postgres is not exposed. Data lives in `./data/postgres`.

Don't change the database passwords in `.env` after the first start unless you also delete `./data/postgres`, or Postgres will keep the old ones.

### 2. Install the userscript

See [Userscript](#userscript) below, then solve a problem on LeetCode or NeetCode. A toast appears and a row shows up on the dashboard.

## Problem index

`index/problems.json` (committed) maps NeetCode ids to LeetCode slugs, numbers, titles and difficulties. It covers all 1104 NeetCode problems in the sitemap.

To rebuild it:

1. LeetCode's `https://leetcode.com/api/problems/all/` returns 403 to scripts (it needs your browser's cookies). Open it in your browser, save the response as `leetcodeProblemsAll.txt` in the project root (gitignored), and check it contains no account data (`user_name` should be empty). If the file is missing, the script tries the endpoint directly and will probably fail.
2. Run:

```sh
pip install httpx
python scripts/build_index.py     # caches pages in scripts/.cache, ~1 s between neetcode.io requests (~20 min first run)
```

It reads the sitemap, fetches each NeetCode problem page and takes the LeetCode number from the meta description (`Leetcode 217. ...`). Pages that say `Leetcode undefined.` are matched by slug, then by a unique exact title. Anything else is NeetCode-only (`nc:<id>` key). It prints a coverage report and exits non-zero if more than 5% of ids failed or a known pair is wrong. The cross-check against neetcode-gh will list about 29 JavaScript-only problems that have no NeetCode page; that is expected.

Then restart the API (`docker compose restart api`) and repair rows stored as `nc:` fallbacks with `docker compose exec api python scripts/rekey.py`. Unknown problems never reject a solve: the API looks them up live and records them in `data/index_extra.json`.

## Userscript

1. `cd userscript && npm install && npm run build` produces `leetcode-tracker.user.js` (`install.sh` does this for you).
2. Install the [Tampermonkey](https://www.tampermonkey.net/) extension in Chrome and in Opera GX (Opera GX also needs [Install Chrome Extensions](https://addons.opera.com/extensions/details/install-chrome-extensions/)).
   In Tampermonkey choose Dashboard, then "+" (new script), delete the template, paste the contents of `userscript/leetcode-tracker.user.js`, and save.
3. On a LeetCode or NeetCode page open the Tampermonkey menu: **Set backend URL** (default `http://localhost:8000`) and **Set API key** (`API_KEY` from `.env`).

Site endpoints and rules are all in `userscript/src/constants.js`.

## Tests

```sh
cd api && pip install -e ".[test]" && pytest     # needs Docker (starts a throwaway postgres on :55432)
cd userscript && npm test
pytest scripts/tests
```

## Backup and restore

```sh
scripts/backup.sh                                                   # writes backups/solves-<time>.sql
docker compose exec -T postgres psql -U leetcode leetcode < backups/solves-XXXX.sql   # restore into an empty db
```

## Manual checklist

1. Install the script in Chrome and Opera GX; set backend URL and API key.
2. Solve an Easy problem on LeetCode: within 5 s a toast appears and a row exists.
3. Solve `duplicate-integer` on NeetCode, then Contains Duplicate on LeetCode: two rows, same `problem_key`; cumulative +2, pie +1.
4. Press Run (not Submit), and submit wrong answers, on both sites: no rows.
5. Keep a problem visible 2 min while another window has focus, then submit: counted. Switch tabs for 2 min first: excluded (±10 s).
6. Reload midway: time carries over.
7. Stop the API, get an Accepted, start the API, reload: the row arrives exactly once.
