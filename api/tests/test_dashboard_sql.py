import json, pathlib, re
from datetime import datetime, timedelta, timezone

DASH = json.loads((pathlib.Path(__file__).resolve().parents[2] / "grafana/dashboards/leetcode.json").read_text())
PANELS = {p["id"]: p for p in DASH["panels"]}
NOW = datetime.now(timezone.utc)


def sql(panel, i=0, start=None):
    q = PANELS[panel]["targets"][i]["rawSql"].replace("$user", "u")
    q = q.replace("$__timeTo()", "now()")
    if start is None:
        return q.replace("$__timeFilter(solved_at)", "true").replace("$__timeFilter(s.solved_at)", "true")
    f = f"solved_at >= '{start.isoformat()}'"
    return q.replace("$__timeFilter(solved_at)", f).replace("$__timeFilter(s.solved_at)", f.replace("solved_at", "s.solved_at"))


def add(c, site, sid, key, num, title, diff, secs, when=None, slug=None):
    c.execute("INSERT INTO solves (site,submission_id,user_name,site_slug,problem_key,problem_number,title,difficulty,solved_at,active_seconds)"
              " VALUES (%s,%s,'u',%s,%s,%s,%s,%s,%s,%s)", (site, sid, slug or key, key, num, title, diff, when or NOW, secs))


def test_buckets(conn):
    for i, s in enumerate([1199, 1200, 3599, 3600]):
        add(conn, "leetcode", f"b{i}", f"k{i}", i, "t", "Easy", s)
    assert conn.execute(sql(2)).fetchall() == [("0-20 min", 1), ("20-40 min", 1), ("40-60 min", 1), ("60+ min", 1)]
    assert [r[1] for r in conn.execute(sql(3)).fetchall()] == [0, 0, 0, 0]


def test_cumulative(conn):
    for i in range(4):
        add(conn, "leetcode", f"c{i}", f"k{i}", 217 if i == 0 else None, f"T{i}", "Easy", 10, NOW - timedelta(days=10 - i))
    add(conn, "leetcode", "m", "mm", 5, "M", "Medium", 10)
    rows = conn.execute(sql(1, 0)).fetchall()
    assert [r[1] for r in rows] == [1, 2, 3, 4, 4]  # last row is the extension point at the range end
    assert rows[0][2] == "#217 T0" and rows[1][2] == "T1" and rows[-1][2] is None
    narrowed = conn.execute(sql(1, 0, NOW - timedelta(days=8, hours=1))).fetchall()
    assert [r[1] for r in narrowed] == [3, 4, 4]  # starts at the true running total
    assert [r[1] for r in conn.execute(sql(1, 1)).fetchall()] == [1, 1]


def test_pie(conn):
    assert conn.execute(sql(5)).fetchall() == [("Easy", 0), ("Medium", 0), ("Hard", 0)]
    add(conn, "neetcode", "p1", "contains-duplicate", 217, "CD", "Easy", 5, slug="duplicate-integer")
    add(conn, "leetcode", "p2", "contains-duplicate", 217, "CD", "Easy", 5)
    add(conn, "leetcode", "p3", "contains-duplicate", 217, "CD", "Easy", 5)
    assert conn.execute(sql(5)).fetchall()[0] == ("Easy", 1)


def test_concatenation_example(conn):
    add(conn, "neetcode", "x1", "concatenation-of-array", 1929, "CoA", "Easy", 100, NOW - timedelta(hours=2))
    add(conn, "leetcode", "x2", "concatenation-of-array", 1929, "CoA", "Easy", 100)
    assert [r[1] for r in conn.execute(sql(1, 0)).fetchall()] == [1, 2, 2]
    assert sum(r[1] for r in conn.execute(sql(2)).fetchall()) == 2
    assert conn.execute(sql(5)).fetchall()[0] == ("Easy", 1)


def test_grafana_ro_cannot_insert(conn):
    import psycopg
    conn.execute("GRANT SELECT ON solves TO grafana_ro")
    conn.execute("SET ROLE grafana_ro")
    try:
        conn.execute(sql(5))
        try:
            add(conn, "leetcode", "z", "z", 1, "z", "Easy", 1)
            assert False, "insert should fail"
        except psycopg.errors.InsufficientPrivilege:
            pass
    finally:
        conn.execute("RESET ROLE")


def test_cumulative_extends_when_no_rows_in_range(conn):
    add(conn, "leetcode", "o", "k", 1, "Old", "Easy", 10, NOW - timedelta(days=40))
    rows = conn.execute(sql(1, 0, NOW - timedelta(days=1))).fetchall()
    assert [r[1] for r in rows] == [1]  # only the extension point, at the true running total


def test_annotation_text(conn):
    add(conn, "leetcode", "a", "k", 217, "Contains Duplicate", "Easy", 125)
    q = DASH["annotations"]["list"][0]["target"]["rawSql"].replace("$user", "u").replace("$__timeFilter(solved_at)", "true")
    assert conn.execute(q).fetchall()[0][1:] == ("#217 Contains Duplicate (2m 5s)", "Easy")
