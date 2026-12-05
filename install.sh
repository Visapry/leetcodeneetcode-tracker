#!/usr/bin/env bash
# Guided setup for the LeetCode + NeetCode Revision Tracker.
# Safe to re-run: it skips anything that is already done.
set -u
cd "$(dirname "$0")"

# ---- helpers ---------------------------------------------------------------
if [ -t 1 ]; then B=$'\033[1m'; G=$'\033[32m'; Y=$'\033[33m'; R=$'\033[31m'; N=$'\033[0m'; else B=; G=; Y=; R=; N=; fi
step() { printf '\n%s== %s ==%s\n' "$B" "$*" "$N"; }
ok()   { printf '%s✔%s %s\n' "$G" "$N" "$*"; }
warn() { printf '%s!%s %s\n' "$Y" "$N" "$*"; }
die()  { printf '%s✘ %s%s\n' "$R" "$*" "$N" >&2; exit 1; }
ask()  { # ask "prompt" default -> $REPLY
  local d="${2:-}"; printf '%s%s%s ' "$1" "${d:+ [$d]}" ":"; IFS= read -r REPLY || REPLY=""; REPLY="${REPLY:-$d}"; }
yesno() { # yesno "question" default(y/n)
  local d="${2:-n}" a; ask "$1 (y/n)" "$d"; a="$REPLY"; case "$a" in y|Y|yes|YES) return 0;; *) return 1;; esac; }
pause() { printf '%s' "$1 Press Enter when this is done... "; IFS= read -r _ || true; }
envval() { grep -E "^$1=" .env 2>/dev/null | head -1 | cut -d= -f2-; }
setenv() { # setenv KEY VALUE (works without sed -i differences)
  local tmp; tmp="$(mktemp)"; grep -v -E "^$1=" .env > "$tmp"; printf '%s=%s\n' "$1" "$2" >> "$tmp"; cat "$tmp" > .env; rm -f "$tmp"; }
randhex() { if command -v openssl >/dev/null 2>&1; then openssl rand -hex 16; else "$PY" -c 'import secrets;print(secrets.token_hex(16))'; fi; }
open_url() { command -v xdg-open >/dev/null 2>&1 && xdg-open "$1" >/dev/null 2>&1 && return; command -v open >/dev/null 2>&1 && open "$1" >/dev/null 2>&1 && return; command -v start >/dev/null 2>&1 && start "" "$1" >/dev/null 2>&1; return 0; }

PY=""; for c in python3 python; do command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys;sys.exit(sys.version_info<(3,9))' 2>/dev/null && { PY="$c"; break; }; done

# ---- 1. prerequisites ---------------------------------------------------------
step "1/6 Checking prerequisites"
command -v docker >/dev/null 2>&1 || die "Docker is not installed. Install Docker Desktop (https://docs.docker.com/get-docker/), start it, then re-run ./install.sh"
docker compose version >/dev/null 2>&1 || die "'docker compose' (v2) is not available. Update Docker Desktop: https://docs.docker.com/compose/install/"
until docker info >/dev/null 2>&1; do
  warn "The Docker daemon is not running."; pause "Start Docker Desktop (or the docker service) and wait until it says it is running."
done
ok "Docker is running"
command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1 || die "Node.js 20+ (with npm) is needed to build the userscript. Install it from https://nodejs.org/ and re-run."
[ "$(node -p 'process.versions.node.split(".")[0]')" -ge 18 ] || die "Node.js is too old (need 18+, 20 recommended): https://nodejs.org/"
ok "Node $(node -v)"
[ -n "$PY" ] && ok "Python found ($PY)" || warn "Python 3.9+ not found: fine unless you want to rebuild the problem index (step 6)."

# ---- 2. configuration ---------------------------------------------------------
step "2/6 Configuration (.env)"
if [ -f .env ]; then
  ok ".env already exists, keeping it (delete it to start over; note that changing database passwords also needs ./data/postgres removed)"
else
  [ -d data/postgres ] && [ -n "$(ls -A data/postgres 2>/dev/null)" ] && die "./data/postgres already holds a database but .env is missing. Restore your old .env, or move data/postgres away to start fresh."
  [ -n "$PY" ] || command -v openssl >/dev/null 2>&1 || die "Need openssl or Python to generate random secrets."
  cp .env.example .env
  ask "Your name for the dashboard (stored with each solve)" "${USER:-${USERNAME:-me}}"
  NEW_USER="$(printf '%s' "$REPLY" | tr -d ' =:,')"; NEW_USER="${NEW_USER:-me}"
  ask "Grafana admin password (leave empty to generate one)" ""
  setenv GRAFANA_ADMIN_PASSWORD "${REPLY:-$(randhex)}"
  setenv POSTGRES_PASSWORD "$(randhex)"
  setenv GRAFANA_DB_PASSWORD "$(randhex)"
  setenv API_KEYS "$NEW_USER:$(randhex)"
  ok "Wrote .env with generated database passwords and API key"
fi
# API_KEYS is "name:key[,name:key...]"; this script uses the first entry. Older .env files have API_KEY + USER_NAME instead.
if [ -n "$(envval API_KEYS)" ]; then ENTRY="$(envval API_KEYS)"; ENTRY="${ENTRY%%,*}"; USER_NAME="${ENTRY%%:*}"; API_KEY="${ENTRY#*:}"
else USER_NAME="$(envval USER_NAME)"; API_KEY="$(envval API_KEY)"; fi
GPASS="$(envval GRAFANA_ADMIN_PASSWORD)"

# ---- 3. start the stack ---------------------------------------------------------
step "3/6 Starting Postgres, the API and Grafana"
docker compose up -d --build || die "docker compose failed (see output above). Ports 8000 and 3000 on 127.0.0.1 must be free."
printf 'Waiting for the API'
for i in $(seq 1 60); do
  curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1 && break; printf '.'; sleep 2
done; echo
curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1 || die "API did not become healthy. Check: docker compose logs api"
ok "API healthy at http://localhost:8000"
for i in $(seq 1 30); do curl -fsS http://127.0.0.1:3000/api/health >/dev/null 2>&1 && break; sleep 2; done
curl -fsS http://127.0.0.1:3000/api/health >/dev/null 2>&1 && ok "Grafana is up at http://localhost:3000" || warn "Grafana is not answering yet: docker compose logs grafana"
# the API key must be accepted: an empty body with a good key is a 422 (validation), with a bad key a 401
code="$(curl -s -o /dev/null -w '%{http_code}' -X POST -H "X-API-Key: $API_KEY" -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8000/api/solves)"
[ "$code" = "422" ] && ok "API key verified" || warn "Unexpected response $code when checking the API key"

# ---- 4. build the userscript ---------------------------------------------------------
step "4/6 Building the userscript"
(cd userscript && npm install --no-audit --no-fund --silent && npm run --silent build) || die "Userscript build failed."
[ -s userscript/leetcode-tracker.user.js ] && ok "Built userscript/leetcode-tracker.user.js" || die "Userscript file is missing after build."

# ---- 5. install the userscript (manual) ---------------------------------------------------------
step "5/6 Install the userscript in your browser (manual)"
cat <<EOF
Do this in each browser you solve problems in (Chrome, Opera GX, ...):

  a) Install the Tampermonkey extension:
       Chrome / Opera GX:  https://www.tampermonkey.net/
     (Opera GX also needs "Install Chrome Extensions": https://addons.opera.com/extensions/details/install-chrome-extensions/)
  b) In Tampermonkey: Dashboard -> "+" (new script) -> select all, delete, and paste the entire contents of
       $(pwd)/userscript/leetcode-tracker.user.js
     then File -> Save.
  c) Open any problem on https://leetcode.com or https://neetcode.io, click the Tampermonkey icon, and use the menu items:
       "Set backend URL"  ->  http://localhost:8000
       "Set API key"      ->  $API_KEY
EOF
if command -v clip >/dev/null 2>&1; then yesno "Copy the userscript to your clipboard now?" y && clip < userscript/leetcode-tracker.user.js && ok "Copied"
elif command -v pbcopy >/dev/null 2>&1; then yesno "Copy the userscript to your clipboard now?" y && pbcopy < userscript/leetcode-tracker.user.js && ok "Copied"
elif command -v xclip >/dev/null 2>&1; then yesno "Copy the userscript to your clipboard now?" y && xclip -selection clipboard < userscript/leetcode-tracker.user.js && ok "Copied"; fi
pause "Complete steps a-c."

count() { docker compose exec -T postgres psql -U "$(envval POSTGRES_USER)" -d "$(envval POSTGRES_DB)" -tAc "select count(*) from solves where user_name='$USER_NAME'" 2>/dev/null </dev/null | tr -d '[:space:]'; }
echo "To verify the install end to end, solve any problem (a real accepted Submit) on LeetCode or NeetCode."
echo "I will watch for the new row for up to 20 minutes. Type 's' + Enter at any time to skip."
before="$(count)"; verified=0
for i in $(seq 1 600); do
  now="$(count)"
  if [ -n "$now" ] && [ -n "$before" ] && [ "$now" -gt "$before" ]; then verified=1; break; fi
  if IFS= read -r -t 2 ans && [ "$ans" = "s" ]; then break; fi
done
[ "$verified" = 1 ] && ok "Received a solve from the userscript. Install verified." || warn "No solve seen. You can verify later with:  docker compose exec postgres psql -U $(envval POSTGRES_USER) -c 'select * from solves order by id desc limit 3'"

# ---- 6. problem index ---------------------------------------------------------
step "6/6 Problem index"
if [ -s index/problems.json ] && grep -q '"built_at": "2' index/problems.json; then
  ok "index/problems.json is already built (committed with the repo)."
  REBUILD=n; yesno "Rebuild it anyway? (needs a browser step; takes ~20 minutes)" n && REBUILD=y
else REBUILD=y; warn "index/problems.json is missing or a placeholder, building it."; fi
if [ "$REBUILD" = y ]; then
  [ -n "$PY" ] || die "Python 3.9+ is needed to build the index."
  "$PY" -c 'import httpx' 2>/dev/null || { echo "Installing httpx..."; "$PY" -m pip install --quiet httpx || die "pip install httpx failed"; }
  valid_lc() { "$PY" - <<'PYEOF'
import json, sys
try:
    d = json.load(open("leetcodeProblemsAll.txt", encoding="utf-8-sig"))
    assert len(d["stat_status_pairs"]) > 1000
    assert not d.get("user_name"), "user_name is set: this file contains account data"
except Exception as e:
    print("  problem:", e); sys.exit(1)
PYEOF
  }
  until [ -f leetcodeProblemsAll.txt ] && valid_lc; do
    cat <<EOF
LeetCode blocks scripts from its problem list, so you need to save it from your browser:
  1. While logged in or out, open  https://leetcode.com/api/problems/all/  in your browser.
  2. Save the page (Ctrl+S, "Page source"/text) or copy all of it into a new file named:
       $(pwd)/leetcodeProblemsAll.txt
  3. The file must start with {"user_name": "" ...  (empty user_name; it must not contain account data).
EOF
    pause "Save the file."
  done
  ok "leetcodeProblemsAll.txt looks valid"
  "$PY" scripts/build_index.py || warn "build_index.py reported problems (see above); the existing index is kept if it failed before writing."
  docker compose restart api >/dev/null && ok "Restarted API to load the new index"
  yesno "Re-key existing rows against the new index?" y && docker compose exec -T api python scripts/rekey.py </dev/null
fi

cat <<EOF

${G}${B}All done.${N}
  Dashboard : http://localhost:3000   (user: admin, password: $GPASS)
  API       : http://localhost:8000/healthz
  API key   : $API_KEY   (also in .env)
  Backups   : ./scripts/backup.sh
  Stop/start: docker compose down / docker compose up -d
EOF
yesno "Open the dashboard in your browser?" y && open_url http://localhost:3000
exit 0
