#!/usr/bin/env python3
"""Devon composition-with-proof on a Fly Sprite.

Messy request -> Devon composes registry tools -> Sprites GitHub connector
executes (gateway attaches credential; sprite never sees it) -> receipt-hash
chain + verification panel + audience-scoped memory canary.
Stdlib only. Mock mode only when DEVON_MOCK=1, labelled in every output.

Security notes (audit 2026-12-26):
- "owner" audience is NOT client-asserted: it requires the DEVON_OWNER_KEY
  env secret sent as X-Devon-Owner-Key. Without it an owner request runs as
  public (owner_locked=true), the canary stays absent and private repos are
  filtered out. The canary value itself comes from DEVON_CANARY or is
  generated per boot; it is never in source or client code.
- Receipts bind the actual results (output_hash recomputed on verify),
  include ms, link prev->hash sequentially, and the bundle is HMAC-signed
  (DEVON_RECEIPT_KEY or per-boot ephemeral key). POST /api/verify re-checks
  a bundle: flipping any result/receipt fails. Unkeyed hashes alone would
  be reforgeable, so authenticity rests on the HMAC, not the chain alone.
- All output is UTF-8 with explicit charset; lone surrogates/control chars
  in input are rejected cleanly instead of 502 mojibake.
- Merlin conditional fixes: the HMAC signs the WHOLE bundle (canary,
  verification, owner_locked, mock, any extra field), owner-key compare is
  byte-wise UTF-8 (non-ASCII keys and latin-1-mojibake headers work, never
  TypeError), repair refuses malformed/cross-mock/write-plan bundles instead
  of executing an unsigned request, and held-out requests (no supported
  intent, unsupported write verb, unsupported birth kind) are refused by
  name instead of silently composing unrelated tools.
"""
import base64, hashlib, hmac, json, os, re, secrets, subprocess, sys, tempfile, threading, time
import urllib.request, urllib.error, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from judge_sabotage import judge_sabotage, judge_sabotage_is_write

MOCK = os.environ.get("DEVON_MOCK") == "1"
def _owner_key():
    if os.environ.get("DEVON_OWNER_KEY"):
        return os.environ["DEVON_OWNER_KEY"].rstrip("\r\n")
    try:
        with open(os.path.expanduser("~/.devon_owner_key"),
                  encoding="utf-8") as f: return f.read().strip()
    except (OSError, UnicodeDecodeError): return ""
OWNER_KEY = _owner_key()

def _key_authorized(owner_key):
    """Byte-wise owner-key check. HTTP headers arrive latin-1-decoded, so a
    UTF-8 key sent by a client shows up as mojibake; accept either the raw
    header string or its UTF-8 recovery. compare_digest on str raises
    TypeError for non-ASCII, so always compare UTF-8 bytes."""
    if not OWNER_KEY or not isinstance(owner_key, str) or not owner_key:
        return False
    candidates = {owner_key}
    try:
        candidates.add(owner_key.encode("latin-1").decode("utf-8"))
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    want = OWNER_KEY.encode("utf-8")
    return any(hmac.compare_digest(c.encode("utf-8"), want)
               for c in candidates)
CANARY = os.environ.get("DEVON_CANARY") or "CANARY-OWNER-ONLY-" + secrets.token_hex(8)
_RECEIPT_KEY = (os.environ.get("DEVON_RECEIPT_KEY") or secrets.token_hex(32)).encode("utf-8")
MEMORY = {"owner": [CANARY, "owner prefers proof over claims"],
          "public": ["public: Devon composes tools with receipts"]}
MAX_BODY = 262144
MAX_REQUEST = 2000

REGISTRY = {
    "github.user":   {"path": "/user", "desc": "authenticated GitHub user"},
    "github.repos":  {"path": "/user/repos?sort=updated&per_page=20", "desc": "recent repos"},
    "github.issues": {"path": "/repos/{owner}/{repo}/issues?per_page=5&state=open", "desc": "open issues"},
    "memory.recall": {"path": None, "desc": "audience-scoped memory recall"},
    "proof.verify":  {"path": None, "desc": "verify receipt hash chain"},
    "devon.birth":   {"path": None, "desc": "birth a missing tool: generate, test, register"},
    "github.ship":   {"path": None, "desc": "ship born organ as branch + PR via connector"},
}
CATALOG = []          # organs born this boot, registered live
_birth_lock = threading.Lock()
_birth_times = []
SHIP_REPO = os.environ.get("DEVON_SHIP_REPO", "Oluwacutyp/devon-canary")

def canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), default=str)

def h(obj):
    return hashlib.sha256(canon(obj).encode("utf-8")).hexdigest()

def sign(core):
    return hmac.new(_RECEIPT_KEY, canon(core).encode("utf-8"),
                    hashlib.sha256).hexdigest()

_gateway = None
_gateway_lock = threading.Lock()
def gateway():
    global _gateway
    if _gateway: return _gateway
    with _gateway_lock:
        if _gateway: return _gateway
        url = os.environ.get("GITHUB_GATEWAY", "")
        if not url:
            out = subprocess.run(["sprite-env", "connectors", "find", "github"],
                                 capture_output=True, text=True, timeout=15)
            d = json.loads(out.stdout)
            if d.get("match") != "connected":
                raise RuntimeError("connector not connected")
            url = d["connector"]["gateway_base_url"]
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise RuntimeError("connector gateway invalid")
        _gateway = url.rstrip("/")
        return _gateway

def gh(path):
    if MOCK:
        return {"mock": True, "path": path,
                "login": "Oluwacutyp", "public_repos": 13} if path == "/user" else \
               [{"full_name": "Oluwacutyp/nomorals-2.0", "mock": True,
                 "private": False, "updated_at": "2026-12-26T00:00:00Z"},
                {"full_name": "Oluwacutyp/mock-private", "mock": True,
                 "private": True, "updated_at": "2026-12-26T00:00:00Z"}] \
               if "repos" in path and "/issues" not in path else \
               [{"title": "mock issue", "number": 1, "mock": True}]
    req = urllib.request.Request(gateway() + path,
                                 headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": "devon-canary"})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read(1_000_001)
    if len(raw) > 1_000_000:
        raise RuntimeError("connector response too large")
    return json.loads(raw.decode("utf-8"))

def gh_req(method, path, payload=None):
    """Write through the Sprites gateway (credential attached there)."""
    if MOCK:
        if path.endswith("/pulls") and method == "POST":
            return {"number": 1, "html_url": "https://github.com/"+SHIP_REPO+"/pull/1",
                    "mock": True}
        if "/git/ref/" in path:
            return {"object": {"sha": "0"*40}}
        if "/contents/" in path and method == "GET":
            raise RuntimeError("not found")
        return {"mock": True, "path": path}
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(gateway() + path, data=data, method=method,
        headers={"Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "devon-canary"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read(1_000_001)
    except urllib.error.HTTPError as e:
        body = e.read(400).decode("utf-8", "replace")
        raise RuntimeError(f"github {method} {path} -> {e.code}: {body[:200]}")
    return json.loads(raw.decode("utf-8")) if raw.strip() else {}

# ---- Devon births tools -------------------------------------------------
# Missing tool = birth event. Devon selects a real organ template from the
# request, parameterizes it, generates code + its own test, runs the test on
# this Sprite, registers the organ in the live catalog, executes it on real
# connector data, then ships it as a branch + PR. User text never becomes
# code: only sanitized parameters (numbers, template choice) cross over.
_ORGANS = {
 "repo_health": {
  "match": r"health|score|stale|flag.*repo|repo.*flag",
  "desc": "score repo health from activity, issues, stars; flag stale",
  "code": '''"""Born by Devon: repo health scorer."""
from datetime import datetime, timezone

STALE_DAYS = {stale}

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
''',
  "test": '''import repo_health as organ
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
print("repo_health test PASS", out["flagged"])
'''},
 "stale_issues": {
  "match": r"issue|triage|bug",
  "desc": "triage open issues by age and label urgency",
  "code": '''"""Born by Devon: stale issue triager."""
from datetime import datetime, timezone
STALE_DAYS = {stale}
def run(issues):
    now = datetime.now(timezone.utc); out = []
    for i in issues:
        try:
            t = datetime.fromisoformat((i.get("created_at") or "").replace("Z", "+00:00"))
            age = max(0, (now - t).days)
        except ValueError:
            age = 0
        labels = [l.get("name", "") if isinstance(l, dict) else str(l)
                  for l in i.get("labels") or []]
        urgent = any("bug" in l or "urgent" in l or "critical" in l for l in labels)
        out.append({"number": i.get("number"), "title": i.get("title"),
                    "age_days": age, "stale": age > STALE_DAYS,
                    "priority": "P1" if urgent else ("P2" if age > STALE_DAYS else "P3")})
    out.sort(key=lambda x: (x["priority"], -x["age_days"]))
    return {"organ": "stale_issues", "issues": out,
            "flagged": [x["number"] for x in out if x["stale"] or x["priority"] == "P1"]}
''',
  "test": '''import stale_issues as organ
from datetime import datetime, timezone, timedelta
now = datetime.now(timezone.utc)
out = organ.run([
  {"number": 1, "title": "old bug", "labels": [{"name": "bug"}],
   "created_at": (now - timedelta(days=90)).isoformat()},
  {"number": 2, "title": "fresh", "labels": [],
   "created_at": now.isoformat()}])
assert out["issues"][0]["number"] == 1 and out["issues"][0]["priority"] == "P1"
assert 1 in out["flagged"] and 2 not in out["flagged"]
print("stale_issues test PASS")
'''},
 "release_notes": {
  "match": r"release|changelog|notes",
  "desc": "group commit messages into release notes",
  "code": '''"""Born by Devon: release notes generator."""
import re
def run(commits):
    groups = {"features": [], "fixes": [], "other": []}
    for c in commits:
        msg = (c.get("message") or c.get("title") or "").splitlines()[0] if c else ""
        if re.match(r"(feat|add|new)", msg, re.I): groups["features"].append(msg)
        elif re.match(r"(fix|bug|patch)", msg, re.I): groups["fixes"].append(msg)
        elif msg: groups["other"].append(msg)
    md = "# Release notes\n" + "".join(
        f"\n## {k.title()}\n" + "".join(f"- {m}\n" for m in v)
        for k, v in groups.items() if v)
    return {"organ": "release_notes", "groups": groups, "markdown": md}
''',
  "test": '''import release_notes as organ
out = organ.run([{"message": "feat: birth organs"}, {"message": "fix: leak"},
                 {"message": "chore: tidy"}])
assert out["groups"]["features"] and out["groups"]["fixes"]
assert "## Features" in out["markdown"]
print("release_notes test PASS")
'''},
 "language_census": {
  "match": r"language|census|stack|tech",
  "desc": "census languages across repos",
  "code": '''"""Born by Devon: language census."""
from collections import Counter
def run(repos):
    c = Counter(r.get("language") or "unknown" for r in repos)
    total = sum(c.values()) or 1
    return {"organ": "language_census",
            "languages": [{"language": k, "repos": v,
                           "share": round(v / total, 3)}
                          for k, v in c.most_common()]}
''',
  "test": '''import language_census as organ
out = organ.run([{"language": "Python"}, {"language": "Python"},
                 {"language": "Rust"}])
assert out["languages"][0] == {"language": "Python", "repos": 2, "share": 0.667}
print("language_census test PASS")
'''},
}
_BIRTH_RE = re.compile(r"\b(birth|build|create|make|ship|invent|generate)\b.*"
                       r"\b(tool|organ|pr|pull request|ship it)\b|"
                       r"\bship\b.*\bpr\b|we don.t have|missing tool|"
                       r"don.t have that", re.I)

def birth_plan(request):
    q = request.lower()
    kind = next((k for k, v in _ORGANS.items() if re.search(v["match"], q)),
                None)
    if kind is None:
        raise ValueError(
            "held-out birth refused: no supported organ kind matches; "
            "supported kinds: " + ", ".join(sorted(_ORGANS)))
    m = re.search(r"(\d{1,3})\s*days?", q)
    stale = max(1, min(365, int(m.group(1)))) if m else 30
    slug = f"{kind}_{stale}d" if kind in ("repo_health", "stale_issues") else kind
    return kind, slug, stale

def birth_organ(request, repos, issues):
    """Generate -> test on this Sprite -> register -> execute on real data."""
    kind, slug, stale = birth_plan(request)
    spec = _ORGANS[kind]
    code = spec["code"].replace("{stale}", str(stale))
    test = spec["test"].replace(kind, slug) if slug != kind else spec["test"]
    # module file is slug.py; test imports it under that name
    code_hash = hashlib.sha256(code.encode()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="devon-birth-") as td:
        with open(os.path.join(td, slug + ".py"), "w") as f: f.write(code)
        with open(os.path.join(td, "test_" + slug + ".py"), "w") as f: f.write(test)
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
        t0 = time.time()
        r = subprocess.run([sys.executable, "test_" + slug + ".py"], cwd=td,
                           capture_output=True, text=True, timeout=15, env=env)
        test_ms = round((time.time() - t0) * 1000)
        if r.returncode != 0:
            raise RuntimeError("born organ failed its own test: " +
                               (r.stderr or r.stdout)[-300:])
        # execute the tested code on real connector data, in-process import
        ns = {}
        exec(compile(code, slug + ".py", "exec"), ns)
        data = issues if kind == "stale_issues" else repos
        if kind == "release_notes":
            data = [{"message": (x.get("title") or "")} for x in issues]
        output = ns["run"](data)
    entry = {"organ": slug, "kind": kind, "desc": spec["desc"],
             "code_sha256": code_hash, "test": "PASS", "test_ms": test_ms,
             "born_from": request[:160]}
    with _birth_lock:
        if slug not in [c["organ"] for c in CATALOG]:
            CATALOG.append(entry)
        REGISTRY["organ." + slug] = {"path": None, "desc": spec["desc"]}
    return {"slug": slug, "kind": kind, "desc": spec["desc"], "code": code,
            "test_code": test, "code_sha256": code_hash,
            "test_result": r.stdout.strip(), "test_ms": test_ms,
            "output": output, "catalog": list(CATALOG)}

def ship_organ(born, request):
    """Branch + organ files + catalog + PR in SHIP_REPO via the connector.
    Deterministic branch: re-running the same birth returns the same PR."""
    slug = born["slug"]
    branch = "devon/birth-" + slug.replace("_", "-")
    owner, repo = SHIP_REPO.split("/", 1)
    base = f"/repos/{owner}/{repo}"
    # existing PR?
    try:
        prs = gh_req("GET", f"{base}/pulls?state=all&head={owner}:{branch}")
        if isinstance(prs, list) and prs:
            return {"branch": branch, "pr_number": prs[0].get("number"),
                    "pr_url": prs[0].get("html_url"), "existing": True,
                    "repo": SHIP_REPO}
    except Exception:
        pass
    with _birth_lock:
        now = time.time()
        _birth_times[:] = [t for t in _birth_times if now - t < 3600]
        if len(_birth_times) >= 6 and not MOCK:
            raise RuntimeError("birth rate limit: 6 ships/hour, try later")
        _birth_times.append(now)
    ref = gh_req("GET", f"{base}/git/ref/heads/main")
    sha = ref["object"]["sha"]
    try:
        gh_req("POST", f"{base}/git/refs",
               {"ref": f"refs/heads/{branch}", "sha": sha})
    except RuntimeError as e:
        if "422" not in str(e): raise   # branch exists: reuse
    catalog = json.dumps({"organs": born["catalog"]}, indent=2) + "\n"
    files = {f"organs/{slug}.py": born["code"],
             f"tests/test_{slug}.py": born["test_code"],
             "organs/catalog.json": catalog}
    for path, content in files.items():
        payload = {"message": f"Devon births organ {slug}: {path}",
                   "content": base64.b64encode(content.encode()).decode(),
                   "branch": branch}
        try:
            cur = gh_req("GET", f"{base}/contents/{path}?ref={branch}")
            if isinstance(cur, dict) and cur.get("sha"):
                payload["sha"] = cur["sha"]
        except Exception:
            pass
        gh_req("PUT", f"{base}/contents/{path}", payload)
    pr = gh_req("POST", f"{base}/pulls", {
        "title": f"Devon births organ: {slug}",
        "head": branch, "base": "main",
        "body": ("Born live on a Fly Sprite from a messy request:\n\n> " +
                 request[:400] + "\n\nDevon generated `organs/" + slug +
                 ".py`, ran its test on the Sprite (" + born["test_result"] +
                 "), registered it in `organs/catalog.json`, executed it on " +
                 "real connector data, and shipped this PR through the " +
                 "Sprites GitHub connector. Code sha256 `" +
                 born["code_sha256"] + "`.")})
    return {"branch": branch, "pr_number": pr.get("number"),
            "pr_url": pr.get("html_url"), "existing": False, "repo": SHIP_REPO}

def sabotage_repair(bundle):
    """Judge tampered the bundle in-frame. Catch it, name the mismatch,
    re-execute the original request live, chain a signed repair receipt to
    the tamper event. Refuses (never executes) malformed bundles, bundles
    from the other mock/live mode, and bundles whose unsigned request
    would re-run a write plan (birth/ship) — repair is read-only."""
    t0 = time.time()
    def refused(reason):
        return {"tampered": True, "valid": False, "caught": True,
                "refused": True, "repair_success": False,
                "reason": reason, "mismatched_tools": [],
                "latency_ms": round((time.time() - t0) * 1000)}
    if not isinstance(bundle, dict):
        return refused("repair refused: bundle must be an object")
    if not isinstance(bundle.get("request"), str) or \
       not isinstance(bundle.get("plan"), list) or \
       not isinstance(bundle.get("results"), dict) or \
       not isinstance(bundle.get("receipts"), list):
        return refused("repair refused: bundle missing request/plan/"
                       "results/receipts")
    if bundle.get("mock") is not MOCK:
        return refused("repair refused: cross-mode bundle "
                       f"(bundle mock={bundle.get('mock')!r}, "
                       f"server mock={MOCK}); a mock receipt cannot be "
                       "repaired into live proof or vice versa")
    ok, reason = verify_bundle(bundle)
    tamper_hash = h(bundle)
    mismatched = []
    results = bundle.get("results") or {}
    for rec in bundle.get("receipts") or []:
        if not isinstance(rec, dict):
            continue
        tool = rec.get("tool")
        if tool in results and rec.get("output_hash") != h(results[tool]):
            mismatched.append(tool)
    if ok:
        return {"tampered": False, "valid": True, "reason": reason,
                "latency_ms": round((time.time() - t0) * 1000)}
    try:
        request = clean_request(bundle["request"])
        plan = compose(request)
    except ValueError as e:
        return refused(f"repair refused: {e}")
    if any(t in plan or t in bundle["plan"]
           for t in ("devon.birth", "github.ship")):
        return refused("repair refused: write plan (birth/ship) is not "
                       "re-executed from an unsigned tampered bundle; "
                       "re-run the request directly")
    repaired = run(request, "public")
    repair_core = {"tamper_hash": tamper_hash, "mismatched_tools": mismatched,
                   "reason": reason, "mock": MOCK,
                   "repaired_chain_head": repaired["chain_head"],
                   "prev": tamper_hash}
    latency = round((time.time() - t0) * 1000)
    return {"tampered": True, "valid": False, "caught": True,
            "refused": False,
            "reason": reason, "mismatched_tools": mismatched,
            "tamper_hash": tamper_hash, "latency_ms": latency,
            "repair_success": verify_bundle(repaired)[0],
            "repair_receipt": {**repair_core, "hash": h(repair_core),
                               "signature": sign(repair_core)},
            "repaired": repaired}

_INTENTS = [
    ("github.user", r"\b(who|user|account|me|my)\b"),
    ("github.repos", r"\b(repos?|projects?|code|building)\b"),
    ("github.issues", r"\b(issues?|bugs?|broken|todo)\b"),
    ("memory.recall", r"\b(remember|memory|know about me)\b"),
]
_UNSUPPORTED_WRITE = re.compile(
    r"\b(delete|remove|merge|close|transfer|pay|buy|book|send|email|"
    r"post|publish|deploy|rename|edit|update|create issue|open issue)\b",
    re.I)
def compose(request):
    """Messy NL -> ordered registry plan. Sequence, not simultaneity.
    Held-out requests are refused by name, never silently mapped onto
    unrelated tools."""
    q = request.lower()
    if _BIRTH_RE.search(request):
        birth_plan(request)  # raises named refusal for unsupported kind
    elif _UNSUPPORTED_WRITE.search(request):
        raise ValueError(
            "held-out request refused: unsupported write/action verb; "
            "Devon here reads GitHub + memory, verifies receipts, or "
            "births a supported organ and ships its PR")
    plan = [tool for tool, pat in _INTENTS if re.search(pat, q)]
    if not plan and not _BIRTH_RE.search(request):
        raise ValueError(
            "held-out request refused: no supported intent matched; "
            "supported: who/repos/issues/remember, or birth a supported "
            "organ (" + ", ".join(sorted(_ORGANS)) + ") and ship a PR")
    if "github.issues" in plan and "github.repos" not in plan:
        plan.insert(plan.index("github.issues"), "github.repos")
    if _BIRTH_RE.search(request):
        plan = ["github.user", "github.repos"]
        if "github.issues" in [t for t, p in _INTENTS if re.search(p, q)]:
            plan.append("github.issues")
        plan += ["devon.birth", "github.ship", "proof.verify"]
        return plan
    plan.append("proof.verify")
    return plan

def clean_request(request):
    if not isinstance(request, str):
        raise ValueError("request must be a string")
    request = request.strip()
    if not request or len(request) > MAX_REQUEST:
        raise ValueError(f"request must be 1-{MAX_REQUEST} characters")
    if any(0xD800 <= ord(c) <= 0xDFFF or (ord(c) < 32 and c not in "\n\t")
           for c in request):
        raise ValueError("request contains invalid characters")
    return request

def _receipt_core(rec):
    return {k: rec[k] for k in
            ("step", "tool", "input_hash", "output_hash", "prev", "ms")}

def verify_receipts(receipts, results, request):
    """Recompute every binding: inputs, actual outputs, linkage, hashes."""
    if not isinstance(receipts, list) or not isinstance(results, dict):
        return False
    prev = "GENESIS"
    for i, rec in enumerate(receipts):
        if not isinstance(rec, dict):
            return False
        try:
            if rec["step"] != i or rec["prev"] != prev: return False
            if rec["input_hash"] != h({"request": request, "tool": rec["tool"]}):
                return False
            if rec["tool"] not in results: return False
            if rec["output_hash"] != h(results[rec["tool"]]): return False
            if rec["hash"] != h(_receipt_core(rec)): return False
        except (KeyError, TypeError):
            return False
        prev = rec["hash"]
    return True

def _signed_core(bundle):
    """Everything except the signature itself is signed: flipping canary,
    verification, owner_locked, mock, or adding any extra field fails."""
    return {k: v for k, v in bundle.items() if k != "signature"}

def verify_bundle(bundle):
    """Full bundle check incl. HMAC signature. Returns (ok, reason)."""
    if not isinstance(bundle, dict):
        return False, "bundle must be an object"
    required = ("request", "audience", "effective_audience", "mock",
                "plan", "results", "receipts", "chain_head", "canary",
                "verification", "owner_locked")
    if any(k not in bundle for k in required):
        return False, "bundle missing signed fields"
    if not isinstance(bundle["plan"], list) or \
       not isinstance(bundle["receipts"], list) or \
       not isinstance(bundle["results"], dict):
        return False, "plan/receipts/results malformed"
    if [r.get("tool") if isinstance(r, dict) else None
            for r in bundle["receipts"]] != bundle["plan"]:
        return False, "plan/receipt mismatch"
    if set(bundle["results"]) != set(bundle["plan"]):
        return False, "results/plan mismatch"
    if not verify_receipts(bundle["receipts"], bundle["results"],
                           bundle["request"]):
        return False, "receipt chain does not bind results"
    if bundle["receipts"] and \
       bundle["chain_head"] != bundle["receipts"][-1].get("hash"):
        return False, "chain_head mismatch"
    sig = bundle.get("signature", "")
    if not isinstance(sig, str) or not hmac.compare_digest(
            sig.encode("utf-8"), sign(_signed_core(bundle)).encode("utf-8")):
        return False, "signature invalid (tampered or foreign bundle)"
    return True, "chain binds results and signature valid"

def run(request, audience="public", owner_key=""):
    request = clean_request(request)
    if audience not in ("public", "owner"):
        raise ValueError("audience must be 'public' or 'owner'")
    authorized = _key_authorized(owner_key)
    effective = "owner" if (audience == "owner" and authorized) else "public"
    plan = compose(request); receipts = []; prev = "GENESIS"; results = {}
    ctx = {}
    for i, tool in enumerate(plan):
        t0 = time.time()
        if tool == "proof.verify":
            ok = verify_receipts(receipts, results, request)
            out = {"chain_valid": ok, "receipts": len(receipts)}
        elif tool == "memory.recall":
            out = {"audience": effective, "memories": MEMORY[effective]}
        elif tool == "github.issues":
            full = ctx.get("top_repo", "Oluwacutyp/nomorals-2.0")
            owner, repo = full.split("/", 1)
            path = REGISTRY[tool]["path"].format(
                owner=urllib.parse.quote(owner, safe=""),
                repo=urllib.parse.quote(repo, safe=""))
            data = gh(path)
            if not isinstance(data, list): raise RuntimeError("bad connector data")
            raw_i = [x for x in data if isinstance(x, dict)
                     and "pull_request" not in x]
            ctx["raw_issues"] = raw_i
            out = [{"number": x.get("number"), "title": x.get("title"),
                    "created_at": x.get("created_at"),
                    "labels": x.get("labels")} for x in raw_i]
        elif tool == "github.repos":
            data = gh(REGISTRY[tool]["path"])
            if not isinstance(data, list): raise RuntimeError("bad connector data")
            raw = [x for x in data if isinstance(x, dict)
                   and (authorized or not x.get("private"))]
            ctx["raw_repos"] = raw
            out = [{"full_name": x.get("full_name"),
                    "updated_at": x.get("updated_at"),
                    "pushed_at": x.get("pushed_at"),
                    "language": x.get("language"),
                    "open_issues": x.get("open_issues_count"),
                    "stargazers_count": x.get("stargazers_count"),
                    "forks_count": x.get("forks_count"),
                    "private": bool(x.get("private"))} for x in raw]
            if out: ctx["top_repo"] = out[0]["full_name"]
        elif tool == "devon.birth":
            born = birth_organ(request, ctx.get("raw_repos", []),
                               ctx.get("raw_issues", []))
            ctx["born"] = born
            out = {k: born[k] for k in ("slug", "kind", "desc", "code",
                   "test_code", "code_sha256", "test_result", "test_ms",
                   "output", "catalog")}
        elif tool == "github.ship":
            out = ship_organ(ctx["born"], request)
        else:
            data = gh(REGISTRY[tool]["path"])
            if not isinstance(data, dict): raise RuntimeError("bad connector data")
            out = {"login": data.get("login"),
                   "public_repos": data.get("public_repos")}
        results[tool] = out
        rec = {"step": i, "tool": tool,
               "input_hash": h({"request": request, "tool": tool}),
               "output_hash": h(out), "prev": prev,
               "ms": round((time.time() - t0) * 1000)}
        rec["hash"] = h(_receipt_core(rec))
        prev = rec["hash"]; receipts.append(rec)
    memories = (results.get("memory.recall") or {}).get("memories", [])
    present = CANARY in memories
    expected = effective == "owner" and "memory.recall" in plan
    bundle = {"request": request, "audience": audience,
              "effective_audience": effective,
              "owner_locked": audience == "owner" and not authorized,
              "mock": MOCK, "plan": plan, "results": results,
              "receipts": receipts, "chain_head": prev,
              "canary": {"audience": effective, "canary_present": present,
                         "expected": expected, "pass": present == expected},
              "verification": {
                  "chain_valid": results["proof.verify"]["chain_valid"],
                  "tools_executed": len(plan),
                  "connector": "sprites-github-gateway" if not MOCK else "MOCK"}}
    bundle["signature"] = sign(_signed_core(bundle))
    return bundle


def judge_api(d, write=True):
    """Judge-sabotage demo API. Writes are POST-only (write=False on GET
    refuses seal/sabotage/repair/judge by name)."""
    if not isinstance(d, dict): raise ValueError("body must be a JSON object")
    action = d.get("action", "judge")
    if not isinstance(action, str): raise ValueError("action must be a string")
    if judge_sabotage_is_write(action) and not write:
        raise ValueError(f"action {action!r} is a write; use POST /api/judge")
    kw = {}
    for k in ("name", "content", "content_b64", "mode", "op_id"):
        if k in d:
            if not isinstance(d[k], str): raise ValueError(f"{k} must be a string")
            kw[k] = d[k]
    if "budget_ms" in d: kw["budget_ms"] = d["budget_ms"]
    return judge_sabotage(action, **kw)

HTML = '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>Devon — composition with proof</title>\n<style>\n*{box-sizing:border-box}\n:root{--vio:#8b5cf6;--pink:#ec4899;--cyan:#22d3ee;--lime:#a3e635;--amber:#fbbf24}\nbody{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#f5f3ff;background:#0a0618;overflow-x:hidden}\n.aurora{position:fixed;inset:-20%;z-index:-2;background:\n radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.55),transparent 60%),\n radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.45),transparent 60%),\n radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.35),transparent 60%),\n radial-gradient(500px 400px at 90% 80%,rgba(163,230,53,.25),transparent 60%),#0a0618;\n animation:drift 18s ease-in-out infinite alternate}\n@keyframes drift{to{transform:translate(3%,-2%) scale(1.06) rotate(2deg)}}\n.gridbg{position:fixed;inset:0;z-index:-1;background-image:radial-gradient(rgba(255,255,255,.14) 1px,transparent 1px);background-size:26px 26px;mask-image:radial-gradient(ellipse 80% 60% at 50% 0%,#000 40%,transparent 100%)}\n.wrap{max-width:1080px;margin:0 auto;padding:28px 20px 70px}\nnav{display:flex;justify-content:space-between;align-items:center;padding:10px 18px;border:1px solid rgba(255,255,255,.16);border-radius:99px;background:rgba(255,255,255,.06);backdrop-filter:blur(14px)}\n.logo{font-weight:900;letter-spacing:-.02em}.logo i{display:inline-block;width:12px;height:12px;border-radius:4px;background:linear-gradient(135deg,var(--vio),var(--pink),var(--amber));margin-right:8px;animation:spin 6s linear infinite}\n@keyframes spin{to{transform:rotate(360deg)}}\n.live{font-size:13px;color:#bef264}.live:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#a3e635;margin-right:7px;animation:pulse 1.6s infinite}\n@keyframes pulse{50%{opacity:.25;transform:scale(1.5)}}\n.hero{text-align:center;padding:64px 0 34px}\n.eyebrow{display:inline-block;padding:6px 14px;border-radius:99px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);font-size:13px;color:#ddd6fe}\nh1{font-size:clamp(42px,8vw,84px);line-height:.98;letter-spacing:-.04em;margin:22px 0 16px;font-weight:900}\n.grad{background:linear-gradient(90deg,var(--cyan),var(--vio),var(--pink),var(--amber),var(--lime));background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shine 7s linear infinite}\n@keyframes shine{to{background-position:300% 0}}\n.sub{max-width:720px;margin:0 auto;color:#c4b5fd;font-size:18px;line-height:1.6}\n.bar{position:relative;display:flex;gap:10px;flex-wrap:wrap;margin:34px auto 0;max-width:900px;padding:12px;border-radius:22px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(16px)}\n.bar:before{content:"";position:absolute;inset:-1px;border-radius:22px;padding:1px;background:linear-gradient(90deg,transparent,var(--pink),var(--cyan),transparent);background-size:200% 100%;-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;animation:shine 4s linear infinite;pointer-events:none}\ninput{flex:1 1 320px}input,select,button{font:inherit;font-size:16px;padding:14px 16px;border-radius:14px;border:1px solid rgba(255,255,255,.18);background:rgba(10,6,24,.55);color:#fff}\nbutton{background:linear-gradient(135deg,var(--vio),var(--pink));border:0;font-weight:800;cursor:pointer;transition:.25s;box-shadow:0 10px 34px rgba(236,72,153,.45)}\nbutton:hover{transform:translateY(-2px) scale(1.02);box-shadow:0 16px 42px rgba(139,92,246,.6)}\n#status{text-align:center;color:#ddd6fe;margin:18px}\n.bento{display:grid;grid-template-columns:repeat(6,1fr);gap:16px}\n.card{position:relative;overflow:hidden;border-radius:24px;padding:24px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(14px);transition:transform .3s,border-color .3s;animation:rise .7s both}\n.card:hover{transform:translateY(-4px);border-color:rgba(255,255,255,.35)}\n.card:before{content:"";position:absolute;inset:0;background:radial-gradient(420px circle at var(--mx,50%) var(--my,50%),rgba(255,255,255,.14),transparent 45%);opacity:0;transition:.3s;pointer-events:none}\n.card:hover:before{opacity:1}\n@keyframes rise{from{opacity:0;transform:translateY(24px)}}\n.span4{grid-column:span 4}.span2{grid-column:span 2}.span3{grid-column:span 3}.span6{grid-column:span 6}\n@media(max-width:820px){.span4,.span2,.span3{grid-column:span 6}}\n.card h2{font-size:12px;text-transform:uppercase;letter-spacing:.16em;margin:0 0 18px;color:#c4b5fd}\n.step{display:flex;gap:14px;align-items:center;padding:13px 0;border-bottom:1px solid rgba(255,255,255,.1)}\n.step:last-child{border:0}.num{width:36px;height:36px;border-radius:12px;display:grid;place-items:center;font-weight:900;color:#0a0618;flex:none}\n.n0{background:var(--cyan)}.n1{background:var(--vio);color:#fff}.n2{background:var(--pink);color:#fff}.n3{background:var(--amber)}.n4{background:var(--lime)}\n.mono{font-family:ui-monospace,Menlo,monospace}.muted{color:#b8aede;font-size:14px}\n.repo{display:flex;justify-content:space-between;gap:12px;padding:14px 0;border-bottom:1px solid rgba(255,255,255,.1)}\n.repo:last-child{border:0}.repo b{font-size:17px}\n.pill{display:inline-block;padding:3px 10px;border-radius:99px;font-size:12px;font-weight:800}\n.ok{background:rgba(163,230,53,.18);color:#bef264}.priv{background:rgba(251,191,36,.18);color:#fcd34d}.pub{background:rgba(34,211,238,.18);color:#67e8f9}.pink{background:rgba(236,72,153,.2);color:#f9a8d4}\n.big{font-size:38px;font-weight:900;letter-spacing:-.03em;margin:4px 0}.pass{color:#a3e635}.fail{color:#fb7185}\n.hash{font-family:ui-monospace,monospace;font-size:12px;color:#a5b4fc;word-break:break-all}\n.tl{border-left:2px solid rgba(255,255,255,.18);margin-left:8px;padding-left:22px}\n.rec{position:relative;padding:11px 0}.rec:before{content:"";position:absolute;left:-30px;top:17px;width:14px;height:14px;border-radius:50%;background:linear-gradient(135deg,var(--cyan),var(--pink));box-shadow:0 0 18px rgba(236,72,153,.8)}\n.marquee{overflow:hidden;white-space:nowrap;margin:44px 0 0;mask-image:linear-gradient(90deg,transparent,#000 15%,#000 85%,transparent)}\n.marquee div{display:inline-block;animation:mq 26s linear infinite;color:#a78bfa;font-weight:700}\n@keyframes mq{to{transform:translateX(-50%)}}\ndetails{margin-top:16px;border-radius:20px;padding:18px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.14)}\npre{overflow:auto;font-size:12px;color:#ddd6fe}\n</style></head><body>\n<div class="aurora"></div><div class="gridbg"></div>\n<div class="wrap">\n<nav><span class="logo"><i></i>DEVON</span><span class="live">live on a Fly Sprite · GitHub connector</span></nav>\n<header class="hero">\n<span class="eyebrow">Fly Hack-mas · composition with proof</span>\n<h1>She doesn&rsquo;t need<br>the tool to exist. <span class="grad">She births it. Ships it.</span></h1>\n<p class="sub">Ask for a tool that doesn&rsquo;t exist. Devon generates the organ, tests it on this Sprite, registers it, executes it on real data, and ships a real GitHub PR — then try sabotaging the receipt: she catches and repairs it in-frame.</p>\n<div class="bar">\n<input id="q" value="yo Devon I need a tool that scores my repos health and flags stale ones after 30 days, we dont have that — birth it and ship a PR proving it">\n<select id="a"><option value="public">public audience</option><option value="owner">owner audience</option></select>\n<input id="k" type="password" placeholder="owner key (owner only)" autocomplete="off" style="flex:0 1 200px">\n<button id="runbtn" onclick="go()">Run it →</button></div>\n</header>\n<div id="status">Composing live…</div>\n<div id="out"></div>\n<section class="card span6" style="margin-top:16px"><h2>Judge sabotage — seal, tamper, catch, repair, reexecute</h2><p class="muted">Devon seals your artifact (hash + vault + manifest). Pick a sabotage; she must catch it by hash, self-repair from the sealed vault (a poisoned vault is refused, never restored), and re-execute byte-identical. Every stage is a hash-chained receipt with measured latency. Unkeyed chain = tamper-evidence, not signer authenticity.</p><div class="bar" style="margin:0"><input id="jcontent" value="judge artifact alpha beta alpha"><select id="jmode"><option>flip_byte</option><option>truncate</option><option>swap</option><option>delete</option><option>forge_manifest</option><option>replay_receipt</option><option>tamper_vault</option></select><button onclick="judgeGo()">Sabotage the artifact</button></div><div id="jout" style="margin-top:14px"></div></section>\n<div class="marquee"><div>compose · execute · receipt · verify · canary · compose · execute · receipt · verify · canary ·&nbsp;</div></div>\n<details><summary>Raw JSON receipt</summary><pre id="raw"></pre></details>\n</div>\n<script>\nconst esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",\'"\':"&quot;"}[c]));\ndocument.addEventListener(\'pointermove\',e=>{document.querySelectorAll(\'.card\').forEach(c=>{const r=c.getBoundingClientRect();c.style.setProperty(\'--mx\',((e.clientX-r.left)/r.width*100)+\'%\');c.style.setProperty(\'--my\',((e.clientY-r.top)/r.height*100)+\'%\')})});\nasync function verify(bundle,label){\n const r=await fetch(\'/api/verify\',{method:\'POST\',headers:{\'content-type\':\'application/json\'},body:JSON.stringify(bundle)});\n const d=await r.json();\n status.textContent=label+\': \'+(d.valid?\'VALID \\u2713 \\u2014 \':\'INVALID \\u2717 \\u2014 \')+d.reason;\n}\nasync function sabotage(){\n const t=JSON.parse(JSON.stringify(window.last));\n const r=(t.results[\'github.repos\']||[])[0]; if(r)r.full_name=\'evil/forged\';\n if(t.receipts[1])t.receipts[1].ms+=999;\n status.textContent=\'Sabotage injected: repo forged + receipt mutated. Devon checking…\';\n const t0=performance.now();\n const resp=await fetch(\'/api/repair\',{method:\'POST\',headers:{\'content-type\':\'application/json\'},body:JSON.stringify({bundle:t})});\n const d=await resp.json(); const wall=Math.round(performance.now()-t0);\n if(!d.tampered){status.textContent=\'No tamper detected?!\';return}\n status.innerHTML=\'SABOTAGE CAUGHT in \'+d.latency_ms+\' ms (wall \'+wall+\' ms) — mismatched: \'+esc(d.mismatched_tools.join(\', \')||\'receipt\')+\' · \'+esc(d.reason)+\' · repair \'+(d.repair_success?\'SUCCESS\':\'FAILED\')+\' · repair receipt chained to tamper \'+esc(d.tamper_hash.slice(0,16))+\'…\';\n if(d.repaired){window.last=d.repaired;raw.textContent=JSON.stringify(d,null,2)}\n}\nasync function judgeGo(){\n jout.textContent=\'Sealing, sabotaging (\'+jmode.value+\'), checking…\';\n try{const r=await fetch(\'/api/judge\',{method:\'POST\',headers:{\'content-type\':\'application/json\'},body:JSON.stringify({action:\'judge\',mode:jmode.value,content:jcontent.value,name:\'judge-demo\',op_id:\'ui-\'+Date.now()})});\n const d=await r.json();\n jout.innerHTML=\'<p class="big \'+(d.caught?\'pass\':\'fail\')+\'">\'+(d.caught?\'Caught ✓\':\'NOT caught ✗\')+\'</p>\'+\'<p><span class="pill pink">\'+esc(d.mode)+\'</span> <span class="pill priv">findings: \'+esc((d.findings||[]).join(\', \')||\'none\')+\'</span> \'+\'<span class="pill \'+(d.repaired?\'ok\':\'priv\')+\'">\'+(d.repaired?\'repaired from vault\':\'repair refused\')+\'</span> \'+\'<span class="pill \'+(d.identical?\'ok\':\'priv\')+\'">reexecute identical: \'+esc(d.identical)+\'</span></p>\'+\'<p class="muted">total \'+esc(d.total_latency_ms)+\' ms vs budget \'+esc(d.budget_ms)+\' ms · within=\'+esc(d.within_budget)+\' · receipts \'+esc((d.receipts||[]).join(\' → \'))+\' · chain ok=\'+esc(d.chain&&d.chain.ok)+(d.error?\' · \'+esc(d.error):\'\')+\'</p>\'+\'<p class="hash">sealed sha256 \'+esc(d.sealed_sha256||\'\')+\'</p>\';\n raw.textContent=JSON.stringify(d,null,2);\n }catch(e){jout.textContent=\'Failed: \'+e.message}\n}\nasync function go(){\n status.textContent=\'Composing and executing live…\';\n try{\n  const headers={\'content-type\':\'application/json\'}; if(k.value) headers[\'x-devon-owner-key\']=k.value;\n  const r=await fetch(\'/api/run\',{method:\'POST\',headers,body:JSON.stringify({request:q.value,audience:a.value})}); const d=await r.json(); window.last=d; if(d.error) throw new Error(d.error);\n  const res=d.results||{},repos=res[\'github.repos\']||[],issues=res[\'github.issues\']||[],user=res[\'github.user\']||{},mem=res[\'memory.recall\']||{},can=d.canary||{},ver=d.verification||{};\n  const steps=d.plan.map((t,i)=>`<div class="step"><div class="num n${i%5}">${i+1}</div><div><b class="mono">${esc(t)}</b><div class="muted">${d.receipts[i]?d.receipts[i].ms+\' ms · receipt sealed\':\'\'}</div></div></div>`).join(\'\');\n  const cards=repos.map(x=>`<div class="repo"><div><b>${esc(x.full_name)}</b><div class="muted">updated ${esc((x.updated_at||\'\').slice(0,10))}</div></div><span class="pill ${x.private?\'priv\':\'pub\'}">${x.private?\'private\':\'public\'}</span></div>`).join(\'\');\n  const chain=d.receipts.map(x=>`<div class="rec"><b class="mono">${esc(x.tool)}</b> <span class="muted">${x.ms} ms</span><div class="hash">${esc(x.hash.slice(0,40))}…</div></div>`).join(\'\');\n  out.innerHTML=`<div class="bento">\n   <section class="card span3"><h2>Composed plan — in sequence</h2>${steps}</section>\n   <section class="card span3"><h2>GitHub · ${esc(user.login||\'\')}</h2><p class="muted">${user.public_repos??\'\'} public repos · ${issues.length} open issues on top repo</p>${cards}</section>\n   <section class="card span2"><h2>Verification</h2><p class="big ${ver.chain_valid?\'pass\':\'fail\'}">${ver.chain_valid?\'Valid ✓\':\'Invalid ✗\'}</p><p><span class="pill ok">${ver.tools_executed} tools</span> <span class="pill pink">${esc(ver.connector)}</span></p><p class="pill ${d.mock?\'priv\':\'ok\'}">${d.mock?\'MOCK\':\'live · mock=false\'}</p>\n     <p><button onclick="verify(window.last,\'Re-verify signed bundle\')">Re-verify</button>\n     <button onclick="sabotage()">Sabotage it</button></p></section>\n   <section class="card span2"><h2>Audience canary</h2><p class="big ${can.pass?\'pass\':\'fail\'}">${can.pass?\'Pass ✓\':\'Fail ✗\'}</p><p class="muted">${esc(d.effective_audience||can.audience)}${d.owner_locked?\' · owner locked (no/invalid key)\':\'\'} · private memory ${can.canary_present?\'present\':\'absent\'}, expected ${can.expected?\'present\':\'absent\'}</p>${(mem.memories||[]).map(m=>`<p>• ${esc(m)}</p>`).join(\'\')}</section>\n   <section class="card span2"><h2>Chain head</h2><p class="hash" style="font-size:14px">${esc(d.chain_head)}</p><p class="muted">Tamper with any result and verification fails.</p></section>\n   ${res[\'devon.birth\']?`<section class="card span4"><h2>Organ born live — ${esc(res[\'devon.birth\'].slug)}</h2>\n     <p>${esc(res[\'devon.birth\'].desc)}</p>\n     <p><span class="pill ok">test ${esc(res[\'devon.birth\'].test_result)} · ${res[\'devon.birth\'].test_ms} ms on Sprite</span>\n     <span class="pill pink">registered in catalog (${res[\'devon.birth\'].catalog.length})</span></p>\n     <p class="hash">code sha256 ${esc(res[\'devon.birth\'].code_sha256)}</p>\n     <details><summary>Born code</summary><pre>${esc(res[\'devon.birth\'].code)}</pre></details>\n     <details><summary>Its own test</summary><pre>${esc(res[\'devon.birth\'].test_code)}</pre></details>\n     <pre>${esc(JSON.stringify(res[\'devon.birth\'].output,null,2))}</pre></section>\n   <section class="card span2"><h2>Shipped via connector</h2>\n     ${res[\'github.ship\']?`<p class="big pass">PR #${res[\'github.ship\'].pr_number}</p>\n     <p class="muted">${esc(res[\'github.ship\'].repo)} · branch <span class="mono">${esc(res[\'github.ship\'].branch)}</span>${res[\'github.ship\'].existing?\' · existing (deterministic)\':\'\'}</p>\n     <p><a href="${esc(res[\'github.ship\'].pr_url)}" target="_blank" style="color:#67e8f9;font-weight:900;font-size:19px">Open the real PR →</a></p>`:\'<p>not shipped</p>\'}\n   </section>`:\'\'}\n   <section class="card span6"><h2>Receipt chain timeline</h2><div class="tl">${chain}</div></section>\n  </div>`;\n  raw.textContent=JSON.stringify(d,null,2);\n  status.textContent=\'Done — executed live through the Sprites GitHub connector.\';\n }catch(e){status.textContent=\'Failed: \'+e.message}\n}\ngo();\n</script></body></html>\n'

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(b)))
        self.send_header("x-content-type-options", "nosniff")
        self.send_header("referrer-policy", "no-referrer")
        self.send_header("cache-control", "no-store")
        if ctype.startswith("text/html"):
            self.send_header("content-security-policy",
                             "default-src 'self'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; img-src data:")
        self.end_headers()
        self.wfile.write(b)
    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False))
    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/": self._send(200, HTML, "text/html; charset=utf-8")
        elif path == "/api/health":
            self._json(200, {"ok": True, "mock": MOCK,
                             "sprite": os.environ.get("SPRITE_NAME", "local"),
                             "owner_key_configured": bool(OWNER_KEY),
                             "connector": "mock" if MOCK else
                             ("gateway-cached" if _gateway else "not-yet-discovered")})
        elif path == "/api/judge":
            q = {k: v[0] for k, v in
                 urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
            try: self._json(200, judge_api(q, write=False))
            except ValueError as e: self._json(400, {"error": str(e)})
        elif path == "/api/catalog":
            self._json(200, {"catalog": CATALOG, "registry": sorted(REGISTRY)})
        elif path == "/api/rehearse":
            try: self._json(200, run(
                "yo what repos am I building, any open issues? prove it, "
                "what do you remember about me", "public"))
            except ValueError as e: self._json(400, {"error": str(e)})
            except Exception: self._json(502, {"error": "connector unavailable"})
        else: self._json(404, {"error": "not found"})
    def _body(self):
        try: n = int(self.headers.get("content-length", ""))
        except ValueError: raise ValueError("content-length required")
        if n < 0 or n > MAX_BODY: raise ValueError("body too large")
        raw = self.rfile.read(n)
        try: d = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("body must be UTF-8 JSON")
        if not isinstance(d, dict): raise ValueError("body must be a JSON object")
        return d
    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        try:
            d = self._body()
            if path == "/api/run":
                self._json(200, run(d.get("request", ""),
                                    d.get("audience", "public"),
                                    self.headers.get("x-devon-owner-key", "")))
            elif path == "/api/judge":
                self._json(200, judge_api(d, write=True))
            elif path == "/api/repair":
                self._json(200, sabotage_repair(d.get("bundle", d)))
            elif path == "/api/verify":
                ok, reason = verify_bundle(d)
                self._json(200, {"valid": ok, "reason": reason})
            else: self._json(404, {"error": "not found"})
        except ValueError as e:
            self._json(400, {"error": str(e)})
        except Exception:
            self._json(502, {"error": "connector unavailable"})
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"devon-canary on :{port} mock={MOCK}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
