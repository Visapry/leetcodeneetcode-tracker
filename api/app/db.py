import os
import pathlib

import psycopg

MIGRATIONS = pathlib.Path(__file__).resolve().parent.parent / "migrations"


def dsn() -> str:
    return os.environ.get("DATABASE_URL") or (
        "postgresql://{u}:{p}@{h}:5432/{d}".format(
            u=os.environ.get("POSTGRES_USER", "leetcode"), p=os.environ.get("POSTGRES_PASSWORD", ""),
            h=os.environ.get("POSTGRES_HOST", "postgres"), d=os.environ.get("POSTGRES_DB", "leetcode")))


def connect():
    return psycopg.connect(dsn(), autocommit=True)


def migrate():
    with connect() as c:
        for f in sorted(MIGRATIONS.glob("*.sql")):
            c.execute(f.read_text(encoding="utf-8"))


INSERT = """
INSERT INTO solves (site, submission_id, user_name, site_slug, problem_key, problem_number, title,
  difficulty, site_difficulty, lang, started_at, solved_at, active_seconds, wall_seconds,
  attempt_count, solo_solve, used_hints, opened_solutions)
VALUES (%(site)s, %(submission_id)s, %(user_name)s, %(site_slug)s, %(problem_key)s, %(problem_number)s,
  %(title)s, %(difficulty)s, %(site_difficulty)s, %(lang)s, %(started_at)s, %(solved_at)s,
  %(active_seconds)s, %(wall_seconds)s, %(attempt_count)s, %(solo_solve)s, %(used_hints)s,
  %(opened_solutions)s)
ON CONFLICT (site, submission_id) DO NOTHING
RETURNING id
"""


def insert_solve(row: dict) -> bool:
    """True if a new row was created, False if it already existed."""
    with connect() as c:
        return c.execute(INSERT, row).fetchone() is not None
