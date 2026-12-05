import json, os, subprocess, time, uuid
import psycopg, pytest

PG_PORT = 55432


@pytest.fixture(scope="session")
def pg():
    name = "lc-test-" + uuid.uuid4().hex[:6]
    subprocess.run(["docker", "run", "-d", "--rm", "--name", name, "-e", "POSTGRES_PASSWORD=pw", "-e", "POSTGRES_DB=t",
                    "-p", f"127.0.0.1:{PG_PORT}:5432", "postgres:16"], check=True, capture_output=True)
    url = f"postgresql://postgres:pw@127.0.0.1:{PG_PORT}/t"
    for _ in range(60):
        try:
            psycopg.connect(url).close()
            break
        except Exception:
            time.sleep(1)
    else:
        raise RuntimeError("postgres did not start")
    time.sleep(1)
    os.environ["DATABASE_URL"] = url
    yield url
    subprocess.run(["docker", "stop", name], capture_output=True)


@pytest.fixture()
def conn(pg):
    from app import db
    with psycopg.connect(pg, autocommit=True) as c:
        c.execute("DROP TABLE IF EXISTS solves")
        c.execute("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='grafana_ro') THEN CREATE ROLE grafana_ro; END IF; END $$")
        db.migrate()
        yield c


INDEX = {
    "leetcode": {
        "contains-duplicate": {"number": 217, "title": "Contains Duplicate", "difficulty": "Easy", "neetcode_id": "duplicate-integer"},
        "two-sum": {"number": 1, "title": "Two Sum", "difficulty": "Easy", "neetcode_id": "two-integer-sum"},
        "find-the-duplicate-number": {"number": 287, "title": "Find the Duplicate Number", "difficulty": "Easy", "neetcode_id": "find-duplicate-integer"},
        "concatenation-of-array": {"number": 1929, "title": "Concatenation of Array", "difficulty": "Easy", "neetcode_id": "concatenation-of-array"},
        "flip-game": {"number": 293, "title": "Flip Game", "difficulty": "Easy", "neetcode_id": None},
    },
    "neetcode": {
        "duplicate-integer": {"leetcode_slug": "contains-duplicate", "title": "Contains Duplicate", "difficulty": "Easy"},
        "two-integer-sum": {"leetcode_slug": "two-sum", "title": "Two Sum", "difficulty": "Easy"},
        "find-duplicate-integer": {"leetcode_slug": "find-the-duplicate-number", "title": "x", "difficulty": "Medium"},
        "concatenation-of-array": {"leetcode_slug": "concatenation-of-array", "title": "Concatenation of Array", "difficulty": "Easy"},
        "only-here": {"leetcode_slug": None, "title": "Only Here", "difficulty": "Medium"},
    },
}


@pytest.fixture()
def paths(tmp_path):
    p = tmp_path / "problems.json"
    p.write_text(json.dumps(INDEX))
    return str(p), str(tmp_path / "index_extra.json")
