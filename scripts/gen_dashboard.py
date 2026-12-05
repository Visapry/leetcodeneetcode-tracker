"""Generates the Grafana dashboards (kept as a script so the 3 bar panels stay identical):
  grafana/dashboards/leetcode.json         per-user view (user dropdown)
  grafana/dashboards/leetcode-shared.json  every selected user side by side (panels repeat per user)
"""
import copy, json, pathlib

DS = {"type": "grafana-postgresql-datasource", "uid": "leetcode-pg"}
COL = {"Easy": "green", "Medium": "orange", "Hard": "red"}


def cum_sql(d):
    return f"""SELECT solved_at AS time,
       n     AS "{d}",
       label AS "{d} label"
FROM (
  SELECT solved_at,
         count(*) OVER (ORDER BY solved_at, id) AS n,
         coalesce('#' || problem_number || ' ', '') || coalesce(title, site_slug) AS label
  FROM solves
  WHERE user_name = '$user' AND difficulty = '{d}'
) t
WHERE $__timeFilter(solved_at)
UNION ALL
-- final point at the right edge of the range so the line keeps flowing to "now"
SELECT $__timeTo(),
       (SELECT count(*) FROM solves WHERE user_name = '$user' AND difficulty = '{d}' AND solved_at <= $__timeTo()),
       NULL
ORDER BY 1;"""


def annotation_sql(d):
    return f"""SELECT solved_at AS time,
       coalesce('#' || problem_number || ' ', '') || coalesce(title, site_slug)
         || ' (' || active_seconds / 60 || 'm ' || active_seconds % 60 || 's)' AS text,
       '{d}' AS tags
FROM solves
WHERE user_name = '$user' AND difficulty = '{d}' AND $__timeFilter(solved_at)
ORDER BY 1;"""


def bucket_sql(d):
    return f"""SELECT b.label AS bucket, count(s.id) AS solves
FROM (VALUES (1,'0-20 min'),(2,'20-40 min'),(3,'40-60 min'),(4,'60+ min')) b(ord, label)
LEFT JOIN solves s
  ON s.user_name = '$user'
 AND s.difficulty = '{d}'
 AND $__timeFilter(s.solved_at)
 AND CASE WHEN s.active_seconds < 1200 THEN 1
          WHEN s.active_seconds < 2400 THEN 2
          WHEN s.active_seconds < 3600 THEN 3
          ELSE 4 END = b.ord
GROUP BY b.ord, b.label
ORDER BY b.ord;"""


PIE_SQL = """SELECT d.difficulty, count(DISTINCT s.problem_key) AS solved
FROM (VALUES (1,'Easy'),(2,'Medium'),(3,'Hard')) d(ord, difficulty)
LEFT JOIN solves s ON s.difficulty = d.difficulty
                  AND s.user_name = '$user'
GROUP BY d.ord, d.difficulty
ORDER BY d.ord;"""


def target(sql, ref="A", fmt="table"):
    return {"datasource": DS, "editorMode": "code", "format": fmt, "rawQuery": True, "rawSql": sql, "refId": ref}


def fixed(c):
    return {"mode": "fixed", "fixedColor": c}


cumulative = {
    "id": 1, "type": "timeseries", "title": "Cumulative solves", "datasource": DS,
    "gridPos": {"h": 10, "w": 24, "x": 0, "y": 0},
    "targets": [target(cum_sql(d), r, "time_series" if False else "table") for d, r in zip(COL, "ABC")],
    "fieldConfig": {
        "defaults": {"custom": {"drawStyle": "line", "lineInterpolation": "stepAfter", "showPoints": "always",
                                "pointSize": 6, "lineWidth": 2, "spanNulls": True},
                     "min": 0, "decimals": 0},
        "overrides": (
            [{"matcher": {"id": "byName", "options": d}, "properties": [{"id": "color", "value": fixed(c)}]}
             for d, c in COL.items()]
            + [{"matcher": {"id": "byRegexp", "options": "/ label$/"},
                "properties": [{"id": "custom.hideFrom", "value": {"legend": True, "viz": True, "tooltip": False}}]}]),
    },
    "options": {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
                "tooltip": {"mode": "all", "sort": "none"}},
}


def bar(i, d, x):
    return {
        "id": i, "type": "barchart", "title": f"Solve time: {d}", "datasource": DS,
        "gridPos": {"h": 9, "w": 8, "x": x, "y": 10},
        "targets": [target(bucket_sql(d))],
        "fieldConfig": {"defaults": {"color": fixed(COL[d]), "decimals": 0, "min": 0}, "overrides": []},
        "options": {"xField": "bucket", "orientation": "vertical", "showValue": "always", "legend": {"showLegend": False},
                    "tooltip": {"mode": "single"}, "xTickLabelRotation": 0},
    }


pie = {
    "id": 5, "type": "piechart", "title": "Unique problems solved", "datasource": DS,
    "gridPos": {"h": 10, "w": 24, "x": 0, "y": 19},
    "targets": [target(PIE_SQL)],
    "fieldConfig": {"defaults": {"decimals": 0}, "overrides": [
        {"matcher": {"id": "byName", "options": d}, "properties": [{"id": "color", "value": fixed(c)}]}
        for d, c in COL.items()]},
    "options": {"pieType": "pie", "displayLabels": ["name", "value", "percent"],
                "reduceOptions": {"calcs": ["lastNotNull"], "fields": "/^solved$/", "values": True},
                "legend": {"displayMode": "table", "placement": "right", "showLegend": True, "values": ["value", "percent"]},
                "tooltip": {"mode": "single"}},
}

dash = {
    "uid": "leetcode-tracker", "title": "LeetCode + NeetCode Revision Tracker", "schemaVersion": 39, "version": 1,
    "editable": True, "refresh": "1m", "time": {"from": "now-30d", "to": "now"}, "timezone": "browser",
    "templating": {"list": [{
        "name": "user", "label": "User", "type": "query", "datasource": DS,
        "query": "SELECT DISTINCT user_name FROM solves ORDER BY 1", "refresh": 1,
        "multi": False, "includeAll": False, "sort": 1,
        "definition": "SELECT DISTINCT user_name FROM solves ORDER BY 1"}]},
    "annotations": {"list": [
        {"name": f"{d} solves", "enable": True, "iconColor": c, "datasource": DS,
         "target": {"datasource": DS, "editorMode": "code", "format": "table", "rawQuery": True,
                    "rawSql": annotation_sql(d), "refId": "Anno"}}
        for d, c in COL.items()]},
    "panels": [cumulative, bar(2, "Easy", 0), bar(3, "Medium", 8), bar(4, "Hard", 16), pie],
}

def make_shared(per_user):
    """Shared view: same panels and SQL, repeated once per selected user, side by side (two per row).

    A repeated panel sees $user as a single value, so the per-user queries work unchanged.
    """
    d = copy.deepcopy(per_user)
    d["uid"], d["title"] = "leetcode-shared", "LeetCode + NeetCode Revision Tracker: shared"
    d["annotations"] = {"list": []}  # annotation SQL is single-user
    d["templating"]["list"][0].update(
        label="Users", multi=True, includeAll=True,
        current={"selected": True, "text": ["All"], "value": ["$__all"]})
    for p in d["panels"]:
        p["repeat"], p["repeatDirection"], p["maxPerRow"] = "user", "h", 2
        p["title"] += " ($user)"
    return d


def write(name, dashboard):
    out = pathlib.Path(__file__).resolve().parent.parent / "grafana" / "dashboards" / name
    out.write_text(json.dumps(dashboard, indent=2), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    write("leetcode.json", dash)
    write("leetcode-shared.json", make_shared(dash))
