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
cp .env.example .env        # then set your name in API_KEYS (name:key) and replace every "change-me" value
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
3. On a LeetCode or NeetCode page open the Tampermonkey menu: **Set backend URL** (default `http://localhost:8000`) and **Set API key** (your key from `API_KEYS` in `.env`, the part after the colon).

Site endpoints and rules are all in `userscript/src/constants.js`.

## Cloud deployment (several users)

Run the same stack on a small always-on server (for example an AWS Lightsail Ubuntu instance with a static IP) so friends can post solves and see each other's progress. Dashboards: **LeetCode + NeetCode Revision Tracker** (per user, with a user dropdown) and **...: shared** (every selected user side by side, one panel set per user, two per row). Both come from `scripts/gen_dashboard.py`; edit the script, not the JSON, and re-run it.

**Server setup**

1. Create the instance (Ubuntu 24.04, 2 GB RAM recommended; add 2 GB swap on a 1 GB plan), attach a static IP, and open ports 80 and 443 in its firewall. Allow SSH only from Lightsail's browser SSH (or your own IP).
2. Create two DNS names pointing at the static IP, for example `lc-api.duckdns.org` and `lc-grafana.duckdns.org` (two names, because Grafana has its own `/api/...` routes).
3. Install Docker and git, then `git clone` this repo on the server.
4. Create `.env` there: `cp .env.example .env`, replace every `change-me` value with a fresh secret, list one `name:key` pair per person in `API_KEYS` (`openssl rand -hex 16` makes a key), and uncomment the cloud block (`COMPOSE_PROFILES=cloud`, `API_DOMAIN`, `GRAFANA_DOMAIN`, `GRAFANA_ROOT_URL`, `GRAFANA_COOKIE_SECURE=true`). Don't copy your local `.env`: its database passwords belong to your local data folder.
5. `docker compose up -d --build`. Caddy fetches the HTTPS certificates once both names resolve. Check `https://<API_DOMAIN>/healthz`.
6. Log in to `https://<GRAFANA_DOMAIN>` as `admin`, then add your friend under Administration, Users. New users are Viewers. Sign-up is off.

Only Caddy publishes ports (80 and 443). The API and Grafana stay bound to `127.0.0.1`, Postgres is not exposed, and the API serves only `/api/solves` and `/healthz` (its interactive docs are disabled).

**Moving your local data to the server.** Take a dump with `scripts/backup.sh --data-only` locally, copy it to the server, and load it after the API has started once (so the table exists):
`docker compose exec -T postgres psql -U <POSTGRES_USER> <POSTGRES_DB> < solves-XXXX.sql`
Your rows keep the name they were stored under, so use that same name in `API_KEYS`. A full dump (without `--data-only`) only loads into a database where the table does not exist yet.

**Onboarding a friend.** Build a userscript for the server and send them the file (they need only a browser, not Docker or Node):
`cd userscript && npm install && node build.mjs https://<API_DOMAIN>`
They install Tampermonkey, paste the script, then use the menu to **Set API key** (the key you generated for them). The backend URL is already the default. Send the key privately.

**Backups.** The data lives only on the server's disk, so run `scripts/backup.sh` from cron and copy the dumps somewhere else; provider snapshots are a second layer.

Not covered here: rate limiting beyond Caddy's 64 KB body limit, and automatic userscript updates (friends reinstall the file when it changes).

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
