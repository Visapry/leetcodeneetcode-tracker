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

app = FastAPI(title="LeetCode tracker")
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


def check_key(x_api_key: str | None = Header(default=None)):
    expected = os.environ.get("API_KEY", "")
    if not expected or not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(401, "bad or missing API key")


@app.post("/api/solves", status_code=201, dependencies=[Depends(check_key)])
def post_solve(body: SolveIn, response: Response):
    try:
        r = get_resolver().resolve(body.site, body.site_slug, body.title, body.difficulty, body.problem_number)
    except UnresolvableDifficulty:
        log.warning("422 cannot determine difficulty for %s %s (payload difficulty=%s)", body.site, body.site_slug, body.difficulty)
        raise HTTPException(422, "cannot determine difficulty")
    row = body.model_dump()
    row.update(user_name=os.environ.get("USER_NAME", "me"), problem_key=r.problem_key,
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
