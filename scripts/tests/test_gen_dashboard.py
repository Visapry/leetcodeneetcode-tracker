import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import gen_dashboard as g

DASH = pathlib.Path(__file__).resolve().parents[2] / "grafana" / "dashboards"


def test_committed_dashboards_are_up_to_date():
    assert json.loads((DASH / "leetcode.json").read_text(encoding="utf-8")) == json.loads(json.dumps(g.dash))
    assert json.loads((DASH / "leetcode-shared.json").read_text(encoding="utf-8")) == json.loads(json.dumps(g.make_shared(g.dash)))


def test_shared_dashboard_repeats_every_panel_per_user():
    d = g.make_shared(g.dash)
    assert d["uid"] != g.dash["uid"]
    v = d["templating"]["list"][0]
    assert v["multi"] and v["includeAll"]
    assert len(d["panels"]) == 5
    for p in d["panels"]:
        assert p["repeat"] == "user" and p["repeatDirection"] == "h" and p["maxPerRow"] == 2
        assert "$user" in p["title"]
        assert all("user_name = '$user'" in t["rawSql"] for t in p["targets"])
    assert d["annotations"]["list"] == []


def test_per_user_dashboard_is_unchanged_by_sharing():
    before = json.dumps(g.dash, sort_keys=True)
    g.make_shared(g.dash)
    assert json.dumps(g.dash, sort_keys=True) == before
