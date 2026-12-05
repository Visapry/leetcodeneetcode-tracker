import hmac
import logging
import os

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler

from . import db
from .models import SolveIn
from .resolver import Resolver, UnresolvableDifficulty

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("api")

# Interactive docs are off: the API is public behind the reverse proxy.
app = FastAPI(title="LeetCode tracker", docs_url=None, redoc_url=None, openapi_url=None)
_resolver = None


def get_resolver() -> Resolver:
    global _resolver
    if _resolver is None:
        _resolver = Resolver(os.environ.get("INDEX_PATH", "/srv/index/problems.json"),
                             os.environ.get("INDEX_EXTRA_PATH", "/srv/data/index_extra.json"))
    return _resolver


@app.exception_handler(RequestValidationError)
async def _log_422(request: Request, exc: RequestValidationError):
    log.warning("422 validation failed: %s", [(e["loc"], e["msg"], str(e.get("input"))[:80]) for e in exc.errors()])
    return await request_validation_exception_handler(request, exc)


@app.on_event("startup")
def _startup():
    db.migrate()
    get_resolver()
    if not load_keys():
        log.error("no API keys configured (set API_KEYS=name:key,...): every request will be rejected")


def load_keys() -> dict[str, str]:
    """Map API key -> user name.

    API_KEYS="alice:key1,bob:key2" (names must not contain ':' or ','). If API_KEYS is unset, falls back to the
    single-user API_KEY + USER_NAME pair so existing local setups keep working.
    """
    keys: dict[str, str] = {}
    for part in os.environ.get("API_KEYS", "").split(","):
        name, sep, key = part.strip().partition(":")
        if sep and name.strip() and key.strip():
            keys[key.strip()] = name.strip()
    if not keys and os.environ.get("API_KEY"):
        keys[os.environ["API_KEY"]] = os.environ.get("USER_NAME", "me")
    return keys


def check_key(x_api_key: str | None = Header(default=None)) -> str:
    """Authenticate the request and return the user name that owns the key."""
    user = None
    if x_api_key:
        for key, name in load_keys().items():  # compare against every key so timing does not reveal a match
            if hmac.compare_digest(x_api_key, key):
                user = name
    if user is None:
        raise HTTPException(401, "bad or missing API key")
    return user


@app.post("/api/solves", status_code=201)
def post_solve(body: SolveIn, response: Response, user_name: str = Depends(check_key)):
    try:
        r = get_resolver().resolve(body.site, body.site_slug, body.title, body.difficulty, body.problem_number)
    except UnresolvableDifficulty:
        log.warning("422 cannot determine difficulty for %s %s (payload difficulty=%s)", body.site, body.site_slug, body.difficulty)
        raise HTTPException(422, "cannot determine difficulty")
    row = body.model_dump()
    row.update(user_name=user_name, problem_key=r.problem_key,
               problem_number=r.problem_number,
               title=r.title or body.title, difficulty=r.difficulty, site_difficulty=r.site_difficulty)
    created = db.insert_solve(row)
    log.info("solve %s %s %s -> %s (%s)", body.site, body.submission_id, body.site_slug, r.problem_key,
             "created" if created else "duplicate")
    if not created:
        response.status_code = 200
    return {"created": created, "problem_key": r.problem_key, "difficulty": r.difficulty}


@app.get("/healthz")
def healthz():
    try:
        with db.connect() as c:
            c.execute("SELECT 1")
    except Exception:
        raise HTTPException(503, "database unavailable")
    return {"ok": True}
