import json
from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

H = {"X-API-Key": "k"}


@pytest.fixture()
def client(conn, paths, monkeypatch):
    monkeypatch.setenv("API_KEYS", "alice:k,bob:k2")
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("USER_NAME", raising=False)
    from app import main
    from app.resolver import Resolver
    main._resolver = Resolver(*paths, fetch=lambda u: (_ for _ in ()).throw(RuntimeError("offline")))
    with TestClient(main.app) as c:
        yield c
    main._resolver = None


def body(**kw):
    b = {"site": "leetcode", "submission_id": "100", "site_slug": "two-sum", "solved_at": datetime.now(timezone.utc).isoformat(),
         "active_seconds": 60}
    b.update(kw)
    return b


def rows(conn):
    return conn.execute("SELECT site, user_name, problem_key, problem_number, difficulty, site_difficulty FROM solves ORDER BY id").fetchall()


def test_auth(client, conn):
    assert client.post("/api/solves", json=body(), headers=H).status_code == 201
    assert client.post("/api/solves", json=body(submission_id="2")).status_code == 401
    assert client.post("/api/solves", json=body(submission_id="2"), headers={"X-API-Key": "no"}).status_code == 401
    assert rows(conn)[0][1] == "alice"


def test_each_key_maps_to_its_own_user(client, conn):
    client.post("/api/solves", json=body(submission_id="1"), headers=H)
    client.post("/api/solves", json=body(submission_id="2"), headers={"X-API-Key": "k2"})
    assert [r[1] for r in rows(conn)] == ["alice", "bob"]


def test_legacy_single_key_fallback(client, conn, monkeypatch):
    monkeypatch.delenv("API_KEYS")
    monkeypatch.setenv("API_KEY", "old")
    monkeypatch.setenv("USER_NAME", "carol")
    assert client.post("/api/solves", json=body(), headers=H).status_code == 401
    assert client.post("/api/solves", json=body(), headers={"X-API-Key": "old"}).status_code == 201
    assert rows(conn)[0][1] == "carol"


def test_docs_are_not_exposed(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_body_user_name_ignored(client, conn):
    client.post("/api/solves", json=body(user_name="mallory"), headers=H)
    assert rows(conn)[0][1] == "alice"


@pytest.mark.parametrize("patch", [
    {"site": "other"}, {"difficulty": "Impossible"}, {"active_seconds": -1}, {"active_seconds": 172801},
    {"submission_id": ""}, {"solved_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()}])
def test_validation(client, patch):
    assert client.post("/api/solves", json=body(**patch), headers=H).status_code == 422


def test_idempotent_and_cross_site(client, conn):
    assert client.post("/api/solves", json=body(), headers=H).status_code == 201
    assert client.post("/api/solves", json=body(), headers=H).status_code == 200
    assert len(rows(conn)) == 1
    assert client.post("/api/solves", json=body(site="neetcode", site_slug="two-integer-sum"), headers=H).status_code == 201
    r = rows(conn)
    assert len(r) == 2 and r[0][2] == r[1][2] == "two-sum"


def test_neetcode_difficulty(client, conn):
    client.post("/api/solves", json=body(site="neetcode", site_slug="find-duplicate-integer", difficulty="Medium"), headers=H)
    r = rows(conn)[0]
    assert r[2:] == ("find-the-duplicate-number", 287, "Easy", "Medium")


def test_stale_index_never_rejects(client, conn):
    r = client.post("/api/solves", json=body(site="neetcode", site_slug="new-one", title="New", difficulty="Hard"), headers=H)
    assert r.status_code == 201 and rows(conn)[0][2] == "nc:new-one"


def test_422_without_difficulty(client):
    assert client.post("/api/solves", json=body(site="neetcode", site_slug="new-one"), headers=H).status_code == 422


def test_healthz(client):
    assert client.get("/healthz").status_code == 200


def test_rekey_repairs_fallback(client, conn, paths):
    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts"))
    from rekey import rekey
    from app.resolver import Resolver
    client.post("/api/solves", json=body(site="neetcode", site_slug="flip-game", title="Flip", difficulty="Easy"), headers=H)
    assert rows(conn)[0][2] == "nc:flip-game"
    idx = json.load(open(paths[0]))
    idx["neetcode"]["flip-game"] = {"leetcode_slug": "flip-game", "title": "Flip Game", "difficulty": "Easy"}
    json.dump(idx, open(paths[0], "w"))
    assert rekey(conn, Resolver(*paths, fetch=lambda u: ""))== 1
    assert rows(conn)[0][2:4] == ("flip-game", 293)
    assert rekey(conn, Resolver(*paths, fetch=lambda u: "")) == 0
