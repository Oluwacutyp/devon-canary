"""Born by Devon: repo health scorer."""
from datetime import datetime, timezone

STALE_DAYS = 30

def _age_days(iso):
    if not iso: return 9999
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return 9999
    return max(0, (datetime.now(timezone.utc) - t).days)

def run(repos):
    scored = []
    for r in repos:
        age = _age_days(r.get("pushed_at") or r.get("updated_at"))
        score = 100
        score -= min(50, age // 7 * 5)              # inactivity decay
        score -= min(25, (r.get("open_issues") or 0) * 3)
        score += min(15, (r.get("stargazers_count") or 0))
        score += min(10, (r.get("forks_count") or 0) * 2)
        if r.get("archived"): score -= 60
        score = max(0, min(100, score))
        scored.append({"repo": r.get("full_name"), "score": score,
                       "age_days": age, "stale": age > STALE_DAYS,
                       "open_issues": r.get("open_issues") or 0})
    scored.sort(key=lambda x: x["score"])
    return {"organ": "repo_health", "stale_days": STALE_DAYS,
            "repos": scored,
            "flagged": [x["repo"] for x in scored if x["stale"] or x["score"] < 40]}
