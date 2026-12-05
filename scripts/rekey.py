"""Recompute problem_key, problem_number, title, difficulty for every row from the current index."""
import pathlib, sys
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "api"), str(pathlib.Path(__file__).resolve().parent.parent)]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from app.resolver import Resolver, UnresolvableDifficulty  # noqa: E402
import _db  # noqa: E402

ROOT = _db.ROOT


def rekey(conn, resolver):
    changed = 0
    rows = conn.execute("SELECT id, site, site_slug, problem_key, problem_number, title, difficulty, site_difficulty "
                        "FROM solves").fetchall()
    for id_, site, slug, key, num, title, diff, sdiff in rows:
        try:
            r = resolver.resolve(site, slug, title, sdiff, num)
        except UnresolvableDifficulty:
            continue
        new = (r.problem_key, r.problem_number, r.title, r.difficulty)
        if new != (key, num, title, diff):
            conn.execute("UPDATE solves SET problem_key=%s, problem_number=%s, title=%s, difficulty=%s WHERE id=%s",
                         (*new, id_))
            changed += 1
    return changed


if __name__ == "__main__":
    res = Resolver(str(ROOT / "index" / "problems.json"), str(ROOT / "data" / "index_extra.json"),
                   fetch=lambda url: (_ for _ in ()).throw(RuntimeError("offline")))
    with _db.connect() as c:
        print("rows changed:", rekey(c, res))
