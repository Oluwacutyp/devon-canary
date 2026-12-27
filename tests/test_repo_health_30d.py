import repo_health_30d as organ
from datetime import datetime, timezone, timedelta
now = datetime.now(timezone.utc)
fresh = {"full_name": "a/fresh", "pushed_at": now.isoformat(),
         "open_issues": 0, "stargazers_count": 5, "forks_count": 1}
old = {"full_name": "a/old",
       "pushed_at": (now - timedelta(days=400)).isoformat(),
       "open_issues": 9, "stargazers_count": 0, "forks_count": 0}
out = organ.run([fresh, old])
assert out["repos"][0]["repo"] == "a/old", out
assert "a/old" in out["flagged"] and "a/fresh" not in out["flagged"], out
assert out["repos"][-1]["score"] > out["repos"][0]["score"]
print("repo_health_30d test PASS", out["flagged"])
