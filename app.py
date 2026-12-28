#!/usr/bin/env python3
"""Devon — personal agent living on a Fly Sprite (Hack-mas).

Chat + persistent memory/tasks/journal/wallet on Sprite disk; GitHub via
Sprites connector; birth-organ + receipt proof kept as tools.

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
import base64, hashlib, hmac, json, os, re, secrets, shutil, subprocess, sys, tempfile, threading, time
import urllib.request, urllib.error, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from judge_sabotage import judge_sabotage, judge_sabotage_is_write

MOCK = os.environ.get("DEVON_MOCK") == "1"
def build_stamp():
    """Redeploy proof for /api/health: the operator sets DEVON_BUILD_SHA
    to the deployed commit. Only a hex SHA (7-40) is ever echoed; unset
    is named unconfigured and garbage is named invalid, never echoed,
    so a stale Sprite cannot masquerade as the landed head."""
    raw = os.environ.get("DEVON_BUILD_SHA", "").strip()
    if not raw: return {"build_sha": None, "build_stamp": "unconfigured",
                        "build_exact": False}
    if re.fullmatch(r"[0-9a-fA-F]{7,40}", raw):
        # A short stamp is named configured but never exact: only a
        # full-40 stamp can prove the live build is the landed head.
        return {"build_sha": raw.lower(), "build_stamp": "configured",
                "build_exact": len(raw) == 40}
    return {"build_sha": None, "build_stamp": "invalid", "build_exact": False}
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
_connector_fresh_at = ""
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
        if not _gateway_url_ok(url):
            # Credential-bearing gateway URLs are refused, never cached/echoed:
            # the connector attaches auth, the Sprite must not carry it.
            raise RuntimeError("bad_input:connector_gateway")
        _gateway = url.rstrip("/")
        return _gateway

def _gateway_url_ok(url):
    if not isinstance(url, str) or not url.strip(): return False
    parts = urllib.parse.urlsplit(url.strip())
    return (parts.scheme in ("http", "https") and bool(parts.netloc)
            and not parts.username and not parts.password
            and not parts.query and not parts.fragment
            and "@" not in parts.netloc)

def _now():
    import datetime as _dt
    return _dt.datetime.now(_dt.timezone.utc)

def _connector_fresh():
    import datetime as _dt
    if not _connector_fresh_at or MOCK \
            or connector_status() == "not-yet-discovered":
        return False
    try:
        age = (_now() - _dt.datetime.strptime(
            _connector_fresh_at, "%Y-%m-%d %H:%M UTC").replace(
            tzinfo=_dt.timezone.utc)).total_seconds()
        return 0 <= age <= 3600
    except Exception:
        return False

def connector_status():
    if MOCK: return "mock"
    if _gateway: return "gateway-cached"
    if os.environ.get("GITHUB_GATEWAY"): return "gateway-env-configured"
    return "not-yet-discovered"

def sprite_name():
    """Health sprite label: validated name only, secret-shaped/garbage
    env is named invalid and never echoed."""
    raw = os.environ.get("SPRITE_NAME", "local").strip()
    if (re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", raw)
            and not re.search(r"(?i)(ghp_|github_pat_|api[_-]?key|secret|"
                              r"password|passwd|token|private[_-]?key)", raw)):
        return raw
    return "invalid"

def _connector_operator():
    """Non-mutating connector readiness: validates cached/env gateway
    without discovery, caching, or echoing the URL."""
    if MOCK: return "mock", False, []
    if _gateway:
        return (("gateway-cached", True, []) if _gateway_url_ok(_gateway)
                else ("bad_input:connector_gateway", False,
                      ["bad_input:connector_gateway"]))
    env_url = os.environ.get("GITHUB_GATEWAY", "")
    if env_url:
        return (("gateway-env-configured", True, [])
                if _gateway_url_ok(env_url)
                else ("bad_input:connector_gateway", False,
                      ["bad_input:connector_gateway"]))
    return "not-yet-discovered", False, []

def sprite_operator_preflight(expected_build=None):
    return video_preflight(expected_build)

def video_preflight(expected_build=None):
    """One-tap recording preflight: exact build + mock + connector state
    + beat order, without running a rehearsal or leaking guest data.
    Garbage expected_build is bad_input, never echoed."""
    stamp = build_stamp()
    if expected_build is None:
        match = "not_requested"
    elif not isinstance(expected_build, str) or not re.fullmatch(
            r"[0-9a-fA-F]{7,40}", expected_build.strip()):
        raise ValueError("bad_input:expected_build")
    elif stamp["build_stamp"] != "configured":
        match = stamp["build_stamp"]  # unconfigured | invalid, named
    else:
        want = expected_build.strip().lower()
        match = ("exact" if stamp["build_exact"] and len(want) == 40
                 and stamp["build_sha"] == want
                 else "prefix" if stamp["build_sha"].startswith(want)
                 or want.startswith(stamp["build_sha"]) else "mismatch")
    connector, connector_ready, errors = _connector_operator()
    missing = []
    if match != "exact": missing.append("expected_build_exact")
    if MOCK: missing.append("mock_off")
    if not connector_ready: missing.append("connector_ready")
    warnings = []
    if not OWNER_KEY: warnings.append("owner_key_not_configured")
    if not os.environ.get("DEVON_RECEIPT_KEY"):
        warnings.append("receipt_key_ephemeral")
    if not os.environ.get("DEVON_CANARY"):
        warnings.append("canary_ephemeral")
    ready = not missing
    return {"ok": ready, "mock": MOCK, **stamp,
            "expected_build_match": match,
            "connector": connector, "connector_ready": connector_ready,
            "operator_status": "ready" if ready else "incomplete",
            "missing": missing, "warnings": warnings, "errors": errors,
            "owner_key_configured": bool(OWNER_KEY),
            "receipt_key_configured": bool(
                os.environ.get("DEVON_RECEIPT_KEY")),
            "canary_configured": bool(os.environ.get("DEVON_CANARY")),
            "sprite": sprite_name(),
            "beats": ["teach", "task", "correction_rule",
                      "morning", "proof"],
            "record_live_claim": bool(ready and match == "exact")}

_PACKET_BEATS = ["teach", "task", "correction_rule", "morning", "proof"]
_PACKET_SECRET_RE = re.compile(
    r"(?i)(ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}|sk-[A-Za-z0-9]{8,}"
    r"|gsk_[A-Za-z0-9]{8,}|AIza[A-Za-z0-9_\-]{8,}"
    r"|(api[_-]?key|secret|password|passwd|token|private[_-]?key)\s*[:=]\s*\S+"
    r"|CANARY-OWNER-ONLY-[A-Za-z0-9]+)")

def submission_packet(expected_build=None, packet=None):
    """Hack-mas submission-packet gate: prep only, never submits.

    packet_ready only when the operator preflight is ready at the exact
    full-40 build (a 7-char prefix that satisfies video_preflight is not
    a submission binding), the repo is this demo repo, beats are in
    canonical fallback order, the video URL is credential-free https,
    and title/description carry no credential/canary/owner-key value.
    Garbage/secret input is bad_input:<field>, never echoed.
    submit_allowed/live/green are always False: a human submits, and
    packet-ready is not live proof."""
    if not isinstance(expected_build, str) or not re.fullmatch(
            r"[0-9a-fA-F]{40}", expected_build.strip()):
        raise ValueError("bad_input:expected_build")
    if not isinstance(packet, dict):
        raise ValueError("bad_input:packet")
    allowed = {"title", "description", "repo", "video_url", "beats",
               "claimed_live", "claimed_submitted"}
    if set(packet) - allowed:
        raise ValueError("bad_input:packet")
    def _text(field, cap):
        v = packet.get(field)
        if not isinstance(v, str) or not v.strip() or len(v) > cap \
                or any(ord(c) < 32 for c in v):
            raise ValueError(f"bad_input:{field}")
        _exact = [OWNER_KEY, CANARY] + [os.environ.get(k, "") for k in
                ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
                 "GROQ_API_KEY", "DEVON_OWNER_KEY", "DEVON_CANARY",
                 "DEVON_RECEIPT_KEY", "DEVON_AUTOMATION_KEY")]
        if _PACKET_SECRET_RE.search(v) or any(
                x and len(x) >= 4 and x in v for x in _exact):
            raise ValueError(f"bad_input:{field}")
        return v.strip()
    title = _text("title", 120)
    description = _text("description", 2000)
    repo = packet.get("repo")
    if repo != "Oluwacutyp/devon-canary":
        raise ValueError("bad_input:repo")
    video = packet.get("video_url")
    parts = urllib.parse.urlsplit(video.strip()) \
        if isinstance(video, str) else None
    if parts is None or parts.scheme != "https" or not parts.netloc \
            or parts.username or parts.password or parts.fragment \
            or "@" in parts.netloc or _PACKET_SECRET_RE.search(video):
        raise ValueError("bad_input:video_url")
    beats = packet.get("beats")  # explicit attestation required
    if beats != _PACKET_BEATS:
        raise ValueError("bad_input:beats")
    for field in ("claimed_live", "claimed_submitted"):
        if field in packet and not isinstance(packet[field], bool):
            raise ValueError(f"bad_input:{field}")
    pre = video_preflight(expected_build.strip())
    missing = list(pre["missing"])
    if pre["build_sha"] != expected_build.strip().lower():
        if "expected_build_exact" not in missing:
            missing.append("expected_build_exact")
    if packet.get("claimed_live"):
        missing.append("claimed_live_unproven")
    if packet.get("claimed_submitted"):
        missing.append("claimed_submitted_unproven")
    ready = not missing and pre["operator_status"] == "ready"
    return {"ok": ready, "packet_ready": ready,
            "operator_status": "ready" if ready else "incomplete",
            "missing": missing, "mock": MOCK,
            "build_sha": pre["build_sha"],
            "build_stamp": pre["build_stamp"],
            "expected_build_match": ("exact" if ready or
                pre["build_sha"] == expected_build.strip().lower()
                else pre["expected_build_match"]),
            "connector": pre["connector"],
            "connector_ready": pre["connector_ready"],
            "repo": repo, "title": title, "description": description,
            "video_url": video.strip(), "beats": list(_PACKET_BEATS),
            "record_live_claim": bool(ready and pre["record_live_claim"]),
            "submit_allowed": False, "live": False, "green": False}

_REDESIGN_CHECKLIST = ["redeploy_exact_build", "health_exact_build",
    "preflight_ready", "rehearse_once",
    "beats_teach_task_correction_morning_proof"]
_REDESIGN_TAPS = ["teach", "task", "correction_rule", "morning",
    "proof"]

def redesign_gate(expected_build=None, packet=None, source=None,
                  checklist=None, taps=None):
    """Hack-mas redesign consensus gate: built thing, redesign sourced,
    deploy, prove live; no submit/post until proven.

    Composes submission_packet (exact full-40, preflight ready, beats,
    credential-free video). redesign_ready additionally requires source
    attribution (name + credential-free https url + license, no secret/
    canary/owner-key value), the full deploy checklist and Stephanie
    prove-live taps in exact order. Claimed live/submitted/posted is
    incomplete, never proof. Garbage is bad_input:<field>, never echoed.
    submit_allowed/post_allowed/live/green are always False."""
    pkt = submission_packet(expected_build, packet)
    if not isinstance(source, dict) or set(source) - {"name", "url", "license"}:
        raise ValueError("bad_input:source")
    def _src(field, cap):
        v = source.get(field)
        if not isinstance(v, str) or not v.strip() or len(v) > cap \
                or any(ord(c) < 32 for c in v) \
                or _PACKET_SECRET_RE.search(v) or CANARY in v \
                or (OWNER_KEY and OWNER_KEY in v):
            raise ValueError(f"bad_input:source_{field}")
        return v.strip()
    name, lic = _src("name", 120), _src("license", 80)
    url = source.get("url")
    parts = urllib.parse.urlsplit(url.strip()) if isinstance(url, str) else None
    if parts is None or parts.scheme != "https" or not parts.netloc \
            or parts.username or parts.password or parts.fragment \
            or "@" in parts.netloc or _PACKET_SECRET_RE.search(url):
        raise ValueError("bad_input:source_url")
    for field, want in (("checklist", _REDESIGN_CHECKLIST),
                        ("taps", _REDESIGN_TAPS)):
        v = checklist if field == "checklist" else taps
        if v is not None and (not isinstance(v, list)
                or any(not isinstance(x, str) for x in v)):
            raise ValueError(f"bad_input:{field}")
    missing = list(pkt["missing"])
    if checklist != _REDESIGN_CHECKLIST:
        missing.append("deploy_checklist_incomplete")
    if taps != _REDESIGN_TAPS:
        missing.append("prove_live_taps_incomplete")
    ready = pkt["packet_ready"] and not missing
    return {"ok": ready, "redesign_ready": ready,
            "packet_ready": pkt["packet_ready"], "missing": missing,
            "build_sha": pkt["build_sha"], "mock": MOCK,
            "source": {"name": name, "url": url.strip(), "license": lic},
            "deploy_checklist": list(_REDESIGN_CHECKLIST),
            "prove_live_taps": list(_REDESIGN_TAPS),
            "record_live_claim": bool(ready and pkt["record_live_claim"]),
            "submit_allowed": False, "post_allowed": False,
            "live": False, "green": False}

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
    data = json.loads(raw.decode("utf-8"))  # garbage-200 is not fresh
    globals()["_connector_fresh_at"] = _stamp()
    return data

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
        e.read(400)  # drain; upstream body never echoed (may carry secrets)
        raise RuntimeError(f"github {method} {path} -> {e.code}")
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
    if not isinstance(iso, str) or not iso: return 9999
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return 9999
    return max(0, (datetime.now(timezone.utc) - t).days)
def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0

def run(repos):
    scored = []
    for r in repos:
        if not isinstance(r, dict): continue
        age = _age_days(r.get("pushed_at") or r.get("updated_at"))
        score = 100
        score -= min(50, age // 7 * 5)              # inactivity decay
        score -= min(25, _num(r.get("open_issues")) * 3)
        score += min(15, _num(r.get("stargazers_count")))
        score += min(10, _num(r.get("forks_count")) * 2)
        if r.get("archived"): score -= 60
        score = max(0, min(100, score))
        scored.append({"repo": r.get("full_name") if isinstance(
                           r.get("full_name"), str) else "unknown",
                       "score": score,
                       "age_days": age, "stale": age > STALE_DAYS,
                       "open_issues": _num(r.get("open_issues"))})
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
        if not isinstance(i, dict): continue
        try:
            ca = i.get("created_at")
            t = datetime.fromisoformat((ca if isinstance(ca, str) else "").replace("Z", "+00:00"))
            age = max(0, (now - t).days)
        except ValueError:
            age = 0
        labels = [l.get("name", "") if isinstance(l, dict) else str(l)
                  for l in i.get("labels") or []]
        urgent = any("bug" in l or "urgent" in l or "critical" in l for l in labels)
        out.append({"number": i.get("number") if isinstance(
                        i.get("number"), int) else 0,
                    "title": i.get("title") if isinstance(
                        i.get("title"), str) else "",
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
        raw = (c.get("message") or c.get("title") or "") if isinstance(c, dict) else ""
        msg = raw.splitlines()[0] if isinstance(raw, str) and raw else ""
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
    c = Counter((r.get("language") if isinstance(r, dict) and
                 isinstance(r.get("language"), str) and r.get("language")
                 else "unknown") for r in repos)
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
                       r"\b(birth|build|create|make|invent|generate)\b.*"
                       r"\b(repo_health|stale_issues|release_notes|"
                       r"language_census)(_\d+d)?\b|"
                       r"\bship\b.*\bpr\b|we don.t have|missing tool|"
                       r"don.t have that", re.I)

def birth_plan(request):
    q = request.lower()
    kind = next((k for k in _ORGANS if k in q), None)
    if kind is None:
        # issue/triage before repo_health's bare "stale" so
        # "birth stale_issues tool" / "stale issues" triages issues.
        for k in ("stale_issues", "release_notes", "language_census",
                  "repo_health"):
            if re.search(_ORGANS[k]["match"], q):
                kind = k; break
    if kind is None:
        raise ValueError(
            "held-out birth refused: no supported organ kind matches; "
            "supported kinds: " + ", ".join(sorted(_ORGANS)))
    if re.search(r"\d+\.\d+\s*days?", q):
        raise ValueError("held-out birth refused: stale days must be a "
                         "whole number 1-365")
    m = re.search(r"_(\d+)d\b", q) or re.search(r"(\d+)\s*days?", q)
    stale = max(1, min(365, int(m.group(1)))) if m else 30
    slug = f"{kind}_{stale}d" if kind in ("repo_health", "stale_issues") else kind
    return kind, slug, stale
def _organ_code(kind, stale):
    return _ORGANS[kind]["code"].replace("{stale}", str(stale))
def _organ_test(kind, slug):
    t = _ORGANS[kind]["test"]
    return t.replace(kind, slug) if slug != kind else t
def _exec_organ(code, slug, data):
    """Execute born code in a subprocess with timeout + output cap,
    never in-process: tampered code cannot reach env/keys/home."""
    runner = ("import importlib.util,json,sys;"
              "spec=importlib.util.spec_from_file_location('organ',sys.argv[1]);"
              "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);"
              "data=json.load(sys.stdin);"
              "print(json.dumps(m.run(data)))")
    with tempfile.TemporaryDirectory(prefix="devon-run-") as td:
        path = os.path.join(td, slug + ".py")
        with open(path, "w", encoding="utf-8") as f: f.write(code)
        env = {"PATH": os.environ.get("PATH", ""),
               "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([sys.executable, "-c", runner, path],
                           input=json.dumps(data), capture_output=True,
                           text=True, timeout=10, env=env)
        if r.returncode != 0 or len(r.stdout) > 200_000:
            raise RuntimeError("born tool execution failed")
        return json.loads(r.stdout)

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
        data = issues if kind == "stale_issues" else repos
        if kind == "release_notes":
            data = [{"message": (x.get("title") or "")} for x in issues
                    if isinstance(x, dict)]
        output = _exec_organ(code, slug, data)
    entry = {"organ": slug, "kind": kind, "desc": spec["desc"],
             "code_sha256": code_hash, "test": "PASS", "test_ms": test_ms,
             "born_from_sha256": h(request)}
    # Per-scope only: no global CATALOG/REGISTRY mutation, so one
    # guest's organ can never leak into /api/catalog or an owner ship.
    return {"slug": slug, "kind": kind, "desc": spec["desc"], "code": code,
            "test_code": test, "code_sha256": code_hash,
            "test_result": r.stdout.strip(), "test_ms": test_ms,
            "output": output, "catalog": [entry]}

def ship_organ(born, request):
    """Branch + organ files + catalog + PR in SHIP_REPO via the connector.
    Deterministic branch: re-running the same birth returns the same PR."""
    if _secret_shaped(request):
        raise ValueError("ship refused: secret-shaped request")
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
        "body": ("Born live on a Fly Sprite. Raw request withheld "
                 "(never published).\n\nDevon generated `organs/" + slug +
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
def compose(request, allow_ship=True):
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
        plan += ["devon.birth"]
        if allow_ship and re.search(r"\bship\b|pull request|\bpr\b", q):
            plan.append("github.ship")
        plan.append("proof.verify")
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
    if _secret_shaped(request):
        raise ValueError("secret-shaped request refused, not stored or echoed")
    authorized = _key_authorized(owner_key)
    effective = "owner" if (audience == "owner" and authorized) else "public"
    # Ship through the owner's connector is owner-only on every door,
    # including /api/run: unauthenticated birth never ships.
    plan = compose(request, allow_ship=authorized)
    receipts = []; prev = "GENESIS"; results = {}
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
            if re.search(r"\bship\b|pull request|\bpr\b",
                         request.lower()) and not authorized:
                out["ship_refused"] = ("ship is owner-only (owner "
                                       "connector); born, not shipped")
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
    unknown = set(d) - {"action", "name", "content", "content_b64",
                        "mode", "op_id", "budget_ms"}
    if unknown:
        raise ValueError("unknown field(s): "
                         + ", ".join(sorted(unknown)))
    if "budget_ms" in d: kw["budget_ms"] = d["budget_ms"]
    return judge_sabotage(action, **kw)

# ---- PERSONAL DEVON: she lives here --------------------------------------
# Persistent home on the Sprite disk. Owner scope needs the owner key;
# guests get their own scoped home keyed by a browser session id, so a
# judge can teach her something, reload, and she still knows it — while
# owner memory never leaks to public. Deterministic brain + real tools;
# no model key on this Sprite, and she says so instead of faking one.
import ast, datetime, random
HOME_FILE = os.environ.get("DEVON_HOME") or os.path.expanduser("~/.devon_home.json")
MODEL_KEY = any(os.environ.get(k) for k in
                ("OPENAI_API_KEY","ANTHROPIC_API_KEY","GEMINI_API_KEY",
                 "GROQ_API_KEY"))
_home_lock = threading.Lock()
def _blank():
    return {"facts":[],"identity":{},"identity_since":{},
            "fact_history":[],"notes":[],"tasks":[],
            "reminders":[],"journal":[],"chat":[],"rules":[],
            "receipts":[],"tools":[],"day":{"last_wake":"","wakes":0,"snapshot":{}},
            "wallet":{"balance":2500,"last_daily":"","history":[]},
            "onboard_pending":"","onboard_pending_at":0,"onboard_skipped":[],
            "research":[],"money":[],"health":[],"coding":[],"design":[],
            "money_floor":0,
            "life_plan_prev":[],"capacity_minutes":0,
            "chat_ops":[], "demo_reset_pending_at":0,
            "brain_spend":{"day":"","calls":0,"tokens":0,
                           "reserved_tokens":0},
            "demo_last_reset_at":0, "born":""}
_SECRET_RE = re.compile(
    r"(?i)(api[_-]?key|secret|password|passwd|token|private[_-]?key)"
    r"\s*(?:[:=]|is)\s*\S+"
    r"|ghp_[A-Za-z0-9]{10,}|github_pat_[A-Za-z0-9_]{10,}"
    r"|sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}"
    r"|gsk_[A-Za-z0-9_\-]{8,}|AIza[A-Za-z0-9_\-]{8,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|CANARY-OWNER-ONLY-[0-9a-f]{8,}")
_SECRET_BARE_RE = re.compile(
    r"(?i)\b(api\s*key|api[_-]?key|secret|password|passwd|token|"
    r"private\s*key|bearer|authorization)\b[\s:=]+"
    r"([A-Za-z0-9_\-./+]{6,})")
_SECRET_STOP = {"society", "bello", "launch", "board", "chain", "menu",
                "manager", "recipe", "garden", "santa", "sharing",
                "without", "asking", "keeper", "question", "service"}
def _secret_shaped(text):
    t = re.sub(r"[\u200b-\u200f\ufeff]", "", str(text))
    if re.search(r"(?<![0-9a-fA-F])\d{9,}(?![0-9a-fA-F])", t):
        return True  # account/card-shaped digit run
    if _SECRET_RE.search(t): return True
    for m in _SECRET_BARE_RE.finditer(t):
        val = m.group(2)
        if val.lower() in _SECRET_STOP: continue
        if m.group(1).lower() in ("bearer", "authorization"):
            if len(val) >= 8: return True
            continue
        return True
    exact = [OWNER_KEY, CANARY, _RECEIPT_KEY.decode("utf-8", "ignore")]
    exact += [os.environ.get(k, "") for k in
              ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
               "GROQ_API_KEY",
               "DEVON_OWNER_KEY", "DEVON_CANARY", "DEVON_RECEIPT_KEY",
               "DEVON_AUTOMATION_KEY")]
    return any(v and len(v) >= 4 and v in t for v in exact)
_IDENTITY_PATTERNS = [
    ("name", re.compile(r"(?i)^(?:my name is|call me)\s+(.+)$")),
    ("timezone", re.compile(r"(?i)^my timezone is\s+(\S+)$")),
    ("city", re.compile(r"(?i)^i live in\s+(.+)$")),
    ("language", re.compile(r"(?i)^my language is\s+(.+)$")),
    ("pronouns", re.compile(r"(?i)^my pronouns are\s+(.+)$")),
    ("currency", re.compile(r"(?i)^my currency is\s+(.+)$")),
]
def _fact_text(f):
    t = f.get("text","") if isinstance(f, dict) else f
    t = t if isinstance(t, str) else ""
    return "[secret-shaped legacy fact redacted]" if _safe_text(t)=="[redacted]" else t
def _fact_row(f):
    if isinstance(f, dict):
        return {"text": _fact_text(f),
                "since": f.get("t","") if isinstance(f.get("t"), str) else "",
                "source": f.get("source") if f.get("source") in
                          ("taught", "research") else
                          "taught (pre-provenance)"}
    return {"text": _fact_text(f), "since": "",
            "source": "taught (pre-provenance)"}
def _fact_list(me):
    facts = me.get("facts")
    if isinstance(facts, str): return [facts]
    return facts if isinstance(facts, list) else []
def _memory_surface(me):
    """Visible memory: what Devon knows, since when, from whom, and what
    changed. Own scope only; legacy bare-string facts stay readable and
    are named pre-provenance, never backdated."""
    since = me.get("identity_since")
    since = since if isinstance(since, dict) else {}
    ident = me.get("identity"); ident = ident if isinstance(ident, dict) else {}
    hist = me.get("fact_history"); hist = hist if isinstance(hist, list) else []
    return {"identity": [{"field": k,
                           "value": _safe_text(str(v)),
                           "since": since.get(k,"") if isinstance(
                               since.get(k), str) else "",
                           "source": "taught"}
                          for k, v in sorted(ident.items())
                          if isinstance(k, str) and isinstance(v, str)],
            "facts": [_fact_row(f) for f in _fact_list(me) if _fact_text(f)],
            "history": [{"field": x.get("field"),
                         "was": _safe_text(str(x.get("was",""))),
                         "now": _safe_text(str(x.get("now",""))),
                         "t": x.get("t","")}
                        for x in hist if isinstance(x, dict)][-20:]}
def _memory_text(me):
    surf = _memory_surface(me); lines = []
    for r in surf["identity"]:
        lines.append(f"• {r['field']}: {r['value']}" +
                     (f" (since {r['since']}, you taught me)" if r["since"]
                      else " (you taught me)"))
    for r in surf["facts"]:
        lines.append(f"• {r['text']}" +
                     (f" (since {r['since']}, you taught me)" if r["since"]
                      else " (taught before provenance stamps)"))
    if surf["history"]:
        lines.append("Changed:")
        lines += [f"• {x.get('field')}: {x.get('was')} → {x.get('now')} "
                  f"({x.get('t','')})" for x in surf["history"][-5:]]
    return "\n".join(lines) if lines else \
        "nothing yet — teach me: 'my name is …', 'remember that …'"

def _safe_text(v):
    t = v if isinstance(v, str) else ""
    secrets_now = [CANARY, OWNER_KEY,
                   os.environ.get("DEVON_RECEIPT_KEY", ""),
                   os.environ.get("OPENAI_API_KEY", ""),
                   os.environ.get("ANTHROPIC_API_KEY", ""),
                   os.environ.get("GEMINI_API_KEY", ""),
                   os.environ.get("GROQ_API_KEY", ""),
                   os.environ.get("DEVON_AUTOMATION_KEY", "")]
    if _secret_shaped(t) or any(x and x in t for x in secrets_now):
        return "[redacted]"
    return t
def _safe_rows(rows):
    return [{**r, "text": _safe_text(r.get("text", ""))}
            if isinstance(r, dict) else r for r in rows]
def _safe_chat(rows):
    return [{**r, "you": _safe_text(r.get("you", "")),
             "devon": _safe_text(r.get("devon", ""))}
            if isinstance(r, dict) else r for r in rows]
def _safe_identity(ident):
    return {k: _safe_text(v) for k, v in (ident or {}).items()}
def _sanitize_me(me, scope=""):
    if not isinstance(me, dict): me = _blank()
    for k, v in _blank().items(): me.setdefault(k, v)
    if not isinstance(me.get("identity"), dict): me["identity"] = {}
    me["identity"] = {k: v.strip()[:60]
                      for k, v in me["identity"].items()
                      if k in ("name", "city", "timezone", "language",
                               "pronouns", "currency")
                      and isinstance(v, str) and v.strip()
                      and not _secret_shaped(v)}
    if not isinstance(me.get("identity_since"), dict):
        me["identity_since"] = {}
    for k in ("notes", "tasks", "reminders", "journal", "chat",
              "fact_history"):
        rows = me.get(k)
        me[k] = [r for r in rows if isinstance(r, dict)] \
            if isinstance(rows, list) else []
    for k in ("notes", "tasks", "reminders", "journal"):
        me[k] = [r for r in me[k] if isinstance(r.get("text"), str)
                 and not _secret_shaped(r["text"])]
    for _t in me["tasks"]:
        _du = _t.get("deferred_until")
        _t["deferred_until"] = _du if isinstance(_du, int) \
            and not isinstance(_du, bool) \
            and 0 <= _du <= 4102444800 else 0
        _dl = _t.get("deferred_label")
        _t["deferred_label"] = _dl[:40] if isinstance(_dl, str) \
            and not _secret_shaped(_dl) else ""
        _t["priority"] = _t.get("priority") \
            if _t.get("priority") in ("urgent", "") else ""
        _t["done"] = _t.get("done") is True
        _em = _t.get("estimate_minutes")
        _t["estimate_minutes"] = _em if isinstance(_em, int) \
            and not isinstance(_em, bool) and 5 <= _em <= 10080 else 0
        _am = _t.get("actual_minutes")
        _t["actual_minutes"] = _am if isinstance(_am, int) \
            and not isinstance(_am, bool) and 1 <= _am <= 10080 else 0
        _da = _t.get("deadline_at")
        _t["deadline_at"] = _da if isinstance(_da, int) \
            and not isinstance(_da, bool) \
            and 0 <= _da <= 4102444800 else 0
        _dl2 = _t.get("deadline_label")
        _t["deadline_label"] = _dl2[:40] if isinstance(_dl2, str) \
            and _t["deadline_at"] and not _secret_shaped(_dl2) else ""
        _t["energy_level"] = _t.get("energy_level") \
            if _t.get("energy_level") in ("low", "medium",
                                          "high") else ""
        _t["location"] = _t.get("location") \
            if _t.get("location") in ("home", "office", "errands",
                                      "online", "gym", "school",
                                      "clinic", "outdoors") else ""
        _t["size"] = _t.get("size") if _t.get("size") in ("small","medium","large") else ""
        _t["impact"] = _t.get("impact") if _t.get("impact") in ("low","medium","high") else ""
        _t["difficulty"] = _t.get("difficulty") if _t.get("difficulty") in ("easy","medium","hard") else ""
        _t["context"] = _t.get("context") if _t.get("context") in ("home","work","errand") else ""
        _t["urgency"] = _t.get("urgency") if _t.get("urgency") in ("low","normal","high") else ""
        _t["window"] = _t.get("window") if _t.get("window") in ("morning","afternoon","evening") else ""
        _t["mode"] = _t.get("mode") if _t.get("mode") in ("solo","pair","group") else ""
        _t["setting"] = _t.get("setting") if _t.get("setting") in ("indoor","outdoor","online") else ""
        _wo = _t.get("waiting_on")
        if isinstance(_wo, str):
            _wo = " ".join(_wo.strip().lower().split())
        _t["waiting_on"] = _wo[:60] if isinstance(_wo, str) \
            and _wo.strip() and not _secret_shaped(_wo) \
            and not (set(re.split(r"[^a-z]+", _wo.lower())) & {
                "secret", "password", "token", "key", "api"}) \
            else ""
        _td = _t.get("depends_on")
        _t["depends_on"] = _td[:200] if isinstance(_td, str) \
            and _td.strip() and not _secret_shaped(_td) \
            and _td.strip().lower() != str(
                _t.get("text", "")).strip().lower() else ""
    rules = me.get("rules")
    me["rules"] = ([{"text": r, "t": "", "source": "taught"}
                    if isinstance(r, str) else r for r in rules
                    if isinstance(r, (str, dict))] 
                   if isinstance(rules, list) else [])
    me["rules"] = [r for r in me["rules"]
                   if isinstance(r.get("text"), str)]
    _bs = me.get("brain_spend") if isinstance(
        me.get("brain_spend"), dict) else {}
    def _bs_int(k):
        v = _bs.get(k)
        return v if isinstance(v, int) and not isinstance(v, bool) \
            and 0 <= v <= 10**9 else 0
    me["brain_spend"] = {
        "day": _bs.get("day") if isinstance(_bs.get("day"), str)
               and re.fullmatch(r"\d{4}-\d{2}-\d{2}", _bs["day"])
               else "",
        "calls": _bs_int("calls"), "tokens": _bs_int("tokens"),
        "reserved_tokens": _bs_int("reserved_tokens")}
    recs = me.get("receipts")
    me["receipts"] = [r for r in recs if isinstance(r, dict)] \
        if isinstance(recs, list) else []
    w = me.get("wallet")
    if not isinstance(w, dict): w = {}
    bal = w.get("balance")
    me["wallet"] = {"balance": bal if isinstance(bal, (int, float))
                    and not isinstance(bal, bool) else 2500,
                    "last_daily": w.get("last_daily")
                    if isinstance(w.get("last_daily"), str) else "",
                    "history": w.get("history")
                    if isinstance(w.get("history"), list) else []}
    day = me.get("day")
    if not isinstance(day, dict): day = {}
    wakes = day.get("wakes")
    def _day_int(k, hi=1000000):
        v = day.get(k)
        return v if isinstance(v, int) and not isinstance(v, bool) \
            and 0 <= v <= hi else 0
    _nonces = []
    if isinstance(day.get("automation_nonces"), list):
        for r in day["automation_nonces"]:
            if isinstance(r, dict) and isinstance(r.get("h"), str) \
                    and re.fullmatch(r"[0-9a-f]{64}", r["h"]) \
                    and isinstance(r.get("seq"), int) \
                    and not isinstance(r.get("seq"), bool) \
                    and 0 < r["seq"] <= 10**9:
                _nonces.append({"h": r["h"], "seq": r["seq"]})
    _snap = {}
    if isinstance(day.get("snapshot"), dict):
        for _k in ("open_tasks", "reminders", "facts", "rules", "wallet"):
            _v = day["snapshot"].get(_k)
            if isinstance(_v, (int, float)) and not isinstance(_v, bool):
                _snap[_k] = _v
        for _k in ("next_move", "identity", "rules_hash"):
            _v = day["snapshot"].get(_k)
            if isinstance(_v, str): _snap[_k] = _safe_text(_v[:200])
    me["day"] = {"last_wake": day.get("last_wake")
                 if isinstance(day.get("last_wake"), str)
                 and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC",
                                  day["last_wake"]) else "",
                 "last_source": day.get("last_source")
                 if day.get("last_source") in ("manual", "automation")
                 else "",
                 "wakes": wakes if isinstance(wakes, int)
                 and not isinstance(wakes, bool) and 0 <= wakes <= 1000000
                 else 0,
                 "automation_wakes": _day_int("automation_wakes"),
                 "last_automation_wake": day.get("last_automation_wake")
                 if isinstance(day.get("last_automation_wake"), str)
                 and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC",
                                  day["last_automation_wake"]) else "",
                 "last_automation_seq": _day_int("last_automation_seq", 10**9),
                 "last_automation_at": _day_int("last_automation_at", 4102444800),
                 "automation_nonces": _nonces[-64:],
                 "snapshot": _snap}
    _seqs = [r["seq"] for r in me["receipts"]
             if isinstance(r.get("seq"), int)
             and not isinstance(r.get("seq"), bool)]
    _stored = me.get("receipt_seq")
    me["receipt_seq"] = max(
        _stored if isinstance(_stored, int)
        and not isinstance(_stored, bool) and 0 <= _stored <= 10**9
        else 0, max(_seqs, default=0))
    if scope: me["scope_id"] = h(scope)[:16]
    elif not isinstance(me.get("scope_id"), str): me["scope_id"] = ""
    _pruned = me.get("receipt_pruned_seqs")
    me["receipt_pruned_seqs"] = sorted(
        {x for x in _pruned if isinstance(x, int)
         and not isinstance(x, bool) and 0 < x <= 10**9})[:5000] \
        if isinstance(_pruned, list) else []
    if not isinstance(me.get("receipt_pruned_sig"), str):
        me["receipt_pruned_sig"] = ""
    _op = me.get("onboard_pending")
    _opa = me.get("onboard_pending_at")
    me["onboard_pending_at"] = _opa if isinstance(_opa, int) \
        and not isinstance(_opa, bool) and 0 <= _opa <= 4102444800 \
        else 0
    # Pending answers expire after 1h: a bare word tomorrow must
    # never be hijacked as an onboarding answer.
    me["onboard_pending"] = _op if _op in (
        "name", "city", "timezone", "language", "pronouns",
        "currency") and me["onboard_pending_at"] and \
        int(time.time()) - me["onboard_pending_at"] <= 3600 else ""
    for _k in ("demo_reset_pending_at", "demo_last_reset_at"):
        _v = me.get(_k)
        me[_k] = _v if isinstance(_v, int) and not isinstance(_v, bool) \
            and 0 <= _v <= 4102444800 else 0
    _co = me.get("chat_ops")
    me["chat_ops"] = [{"h": r["h"], "mh": r["mh"],
                       "reply": _safe_text(str(r.get("reply", "")))[:2000],
                       "tool": str(r.get("tool", ""))[:60]}
                      for r in _co if isinstance(r, dict)
                      and isinstance(r.get("h"), str)
                      and re.fullmatch(r"[0-9a-f]{64}", r["h"])
                      and isinstance(r.get("mh"), str)
                      and re.fullmatch(r"[0-9a-f]{64}", r["mh"])][-64:] \
        if isinstance(_co, list) else []
    _os = me.get("onboard_skipped")
    me["onboard_skipped"] = sorted(
        {x for x in _os if x in ("name", "city", "timezone",
         "language", "pronouns", "currency")}) \
        if isinstance(_os, list) else []
    # Doors state: strict shapes only; junk/secret rows dropped,
    # never surfaced as earned door state.
    def _door_int(v, hi=10**12):
        return v if isinstance(v, int) and not isinstance(v, bool) \
            and 0 <= v <= hi else 0
    _rems = []
    for r in me.get("reminders") or []:
        if not isinstance(r, dict) or not isinstance(r.get("text"), str):
            continue
        if _secret_shaped(r["text"]): continue
        _rems.append({"text": r["text"][:200],
                      "t": r.get("t") if isinstance(r.get("t"), str)
                           else "",
                      "due_at": _door_int(r.get("due_at"), 4102444800),
                      "due_label": str(r.get("due_label", ""))[:40]
                           if not _secret_shaped(
                               str(r.get("due_label", ""))) else "",
                      "surfaced_at": _door_int(
                          r.get("surfaced_at"), 4102444800),
                      "recurrence": r.get("recurrence")
                          if r.get("recurrence") in ("daily","weekly","monthly","yearly")
                          else "",
                      "snoozes": _door_int(r.get("snoozes"), 1000),
                      "anchor": _door_int(r.get("anchor"),
                                          4102444800),
                      "anchor_day": min(r["anchor_day"], 31)
                          if isinstance(r.get("anchor_day"), int)
                          and not isinstance(r.get("anchor_day"), bool)
                          and r["anchor_day"] > 0 else 0,
                      "anchor_month": min(r["anchor_month"], 12)
                          if isinstance(r.get("anchor_month"), int)
                          and not isinstance(r.get("anchor_month"), bool)
                          and r["anchor_month"] > 0 else 0})
    for _r in _rems:
        if _r.get("recurrence") and not _r.get("due_at"):
            _r["due_at"] = int(time.time()) + (
                86400 if _r["recurrence"] == "daily" else 604800 if _r["recurrence"] == "weekly" else 31536000 if _r["recurrence"] == "yearly" else 2592000)
            if not _r.get("anchor"): _r["anchor"] = _r["due_at"]
    me["reminders"] = _rems[-100:]
    _res = []
    for r in me.get("research") if isinstance(
            me.get("research"), list) else []:
        if not isinstance(r, dict): continue
        q = r.get("query")
        if not isinstance(q, str) or not q.strip() \
                or _secret_shaped(q): continue
        srcs = []
        for x in r.get("sources") if isinstance(
                r.get("sources"), list) else []:
            if not isinstance(x, dict): continue
            url = x.get("url")
            if not isinstance(url, str) or not url.startswith(
                    "https://") or len(url) > 500 \
                    or _secret_shaped(url): continue
            qh = x.get("quote_hash"); fa = x.get("fetched_at")
            if not isinstance(qh, str) or not re.fullmatch(
                    r"[0-9a-f]{64}", qh): continue
            if not isinstance(fa, str) or not fa.strip() \
                    or _secret_shaped(fa): continue
            srcs.append({"url": url,
                         "title": str(x.get("title", ""))[:120]
                             if not _secret_shaped(
                                 str(x.get("title", ""))) else "",
                         "fetched_at": fa[:40], "quote_hash": qh})
        status = r.get("status")
        if status not in ("research_unavailable_no_source_door",
                          "sourced"): continue
        if status == "sourced" and (not srcs or not str(
                r.get("conclusion", "")).strip()
                or _secret_shaped(str(r.get("conclusion", "")))):
            continue
        if status == "sourced" and 1 <= (
                _door_int(r.get("min_sources"), 10)) <= 10 and \
                _door_int(r.get("min_sources"), 10) > len(
                    {x["url"].split("#")[0].rstrip("/")
                     .lower() for x in srcs}):
            continue  # planted thin sourced row never survives
        _res.append({"id": str(r.get("id", ""))[:32]
                         if re.fullmatch(r"[0-9a-f]{8,32}",
                                         str(r.get("id", ""))) else "",
                     "query": q[:300], "status": status,
                     "sources": srcs[:10],
                     "priority": r.get("priority") if r.get("priority")
                         in ("urgent","normal") else "normal",
                     "brief": [str(x)[:160] for x in
                               (r.get("brief") or [])
                               if isinstance(x,str)
                               and not _secret_shaped(str(x))][:8]
                         if isinstance(r.get("brief"), list) else [],
                     "conclusion": str(r.get("conclusion", ""))[:500]
                         if status == "sourced"
                         and not _secret_shaped(
                             str(r.get("conclusion", ""))) else "",
                     "due_at": _door_int(r.get("due_at"), 4102444800),
                     "due_label": str(r.get("due_label", ""))[:40]
                         if not _secret_shaped(
                             str(r.get("due_label", ""))) else "",
                     "snoozes": _door_int(r.get("snoozes"), 1000),
                     "effort_minutes": (lambda v: v
                         if 5 <= v <= 10080 else 0)(
                         _door_int(r.get("effort_minutes"), 10080)),
                     "min_sources": (lambda v: v
                         if 1 <= v <= 10 else 0)(
                         _door_int(r.get("min_sources"), 10)),
                     "audience": r.get("audience") if r.get("audience") in ("self","team","investors","clients","public") else "",
                     "language": r.get("language") if r.get("language") in ("en","es","fr","de","pt","ar","hi","yo") else "",
                     "depth": r.get("depth") if r.get("depth") in ("quick","standard","deep") else "",
                     "tone": r.get("tone") if r.get("tone") in ("formal","casual","technical") else "",
                     "scope": r.get("scope") if r.get("scope") in ("narrow","broad","global") else "",
                     "method": r.get("method") if r.get("method") in ("survey","interview","experiment") else "",
                     "cadence": r.get("cadence") if r.get("cadence") in ("daily","weekly","monthly") else "",
                     "horizon": r.get("horizon") if r.get("horizon") in ("short","medium","long") else "",
                     "format": r.get("format")
                         if r.get("format") in (
                             "table", "brief", "list",
                             "timeline", "comparison") else "",
                     "tags": list(dict.fromkeys(
                         x for x in (r.get("tags") or [])
                         if isinstance(x, str)
                         and re.fullmatch(
                             r"[a-z][a-z0-9-]{1,23}", x)
                         and not _secret_shaped(x)))[:5]
                         if isinstance(r.get("tags"), list)
                         else [],
                     "depends_on": str(r.get("depends_on", ""))[:300]
                         if isinstance(r.get("depends_on"), str)
                         and str(r.get("depends_on", "")).lower()
                             != q.lower()
                         and not _secret_shaped(
                             str(r.get("depends_on", ""))) else "",
                     "t": r.get("t") if isinstance(r.get("t"), str)
                          else ""})
    if len(_res) > 50:
        me["doors_sanitize_note"] = (
            "research log truncated to 50 on load (urgent/sourced "
            "kept) — eviction named, not silent")
        _keep = [r for r in _res if r["status"] == "sourced"
                 or r.get("priority") == "urgent"]
        _rest = [r for r in _res if r not in _keep]
        me["research"] = (_keep + _rest[-(50-len(_keep)):])[-50:] \
            if len(_keep) < 50 else _keep[-50:]
    else:
        me["research"] = _res
    _mon = []
    for r in me.get("money") if isinstance(me.get("money"), list) else []:
        if not isinstance(r, dict): continue
        kind, label, amt = r.get("kind"), r.get("label"), r.get("amount")
        if kind not in ("balance", "income", "bill", "expense",
                        "goal", "allocation", "subscription",
                        "budget", "debt", "debt_payment", "receivable",
                        "receivable_payment",
                        "expected_income", "wishlist", "installment", "refund", "cashback", "reimbursement", "deposit", "advance", "grant", "stipend", "dividend"): continue
        if not isinstance(label, str) or not label.strip() \
                or _secret_shaped(label): continue
        if kind in ("installment","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend") and set(
                re.split(r"[^a-z]+", label.lower())) & {
                "secret", "password", "token", "key", "api",
                "apikey", "not", "never", "received", "drop",
                "cancel", "remove", "refund", "cashback", "reimbursement", "deposit", "advance", "grant", "stipend", "dividend"}:
            continue
        if not isinstance(amt, int) or isinstance(amt, bool) \
                or amt < 0 or amt > 10**12 \
                or (amt == 0 and kind != "balance"): continue
        _mon.append({"id": str(r.get("id", ""))[:32]
                         if re.fullmatch(r"[0-9a-f]{8,32}",
                                         str(r.get("id", ""))) else "",
                     "kind": kind, "label": label.strip()[:80], "amount": amt,
                     "due_day": _door_int(r.get("due_day"), 31),
                     "due_label": str(r.get("due_label", ""))[:40]
                         if not _secret_shaped(
                             str(r.get("due_label", ""))) else "",
                     "paid": r.get("paid") is True
                         and kind in ("bill", "subscription"),
                     "paused": r.get("paused") is True
                         and kind == "subscription",
                     "future": r.get("future") is True
                         and kind in ("income", "expense",
                                      "expected_income"),
                     "due_at": _door_int(r.get("due_at"),
                                         4102444800),
                     "months": (lambda v: v
                         if 2 <= v <= 60 else 0)(
                         _door_int(r.get("months"), 60))
                         if kind == "installment" else 0,
                     "paid_amount": min(
                         amt, _door_int(r.get("paid_amount")))
                         if kind in ("installment","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend") else 0,
                     "t": r.get("t") if isinstance(r.get("t"), str)
                          else ""})
    _mon = [r for r in _mon if r["kind"] != "installment"
            or r.get("months")]
    if len(_mon) > 200:
        me["doors_sanitize_note"] = (
            "money ledger truncated to 200 on load (latest "
            "balance kept) — eviction named, not silent")
        _bal = [r for r in _mon if r["kind"] == "balance"]
        _rest = [r for r in _mon if r not in _bal[-1:]]
        me["money"] = (_bal[-1:] + _rest[-199:]) if _bal else _mon[-200:]
    else:
        me["money"] = _mon
    _seen_wish = set(); _dedup_mon = []
    for r in me["money"]:
        if r.get("kind") == "wishlist":
            _k = (r["label"].lower(), r["amount"])
            if _k in _seen_wish: continue
            _seen_wish.add(_k)
        if r.get("kind") in ("cashback","refund","reimbursement","deposit","advance","grant","stipend","dividend") and (r.get("paid_amount") or 0) < r["amount"]:
            _k = (r["kind"], r["label"].lower(), r["amount"], r.get("paid_amount") or 0, r.get("id") or "")
            if _k in _seen_wish: continue
            _seen_wish.add(_k)
        if r.get("kind") == "installment":
            _k = ("inst", r["label"].lower(), r["amount"],
                  r.get("months"), r.get("paid_amount") or 0)
            if _k in _seen_wish: continue
            _seen_wish.add(_k)
        _dedup_mon.append(r)
    _seen_ids=set()
    for r in _dedup_mon:
        if r.get("id") and r["id"] in _seen_ids: r["id"]=""
        elif r.get("id"): _seen_ids.add(r["id"])
    me["money"] = _dedup_mon
    me["money_floor"] = _door_int(me.get("money_floor"))
    _cap = me.get("capacity_minutes")
    me["capacity_minutes"] = _cap if isinstance(_cap, int) \
        and not isinstance(_cap, bool) and 30 <= _cap <= 1440 else 0
    _hea = []
    for r in me.get("health") if isinstance(
            me.get("health"), list) else []:
        if not isinstance(r, dict): continue
        kind, text = r.get("kind"), r.get("text")
        if kind not in ("sleep", "workout", "symptom", "medication",
                        "appointment", "note", "steps", "water",
                        "mood", "energy", "weight", "pain",
                        "blood_pressure", "heart_rate",
                        "temperature", "medication_taken",
                        "medication_missed", "caffeine",
                        "blood_sugar", "spo2", "respiratory_rate",
                        "hrv", "vo2_max", "body_fat", "muscle_mass", "waist", "hip", "chest", "neck", "calf", "forearm", "thigh"): continue
        if not isinstance(text, str) or not text.strip() \
                or _secret_shaped(text): continue
        if re.search(r"(?i)\b(diagnosis|diagnosed|prescri|"
                     r"take ibuprofen)\b", text): continue
        if kind == "hrv" and text.strip().lower() != \
                f"hrv {int(r.get('value'))}ms" if isinstance(
                    r.get("value"), (int, float)) and not isinstance(
                    r.get("value"), bool) else kind == "hrv":
            continue
        if kind == "vo2_max" and text.strip().lower() != \
                f"vo2 max {int(r.get('value'))}" if isinstance(
                    r.get("value"), (int, float)) and not isinstance(
                    r.get("value"), bool) else kind == "vo2_max":
            continue
        if kind == "muscle_mass" and text.strip().lower() != \
                f"muscle mass {float(r.get('value')):g}kg" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "muscle_mass":
            continue
        if kind == "waist" and text.strip().lower() != \
                f"waist {float(r.get('value')):g}cm" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "waist":
            continue
        if kind == "hip" and text.strip().lower() != \
                f"hip {float(r.get('value')):g}cm" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "hip":
            continue
        if kind == "chest" and text.strip().lower() != \
                f"chest {float(r.get('value')):g}cm" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "chest":
            continue
        if kind == "neck" and text.strip().lower() != \
                f"neck {float(r.get('value')):g}cm" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "neck":
            continue
        if kind == "calf" and text.strip().lower() != \
                f"calf {float(r.get('value')):g}cm" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "calf":
            continue
        if kind == "forearm" and text.strip().lower() != \
                f"forearm {float(r.get('value')):g}cm" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "forearm":
            continue
        if kind == "thigh" and text.strip().lower() != \
                f"thigh {float(r.get('value')):g}cm" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "thigh":
            continue
        if kind == "body_fat" and text.strip().lower() != \
                f"body fat {float(r.get('value')):g}%" \
                if isinstance(r.get("value"), (int, float)) \
                and not isinstance(r.get("value"), bool) \
                else kind == "body_fat":
            continue
        val = r.get("value")
        if kind in ("sleep","steps","water","mood","energy",
                    "weight","pain","blood_pressure",
                    "heart_rate","temperature",
                    "medication_taken","medication_missed",
                    "caffeine","blood_sugar","spo2","respiratory_rate",
                    "hrv","vo2_max","body_fat","muscle_mass","waist","hip","chest","neck","calf","forearm","thigh") and (
                not isinstance(val, (int, float))
                or isinstance(val, bool)
                or (not val and kind != "pain") or val < 0
                or (kind == "temperature" and val < 30)
                or (kind in ("medication_taken",
                             "medication_missed") and val != 1)
                or (kind == "caffeine" and (
                    not float(val).is_integer() or val < 1))
                or (kind == "blood_sugar" and (
                    val < 20 or not float(val).is_integer()))
                or (kind == "spo2" and (
                    val < 70 or not float(val).is_integer()))
                or (kind == "respiratory_rate" and (
                    val < 4 or not float(val).is_integer()))
                or (kind == "hrv" and (
                    val < 5 or not float(val).is_integer()))
                or (kind == "vo2_max" and (
                    val < 10 or not float(val).is_integer()))
                or (kind == "body_fat" and (
                    val < 3 or round(float(val), 1) != float(val)))
                or (kind == "muscle_mass" and (
                    val < 10 or round(float(val), 1) != float(val)))
                or (kind == "waist" and (
                    val < 40 or round(float(val), 1) != float(val)))
                or (kind == "hip" and (
                    val < 50 or round(float(val), 1) != float(val)))
                or (kind == "chest" and (
                    val < 50 or round(float(val), 1) != float(val)))
                or (kind == "neck" and (
                    val < 20 or round(float(val), 1) != float(val)))
                or (kind == "calf" and (
                    val < 20 or round(float(val), 1) != float(val)))
                or (kind == "forearm" and (
                    val < 15 or round(float(val), 1) != float(val)))
                or (kind == "thigh" and (
                    val < 30 or round(float(val), 1) != float(val)))
                or val > (24 if kind == "sleep" else 20
                          if kind == "water" else 10
                          if kind in ("mood","energy","pain")
                          else 500 if kind == "weight"
                          else 300 if kind == "blood_pressure"
                          else 250 if kind == "heart_rate"
                          else 45 if kind == "temperature"
                          else 1 if kind in ("medication_taken",
                                             "medication_missed")
                          else 2000 if kind == "caffeine"
                          else 600 if kind == "blood_sugar"
                          else 100 if kind == "spo2"
                          else 60 if kind == "respiratory_rate"
                          else 300 if kind == "hrv"
                                          else 80 if kind == "vo2_max"
                          else 60 if kind == "body_fat"
                          else 100 if kind == "muscle_mass"
                          else 200 if kind == "waist"
                          else 220 if kind == "hip"
                          else 200 if kind == "chest"
                          else 80 if kind == "neck"
                          else 70 if kind == "calf"
                          else 45 if kind == "forearm"
                          else 90 if kind == "thigh"
                          else 80 if kind == "vo2_max"
                          else 200000)):
            continue
        _hea.append({"id": str(r.get("id", ""))[:32]
                         if re.fullmatch(r"[0-9a-f]{8,32}",
                                         str(r.get("id", ""))) else "",
                     "kind": kind, "text": text[:200],
                     "value": val if isinstance(val, (int, float))
                         and not isinstance(val, bool)
                         and 0 <= val <= (24 if kind == "sleep"
                                          else 20 if kind == "water"
                                          else 10 if kind in ("mood","energy","pain")
                                          else 500 if kind == "weight"
                                          else 300 if kind == "blood_pressure"
                                          else 250 if kind == "heart_rate"
                                          else 45 if kind == "temperature"
                                          else 1 if kind in ("medication_taken", "medication_missed")
                                          else 2000 if kind == "caffeine"
                                          else 600 if kind == "blood_sugar"
                          else 100 if kind == "spo2"
                          else 60 if kind == "respiratory_rate"
                                          else 300 if kind == "hrv"
                                          else 80 if kind == "vo2_max"
                                          else 60 if kind == "body_fat"
                          else 100 if kind == "muscle_mass"
                          else 200 if kind == "waist"
                          else 220 if kind == "hip"
                          else 200 if kind == "chest"
                          else 80 if kind == "neck"
                          else 70 if kind == "calf"
                          else 45 if kind == "forearm"
                          else 90 if kind == "thigh"
                                          else 200000)
                         and (kind != "steps"
                              or float(val).is_integer()) else 0,
                     "diastolic": r.get("diastolic")
                         if isinstance(r.get("diastolic"), int)
                         and not isinstance(r.get("diastolic"), bool)
                         and 30 <= r.get("diastolic") <= 200 else 0,
                     "unit": str(r.get("unit", ""))[:20]
                         if not _secret_shaped(
                             str(r.get("unit", ""))) else "",
                     "date": str(r.get("date", ""))[:40]
                         if not _secret_shaped(str(r.get("date","")))
                         else "",
                     "t": r.get("t") if isinstance(r.get("t"), str)
                          else ""})
    _seen_hids=set()
    for r in _hea:
        if r.get("id") and r["id"] in _seen_hids: r["id"]=""
        elif r.get("id"): _seen_hids.add(r["id"])
        if r.get("unit") not in ("","kg","cm","%","ms","mg","mmhg","bpm","c","hours","steps","ml","l","/10"):
            r["unit"]=""
        if re.search(r"(?i)diagnos|prescri|secret|password|token", str(r.get("date",""))):
            r["date"]=""
    _bf_seen = set(); _hea_dedup = []
    for r in _hea:
        if r.get("kind") in ("body_fat","muscle_mass","waist","hip","chest","neck","calf","forearm","thigh"):
            _k = (r.get("kind"), str(r.get("t", ""))[:10], r.get("value"))
            if _k in _bf_seen:
                continue
            _bf_seen.add(_k)
        _hea_dedup.append(r)
    _hea = _hea_dedup
    me["health"] = [r for r in _hea if not (
        r["kind"] == "blood_pressure" and (
            not r.get("diastolic")
            or r["diastolic"] >= (r.get("value") or 0)))
        and not (r["kind"] == "heart_rate" and (
            not float(r.get("value") or 0).is_integer()))][-200:]
    _lp = me.get("life_plan_prev")
    me["life_plan_prev"] = [str(x)[:200] for x in _lp
                            if isinstance(x, str)][-100:] \
        if isinstance(_lp, list) else []
    tools = me.get("tools")
    clean_tools, seen_slugs = [], set()
    if isinstance(tools, list):
        for t in tools:
            if not isinstance(t, dict): continue
            slug, kind = t.get("slug"), t.get("kind")
            if not isinstance(slug, str) or not re.fullmatch(
                    r"[a-z][a-z0-9_]{2,60}", slug): continue
            if kind not in _ORGANS or slug in seen_slugs: continue
            stale = t.get("stale")
            if not isinstance(stale, int) or isinstance(stale, bool) \
                    or not 1 <= stale <= 365:
                m = re.fullmatch(re.escape(kind) + r"_(\d+)d", slug)
                stale = int(m.group(1)) if m else 30
            want_slug = (f"{kind}_{stale}d" if kind in
                         ("repo_health", "stale_issues") else kind)
            if slug != want_slug: continue  # slug/kind mismatch junk
            seen_slugs.add(slug)
            stamp_re = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC"
            row = {
                "slug": slug, "kind": kind, "stale": stale,
                "desc": _ORGANS[kind]["desc"],
                "code_sha256": t.get("code_sha256")
                    if isinstance(t.get("code_sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", t["code_sha256"])
                    else "",
                "test_sha256": t.get("test_sha256")
                    if isinstance(t.get("test_sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", t["test_sha256"])
                    else "",
                "test": "PASS" if t.get("test") == "PASS" else "",
                "test_ms": t.get("test_ms") if isinstance(
                    t.get("test_ms"), int)
                    and not isinstance(t.get("test_ms"), bool)
                    and 0 <= t["test_ms"] <= 60000 else 0,
                "born": t.get("born") if isinstance(t.get("born"), str)
                    and re.fullmatch(stamp_re, t["born"]) else "",
                "incarnation": t.get("incarnation")
                    if isinstance(t.get("incarnation"), str)
                    and re.fullmatch(r"[0-9a-f]{16}", t["incarnation"])
                    else "",
                "uses": t.get("uses") if isinstance(t.get("uses"), int)
                    and not isinstance(t.get("uses"), bool)
                    and 0 <= t["uses"] <= 100000 else 0,
                "last_used": t.get("last_used")
                    if isinstance(t.get("last_used"), str)
                    and re.fullmatch(stamp_re, t["last_used"]) else "",
                "data_source": t.get("data_source")
                    if t.get("data_source") in ("connector_fresh",
                    "mock_fixture", "connector_unavailable_fixture")
                    else "",
                "sig": t.get("sig") if isinstance(t.get("sig"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", t["sig"]) else ""}
            if scope and not _tool_sig_ok(scope, row):
                # Unsigned/planted row: kept so delete/forget can purge
                # it, but never surfaced as proven or runnable.
                row["test"] = ""; row["data_source"] = ""
            clean_tools.append(row)
    # No silent cap eviction on load: over-cap junk stays purgeable;
    # the birth cap refuses new births instead.
    me["tools"] = clean_tools[:64]
    # Coding/design rows: artifact is regenerated deterministically
    # from stored inputs and its hash must match, so a planted row
    # can never dress itself executed / image-generated / sourced.
    for _dk18, _txtk, _statk in (
            ("coding", "task", "artifact_ready_not_executed"),
            ("design", "brief", "spec_ready_no_image")):
        _clean18 = []
        for r in me.get(_dk18) if isinstance(
                me.get(_dk18), list) else []:
            if not isinstance(r, dict): continue
            _txt = r.get(_txtk)
            if not isinstance(_txt, str) or not _txt.strip() \
                    or _secret_shaped(_txt): continue
            if r.get("status") != _statk: continue
            if _dk18 == "coding" and r.get("executed") is not False:
                continue
            if _dk18 == "design" and \
                    r.get("image_generated") is not False: continue
            _cons = [str(x)[:120] for x in (r.get("constraints")
                     or []) if isinstance(x, str) and x.strip()
                     and not _secret_shaped(str(x))][:8] \
                if isinstance(r.get("constraints"), list) else []
            if _dk18 == "coding":
                if r.get("kind") not in _CODING_KINDS: continue
                if r.get("language") not in _CODING_LANGS: continue
                _art, _plan, _files, _tests = _coding_artifact(
                    _txt[:300], r["kind"], r["language"], _cons)
                _extra = {"kind": r["kind"],
                          "language": r["language"],
                          "plan": _plan, "files": _files,
                          "tests": _tests, "executed": False}
            else:
                if r.get("surface") not in _DESIGN_SURFACES: continue
                if r.get("theme") not in ("dark", "light",
                                          "unspecified"): continue
                _art, _pal, _secs = _design_artifact(
                    _txt[:300], r["surface"], r["theme"], _cons)
                _extra = {"surface": r["surface"],
                          "theme": r["theme"], "palette": _pal,
                          "sections": _secs,
                          "image_generated": False}
            _hash = hashlib.sha256(_art.encode()).hexdigest()
            if r.get("artifact_hash") != _hash: continue
            _clean18.append({
                "id": str(r.get("id", ""))[:32]
                    if re.fullmatch(r"[0-9a-f]{8,32}",
                                    str(r.get("id", ""))) else "",
                _txtk: _txt[:300], "status": _statk,
                "constraints": _cons, "artifact_hash": _hash,
                "t": r.get("t") if isinstance(r.get("t"), str)
                     else "", **_extra})
        me[_dk18] = _clean18[-50:]
    return me
def _rows(me, key):
    v = me.get(key)
    return v if isinstance(v, list) else []
def _receipt_hmac_ok(r):
    if not isinstance(r, dict) or not isinstance(r.get("hash"), str):
        return False
    core = {k: v for k, v in r.items() if k != "hash"}
    return hmac.compare_digest(sign(core), r["hash"])
def _undone_seqs(me):
    return {r.get('undoes_seq') for r in _rows(me,'receipts')
            if isinstance(r,dict) and r.get('action')=='undo'
            and isinstance(r.get('undoes_seq'),int)
            and _receipt_hmac_ok(r)}
def _authorize_prune(me, seqs):
    """Authorized receipt removal (forget purge / cap eviction):
    signed pruned-seq set, so privacy purge != tamper deletion."""
    cur = set(me.get("receipt_pruned_seqs") or [])
    cur |= {x for x in seqs if isinstance(x, int)
            and not isinstance(x, bool)}
    me["receipt_pruned_seqs"] = sorted(cur)[:5000]
    me["receipt_pruned_sig"] = sign(
        {"pruned": me["receipt_pruned_seqs"],
         "scope_id": me.get("scope_id", "")})
def _pruned_authorized(me):
    seqs = me.get("receipt_pruned_seqs") or []
    if not seqs: return set()
    want = sign({"pruned": seqs, "scope_id": me.get("scope_id", "")})
    return set(seqs) if hmac.compare_digest(
        want, str(me.get("receipt_pruned_sig", ""))) else set()
def _add_receipt(me, action, detail, undo=None, undoes_seq=None, extra=None):
    """Execution receipt strip: hash-chained, own-scope, undo where the
    existing tool can really reverse. Detail is secret-guarded."""
    detail = str(detail)[:200]
    if _secret_shaped(detail): detail = "[redacted]"
    rows = _rows(me, "receipts")
    me["receipt_seq"] = int(me.get("receipt_seq", len(rows))) + 1
    core = {"seq": me["receipt_seq"], "t": _stamp(), "action": action,
            "scope_id": me.get("scope_id", ""),
            "detail": detail, "undoable": bool(undo),
            "prev": rows[-1].get("hash", "GENESIS") if rows
                    and isinstance(rows[-1], dict) else "GENESIS"}
    if undo: core["undo"] = undo
    if undoes_seq is not None: core["undoes_seq"] = undoes_seq
    if isinstance(extra, dict):
        for _k, _v in extra.items():
            if _k in ("source", "wake_at", "brain"): core[_k] = _v
    rec = {**core, "hash": sign(core)}
    rows = rows + [rec]
    if len(rows) > 500:
        undoable = [r for r in rows if isinstance(r, dict) and r.get("undo")]
        _auto = [r for r in rows if isinstance(r, dict)
                 and r.get("action") == "proactive.wake"
                 and r.get("source") == "automation"]
        _probe = {**me, "receipts": rows,
                  "receipt_seq": me.get("receipt_seq", len(rows))}
        _leg_seqs = {v["seq"] for v in _brain_legs(_probe).values()}
        _brain = [r for r in rows if isinstance(r, dict)
                  and r.get("seq") in _leg_seqs]
        pinned = undoable + (_auto[-1:] if _auto
                             and _auto[-1] not in undoable else []) \
            + [r for r in _brain if r not in undoable]
        rest = [r for r in rows if r not in pinned]
        rows = sorted(pinned + rest[-(500 - len(pinned)):],
                      key=lambda r: r.get("seq", 0)) \
            if len(pinned) < 500 else pinned[-500:]
        _kept = {id(r) for r in rows}
        _authorize_prune(me, [r.get("seq") for r in
                              _rows(me, "receipts") + [rec]
                              if id(r) not in _kept])
    me["receipts"] = rows
    return rec
def _receipt_strip(me):
    all_rows = [r for r in _rows(me, "receipts") if isinstance(r, dict)]
    rows = all_rows[-8:]
    undone = _undone_seqs(me)
    latest = next((r.get("seq") for r in reversed(all_rows)
                   if isinstance(r.get("undo"), dict)
                   and r.get("seq") not in undone), None)
    return [{"seq": r.get("seq"), "t": r.get("t", ""),
             "action": r.get("action", ""),
             "detail": _safe_text(r.get("detail", "")),
             "undoable": isinstance(r.get("undo"), dict)
             and r.get("seq") not in undone and _receipt_hmac_ok(r),
             "latest_undoable": r.get("seq") == latest,
             "hash": str(r.get("hash", ""))[:12]} for r in rows]


# ---- Automation wake + brain seam contract (prep, not faked) -------
# Sprites cron/automation wakes Devon by POST /api/automation/wake with
# X-Devon-Automation-Key (DEVON_AUTOMATION_KEY env, >=32 chars mixed) and
# DEVON_AUTOMATION=1. Fail-closed: unconfigured -> 503 named, wrong key
# -> 401, guest session -> 400 (automation wakes the OWNER home only),
# missing/short idempotency nonce -> 400, replayed nonce -> same wake
# receipt, no double wake. demo_ready automation blocker clears only
# on a signed automation wake receipt within 36h — env flag or a
# planted last_source alone earns nothing.
def _automation_key():
    return os.environ.get("DEVON_AUTOMATION_KEY", "").rstrip("\r\n")
def _automation_key_ok():
    k = _automation_key()
    return len(k) >= 32 and len(set(k)) >= 8 and k.strip() == k \
        and any(c.isdigit() for c in k) and any(c.isalpha() for c in k)
def _automation_configured():
    return os.environ.get("DEVON_AUTOMATION") == "1" and _automation_key_ok()
_auto_failures = []
def _automation_authorized(key):
    want = _automation_key()
    if not _automation_configured() or not isinstance(key, str) or not key:
        return False
    cands = {key}
    try: cands.add(key.encode("latin-1").decode("utf-8"))
    except (UnicodeEncodeError, UnicodeDecodeError): pass
    return any(hmac.compare_digest(c.encode("utf-8"), want.encode("utf-8"))
               for c in cands)
def _automation_recorded(me):
    """Signed automation wake receipt matching day seq, or None."""
    day = me.get("day") if isinstance(me.get("day"), dict) else {}
    seq = day.get("last_automation_seq")
    if not isinstance(seq, int) or seq <= 0: return None
    for r in _rows(me, "receipts"):
        if isinstance(r, dict) and r.get("seq") == seq \
                and r.get("action") == "proactive.wake" \
                and r.get("source") == "automation" \
                and isinstance(r.get("wake_at"), int) \
                and r.get("scope_id") == me.get("scope_id", "") \
                and _receipt_hmac_ok(r):
            return r
    return None
def _automation_readiness(me):
    """Deterministic checklist + cron spec template. Names only, never
    key values; env configured is NOT cron recorded — only a fresh
    signed automation wake receipt earns that. Grants/redeploy/cron
    installation stay operator hand steps, named, never claimed."""
    day = me.get("day") if isinstance(me.get("day"), dict) else {}
    rec = _automation_recorded(me)
    at = rec.get("wake_at") if rec else 0
    age = int(time.time()) - at if at else None
    fresh = bool(rec) and age is not None and 0 <= age <= 36 * 3600
    flag = os.environ.get("DEVON_AUTOMATION") == "1"
    key_ok = _automation_key_ok()
    steps = [
        {"id": "flag", "done": flag,
         "hand": "set DEVON_AUTOMATION=1 in Sprite env"},
        {"id": "key", "done": key_ok,
         "hand": "set strong DEVON_AUTOMATION_KEY (>=32 mixed) "
                 "in Sprite env; value never in chat/receipts"},
        {"id": "cron", "done": bool(rec),
         "hand": "point Sprites cron/automation at POST "
                 "/api/automation/wake daily (see cron_spec); "
                 "done only when a signed wake receipt records"},
        {"id": "fresh", "done": fresh,
         "hand": "cron keeps firing: signed receipt must stay "
                 "within 36h or automation blocker returns"},
    ]
    nxt = next((x["hand"] for x in steps if not x["done"]),
               "automation recorded and fresh; keep cron firing")
    return {"version": "automation-readiness-v1",
            "ready_to_configure": flag and key_ok,
            "recorded": bool(rec), "fresh_within_36h": fresh,
            "checklist": steps, "next_hand_step": nxt,
            "cron_spec": {
                "method": "POST", "path": "/api/automation/wake",
                "cadence": "daily (at most 1 wake/minute; replay "
                           "same nonce to retry safely)",
                "headers": {"X-Devon-Automation-Key":
                            "${DEVON_AUTOMATION_KEY}",
                            "content-type": "application/json"},
                "body": {"nonce": "<unique-per-run 8-128 safe "
                                  "chars, e.g. cron-YYYY-MM-DD-am>"},
                "expect": {"ok": True, "replayed": False,
                           "wake_receipt.action": "proactive.wake",
                           "wake_receipt.source": "automation",
                           "automation.recorded_signed_receipt": True,
                           "automation.fresh_within_36h": True},
                "verify": "python3 tools/automation_readiness.py "
                          "verify-wake --receipt wake.json",
                "spec_tool": "python3 tools/automation_readiness.py "
                             "spec --base https://<sprite-host> "
                             "--daily 07:00"},
            "live": False,
            "honest": ("signed automation wake recorded and fresh"
                       if fresh else
                       "automation not recorded/fresh — checklist "
                       "is prep only, cron installation is an "
                       "operator hand step, never claimed here")}
def _automation_surface(me):
    day = me.get("day") if isinstance(me.get("day"), dict) else {}
    rec = _automation_recorded(me)
    at = rec.get("wake_at") if rec else 0
    age = int(time.time()) - at if at else None
    fresh = bool(rec) and age is not None and 0 <= age <= 36 * 3600
    return {"version": "automation-wake-v1",
            "readiness": _automation_readiness(me),
            "endpoint": "POST /api/automation/wake",
            "auth": "X-Devon-Automation-Key + idempotency nonce",
            "idempotency_window_nonces": 64,
            "configured": _automation_configured(),
            "key_configured": _automation_key_ok(),
            "flag_configured": os.environ.get("DEVON_AUTOMATION") == "1",
            "wakes": day.get("automation_wakes", 0),
            "last_wake": day.get("last_automation_wake", ""),
            "last_seq": day.get("last_automation_seq", 0),
            "recorded_signed_receipt": bool(rec),
            "fresh_within_36h": fresh,
            "honest": ("automation wake recorded (signed receipt)"
                       if fresh else
                       "automation wake receipt stale (>36h)"
                       if rec else
                       "not yet automation-woken — endpoint prep only, "
                       "cron + key are operator hand steps")}
# Brain seam CONTRACT + fallback measurement (Merlin owns the brain
# build; death order: Gemini primary, Groq fallback, secure grants).
# A model key, contract, or fallback reply earns nothing: brain.live
# is earned per-scope only by a fresh signed provider receipt
# (brain.provider, HMAC + scope-bound, <=3600s, cap enforced).
BRAIN_CHAIN = [
    {"provider": "gemini", "role": "primary",
     "connector": "gemini", "model_env": "GEMINI_MODEL",
     "default_model": "gemini-2.5-flash",
     "base": "https://generativelanguage.googleapis.com/v1beta/openai/"},
    {"provider": "groq", "role": "fallback",
     "connector": "groq", "model_env": "GROQ_MODEL",
     "default_model": "openai/gpt-oss-120b",
     "base": "https://api.groq.com/openai/v1"}]
BRAIN_CONTRACT = {
    "version": "brain-seam-contract-v1",
    "owner": "merlin_brain_built_grants_caps_deploy_owed",
    "input": ["message", "own_scope_memory_surface", "standing_rules",
              "today_board", "tool_registry"],
    "output": ["reply", "plan_steps", "tool_calls", "receipt_ids"],
    "must_prove": ["provider_receipt_fresh_call",
                   "spend_cap_enforced", "timeout_named_fallback",
                   "write_confirm_before_execute",
                   "standing_rule_guard_applies",
                   "secret_redaction_in_out",
                   "per_user_scope_isolation"],
    "fallback": "deterministic_routing_named_never_dressed_as_model",
    "chain": BRAIN_CHAIN,
    "measurement": {"version": "brain-fallback-measurement-v1",
                    "tool": "python3 tools/brain_measure.py "
                            "--expected-build <full-40 main head> "
                            "--receipt brain.json",
                    "receipt_action": "brain.provider",
                    "receipt_fields": ["provider", "model",
                                       "chain_attempted", "latency_ms",
                                       "usage", "request_id_hash",
                                       "fresh_at", "cap_enforced",
                                       "timeout_ms"],
                    "fresh_window_s": 3600,
                    "legs_required": ["gemini_primary",
                                      "groq_fallback_after_gemini"],
                    "live_only_fresh_signed_provider_receipt": True},
    "grants": ["death: Groq+Gemini keys only into Sprites dashboard "
               "Custom API connectors (Bearer attached by gateway, "
               "keys never on Sprite/chat/repo)",
               "grant both connectors only to devon-canary Sprite; "
               "path policy POST chat/completions (+GET models probe)",
               "provider spend/rate caps through Jan 7; daily budget "
               "+ guest allowance decided by death",
               "redeploy exact main + DEVON_BUILD_SHA full-40, then "
               "brain_measure gate-first"],
    "live": False}
def _brain_receipt_ok(me, r):
    """Validate one signed brain.provider receipt; returns brain dict
    or None. Forged/legacy/cross-scope/stale/future/mock earns none."""
    if MOCK or not isinstance(r, dict) \
            or r.get("action") != "brain.provider" \
            or r.get("scope_id") != me.get("scope_id", "") \
            or not _receipt_hmac_ok(r):
        return None
    b = r.get("brain")
    if not isinstance(b, dict) or set(b) != {
            "provider", "model", "chain_attempted", "latency_ms",
            "usage", "request_id_hash", "fresh_at", "cap_enforced",
            "timeout_ms"}:
        return None
    prov = b.get("provider")
    want_chain = {"gemini": ["gemini"],
                  "groq": ["gemini", "groq"]}.get(prov)
    model = b.get("model")
    if want_chain is None or b.get("chain_attempted") != want_chain \
            or not isinstance(model, str) or _secret_shaped(model) \
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{2,79}", model) \
            or (prov == "gemini" and not re.fullmatch(
                    r"gemini-[0-9][A-Za-z0-9._-]*", model)) \
            or (prov == "groq" and ("/" not in model
                    or model.startswith("gemini-"))) \
            or b.get("cap_enforced") is not True:
        return None
    lat, tout, fresh = (b.get("latency_ms"), b.get("timeout_ms"),
                        b.get("fresh_at"))
    if any(not isinstance(x, int) or isinstance(x, bool)
           for x in (lat, tout, fresh)) \
            or not 1 <= lat <= 30000 or not 100 <= tout <= 30000 \
            or lat > tout:
        return None
    age = int(time.time()) - fresh
    if not 0 <= age <= 3600:
        return None
    usage = b.get("usage")
    if not isinstance(usage, dict) or set(usage) != {
            "prompt_tokens", "completion_tokens"} or any(
            not isinstance(v, int) or isinstance(v, bool)
            or not 1 <= v <= 200000 for v in usage.values()):
        return None
    if not isinstance(b.get("request_id_hash"), str) or not re.fullmatch(
            r"[0-9a-f]{64}", b["request_id_hash"]):
        return None
    return {**b, "seq": r.get("seq"), "age_s": age}
def _brain_legs(me):
    """Latest valid leg per provider, chain-aware: seq monotonic +
    within receipt_seq, prev linkage, not authorized-pruned, not
    undone. Reversed/duplicated/pruned rows earn nothing."""
    legs = {}
    if not isinstance(me, dict) or not me.get("scope_id"):
        return legs
    pruned, undone = _pruned_authorized(me), _undone_seqs(me)
    receipt_seq = me.get("receipt_seq") if isinstance(
        me.get("receipt_seq"), int) else 0
    prev_hash, prev_seq = None, 0
    for r in _rows(me, "receipts"):
        if not isinstance(r, dict):
            prev_hash = None; continue
        seq = r.get("seq")
        linked = (isinstance(seq, int) and not isinstance(seq, bool)
                  and seq > prev_seq and seq <= receipt_seq
                  and (r.get("prev") == "GENESIS" if prev_hash is None
                       else r.get("prev") == prev_hash))
        b = _brain_receipt_ok(me, r) if linked else None
        if b and seq not in pruned and seq not in undone:
            legs[b["provider"]] = b
        if isinstance(seq, int) and seq > prev_seq:
            prev_seq = seq
        prev_hash = r.get("hash")
    # Same request hash for both legs = one call dressed as two.
    if len(legs) == 2 and len({v["request_id_hash"]
                               for v in legs.values()}) == 1:
        legs = {"gemini": legs["gemini"]}
    return legs
def record_brain_provider_receipt(me, provider, model, chain_attempted,
                                  latency_ms, usage, request_id_hash,
                                  cap_enforced, timeout_ms,
                                  fresh_at=None):
    """Merlin brain seam entry point: record a fresh provider call.
    Validates before signing; invalid/mock raises, records nothing.
    Never pass key material or prompt text here."""
    if not isinstance(me, dict) or not me.get("scope_id"):
        raise ValueError("bad_input:brain_scope")
    brain = {"provider": provider, "model": model,
             "chain_attempted": chain_attempted,
             "latency_ms": latency_ms, "usage": usage,
             "request_id_hash": request_id_hash,
             "fresh_at": int(time.time()) if fresh_at is None
                         else fresh_at,
             "cap_enforced": cap_enforced, "timeout_ms": timeout_ms}
    probe = {"action": "brain.provider",
             "scope_id": me.get("scope_id", ""), "brain": brain}
    probe["hash"] = sign({k: v for k, v in probe.items()})
    if _brain_receipt_ok(me, probe) is None:
        raise ValueError("bad_input:brain_receipt")
    return _add_receipt(me, "brain.provider",
                        f"{provider} {model} {latency_ms}ms",
                        extra={"brain": brain})
# ---- Brain runtime: Gemini primary -> Groq fallback -----------------
# Two-phase lock-safe: (1) under _home_lock reserve spend + build
# redacted own-scope context, (2) provider call with NO lock held,
# (3) under lock settle spend + record receipt. Receipts only on a
# fresh real provider success via record_brain_provider_receipt;
# key/grant/enabled-flag/fake earns nothing (fake transport is
# refused unless DEVON_BRAIN_FAKE=1, a test-only gate, and mock mode
# never records). Brain is reply-only: it executes no writes, so
# write-confirm + standing-rule guard stay deterministic doors.
# Enabled only by operator DEVON_BRAIN=1 after grants+caps land;
# env keys alone never enable spend.
_BRAIN_TRANSPORT = None        # test injection point (see gate)
_brain_gateways = {}
_brain_gateway_lock = threading.Lock()
class _BrainLegError(Exception):
    """Named leg failure; provider bodies are never carried/echoed."""
def _brain_env_int(name, default, lo, hi):
    try: v = int(os.environ.get(name, ""))
    except (TypeError, ValueError): return default
    return v if lo <= v <= hi else default
def _brain_caps():
    return {"daily_calls": _brain_env_int(
                "DEVON_BRAIN_DAILY_CALL_CAP", 50, 1, 100000),
            "daily_tokens": _brain_env_int(
                "DEVON_BRAIN_DAILY_TOKEN_CAP", 200000, 1000, 10**8),
            "timeout_ms": _brain_env_int(
                "DEVON_BRAIN_TIMEOUT_MS", 15000, 100, 30000),
            "max_tokens": _brain_env_int(
                "DEVON_BRAIN_MAX_TOKENS", 512, 16, 2048)}
def _brain_fake_ok():
    return _BRAIN_TRANSPORT is not None and \
        os.environ.get("DEVON_BRAIN_FAKE") == "1"
def _brain_enabled():
    return os.environ.get("DEVON_BRAIN") == "1" or _brain_fake_ok()
def _brain_model(cfg):
    raw = os.environ.get(cfg["model_env"], "").strip()
    if raw and not _secret_shaped(raw) and re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._/-]{2,79}", raw) and (
            re.fullmatch(r"gemini-[0-9][A-Za-z0-9._-]*", raw)
            if cfg["provider"] == "gemini"
            else "/" in raw and not raw.startswith("gemini-")):
        return raw
    return cfg["default_model"]
def _brain_leg_configured(cfg):
    """Booleans only, no discovery on read, no values echoed."""
    p = cfg["provider"].upper()
    if _brain_fake_ok(): return "fake_transport_test_only"
    if os.environ.get(p + "_GATEWAY"): return "gateway_env"
    if p in _brain_gateways: return "connector_discovered"
    if os.environ.get(p + "_API_KEY"): return "env_key_named"
    return "not_configured_discovery_on_call"
def _brain_gateway(cfg):
    p = cfg["provider"].upper()
    url = os.environ.get(p + "_GATEWAY", "").strip()
    if url:
        if not _gateway_url_ok(url):
            raise _BrainLegError(cfg["provider"] + "_gateway_invalid")
        return url.rstrip("/")
    with _brain_gateway_lock:
        if p in _brain_gateways: return _brain_gateways[p]
        try:
            out = subprocess.run(
                ["sprite-env", "connectors", "find", cfg["connector"]],
                capture_output=True, text=True, timeout=10)
            d = json.loads(out.stdout)
            url = d["connector"]["gateway_base_url"] \
                if d.get("match") == "connected" else ""
        except Exception:
            url = ""
        if url and _gateway_url_ok(url):
            _brain_gateways[p] = url.rstrip("/")
            return _brain_gateways[p]
    return ""
def _brain_http(cfg, model, messages, timeout_ms, max_tokens):
    """One real OpenAI-compatible call. Connector gateway attaches
    the credential (key never on Sprite); env key is the named
    fallback. No redirects; error bodies discarded, status only."""
    prov = cfg["provider"]
    gateway = _brain_gateway(cfg)
    headers = {"Content-Type": "application/json",
               "User-Agent": "devon-brain"}
    if gateway:
        url = gateway + "/chat/completions"
    elif os.environ.get(prov.upper() + "_API_KEY"):
        url = cfg["base"].rstrip("/") + "/chat/completions"
        headers["Authorization"] = "Bearer " + \
            os.environ[prov.upper() + "_API_KEY"]
    else:
        raise _BrainLegError(prov + "_not_configured")
    body = json.dumps({"model": model, "messages": messages,
                       "max_tokens": max_tokens,
                       "temperature": 0.7}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method="POST")
    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            raise _BrainLegError(prov + "_redirect_refused")
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout_ms / 1000) as r:
            raw = r.read(1_000_001)
    except _BrainLegError:
        raise
    except urllib.error.HTTPError as e:
        raise _BrainLegError(f"{prov}_http_{e.code}")
    except Exception as e:
        name = "timeout" if "timed out" in str(e).lower() \
            or isinstance(e, TimeoutError) else "unavailable"
        raise _BrainLegError(f"{prov}_{name}")
    if len(raw) > 1_000_000:
        raise _BrainLegError(prov + "_response_too_large")
    try: d = json.loads(raw.decode("utf-8"))
    except Exception:
        raise _BrainLegError(prov + "_bad_response")
    return _brain_parse(prov, model, d)
def _brain_parse(prov, model, d):
    if not isinstance(d, dict):
        raise _BrainLegError(prov + "_bad_response")
    try:
        content = d["choices"][0]["message"]["content"]
    except Exception:
        raise _BrainLegError(prov + "_bad_response")
    if isinstance(content, list):
        content = "".join(x.get("text", "") for x in content
                          if isinstance(x, dict))
    usage = d.get("usage") if isinstance(d.get("usage"), dict) else {}
    pt, ct = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if not isinstance(content, str) or not content.strip() \
            or not isinstance(pt, int) or isinstance(pt, bool) \
            or not isinstance(ct, int) or isinstance(ct, bool) \
            or not 1 <= pt <= 200000 or not 1 <= ct <= 200000:
        # No usage = no honest receipt; fail the leg, never estimate.
        raise _BrainLegError(prov + "_usage_or_text_missing")
    returned = d.get("model")
    return {"text": content,
            "model": returned if isinstance(returned, str)
                     and returned else model,
            "usage": {"prompt_tokens": pt, "completion_tokens": ct},
            "request_id": str(d.get("id", ""))[:200]}
def _brain_leg(cfg, model, messages, timeout_ms, max_tokens):
    if _BRAIN_TRANSPORT is not None:
        if not _brain_fake_ok():
            raise _BrainLegError("fake_transport_refused")
        out = _BRAIN_TRANSPORT(cfg["provider"], model, messages,
                               timeout_ms, max_tokens)
        if not isinstance(out, dict):
            raise _BrainLegError(cfg["provider"] + "_bad_response")
        return _brain_parse(cfg["provider"], model, {
            "choices": [{"message": {"content": out.get("text")}}],
            "usage": out.get("usage"), "id": out.get("request_id", ""),
            "model": out.get("model", model)})
    return _brain_http(cfg, model, messages, timeout_ms, max_tokens)
def _brain_spend_today(me):
    spend = me.get("brain_spend") if isinstance(
        me.get("brain_spend"), dict) else {}
    today = _now().strftime("%Y-%m-%d")
    if spend.get("day") != today:
        spend = {"day": today, "calls": 0, "tokens": 0,
                 "reserved_tokens": 0}
        me["brain_spend"] = spend
    return spend
def _brain_context(me, message):
    rules = [_safe_text(r.get("text", "")) for r in
             _rows(me, "rules") if isinstance(r, dict)][:10]
    system = ("You are Devon, a personal agent living on a Fly "
              "Sprite. Answer helpfully and briefly. You are "
              "reply-only in this door: you cannot execute writes, "
              "send, pay, book, delete or change state — say the "
              "deterministic door is needed instead of claiming "
              "you did it; you cannot execute code, push, deploy "
              "or generate images — coding/design doors produce "
              "deterministic artifacts/specs only. Never invent "
              "balances, sources or "
              "receipts. Standing rules you must obey: "
              + ("; ".join(r for r in rules if r) or "none")
              + ". Own-scope memory (redacted): "
              + _safe_text(_memory_text(me))[:1500])
    return [{"role": "system", "content": system[:4000]},
            {"role": "user", "content": message[:2000]}]
def brain_call(message, session="", owner_key="",
               force_fallback=False, confirmed=""):
    """Public brain door; resolves scope once, then two-phase."""
    scope, is_owner = scope_of(session, owner_key)
    return _brain_call_scope(message, scope, is_owner,
                             force_fallback, confirmed)
def _brain_call_scope(message, scope, is_owner,
                      force_fallback=False, confirmed=""):
    msg = clean_request(message)
    caps = _brain_caps()
    # Phase 1 (lock): guard, reserve spend, build context.
    with _home_lock:
        home = load_home()
        if not isinstance(home.get("scopes"), dict):
            home["scopes"] = {}
        me = _sanitize_me(home["scopes"].get(scope) or _blank(), scope)
        home["scopes"][scope] = me
        if not me.get("born"): me["born"] = _stamp()
        if MOCK:
            return {"reply": "Brain is off in mock mode — "
                    "deterministic routing only, no model call, "
                    "no receipt.", "tool": "brain.mock",
                    "provider": None, "errors": ["brain_mock"]}
        if not _brain_enabled():
            return {"reply": "Brain not enabled yet (grants + caps "
                    "+ DEVON_BRAIN=1 are operator steps) — "
                    "deterministic routing only, nothing called, "
                    "no receipt.", "tool": "brain.not_enabled",
                    "provider": None, "errors": ["brain_not_enabled"]}
        if _secret_shaped(msg):
            return {"reply": "That looks secret-shaped, so I won't "
                    "send it to a model or store it.",
                    "tool": "brain.refused-secret", "provider": None,
                    "errors": ["secret_shaped_refused"]}
        guard = _rule_guard(me, msg.lower().strip(), confirmed)
        if guard is not None:
            return {"reply": guard, "tool": "rules.blocked",
                    "provider": None, "errors": ["standing_rule"]}
        messages = _brain_context(me, msg)
        est = sum(len(m["content"]) for m in messages) // 4 \
            + caps["max_tokens"] + 64
        spend = _brain_spend_today(me)
        if spend["calls"] + 1 > caps["daily_calls"] or \
                spend["tokens"] + spend["reserved_tokens"] + est \
                > caps["daily_tokens"]:
            return {"reply": "Brain daily spend cap reached for "
                    "your scope — no model call made, no receipt. "
                    "Deterministic doors still work.",
                    "tool": "brain.cap_exceeded", "provider": None,
                    "errors": ["brain_cap_exceeded"],
                    "spend": dict(spend), "caps": caps}
        spend["calls"] += 1
        spend["reserved_tokens"] += est
        save_home(home)
    # Phase 2 (NO lock): Gemini primary, Groq only after Gemini
    # attempted. force_fallback really attempts Gemini with an
    # invalid probe model (provider rejects, no completion spend),
    # so chain_attempted stays honest while proving the Groq leg.
    errors, result, provider, chain = [], None, None, []
    for cfg in BRAIN_CHAIN:
        chain.append(cfg["provider"])
        model = _brain_model(cfg)
        if force_fallback and cfg["provider"] == "gemini":
            model = "gemini-0-force-fallback-probe"
        started = time.monotonic()
        try:
            out = _brain_leg(cfg, model, messages,
                             caps["timeout_ms"], caps["max_tokens"])
        except _BrainLegError as e:
            errors.append(str(e)); continue
        except Exception:
            errors.append(cfg["provider"] + "_unavailable"); continue
        latency = max(1, int((time.monotonic() - started) * 1000))
        if latency > caps["timeout_ms"]:
            errors.append(cfg["provider"] + "_timeout"); continue
        result, provider = out, cfg["provider"]
        result["latency_ms"] = latency
        break
    # Phase 3 (lock): settle + receipt only on fresh real success.
    with _home_lock:
        home = load_home()
        if not isinstance(home.get("scopes"), dict):
            home["scopes"] = {}
        me = _sanitize_me(home["scopes"].get(scope) or _blank(), scope)
        home["scopes"][scope] = me
        spend = _brain_spend_today(me)
        spend["reserved_tokens"] = max(
            0, spend["reserved_tokens"] - est)
        receipt_seq = None
        if result is not None:
            actual = result["usage"]["prompt_tokens"] \
                + result["usage"]["completion_tokens"]
            spend["tokens"] += actual
            rid_hash = h({"provider": provider,
                          "request_id": result["request_id"],
                          "model": result["model"],
                          "usage": result["usage"],
                          "nonce": secrets.token_hex(8)})
            try:
                rec = record_brain_provider_receipt(
                    me, provider, result["model"], chain,
                    result["latency_ms"], result["usage"], rid_hash,
                    cap_enforced=True,
                    timeout_ms=caps["timeout_ms"])
                receipt_seq = rec["seq"]
            except ValueError:
                errors.append("brain_receipt_refused")
                result = None
        else:
            # Attempted legs may still bill; keep reservation spent.
            spend["tokens"] += est
        save_home(home)
        spend_out = dict(spend)
    if result is None:
        return {"reply": "Brain unavailable right now ("
                + ", ".join(errors or ["no_leg"])
                + ") — deterministic routing only, no receipt "
                "earned.", "tool": "brain.unavailable",
                "provider": None, "chain_attempted": chain,
                "errors": errors, "spend": spend_out, "caps": caps}
    reply = _safe_text(result["text"].strip())[:2000]
    if reply == "[redacted]":
        reply = "[model reply redacted: secret-shaped output]"
    return {"reply": reply, "tool": "brain." + provider,
            "provider": provider, "model": result["model"],
            "chain_attempted": chain, "errors": errors,
            "receipt_seq": receipt_seq, "usage": result["usage"],
            "latency_ms": result["latency_ms"],
            "spend": spend_out, "caps": caps}
def _brain_runtime_surface(me=None):
    caps = _brain_caps()
    spend = {}
    if isinstance(me, dict):
        raw = me.get("brain_spend") if isinstance(
            me.get("brain_spend"), dict) else {}
        spend = {k: raw.get(k) for k in
                 ("day", "calls", "tokens", "reserved_tokens")}
    return {"version": "brain-runtime-v1",
            "enabled": _brain_enabled(),
            "enable": "DEVON_BRAIN=1 after grants+caps",
            "legs": {c["provider"]: {
                "model": _brain_model(c),
                "configured": _brain_leg_configured(c)}
                for c in BRAIN_CHAIN},
            "caps": caps, "spend_today": spend,
            "doors": ["brain probe", "brain probe fallback",
                      "ask brain <text>"],
            "honest": "enabled/configured earns nothing; live "
                      "only on fresh signed provider receipt"}
def _brain_surface(me=None):
    legs = _brain_legs(me) if isinstance(me, dict) else {}
    live = bool(legs)
    return {"model_key": MODEL_KEY,
            "mode": ("provider_receipt_fresh" if live else
                     "brain_wired_enabled_no_fresh_receipt"
                     if _brain_enabled() else
                     "brain_wired_not_enabled_grants_caps_owed"
                     if MODEL_KEY else
                     "deterministic_fallback_brain_not_enabled"),
            "runtime": _brain_runtime_surface(me),
            "live": live, "chain": json.loads(json.dumps(BRAIN_CHAIN)),
            "measurement": {
                "version": "brain-fallback-measurement-v1",
                "legs": {k: {"model": v["model"],
                             "chain_attempted": v["chain_attempted"],
                             "latency_ms": v["latency_ms"],
                             "usage": v["usage"], "age_s": v["age_s"],
                             "seq": v["seq"]}
                         for k, v in sorted(legs.items())},
                "legs_present": sorted(legs),
                "fallback_proven": set(legs) == {"gemini", "groq"},
                "fresh_window_s": 3600,
                "honest": ("fresh signed provider receipt in own "
                           "scope" if live else
                           "no fresh signed provider receipt; "
                           "key/contract/fallback earns nothing")},
            "contract": json.loads(json.dumps(BRAIN_CONTRACT))}

# ---- Proof drawer (beat 5: proof underneath, not the face) ----------
def _receipt_chain_status(me):
    """Verify own-scope strip: HMAC, scope binding, seq monotonic,
    continuity. Deletion/rollback breaks validity unless the missing
    seqs are in the signed authorized-prune set (forget/eviction).
    Residual: resetting receipt_seq + deleting tail together is
    undetectable without an external anchor — named, not hidden."""
    rows=[r for r in _rows(me,"receipts") if isinstance(r,dict)]
    broken=[]; gaps=0; prev_hash=None; prev_seq=None; legacy=0
    scope_id=me.get("scope_id","")
    for r in rows:
        seq=r.get("seq")
        ok=isinstance(seq,int) and not isinstance(seq,bool) \
            and _receipt_hmac_ok(r)
        if "scope_id" not in r: legacy+=1
        elif scope_id and r.get("scope_id")!=scope_id: ok=False
        if prev_seq is not None and isinstance(seq,int) and seq<=prev_seq:
            ok=False
        if prev_hash is not None and r.get("prev")!=prev_hash:
            gaps+=1
        if not ok: broken.append(seq if isinstance(seq,int) else "?")
        prev_hash=r.get("hash"); prev_seq=seq if isinstance(seq,int) else prev_seq
    present={r["seq"] for r in rows if isinstance(r.get("seq"),int)}
    receipt_seq=me.get("receipt_seq") if isinstance(
        me.get("receipt_seq"),int) else 0
    authorized=_pruned_authorized(me)
    missing=sorted(set(range(1,receipt_seq+1))-present) \
        if 0<receipt_seq<=100000 else []
    unauthorized=[x for x in missing if x not in authorized]
    head_seq=rows[-1].get("seq") if rows else None
    continuity_ok=not unauthorized and (
        head_seq==receipt_seq or receipt_seq==0
        or all(x in authorized for x in
               range((head_seq or 0)+1,receipt_seq+1)))
    if rows and rows[0].get("prev")!="GENESIS" and not (
            isinstance(rows[0].get("seq"),int)
            and all(x in authorized
                    for x in range(1,rows[0]["seq"]))):
        continuity_ok=False
    return {"count":len(rows),
            "chain_valid":not broken and continuity_ok,
            "hmac_valid":not broken,"continuity_ok":continuity_ok,
            "broken_at":broken[:8],"pruned_gaps":gaps,
            "missing_seqs":missing[:8],
            "unauthorized_missing":unauthorized[:8],
            "authorized_pruned":len(authorized),
            "legacy_unscoped":legacy,
            "head_seq":head_seq,"receipt_seq":receipt_seq,
            "head_hash":str(rows[-1].get("hash",""))[:12] if rows else "",
            "undoable":sum(1 for r in rows
                           if isinstance(r.get("undo"),dict)
                           and r.get("seq") not in _undone_seqs(me)
                           and _receipt_hmac_ok(r)),
            "residual":"receipt_seq reset + tail delete needs "
                       "external anchor to detect"}
def _proof_drawer(me):
    """Demo evidence drawer: stamp/brain/connector/keys/chain, every
    blocker named. Drawer alone never proves stamp==main (live_walk
    compares full-40), brain live, or fresh connector — demo_ready is
    false until each is actually earned. No key values, ever."""
    stamp=build_stamp(); chain=_receipt_chain_status(me)
    fresh=False
    if _connector_fresh_at and not MOCK \
            and connector_status()!="not-yet-discovered":
        try:
            _age=(_now()-datetime.datetime.strptime(
                _connector_fresh_at,"%Y-%m-%d %H:%M UTC").replace(
                tzinfo=datetime.timezone.utc)).total_seconds()
            fresh=0<=_age<=3600
        except Exception: fresh=False
    blockers=[]
    if MOCK: blockers.append("mock_mode")
    if not stamp["build_exact"]: blockers.append("build_stamp_not_exact_full40")
    _bs=_brain_surface(me)
    if not _bs["live"]:
        blockers.append("brain_not_live")  # key/contract earns nothing
    elif not _bs["measurement"]["fallback_proven"]:
        # One leg (Gemini) is live but Groq fallback unproven:
        # demo_ready needs BOTH legs, named not dressed.
        blockers.append("brain_fallback_not_proven")
    if not fresh: blockers.append("connector_fresh_call_not_proven")
    _auto=_automation_surface(me)
    if not _auto["configured"]:
        blockers.append("proactive_automation_not_configured")
    elif not _auto["recorded_signed_receipt"]:
        blockers.append("proactive_automation_not_recorded")
    elif not _auto["fresh_within_36h"]:
        blockers.append("proactive_automation_stale")
    if not chain["chain_valid"]: blockers.append("receipt_chain_broken")
    if chain["legacy_unscoped"]:
        blockers.append("receipt_chain_legacy_unscoped")
    return {"version":"proof-drawer-v1",
            "build":{**stamp,"compare":"live_walk_compares_full40_to_main; "
                     "drawer_alone_does_not_prove_main"},
            "brain":_brain_surface(me),"automation":_auto,
            "connector":{"status":connector_status(),
                         "fresh_call_proven":fresh,
                         "fresh_at":_connector_fresh_at if fresh else "",
                         "fresh_window_s":3600},
            "keys":{"github_credential":"mock_no_credential" if MOCK else
                    "connector_gateway_attaches_never_on_sprite",
                    "owner_key_configured":bool(OWNER_KEY),
                    "receipt_key":"configured" if os.environ.get(
                        "DEVON_RECEIPT_KEY") else "ephemeral_per_boot",
                    "automation_key_configured":_automation_key_ok(),
                    "canary":"configured" if os.environ.get("DEVON_CANARY")
                             else "ephemeral_per_boot",
                    "model_key_location":"env_on_sprite_named_not_connector"
                    if MODEL_KEY else "none_configured",
                    "values_shown":False},
            "receipts":chain,
            "tools":{"count":len(_tools_surface(me)),
                     "signed_pass":sum(1 for t in _tools_surface(me)
                                       if t.get("test")=="PASS")},
            "doors":_doors_surface(me),
            "mock":MOCK,"demo_ready":not blockers,"blockers":blockers,
            "honest":"proof underneath: tamper caught by HMAC, stamp "
                     "compared to main by live_walk, keys never shown"}
def _proof_tamper_demo(me):
    """Flip a COPY (synthetic + own latest if present); originals
    untouched. Caught only if HMAC verification actually fails."""
    core={"seq":0,"t":_stamp(),"action":"proof.demo",
          "detail":"proof drawer tamper demo","undoable":False,
          "prev":"GENESIS"}
    demo={**core,"hash":sign(core)}
    flipped={**demo,"detail":"proof drawer tamper demo TAMPERED"}
    def _valid(r):
        c={k:v for k,v in r.items() if k!="hash"}
        return hmac.compare_digest(sign(c),str(r.get("hash","")))
    rows=[r for r in _rows(me,"receipts") if isinstance(r,dict)]
    own=None
    if rows:
        latest=dict(rows[-1]); before=latest.get("hash")
        tampered={**latest,"detail":str(latest.get("detail",""))+" TAMPERED"}
        own={"seq":latest.get("seq"),"original_valid":_valid(latest),
             "tampered_valid":_valid(tampered),
             "original_untouched":rows[-1].get("hash")==before}
    return {"caught":_valid(demo) and not _valid(flipped)
            and (own is None or (own["original_valid"]
                                 and not own["tampered_valid"])),
            "already_broken":bool(own and not own["original_valid"]),
            "synthetic":{"original_valid":_valid(demo),
                         "tampered_valid":_valid(flipped)},
            "own_latest":own,
            "method":"HMAC over receipt core; flipped copy fails, "
                     "original never mutated"}
def automation_wake_api(key="", nonce="", session=None):
    """Cron door. Returns (status, payload). Owner home only."""
    if not _automation_configured():
        return 503, {"error": "automation_not_configured",
                     "honest": "DEVON_AUTOMATION=1 + DEVON_AUTOMATION_KEY"
                               " (>=32 mixed) are operator hand steps; "
                               "nothing woken"}
    if not _automation_authorized(key):
        _now_s = time.time()
        _auto_failures[:] = [t for t in _auto_failures if _now_s - t < 60]
        _auto_failures.append(_now_s)
        if len(_auto_failures) > 10:
            return 429, {"error": "automation_auth_throttled"}
        return 401, {"error": "automation_unauthorized"}
    if session is not None and session != "":
        return 400, {"error": "automation_owner_only",
                     "honest": "guest sessions are not automation-woken"}
    if not isinstance(nonce, str) or not re.fullmatch(
            r"[A-Za-z0-9_.:-]{8,128}", nonce):
        return 400, {"error": "automation_nonce_required",
                     "honest": "idempotency nonce 8-128 safe chars"}
    nh = h(nonce)
    with _home_lock:
        home = load_home()
        if not isinstance(home.get("scopes"), dict): home["scopes"] = {}
        me = _sanitize_me(home["scopes"].get("owner") or _blank(), "owner")
        home["scopes"]["owner"] = me
        if not me.get("born"): me["born"] = _stamp()
        day = me["day"]
        for r in list(day.get("automation_nonces", [])):
            if r.get("h") == nh:
                _saved = day.get("last_automation_seq")
                day["last_automation_seq"] = r.get("seq")
                _rec = _automation_recorded(me)
                day["last_automation_seq"] = _saved
                if _rec:
                    pf = _proof_drawer(me)
                    return 200, {"ok": True, "replayed": True,
                                 "wake_receipt_seq": r.get("seq"),
                                 "automation": _automation_surface(me),
                                 "demo_ready": pf["demo_ready"],
                                 "blockers": pf["blockers"]}
                # planted nonce with no signed receipt: not a replay
                day["automation_nonces"] = [
                    x for x in day["automation_nonces"] if x.get("h") != nh]
        _last = _automation_recorded(me)
        at = _last.get("wake_at") if _last else 0
        if at and 0 <= int(time.time()) - at < 60:
            return 429, {"error": "automation_rate_limited",
                         "honest": "one automation wake per minute; "
                                   "replay the same nonce to retry"}
        board, changed = _wake(me, "automation")
        seq = me["day"]["last_automation_seq"]
        me["day"]["automation_nonces"] = (
            me["day"].get("automation_nonces", []) + [{"h": nh, "seq": seq}])[-64:]
        save_home(home)
        pf = _proof_drawer(me)
        rec = _automation_recorded(me)
        return 200, {"ok": True, "replayed": False,
                     "wake_receipt": {"seq": seq,
                                      "hash": str((rec or {}).get("hash", ""))[:12],
                                      "action": "proactive.wake",
                                      "source": "automation",
                                      "wake_at": int((rec or {}).get(
                                          "wake_at", 0) or 0)},
                     "changed_count": len(changed),
                     "automation": _automation_surface(me),
                     "brain": _brain_surface(me),
                     "demo_ready": pf["demo_ready"],
                     "blockers": pf["blockers"]}
def proof_api(session="",owner_key=""):
    scope,is_owner=scope_of(session,owner_key)
    with _home_lock:
        _h=load_home()
        _sc=_h.get("scopes") if isinstance(_h.get("scopes"),dict) else {}
        me=_sanitize_me(_sc.get(scope) or _blank(),scope)
    return {"scope":"owner" if is_owner else "guest",
            "session":_signed_session(scope),
            "onboarding": _onboarding_surface(me, is_owner),
            "empty_state": _empty_state(me),
            "suggestions": _suggestions(me),
            "judge_run": _judge_run(me, is_owner),
            "demo_script": _demo_script(me, is_owner),
            "rehearsal": _rehearsal_surface(me, is_owner),
            "operator": _operator_surface(me, is_owner),
            "brain": _brain_surface(me),
            "submission": _submission_surface(me, is_owner),
            "entry": _entry_surface(me, is_owner),
            "evidence": _evidence_surface(me, is_owner),
            "doors": _doors_surface(me),
            "seed": _seed_surface(me),
            "proof":_proof_drawer(me),"tamper_demo":_proof_tamper_demo(me)}

# ---- Born tools on her own disk ---------------------------------------
# Tool-birth beat: Devon generates a supported organ, runs its own test
# on this Sprite, writes code+test+catalog under a per-scope directory on
# the Sprite disk, registers it in that user's home only, and executes it
# immediately. Guest and owner each birth into their own scope; shipping
# a PR through the owner's connector stays owner-only. User text never
# becomes code: template + sanitized numeric parameter only, and
# secret-shaped requests are refused before any of this runs.
_TOOL_CAP = 12
_tool_rate = {"birth": [], "run": []}
def _tool_rate_ok(kind):
    now = time.time()
    cap = 120 if kind == "birth" else 300
    _tool_rate[kind] = [t for t in _tool_rate[kind] if now - t < 3600]
    if len(_tool_rate[kind]) >= cap: return False
    _tool_rate[kind].append(now); return True
def _tools_dir(scope):
    base = os.path.dirname(os.path.abspath(HOME_FILE))
    key = hmac.new(_RECEIPT_KEY, ("devon-tools:" + scope).encode(),
                   hashlib.sha256).hexdigest()[:32]
    return os.path.join(base, "devon_tools", key)
def _ensure_tools_dir(scope):
    base = os.path.dirname(os.path.abspath(HOME_FILE))
    root = os.path.join(base, "devon_tools")
    d = _tools_dir(scope)
    for path in (root, d):
        if os.path.islink(path):
            raise RuntimeError("tools dir is a symlink; refusing")
        os.makedirs(path, exist_ok=True)
        if os.path.islink(path) or os.path.realpath(path) != \
                os.path.join(os.path.realpath(base),
                             os.path.relpath(path, base)):
            raise RuntimeError("tools dir escapes home; refusing")
        try: os.chmod(path, 0o700)
        except OSError: pass
    return d
def _atomic_write(path, content):
    tmp = path + ".tmp-" + secrets.token_hex(6)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try: os.remove(tmp)
        except OSError: pass
        raise
def _tool_sig(scope, row):
    return sign({"scope": scope, "slug": row.get("slug"),
                 "kind": row.get("kind"), "stale": row.get("stale"),
                 "code_sha256": row.get("code_sha256"),
                 "test_sha256": row.get("test_sha256"),
                 "incarnation": row.get("incarnation")})
def _tool_sig_ok(scope, row):
    sig = row.get("sig") if isinstance(row, dict) else ""
    return isinstance(sig, str) and bool(sig) and hmac.compare_digest(
        sig.encode(), _tool_sig(scope, row).encode())
def _tool_files(scope, slug):
    d = _tools_dir(scope)
    return (os.path.join(d, slug + ".py"),
            os.path.join(d, "test_" + slug + ".py"),
            os.path.join(d, "catalog.json"))
def _tools_surface(me):
    return [{"slug": t["slug"], "kind": t["kind"], "desc": t["desc"],
             "code_sha256": t["code_sha256"][:12], "test": t["test"],
             "born": t["born"], "uses": t["uses"],
             "last_used": t["last_used"],
             "data_source": t["data_source"]}
            for t in _rows(me, "tools") if isinstance(t, dict)]
def _born_fixture(kind):
    now = _now()
    if kind == "stale_issues":
        return [{"number": 1, "title": "fixture old bug",
                 "labels": [{"name": "bug"}],
                 "created_at": (now - datetime.timedelta(days=90))
                 .isoformat()},
                {"number": 2, "title": "fixture fresh", "labels": [],
                 "created_at": now.isoformat()}]
    if kind == "release_notes":
        return [{"message": "feat: fixture birth"},
                {"message": "fix: fixture leak"}]
    return [{"full_name": "fixture/fresh", "language": "Python",
             "pushed_at": now.isoformat(), "open_issues": 0,
             "stargazers_count": 5, "forks_count": 1},
            {"full_name": "fixture/old", "language": "Rust",
             "pushed_at": (now - datetime.timedelta(days=400))
             .isoformat(), "open_issues": 9,
             "stargazers_count": 0, "forks_count": 0}]
def _born_data(kind, is_owner):
    """Execution data with honest source naming. Mock/fixture data is
    labelled, never dressed as a fresh connector call; guest data has
    private repos filtered before the born tool ever sees it."""
    if MOCK:
        return _born_fixture(kind), "mock_fixture"
    try:
        if kind == "stale_issues":
            repos = gh("/user/repos?sort=updated&per_page=3")
            if not is_owner:
                repos = [r for r in repos if not r.get("private")]
            data = []
            for r in repos[:3]:
                if not isinstance(r, dict) or not r.get("full_name"):
                    continue
                data += [x for x in gh(
                    f"/repos/{r['full_name']}/issues"
                    "?state=open&per_page=10")
                    if isinstance(x, dict) and "pull_request" not in x]
        elif kind == "release_notes":
            repos = gh("/user/repos?sort=updated&per_page=3")
            if not is_owner:
                repos = [r for r in repos if not r.get("private")]
            data = []
            for r in repos[:1]:
                if not isinstance(r, dict) or not r.get("full_name"):
                    continue
                data += [{"message": (c.get("commit") or {})
                          .get("message", "")}
                         for c in gh(f"/repos/{r['full_name']}/commits"
                                     "?per_page=10")
                         if isinstance(c, dict)]
        else:
            data = gh("/user/repos?sort=updated&per_page=20")
            if not is_owner:
                data = [r for r in data if not r.get("private")]
        if not isinstance(data, list): raise RuntimeError("bad data")
        data = [x for x in data if isinstance(x, dict)]
        for x in data:
            if "open_issues" not in x and "open_issues_count" in x:
                x["open_issues"] = x["open_issues_count"]
        return data, "connector_fresh"
    except Exception:
        return _born_fixture(kind), "connector_unavailable_fixture"
def _born_summary(kind, output):
    if kind == "repo_health":
        n = len(output.get('repos') or [])
        return (f"flagged {output.get('flagged') or 'none'} "
                f"of {n} repos" + (" (empty data)" if n == 0 else ""))
    if kind == "stale_issues":
        n = len(output.get('issues') or [])
        return (f"flagged issues {output.get('flagged') or 'none'} "
                f"of {n}" + (" (empty data)" if n == 0 else ""))
    if kind == "language_census":
        langs = output.get("languages") or []
        return "languages " + (", ".join(
            f"{x['language']}×{x['repos']}" for x in langs[:4])
            or "none")
    groups = output.get("groups") or {}
    return (f"release notes: {len(groups.get('features') or [])} "
            f"features, {len(groups.get('fixes') or [])} fixes")
def _execute_born(entry, code, is_owner):
    data, source = _born_data(entry["kind"], is_owner)
    output = _exec_organ(code, entry["slug"], data)
    summary = _born_summary(entry["kind"], output)
    entry["uses"] = int(entry.get("uses") or 0) + 1
    entry["last_used"] = _stamp(); entry["data_source"] = source
    return summary, source
def _read_tool_code(scope, entry):
    """Verified disk code or (None, named refusal). Hash + HMAC sig +
    regenerated-template equality + test hash + size cap."""
    slug = entry["slug"]
    if not _tool_sig_ok(scope, entry):
        return None, (f"{slug} registry row is unsigned/planted — "
                      "refusing to run; delete and re-birth it.")
    code_path, test_path, _ = _tool_files(scope, slug)
    try:
        if os.path.islink(code_path) or os.path.islink(test_path):
            return None, f"{slug} code path is a symlink — refusing."
        if os.path.getsize(code_path) > 100_000:
            return None, f"{slug} code file too large — refusing."
        with open(code_path, "rb") as f: raw = f.read(100_001)
        code = raw.decode("utf-8")
        with open(test_path, "rb") as f: test_raw = f.read(100_001)
    except (OSError, UnicodeDecodeError):
        return None, (f"{slug} is registered but its code/test file is "
                      "missing or unreadable from disk — refusing to "
                      "run; delete and re-birth it.")
    if hashlib.sha256(code.encode()).hexdigest() != \
            entry.get("code_sha256") or \
            code != _organ_code(entry["kind"], entry["stale"]):
        return None, (f"{slug} code on disk does not match its birth "
                      "hash — tampered or corrupted, refusing to run it.")
    if hashlib.sha256(test_raw).hexdigest() != entry.get("test_sha256"):
        return None, (f"{slug} test file on disk does not match its "
                      "birth hash — tampered, refusing to run it.")
    return code, ""
def _write_tool_catalog(me, scope):
    d = _ensure_tools_dir(scope)
    catalog = {"tools": _tools_surface(me)}
    _atomic_write(os.path.join(d, "catalog.json"),
                  json.dumps(catalog, indent=2) + "\n")
def _birth_own_tool(me, scope, request, is_owner):
    """Returns (reply, entry). Birth own-disk always; ship is a
    separate owner-only step composed by the caller."""
    if _secret_shaped(request):
        raise ValueError("secret-shaped birth refused, not stored or echoed")
    kind, slug, stale = birth_plan(request)  # named refusal, no match
    existing = next((t for t in _rows(me, "tools")
                     if t.get("slug") == slug), None)
    if existing is not None:
        code, refusal = _read_tool_code(scope, existing)
        if code is None:
            raise RuntimeError(refusal + " Delete it and birth again.")
        if not _tool_rate_ok("run"):
            raise RuntimeError("tool run rate limit reached; try later")
        summary, source = _execute_born(existing, code, is_owner)
        _write_tool_catalog(me, scope)
        _add_receipt(me, "tool.run", f"{slug}: {summary}")
        return (f"Already born in your home: {slug} — ran it again "
                f"from disk. Result: {summary} "
                f"(data: {source}). Say 'run tool {slug}' anytime, "
                f"'delete tool {slug}' to remove it."), existing
    if len(_rows(me, "tools")) >= _TOOL_CAP:
        raise RuntimeError(f"tool cap reached ({_TOOL_CAP}) — delete a "
                           "born tool first; nothing evicted")
    if not _tool_rate_ok("birth"):
        raise RuntimeError("tool birth rate limit reached; try later")
    spec = _ORGANS[kind]
    code = _organ_code(kind, stale)
    test = _organ_test(kind, slug)
    code_hash = hashlib.sha256(code.encode()).hexdigest()
    test_hash = hashlib.sha256(test.encode()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="devon-birth-") as td:
        with open(os.path.join(td, slug + ".py"), "w") as f: f.write(code)
        with open(os.path.join(td, "test_" + slug + ".py"), "w") as f:
            f.write(test)
        env = {"PATH": os.environ.get("PATH", ""),
               "PYTHONDONTWRITEBYTECODE": "1"}
        t0 = time.time()
        r = subprocess.run([sys.executable, "test_" + slug + ".py"],
                           cwd=td, capture_output=True, text=True,
                           timeout=15, env=env)
        test_ms = round((time.time() - t0) * 1000)
        if r.returncode != 0:
            raise RuntimeError("born tool failed its own test; "
                               "not registered")
    entry = {"slug": slug, "kind": kind, "stale": stale,
             "desc": spec["desc"],
             "code_sha256": code_hash, "test_sha256": test_hash,
             "test": "PASS",
             "test_ms": test_ms, "born": _stamp(), "uses": 0,
             "last_used": "", "data_source": "",
             "incarnation": secrets.token_hex(8), "sig": ""}
    entry["sig"] = _tool_sig(scope, entry)
    _ensure_tools_dir(scope)
    code_path, test_path, _ = _tool_files(scope, slug)
    written = []
    try:
        for path, content in ((code_path, code), (test_path, test)):
            _atomic_write(path, content); written.append(path)
        me["tools"] = _rows(me, "tools") + [entry]
        summary, source = _execute_born(entry, code, is_owner)
        _write_tool_catalog(me, scope)
    except BaseException:
        me["tools"] = [t for t in _rows(me, "tools") if t is not entry]
        for path in written:
            try: os.remove(path)
            except OSError: pass
        raise
    _add_receipt(me, "tool.birth", f"{slug} ({kind})",
                 {"kind": "tool", "text": slug,
                  "incarnation": entry["incarnation"],
                  "code_sha256": code_hash})
    return (f"Born in your home: {slug} — generated, own test PASS "
            f"({test_ms}ms) on this Sprite, code+test+catalog written "
            f"to your scope on disk (sha {code_hash[:12]}), registered. "
            f"Ran it now: {summary} (data: {source}"
            + (" [MOCK]" if MOCK else "") + "). Receipt on your strip "
            f"— 'undo' deletes it; 'run tool {slug}' re-runs from disk."), entry
def _run_born_tool(me, scope, slug, is_owner):
    entry = next((t for t in _rows(me, "tools")
                  if t.get("slug") == slug), None)
    if entry is None:
        # kind name resolves to the unique tool of that kind
        if slug in _ORGANS:
            cands = [t for t in _rows(me, "tools")
                     if t.get("kind") == slug]
            if len(cands) == 1:
                entry = cands[0]; slug = entry["slug"]
            elif len(cands) > 1:
                return ("Several " + slug + " tools: " +
                        ", ".join(t["slug"] for t in cands) +
                        " — name the slug.")
        if entry is None:
            return None
    code, refusal = _read_tool_code(scope, entry)
    if code is None:
        return refusal
    if not _tool_rate_ok("run"):
        return "Tool run rate limit reached; try later."
    summary, source = _execute_born(entry, code, is_owner)
    _write_tool_catalog(me, scope)
    _add_receipt(me, "tool.run", f"{slug}: {summary}")
    return (f"Ran {slug} from your disk: {summary} (data: {source}"
            + (" [MOCK]" if MOCK else "") + ").")
def _delete_born_tool(me, scope, slug):
    """(deleted, residue). Files first; registry row kept on residue
    so delete/forget can retry — never falsely claim purge."""
    rows = _rows(me, "tools")
    if slug not in [t.get("slug") for t in rows]:
        return False, []
    residue = []
    for path in _tool_files(scope, slug)[:2]:
        try:
            if os.path.islink(path): os.unlink(path)
            elif os.path.exists(path): os.remove(path)
        except OSError:
            residue.append(os.path.basename(path))
    if residue:
        return False, residue
    me["tools"] = [t for t in rows if t.get("slug") != slug]
    try:
        if me["tools"]:
            _write_tool_catalog(me, scope)
        else:
            # last tool gone: remove catalog too, no slug residue
            cat = _tool_files(scope, slug)[2]
            if os.path.islink(cat): os.unlink(cat)
            elif os.path.exists(cat): os.remove(cat)
    except OSError:
        residue.append("catalog.json")
    return True, residue
def _purge_born_tools(me, scope):
    """(slugs, residue). Removes the whole scope dir incl. catalog,
    tmp and orphan files; symlink dir is unlinked, never followed."""
    slugs = [t.get("slug") for t in _rows(me, "tools")]
    d = _tools_dir(scope)
    residue = []
    try:
        if os.path.islink(d):
            os.unlink(d)
        elif os.path.isdir(d):
            shutil.rmtree(d)
    except OSError:
        residue.append("tools-dir")
    if os.path.exists(d) and not os.path.islink(d):
        residue.append("tools-dir")
    if not residue:
        me["tools"] = []
    return slugs, sorted(set(residue))

# ---- Doors: coding/design/research/money/health/life-day ------
# Consensus six doors; coding/design are Merlin parts (deterministic
# artifact/spec, never executed/image-faked), brain is Merlin's.
# Research has NO source door granted yet: it refuses
# by name, never brain-only dressed as researched. Money/health are
# local own-scope deterministic records; play seed never counts as
# real money; health is tracking, never diagnosis. Reminders fire
# only when a wake actually surfaces them (surfaced_at), held != fired.
DOORS_VERSION = "doors-v20-coding-design-research-money-health-life"
def _door_id(prefix, text):
    return h({"door": prefix, "text": text, "t": _stamp(),
              "n": secrets.token_hex(4)})[:16]
def _next_recurrence(base, rec, now=None, anchor_day=0,
                     anchor_month=0):
    now = int(time.time()) if now is None else now
    base = int(base or now)
    if rec == "monthly":
        import calendar as _cal
        while base <= now:
            d = datetime.datetime.fromtimestamp(
                base, datetime.timezone.utc)
            y = d.year + (1 if d.month == 12 else 0)
            mo = 1 if d.month == 12 else d.month + 1
            day = min(anchor_day or d.day,
                      _cal.monthrange(y, mo)[1])
            base = int(d.replace(year=y, month=mo, day=day).timestamp())
        return base
    if rec == "yearly":
        import calendar as _cal
        while base <= now:
            d = datetime.datetime.fromtimestamp(
                base, datetime.timezone.utc)
            y = d.year + 1
            mo = anchor_month or d.month
            day = min(anchor_day or d.day,
                      _cal.monthrange(y, mo)[1])
            base = int(d.replace(year=y, month=mo, day=day).timestamp())
        return base
    step = 86400 if rec == "daily" else 604800
    while base <= now: base += step
    return base
_NUMWORDS = {"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,
             "seven":7,"eight":8,"nine":9,"ten":10,"twenty":20,
             "thirty":30,"forty":40,"fifty":50,"sixty":60,
             "seventy":70,"eighty":80,"ninety":90}
def _amount(text):
    """Last non-ordinal amount wins (price, not count): 50k/1.5m/
    120,000/fifty thousand/0 -> int whole units or None."""
    t = str(text).lower()
    ms = [m for m in re.finditer(
        r"(\d[\d,]*(?:\.\d+)?)\s*([km])?\b", t)
        if not re.match(r"(st|nd|rd|th)\b", t[m.end():])]
    if ms:
        m = ms[-1]
        try: v = float(m.group(1).replace(",", ""))
        except ValueError: return None
        if m.group(2) == "k": v *= 1000
        elif m.group(2) == "m": v *= 1000000
        v = int(round(v))
        return v if 0 <= v <= 10**12 else None
    m = re.search(r"\b((?:fifty|sixty|seventy|eighty|ninety|forty|"
                  r"thirty|twenty|ten|one|two|three|four|five|six|"
                  r"seven|eight|nine)(?:[ -](?:one|two|three|four|"
                  r"five|six|seven|eight|nine))?)\s+"
                  r"(thousand|million)\b", t)
    if m:
        v = sum(_NUMWORDS.get(x, 0)
                for x in re.split(r"[ -]", m.group(1)))
        return v * (1000 if m.group(2) == "thousand" else 1000000)
    return None
def _money_floor(me):
    floor = me.get("money_floor") or 0
    for r in _rules_surface(me):
        t = r["text"].lower()
        if "under" in t or "floor" in t or "below" in t:
            a = _amount(t.split("under")[-1].split("below")[-1]
                        .split("floor")[-1])
            if a: floor = max(floor, a)
    return floor
def _money_math(me):
    rows = _rows(me, "money")
    base, base_label = None, ""
    for r in rows:
        if r.get("kind") == "balance":
            base, base_label = r["amount"], r["label"]
    _idx = max((i for i, r in enumerate(rows)
                if r.get("kind") == "balance"), default=-1)
    _after = rows[_idx + 1:] if _idx >= 0 else rows
    income = sum(r["amount"] for r in _after
                 if r.get("kind") == "income" and not r.get("future"))
    upcoming = sum(r["amount"] for r in rows
                   if r.get("kind") == "income" and r.get("future"))
    def _is_future_exp(r):
        if r.get("future"): return True
        try:
            ts = datetime.datetime.strptime(
                r.get("t", ""), "%Y-%m-%d %H:%M UTC").replace(
                    tzinfo=datetime.timezone.utc).timestamp()
            return ts > time.time()
        except Exception:
            return False
    expense = sum(r["amount"] for r in _after
                  if r.get("kind") == "expense"
                  and not _is_future_exp(r))
    bills = [r for r in rows if r.get("kind") in
             ("bill", "subscription") and not r.get("paid")
             and not r.get("paused")]
    subs = [r for r in rows if r.get("kind") == "subscription"
            and not r.get("paid") and not r.get("paused")]
    paused_subs = [r for r in rows
                   if r.get("kind") == "subscription"
                   and r.get("paused") and not r.get("paid")]
    bill_total = sum(r["amount"] for r in bills)
    current = (base + income - expense) if base is not None else None
    _goal_by_label = {}
    for r in rows:
        if r.get("kind") == "goal":
            _goal_by_label[r["label"].lower()] = r
    goals = list(_goal_by_label.values())
    allocs = [r for r in rows if r.get("kind") == "allocation"]
    _orphan = [r for r in allocs
               if r["label"].lower() not in _goal_by_label]
    _valid_allocs = [r for r in allocs if r not in _orphan]
    spent = {}
    for r in rows:
        if r.get("kind") == "expense" and not _is_future_exp(r):
            spent[r["label"]] = spent.get(r["label"], 0) + r["amount"]
    def _row_age_days(r):
        try:
            ts = datetime.datetime.strptime(
                r.get("t", ""), "%Y-%m-%d %H:%M UTC").replace(
                    tzinfo=datetime.timezone.utc).timestamp()
            return (time.time() - ts) / 86400
        except Exception:
            return None
    _exp30 = [r for r in rows if r.get("kind") == "expense"
              and not _is_future_exp(r)
              and (_row_age_days(r) is None
                   or 0 <= _row_age_days(r) <= 30)]
    _future_exp = [r for r in rows if r.get("kind") == "expense"
                   and _is_future_exp(r)]
    spent_30d = sum(r["amount"] for r in _exp30)
    after_bills = (current - bill_total
                   if current is not None else None)
    pool = max(0, after_bills) if after_bills is not None else None
    goals_detail = []
    for g in goals:
        allocated = sum(r["amount"] for r in _valid_allocs
                        if r["label"].lower() == g["label"].lower())
        if _valid_allocs:
            saved = (min(allocated, pool, g["amount"])
                     if pool is not None else None)
        else:
            saved = (min(pool, g["amount"])
                     if pool is not None else None)
        if pool is not None and saved is not None: pool -= saved
        _months = {"january":1,"february":2,"march":3,"april":4,
                   "may":5,"june":6,"july":7,"august":8,
                   "september":9,"october":10,"november":11,
                   "december":12}
        _abbr = {k[:3]: v for k, v in _months.items()}
        _dm = re.search(r"by\s+(next\s+)?(" + "|".join(
            list(_months) + list(_abbr)) + r")\b(?:\s+(\d{1,2}))?",
                        g.get("due_label", "").lower())
        _mleft = None
        if _dm:
            _loc0, _tz0 = _local_now(me)
            _tm = _months.get(_dm.group(2)) or _abbr[_dm.group(2)]
            _mleft = (_tm - _loc0.month) % 12
            if _dm.group(1): _mleft += 12
            if _mleft == 0 and _dm.group(3) and \
                    int(_dm.group(3)) < _loc0.day:
                _mleft = 12
        _rem0 = (max(0, g["amount"] - saved)
                 if saved is not None else None)
        goals_detail.append({
            "label": g["label"], "amount": g["amount"],
            "due_label": g.get("due_label", ""),
            "months_left": _mleft,
            "needed_per_month": (
                0 if _rem0 == 0 else
                _rem0 if _mleft == 0 else
                -(-_rem0 // _mleft) if _rem0 and _mleft else None),
            "allocated": allocated, "saved_toward": saved,
            "remaining": (max(0, g["amount"] - saved)
                          if saved is not None else None),
            "pct": (min(100, round(100 * saved / g["amount"]))
                    if saved is not None and g["amount"] else None)})
    _budget_caps = {r["label"].lower(): r["amount"]
                    for r in rows if r.get("kind") == "budget"}
    _debt_by = {}
    for r in rows:
        if r.get("kind") in ("debt", "debt_payment"):
            _e = _debt_by.setdefault(r["label"].lower(),
                {"label": r["label"], "original": 0, "paid": 0})
            _e["label"] = r["label"]
            _e["original" if r["kind"] == "debt" else "paid"] += \
                r["amount"]
    _debts = sorted(
        [{**e, "owed": max(0, e["original"] - e["paid"]),
          "overpaid": max(0, e["paid"] - e["original"])}
         for e in _debt_by.values()],
        key=lambda e: (-e["owed"], e["label"].lower()))
    _total_debt = sum(e["owed"] for e in _debts)
    _recv_by = {}
    for r in rows:
        if r.get("kind") in ("receivable", "receivable_payment"):
            _e = _recv_by.setdefault(r["label"].lower(),
                {"label": r["label"], "original": 0, "paid": 0})
            _e["label"] = r["label"]
            _e["original" if r["kind"] == "receivable"
               else "paid"] += r["amount"]
    _recvs = sorted(
        [{**e, "owed_to_you": max(0, e["original"] - e["paid"]),
          "overpaid": max(0, e["paid"] - e["original"])}
         for e in _recv_by.values()],
        key=lambda e: (-e["owed_to_you"], e["label"].lower()))
    _total_recv = sum(e["owed_to_you"] for e in _recvs)
    _exp_rows = sorted(
        [r for r in rows if r.get("kind") == "expected_income"],
        key=lambda r: (r.get("due_at") or 4102444800,
                       r["label"].lower()))
    _now10 = int(time.time())
    _expected = [{"label": r["label"], "amount": r["amount"],
                  "due_at": r.get("due_at") or 0,
                  "due_label": r.get("due_label", ""),
                  "overdue": bool(r.get("due_at")
                                  and r["due_at"] < _now10)}
                 for r in _exp_rows]
    _exp_total = sum(r["amount"] for r in _exp_rows)
    _exp_overdue = sum(r["amount"] for r in _exp_rows
                       if r.get("due_at") and r["due_at"] < _now10)
    _exp_due30 = sum(r["amount"] for r in _exp_rows
                     if r.get("due_at")
                     and _now10 <= r["due_at"]
                     <= _now10 + 30 * 86400)
    goal = goals_detail[-1] if goals_detail else None
    total_alloc = sum(r["amount"] for r in _valid_allocs)
    effective_alloc = sum(g["saved_toward"] or 0
                          for g in goals_detail) if _valid_allocs else 0
    _inst = [{"label": r["label"], "amount": r["amount"],
              "months": r.get("months") or 0,
              "monthly": -(-r["amount"]
                           // max(1, r.get("months") or 1)),
              "paid_amount": r.get("paid_amount") or 0,
              "remaining": max(0, r["amount"]
                               - (r.get("paid_amount") or 0)),
              "payments_left": (
                  -(-max(0, r["amount"]
                         - (r.get("paid_amount") or 0))
                    // max(1, -(-r["amount"]
                                // max(1, r.get("months")
                                       or 1)))))}
             for r in sorted(
                 [r for r in rows
                  if r.get("kind") == "installment"],
                 key=lambda r: (r["label"].lower(),
                                r["amount"]))]
    _refunds=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="refund"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _cashbacks=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="cashback"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _reimbursements=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="reimbursement"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _deposits=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="deposit"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _advances=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="advance"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _grants=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="grant"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _stipends=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="stipend"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _dividends=[{"label":r["label"],"amount":r["amount"],"received_amount":r.get("paid_amount") or 0,"remaining":max(0,r["amount"]-(r.get("paid_amount") or 0))} for r in sorted([r for r in rows if r.get("kind")=="dividend"],key=lambda r:(r["label"].lower(),r["amount"]))]
    _wish_rows = sorted(
        [r for r in rows if r.get("kind") == "wishlist"],
        key=lambda r: (r["amount"], r["label"].lower()))
    _wish_avail = (after_bills - _money_floor(me)
                   - _total_debt - effective_alloc
                   if after_bills is not None else None)
    _wish_cum = 0; _wish = []
    for r in _wish_rows:
        _wish_cum += r["amount"]
        _wish.append({"label": r["label"],
                      "amount": r["amount"],
                      "afford_now": (_wish_avail is not None
                                     and _wish_cum
                                     <= _wish_avail)})
    return {"base": base, "base_label": base_label, "income": income,
            "goal": goal, "goals": goals_detail,
            "allocations": [{"label": r["label"],
                             "amount": r["amount"]}
                            for r in _valid_allocs],
            "orphan_allocations": [{"label": r["label"],
                                    "amount": r["amount"]}
                                   for r in _orphan],
            "allocated_total": total_alloc,
            "effective_allocated": effective_alloc,
            "unallocated_after_bills": (
                max(0, after_bills - effective_alloc)
                if after_bills is not None else None),
            "over_allocated": (
                max(0, total_alloc - max(0, after_bills))
                if after_bills is not None else None),
            "projection_30d": (
                current - sum(b["amount"] for b in bills
                              if not b.get("due_day")
                              or _bill_in_days(me, b) is not None
                              and -30 <= _bill_in_days(me, b) <= 30)
                + upcoming + _exp_due30
                if current is not None else None),
            "projection_note": ("current - bills due within 30d "
                                "- undated bills (assumed due) + "
                                "upcoming income + expected "
                                "income due within 30d (overdue "
                                "expected excluded, named); "
                                "local ledger, "
                                "seed excluded"),
            "subscriptions": [{"label": r["label"],
                               "amount": r["amount"],
                               "due_day": r.get("due_day") or 0}
                              for r in subs],
            "subscriptions_monthly_total": sum(
                r["amount"] for r in subs),
            "paused_subscriptions": [
                {"label": r["label"], "amount": r["amount"]}
                for r in paused_subs],
            "budgets": [
                {"label": lab, "cap": cap, "spent_30d": sp,
                 "remaining": cap - sp, "over": sp > cap,
                 "pct_used": (int(100 * sp / cap) if cap else None),
                 "status": ("over" if sp > cap else
                            "warning" if cap and sp >= 0.8 * cap
                            else "ok")}
                for lab, cap, sp in [
                    (lab, cap, sum(
                        r["amount"] for r in _exp30
                        if (re.sub(r"[-:]+", " ",
                                   r["label"].lower())
                            == lab
                            or re.sub(r"[-:]+", " ",
                                      r["label"].lower())
                            .startswith(lab + " "))
                        and not any(
                            other != lab and len(other) > len(lab)
                            and (re.sub(r"[-:]+", " ",
                                        r["label"].lower())
                                 == other
                                 or re.sub(r"[-:]+", " ",
                                           r["label"].lower())
                                 .startswith(other + " "))
                            for other in _budget_caps)))
                    for lab, cap in _budget_caps.items()]],
            "debts": _debts, "total_debt": _total_debt,
            "debt_overpaid": sum(e["overpaid"] for e in _debts),
            "receivables": _recvs,
            "total_receivable": _total_recv,
            "receivable_overpaid": sum(
                e["overpaid"] for e in _recvs),
            "net_position": (current - _total_debt + _total_recv
                             if current is not None else None),
            "expected_income": _expected,
            "expected_income_total": _exp_total,
            "expected_income_overdue": _exp_overdue,
            "expected_income_due_30d": _exp_due30,
            "installments": _inst,
            "installment_monthly_total": sum(
                x["monthly"] for x in _inst
                if x["remaining"] > 0),
            "installment_remaining_total": sum(
                x["remaining"] for x in _inst),
            "refunds": _refunds,
            "refund_remaining_total": sum(x["remaining"] for x in _refunds),
            "cashbacks": _cashbacks,
            "cashback_remaining_total": sum(x["remaining"] for x in _cashbacks),
            "reimbursements": _reimbursements,
            "reimbursement_remaining_total": sum(x["remaining"] for x in _reimbursements),
            "deposits": _deposits,
            "deposit_remaining_total": sum(x["remaining"] for x in _deposits),
            "advances": _advances,
            "advance_remaining_total": sum(x["remaining"] for x in _advances),
            "grants": _grants,
            "grant_remaining_total": sum(x["remaining"] for x in _grants),
            "stipends": _stipends,
            "stipend_remaining_total": sum(x["remaining"] for x in _stipends),
            "dividends": _dividends,
            "dividend_remaining_total": sum(x["remaining"] for x in _dividends),
            "wishlist": _wish,
            "wishlist_total": sum(r["amount"]
                                  for r in _wish_rows),
            "wishlist_affordable": sum(
                1 for w in _wish if w["afford_now"]),
            "spent_30d": spent_30d,
            "future_expense_excluded": sum(
                r["amount"] for r in _future_exp),
            "future_expense_count": len(_future_exp),
            "runway_months": (
                round(max(0, after_bills) / spent_30d, 2)
                if after_bills is not None and spent_30d else None),
            "runway_note": ("after-bills / expense logged in last "
                            "30d (undated counted recent, named); "
                            "estimate from local ledger, seed "
                            "excluded" if spent_30d else
                            "no expense logged in last 30d — "
                            "runway unknown, not invented"),
            "spent_by_label": dict(sorted(
                spent.items(), key=lambda kv: -kv[1])[:5]),
            "upcoming_income": upcoming,
            "expense": expense, "bills": bills,
            "bill_total": bill_total, "current": current,
            "after_bills": after_bills,
            "headroom_above_floor": (
                after_bills - _money_floor(me)
                if after_bills is not None else None),
            "floor": _money_floor(me)}
def _health_adjustment(me):
    rows = _rows(me, "health")
    sleeps = [r for r in rows if r.get("kind") == "sleep"]
    def _recent(r):
        try:
            ts = datetime.datetime.strptime(
                r.get("t", ""), "%Y-%m-%d %H:%M UTC").replace(
                    tzinfo=datetime.timezone.utc).timestamp()
            return 0 <= time.time() - ts <= 48 * 3600
        except Exception:
            return True
    symptoms = [r for r in rows if r.get("kind") == "symptom"
                and _recent(r)]
    _energy = [r for r in rows if r.get("kind") == "energy"
               and _recent(r) and r.get("value")]
    _pain = [r for r in rows if r.get("kind") == "pain"
             and _recent(r)
             and isinstance(r.get("value"), (int, float))]
    _weights = [r for r in rows if r.get("kind") == "weight"
                and r.get("value")]
    light = bool((sleeps and _recent(sleeps[-1])
                  and sleeps[-1].get("value", 99) < 6)
                 or symptoms
                 or (_energy and _energy[-1]["value"] <= 3)
                 or (_pain and _pain[-1]["value"] >= 7))
    _seen = set(); _sl = []
    for r in sleeps:
        if not r.get("value") or not _recent(r): continue
        _k = (str(r.get("t", ""))[:10], r["value"])
        if _k in _seen: continue
        _seen.add(_k); _sl.append(r["value"])
    _sl = _sl[-7:]
    return {"sleep_avg_recent": (round(sum(_sl)/len(_sl), 2)
                                 if _sl else None),
            "sleep_debt_hours": (round(sum(max(0, 8-v) for v in _sl), 2)
                                 if _sl else None),
            "steps_latest": next((r["value"] for r in reversed(rows)
                                  if r.get("kind") == "steps"), None),
            "steps_avg_recent": (lambda v: round(sum(v)/len(v))
                                 if v else None)(
                [r["value"] for r in rows
                 if r.get("kind") == "steps" and r.get("value")
                 and _recent(r)][-7:]),
            "water_avg_recent": (lambda v: round(sum(v)/len(v), 2)
                                 if v else None)(
                [r["value"] for r in rows
                 if r.get("kind") == "water" and r.get("value")
                 and _recent(r)][-7:]),
            "workouts_recent": sum(
                1 for r in rows if r.get("kind") == "workout"
                and _recent(r)),
            "energy_latest": (_energy[-1]["value"] if _energy
                              else None),
            "mood_latest": next((r["value"] for r in reversed(rows)
                                 if r.get("kind") == "mood"
                                 and r.get("value")
                                 and _recent(r)), None),
            "sleep_trend": ("improving" if len(_sl) >= 2
                            and _sl[-1] > sum(_sl[:-1])/len(_sl[:-1])
                            else "declining" if len(_sl) >= 2
                            and _sl[-1] < sum(_sl[:-1])/len(_sl[:-1])
                            else "steady" if _sl else None),
            "water_latest": next((r["value"] for r in reversed(rows)
                                  if r.get("kind") == "water"), None),
            "weight_latest_kg": (_weights[-1]["value"]
                                 if _weights else None),
            "weight_delta_kg": (
                round(_weights[-1]["value"]
                      - _weights[0]["value"], 2)
                if len(_weights) >= 2 else None),
            "pain_latest": (_pain[-1]["value"] if _pain else None),
            "temperature_latest_c": next(
                (r["value"] for r in reversed(rows)
                 if r.get("kind") == "temperature"
                 and r.get("value")), None),
            "medication_taken_recent": sum(
                1 for r in rows
                if r.get("kind") == "medication_taken"
                and _recent(r)),
            "medication_missed_recent": sum(
                1 for r in rows
                if r.get("kind") == "medication_missed"
                and _recent(r)),
            "caffeine_latest_mg": next(
                (r["value"] for r in reversed(rows)
                 if r.get("kind") == "caffeine"
                 and r.get("value")), None),
            "caffeine_recent_mg": sum(
                r["value"] for r in rows
                if r.get("kind") == "caffeine" and _recent(r)
                and isinstance(r.get("value"), (int, float))),
            "blood_sugar_latest_mg_dl": next(
                (r["value"] for r in reversed(rows)
                 if r.get("kind") == "blood_sugar"
                 and r.get("value")), None),
            "spo2_latest": next(
                (int(r["value"]) for r in reversed(rows)
                 if r.get("kind") == "spo2" and r.get("value")),
                None),
            "spo2_avg_recent": (lambda v: round(sum(v)/len(v), 1)
                                if v else None)(
                [r["value"] for r in rows
                 if r.get("kind") == "spo2" and r.get("value")
                 and _recent(r)][-7:]),
            "respiratory_rate_latest": next(
                (int(r["value"]) for r in reversed(rows)
                 if r.get("kind") == "respiratory_rate"
                 and r.get("value")), None),
            "respiratory_rate_avg_recent": (
                lambda v: round(sum(v)/len(v), 1) if v else None)(
                [r["value"] for r in rows
                 if r.get("kind") == "respiratory_rate"
                 and r.get("value") and _recent(r)][-7:]),
            "hrv_latest_ms": next(
                (int(r["value"]) for r in reversed(rows)
                 if r.get("kind") == "hrv" and r.get("value")),
                None),
            "hrv_avg_recent_ms": (
                lambda v: round(sum(v)/len(v), 1) if v else None)(
                [r["value"] for r in rows
                 if r.get("kind") == "hrv" and r.get("value")
                 and _recent(r)][-7:]),
            "vo2_max_latest": next(
                (int(r["value"]) for r in reversed(rows)
                 if r.get("kind") == "vo2_max" and r.get("value")),
                None),
            "vo2_max_avg_recent": (
                lambda v: round(sum(v)/len(v), 1) if v else None)(
                [r["value"] for r in rows
                 if r.get("kind") == "vo2_max" and r.get("value")
                 and _recent(r)][-7:]),
            "body_fat_latest": next(
                (r["value"] for r in reversed(rows)
                 if r.get("kind") == "body_fat"
                 and r.get("value")), None),
            "body_fat_avg_recent": (
                lambda v: round(sum(v)/len(v), 1) if v else None)(
                [r["value"] for r in rows
                 if r.get("kind") == "body_fat"
                 and r.get("value") and _recent(r)][-7:]),
            "muscle_mass_latest_kg": next((r["value"] for r in reversed(rows) if r.get("kind")=="muscle_mass" and r.get("value")),None),
            "muscle_mass_avg_recent_kg": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="muscle_mass" and r.get("value") and _recent(r)][-7:]),
            "waist_latest_cm": next((r["value"] for r in reversed(rows) if r.get("kind")=="waist" and r.get("value")),None),
            "waist_avg_recent_cm": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="waist" and r.get("value") and _recent(r)][-7:]),
            "hip_latest_cm": next((r["value"] for r in reversed(rows) if r.get("kind")=="hip" and r.get("value")),None),
            "hip_avg_recent_cm": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="hip" and r.get("value") and _recent(r)][-7:]),
            "chest_latest_cm": next((r["value"] for r in reversed(rows) if r.get("kind")=="chest" and r.get("value")),None),
            "chest_avg_recent_cm": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="chest" and r.get("value") and _recent(r)][-7:]),
            "neck_latest_cm": next((r["value"] for r in reversed(rows) if r.get("kind")=="neck" and r.get("value")),None),
            "neck_avg_recent_cm": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="neck" and r.get("value") and _recent(r)][-7:]),
            "calf_latest_cm": next((r["value"] for r in reversed(rows) if r.get("kind")=="calf" and r.get("value")),None),
            "calf_avg_recent_cm": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="calf" and r.get("value") and _recent(r)][-7:]),
            "forearm_latest_cm": next((r["value"] for r in reversed(rows) if r.get("kind")=="forearm" and r.get("value")),None),
            "forearm_avg_recent_cm": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="forearm" and r.get("value") and _recent(r)][-7:]),
            "thigh_latest_cm": next((r["value"] for r in reversed(rows) if r.get("kind")=="thigh" and r.get("value")),None),
            "thigh_avg_recent_cm": (lambda v: round(sum(v)/len(v),1) if v else None)([r["value"] for r in rows if r.get("kind")=="thigh" and r.get("value") and _recent(r)][-7:]),
            "bp_latest": next((f"{int(r['value'])}/"
                               f"{r.get('diastolic') or '?'}"
                               for r in reversed(rows)
                               if r.get("kind") == "blood_pressure"
                               and r.get("value")), None),
            "heart_rate_latest": next(
                (r["value"] for r in reversed(rows)
                 if r.get("kind") == "heart_rate"
                 and r.get("value")), None),
            "sleep_range_recent": (
                [min(_sl), max(_sl)] if _sl else None),
            "lighten_today": light,
            "latest_sleep_hours": (sleeps[-1]["value"]
                                   if sleeps and _recent(sleeps[-1])
                                   else None),
            "symptoms_logged": len(symptoms),
            "note": ("lighten today: short sleep / symptom / low energy / high pain logged — "
                     "tracking only, not diagnosis" if light else
                     "no lightening signal in your log")}
def _due_reminders(me, now=None):
    now = int(time.time()) if now is None else now
    due, upcoming = [], []
    for r in _rows(me, "reminders"):
        if not isinstance(r, dict): continue
        row = {"text": _safe_text(r.get("text", "")),
               "due_at": r.get("due_at") or 0,
               "due_label": r.get("due_label", ""),
               "surfaced_at": r.get("surfaced_at") or 0,
               "fired": bool(r.get("surfaced_at")),
               "recurrence": r.get("recurrence", ""),
               "anchor_day": r.get("anchor_day", 0),
               "anchor_month": r.get("anchor_month", 0),
               "snoozes": r.get("snoozes", 0)}
        if row["due_at"] and row["due_at"] <= now \
                and not row["surfaced_at"]: due.append(row)
        elif row["due_at"] and not row["surfaced_at"]: upcoming.append(row)
    return due, upcoming
def _life_conflicts(me):
    out = []
    due, upcoming = _due_reminders(me)
    by_hour = {}
    for r in due + upcoming:
        by_hour.setdefault(r["due_at"] // 3600, []).append(r["text"])
    for texts in by_hour.values():
        if len(texts) > 1:
            out.append("reminders due same hour: " + "; ".join(texts[:3]))
    adj = _health_adjustment(me)
    tasks = [str(t.get("text", "")) for t in _rows(me, "tasks")
             if isinstance(t, dict) and not t.get("done")]
    if adj["lighten_today"] and any(
            re.search(r"\b(gym|run|workout|training)\b", t, re.I)
            for t in tasks):
        out.append("health log says lighten today but a workout/gym "
                   "task is open")
    for r in _rules_surface(me):
        t = r["text"].lower()
        if "physio" in t and ("run" in t or "gym" in t):
            appts = [x for x in _rows(me, "health")
                     if x.get("kind") == "appointment"
                     and "physio" in x.get("text", "").lower()]
            if appts and any(re.search(r"\b(run|gym)\b", x, re.I)
                             for x in tasks):
                out.append("standing rule vs plan: " + r["text"])
        if "no meetings before" in t:
            out.append("standing rule bounds plan: " + r["text"])
    for r in _rows(me, "research"):
        if r.get("status") == "sourced": continue
        if r.get("due_at") and r["due_at"] < int(time.time()):
            out.append(f"research deadline passed (still "
                       f"unavailable, never faked): {r['query'][:60]}")
        elif _research_age_days(r) >= 7:
            out.append(f"research pending {_research_age_days(r)}d "
                       f"(stale queue): {r['query'][:60]}")
    mm = _money_math(me)
    for b in _bills_due_soon(me):
        out.append(f"bill due soon: {b['label']} {b['amount']:,} "
                   + (f"overdue {-b['in_days']}d" if b["in_days"] < 0
                      else f"in {b['in_days']}d"))
    for _bd in mm.get("budgets") or []:
        if _bd.get("over"):
            out.append(f"budget over: {_bd['label']} spent "
                       f"{_bd['spent_30d']:,} of cap "
                       f"{_bd['cap']:,} in last 30d")
        elif _bd.get("status") == "warning":
            out.append(f"budget warning: {_bd['label']} at "
                       f"{_bd.get('pct_used')}% of cap "
                       f"({_bd['spent_30d']:,}/{_bd['cap']:,}) "
                       f"in last 30d")
    _cap = me.get("capacity_minutes") or 0
    _open_txt = {str(t.get("text", "")).lower()
                 for t in _rows(me, "tasks")
                 if isinstance(t, dict) and not t.get("done")}
    _est = sum(t.get("estimate_minutes") or 0
               for t in _rows(me, "tasks")
               if isinstance(t, dict) and not t.get("done")
               and (t.get("depends_on") or "").lower()
               not in _open_txt
               and (t.get("deferred_until") or 0)
               <= int(time.time()))
    if _cap and _est > _cap:
        out.append(f"plan over capacity: open estimates {_est} "
                   f"minutes vs capacity {_cap} minutes today")
    if mm.get("over_allocated"):
        out.append({"move": f"goals over-allocated by "
                            f"{mm['over_allocated']:,}",
                    "why": "allocations exceed after-bills pool; "
                           "effective progress capped in goal order"})
    if mm.get("goal") and mm["goal"].get("remaining"):
        out.append(f"money goal {mm['goal']['label']}: "
                   f"{mm['goal']['remaining']:,} still to save "
                   f"(after bills, seed excluded)")
    if mm["current"] is not None and mm["floor"] and \
            mm["current"] - mm["bill_total"] < mm["floor"]:
        out.append(f"money: bills due would dip under floor "
                   f"{mm['floor']:,}")
    if mm.get("total_debt") and mm.get("after_bills") is not None \
            and mm["total_debt"] > max(0, mm["after_bills"]):
        out.append(f"debt exceeds after-bills: owed "
                   f"{mm['total_debt']:,} vs after bills "
                   f"{mm['after_bills']:,} (net position "
                   f"{mm.get('net_position')})")
    for t in _rows(me, "tasks"):
        if isinstance(t, dict) and not t.get("done") \
                and t.get("deadline_at") \
                and t["deadline_at"] < int(time.time()):
            out.append(f"task deadline passed: "
                       f"{str(t.get('text', ''))[:60]} "
                       f"({t.get('deadline_label', '')})")
    _open_texts = {str(t.get("text", "")).lower()
                   for t in _rows(me, "tasks")
                   if isinstance(t, dict) and not t.get("done")}
    for t in _rows(me, "tasks"):
        if isinstance(t, dict) and not t.get("done") \
                and (t.get("depends_on") or "").lower() \
                in _open_texts and t.get("deadline_at") \
                and t["deadline_at"] <= int(time.time()) + 86400:
            out.append(f"task blocked by {t['depends_on']}: "
                       f"{str(t.get('text', ''))[:60]} deadline "
                       f"{t.get('deadline_label', '')} — do the "
                       f"blocker first")
    _tcyc = []
    for t in _rows(me, "tasks"):
        if not isinstance(t, dict) or t.get("done"): continue
        _seen, _cur = [], str(t.get("text", "")).lower()
        while _cur in _open_texts and _cur not in _seen:
            _seen.append(_cur)
            _cur = next(((x.get("depends_on") or "").lower()
                         for x in _rows(me, "tasks")
                         if isinstance(x, dict)
                         and str(x.get("text", "")).lower()
                         == _cur), "")
        if _cur in _seen:
            _tcyc = _seen[_seen.index(_cur):]; break
    if _tcyc:
        out.append("task dependency cycle: "
                   + " -> ".join(_tcyc)[:100]
                   + " — clear one dependency")
    _rcyc = _research_critical(_rows(me, "research"))["cycle"]
    if _rcyc:
        out.append("research dependency cycle: "
                   + " -> ".join(_rcyc)[:100]
                   + " — clear one dependency")
    for _ex in mm.get("expected_income") or []:
        if _ex.get("overdue"):
            out.append(f"expected income overdue: "
                       f"{_ex['label']} {_ex['amount']:,} "
                       f"({_ex.get('due_label', '')}) — not "
                       f"counted as cash until received")
    if adj["lighten_today"] and any(
            isinstance(t, dict) and not t.get("done")
            and t.get("energy_level") == "high"
            for t in _rows(me, "tasks")):
        out.append("health log says lighten today but a "
                   "high-energy task is open")
    if mm.get("wishlist_total") and \
            mm.get("headroom_above_floor") is not None and \
            mm["wishlist_total"] > max(
                0, mm["headroom_above_floor"]):
        out.append(f"wishlist exceeds headroom: total "
                   f"{mm['wishlist_total']:,} vs headroom above "
                   f"floor {mm['headroom_above_floor']:,} "
                   f"(wishlist is not spent, seed excluded)")
    _ref13=[x for x in mm.get("refunds") or [] if x["remaining"]>0]
    if _ref13 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"refund pending while under floor: {_ref13[0]['label']} remaining {_ref13[0]['remaining']:,} (not cash until received)")
    _cb14=[x for x in mm.get("cashbacks") or [] if x["remaining"]>0]
    if _cb14 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"cashback pending while under floor: {_cb14[0]['label']} remaining {_cb14[0]['remaining']:,} (not cash until received)")
    _rb15=[x for x in mm.get("reimbursements") or [] if x["remaining"]>0]
    if _rb15 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"reimbursement pending while under floor: {_rb15[0]['label']} remaining {_rb15[0]['remaining']:,} (not cash until received)")
    _rb16=[x for x in mm.get("deposits") or [] if x["remaining"]>0]
    if _rb16 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"deposit pending while under floor: {_rb16[0]['label']} remaining {_rb16[0]['remaining']:,} (not cash until received)")
    _rb17=[x for x in mm.get("advances") or [] if x["remaining"]>0]
    if _rb17 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"advance pending while under floor: {_rb17[0]['label']} remaining {_rb17[0]['remaining']:,} (not cash until received)")
    _rb17=[x for x in mm.get("grants") or [] if x["remaining"]>0]
    if _rb17 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"grant pending while under floor: {_rb17[0]['label']} remaining {_rb17[0]['remaining']:,} (not cash until received)")
    _rb18=[x for x in mm.get("stipends") or [] if x["remaining"]>0]
    if _rb18 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"stipend pending while under floor: {_rb18[0]['label']} remaining {_rb18[0]['remaining']:,} (not cash until received)")
    _rb19=[x for x in mm.get("dividends") or [] if x["remaining"]>0]
    if _rb19 and mm.get("after_bills") is not None and mm["after_bills"] < _money_floor(me):
        out.append(f"dividend pending while under floor: {_rb19[0]['label']} remaining {_rb19[0]['remaining']:,} (not cash until received)")
    if mm.get("installment_monthly_total") and \
            mm.get("headroom_above_floor") is not None and \
            mm["installment_monthly_total"] > max(
                0, mm["headroom_above_floor"]):
        out.append(f"installments exceed headroom: monthly "
                   f"{mm['installment_monthly_total']:,} vs "
                   f"headroom above floor "
                   f"{mm['headroom_above_floor']:,} "
                   f"(remaining "
                   f"{mm.get('installment_remaining_total'):,}, "
                   f"seed excluded)")
    for t in _rows(me, "tasks"):
        if isinstance(t, dict) and not t.get("done") \
                and t.get("waiting_on") \
                and t.get("deadline_at") \
                and t["deadline_at"] <= int(time.time()) + 86400:
            out.append(f"task waiting on {t['waiting_on']}: "
                       f"{str(t.get('text', ''))[:60]} "
                       f"deadline "
                       f"{t.get('deadline_label', '')} — "
                       f"follow up")
    if mm.get("total_receivable") \
            and mm.get("after_bills") is not None \
            and mm["after_bills"] < 0:
        out.append(f"receivable could cover shortfall: owed to "
                   f"you {mm['total_receivable']:,} vs after "
                   f"bills {mm['after_bills']:,} (collect named, "
                   f"not counted as cash)")
    return out[:10]
def _bill_in_days(me, b):
    loc, _tz = _local_now(me)
    import calendar as _cal
    dd = b.get("due_day") or 0
    if not dd: return None
    cands = []
    for _off in (-1, 0, 1, 2):
        _y = loc.year + (loc.month - 1 + _off) // 12
        _m = (loc.month - 1 + _off) % 12 + 1
        if dd <= _cal.monthrange(_y, _m)[1]:
            cands.append((datetime.date(_y, _m, dd)
                          - loc.date()).days)
    future = [c for c in cands if c >= 0]
    past = [c for c in cands if c < 0]
    if future and min(future) <= 3: return min(future)
    if past and max(past) >= -3: return max(past)
    return min(future) if future else max(past)
def _bills_due_soon(me, within=3):
    loc, _tz = _local_now(me); out = []
    import calendar as _cal
    for b in _rows(me, "money"):
        if b.get("kind") not in ("bill", "subscription") \
                or b.get("paid") or b.get("paused"): continue
        dd = b.get("due_day") or 0
        if not dd: continue
        in_days = _bill_in_days(me, b)
        if in_days is not None and -within <= in_days <= within:
            out.append({"label": _safe_text(b["label"]),
                        "amount": b["amount"], "due_day": dd,
                        "in_days": in_days,
                        "overdue": in_days < 0})
    return sorted(out, key=lambda x: x["in_days"])[:5]
def _next_moves(me):
    """Cross-door ranked next moves with reasons; deterministic."""
    out = []; due, upcoming = _due_reminders(me)
    for r in due[:3]:
        out.append({"move": f"reminder due: {r['text']}",
                    "why": "due and not yet surfaced by a wake"})
    for b in _bills_due_soon(me)[:2]:
        out.append({"move": f"bill {b['label']} {b['amount']:,} "
                            f"due in {b['in_days']}d",
                    "why": "money door due_day within 3 days"})
    for _bd in _money_math(me).get("budgets") or []:
        if _bd.get("over"):
            out.append({"move": f"budget {_bd['label']} over cap",
                        "why": f"spent {_bd['spent_30d']:,} of "
                               f"{_bd['cap']:,} in last 30d"})
            break
        if _bd.get("status") == "warning":
            out.append({"move": f"budget {_bd['label']} warning "
                                f"{_bd.get('pct_used')}% of cap",
                        "why": f"spent {_bd['spent_30d']:,} of "
                               f"{_bd['cap']:,} in last 30d"})
            break
    _cap2 = me.get("capacity_minutes") or 0
    _open_txt2 = {str(t.get("text", "")).lower()
                  for t in _rows(me, "tasks")
                  if isinstance(t, dict) and not t.get("done")}
    _est2 = sum(t.get("estimate_minutes") or 0
                for t in _rows(me, "tasks")
                if isinstance(t, dict) and not t.get("done")
                and (t.get("depends_on") or "").lower()
                not in _open_txt2
                and (t.get("deferred_until") or 0)
                <= int(time.time()))
    if _cap2 and _est2 > _cap2:
        out.append({"move": "plan over capacity — defer or "
                            "shrink a task",
                    "why": f"open estimates {_est2} minutes vs "
                           f"capacity {_cap2} minutes"})
    _mm8 = _money_math(me)
    if _mm8.get("total_debt"):
        _top = next((e for e in _mm8["debts"] if e["owed"]), None)
        if _top:
            out.append({"move": f"repay debt {_top['label']}: "
                                f"{_top['owed']:,} owed",
                        "why": f"total debt "
                               f"{_mm8['total_debt']:,}; net "
                               f"position "
                               f"{_mm8.get('net_position')} "
                               f"(seed excluded)"})
    if _mm8.get("total_receivable"):
        _topr = next((e for e in _mm8["receivables"]
                      if e["owed_to_you"]), None)
        if _topr:
            out.append({"move": f"collect from {_topr['label']}: "
                                f"{_topr['owed_to_you']:,} owed "
                                f"to you",
                        "why": f"total receivable "
                               f"{_mm8['total_receivable']:,}; "
                               f"not cash until collected "
                               f"(seed excluded)"})
    _open_t = {str(t.get("text", "")).lower(): t
               for t in _rows(me, "tasks")
               if isinstance(t, dict) and not t.get("done")}
    for t in _rows(me, "tasks"):
        if isinstance(t, dict) and not t.get("done") \
                and (t.get("depends_on") or "").lower() in _open_t:
            out.append({"move": f"unblock task "
                                f"{str(t.get('text', ''))[:60]}: "
                                f"do {t['depends_on']} first",
                        "why": "task dependency — blocked task "
                               "skipped until blocker done"})
            break
    _crit = _research_critical(_rows(me, "research"))
    if _crit.get("cycle"):
        out.append({"move": "research dependency cycle: "
                            + " -> ".join(_crit["cycle"])[:80]
                            + " — clear one dependency",
                    "why": "planted cycle named; no unblock "
                           "target inside a cycle, still "
                           "unavailable, never faked"})
    elif _crit["depth"]:
        out.append({"move": f"research unblock first: "
                            f"{_crit['unblock_first'][:60]}",
                    "why": f"critical path depth "
                           f"{_crit['depth']}: "
                           f"{' -> '.join(_crit['path'])[:120]}; "
                           f"still unavailable, never faked"})
    _dl_tasks = sorted(
        [t for t in _rows(me, "tasks")
         if isinstance(t, dict) and not t.get("done")
         and t.get("deadline_at")
         and t["deadline_at"] <= int(time.time()) + 86400
         and ((t.get("deferred_until") or 0) <= int(time.time())
              or t["deadline_at"] < int(time.time()))],
        key=lambda t: t["deadline_at"])
    if _dl_tasks:
        _dl_move = {"move": f"task deadline: "
                            f"{str(_dl_tasks[0].get('text', ''))[:80]}",
                    "why": "deadline "
                           + ("passed" if _dl_tasks[0]["deadline_at"]
                              < int(time.time()) else "within 24h")
                           + f" ({_dl_tasks[0].get('deadline_label', '')})"}
        if _dl_tasks[0]["deadline_at"] < int(time.time()):
            out.insert(0, _dl_move)
        else:
            out.append(_dl_move)
    _ex10 = [e for e in _mm8.get("expected_income") or []
             if e.get("overdue") or (e.get("due_at")
                 and e["due_at"] <= int(time.time()) + 3 * 86400)]
    if _ex10:
        out.append({"move": f"expected income "
                            f"{_ex10[0]['label']}: "
                            f"{_ex10[0]['amount']:,} "
                            + ("overdue" if _ex10[0]["overdue"]
                               else "due soon"),
                    "why": "not cash until received; say "
                           "'received expected "
                           f"{_ex10[0]['label']}' when it lands"})
    _wish11 = next((w for w in _mm8.get("wishlist") or []
                    if w.get("afford_now")), None)
    if _wish11:
        out.append({"move": f"wishlist affordable: "
                            f"{_wish11['label']} "
                            f"{_wish11['amount']:,}",
                    "why": "after bills minus price stays at "
                           "or above floor; not bought until "
                           "you say bought wishlist"})
    _loc11 = {}
    for t in _rows(me, "tasks"):
        if isinstance(t, dict) and not t.get("done") \
                and t.get("location") \
                and (t.get("depends_on") or "").lower() \
                not in _open_t \
                and (t.get("deferred_until") or 0) \
                <= int(time.time()):
            _loc11.setdefault(t["location"], []).append(
                str(t.get("text", "")))
    _batch11 = next(((k, v) for k, v in sorted(_loc11.items())
                     if len(v) >= 2), None)
    if _batch11:
        out.append({"move": f"batch {_batch11[0]} tasks: "
                            + ", ".join(_batch11[1][:3]),
                    "why": "same location and ready — one "
                           "trip/session"})
    _inst12 = next((x for x in _mm8.get("installments") or []
                    if x.get("remaining")), None)
    if _inst12:
        out.append({"move": f"pay installment "
                            f"{_inst12['label']}: "
                            f"{min(_inst12['monthly'], _inst12['remaining']):,} "
                            f"of {_inst12['remaining']:,} left",
                    "why": f"{_inst12['payments_left']} "
                           f"payment(s) left over "
                           f"{_inst12['months']} months; "
                           f"not spent until you say paid "
                           f"installment"})
    _wait12 = next((t for t in _rows(me, "tasks")
                    if isinstance(t, dict)
                    and not t.get("done")
                    and t.get("waiting_on")), None)
    if _wait12:
        out.append({"move": f"follow up "
                            f"{_wait12['waiting_on']}: "
                            f"{str(_wait12.get('text', ''))[:60]}",
                    "why": "task waiting on them — nudge "
                           "or clear waiting"})
    _ref13=next((x for x in _mm8.get("refunds") or [] if x["remaining"]>0),None)
    if _ref13:
        out.append({"move":f"chase refund {_ref13['label']}: {_ref13['remaining']:,} left","why":"refund not cash until received; say 'received refund "+_ref13['label']+"'"})
    _small13=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("size")=="small" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _small13:
        out.append({"move":f"small task first: {str(_small13.get('text',''))[:60]}","why":"sized small and ready — quick win"})
    _cb14=next((x for x in _mm8.get("cashbacks") or [] if x["remaining"]>0),None)
    if _cb14:
        out.append({"move":f"chase cashback {_cb14['label']}: {_cb14['remaining']:,} left","why":"cashback not cash until received; say 'received cashback "+_cb14['label']+"'"})
    _high14=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("impact")=="high" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _high14:
        out.append({"move":f"high impact first: {str(_high14.get('text',''))[:60]}","why":"impact high and ready"})
    _rb15=next((x for x in _mm8.get("reimbursements") or [] if x["remaining"]>0),None)
    if _rb15:
        out.append({"move":f"chase reimbursement {_rb15['label']}: {_rb15['remaining']:,} left","why":"reimbursement not cash until received; say 'received reimbursement "+_rb15['label']+"'"})
    _easy15=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("difficulty")=="easy" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _easy15:
        out.append({"move":f"easy difficulty first: {str(_easy15.get('text',''))[:60]}","why":"difficulty easy and ready"})
    _rb16=next((x for x in _mm8.get("deposits") or [] if x["remaining"]>0),None)
    if _rb16:
        out.append({"move":f"chase deposit {_rb16['label']}: {_rb16['remaining']:,} left","why":"deposit not cash until received; say 'received deposit "+_rb16['label']+"'"})
    _home16=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("context")=="home" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _home16:
        out.append({"move":f"home context first: {str(_home16.get('text',''))[:60]}","why":"context home and ready"})
    _rb17=next((x for x in _mm8.get("advances") or [] if x["remaining"]>0),None)
    if _rb17:
        out.append({"move":f"chase advance {_rb17['label']}: {_rb17['remaining']:,} left","why":"advance not cash until received; say 'received advance "+_rb17['label']+"'"})
    _high17=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("urgency")=="high" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _high17:
        out.append({"move":f"high urgency first: {str(_high17.get('text',''))[:60]}","why":"urgency high and ready"})
    _rb17=next((x for x in _mm8.get("grants") or [] if x["remaining"]>0),None)
    if _rb17:
        out.append({"move":f"chase grant {_rb17['label']}: {_rb17['remaining']:,} left","why":"grant not cash until received; say 'received grant "+_rb17['label']+"'"})
    _high17=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("window")=="morning" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _high17:
        out.append({"move":f"morning window first: {str(_high17.get('text',''))[:60]}","why":"window morning and ready"})
    _rb18=next((x for x in _mm8.get("stipends") or [] if x["remaining"]>0),None)
    if _rb18:
        out.append({"move":f"chase stipend {_rb18['label']}: {_rb18['remaining']:,} left","why":"stipend not cash until received; say 'received stipend "+_rb18['label']+"'"})
    _high18=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("mode")=="solo" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _high18:
        out.append({"move":f"solo mode first: {str(_high18.get('text',''))[:60]}","why":"mode solo and ready"})
    _rb19=next((x for x in _mm8.get("dividends") or [] if x["remaining"]>0),None)
    if _rb19:
        out.append({"move":f"chase dividend {_rb19['label']}: {_rb19['remaining']:,} left","why":"dividend not cash until received; say 'received dividend "+_rb19['label']+"'"})
    _high19=next((t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("setting")=="indoor" and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}),None)
    if _high19:
        out.append({"move":f"indoor setting first: {str(_high19.get('text',''))[:60]}","why":"setting indoor and ready"})
    adj = _health_adjustment(me)
    if adj["lighten_today"]:
        _low10 = next((t for t in _rows(me, "tasks")
                       if isinstance(t, dict)
                       and not t.get("done")
                       and t.get("energy_level") == "low"
                       and (t.get("depends_on") or "").lower()
                       not in _open_t
                       and (t.get("deferred_until") or 0)
                       <= int(time.time())), None)
        out.append({"move": "lighten today (move workout later)",
                    "why": adj["note"]})
        if _low10:
            out.append({"move": f"low-energy task first: "
                                f"{str(_low10.get('text',''))[:60]}",
                        "why": "tagged low energy and ready "
                               "while health says lighten"})
    mm = _money_math(me)
    _pend_q = {r.get("query", "").lower()
               for r in _rows(me, "research")
               if r.get("status") != "sourced"}
    _pend0 = sorted([r for r in _rows(me, "research")
              if r.get("status") != "sourced"
              and (r.get("depends_on") or "").lower()
                  not in _pend_q
              and not (r.get("snoozes") and r.get("due_at")
                       and r["due_at"] > int(time.time()))
              and (r.get("priority") == "urgent"
                   or (r.get("due_at")
                       and r["due_at"] <= int(time.time()) + 86400))],
              key=lambda r: (r.get("due_at") or 4102444800))
    if _pend0:
        out.append({"move": f"research pending (urgent/due): "
                            f"{_pend0[0]['query'][:80]}",
                    "why": "research_unavailable_no_source_door — "
                           "queued with brief, never faked"})
    if mm.get("goal") and mm["goal"].get("remaining"):
        out.append({"move": f"save toward {mm['goal']['label']}: "
                            f"{mm['goal']['remaining']:,} to go",
                    "why": "goal minus after-bills current; seed excluded"})
    for t in _rows(me, "tasks"):
        if isinstance(t, dict) and not t.get("done") and \
                t.get("deferred_until") and \
                t["deferred_until"] <= int(time.time()):
            out.append({"move": f"deferred task back: "
                                f"{t.get('text','')}",
                        "why": "defer window ended; back in plan"})
            break
    pend = [r for r in _rows(me, "research")
            if r.get("status") != "sourced"
            and (r.get("depends_on") or "").lower()
                not in _pend_q
            and not (r.get("snoozes") and r.get("due_at")
                     and r["due_at"] > int(time.time()))
            and r.get("priority") != "urgent"]
    if pend:
        urg = [r for r in pend if r.get("priority") == "urgent"]
        pick = (urg or pend)[-1]
        out.append({"move": f"research pending: {pick['query'][:80]}",
                    "why": "research_unavailable_no_source_door — "
                           "queued with brief, never faked"})
    for r in upcoming[:2]:
        out.append({"move": f"upcoming: {r['text']} "
                            f"({r['due_label']})",
                    "why": "held reminder, fires on wake surfacing"})
    if _rows(me, "coding"):
        out.append({"move": "coding artifact ready: "
                            + _rows(me, "coding")[-1]["task"][:60],
                    "why": "plan/skeleton/checklist stored; not "
                           "executed — run/deploy not granted"})
    if _rows(me, "design"):
        out.append({"move": "design spec ready: "
                            + _rows(me, "design")[-1]["brief"][:60],
                    "why": "spec/palette/CSS stored; no image "
                           "generated"})
    return out[:6]
def _research_age_days(r):
    try:
        ts = datetime.datetime.strptime(
            r.get("t", ""), "%Y-%m-%d %H:%M UTC").replace(
                tzinfo=datetime.timezone.utc).timestamp()
        return max(0, int((time.time() - ts) // 86400))
    except Exception:
        return 0
def _research_depth(res, row):
    pend = {r.get("query", "").lower(): r for r in res
            if r.get("status") != "sourced"}
    depth, seen, cur = 0, set(), row
    while True:
        dep = (cur.get("depends_on") or "").lower()
        if not dep or dep not in pend or dep in seen:
            return depth
        seen.add(dep); depth += 1; cur = pend[dep]
        if depth > 50: return depth
def _research_critical(res):
    pend = [r for r in res if r.get("status") != "sourced"]
    best, cycle = [], []
    for r in pend:
        path, seen, cur = [r.get("query", "")], {
            r.get("query", "").lower()}, r
        while True:
            dep = (cur.get("depends_on") or "")
            nxt = next((x for x in pend
                        if x.get("query", "").lower()
                        == dep.lower()), None)
            if not nxt: break
            if dep.lower() in seen:
                cycle = path[path.index(next(
                    x for x in path
                    if x.lower() == dep.lower())):]
                break
            seen.add(dep.lower())
            path.append(nxt.get("query", "")); cur = nxt
            if len(path) > 51: break
        if len(path) > len(best): best = path
    chain = list(reversed(best))
    return {"path": chain, "depth": max(0, len(chain) - 1),
            "cycle": cycle,
            "unblock_first": ("" if cycle else
                              chain[0] if chain else "")}
def _doors_surface(me):
    mm = _money_math(me); adj = _health_adjustment(me)
    due, upcoming = _due_reminders(me)
    res = _rows(me, "research")
    return {"version": DOORS_VERSION,
            "research": {"available": False,
                         "status": "research_unavailable_no_source_door",
                         "logged": len(res),
                         "sourced": sum(1 for r in res
                                        if r.get("status") == "sourced"),
                         "pending_total": sum(
                             1 for r in res
                             if r.get("status") != "sourced"),
                         "ready_total": sum(
                             1 for r in res
                             if r.get("status") != "sourced"
                             and (r.get("depends_on") or "").lower()
                             not in {y.get("query", "").lower()
                                     for y in res
                                     if y.get("status")
                                     != "sourced"}
                             and not (r.get("snoozes")
                                      and r.get("due_at")
                                      and r["due_at"]
                                      > int(time.time()))),
                         "pending_queue": [{"query": _safe_text(r["query"]),
                                     "priority": r.get("priority",
                                                       "normal"),
                                     "brief": r.get("brief") or [],
                                     "due_label": r.get("due_label", ""),
                                     "due_at": r.get("due_at") or 0,
                                     "overdue": bool(
                                         r.get("due_at") and r["due_at"]
                                         < int(time.time())),
                                     "snoozes": r.get("snoozes") or 0,
                                     "effort_minutes":
                                         r.get("effort_minutes") or 0,
                                     "min_sources":
                                         r.get("min_sources") or 0,
                                     "tags": r.get("tags") or [],
                                     "format": r.get("format") or "", "audience": r.get("audience") or "", "language": r.get("language") or "", "depth": r.get("depth") or "", "tone": r.get("tone") or "", "scope": r.get("scope") or "", "method": r.get("method") or "", "cadence": r.get("cadence") or "", "horizon": r.get("horizon") or "",
                                     "depends_on":
                                         r.get("depends_on") or "",
                                     "blocked_depth":
                                         _research_depth(res, r),
                                     "blocked_by_dependency": bool(
                                         (r.get("depends_on") or "")
                                         .lower() in {
                                             x.get("query", "").lower()
                                             for x in res
                                             if x.get("status")
                                             != "sourced"}),
                                     "stale": _research_age_days(r) >= 7,
                                     "age_days": _research_age_days(r)}
                                    for r in sorted(
                                        [x for x in res if x.get(
                                            "status") != "sourced"],
                                        key=lambda x: (
                                            x.get("priority") != "urgent",
                                            x.get("due_at")
                                            or 4102444800))][:5],
                         "ready_queue": [
                             {"query": _safe_text(r["query"]),
                              "priority": r.get("priority",
                                                "normal"),
                              "effort_minutes":
                                  r.get("effort_minutes") or 0,
                              "min_sources":
                                  r.get("min_sources") or 0,
                              "tags": r.get("tags") or [],
                              "format": r.get("format") or "", "audience": r.get("audience") or "", "language": r.get("language") or "", "depth": r.get("depth") or "", "tone": r.get("tone") or "", "scope": r.get("scope") or "", "method": r.get("method") or "", "cadence": r.get("cadence") or "", "horizon": r.get("horizon") or "",
                              "due_label": r.get("due_label", "")}
                             for r in sorted(
                                 [x for x in res
                                  if x.get("status") != "sourced"
                                  and (x.get("depends_on") or "")
                                      .lower() not in {
                                          y.get("query", "").lower()
                                          for y in res
                                          if y.get("status")
                                          != "sourced"}
                                  and not (x.get("snoozes")
                                           and x.get("due_at")
                                           and x["due_at"]
                                           > int(time.time()))],
                                 key=lambda x: (
                                     x.get("priority") != "urgent",
                                     x.get("due_at")
                                     or 4102444800,
                                     x.get("effort_minutes")
                                     or 10**9))][:5],
                         "queue_effort_minutes": sum(
                             r.get("effort_minutes") or 0
                             for r in res
                             if r.get("status") != "sourced"),
                         "active_effort_minutes": sum(
                             r.get("effort_minutes") or 0
                             for r in res
                             if r.get("status") != "sourced"
                             and not (r.get("snoozes")
                                      and r.get("due_at")
                                      and r["due_at"]
                                      > int(time.time()))
                             and (r.get("depends_on") or "")
                                 .lower() not in {
                                     x.get("query", "").lower()
                                     for x in res
                                     if x.get("status")
                                     != "sourced"}),
                         "snoozed_effort_minutes": sum(
                             r.get("effort_minutes") or 0
                             for r in res
                             if r.get("status") != "sourced"
                             and r.get("snoozes")
                             and r.get("due_at")
                             and r["due_at"] > int(time.time())),
                         "blocked_effort_minutes": sum(
                             r.get("effort_minutes") or 0
                             for r in res
                             if r.get("status") != "sourced"
                             and not (r.get("snoozes")
                                      and r.get("due_at")
                                      and r["due_at"]
                                      > int(time.time()))
                             and (r.get("depends_on") or "")
                                 .lower() in {
                                     x.get("query", "").lower()
                                     for x in res
                                     if x.get("status")
                                     != "sourced"}),
                         "research_tags": {
                             t: sum(1 for r in res
                                    if r.get("status")
                                    != "sourced"
                                    and t in (r.get("tags")
                                              or []))
                             for t in sorted({
                                 t for r in res
                                 if r.get("status") != "sourced"
                                 for t in (r.get("tags")
                                           or [])})},
                         "research_formats": {
                             f: sum(1 for r in res
                                    if r.get("format") == f)
                             for f in sorted({
                                 r.get("format") for r in res
                                 if r.get("format")})},
                         "research_audiences": {a:sum(1 for r in res if r.get("audience")==a) for a in sorted({r.get("audience") for r in res if r.get("audience")})},
                         "research_languages": {a:sum(1 for r in res if r.get("language")==a) for a in sorted({r.get("language") for r in res if r.get("language")})},
                         "research_depths": {a:sum(1 for r in res if r.get("depth")==a) for a in sorted({r.get("depth") for r in res if r.get("depth")})},
                         "research_tones": {a:sum(1 for r in res if r.get("tone")==a) for a in sorted({r.get("tone") for r in res if r.get("tone")})},
                         "research_scopes": {a:sum(1 for r in res if r.get("scope")==a) for a in sorted({r.get("scope") for r in res if r.get("scope")})},
                         "research_methods": {a:sum(1 for r in res if r.get("method")==a) for a in sorted({r.get("method") for r in res if r.get("method")})},
                         "research_cadences": {a:sum(1 for r in res if r.get("cadence")==a) for a in sorted({r.get("cadence") for r in res if r.get("cadence")})},
                         "research_horizons": {a:sum(1 for r in res if r.get("horizon")==a) for a in sorted({r.get("horizon") for r in res if r.get("horizon")})},
                         "min_sources_total": sum(
                             r.get("min_sources") or 0
                             for r in res
                             if r.get("status") != "sourced"),
                         "critical_path":
                             _research_critical(res)["path"],
                         "critical_path_depth":
                             _research_critical(res)["depth"],
                         "unblock_first":
                             _research_critical(res)["unblock_first"],
                         "dependency_cycle":
                             _research_critical(res)["cycle"],
                         "latest": [{"query": _safe_text(r["query"]),
                                     "status": r["status"],
                                     "sources": len(r.get("sources") or [])}
                                    for r in res[-3:]],
                         "honest": "no source/fetch door granted yet; "
                                   "research refuses by name, never "
                                   "brain-only dressed as researched; "
                                   "sourced shape = url+title+"
                                   "fetched_at+quote_hash receipt"},
            "money": {"entries": len(_rows(me, "money")),
                      "current": mm["current"], "base": mm["base"],
                      "income": mm["income"], "expense": mm["expense"],
                      "upcoming_income": mm.get("upcoming_income", 0),
                      "bills_due_total": mm["bill_total"],
                      "bills": [{"label": _safe_text(b["label"]),
                                 "amount": b["amount"],
                                 "due_day": b.get("due_day") or 0,
                                 "due_label": b.get("due_label", "")}
                                for b in mm["bills"][-5:]],
                      "floor": mm["floor"], "goal": mm.get("goal"),
                      "after_bills": mm.get("after_bills"),
                      "headroom_above_floor":
                          mm.get("headroom_above_floor"),
                      "spent_by_label": mm.get("spent_by_label"),
                      "goals": mm.get("goals"),
                      "allocations": mm.get("allocations"),
                      "allocated_total": mm.get("allocated_total"),
                      "unallocated_after_bills":
                          mm.get("unallocated_after_bills"),
                      "over_allocated": mm.get("over_allocated"),
                      "orphan_allocations":
                          mm.get("orphan_allocations"),
                      "projection_30d": mm.get("projection_30d"),
                      "spent_30d": mm.get("spent_30d"),
                      "runway_months": mm.get("runway_months"),
                      "runway_note": mm.get("runway_note"),
                      "projection_note": mm.get("projection_note"),
                      "bills_due_soon": _bills_due_soon(me),
                      "subscriptions": mm.get("subscriptions"),
                      "subscriptions_monthly_total":
                          mm.get("subscriptions_monthly_total"),
                      "paused_subscriptions":
                          mm.get("paused_subscriptions"),
                      "budgets": mm.get("budgets"),
                      "debts": mm.get("debts"),
                      "total_debt": mm.get("total_debt"),
                      "debt_overpaid": mm.get("debt_overpaid"),
                      "receivables": mm.get("receivables"),
                      "total_receivable":
                          mm.get("total_receivable"),
                      "receivable_overpaid":
                          mm.get("receivable_overpaid"),
                      "net_position": mm.get("net_position"),
                      "expected_income":
                          mm.get("expected_income"),
                      "expected_income_total":
                          mm.get("expected_income_total"),
                      "expected_income_overdue":
                          mm.get("expected_income_overdue"),
                      "expected_income_due_30d":
                          mm.get("expected_income_due_30d"),
                      "wishlist": mm.get("wishlist"),
                      "wishlist_total":
                          mm.get("wishlist_total"),
                      "wishlist_affordable":
                          mm.get("wishlist_affordable"),
                      "installments": mm.get("installments"),
                      "installment_monthly_total":
                          mm.get("installment_monthly_total"),
                      "installment_remaining_total":
                          mm.get("installment_remaining_total"),
                      "refunds": mm.get("refunds"),
                      "refund_remaining_total": mm.get("refund_remaining_total"),
                      "cashbacks": mm.get("cashbacks"),
                      "cashback_remaining_total": mm.get("cashback_remaining_total"),
                      "reimbursements": mm.get("reimbursements"),
                      "reimbursement_remaining_total": mm.get("reimbursement_remaining_total"),
                      "deposits": mm.get("deposits"),
                      "deposit_remaining_total": mm.get("deposit_remaining_total"),
                      "advances": mm.get("advances"),
                      "advance_remaining_total": mm.get("advance_remaining_total"),
                      "grants": mm.get("grants"),
                      "grant_remaining_total": mm.get("grant_remaining_total"),
                      "stipends": mm.get("stipends"),
                      "stipend_remaining_total": mm.get("stipend_remaining_total"),
                      "dividends": mm.get("dividends"),
                      "dividend_remaining_total": mm.get("dividend_remaining_total"),
                      "future_expense_excluded":
                          mm.get("future_expense_excluded"),
                      "future_expense_count":
                          mm.get("future_expense_count"),
                      "seed_excluded": True,
                      "honest": "local deterministic ledger; 2500 "
                                "play-seed credits excluded from "
                                "real-money math, named; no bank "
                                "connector claimed; brain never "
                                "does the arithmetic"},
            "health": {"entries": len(_rows(me, "health")),
                       **adj, "tracking_not_diagnosis": True,
                       "latest": [{"kind": r["kind"],
                                   "text": _safe_text(r["text"]),
                                   "value": r.get("value") or 0,
                                   "unit": r.get("unit", "")}
                                  for r in _rows(me, "health")[-3:]],
                       "honest": "wellness tracking + day planning "
                                 "only; I track, I don't diagnose"},
            "life": {"task_estimates": [
                         {"text": _safe_text(str(t.get("text", ""))),
                          "estimate_minutes":
                              t.get("estimate_minutes") or 0,
                          "deferred": (t.get("deferred_until")
                                       or 0) > int(time.time())}
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict) and not t.get("done")
                         and (t.get("estimate_minutes") or 0) > 0],
                     "open_estimate_minutes": sum(
                         t.get("estimate_minutes") or 0
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict)
                         and not t.get("done")
                         and (t.get("deferred_until") or 0)
                         <= int(time.time())),
                     "ready_estimate_minutes": sum(
                         t.get("estimate_minutes") or 0
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict)
                         and not t.get("done")
                         and (t.get("depends_on") or "").lower()
                         not in {str(x.get("text", "")).lower()
                                 for x in _rows(me, "tasks")
                                 if isinstance(x, dict)
                                 and not x.get("done")}
                         and (t.get("deferred_until") or 0)
                         <= int(time.time())),
                     "capacity_minutes":
                         me.get("capacity_minutes") or 0,
                     "capacity_remaining_minutes": (
                         (me.get("capacity_minutes") or 0) - sum(
                             t.get("estimate_minutes") or 0
                             for t in _rows(me, "tasks")
                             if isinstance(t, dict)
                             and not t.get("done")
                             and (t.get("depends_on") or "")
                             .lower() not in {
                                 str(x.get("text", "")).lower()
                                 for x in _rows(me, "tasks")
                                 if isinstance(x, dict)
                                 and not x.get("done")}
                             and (t.get("deferred_until") or 0)
                             <= int(time.time()))
                         if me.get("capacity_minutes") else None),
                     "over_capacity": bool(
                         me.get("capacity_minutes") and sum(
                             t.get("estimate_minutes") or 0
                             for t in _rows(me, "tasks")
                             if isinstance(t, dict)
                             and not t.get("done")
                             and (t.get("depends_on") or "")
                             .lower() not in {
                                 str(x.get("text", "")).lower()
                                 for x in _rows(me, "tasks")
                                 if isinstance(x, dict)
                                 and not x.get("done")}
                             and (t.get("deferred_until") or 0)
                             <= int(time.time()))
                         > me["capacity_minutes"]),
                     "task_actuals": [
                         {"text": _safe_text(str(t.get("text", ""))),
                          "actual_minutes":
                              t.get("actual_minutes") or 0,
                          "estimate_minutes":
                              t.get("estimate_minutes") or 0,
                          "variance_minutes": (
                              (t.get("actual_minutes") or 0)
                              - (t.get("estimate_minutes") or 0)
                              if t.get("estimate_minutes") else None)}
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict)
                         and (t.get("actual_minutes") or 0) > 0],
                     "task_deadlines": [
                         {"text": _safe_text(str(t.get("text", ""))),
                          "deadline_at": t.get("deadline_at") or 0,
                          "deadline_label":
                              t.get("deadline_label", ""),
                          "overdue": bool(
                              t.get("deadline_at")
                              and t["deadline_at"]
                              < int(time.time()))}
                         for t in sorted(
                             [x for x in _rows(me, "tasks")
                              if isinstance(x, dict)
                              and not x.get("done")
                              and x.get("deadline_at")],
                             key=lambda x: x["deadline_at"])],
                     "blocked_tasks": [
                         {"text": _safe_text(str(t.get("text", ""))),
                          "depends_on": t.get("depends_on") or "",
                          "blocked": (t.get("depends_on") or "")
                              .lower() in {
                                  str(x.get("text", "")).lower()
                                  for x in _rows(me, "tasks")
                                  if isinstance(x, dict)
                                  and not x.get("done")}}
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict) and not t.get("done")
                         and t.get("depends_on")],
                     "task_energy": [
                         {"text": _safe_text(str(t.get("text", ""))),
                          "energy_level": t.get("energy_level"),
                          "blocked": (t.get("depends_on") or "")
                              .lower() in {
                                  str(x.get("text", "")).lower()
                                  for x in _rows(me, "tasks")
                                  if isinstance(x, dict)
                                  and not x.get("done")}}
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict)
                         and not t.get("done")
                         and t.get("energy_level")],
                     "task_locations": [
                         {"text": _safe_text(str(t.get("text", ""))),
                          "location": t.get("location"),
                          "blocked": (t.get("depends_on") or "")
                              .lower() in {
                                  str(x.get("text", "")).lower()
                                  for x in _rows(me, "tasks")
                                  if isinstance(x, dict)
                                  and not x.get("done")}}
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict)
                         and not t.get("done")
                         and t.get("location")],
                     "location_counts": {
                         loc: sum(
                             1 for t in _rows(me, "tasks")
                             if isinstance(t, dict)
                             and not t.get("done")
                             and t.get("location") == loc
                             and (t.get("depends_on") or "")
                             .lower() not in {
                                 str(x.get("text", ""))
                                 .lower()
                                 for x in _rows(me, "tasks")
                                 if isinstance(x, dict)
                                 and not x.get("done")}
                             and (t.get("deferred_until")
                                  or 0) <= int(time.time()))
                         for loc in sorted({
                             t.get("location")
                             for t in _rows(me, "tasks")
                             if isinstance(t, dict)
                             and not t.get("done")
                             and t.get("location")})},
                     "waiting_tasks": [
                         {"text": _safe_text(str(t.get("text", ""))),
                          "waiting_on": t.get("waiting_on"),
                          "deadline_label":
                              t.get("deadline_label", "")}
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict)
                         and not t.get("done")
                         and t.get("waiting_on")],
                     "waiting_counts": {
                         who: sum(1 for t in _rows(me, "tasks")
                                  if isinstance(t, dict)
                                  and not t.get("done")
                                  and t.get("waiting_on") == who)
                         for who in sorted({
                             t.get("waiting_on")
                             for t in _rows(me, "tasks")
                             if isinstance(t, dict)
                             and not t.get("done")
                             and t.get("waiting_on")})},
                     "task_sizes":[{"text":_safe_text(str(t.get("text",""))),"size":t.get("size")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("size")],
                     "size_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("size")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("size") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("size")})},
                     "task_impacts":[{"text":_safe_text(str(t.get("text",""))),"impact":t.get("impact")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("impact")],
                     "impact_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("impact")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("impact") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("impact")})},
                     "task_difficulties":[{"text":_safe_text(str(t.get("text",""))),"difficulty":t.get("difficulty")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("difficulty")],
                     "difficulty_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("difficulty")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("difficulty") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("difficulty")})},
                     "task_difficulties":[{"text":_safe_text(str(t.get("text",""))),"context":t.get("context")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("context")],
                     "context_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("context")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("context") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("context")}) if sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("context")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")})},
                     "task_urgencies":[{"text":_safe_text(str(t.get("text",""))),"urgency":t.get("urgency")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("urgency")],
                     "urgency_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("urgency")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("urgency") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("urgency")}) if sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("urgency")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")})},
                     "task_windows":[{"text":_safe_text(str(t.get("text",""))),"window":t.get("window")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("window")],
                     "window_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("window")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("window") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("window")}) if sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("window")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")})},
                     "task_modes":[{"text":_safe_text(str(t.get("text",""))),"mode":t.get("mode")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("mode")],
                     "mode_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("mode")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("mode") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("mode")}) if sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("mode")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")})},
                     "task_settings":[{"text":_safe_text(str(t.get("text",""))),"setting":t.get("setting")} for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("setting")],
                     "setting_counts":{z:sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("setting")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")}) for z in sorted({t.get("setting") for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("setting")}) if sum(1 for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done") and t.get("setting")==z and not t.get("waiting_on") and (t.get("deferred_until") or 0)<=int(time.time()) and (t.get("depends_on") or "").lower() not in {str(x.get("text","")).lower() for x in _rows(me,"tasks") if isinstance(x,dict) and not x.get("done")})},
                     "deferred_tasks": [
                         {"text": _safe_text(str(t.get("text",""))),
                          "deferred_until": t.get("deferred_until") or 0,
                          "deferred_label":
                              t.get("deferred_label", "")}
                         for t in _rows(me, "tasks")
                         if isinstance(t, dict) and not t.get("done")
                         and (t.get("deferred_until") or 0)
                         > int(time.time())],
                     "next_moves": _next_moves(me),
                     "due_reminders": due, "upcoming_reminders": upcoming,
                     "conflicts": _life_conflicts(me),
                     "honest": "reminder fired only when a wake "
                               "surfaces it (surfaced_at); held is "
                               "not fired; automation cron is "
                               "operator-configured, manual named"},
            "coding": _coding_surface(me),
            "design": _design_surface(me),
            "coding_design": "coding artifact_ready_not_executed; "
                             "design spec_ready_no_image; brain "
                             "reply-only, execution/image named "
                             "not granted",
            "sanitize_note": me.get("doors_sanitize_note", ""),
            "blockers": ["research_source_door_not_granted"]}
def record_research_result(me, query, sources, conclusion):
    """Future source-door seam (connector grant = death hand).
    Validates source receipt shape before anything is remembered;
    conclusion stored with provenance=research, superseding prior
    research conclusion on same query. Returns row or None."""
    if _secret_shaped(query) or _secret_shaped(conclusion): return None
    clean = []
    for x in sources or []:
        if not isinstance(x, dict): return None
        url = x.get("url", "")
        if not isinstance(url, str) or not url.startswith("https://"):
            return None
        qh = x.get("quote_hash", "")
        if not re.fullmatch(r"[0-9a-f]{64}", str(qh)): return None
        if not x.get("fetched_at"): return None
        clean.append({"url": url[:500],
                      "title": str(x.get("title", ""))[:120],
                      "fetched_at": str(x["fetched_at"])[:40],
                      "quote_hash": qh})
    if not clean or not str(conclusion).strip(): return None
    _norm10 = lambda q: " ".join(str(q).lower().split())
    _canon10 = lambda u: u.split("#")[0].rstrip("/").lower()
    _pend10 = next((r for r in _rows(me, "research")
                    if r.get("status") != "sourced"
                    and _norm10(r.get("query", ""))
                    == _norm10(query)), None) or next(
                    (r for r in _rows(me, "research")
                     if _norm10(r.get("query", ""))
                     == _norm10(query)), None)
    if _pend10 and (_pend10.get("min_sources") or 0) > len(
            {_canon10(c["url"]) for c in clean}):
        return None  # brief min-sources not met; never dress thin
    row = {"id": _door_id("research", query), "query": query[:300],
           "status": "sourced", "sources": clean[:10],
           "tags": list((_pend10 or {}).get("tags") or []),
           "min_sources": (_pend10 or {}).get(
               "min_sources") or 0,
           "format": (_pend10 or {}).get("format") or "",
           "audience": (_pend10 or {}).get("audience") or "",
           "language": (_pend10 or {}).get("language") or "",
           "depth": (_pend10 or {}).get("depth") or "",
           "tone": (_pend10 or {}).get("tone") or "",
           "scope": (_pend10 or {}).get("scope") or "",
           "method": (_pend10 or {}).get("method") or "",
           "cadence": (_pend10 or {}).get("cadence") or "",
           "horizon": (_pend10 or {}).get("horizon") or "",
           "conclusion": str(conclusion)[:500], "t": _stamp()}
    me["research"] = ([r for r in _rows(me, "research")
                       if _norm10(r.get("query", ""))
                       != _norm10(query)] + [row])[-50:]
    fact = f"research: {query[:120]} — {str(conclusion)[:200]}"
    me["facts"] = ([f for f in _fact_list(me)
                    if not _fact_text(f).lower().startswith(
                        f"research: {query[:120].lower()}")]
                   + [{"text": fact, "t": _stamp(),
                       "source": "research"}])[-100:]
    _add_receipt(me, "research.sourced",
                 f"{query[:80]} sources={len(clean)}",
                 {"kind": "research", "text": row["id"]})
    return row

# ---- Coding + design doors (Merlin part) --------------------------
# Deterministic intake -> plan/spec artifact, receipted, undoable.
# Coding artifact is a plan + file tree + skeleton + test checklist:
# NOT executed, NOT tested, NOT pushed (coding_execution_not_granted
# named on any run/deploy ask). Design artifact is a spec + palette
# + CSS variables: NO image is generated (design_image_not_granted
# named on any image ask). Artifact text is regenerated from stored
# inputs and hash-checked on load; planted executed/image rows die.
_CODING_KINDS = ("cli", "api", "web", "script", "bugfix",
                 "feature", "refactor", "test")
_CODING_LANGS = ("python", "javascript", "typescript", "go",
                 "rust", "unspecified")
_DESIGN_SURFACES = ("landing", "dashboard", "mobile", "poster",
                    "brand", "logo", "page", "app")
def _door_slug(text):
    words = [w for w in re.findall(r"[a-z0-9]+", str(text).lower())
             if w not in ("a", "an", "the", "for", "to", "that",
                          "with", "and", "in", "on", "of", "build",
                          "make", "create", "write", "code", "task",
                          "design", "page", "app")][:4]
    return "_".join(words) or "devon_task"
def _honoured_rules(me, words):
    out = []
    for r in _rules_surface(me):
        t = r["text"]
        if any(re.search(r"\b" + w + r"\b", t.lower())
               for w in words):
            out.append("standing rule: " + t[:100])
    return out[:4]
def _coding_parse(me, task):
    low = task.lower()
    kind = ("bugfix" if re.search(r"\b(fix|bug|broken|crash)\b", low)
            else "refactor" if "refactor" in low
            else "test" if re.search(r"\b(tests?|coverage)\b", low)
                    and not re.search(r"\b(build|make|create)\b", low)
            else "api" if re.search(r"\b(api|endpoint|server)\b", low)
            else "cli" if re.search(r"\b(cli|command[- ]line|terminal)\b", low)
            else "web" if re.search(r"\b(web|website|frontend|ui)\b", low)
            else "script" if re.search(r"\b(script|automate|automation)\b", low)
            else "feature")
    lang = next((x for x in ("python", "javascript", "typescript",
                             "rust") if x in low), "")
    if not lang and re.search(r"\bgo(lang)?\b", low): lang = "go"
    if not lang and re.search(r"\bjs\b", low): lang = "javascript"
    if not lang and re.search(r"\bts\b", low): lang = "typescript"
    cons = []
    for pat, name in ((r"no (extra )?dependencies|stdlib only|no libraries",
                      "no extra dependencies"),
                     (r"tests? first|tdd", "tests first"),
                     (r"\b(minimal|small|simple|tiny)\b", "keep it minimal"),
                     (r"no database|without a database", "no database"),
                     (r"\boffline\b", "works offline"),
                     (r"fail (loud|closed)|named errors?",
                      "fail loud with named errors"),
                     (r"\bidempotent\b", "idempotent retries")):
        if re.search(pat, low): cons.append(name)
    cons += _honoured_rules(me, ("code", "coding", "test", "tests",
                                 "dependency", "dependencies"))
    return kind, lang or "unspecified", list(dict.fromkeys(cons))[:8]
def _coding_artifact(task, kind, language, constraints):
    slug = _door_slug(task)
    ext = {"python": "py", "javascript": "js", "typescript": "ts",
           "go": "go", "rust": "rs"}.get(language)
    if ext:
        files = [f"src/{slug}.{ext}",
                 f"tests/test_{slug}.{ext}" if language == "python"
                 else f"tests/{slug}.test.{ext}", "README.md"]
    else:
        files = ["PLAN.md", "src/README.md", "tests/CHECKLIST.md"]
    if kind == "api": files.append("docs/API.md")
    if kind == "cli": files.append("docs/USAGE.md")
    if kind == "web": files += ["index.html", "styles.css"]
    plan = ["1. Restate the task and acceptance criteria; name "
            "inputs, outputs and failure modes before code.",
            f"2. Scaffold {files[0]} with the smallest end-to-end "
            f"{kind} path; no speculative abstractions.",
            "3. Implement the core path behind one named entry "
            "point; validate inputs first, fail loud by name.",
            "4. Wire the entry point (CLI/API/UI as briefed) with "
            "honest errors — never a fake success.",
            "5. Run the test checklist below, then a manual smoke "
            "of the exact user phrase that asked for this."]
    if "tests first" in constraints:
        plan.insert(1, "1b. Tests first: write the failing "
                       "checklist tests before implementation.")
    tests = ["happy path: the briefed example produces the named output",
             "empty/missing input refused by name, nothing half-written",
             "invalid input fails loud; no silent fallback dressed as success",
             "repeat/retry does not double-apply side effects",
             "regression: existing behaviour named in the brief still passes"]
    tests += [f"constraint honoured: {c}" for c in constraints]
    stub = {"python": f'def {slug}(*args, **kwargs):\n    """TODO: implement — skeleton only, not executed."""\n    raise NotImplementedError("{slug} not implemented yet")',
            "javascript": f"export function {slug}() {{ throw new Error('{slug} not implemented yet'); }} // skeleton only",
            "typescript": f"export function {slug}(): never {{ throw new Error('{slug} not implemented yet'); }} // skeleton only",
            "go": f"package main // skeleton only, not executed\nfunc {slug}() error {{ return nil }} // TODO implement",
            "rust": f"fn {slug}() {{ unimplemented!() }} // skeleton only, not executed"}.get(
                language, "Skeleton only — language unspecified in brief; "
                          "name a language to get a code stub.")
    lines = [f"# Coding artifact — {task}", "",
             f"Kind: {kind} · language: {language} · status: "
             "artifact_ready_not_executed",
             "Honest: plan + skeleton only. Nothing was executed, "
             "tested, pushed or deployed by this door "
             "(coding_execution_not_granted for run/deploy asks).",
             "", "## Plan"] + plan + ["", "## Files"] + \
            [f"- {f}" for f in files] + ["", "## Skeleton",
             "```", stub, "```", "", "## Test checklist"] + \
            [f"- [ ] {t}" for t in tests]
    if constraints:
        lines += ["", "## Constraints honoured"] + \
                 [f"- {c}" for c in constraints]
    return "\n".join(lines), plan, files, tests
_DESIGN_COLORS = {"blue": "#2563EB", "green": "#16A34A",
                  "red": "#DC2626", "orange": "#EA580C",
                  "purple": "#7C3AED", "pink": "#DB2777",
                  "teal": "#0D9488", "gold": "#B45309",
                  "black": "#111827", "white": "#F9FAFB"}
def _design_parse(me, brief):
    low = brief.lower()
    surface = next((x for x in _DESIGN_SURFACES if x in low), "page")
    if "landing" in low: surface = "landing"
    elif "dashboard" in low: surface = "dashboard"
    elif re.search(r"\b(mobile|phone|ios|android)\b", low):
        surface = "mobile"
    rules = _honoured_rules(me, ("design", "dark", "light",
                                 "gradient", "gradients", "font",
                                 "colour", "color", "brand"))
    rule_low = " ".join(rules).lower()
    theme = ("dark" if "dark" in low else
             "light" if "light" in low else
             "dark" if "dark" in rule_low else
             "light" if "light" in rule_low else "unspecified")
    cons = []
    for pat, name in ((r"no gradients?|without gradients?",
                      "no gradients"),
                     (r"mobile[- ]first", "mobile first"),
                     (r"\b(accessible|accessibility|wcag)\b",
                      "WCAG AA contrast + focus states"),
                     (r"\b(minimal|clean|simple)\b", "minimal layout"),
                     (r"\bbold\b", "bold type scale"),
                     (r"\bserif\b", "serif display type"),
                     (r"sans[- ]serif", "sans-serif type"),
                     (r"\bmono(space)?\b", "monospace accents"),
                     (r"no stock (photos|images)", "no stock photos"),
                     (r"rounded", "rounded corners"),
                     (r"sharp corners", "sharp corners")):
        if re.search(pat, low): cons.append(name)
    if re.search(r"(never|no)( use)? gradients?", rule_low) and \
            "no gradients" not in cons:
        cons.append("no gradients")
    cons += rules
    return surface, theme, list(dict.fromkeys(cons))[:8]
def _contrast(a, b):
    def lum(hexv):
        rgb = [int(hexv[i:i+2], 16) / 255 for i in (1, 3, 5)]
        rgb = [c / 12.92 if c <= 0.03928 else
               ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return round((hi + 0.05) / (lo + 0.05), 2)
def _design_artifact(brief, surface, theme, constraints):
    low = brief.lower()
    accent = next((v for k, v in _DESIGN_COLORS.items()
                   if re.search(r"\b" + k + r"\b", low)), "#2563EB")
    if theme == "light":
        pal = {"bg": "#FFFFFF", "surface": "#F3F6F9",
               "text": "#101820", "muted": "#51606E",
               "accent": accent}
    else:  # dark or unspecified defaults dark, named in spec
        pal = {"bg": "#0B0F14", "surface": "#121A22",
               "text": "#F2F5F7", "muted": "#9FB0BE",
               "accent": accent}
    sections = {"landing": ["hero: one claim + one primary action",
                            "proof strip: real numbers only, named source",
                            "features: three cards, one idea each",
                            "pricing/CTA + footer with honest links"],
                "dashboard": ["top bar: scope + freshness stamp",
                              "stat cards: value + source + delta",
                              "main table/list with empty + error states",
                              "detail drawer; no hidden destructive action"],
                "mobile": ["header: title + one action",
                           "primary card stack, thumb-reach actions",
                           "bottom nav: max five destinations",
                           "empty/loading/error state per screen"],
                "poster": ["headline hierarchy: one dominant line",
                           "supporting detail block",
                           "date/place/action footer, high contrast"],
                "brand": ["wordmark + clear-space rule",
                          "palette + type scale",
                          "voice: three do / three never examples"],
                "logo": ["wordmark direction + symbol rationale",
                         "clear space + minimum size",
                         "mono + reversed variants (spec, not image)"],
                "app": ["shell: nav + content + status",
                        "primary workflow screen",
                        "settings + honest empty states"],
                "page": ["header + primary action",
                         "content sections in reading order",
                         "footer with honest links"]}[surface]
    font = ("Georgia, 'Times New Roman', serif"
            if "serif display type" in constraints else
            "ui-monospace, SFMono-Regular, monospace"
            if "monospace accents" in constraints else
            "system-ui, -apple-system, 'Segoe UI', sans-serif")
    ratio = _contrast(pal["text"], pal["bg"])
    css = ":root {\n" + "\n".join(
        f"  --{k}: {v};" for k, v in pal.items()) + \
        f"\n  --font: {font};\n  --radius: " + \
        ("16px" if "rounded corners" in constraints else
         "4px" if "sharp corners" in constraints else "10px") + ";\n}"
    lines = [f"# Design spec — {brief}", "",
             f"Surface: {surface} · theme: {theme}"
             + (" (dark default, brief did not name a theme)"
                if theme == "unspecified" else "")
             + " · status: spec_ready_no_image",
             "Honest: spec + CSS variables only. No image was "
             "generated (design_image_not_granted for image asks).",
             "", "## Palette"] + \
            [f"- {k}: {v}" for k, v in pal.items()] + \
            [f"- text/bg contrast: {ratio}:1 "
             f"({'passes' if ratio >= 4.5 else 'FAILS'} WCAG AA "
             "for body text)", "", "## Sections"] + \
            [f"- {x}" for x in sections] + \
            ["", "## Type + states",
             f"- font stack: {font}",
             "- scale: 32/24/18/16/14, line-height 1.5 body",
             "- every surface names empty, loading and error "
             "states; focus ring uses --accent, never removed",
             "- touch targets >= 44px; motion respects "
             "prefers-reduced-motion", "", "## CSS variables",
             "```css", css, "```"]
    if constraints:
        lines += ["", "## Constraints honoured"] + \
                 [f"- {c}" for c in constraints]
    return "\n".join(lines), pal, sections
def _coding_surface(me):
    rows = _rows(me, "coding")
    return {"entries": len(rows),
            "status": "artifact_ready_not_executed",
            "executed": False,
            "latest": [{"task": _safe_text(r["task"]),
                        "kind": r["kind"],
                        "language": r["language"],
                        "files": r["files"],
                        "artifact_hash": r["artifact_hash"][:12]}
                       for r in rows[-3:]],
            "honest": "deterministic plan/skeleton/test checklist; "
                      "nothing executed, tested, pushed or "
                      "deployed (coding_execution_not_granted)"}
def _design_surface(me):
    rows = _rows(me, "design")
    return {"entries": len(rows), "status": "spec_ready_no_image",
            "image_generated": False,
            "latest": [{"brief": _safe_text(r["brief"]),
                        "surface": r["surface"],
                        "theme": r["theme"],
                        "palette": r["palette"],
                        "artifact_hash": r["artifact_hash"][:12]}
                       for r in rows[-3:]],
            "honest": "deterministic spec/palette/CSS variables; "
                      "no image generated "
                      "(design_image_not_granted)"}
def _parse_due(text, me):
    """Due parse in user's timezone: tomorrow/weekday/in Nh/at HH:MM/
    YYYY-MM-DD. Returns (epoch, label, cleaned_text)."""
    loc, _tz = _local_now(me)
    low = text.lower(); due, label = 0, ""
    _bad_tm = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", low)
    if _bad_tm:
        _bh, _bm = int(_bad_tm.group(1)), int(_bad_tm.group(2) or 0)
        if _bm > 59 or (_bad_tm.group(3) and not 1 <= _bh <= 12) \
                or (not _bad_tm.group(3) and _bh > 23):
            return 0, "", text
    cleaned = text
    def _at(dt, lab):
        return int(dt.timestamp()), lab
    m = re.search(r"\bin\s+(\d{1,3})\s*(days?|hours?|hrs?|h|minutes?|mins?)\b", low)
    if m:
        n = int(m.group(1))
        delta = (datetime.timedelta(days=n)
                 if m.group(2).startswith("d") else
                 datetime.timedelta(hours=n)
                 if m.group(2).startswith("h")
                 else datetime.timedelta(minutes=n))
        due, label = _at(loc + delta, f"in {n}{m.group(2)[0]}")
        cleaned = (text[:m.start()] + text[m.end():]).strip(" ,")
    elif re.search(r"\btomorrow\b", low):
        _tm = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", low)
        _hh, _mm = 9, 0
        if _tm:
            _hh = int(_tm.group(1)); _mm = int(_tm.group(2) or 0)
            if _tm.group(3) == "pm" and _hh < 12: _hh += 12
            if _tm.group(3) == "am" and _hh == 12: _hh = 0
        d = (loc + datetime.timedelta(days=1)).replace(
            hour=_hh, minute=_mm, second=0, microsecond=0)
        due, label = _at(d, f"tomorrow {_hh:02d}:{_mm:02d}")
        cleaned = re.sub(r"(?i)\btomorrow\b", "", text)
        cleaned = re.sub(r"(?i)\bat\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b",
                         "", cleaned).strip(" ,")
    else:
        days = {"monday": 0, "tuesday": 1, "wednesday": 2,
                "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
        m = re.search(r"\b(" + "|".join(days) + r")\b", low)
        m2 = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", low)
        m3 = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", low)
        if m2:
            try:
                d = datetime.datetime.strptime(
                    m2.group(1), "%Y-%m-%d").replace(
                    hour=9, tzinfo=loc.tzinfo)
                due, label = _at(d, m2.group(1) + " 09:00")
                cleaned = (text[:m2.start()] + text[m2.end():]).strip(" ,")
            except ValueError: pass
        elif m:
            ahead = (days[m.group(1)] - loc.weekday()) % 7 or 7
            _tm = re.search(
                r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", low)
            _hh, _mm = 9, 0
            if _tm:
                _hh = int(_tm.group(1)); _mm = int(_tm.group(2) or 0)
                if _tm.group(3) == "pm" and _hh < 12: _hh += 12
                if _tm.group(3) == "am" and _hh == 12: _hh = 0
            d = (loc + datetime.timedelta(days=ahead)).replace(
                hour=_hh, minute=_mm, second=0, microsecond=0)
            due, label = _at(d, f"{m.group(1)} {_hh:02d}:{_mm:02d}")
            cleaned = (text[:m.start()] + text[m.end():]).strip(" ,")
            cleaned = re.sub(
                r"(?i)\bat\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b",
                "", cleaned).strip(" ,")
        if m3 and not due:
            hh = int(m3.group(1)); mm_ = int(m3.group(2) or 0)
            if m3.group(3) == "pm" and hh < 12: hh += 12
            if m3.group(3) == "am" and hh == 12: hh = 0
            if hh <= 23 and mm_ <= 59:
                d = loc.replace(hour=hh, minute=mm_, second=0,
                                microsecond=0)
                if d <= loc: d += datetime.timedelta(days=1)
                due, label = _at(d, f"{hh:02d}:{mm_:02d}")
                cleaned = (cleaned[:m3.start()] + cleaned[m3.end():]) \
                    .strip(" ,") if cleaned == text else cleaned
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,") or text
    return due, label, cleaned

def _rules_surface(me):
    return [{"text": r.get("text", ""), "since": r.get("t", ""),
             "source": "taught"} for r in _rows(me, "rules")
            if isinstance(r, dict) and r.get("text")
            and not _secret_shaped(str(r.get("text")))]
_ONBOARD_FIELDS = (
    ("name", "What should I call you?", "Adaeze"),
    ("city", "Which city are you in?", "Lagos"),
    ("timezone", "What timezone should your day run on?",
     "Africa/Lagos"),
    ("language", "Which language do you prefer?", "English"),
    ("pronouns", "What pronouns should I use for you?", "she/her"),
    ("currency", "Which currency should I think in?", "NGN"))
def _onboarding_surface(me, is_owner=None):
    ident = me.get("identity") if isinstance(
        me.get("identity"), dict) else {}
    skipped = [x for x in (me.get("onboard_skipped") or [])
               if x not in ident]
    known = [f for f, _, _ in _ONBOARD_FIELDS
             if isinstance(ident.get(f), str) and ident[f].strip()
             and _safe_text(ident[f]) != "[redacted]"]
    missing = [f for f, _, _ in _ONBOARD_FIELDS
               if f not in known and f not in skipped]
    pending = me.get("onboard_pending") or ""
    if pending not in missing: pending = ""
    nxt = pending or (missing[0] if missing else "")
    prompt = next((q for f, q, _ in _ONBOARD_FIELDS if f == nxt), "")
    example = next((e for f, _, e in _ONBOARD_FIELDS if f == nxt), "")
    return {"version": "onboarding_v1",
            "scope": ("owner" if is_owner else "guest")
                     if is_owner is not None else "",
            "known": known, "missing": missing, "skipped": skipped,
            "pending": pending, "next_field": nxt,
            "next_question": prompt, "example": example,
            "complete": not missing,
            "progress": f"{len(known)}/{len(_ONBOARD_FIELDS)}",
            "honest": ("owner home — onboarding writes only here"
                       if is_owner else
                       "guest home — separate from the owner; "
                       "onboarding writes only here")
                      if is_owner is not None else ""}
def _empty_state(me):
    counts = {"identity": len(_onboarding_surface(me)["known"]),
              "facts": len(_fact_list(me)),
              "tasks": len(_rows(me, "tasks")),
              "reminders": len(_rows(me, "reminders")),
              "notes": len(_rows(me, "notes")),
              "journal": len(_rows(me, "journal")),
              "rules": len(_rules_surface(me)),
              "tools": len(_tools_surface(me)),
              "research": len(_rows(me, "research")),
              "coding": len(_rows(me, "coding")),
              "design": len(_rows(me, "design")),
              "money": len(_rows(me, "money")),
              "health": len(_rows(me, "health")),
              "receipts": len(_receipt_strip(me))}
    actions = {"identity": "start onboarding",
               "facts": "remember that …",
               "tasks": "add task: …",
               "reminders": "remind me to …",
               "notes": "note: …", "journal": "journal: …",
               "rules": "set a standing rule",
               "tools": "birth a tool that flags stale repos",
               "research": "research … (named unavailable until "
                           "source door granted)",
               "coding": "code task: build a python cli that ...",
               "design": "design brief: landing page, dark, no gradients",
               "money": "money balance 120000",
               "health": "slept 5 hours",
               "receipts": "add task: … (receipts appear here)"}
    return {"version": "empty_state_v1", "counts": counts,
            "is_new_home": (not any(counts.values())
                            and not me.get("onboard_pending")
                            and not me.get("onboard_skipped")
                            and not _rows(me, "chat")),
            "empty": [k for k, v in counts.items() if not v],
            "actions": {k: actions[k] for k, v in counts.items()
                        if not v}}
def _suggestions(me):
    ob = _onboarding_surface(me); es = _empty_state(me)
    out = []
    if ob["next_field"]: out.append("start onboarding")
    if "tasks" in es["empty"]: out.append("add task: ship the fix")
    out += ["run my morning now", "brief me", "my repos"]
    if "tools" in es["empty"]:
        out.append("birth a tool that flags stale repos")
    out += ["show proof", "help"]
    seen, res = set(), []
    for x in out:
        if x not in seen: seen.add(x); res.append(x)
    return res[:8]
def _seed_surface(me):
    """Seed honesty: the ONLY seeded value in a home is the starting
    wallet play credits. Identity/facts/tasks/rules/tools/receipts
    are never seeded; suggestion/example phrases are examples, not
    stored data. Named everywhere a judge might mistake seed for
    earned/remembered data."""
    w = me.get("wallet") if isinstance(me.get("wallet"), dict) else {}
    _b = w.get("balance")
    bal = _b if isinstance(_b, (int, float)) \
        and not isinstance(_b, bool) else 0
    hist = w.get("history") if isinstance(w.get("history"), list) else []
    counts = dict(_empty_state(me)["counts"])
    _signed = [r for r in _rows(me, "receipts")
               if isinstance(r, dict) and _receipt_hmac_ok(r)]
    counts["receipts"] = len(_signed)
    counts["tools"] = sum(1 for t in _rows(me, "tools")
                          if isinstance(t, dict) and t.get("sig"))
    _wallet_used = bool(hist or w.get("last_daily") or any(
        str(r.get("action", "")).startswith(("wallet.", "game."))
        for r in _signed))
    return {"version": "seed-honesty-v1",
            "data_seeded": False,
            "seeded": [{"field": "wallet.starting_balance",
                        "amount": 2500, "currency": "NGN play credits",
                        "earned": False,
                        "honest": "every new home starts with 2500 "
                                  "seeded play credits — not earned, "
                                  "not real money"}],
            "wallet_balance": bal,
            "wallet_history_entries": len(hist),
            "wallet_untouched_seed": bal == 2500 and not _wallet_used,
            "wallet_last_daily": w.get("last_daily", "")
                if isinstance(w.get("last_daily"), str) else "",
            "counts": counts,
            "examples_are_examples": True,
            "honest": ("no identity, fact, task, rule, tool or receipt "
                       "is seeded — anything shown there was taught/"
                       "executed in this home (counts here are "
                       "signed receipts/tools only; unsigned planted "
                       "rows excluded); example phrases in "
                       "chips/onboarding are placeholders, not stored")}
def _judge_run(me, is_owner=None):
    """Guest judge first-run: five beats earned ONLY from real
    own-scope state (sanitized identity/facts, tasks, rules/history,
    recorded wakes, HMAC-valid receipt chain). Planted junk that
    fails sanitize/secret/HMAC checks earns nothing. Progress is a
    guide, never demo_ready."""
    ident = _onboarding_surface(me)["known"]
    facts = [f for f in _fact_list(me) if _fact_text(f)
             and _safe_text(_fact_text(f)) != "[redacted]"]
    tasks = _rows(me, "tasks")
    rules = _rules_surface(me)
    hist = [x for x in (me.get("fact_history") or [])
            if isinstance(x, dict)]
    day = me.get("day") if isinstance(me.get("day"), dict) else {}
    chain = _receipt_chain_status(me)
    _acts = {r.get("action") for r in _rows(me, "receipts")
             if isinstance(r, dict) and _receipt_hmac_ok(r)
             and (not me.get("scope_id")
                  or r.get("scope_id") == me.get("scope_id"))}
    steps = [
        {"id": "teach", "label": "Teach me who you are",
         "phrase": "start onboarding",
         "done": bool((ident or facts) and _acts &
                     {"identity.learn", "memory.write"}),
         "evidence": f"{len(ident)} identity field(s), "
                     f"{len(facts)} fact(s) taught in this home"},
        {"id": "task", "label": "Give me a task (receipt + undo)",
         "phrase": "add task: ship the fix",
         "done": bool(tasks and "task.add" in _acts),
         "evidence": f"{len(tasks)} task(s) in this home"},
        {"id": "correct", "label": "Correct me or set a standing rule",
         "phrase": "no — rent is the 3rd, and never comment "
                   "without asking",
         "done": bool((rules or hist) and _acts &
                     {"rule.set", "memory.correct",
                      "identity.correct"}),
         "evidence": f"{len(rules)} rule(s), "
                     f"{len(hist)} supersession(s)"},
        {"id": "morning", "label": "Run my morning",
         "phrase": "run my morning now",
         "done": "proactive.wake" in _acts,
         "evidence": f"{day.get('wakes', 0)} wake(s) recorded; "
                     "automation wake is operator-configured, "
                     "manual is named manual"},
        {"id": "proof", "label": "Receipt chain valid (show proof)",
         "phrase": "show proof",
         "done": bool(chain["count"] and chain["chain_valid"]),
         "evidence": f"{chain['count']} receipt(s), "
                     f"chain_valid={chain['chain_valid']}"}]
    nxt = next((x for x in steps if not x["done"]), None)
    return {"version": "judge-run-v1",
            "scope": ("owner" if is_owner else "guest")
                     if is_owner is not None else "",
            "steps": steps,
            "progress": f"{sum(1 for x in steps if x['done'])}/"
                        f"{len(steps)}",
            "complete": nxt is None,
            "next_step": nxt,
            "seed": _seed_surface(me), "doors": _doors_surface(me),
            "doors": {"version": DOORS_VERSION,
                      "earned": {k: sum(1 for a in _acts
                                         if a.startswith(k + "."))
                                 for k in ("coding", "design",
                                           "research", "money",
                                           "health", "life")},
                      "research_status":
                          "research_unavailable_no_source_door",
                      "honest": "doors extras after coding-first "
                                "60s; research refusal named, "
                                "money/health local deterministic"},
            "shareable_demo": "?demo=1",
            "reset": ("guest only: 'reset my demo' then "
                      "'reset my demo confirm' — own guest home "
                      "only, owner home refused"),
            "honest": (("owner home — judge beats shown for "
                        "reference; reset is guest-only. "
                        if is_owner else
                        "guest home — ?demo=1 starts a fresh guest "
                        "home and orphans (does not purge) the "
                        "previous guest home; reset first to purge. ")
                       + "Nothing seeded but wallet play credits; "
                       "beats earn only from signed receipts of "
                       "what you do here; progress is not "
                       "demo_ready (brain/automation/stamp "
                       "blockers stay named in the proof drawer)")}

def _demo_script(me, is_owner=None):
    """60s judge script as data: timed beats, exact say-lines,
    evidence to show, honest fallback. Derived from judge_run +
    proof blockers; a script is a plan, never demo_ready, and
    write say-lines fill the box for review in UI (never one-tap)."""
    jr = _judge_run(me, is_owner)
    pf = _proof_drawer(me)
    blockers = list(pf.get("blockers") or [])
    beats = [
        {"t": "0-12s", "id": "teach",
         "say": "my name is Ada, remember that rent is the 1st",
         "show": "identity + fact learned with provenance",
         "fallback": "if not learned, stop: memory beat failed"},
        {"t": "12-24s", "id": "task",
         "say": "add task: ship the fix",
         "show": "today board + receipt strip entry (undo is an "
                 "optional extra say, outside the 60s)",
         "fallback": "receipt or it did not happen; name the miss"},
        {"t": "24-38s", "id": "correction_rule",
         "say": "no \u2014 rent is the 3rd, and never comment "
                "without asking",
         "show": "rent superseded 1st->3rd, history kept; extra "
                 "say 'comment on that issue' is rule-blocked",
         "fallback": "if rule not obeyed, stop: not demo-ready"},
        {"t": "38-50s", "id": "morning",
         "say": "run my morning now",
         "show": "next move from real tasks/rules state",
         "fallback": "manual wake named manual; automation "
                     "blocker stays named until cron recorded"},
        {"t": "50-60s", "id": "proof",
         "say": "show proof",
         "show": "chain valid, tamper copy caught; stamp shown "
                 "but stamp==main only proven by live_walk "
                 "full-40 compare, never by the drawer alone",
         "fallback": "blockers named on camera, never hidden; "
                     "tool-birth/sabotage are optional extras "
                     "after the 60s, fixture data never fresh"}]
    return {"version": "demo-script-v1", "seconds": 60,
            "scope": jr.get("scope", ""),
            "judge_progress": jr.get("progress"),
            "beats": beats,
            "preflight": ["open ?demo=1 fresh guest home "
                          "(never run this script in owner home)",
                          "health build_sha == main full-40, "
                          "build_exact true, mock false",
                          "/api/preflight operator_status ready, "
                          "connector_ready, record_live_claim true; "
                          "rehearse once; connector down = say so, "
                          "never fake the connector beat",
                          "owner key off camera"],
            "blockers": blockers,
            "demo_ready": bool(pf.get("demo_ready")),
            "honest": (("OWNER home: do not run this script here "
                        "(writes task/rule); open ?demo=1. "
                        if is_owner else "")
                       + "canonical script = judge beats; script "
                       "is a plan, not proof; demo_ready "
                       "only when proof blockers empty"
                       + (f" (now blocked: {', '.join(blockers)})"
                          if blockers else ""))
            }
_REHEARSAL_BUDGETS = {"teach": 12, "task": 12, "correction_rule": 14,
                      "morning": 12, "proof": 10}
def _rehearsal_surface(me, is_owner=None):
    """Rehearsal recorder plan: canonical say-lines + per-beat second
    budgets + the gate-first recorder command. In-app surface is a
    plan only — a recorded rehearsal is the hashed receipt emitted
    by tools/rehearse.py against a stamp-exact build; nothing here
    claims a rehearsal happened, and execution ms in a receipt is
    not video duration."""
    ds = _demo_script(me, is_owner)
    beats = [{"id": b["id"], "t": b["t"], "say": b["say"],
              "budget_s": _REHEARSAL_BUDGETS[b["id"]],
              "show": b["show"], "fallback": b["fallback"]}
             for b in ds["beats"]]
    return {"version": "rehearsal-recorder-v1",
            "scope": ds.get("scope", ""), "beats": beats,
            "total_execution_ceiling_s": sum(_REHEARSAL_BUDGETS.values()),
            "recorder": ("python3 tools/rehearse.py --base <url> "
                         "--expected-build <full-40 main head> "
                         "--receipt rehearsal.json"),
            "recorded_in_app": False,
            "blockers": ds["blockers"],
            "demo_ready": ds["demo_ready"],
            "honest": (("OWNER home: rehearse in ?demo=1 fresh "
                        "guest, never here. " if is_owner else "")
                       + "plan only until tools/rehearse.py emits "
                       "a hashed receipt against a stamp-exact "
                       "build (blocked stamp = zero beats, exit 3); "
                       "receipt ms is execution time, not video "
                       "duration; rehearsal pass with blockers "
                       "named is not demo_ready")}

def _operator_surface(me, is_owner=None):
    """Operator runbook plan: one-command gate + redeploy checklist.
    Plan only — nothing here deploys/posts/submits or claims a run
    happened; env names only, never values; blockers carried from
    the proof drawer; demo_ready only when blockers empty AND the
    operator gate passes on a stamp-exact build."""
    ds = _demo_script(me, is_owner)
    return {"version": "operator-runbook-v2-brain-stage",
            "scope": ds.get("scope", ""),
            "one_command": ("python3 tools/operator.py --base "
                            "https://devon-canary-camdj.sprites.app "
                            "--expected-build <full-40 main head> "
                            "--receipt operator.json"),
            "stages": ["live_walk", "demo_evidence", "rehearse",
                       "brain_measure"],
            "checklist": [
                "fetch GitHub main head full-40 at run time; "
                "never reuse a stale packet/receipt head",
                "redeploy Sprite to that head (operator hand; "
                "Devon never deploys herself)",
                "env names only: DEVON_BUILD_SHA=<full-40>, "
                "DEVON_OWNER_KEY, DEVON_RECEIPT_KEY, DEVON_CANARY "
                "(values never in chat/receipts)",
                "brain grants: Gemini primary + Groq fallback "
                "Custom API connectors scoped to this Sprite, "
                "spend caps, keys off-Sprite (death/Merlin hand); "
                "brain_measure is operator stage 4: both legs "
                "(Gemini primary + Groq fallback) required, "
                "one leg = blocked_fallback_not_proven",
                "DEVON_AUTOMATION=1 + strong DEVON_AUTOMATION_KEY "
                "+ Sprites cron wake (operator hand)",
                "restart; health build_sha==main full-40, "
                "build_exact true, mock false",
                "run the one command; exit 3 = stamp blocked, "
                "zero stages, do not record/post/submit",
                "only aggregate pass + demo_ready: record ?demo=1 "
                "fresh guest, post tagging @flydotio, submit, "
                "save URLs"],
            "blockers": ds["blockers"],
            "blockers_empty": not ds["blockers"],
            # Plan surface never claims readiness: only an operator
            # gate pass on a stamp-exact build can earn it, and
            # demo_ready is currently unreachable until Merlin
            # brain is live + guest automation blocker can clear.
            "demo_ready": False,
            "ran_in_app": False,
            "honest": ("plan only until tools/operator.py emits a "
                       "receipt against a stamp-exact build; "
                       "receipt is a self-reported log, never "
                       "proof alone; pass with blockers named is "
                       "not demo_ready; no deploy/post/submit "
                       "from this surface")}
def _submission_surface(me, is_owner=None):
    """Submission rehearsal plan: final dry-run composing operator
    receipt + packet + post/form drafts. Plan only — nothing here
    posts/submits or claims a rehearsal ran; blockers carried from
    the proof drawer; rehearsal_ready only from a
    tools/submission_rehearsal.py rehearsal_pass receipt on a
    stamp-exact build with demo_ready true."""
    ds = _demo_script(me, is_owner)
    return {"version": "submission-rehearsal-v2-brain-stage",
            "scope": ds.get("scope", ""),
            "dry_run": ("python3 tools/submission_rehearsal.py "
                        "--expected-build <full-40 main head> "
                        "--operator-receipt operator.json "
                        "--receipt submission-rehearsal.json"),
            "docs": ["docs/SUBMISSION-PACKET.md",
                     "docs/SUBMISSION-REHEARSAL.md",
                     "docs/OPERATOR-RUNBOOK.md"],
            "checklist": [
                "operator aggregate pass + demo_ready true at "
                "exact head first; blockers named = stop",
                "fill every <FILL:...> in packet + rehearsal doc "
                "(head, tests, post URL, video URL or none)",
                "record 60s ?demo=1 fresh guest, owner key off "
                "camera; verify @flydotio handle on platform",
                "dry-run submission rehearsal; exit 3 = blocked "
                "(stamp zero checks / demo_ready / offline), "
                "do not post/submit",
                "only rehearsal_pass: post publicly tagging "
                "@flydotio, save post URL, re-run rehearsal, "
                "submit before 11:59 PM Pacific Fri 2027-01-01 "
                "(target Dec 31), save confirmation",
                "entrant/billing death/Anu hand steps; keep "
                "Sprite + connector alive through Jan 7"],
            "blockers": ds["blockers"],
            "blockers_empty": not ds["blockers"],
            # Plan surface never claims readiness.
            "rehearsal_ready": False,
            "demo_ready": False,
            "submit_allowed": False, "post_allowed": False,
            "live": False, "ran_in_app": False,
            "honest": ("dry-run plan only until "
                       "tools/submission_rehearsal.py emits a "
                       "rehearsal_pass receipt against a "
                       "stamp-exact build; receipt is a "
                       "self-reported log, never proof alone; "
                       "offline can never pass; no "
                       "deploy/post/submit from this surface")}
def _entry_surface(me, is_owner=None):
    """Entry readiness plan: final composition gate. Plan only —
    entry_ready only from tools/entry_readiness.py receipt on
    stamp-exact pinned build with demo_ready true, rehearsal_pass,
    attestations, before deadline. Never deploys/posts/submits."""
    ds = _demo_script(me, is_owner)
    return {"version": "entry-readiness-v1",
            "scope": ds.get("scope", ""),
            "dry_run": ("python3 tools/entry_readiness.py "
                        "--expected-build <full-40 main head> "
                        "--operator-receipt operator.json "
                        "--submission-receipt "
                        "submission-rehearsal.json "
                        "--entrant-confirmed --billing-confirmed "
                        "--keep-alive-through-jan7 "
                        "--receipt entry-readiness.json"),
            "docs": ["docs/ENTRY-READINESS.md",
                     "docs/SUBMISSION-PACKET.md",
                     "docs/SUBMISSION-REHEARSAL.md",
                     "docs/OPERATOR-RUNBOOK.md"],
            "deadline": "11:59 PM Pacific, Friday 2027-01-01",
            "checklist": [
                "operator demo_ready true + submission "
                "rehearsal_pass at exact pinned head; blockers "
                "named = stop",
                "packet/post/form filled (head, tests, post URL "
                "tagging @flydotio, video or none)",
                "entrant/billing/keep-alive through Jan 7 "
                "attested by death/Anu (attestation, not proof)",
                "entry dry-run; exit 3 blocked (stamp zero "
                "checks / attestation / deadline / offline), "
                "do not submit",
                "only entry_ready: human submits before "
                "11:59 PM Pacific Fri 2027-01-01 (target "
                "Dec 31), saves confirmation, alive Jan 7"],
            "blockers": ds["blockers"],
            "blockers_empty": not ds["blockers"],
            "entry_ready": False, "demo_ready": False,
            "submit_allowed": False, "post_allowed": False,
            "live": False, "ran_in_app": False,
            "honest": ("plan only until tools/entry_readiness.py "
                       "emits entry_ready against stamp-exact "
                       "pinned build; receipt self-reported log, "
                       "attestations operator-attested not proof; "
                       "offline can never pass; no "
                       "deploy/post/submit from this surface")}

def _evidence_surface(me, is_owner=None):
    """Evidence bundle plan: final compiler + grants hand-step
    verifier. Plan only — bundle_ready only from
    tools/evidence_bundle.py compiling operator+submission+entry+
    brain (guest+owner, both legs) receipts bound to same full-40
    pinned host, fresh, with every hand step attested/present.
    Missing hand steps are named, never claimed done. Never
    deploys/posts/submits; no keys here."""
    ds = _demo_script(me, is_owner)
    return {"version": "evidence-bundle-v1",
            "scope": ds.get("scope", ""),
            "compile": ("python3 tools/evidence_bundle.py "
                        "--expected-build <full-40 main head> "
                        "--operator-receipt operator.json "
                        "--submission-receipt "
                        "submission-rehearsal.json "
                        "--entry-receipt entry-readiness.json "
                        "--brain-guest-receipt brain-guest.json "
                        "--brain-owner-receipt brain-owner.json "
                        "--receipt evidence-bundle.json"),
            "docs": ["docs/EVIDENCE-BUNDLE.md",
                     "docs/ENTRY-READINESS.md",
                     "docs/BRAIN-FALLBACK.md"],
            "hand_steps": [
                "grants_caps: Gemini primary + Groq fallback "
                "Custom API connectors scoped to this Sprite, "
                "spend/rate caps through Jan 7, keys off-Sprite "
                "(death hand; attested, brain legs prove calls "
                "not caps)",
                "redeploy_stamp: Sprite redeployed to exact "
                "main full-40, health build_exact true "
                "(verified from live health gate, not attested)",
                "automation_cron: DEVON_AUTOMATION + strong key "
                "+ Sprites cron wake recorded (operator hand)",
                "entrant_billing: entrant identity/eligibility "
                "+ billing + keep-alive through Jan 7 "
                "(death/Anu hand, attested not proof)",
                "post_url: public post tagging @flydotio, "
                "strict platform URL (shape checked, existence "
                "unverified by the bundle)",
                "submit_confirmation: human submits, saves "
                "confirmation (attested id only, bundle never "
                "claims submitted)"],
            "blockers": ds["blockers"],
            "blockers_empty": not ds["blockers"],
            "bundle_ready": False, "demo_ready": False,
            "submit_allowed": False, "post_allowed": False,
            "live": False, "ran_in_app": False,
            "honest": ("plan only until tools/evidence_bundle.py "
                       "emits bundle_ready against stamp-exact "
                       "pinned build with all receipts bound "
                       "same head/host/fresh/both brain legs "
                       "guest+owner; bundle is a self-reported "
                       "log, anyone can mint one; missing hand "
                       "steps named, never claimed done; "
                       "offline can never pass; no "
                       "deploy/post/submit from this surface")}

def _reset_demo_home(me, scope):
    """Purge a GUEST home back to a fresh seeded-wallet blank.
    Returns residue list. Caller enforces guest-only + confirm.
    Chat ops purged too so an idempotent retry cannot resurrect a
    pre-reset reply; born-tool files purged; receipt seq/prune
    state cleared with the receipts (fresh chain, named)."""
    _tools_before = list(me.get("tools") or [])
    _slugs, residue = _purge_born_tools(me, scope)
    born = me.get("born", "")
    _last_daily = (me.get("wallet") or {}).get("last_daily", "") \
        if isinstance(me.get("wallet"), dict) else ""
    # Tombstone chat-op hashes (reply purged) so a pre-reset
    # idempotent retry replays a purged notice, never re-executes
    # and resurrects purged content.
    tomb = [{"h": r.get("h"), "mh": r.get("mh"),
             "reply": "[purged by demo reset — not re-executed]",
             "tool": "demo.reset.purged"}
            for r in (me.get("chat_ops") or [])
            if isinstance(r, dict) and r.get("h")]
    fresh = _blank()
    fresh["born"] = born
    fresh["wallet"]["last_daily"] = _last_daily if isinstance(
        _last_daily, str) else ""
    fresh["demo_last_reset_at"] = int(time.time())
    if residue:
        fresh["tools"] = _tools_before  # kept so reset can retry
    fresh["chat_ops"] = tomb[-64:]
    me.clear(); me.update(fresh)
    return residue
def demo_reset_api(session="", owner_key="", confirm=""):
    """POST-only door (handler enforces). Guest own-scope only;
    owner refused by name; exact confirm required, else no
    mutation. Returns (status, payload)."""
    scope, is_owner = scope_of(session, owner_key)
    _key_rejected = bool(owner_key) and not is_owner
    if is_owner:
        return 403, {"error": "demo_reset_guest_only",
                     "honest": "owner home is never demo-reset; "
                               "use a fresh guest home (?demo=1)"}
    if confirm != "reset-my-demo":
        return 400, {"error": "demo_reset_confirm_required",
                     "honest": "nothing reset; send "
                               "confirm='reset-my-demo' to purge "
                               "this guest home only"}
    with _home_lock:
        home = load_home()
        if not isinstance(home.get("scopes"), dict):
            home["scopes"] = {}
        scopes = home["scopes"]
        if scope not in scopes:
            return 400, {"error": "demo_reset_session_required",
                         "key_rejected": _key_rejected,
                         "honest": "no existing guest session; "
                                   "nothing created or reset"}
        me = _sanitize_me(scopes.get(scope) or _blank(), scope)
        scopes[scope] = me
        if int(time.time()) - me.get("demo_last_reset_at", 0) < 5 \
                and me.get("demo_last_reset_at"):
            return 429, {"error": "demo_reset_cooldown",
                         "key_rejected": _key_rejected,
                         "honest": "reset cooldown; nothing reset"}
        residue = _reset_demo_home(me, scope)
        if not me.get("born"): me["born"] = _stamp()
        save_home(home)
    state = personal_state(session, owner_key)
    return 200, {"reset": not residue, "partial": bool(residue),
                 "scope": "guest", "key_rejected": _key_rejected,
                 "residue": residue,
                 "seed": _seed_surface(me), "doors": _doors_surface(me),
                 "judge_run": _judge_run(me, False),
                 "demo_script": _demo_script(me, False),
                 "rehearsal": _rehearsal_surface(me, False),
                 "operator": _operator_surface(me, False),
                 "submission": _submission_surface(me, False),
                 "entry": _entry_surface(me, False),
                 "evidence": _evidence_surface(me, False),
                 "state": state,
                 "honest": ("PARTIAL reset: residue remains "
                            f"({', '.join(residue)}), tool registry "
                            "kept for retry; not fresh. "
                            if residue else
                            "guest home purged; wallet back to "
                            "2500 seeded play credits (named seed, "
                            "not earned; daily-claim date preserved "
                            "so reset cannot farm daily); receipt "
                            "history erased and seq restarted, "
                            "chat-op tombstone hashes kept, home "
                            "born date and same guest session "
                            "retained (reset is not revoke); "
                            "owner home untouched")}
def _next_move(me):
    _due, _up = _due_reminders(me)
    if _due:
        return {"kind": "reminder_due",
                "text": f"Due: {_due[0]['text']}",
                "why": "reminder due " + (_due[0]["due_label"]
                       or "now") + "; fired only when wake surfaces it"}
    open_tasks = [t for t in _rows(me, "tasks")
                  if isinstance(t, dict) and not t.get("done")
                  and (t.get("deferred_until") or 0)
                  <= int(time.time())]
    _all_open = {str(t.get("text", "")).lower(): t
                 for t in _rows(me, "tasks")
                 if isinstance(t, dict) and not t.get("done")}
    _ready = [t for t in open_tasks
              if (t.get("depends_on") or "").lower()
              not in _all_open]
    if _ready:
        return {"kind": "task",
                "text": f"Do: {_safe_text(_ready[0].get('text',''))}",
                "why": f"{len(open_tasks)} open task(s), "
                       f"ready first (blocked skipped)"}
    if open_tasks:
        _b = open_tasks[0]
        _blocker = _all_open.get(
            (_b.get("depends_on") or "").lower(), {})
        _deferred = (_blocker.get("deferred_until") or 0) \
            > int(time.time())
        return {"kind": "task_blocked",
                "text": f"Unblock {_safe_text(_b.get('text',''))}: "
                        f"do {_safe_text(_b.get('depends_on',''))} "
                        f"first"
                        + (" (blocker deferred)" if _deferred
                           else " (dependency cycle — clear one "
                                "dependency)" if _blocker
                           and (_blocker.get("depends_on") or "")
                           .lower() in _all_open else ""),
                "why": "every open task is blocked; blocked "
                       "task never named Do"}
    rems = _rows(me, "reminders")
    if rems:
        return {"kind": "reminder",
                "text": f"Remember: {_safe_text(rems[-1].get('text',''))}",
                "why": "latest reminder you asked me to hold"}
    if not (me.get("identity") or {}).get("name"):
        return {"kind": "onboard", "text": "Tell me your name",
                "why": "I don't know you yet"}
    w = me.get("wallet") if isinstance(me.get("wallet"), dict) else {}
    if w.get("last_daily") != _local_now(me)[0].strftime("%Y-%m-%d"):
        return {"kind": "wallet", "text": "Claim your daily",
                "why": "today's daily is unclaimed"}
    return {"kind": "plan", "text": "Give me one messy ask",
            "why": "board is clear; I'll plan and execute"}
def _today_board(me):
    """Today board from real own-scope state only. Proactive is an
    automation hook (Sprites cron wakes the Sprite; operator configures
    it) — until a wake is recorded it is named not-yet-woken, never
    faked. Brain/connector honesty rides the board."""
    loc, tzn = _local_now(me)
    day = me.get("day") if isinstance(me.get("day"), dict) else {}
    open_tasks = [_safe_text(t.get("text", "")) for t in _rows(me, "tasks")
                  if isinstance(t, dict) and not t.get("done")
                  and (t.get("deferred_until") or 0)
                  <= int(time.time())]
    return {"date": loc.strftime("%A %d %B %Y"), "time": loc.strftime("%H:%M"),
            "timezone": tzn,
            "name": _safe_text((me.get("identity") or {}).get("name", "")),
            "next_move": _next_move(me),
            "open_tasks": open_tasks[:5], "open_task_count": len(open_tasks),
            "reminders": [_safe_text(r.get("text", ""))
                          for r in _rows(me, "reminders")[-5:]
                          if isinstance(r, dict)],
            "rules": _rules_surface(me),
            "doors": _doors_surface(me),
            "tools": _tools_surface(me),
            "receipts": _receipt_strip(me),
            "wallet": (me.get("wallet") or {}).get("balance", 0),
            "facts": len(_fact_list(me)),
            "proactive": {"mode": "automation_endpoint",
                          **_automation_surface(me),
                          "last_wake": day.get("last_wake", ""),
                          "wakes": day.get("wakes", 0),
                          "last_source": day.get("last_source", ""),
                          "honest": (_automation_surface(me)["honest"]
                                     if day.get("last_source") == "automation"
                                     or not day.get("last_wake") else
                                     "manual wake recorded; automation "
                                     "not yet recorded — say "
                                     "'run my morning now'")},
            "brain": _brain_surface(me),
            "connector": {"status": connector_status(),
                          "fresh_call_proven": bool(_connector_fresh_at)
                          and not MOCK,
                          "fresh_at": _connector_fresh_at if not MOCK else ""},
            "proof":_proof_drawer(me),
            "session_honest": ("guest homes survive restart"
                               if os.environ.get("DEVON_RECEIPT_KEY") else
                               "guest session key ephemeral — restart "
                               "orphans guest homes")}
def _wake(me, source="manual"):
    """Proactive wake: recompute board from real state, name what changed
    since last wake snapshot, receipt it. Source manual/automation."""
    day = me.setdefault("day", {"last_wake": "", "wakes": 0, "snapshot": {}})
    if not isinstance(day, dict):
        day = {"last_wake": "", "wakes": 0, "snapshot": {}}; me["day"] = day
    snap = day.get("snapshot") if isinstance(day.get("snapshot"), dict) else {}
    _now_s = int(time.time()); _surfaced = []
    for r in _rows(me, "reminders"):
        if isinstance(r, dict) and r.get("due_at") \
                and r["due_at"] <= _now_s and not r.get("surfaced_at"):
            r["surfaced_at"] = _now_s; _surfaced.append(r["text"])
            if r.get("recurrence") in ("daily", "weekly", "monthly", "yearly"):
                _base = _next_recurrence(
                    r.get("anchor") or r["due_at"],
                    r["recurrence"], _now_s,
                    r.get("anchor_day") or 0,
                    r.get("anchor_month") or 0)
                r["due_at"] = _base; r["anchor"] = _base
                r["surfaced_at"] = 0
                r["due_label"] = (r["recurrence"] + " next")
    board = _today_board(me)
    now_counts = {"open_tasks": board["open_task_count"],
                  "reminders": len(_rows(me, "reminders")),
                  "facts": board["facts"], "rules": len(board["rules"]),
                  "next_move": board["next_move"]["text"],
                  "wallet": board["wallet"],
                  "identity": h(me.get("identity") or {}),
                  "rules_hash": h([r["text"] for r in board["rules"]])}
    changed = [_safe_text(f"{k} {snap.get(k, 0)}→{v}")[:160]
               for k, v in now_counts.items() if snap.get(k, 0) != v]
    day["last_wake"] = _stamp(); day["last_source"] = source
    day["wakes"] = int(day.get("wakes", 0)) + 1
    day["snapshot"] = now_counts
    rec = _add_receipt(me, "proactive.wake",
                 f"{source} wake; next: {board['next_move']['text']}"
                 + (f"; surfaced due: {'; '.join(_surfaced[:3])}"
                    if _surfaced else ""),
                 extra={"source": source, "wake_at": int(time.time())})
    if source == "automation":
        day["automation_wakes"] = int(day.get("automation_wakes", 0)) + 1
        day["last_automation_wake"] = day["last_wake"]
        day["last_automation_seq"] = rec["seq"]
        day["last_automation_at"] = int(time.time())
    _b = _today_board(me); _b["surfaced_due"] = _surfaced
    return _b, changed
_RULE_VERBS = ("paid", "money", "body", "table", "comment", "reply", "spend", "slots", "gamble", "ship",
               "birth", "build", "create", "make", "invent", "generate",
               "run", "use", "execute", "tool", "organ",
               "forget", "delete", "ask", "send",
               "post", "buy", "pay", "under", "below", "floor",
               "afford", "schedule", "meetings", "official",
               "sources", "diagnose", "log", "caffeine",
               "budget", "capacity", "actual", "dependency",
               "debt", "repay", "spo2", "oxygen", "deadline",
               "lent", "lend", "collect", "receivable",
               "respiratory", "breathing", "blocks", "blocked",
               "expected", "received", "hrv", "sources",
               "income", "energy", "wishlist", "tag",
               "vo2", "location", "bought", "installment",
               "format", "waiting", "fat", "refund", "audience", "muscle", "size", "drop", "remove", "clear", "cancel", "cashback", "language", "waist", "impact", "reimbursement", "depth", "hip", "difficulty", "deposit", "tone", "chest", "context", "advance", "scope", "neck", "urgency", "grant", "method", "calf", "window", "stipend", "cadence", "forearm", "mode", "dividend", "horizon", "thigh", "setting",
               "research", "health", "change", "set", "coding", "code",
               "design", "dark", "light", "gradient", "gradients",
               "font", "color", "colour", "brand")
def _set_rule(me, text):
    text = text.strip().rstrip(".")
    low_t = text.lower()
    if (not text or _secret_shaped(text)
            or low_t in ("never mind", "always mind")
            or not any(v in low_t for v in _RULE_VERBS)):
        return None
    if len(_rows(me, "rules")) >= 50 and not any(
            isinstance(r, dict)
            and str(r.get("text", "")).lower() == low_t
            for r in _rows(me, "rules")):
        return "cap"
    for r in _rows(me, "rules"):
        if isinstance(r, dict) and str(r.get("text", "")).lower() == text.lower():
            return r
    row = {"text": text, "t": _stamp(), "source": "taught"}
    me["rules"] = _rows(me, "rules") + [row]
    _add_receipt(me, "rule.set", text,
                 {"kind": "rule", "text": text})
    return row
def _correct_fact(me, subject, value):
    """Correction supersedes same-subject fact; old kept in history."""
    subject = re.sub(r"^(?:my|the)\s+", "", subject.strip(), flags=re.I)
    value = value.strip().rstrip(".")
    new_text = f"{subject} is {value}"
    keep, olds = [], []
    for f in _fact_list(me):
        t = _fact_text(f)
        norm = re.sub(r"^(?:my|the)\s+", "", t, flags=re.I)
        if norm.lower().startswith(subject.lower() + " is "):
            olds.append(t)
        else: keep.append(f)
    old = olds[-1] if olds else None
    for o in olds:
        if o.lower() != new_text.lower():
            me.setdefault("fact_history", []).append(
                {"field": subject, "was": o, "now": new_text,
                 "t": _stamp()})
    me["fact_history"] = me.get("fact_history", [])[-100:]
    me["facts"] = (keep + [{"text": new_text, "t": _stamp(),
                            "source": "taught"}])[-100:]
    _add_receipt(me, "memory.correct", new_text)
    return old, new_text
def _rule_guard(me, low, confirmed=""):
    """Standing rules obeyed next ask. Only prohibitive rules guard.
    Confirm bypasses only its own category: 'confirm ship birth …'
    does not bypass a never-birth rule."""
    if re.match(r"(what|my|show|list)\b.*\brules?\b|"
                r"(forget|remove|delete) (my )?rule\b", low):
        return None
    birth_pat = (r"\b(birth|build|create|make|invent|generate)\b.*"
                 r"\b(tool|organ|repo_health|stale_issues|"
                 r"release_notes|language_census)\b|\bbirth\b")
    cats = [
        ("comment", r"\b(comment|reply on|respond on|post on)\b",
         ("comment", "reply", "respond", "post"),
         ("comment", "reply", "post")),
        ("spend", r"\bslots?\s*\d|\bslot\d|\bspend\b|\bgamble\b",
         ("slots", "slot", "spend", "gamble"),
         ("spend", "slots", "gamble", "money")),
        ("forget", r"\b(forget|delete|reset|wipe|erase)\b|^undo\b",
         ("forget", "delete", "undo", "reset"),
         ("forget", "delete", "reset", "wipe", "erase")),
        ("birth", birth_pat,
         ("birth", "build", "create", "make", "invent", "generate"),
         ("birth", "build", "create", "make", "invent", "generate")),
        ("buy", r"\bcan i (?:afford|buy)\b|\bexpense\b|\bspent\b",
         ("buy", "afford", "spend", "expense"),
         ("buy", "spend", "afford")),
        ("healthlog", r"\b(slept|knee hurts|back hurts|headache|"
         r"caffeine|blood sugar|temperature|medication)\b",
         ("health", "log", "caffeine"),
         ("health", "log", "caffeine", "blood sugar",
          "temperature", "medication")),
        ("budget", r"^budget\b", ("budget",), ("budget",)),
        ("capacity", r"^(?:my\s+)?capacity\b",
         ("capacity",), ("capacity", "schedule")),
        ("actual", r"^task\s+.+\btook\s+\d",
         ("actual",), ("actual", "log")),
        ("dependency", r"^research\b[^.]*\bdepends on\b",
         ("dependency",), ("dependency", "research")),
        ("blocks", r"^research\b[^.]*\bblocks\b",
         ("blocks", "dependency"),
         ("blocks", "dependency", "research")),
        ("taskdep", r"^task\s+.+\b(?:depends on|blocked by|"
         r"clear dependency)\b",
         ("dependency", "blocked"),
         ("dependency", "blocked", "task")),
        ("lent", r"^(?:lent|lend|receivable)\b",
         ("lent", "lend"), ("lent", "lend", "receivable")),
        ("collect", r"^(?:collect|collected)\b|"
         r"\b(?:repaid me|paid me back)\b",
         ("collect",), ("collect", "receivable")),
        ("respiratory", r"^(?:log\s+|record\s+)?(?:my\s+)?"
         r"(respiratory rate|breathing rate)\b",
         ("respiratory", "breathing"),
         ("respiratory", "breathing", "health", "log")),
        ("expected", r"^(?:expected income|expect)\b",
         ("expected",), ("expected", "income")),
        ("received", r"^received expected\b",
         ("received",), ("received", "expected")),
        ("hrv", r"^(?:log\s+|record\s+)?(?:my\s+)?"
         r"(hrv|heart rate variability)\b",
         ("hrv",), ("hrv", "health", "log")),
        ("minsources", r"^research\b[^.]*\b(?:needs|at least|"
         r"min(?:imum)? sources)\b",
         ("sources", "research"), ("sources", "research")),
        ("taskenergy", r"^task\s+.+\b(?:energy\s+"
         r"(?:low|medium|high)|(?:low|medium|high)\s+energy)\b",
         ("energy", "task"), ("energy", "task")),
        ("wishlist", r"^(?:wishlist|add to wishlist|drop wishlist|"
         r"remove wishlist)\b",
         ("wishlist",), ("wishlist",)),
        ("bought", r"^bought wishlist\b",
         ("bought", "buy", "spend", "wishlist"),
         ("bought", "buy", "spend", "wishlist")),
        ("restag", r"^research\b[^.]*\b(?:tag|untag)\b",
         ("tag",), ("tag",)),
        ("vo2", r"^(?:log\s+|record\s+)?(?:my\s+)?"
         r"(vo2 ?max)\b",
         ("vo2", "log", "health"),
         ("vo2", "health", "log")),
        ("taskloc", r"^task\s+.+\b(?:location|at)\s+"
         r"(?:home|office|errands|online|gym|school|clinic|"
         r"outdoors)\b",
         ("location",), ("location",)),
        ("installment", r"^installment\b",
         ("installment",), ("installment",)),
        ("paidinst", r"^(?:paid|pay) installment\b",
         ("pay", "paid", "installment"),
         ("pay", "paid", "installment")),
        ("resformat", r"^research\b[^.]*\b(?:format|clear format)\b",
         ("format",), ("format",)),
        ("bodyfat", r"^(?:log\s+|record\s+)?(?:my\s+)?"
         r"(body ?fat)\b",
         ("body", "fat", "log", "health"),
         ("fat", "body fat", "health", "log")),
        ("dropinst", r"^(?:drop|cancel|remove)\s+installment\b",
         ("installment", "drop", "cancel", "remove"),
         ("installment", "drop", "cancel", "remove")),
        ("refund", r"^refund\b", ("refund","money"), ("refund","money")),
        ("recvrefund", r"^received refund\b", ("received","refund","money"), ("received","refund","money")),
        ("droprefund", r"^(?:drop|cancel|remove)\s+refund\b", ("refund","drop","cancel","remove","money"), ("refund","drop","cancel","remove","money")),
        ("resaudience", r"^research\b[^.]*\b(?:audience|clear audience)\b", ("audience",), ("audience",)),
        ("muscle", r"^(?:log\s+|record\s+)?(?:my\s+)?muscle(?: mass)?\b", ("muscle","log","health"), ("muscle","health","log")),
        ("tasksize", r"^task\s+.+\b(?:size|clear size)\b", ("size",), ("size",)),
        ("cashback", r"^cashback\b", ("cashback","money"), ("cashback","money")),
        ("recvcashback", r"^received cashback\b", ("received","cashback","money"), ("received","cashback","money")),
        ("dropcashback", r"^(?:drop|cancel|remove)\s+cashback\b", ("cashback","drop","cancel","remove","money"), ("cashback","drop","cancel","remove","money")),
        ("reslanguage", r"^research\b[^.]*\b(?:language|clear language)\b", ("language",), ("language",)),
        ("waist", r"^(?:log\s+|record\s+)?(?:my\s+)?waist(?: circumference)?\b", ("waist","log","health"), ("waist","health","log")),
        ("taskimpact", r"^task\s+.+\b(?:impact|clear impact)\b", ("impact",), ("impact",)),
        ("reimbursement", r"^reimbursement\b", ("reimbursement","money"), ("reimbursement","money")),
        ("recvreimbursement", r"^received reimbursement\b", ("received","reimbursement","money"), ("received","reimbursement","money")),
        ("dropreimbursement", r"^(?:drop|cancel|remove)\s+reimbursement\b", ("reimbursement","drop","cancel","remove","money"), ("reimbursement","drop","cancel","remove","money")),
        ("resdepth", r"^research\b[^.]*\b(?:depth|clear depth)\b", ("depth",), ("depth",)),
        ("hip", r"^(?:log\s+|record\s+)?(?:my\s+)?hip(?: circumference)?\b", ("hip","log","health"), ("hip","health","log")),
        ("taskdifficulty", r"^task\s+.+\b(?:difficulty|clear difficulty)\b", ("difficulty",), ("difficulty",)),
        ("deposit", r"^deposit\b", ("deposit","money"), ("deposit","money")),
        ("recvdeposit", r"^received deposit\b", ("received","deposit","money"), ("received","deposit","money")),
        ("dropdeposit", r"^(?:drop|cancel|remove)\s+deposit\b", ("deposit","drop","cancel","remove","money"), ("deposit","drop","cancel","remove","money")),
        ("restone", r"^research\b[^.]*\b(?:tone|clear tone)\b", ("tone",), ("tone",)),
        ("chest", r"^(?:log\s+|record\s+)?(?:my\s+)?chest(?: circumference)?\b", ("chest","log","health"), ("chest","health","log")),
        ("taskcontext", r"^task\s+.+\b(?:context|clear context)\b", ("context",), ("context",)),
        ("advance", r"^advance\b", ("advance","money"), ("advance","money")),
        ("recvadvance", r"^received advance\b", ("received","advance","money"), ("received","advance","money")),
        ("dropadvance", r"^(?:drop|cancel|remove)\s+advance\b", ("advance","drop","cancel","remove","money"), ("advance","drop","cancel","remove","money")),
        ("resscope", r"^research\b[^.]*\b(?:scope|clear scope)\b", ("scope",), ("scope",)),
        ("neck", r"^(?:log\s+|record\s+)?(?:my\s+)?neck(?: circumference)?\b", ("neck","log","health"), ("neck","health","log")),
        ("taskurgency", r"^task\s+.+\b(?:urgency|clear urgency)\b", ("urgency",), ("urgency",)),
        ("grant", r"^grant\b", ("grant","money"), ("grant","money")),
        ("recvgrant", r"^received grant\b", ("received","grant","money"), ("received","grant","money")),
        ("dropgrant", r"^(?:drop|cancel|remove)\s+grant\b", ("grant","drop","cancel","remove","money"), ("grant","drop","cancel","remove","money")),
        ("resmethod", r"^research\b[^.]*\b(?:method|clear method)\b", ("method","research","clear"), ("method",)),
        ("calf", r"^(?:log\s+|record\s+)?(?:my\s+)?calf(?: circumference)?\b", ("calf","log","health"), ("calf","health","log")),
        ("taskwindow", r"^task\s+.+\b(?:window|clear window)\b", ("window","task","clear"), ("window",)),
        ("stipend", r"^stipend\b", ("stipend","money"), ("stipend","money")),
        ("recvstipend", r"^received stipend\b", ("received","stipend","money"), ("received","stipend","money")),
        ("dropstipend", r"^(?:drop|cancel|remove)\s+stipend\b", ("stipend","drop","cancel","remove","money"), ("stipend","drop","cancel","remove","money")),
        ("rescadence", r"^research\b[^.]*\b(?:cadence|clear cadence)\b", ("cadence","research","clear"), ("cadence",)),
        ("forearm", r"^(?:log\s+|record\s+)?(?:my\s+)?forearm(?: circumference)?\b", ("forearm","log","health"), ("forearm","health","log")),
        ("taskmode", r"^task\s+.+\b(?:mode|clear mode)\b", ("mode","task","clear"), ("mode",)),
        ("dividend", r"^dividend\b", ("dividend","money"), ("dividend","money")),
        ("recvdividend", r"^received dividend\b", ("received","dividend","money"), ("received","dividend","money")),
        ("dropdividend", r"^(?:drop|cancel|remove)\s+dividend\b", ("dividend","drop","cancel","remove","money"), ("dividend","drop","cancel","remove","money")),
        ("reshorizon", r"^research\b[^.]*\b(?:horizon|clear horizon)\b", ("horizon","research","clear"), ("horizon",)),
        ("thigh", r"^(?:log\s+|record\s+)?(?:my\s+)?thigh(?: circumference)?\b", ("thigh","log","health"), ("thigh","health","log")),
        ("tasksetting", r"^task\s+.+\b(?:setting|clear setting)\b", ("setting","task","clear"), ("setting",)),
        ("taskadd", r"^(?:add task|task)\b",
         ("task",), ("task",)),
        ("taskwait", r"^task\s+.+\b(?:waiting on|not waiting|"
         r"clear waiting)\b",
         ("waiting",), ("waiting",)),
        ("cleardep", r"\bclear dependency\b|\bremove dependency\b",
         ("clear", "dependency"), ("clear", "dependency",
                                   "research")),
        ("debt", r"^(?:add\s+)?debt\b",
         ("debt",), ("debt",)),
        ("repay", r"^(?:repay|pay down)\b",
         ("repay",), ("repay", "pay", "debt")),
        ("spo2", r"^(?:log\s+|record\s+)?(?:my\s+)?"
         r"(spo2|oxygen saturation|blood oxygen)\b",
         ("spo2", "oxygen"), ("spo2", "oxygen", "health", "log")),
        ("deadline", r"^task\s+.+\b(?:due|deadline)\b",
         ("deadline",), ("deadline", "schedule")),
        ("coding", r"^(?:code task|coding task|coding|write code|plan code)\b",
         ("coding", "code"), ("coding", "code")),
        ("design", r"^(?:design brief|design|redesign)\b",
         ("design",), ("design",)),
        ("research", r"^research\b|\blook up\b",
         ("research",), ("research",)),
        ("pause", r"^(pause|resume)\s+subscription\b",
         ("pause", "resume"), ("pause", "resume")),
        ("ship", r"\bship\b|pull request|\bpr\b",
         ("ship",), ("ship", "pull request", "pr")),
        ("run", r"\b(run|use|execute)\b.*\b(tool|organ|"
                r"[a-z]+_[a-z0-9_]+)\b",
         ("run", "use", "execute"), ("run", "use", "execute")),
    ]
    confirm_word = confirmed.split()[0] if confirmed.split() else ""
    for r in _rules_surface(me):
        rule = r["text"].lower()
        prohibitive = rule.startswith(("never ", "don't ", "do not ",
                                       "ask before", "ask me before"))
        if not prohibitive: continue
        if low.startswith("budget ") and (
                "budget" in rule or (
                    re.search(r"\b(spend|buy)\b", rule) and any(
                        re.search(r"\b" + re.escape(w) + r"\b",
                                  rule)
                        for w in re.findall(r"[a-z']+", low)[1:]
                        if w not in ("monthly", "per", "month")))):
            if confirm_word != "budget":
                return (f"Your standing rule says: {r['text']}. "
                        f"Say 'confirm budget …' to override once.")
        for cat, pat, words, rule_words in cats:
            if low.startswith(("forget ", "undo")) and \
                    cat != "forget":
                continue
            if "?" in low and cat in ("spo2", "debt", "repay",
                                      "deadline", "dependency",
                                      "cleardep", "blocks",
                                      "taskdep", "lent",
                                      "collect", "respiratory",
                                      "expected", "received",
                                      "hrv", "minsources",
                                      "taskenergy", "wishlist",
                                      "bought", "restag", "vo2",
                                      "taskloc", "installment",
                                      "paidinst", "resformat",
                                      "bodyfat", "taskwait", "dropinst", "taskadd", "refund","recvrefund","droprefund","resaudience","muscle","tasksize","cashback","recvcashback","dropcashback","reslanguage","waist","taskimpact","reimbursement","recvreimbursement","dropreimbursement","resdepth","hip","taskdifficulty","deposit","recvdeposit","dropdeposit","restone","chest","taskcontext","advance","recvadvance","dropadvance","resscope","neck","taskurgency","grant","recvgrant","dropgrant","resmethod","calf","taskwindow","stipend","recvstipend","dropstipend","rescadence","forearm","taskmode","dividend","recvdividend","dropdividend","reshorizon","thigh","tasksetting","coding","design"):
                continue
            relevant = any(re.search(r"\b" + re.escape(w) + r"\b", rule)
                           for w in rule_words)
            if cat == "debt" and re.search(
                    r"\b(repay|pay)\b", rule):
                relevant = False
            if cat == "dependency" and "clear" in rule:
                relevant = False
            if cat == "lent" and re.search(
                    r"\b(collect|collected)\b", rule) and not \
                    re.search(r"\b(lent|lend|receivable)\b", rule):
                relevant = False
            if cat == "expected" and re.search(
                    r"\breceived\b", rule) and not \
                    re.search(r"\bexpected\b", rule):
                relevant = False
            if cat == "received" and re.search(
                    r"\bexpected\b", rule) and not \
                    re.search(r"\breceived\b", rule):
                relevant = False
            if cat == "taskenergy" and "research" in rule and \
                    "task" not in rule and \
                    "energy" not in rule:
                relevant = False
            if cat == "wishlist" and re.search(
                    r"\b(bought|buy|spend)\b", rule) and not \
                    re.search(r"\bwishlist\b", rule):
                relevant = False
            if cat == "restag" and "research" in rule and \
                    "tag" not in rule:
                relevant = False
            if cat == "taskloc" and "task" in rule and \
                    "location" not in rule:
                relevant = False
            if cat == "installment" and re.search(
                    r"\b(pay|paid)\b", rule) and not \
                    re.search(r"\binstallment\b", rule):
                relevant = False
            if cat == "resformat" and "research" in rule and \
                    "format" not in rule:
                relevant = False
            if cat == "taskwait" and "task" in rule and \
                    "waiting" not in rule:
                relevant = False
            if cat == "dropinst" and re.search(
                    r"\b(pay|paid)\b", rule) and not re.search(
                    r"\b(installment|drop|cancel|remove)\b", rule):
                relevant = False
            if cat == "taskadd" and re.search(
                    r"\b(waiting|location|energy|deadline|blocked|"
                    r"dependency)\b", rule) and not re.search(
                    r"^never task\s*$", rule):
                relevant = False
            if cat in ("refund","recvrefund","droprefund"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "refund" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvrefund" and "received" in _verbs) or (cat=="droprefund" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvrefund" and "received" in _verbs: relevant=True
                if cat=="droprefund" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat in ("cashback","recvcashback","dropcashback"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "cashback" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvcashback" and "received" in _verbs) or (cat=="dropcashback" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvcashback" and "received" in _verbs: relevant=True
                if cat=="dropcashback" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat == "reslanguage" and "research" in rule and "language" not in rule: relevant=False
            if cat in ("reslanguage","taskimpact") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "taskimpact" and "task" in rule and "impact" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\bimpact\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "taskadd" and confirm_word in ("impact","size","waiting","location","energy","difficulty","urgency","window","mode","clear") and confirm_word in low: relevant=False
            if cat in ("reimbursement","recvreimbursement","dropreimbursement"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "reimbursement" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvreimbursement" and "received" in _verbs) or (cat=="dropreimbursement" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvreimbursement" and "received" in _verbs: relevant=True
                if cat=="dropreimbursement" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat == "resdepth" and "research" in rule and "depth" not in rule: relevant=False
            if cat in ("resdepth","taskdifficulty") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "taskdifficulty" and "task" in rule and "difficulty" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\bdifficulty\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "taskadd" and confirm_word in ("difficulty",) and confirm_word in low: relevant=False
            if cat in ("resdepth","taskdifficulty") and re.search(r"\bclear\b",rule) and "clear" in low and not any(w in rule for w in ("depth","difficulty")): relevant=True
            if cat in ("deposit","recvdeposit","dropdeposit"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "deposit" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvdeposit" and "received" in _verbs) or (cat=="dropdeposit" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvdeposit" and "received" in _verbs: relevant=True
                if cat=="dropdeposit" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat == "restone" and "research" in rule and "tone" not in rule: relevant=False
            if cat in ("restone","taskcontext") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "taskcontext" and "task" in rule and "context" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\bcontext\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "taskadd" and confirm_word in ("context",) and confirm_word in low: relevant=False
            if cat in ("restone","taskcontext") and re.search(r"\bclear\b",rule) and "clear" in low and not any(w in rule for w in ("tone","context")): relevant=True
            if cat in ("advance","recvadvance","dropadvance"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "advance" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvadvance" and "received" in _verbs) or (cat=="dropadvance" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvadvance" and "received" in _verbs: relevant=True
                if cat=="dropadvance" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat == "resscope" and "research" in rule and "scope" not in rule: relevant=False
            if cat in ("resscope","taskurgency") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "taskurgency" and "task" in rule and "urgency" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\burgency\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "taskadd" and confirm_word in ("urgency",) and confirm_word in low: relevant=False
            if cat in ("grant","recvgrant","dropgrant"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "grant" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvgrant" and "received" in _verbs) or (cat=="dropgrant" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvgrant" and "received" in _verbs: relevant=True
                if cat=="dropgrant" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat == "resmethod" and "research" in rule and "method" not in rule: relevant=False
            if cat in ("resmethod","taskwindow") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "taskwindow" and "task" in rule and "window" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\bwindow\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "taskadd" and confirm_word in ("window",) and confirm_word in low: relevant=False
            if cat in ("stipend","recvstipend","dropstipend"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "stipend" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvstipend" and "received" in _verbs) or (cat=="dropstipend" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvstipend" and "received" in _verbs: relevant=True
                if cat=="dropstipend" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat == "rescadence" and "research" in rule and "cadence" not in rule: relevant=False
            if cat in ("rescadence","taskmode") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "taskmode" and "task" in rule and "mode" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\bmode\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "taskadd" and confirm_word in ("mode",) and confirm_word in low: relevant=False
            if cat in ("dividend","recvdividend","dropdividend"):
                _verbs=set(re.findall(r"\b(received|drop|cancel|remove)\b",rule))
                if any(w in rule for w in ("refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend","installment","wishlist","expected")) and "dividend" not in rule: _verbs=set(); relevant=False
                if _verbs and not ((cat=="recvdividend" and "received" in _verbs) or (cat=="dropdividend" and _verbs & {"drop","cancel","remove"})):
                    relevant=False
                if cat=="recvdividend" and "received" in _verbs: relevant=True
                if cat=="dropdividend" and _verbs & {"drop","cancel","remove"}: relevant=True
            if cat == "reshorizon" and "research" in rule and "horizon" not in rule: relevant=False
            if cat in ("reshorizon","tasksetting") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "tasksetting" and "task" in rule and "setting" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\bsetting\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "taskadd" and confirm_word in ("setting",) and confirm_word in low: relevant=False
            if cat in ("reshorizon","tasksetting") and re.search(r"\bclear\b",rule) and "clear" in low and not any(w in rule for w in ("horizon","setting")): relevant=True
            if cat in ("rescadence","taskmode") and re.search(r"\bclear\b",rule) and "clear" in low and not any(w in rule for w in ("cadence","mode")): relevant=True
            if cat in ("resmethod","taskwindow") and re.search(r"\bclear\b",rule) and "clear" in low and not any(w in rule for w in ("method","window")): relevant=True
            if cat in ("resscope","taskurgency") and re.search(r"\bclear\b",rule) and "clear" in low and not any(w in rule for w in ("scope","urgency")): relevant=True
            if cat in ("resaudience","reslanguage","resdepth","restone","tasksize","taskimpact","taskdifficulty","taskcontext") and re.search(r"\bclear\b",rule) and "clear" in low and not any(w in rule for w in ("audience","language","depth","tone","size","impact","difficulty","context")): relevant=True
            if cat == "research" and any(w in rule for w in ("audience","language","format","tag","sources","depth","tone","scope","method","cadence","horizon")) and not any(w in low for w in ("audience","language","format","tag","sources","depth","tone","scope","method","cadence","horizon")): relevant=False
            if cat in ("coding", "design"):
                # Constraint rules (never gradients, always dark)
                # are honoured inside the artifact, not a block.
                # Only an action ban guards: never code/design,
                # ask before coding/design.
                relevant = bool(re.search(
                    r"(never|do not|don't) (write )?(code|coding|design)\b"
                    r"|ask (me )?before (coding|code|design)\b", rule))
            if cat == "resaudience" and "research" in rule and "audience" not in rule: relevant=False
            if cat in ("resaudience","tasksize","reslanguage","taskimpact","resdepth","taskdifficulty","restone","taskcontext","resscope","taskurgency","resmethod","taskwindow","rescadence","taskmode","reshorizon","tasksetting") and "clear" in rule and "clear" not in low: relevant=False
            if cat == "tasksize" and "task" in rule and "size" not in rule: relevant=False
            if cat == "taskadd" and re.search(r"\bsize\b",rule) and not re.search(r"^never task\s*$",rule): relevant=False
            if cat == "research" and confirm_word in ("format","audience","language","depth","tone","scope","method","cadence","horizon","clear") \
                    and re.search(r"\b"+confirm_word+r"\b", low):
                relevant = False
            if cat == "bodyfat" and re.search(
                    r"\b(fat|body)\b", rule) and \
                    confirm_word in ("log", "health") and \
                    re.search(r"\bbody ?fat\b", low):
                return (f"Your standing rule says: {r['text']}. "
                        "Say 'confirm body fat \u2026' to "
                        "override once.")
            if cat == "collect" and re.search(
                    r"\b(lent|lend)\b", rule) and not \
                    re.search(r"\b(collect|receivable)\b", rule):
                relevant = False
            if cat == "taskdep" and "research" in rule and \
                    "task" not in rule and \
                    "blocked" not in rule:
                relevant = False
            if cat in ("dependency", "blocks") and \
                    "task" in rule and "research" not in rule:
                relevant = False
            if "clear dependency" in low and \
                    "clear" not in rule and cat in (
                        "dependency", "blocks", "taskdep",
                        "cleardep"):
                relevant = False
            if cat == "birth" and not relevant and \
                    re.search(r"\b(tool|organ)s?\b", rule) and not \
                    re.search(r"\b(run|use|execute|ship|delete)\b", rule):
                relevant = True
            if cat == "run" and not relevant and \
                    re.search(r"\b(run|use|execute)\b.*\b(tool|organ)s?\b",
                              rule):
                relevant = True
            if relevant and re.search(pat, low):
                if confirm_word in words:
                    continue
                return (f"Your standing rule says: {r['text']}. Say "
                        f"'confirm {words[0]} …' to override once.")
    return None
def _undo_last(me, target="", scope=""):
    rows = _rows(me, "receipts")
    target = (target or "").strip().lower().strip(".")
    kind_words = {"task": "task", "reminder": "reminder", "note": "note",
                  "journal": "journal", "rule": "rule", "tool": "tool",
                  "birth": "tool", "daily": "daily", "money": "money",
                  "health": "health", "research": "research",
                  "plan": "life_plan", "goal": "money",
                  "snooze": "reminder_snooze",
                  "allocation": "money", "weekly": "life_plan",
                  "deallocation": "money", "prioritize": "task_priority",
                  "subscription": "money_sub", "defer": "task_defer",
                  "focus": "reminder_focus", "paid": "money",
                  "cancel": "money_sub", "budget": "money_budget",
                  "pause": "money_sub_pause",
                  "resume": "money_sub_pause",
                  "effort": "research_effort",
                  "estimate": "task_estimate",
                  "temperature": "health_temperature",
                  "medication": "health_medication",
                  "dependency": "research_dependency",
                  "capacity": "life_capacity",
                  "actual": "task_actual",
                  "caffeine": "health_caffeine",
                  "blood sugar": "health_blood_sugar",
                  "debt": "money_debt", "repay": "money_debt",
                  "repayment": "money_debt",
                  "spo2": "health_spo2", "oxygen": "health_spo2",
                  "deadline": "task_deadline",
                  "lent": "money_receivable",
                  "lend": "money_receivable",
                  "receivable": "money_receivable",
                  "collect": "money_receivable",
                  "collected": "money_receivable",
                  "respiratory": "health_respiratory",
                  "breathing": "health_respiratory",
                  "task dependency": "task_dependency",
                  "blocked": "task_dependency",
                  "expected": "money_expected",
                  "received": "money_expected",
                  "hrv": "health_hrv",
                  "task energy": "task_energy",
                  "min sources": "research_min_sources",
                  "sources": "research_min_sources",
                  "wishlist": "money_wishlist",
                  "bought": "money_wishlist",
                  "tag": "research_tag",
                  "vo2": "health_vo2",
                  "vo2 max": "health_vo2",
                  "vo2max": "health_vo2",
                  "task location": "task_location",
                  "location": "task_location",
                  "installment": "money_installment",
                  "research format": "research_format",
                  "format": "research_format",
                  "body fat": "health_body_fat",
                  "bodyfat": "health_body_fat",
                  "task waiting": "task_waiting",
                  "waiting": "task_waiting",
                  "refund": "money_refund",
                  "research audience": "research_audience",
                  "audience": "research_audience",
                  "muscle mass": "health_muscle",
                  "muscle": "health_muscle",
                  "task size": "task_size",
                  "size": "task_size",
                  "cashback": "money_cashback",
                  "research language": "research_language",
                  "language": "research_language",
                  "waist": "health_waist",
                  "task impact": "task_impact",
                  "impact": "task_impact",
                  "reimbursement": "money_reimbursement",
                  "research depth": "research_depth",
                  "depth": "research_depth",
                  "hip": "health_hip",
                  "task difficulty": "task_difficulty",
                  "difficulty": "task_difficulty",
                  "deposit": "money_deposit",
                  "research tone": "research_tone",
                  "tone": "research_tone",
                  "chest": "health_chest",
                  "task context": "task_context",
                  "context": "task_context",
                  "advance": "money_advance",
                  "research scope": "research_scope",
                  "scope": "research_scope",
                  "neck": "health_neck",
                  "task urgency": "task_urgency",
                  "urgency": "task_urgency",
                  "grant": "money_grant",
                  "research method": "research_method",
                  "method": "research_method",
                  "calf": "health_calf",
                  "task window": "task_window",
                  "window": "task_window",
                  "stipend": "money_stipend",
                  "research cadence": "research_cadence",
                  "cadence": "research_cadence",
                  "forearm": "health_forearm",
                  "task mode": "task_mode",
                  "mode": "task_mode",
                  "dividend": "money_dividend",
                  "research horizon": "research_horizon",
                  "horizon": "research_horizon",
                  "thigh": "health_thigh",
                  "task setting": "task_setting",
                  "setting": "task_setting",
                  "coding": "coding", "code": "coding",
                  "design": "design"}
    want_kind, explicit = "", target
    if "dividend" in target:
        want_kind="money_dividend"; explicit=re.sub(r"\b(received|drop|cancel|remove|dividend)\b","",explicit).strip()
    elif "stipend" in target:
        want_kind="money_stipend"; explicit=re.sub(r"\b(received|drop|cancel|remove|stipend)\b","",explicit).strip()
    elif "grant" in target:
        want_kind="money_grant"; explicit=re.sub(r"\b(received|drop|cancel|remove|grant)\b","",explicit).strip()
    elif "advance" in target:
        want_kind="money_advance"; explicit=re.sub(r"\b(received|drop|cancel|remove|advance)\b","",explicit).strip()
    elif "deposit" in target:
        want_kind="money_deposit"; explicit=re.sub(r"\b(received|drop|cancel|remove|deposit)\b","",explicit).strip()
    elif "reimbursement" in target:
        want_kind="money_reimbursement"; explicit=re.sub(r"\b(received|drop|cancel|remove|reimbursement)\b","",explicit).strip()
    elif "cashback" in target:
        want_kind="money_cashback"; explicit=re.sub(r"\b(received|drop|cancel|remove|cashback)\b","",explicit).strip()
    elif "refund" in target:
        want_kind="money_refund"; explicit=re.sub(r"\b(received|drop|cancel|remove|refund)\b","",explicit).strip()
    elif "task" in target and "waiting" in target:
        want_kind = "task_waiting"
        explicit = re.sub(r"\b(task|waiting)\b", "",
                          explicit).strip()
    if "task" in target and "location" in target:
        want_kind = "task_location"
        explicit = re.sub(r"\b(task|location)\b", "",
                          explicit).strip()
    if "task" in target and "energy" in target:
        want_kind = "task_energy"
        explicit = re.sub(r"\b(task|energy)\b", "",
                          explicit).strip()
    if "effort" in target and "research" in target:
        want_kind = "research_effort"
        explicit = re.sub(r"\b(effort|research)\b", "",
                          explicit).strip()
    if "snooze" in target and "research" in target:
        want_kind = "research_snooze"
        explicit = re.sub(r"\b(snooze|research)\b", "",
                          explicit).strip()
    for w, k in sorted(kind_words.items(),
                       key=lambda kv: -len(kv[0])):
        if not want_kind and re.search(r"\b" + w + r"\b", target):
            want_kind = k
            explicit = re.sub(r"\b" + w + r"\b", "", explicit).strip()
            break
    explicit = re.sub(r"^(the|my|that)\s+", "", explicit).strip()
    if want_kind in ("task_defer", "research_snooze",
                     "money_sub", "reminder_focus",
                     "money_budget", "money_sub_pause",
                     "research_effort", "task_estimate",
                     "research_dependency", "task_actual",
                     "task_dependency"):
        explicit = re.sub(
            r"\b(task|reminder|research|subscription|cancel|"
            r"defer|snooze|focus|budget|pause|resume|effort|"
            r"estimate|dependency|capacity|actual|caffeine)\b",
            "", explicit).strip()
    explicit = re.sub(r"\b(bill|goal)\b", "", explicit).strip()
    if want_kind in ("health_caffeine", "health_blood_sugar",
                     "health_temperature", "health_medication",
                     "life_capacity", "money_budget",
                     "research_dependency", "task_actual",
                     "health_spo2", "money_debt", "task_deadline",
                     "health_respiratory", "money_receivable",
                     "task_dependency", "money_expected",
                     "health_hrv", "research_min_sources",
                     "task_energy", "money_wishlist",
                     "research_tag", "health_vo2",
                     "task_location", "money_installment",
                     "research_format", "health_body_fat",
                     "task_waiting", "money_refund",
                     "research_audience", "health_muscle",
                     "task_size", "money_cashback",
                     "research_language", "health_waist",
                     "task_impact", "money_reimbursement",
                     "research_depth", "health_hip",
                     "task_difficulty", "money_deposit",
                     "research_tone", "health_chest",
                     "task_context", "money_advance",
                     "research_scope", "health_neck",
                     "task_urgency", "money_grant",
                     "research_method", "health_calf",
                     "task_window", "money_stipend",
                     "research_cadence", "health_forearm",
                     "task_mode", "money_dividend",
                     "research_horizon", "health_thigh",
                     "task_setting"):
        explicit = re.sub(
            r"\b(health|life|money|today|blood|sugar|task)\b", "",
            explicit).strip()
    if want_kind in ("money_wishlist", "research_tag",
                     "task_location", "money_installment",
                     "research_format", "task_waiting",
                     "money_refund", "research_audience",
                     "task_size", "money_cashback",
                     "research_language", "task_impact",
                     "money_reimbursement", "research_depth",
                     "task_difficulty", "money_deposit", "research_tone",
                     "task_context", "money_advance", "research_scope",
                     "task_urgency", "money_grant", "research_method",
                     "task_window", "money_stipend", "research_cadence",
                     "task_mode", "money_dividend", "research_horizon",
                     "task_setting"):
        explicit = re.sub(
            r"\b(wishlist|bought|drop|research|untag|"
            r"installment|paid|pay|format|waiting|refund|received|drop|cancel|remove|audience|size|cashback|language|impact|reimbursement|depth|difficulty|deposit|tone|context|advance|scope|urgency|grant|method|window|stipend|cadence|mode|dividend|horizon|setting)\b", "",
            explicit).strip()
        explicit = re.sub(r"\s+", " ", explicit).strip()
    for i in range(len(rows) - 1, -1, -1):
        rec = rows[i]
        if not isinstance(rec, dict) or \
                not isinstance(rec.get("undo"), dict) or \
                rec.get("seq") in _undone_seqs(me): continue
        core = {k: v for k, v in rec.items() if k != "hash"}
        if rec.get("hash") != sign(core):
            continue  # tampered/planted/legacy receipt never executes
        undo = rec["undo"]; kind = undo.get("kind")
        if want_kind == "health_temperature" and \
                rec.get("action") != "health.temperature": continue
        if want_kind == "health_caffeine" and \
                rec.get("action") != "health.caffeine": continue
        if want_kind == "health_blood_sugar" and \
                rec.get("action") != "health.blood_sugar": continue
        if want_kind == "health_spo2" and \
                rec.get("action") != "health.spo2": continue
        if want_kind == "money_debt" and target.split() and \
                target.split()[0] in ("repay", "repayment") and \
                rec.get("action") != "money.debt_payment": continue
        if want_kind == "health_respiratory" and \
                rec.get("action") != "health.respiratory_rate":
            continue
        if want_kind == "money_receivable" and target.split() \
                and target.split()[0] in ("collect",
                                          "collected") and \
                rec.get("action") != "money.receivable_payment":
            continue
        if want_kind == "money_receivable" and target.split() \
                and target.split()[0] in ("lent", "lend") and \
                rec.get("action") != "money.receivable":
            continue
        if want_kind == "health_hrv" and \
                rec.get("action") != "health.hrv": continue
        if want_kind == "money_expected" and target.split() \
                and target.split()[0] == "received" and \
                rec.get("action") != "money.expected_received":
            continue
        if want_kind == "money_expected" and target.split() \
                and target.split()[0] == "expected" and \
                rec.get("action") != "money.expected_income":
            continue
        if want_kind == "health_vo2" and \
                rec.get("action") != "health.vo2_max": continue
        if want_kind == "money_wishlist" and target.split() \
                and target.split()[0] == "bought" and \
                rec.get("action") != "money.wishlist_bought":
            continue
        if want_kind == "health_body_fat" and \
                rec.get("action") != "health.body_fat": continue
        if want_kind == "health_muscle" and rec.get("action") != "health.muscle_mass": continue
        if want_kind == "money_refund" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.refund_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "health_waist" and rec.get("action") != "health.waist": continue
        if want_kind == "money_cashback" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.cashback_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "health_hip" and rec.get("action") != "health.hip": continue
        if want_kind == "money_reimbursement" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.reimbursement_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "health_chest" and rec.get("action") != "health.chest": continue
        if want_kind == "money_deposit" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.deposit_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "health_neck" and rec.get("action") != "health.neck": continue
        if want_kind == "money_advance" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.advance_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "health_calf" and rec.get("action") != "health.calf": continue
        if want_kind == "money_grant" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.grant_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "health_forearm" and rec.get("action") != "health.forearm": continue
        if want_kind == "money_stipend" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.stipend_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "health_thigh" and rec.get("action") != "health.thigh": continue
        if want_kind == "money_dividend" and target.split() and target.split()[0] in ("received","drop","cancel","remove") and rec.get("action") != "money.dividend_" + ("received" if target.split()[0]=="received" else "drop"): continue
        if want_kind == "money_installment" and \
                target.split() and target.split()[0] in (
                    "paid", "pay") and \
                rec.get("action") != "money.installment_paid":
            continue
        if want_kind == "health_medication" and rec.get(
                "action") not in ("health.medication_taken",
                                  "health.medication_missed",
                                  "health.medication"): continue
        if want_kind == "money_sub_pause" and target.split() and \
                target.split()[0] in ("pause", "resume") and \
                rec.get("action") != "money.subscription_" + \
                target.split()[0]: continue
        text = undo.get("text", "")
        if not isinstance(text, str): continue
        if want_kind and kind != want_kind and not (
                want_kind == "task" and kind == "task_done") and not (
                want_kind == "money" and kind in (
                    "money_floor", "money_check", "money_rows")) and not (
                want_kind == "reminder" and kind in (
                    "reminder_snooze", "reminder_done")) and not (
                want_kind == "research" and kind in (
                    "research_cancel", "research_priority",
                    "research_brief", "research_effort")) and not (
                want_kind == "money" and kind in (
                    "money_rows_replace", "money_bill_paid")) and not (
                want_kind == "task" and kind == "task_priority") and not (
                want_kind == "task_priority" and kind == "task_priority") and not (
                want_kind == "task" and kind == "task_defer") and not (
                want_kind == "research" and kind == "research_snooze") and not (
                want_kind == "money_sub" and kind in (
                    "money_sub", "money_rows", "money_sub_pause")) and not (
                want_kind == "money" and kind in (
                    "money_budget", "money_sub_pause")) and not (
                want_kind == "task" and kind == "task_estimate") and not (
                want_kind == "reminder" and kind == "reminder_focus") and not (
                want_kind == "reminder_snooze"
                and kind == "research_snooze") and not (
                want_kind in ("health_temperature",
                              "health_medication",
                              "health_caffeine",
                              "health_blood_sugar",
                              "health_spo2",
                              "health_respiratory")
                and kind == "health") and not (
                want_kind == "research"
                and kind == "research_dependency") and not (
                want_kind == "task" and kind == "task_actual") and not (
                want_kind == "money" and kind == "money_debt") and not (
                want_kind == "money"
                and kind == "money_receivable") and not (
                want_kind == "task"
                and kind == "task_dependency") and not (
                want_kind == "task" and kind == "task_deadline") and not (
                want_kind == "money"
                and kind == "money_expected") and not (
                want_kind == "research"
                and kind == "research_min_sources") and not (
                want_kind == "task" and kind == "task_energy") and not (
                want_kind == "health_hrv" and kind == "health") and not (
                want_kind == "money"
                and kind == "money_wishlist") and not (
                want_kind == "research"
                and kind == "research_tag") and not (
                want_kind == "task"
                and kind == "task_location") and not (
                want_kind == "health_vo2" and kind == "health") and not (
                want_kind == "money"
                and kind == "money_installment") and not (
                want_kind == "research"
                and kind == "research_format") and not (
                want_kind == "task"
                and kind == "task_waiting") and not (
                want_kind == "money" and kind == "money_refund") and not (
                want_kind == "research" and kind == "research_audience") and not (
                want_kind == "task" and kind == "task_size") and not (
                want_kind == "money" and kind == "money_cashback") and not (
                want_kind == "research" and kind == "research_language") and not (
                want_kind == "task" and kind == "task_impact") and not (
                want_kind == "money" and kind == "money_reimbursement") and not (
                want_kind == "research" and kind == "research_depth") and not (
                want_kind == "task" and kind == "task_difficulty") and not (
                want_kind == "money" and kind == "money_dividend") and not (
                want_kind == "research" and kind == "research_horizon") and not (
                want_kind == "task" and kind == "task_setting") and not (
                want_kind == "health_thigh" and kind == "health") and not (
                want_kind == "money" and kind == "money_stipend") and not (
                want_kind == "research" and kind == "research_cadence") and not (
                want_kind == "task" and kind == "task_mode") and not (
                want_kind == "health_forearm" and kind == "health") and not (
                want_kind == "money" and kind == "money_grant") and not (
                want_kind == "research" and kind == "research_method") and not (
                want_kind == "task" and kind == "task_window") and not (
                want_kind == "health_calf" and kind == "health") and not (
                want_kind == "money" and kind == "money_advance") and not (
                want_kind == "research" and kind == "research_scope") and not (
                want_kind == "task" and kind == "task_urgency") and not (
                want_kind == "health_neck" and kind == "health") and not (
                want_kind == "money" and kind == "money_deposit") and not (
                want_kind == "research" and kind == "research_tone") and not (
                want_kind == "task" and kind == "task_context") and not (
                want_kind == "health_chest" and kind == "health") and not (
                want_kind == "health_hip" and kind == "health") and not (
                want_kind == "health_waist" and kind == "health") and not (
                want_kind == "health_muscle" and kind == "health") and not (
                want_kind == "health_body_fat"
                and kind == "health") and not (
                want_kind == "coding" and kind == "coding_drop"
                ) and not (
                want_kind == "design" and kind == "design_drop"):
            continue
        if explicit and explicit != text.lower() and \
                explicit not in text.lower() and \
                explicit not in str(rec.get("detail", "")).lower() and \
                explicit != str(undo.get("query", "")).lower() and \
                explicit != str(undo.get("value", "")).lower() and \
                explicit not in (str(rec.get("detail", "")).lower() + " " + str(undo.get("value", "")).lower()):
            continue  # explicit target must match this receipt
        if explicit and want_kind in ("money_debt",
                                      "money_receivable",
                                      "money_expected"):
            _det = str(rec.get("detail", "")).lower()
            _lab = re.sub(r"\s+\d+$", "", _det)
            if explicit not in (_lab, _det):
                continue  # qualified undo is exact, never substring
        if explicit and want_kind == "research_dependency":
            _det = str(rec.get("detail", "")).lower()
            _dep_name = _det.split(" depends on ")[0].split(
                " dependency cleared")[0]
            if explicit not in (_dep_name, _det):
                continue  # blocker name never qualifies dependent
        if explicit and want_kind == "health_spo2" and \
                explicit.replace(" ms", "").isdigit() and str(
                    rec.get("detail", "")).lower() != \
                f"spo2 {explicit}%":
            continue
        if explicit and want_kind == "health_respiratory" and \
                explicit.isdigit() and str(
                    rec.get("detail", "")).lower() != \
                f"respiratory rate {explicit}/min":
            continue
        if explicit and want_kind == "health_hrv" and \
                explicit.isdigit() and str(
                    rec.get("detail", "")).lower() != \
                f"hrv {explicit.replace(' ms', '')}ms":
            continue
        if explicit and want_kind == "task_energy" and \
                explicit != str(rec.get("detail", "")).lower():
            continue
        if explicit and want_kind == "research_min_sources":
            _det10 = str(rec.get("detail", "")).lower()
            _q10 = re.sub(r"\s+needs \d+ sources$", "", _det10)
            if explicit not in (_q10, _det10):
                continue
        if explicit and want_kind == "money_wishlist":
            _det11 = str(rec.get("detail", "")).lower()
            _lab11 = re.sub(r"\s+\d+$", "", _det11)
            if explicit not in (_lab11, _det11):
                continue
        if explicit and want_kind == "research_tag":
            _det11 = str(rec.get("detail", "")).lower()
            _q11 = re.sub(r"\s+(?:tag|untag) \S+$", "", _det11)
            if explicit not in (_q11, _det11):
                continue
        if explicit and want_kind == "health_vo2" and \
                explicit.isdigit() and str(
                    rec.get("detail", "")).lower() != \
                f"vo2 max {explicit}":
            continue
        if explicit and want_kind == "task_location" and \
                explicit != str(rec.get("detail", "")).lower():
            continue
        if explicit and want_kind == "money_installment":
            _det12 = str(rec.get("detail", "")).lower()
            _lab12 = re.sub(r"\s+\d+(?: \d+mo)?$", "", _det12)
            if explicit not in (_lab12, _det12):
                continue
        if explicit and want_kind == "research_format":
            _det12 = str(rec.get("detail", "")).lower()
            _q12 = re.sub(r"\s+format \S+$", "", _det12)
            if explicit not in (_q12, _det12):
                continue
        if explicit and want_kind == "health_body_fat":
            _e12 = explicit.replace("%", "").strip()
            try:
                _e12 = f"{float(_e12):g}"
            except Exception:
                pass
            if _e12.replace(".", "").isdigit() and str(
                    rec.get("detail", "")).lower() != \
                    f"body fat {_e12}%":
                continue
        if explicit and want_kind == "task_waiting" and \
                explicit != str(rec.get("detail", "")).lower():
            continue
        if explicit and want_kind == "money_refund":
            _det13=str(rec.get("detail","")).lower(); _lab13=re.sub(r"\s+\d+$","",_det13)
            if explicit not in (_lab13,_det13): continue
        if explicit and want_kind == "research_audience":
            _det13=str(rec.get("detail","")).lower(); _q13=re.sub(r"\s+audience \S+$","",_det13)
            if explicit not in (_q13,_det13,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_muscle":
            _e13=explicit.replace("kg","").strip()
            if _e13.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"muscle mass {float(_e13):g}kg": continue
        if explicit and want_kind == "task_size" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "money_cashback":
            _det14=str(rec.get("detail","")).lower(); _lab14=re.sub(r"\s+\d+$","",_det14)
            if explicit not in (_lab14,_det14): continue
        if explicit and want_kind == "research_language":
            _det14=str(rec.get("detail","")).lower(); _q14=re.sub(r"\s+language \S+$","",_det14)
            if explicit not in (_q14,_det14,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_waist":
            _e14=explicit.replace("cm","").strip()
            if _e14.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"waist {float(_e14):g}cm": continue
        if explicit and want_kind == "task_impact" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "money_reimbursement":
            _det15=str(rec.get("detail","")).lower(); _lab15=re.sub(r"\s+\d+$","",_det15)
            if explicit not in (_lab15,_det15): continue
        if explicit and want_kind == "research_depth":
            _det15=str(rec.get("detail","")).lower(); _q15=re.sub(r"\s+depth \S+$","",_det15)
            if explicit not in (_q15,_det15,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_hip":
            _e15=explicit.replace("cm","").strip()
            if _e15.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"hip {float(_e15):g}cm": continue
        if explicit and want_kind == "task_difficulty" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "money_deposit":
            _det16=str(rec.get("detail","")).lower(); _lab16=re.sub(r"\s+\d+$","",_det16)
            if explicit not in (_lab16,_det16): continue
        if explicit and want_kind == "research_tone":
            _det16=str(rec.get("detail","")).lower(); _q16=re.sub(r"\s+tone \S+$","",_det16)
            if explicit not in (_q16,_det16,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_chest":
            _e16=explicit.replace("cm","").strip()
            if _e16.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"chest {float(_e16):g}cm": continue
        if explicit and want_kind == "task_context" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "money_advance":
            _det17=str(rec.get("detail","")).lower(); _lab17=re.sub(r"\s+\d+$","",_det17)
            if explicit not in (_lab17,_det17): continue
        if explicit and want_kind == "research_scope":
            _det17=str(rec.get("detail","")).lower(); _q17=re.sub(r"\s+scope \S+$","",_det17)
            if explicit not in (_q17,_det17,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_neck":
            _e17=explicit.replace("cm","").strip()
            if _e17.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"neck {float(_e17):g}cm": continue
        if explicit and want_kind == "task_urgency" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "money_grant":
            _det17=str(rec.get("detail","")).lower(); _lab17=re.sub(r"\s+\d+$","",_det17)
            if explicit not in (_lab17,_det17): continue
        if explicit and want_kind == "research_method":
            _det17=str(rec.get("detail","")).lower(); _q17=re.sub(r"\s+method \S+$","",_det17)
            if explicit not in (_q17,_det17,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_calf":
            _e17=explicit.replace("cm","").strip()
            if _e17.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"calf {float(_e17):g}cm": continue
        if explicit and want_kind == "task_window" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "money_stipend":
            _det18=str(rec.get("detail","")).lower(); _lab18=re.sub(r"\s+\d+$","",_det18)
            if explicit not in (_lab18,_det18): continue
        if explicit and want_kind == "research_cadence":
            _det18=str(rec.get("detail","")).lower(); _q18=re.sub(r"\s+cadence \S+$","",_det18)
            if explicit not in (_q18,_det18,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_forearm":
            _e18=explicit.replace("cm","").strip()
            if _e18.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"forearm {float(_e18):g}cm": continue
        if explicit and want_kind == "task_mode" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "money_dividend":
            _det19=str(rec.get("detail","")).lower(); _lab19=re.sub(r"\s+\d+$","",_det19)
            if explicit not in (_lab19,_det19): continue
        if explicit and want_kind == "research_horizon":
            _det19=str(rec.get("detail","")).lower(); _q19=re.sub(r"\s+horizon \S+$","",_det19)
            if explicit not in (_q19,_det19,str(undo.get("query","")).lower(),str(undo.get("value","")).lower()): continue
        if explicit and want_kind == "health_thigh":
            _e19=explicit.replace("cm","").strip()
            if _e19.replace(".","",1).isdigit() and str(rec.get("detail","")).lower() != f"thigh {float(_e19):g}cm": continue
        if explicit and want_kind == "task_setting" and explicit != str(rec.get("detail","")).lower() and explicit != str(undo.get("value","")).lower() and explicit != (str(rec.get("detail","")).lower()+" "+str(undo.get("value","")).lower()).strip(): continue
        if explicit and want_kind == "tool" and explicit != text.lower():
            continue  # slug target is exact, never nearest-tool
        if kind in ("money", "health", "research", "money_bill_paid",
                    "research_brief", "research_priority",
                    "money_budget", "money_sub_pause",
                    "research_effort", "research_dependency",
                    "task_actual", "money_debt",
                    "task_deadline", "money_receivable",
                    "task_dependency", "money_expected",
                    "research_min_sources",
                    "task_energy", "money_wishlist",
                    "research_tag", "task_location",
                    "money_installment", "research_format",
                    "task_waiting", "money_refund",
                    "research_audience", "task_size",
                    "money_cashback", "research_language",
                    "task_impact", "money_reimbursement",
                    "research_depth", "task_difficulty", "money_deposit",
                    "research_tone", "task_context", "money_advance",
                    "research_scope", "task_urgency", "money_grant",
                    "research_method", "task_window", "money_stipend",
                    "research_cadence", "task_mode", "money_dividend",
                    "research_horizon", "task_setting") and not text:
            return ("Undo blocked: that receipt has no row id — "
                    "nothing changed, no nearest-row guess.")
        if kind in ("money_debt", "money_receivable") and \
                rec.get("action") in ("money.debt",
                                      "money.receivable"):
            _lab0 = re.sub(r"\s+\d+$", "",
                           str(rec.get("detail", "")).lower())
            _pay_kind = ("debt_payment" if kind == "money_debt"
                         else "receivable_payment")
            if any(r.get("kind") == _pay_kind and
                   str(r.get("label", "")).lower() == _lab0
                   for r in _rows(me, "money")):
                return ("Undo blocked: payments exist on that "
                        "— undo the payment first, nothing "
                        "changed, no orphan cash row.")
        if kind == "money_installment" and \
                rec.get("action") == "money.installment":
            _row12 = next((r for r in _rows(me, "money")
                           if r.get("id") == text), None)
            if _row12 and (_row12.get("paid_amount") or 0):
                return ("Undo blocked: payments exist on "
                        "that installment — undo the "
                        "payment first, nothing changed, "
                        "no orphan expense row.")
        if kind == "money_refund" and rec.get("action") == "money.refund":
            _row13 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row13 and (_row13.get("paid_amount") or 0):
                return ("Undo blocked: refund income exists on that refund — undo the received refund first, nothing changed, no orphan income row.")
        if kind == "money_cashback" and rec.get("action") == "money.cashback":
            _row14 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row14 and (_row14.get("paid_amount") or 0):
                return ("Undo blocked: cashback income exists on that cashback — undo the received cashback first, nothing changed, no orphan income row.")
        if kind == "money_reimbursement" and rec.get("action") == "money.reimbursement":
            _row15 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row15 and (_row15.get("paid_amount") or 0):
                return ("Undo blocked: reimbursement income exists on that reimbursement — undo the received reimbursement first, nothing changed, no orphan income row.")
        if kind == "money_deposit" and rec.get("action") == "money.deposit":
            _row16 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row16 and (_row16.get("paid_amount") or 0):
                return ("Undo blocked: deposit income exists on that deposit — undo the received deposit first, nothing changed, no orphan income row.")
        if kind == "money_advance" and rec.get("action") == "money.advance":
            _row17 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row17 and (_row17.get("paid_amount") or 0):
                return ("Undo blocked: advance income exists on that advance — undo the received advance first, nothing changed, no orphan income row.")
        if kind == "money_grant" and rec.get("action") == "money.grant":
            _row17 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row17 and (_row17.get("paid_amount") or 0):
                return ("Undo blocked: grant income exists on that grant — undo the received grant first, nothing changed, no orphan income row.")
        if kind == "money_stipend" and rec.get("action") == "money.stipend":
            _row18 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row18 and (_row18.get("paid_amount") or 0):
                return ("Undo blocked: stipend income exists on that stipend — undo the received stipend first, nothing changed, no orphan income row.")
        if kind == "money_dividend" and rec.get("action") == "money.dividend":
            _row19 = next((r for r in _rows(me, "money") if r.get("id") == text), None)
            if _row19 and (_row19.get("paid_amount") or 0):
                return ("Undo blocked: dividend income exists on that dividend — undo the received dividend first, nothing changed, no orphan income row.")
        if kind == "task_priority":
            _ord0 = undo.get("prev_order") or []
            _cur0 = [str(t.get("text", "")) for t in _rows(me, "tasks")
                     if isinstance(t, dict)]
            if not _ord0 or any(x not in _cur0 for x in _ord0):
                return ("Undo blocked: task list changed since "
                        "prioritize — order not restored, nothing "
                        "deleted.")
        done, residue = False, []
        if kind in ("task", "reminder", "note", "journal", "rule"):
            key = {"task": "tasks", "reminder": "reminders", "note": "notes",
                   "journal": "journal", "rule": "rules"}[kind]
            lst = _rows(me, key)
            for j in range(len(lst) - 1, -1, -1):
                if isinstance(lst[j], dict) and lst[j].get("text") == text:
                    del lst[j]; me[key] = lst; done = True
                    if kind == "reminder" and undo.get("health_id"):
                        me["health"] = [x for x in _rows(me, "health")
                                        if x.get("id")
                                        != undo["health_id"]]
                    break
        elif kind == "task_done":
            lst = _rows(me, "tasks")
            for j in range(len(lst) - 1, -1, -1):
                if isinstance(lst[j], dict) and lst[j].get("text") == text \
                        and lst[j].get("done"):
                    lst[j]["done"] = False; done = True; break
        elif kind == "tool":
            entry = next((t for t in _rows(me, "tools")
                          if t.get("slug") == text), None)
            if entry is None:
                continue  # never mutate a signed receipt
            if undo.get("incarnation") and \
                    entry.get("incarnation") != undo.get("incarnation"):
                continue  # stale receipt, newer incarnation untouched
            done, residue = _delete_born_tool(me, scope, text)
            if not done:
                return (f"Undo blocked: {text} files could not be "
                        f"removed ({', '.join(residue)} residue) — "
                        "registry kept so you can retry.")
        elif kind in ("coding_drop", "design_drop"):
            _key = kind.split("_")[0]
            _row18 = undo.get("row")
            if isinstance(_row18, dict) and not any(
                    r.get("id") == text for r in _rows(me, _key)):
                me[_key] = (_rows(me, _key) + [_row18])[-50:]
                done = True
        elif kind in ("money", "health", "research",
                      "coding", "design"):
            _key = {"money": "money", "health": "health",
                    "research": "research", "coding": "coding",
                    "design": "design"}[kind]
            _lst = _rows(me, _key)
            _keep = [r for r in _lst if r.get("id") != text]
            if len(_keep) < len(_lst):
                me[_key] = _keep; done = True
                if kind == "research":
                    me["facts"] = [f for f in _fact_list(me)
                                   if not _fact_text(f).startswith(
                                       "research: ")]
                if kind == "money" and undo.get("auto_paid"):
                    for _b in _rows(me, "money"):
                        if _b.get("id") in undo["auto_paid"]:
                            _b["paid"] = False
                if kind == "health" and undo.get("reminder"):
                    me["reminders"] = [
                        r for r in _rows(me, "reminders")
                        if r.get("text") != undo["reminder"]]
        elif kind == "reminder_snooze":
            for r in _rows(me, "reminders"):
                if r.get("text") == text:
                    r["due_at"] = undo.get("prev_due") or r["due_at"]
                    r["surfaced_at"] = undo.get("prev_surfaced") or 0
                    r["snoozes"] = undo.get("prev_snoozes") or 0
                    r["due_label"] = undo.get("prev_label") or ""
                    if "prev_anchor" in undo:
                        r["anchor"] = undo.get("prev_anchor") or 0
                    if "prev_anchor_day" in undo:
                        r["anchor_day"] = undo.get("prev_anchor_day") or 0
                    if "prev_anchor_month" in undo:
                        r["anchor_month"] = undo.get(
                            "prev_anchor_month") or 0
                    done = True; break
        elif kind == "reminder_done":
            _row = undo.get("row")
            if isinstance(_row, dict) and _row.get("text"):
                me["reminders"] = (_rows(me, "reminders") + [_row])[-100:]
                done = True
        elif kind == "money_rows":
            _rows_restore = undo.get("rows")
            if isinstance(_rows_restore, list) and _rows_restore:
                _lst = _rows(me, "money")
                for _item in sorted(
                        [x for x in _rows_restore
                         if isinstance(x, dict)],
                        key=lambda x: x.get("_idx", 0)):
                    _row = {k: v for k, v in _item.items()
                            if k != "_idx"}
                    _lst.insert(min(_item.get("_idx", len(_lst)),
                                    len(_lst)), _row)
                me["money"] = _lst[-200:]
                done = True
        elif kind == "research_cancel":
            _row = undo.get("row")
            if isinstance(_row, dict) and _row.get("query"):
                me["research"] = (_rows(me, "research") +
                                  [dict(_row)])[-50:]
                done = True
        elif kind == "money_rows_replace":
            _prev_rows = undo.get("rows")
            if isinstance(_prev_rows, list) and _prev_rows:
                _lst = _rows(me, "money")
                _ids = {x.get("id") for x in _prev_rows
                        if isinstance(x, dict)}
                _lst = [r for r in _lst if r.get("id") not in _ids]
                for _item in sorted(
                        [x for x in _prev_rows
                         if isinstance(x, dict)],
                        key=lambda x: x.get("_idx", 0)):
                    _row = {k: v for k, v in _item.items()
                            if k != "_idx"}
                    _lst.insert(min(_item.get("_idx", len(_lst)),
                                    len(_lst)), _row)
                me["money"] = _lst[-200:]; done = True
        elif kind == "money_bill_paid":
            for r in _rows(me, "money"):
                if r.get("id") == text:
                    r["paid"] = bool(undo.get("prev_paid"))
                    done = True; break
            if done and undo.get("expense_id"):
                me["money"] = [r for r in _rows(me, "money")
                               if r.get("id") != undo["expense_id"]]
        elif kind == "research_brief":
            for r in _rows(me, "research"):
                if r.get("id") == text:
                    r["brief"] = list(undo.get("prev_brief") or [])
                    if "prev_due_at" in undo:
                        r["due_at"] = undo.get("prev_due_at") or 0
                        r["due_label"] = undo.get("prev_due_label", "")
                    if "prev_priority" in undo:
                        r["priority"] = undo.get("prev_priority") or "normal"
                    done = True; break
        elif kind == "task_priority":
            _order = undo.get("prev_order") or []
            _cur = {str(t.get("text", "")): t
                    for t in _rows(me, "tasks")
                    if isinstance(t, dict)}
            if _order and all(x in _cur for x in _order):
                for t in _rows(me, "tasks"):
                    if str(t.get("text", "")) == text:
                        t["priority"] = undo.get("prev_priority", "")
                me["tasks"] = [_cur[x] for x in _order] + [
                    t for t in _rows(me, "tasks")
                    if str(t.get("text", "")) not in _order]
                done = True
        elif kind == "money_sub":
            _lst = _rows(me, "money")
            _keep = [r for r in _lst if r.get("id") != text]
            if len(_keep) < len(_lst):
                me["money"] = _keep; done = True
        elif kind == "reminder_focus":
            _lst = _rows(me, "reminders")
            for j in range(len(_lst) - 1, -1, -1):
                if _lst[j].get("text") == text:
                    del _lst[j]; me["reminders"] = _lst
                    done = True; break
        elif kind == "task_defer":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(t.get("text","")) == text:
                    t["deferred_until"] = undo.get("prev_until") or 0
                    t["deferred_label"] = undo.get("prev_label", "")
                    done = True; break
        elif kind == "research_snooze":
            for r in _rows(me, "research"):
                if r.get("id") == text:
                    r["due_at"] = undo.get("prev_due_at") or 0
                    r["due_label"] = undo.get("prev_due_label", "")
                    r["snoozes"] = undo.get("prev_snoozes") or 0
                    done = True; break
        elif kind == "research_priority":
            for r in _rows(me, "research"):
                if r.get("id") == text:
                    r["priority"] = undo.get("prev") or "normal"
                    done = True; break
        elif kind == "money_budget":
            _lst = _rows(me, "money")
            _keep = [r for r in _lst if r.get("id") != text]
            if len(_keep) < len(_lst):
                me["money"] = _keep; done = True
        elif kind == "money_sub_pause":
            for r in _rows(me, "money"):
                if r.get("id") == text:
                    r["paused"] = bool(undo.get("prev_paused"))
                    done = True; break
        elif kind == "research_effort":
            for r in _rows(me, "research"):
                if r.get("id") == text:
                    r["effort_minutes"] = undo.get("prev") or 0
                    done = True; break
        elif kind == "task_estimate":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(t.get("text", "")) == text:
                    t["estimate_minutes"] = undo.get("prev") or 0
                    done = True; break
        elif kind == "research_dependency":
            for r in _rows(me, "research"):
                if r.get("id") == text:
                    r["depends_on"] = undo.get("prev") or ""
                    done = True; break
        elif kind == "life_capacity":
            me["capacity_minutes"] = undo.get("prev") or 0
            done = True
        elif kind == "task_actual":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(t.get("text", "")) == text:
                    t["actual_minutes"] = undo.get("prev") or 0
                    done = True; break
        elif kind == "money_debt":
            _lst = _rows(me, "money")
            _keep = [r for r in _lst if r.get("id") != text
                     and r.get("id") != undo.get("expense_id")]
            if len(_keep) < len(_lst):
                me["money"] = _keep; done = True
        elif kind == "task_deadline":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(t.get("text", "")) == text:
                    t["deadline_at"] = undo.get("prev") or 0
                    t["deadline_label"] = undo.get("prev_label", "")
                    done = True; break
        elif kind == "money_receivable":
            _lst = _rows(me, "money")
            _keep = [r for r in _lst if r.get("id") != text
                     and r.get("id") != undo.get("expense_id")]
            if len(_keep) < len(_lst):
                me["money"] = _keep; done = True
        elif kind == "task_dependency":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(t.get("text", "")) == text:
                    t["depends_on"] = undo.get("prev") or ""
                    done = True; break
        elif kind == "money_expected":
            if rec.get("action") == "money.expected_received":
                _lst = [r for r in _rows(me, "money")
                        if r.get("id") != undo.get("income_id")]
                _row10 = undo.get("row")
                if isinstance(_row10, dict) and _row10.get("id"):
                    _ex10 = next((r for r in _lst
                                  if r.get("id")
                                  == _row10["id"]), None)
                    if _ex10 is not None:
                        _ex10["amount"] = _row10.get(
                            "amount") or _ex10["amount"]
                    else:
                        _lst.append(dict(_row10))
                    me["money"] = _lst[-200:]; done = True
            else:
                _lst = _rows(me, "money")
                _keep = [r for r in _lst if r.get("id") != text]
                if len(_keep) < len(_lst):
                    me["money"] = _keep; done = True
        elif kind == "research_min_sources":
            for r in _rows(me, "research"):
                if r.get("id") == text:
                    r["min_sources"] = undo.get("prev") or 0
                    done = True; break
        elif kind == "task_energy":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(
                        t.get("text", "")) == text:
                    t["energy_level"] = undo.get("prev") or ""
                    done = True; break
        elif kind == "money_wishlist":
            if rec.get("action") in ("money.wishlist_drop",
                                     "money.wishlist_bought"):
                _row11 = undo.get("row")
                _lst = [r for r in _rows(me, "money")
                        if r.get("id")
                        != undo.get("expense_id")]
                if isinstance(_row11, dict) and _row11.get("id"):
                    if any(r.get("kind") == "wishlist"
                           and str(r.get("label", "")).lower()
                           == str(_row11.get("label", ""))
                           .lower()
                           and r.get("amount")
                           == _row11.get("amount")
                           for r in _lst):
                        me["money"] = _lst; done = True
                    elif len(_lst) >= 200:
                        return ("Undo blocked: money ledger "
                                "cap (200) — restoring would "
                                "evict a row, nothing changed, "
                                "forget first.")
                    else:
                        _lst.append(dict(_row11))
                        me["money"] = _lst; done = True
            else:
                _lst = _rows(me, "money")
                _keep = [r for r in _lst if r.get("id") != text]
                if len(_keep) < len(_lst):
                    me["money"] = _keep; done = True
        elif kind == "research_tag":
            for r in _rows(me, "research"):
                if r.get("id") == text:
                    r["tags"] = list(undo.get("prev") or [])
                    done = True; break
        elif kind == "task_location":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(
                        t.get("text", "")) == text:
                    t["location"] = undo.get("prev") or ""
                    done = True; break
        elif kind == "money_installment":
            if rec.get("action") == "money.installment_paid":
                _lst = [r for r in _rows(me, "money")
                        if r.get("id")
                        != undo.get("expense_id")]
                for r in _lst:
                    if r.get("id") == text:
                        r["paid_amount"] = undo.get(
                            "prev_paid") or 0
                        me["money"] = _lst; done = True
                        break
            elif rec.get("action") == "money.installment_drop":
                _row12 = undo.get("row")
                if isinstance(_row12, dict) \
                        and _row12.get("id") and not any(
                            r.get("id") == _row12["id"]
                            for r in _rows(me, "money")):
                    if len(_rows(me, "money")) < 200:
                        me["money"] = (_rows(me, "money")
                                       + [dict(_row12)])
                        done = True
            else:
                _lst = _rows(me, "money")
                _keep = [r for r in _lst if r.get("id") != text]
                if len(_keep) < len(_lst):
                    me["money"] = _keep; done = True
        elif kind == "research_format":
            for r in _rows(me, "research"):
                if r.get("id") == text or (
                        undo.get("query") and r.get("query")
                        == undo.get("query")):
                    r["format"] = undo.get("prev") or ""
                    done = True; break
            if not done:
                return ("Undo blocked: that research row is "
                        "gone \u2014 its format receipt is dead, "
                        "older formats untouched.")
        elif kind == "task_waiting":
            for t in _rows(me, "tasks"):
                if isinstance(t, dict) and str(
                        t.get("text", "")) == text:
                    t["waiting_on"] = undo.get("prev") or ""
                    done = True; break
        elif kind == "money_refund":
            if rec.get("action") == "money.refund_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that refund is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.refund_drop":
                _row13=undo.get("row")
                if isinstance(_row13,dict) and any(r.get("kind")=="refund" and r.get("label","").lower()==str(_row13.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active refund with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row13,dict) and _row13.get("id") and not any(r.get("id")==_row13["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row13)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_audience":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    r["audience"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its audience receipt is dead, older audiences untouched.")
        elif kind == "task_size":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    t["size"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its size receipt is dead, older sizes untouched.")
        elif kind == "money_cashback":
            if rec.get("action") == "money.cashback_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that cashback is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.cashback_drop":
                _row14=undo.get("row")
                if isinstance(_row14,dict) and any(r.get("kind")=="cashback" and r.get("label","").lower()==str(_row14.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active cashback with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row14,dict) and _row14.get("id") and not any(r.get("id")==_row14["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row14)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_language":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    r["language"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its language receipt is dead, older languages untouched.")
        elif kind == "task_impact":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    t["impact"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its impact receipt is dead, older impacts untouched.")
        elif kind == "money_reimbursement":
            if rec.get("action") == "money.reimbursement_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that reimbursement is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.reimbursement_drop":
                _row15=undo.get("row")
                if isinstance(_row15,dict) and any(r.get("kind")=="reimbursement" and r.get("label","").lower()==str(_row15.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active reimbursement with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row15,dict) and _row15.get("id") and not any(r.get("id")==_row15["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row15)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_depth":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    r["depth"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its depth receipt is dead, older depths untouched.")
        elif kind == "task_difficulty":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    t["difficulty"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its difficulty receipt is dead, older difficultys untouched.")
        elif kind == "money_deposit":
            if rec.get("action") == "money.deposit_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that deposit is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.deposit_drop":
                _row16=undo.get("row")
                if isinstance(_row16,dict) and any(r.get("kind")=="deposit" and r.get("label","").lower()==str(_row16.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active deposit with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row16,dict) and _row16.get("id") and not any(r.get("id")==_row16["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row16)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_tone":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    if (r.get("tone") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer tone is set on that research \u2014 undo the latest tone first, nothing changed.")
                    r["tone"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its tone receipt is dead, older tones untouched.")
        elif kind == "task_context":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    if (t.get("context") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer context is set on that task \u2014 undo the latest context first, nothing changed.")
                    t["context"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its context receipt is dead, older contexts untouched.")
        elif kind == "money_advance":
            if rec.get("action") == "money.advance_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that advance is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.advance_drop":
                _row17=undo.get("row")
                if isinstance(_row17,dict) and any(r.get("kind")=="advance" and r.get("label","").lower()==str(_row17.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active advance with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row17,dict) and _row17.get("id") and not any(r.get("id")==_row17["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row17)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_scope":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    if (r.get("scope") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer scope is set on that research \u2014 undo the latest scope first, nothing changed.")
                    r["scope"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its scope receipt is dead, older scopes untouched.")
        elif kind == "task_urgency":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    if (t.get("urgency") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer urgency is set on that task \u2014 undo the latest urgency first, nothing changed.")
                    t["urgency"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its urgency receipt is dead, older urgencys untouched.")
        elif kind == "money_grant":
            if rec.get("action") == "money.grant_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that grant is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.grant_drop":
                _row17=undo.get("row")
                if isinstance(_row17,dict) and any(r.get("kind")=="grant" and r.get("label","").lower()==str(_row17.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active grant with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row17,dict) and _row17.get("id") and not any(r.get("id")==_row17["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row17)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_method":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    if (r.get("method") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer method is set on that research \u2014 undo the latest method first, nothing changed.")
                    r["method"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its method receipt is dead, older methods untouched.")
        elif kind == "task_window":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    if (t.get("window") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer window is set on that task \u2014 undo the latest window first, nothing changed.")
                    t["window"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its window receipt is dead, older windows untouched.")
        elif kind == "money_stipend":
            if rec.get("action") == "money.stipend_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that stipend is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.stipend_drop":
                _row18=undo.get("row")
                if isinstance(_row18,dict) and any(r.get("kind")=="stipend" and r.get("label","").lower()==str(_row18.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active stipend with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row18,dict) and _row18.get("id") and not any(r.get("id")==_row18["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row18)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_cadence":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    if (r.get("cadence") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer cadence is set on that research \u2014 undo the latest cadence first, nothing changed.")
                    r["cadence"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its cadence receipt is dead, older cadences untouched.")
        elif kind == "task_mode":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    if (t.get("mode") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer mode is set on that task \u2014 undo the latest mode first, nothing changed.")
                    t["mode"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its mode receipt is dead, older modes untouched.")
        elif kind == "money_dividend":
            if rec.get("action") == "money.dividend_received":
                if not any(r.get("id")==text for r in _rows(me,"money")):
                    return ("Undo blocked: that dividend is dropped or gone \u2014 undo the drop first, then undo received; nothing changed, no orphan paid amount.")
                _lst=[r for r in _rows(me,"money") if r.get("id") != undo.get("income_id")]
                _found=False
                for r in _lst:
                    if r.get("id")==text:
                        r["paid_amount"]=max(0,(r.get("paid_amount") or 0)-next((x.get("amount") or 0 for x in _rows(me,"money") if x.get("id")==undo.get("income_id")),0)); _found=True; break
                if _found or len(_lst)<len(_rows(me,"money")):
                    me["money"]=_lst; done=True
            elif rec.get("action") == "money.dividend_drop":
                _row18=undo.get("row")
                if isinstance(_row18,dict) and any(r.get("kind")=="dividend" and r.get("label","").lower()==str(_row18.get("label","")).lower() and (r.get("paid_amount") or 0)<(r.get("amount") or 0) for r in _rows(me,"money")):
                    return ("Undo blocked: an active dividend with that label exists — drop or finish it first, nothing changed.")
                if isinstance(_row18,dict) and _row18.get("id") and not any(r.get("id")==_row18["id"] for r in _rows(me,"money")):
                    if len(_rows(me,"money"))>=200:
                        return ("Undo blocked: money ledger cap (200) — forget first, drop-restore not half-done, older receipts untouched.")
                    me["money"]=_rows(me,"money")+[dict(_row18)]; done=True
            else:
                _lst=_rows(me,"money"); _keep=[r for r in _lst if r.get("id")!=text]
                if len(_keep)<len(_lst): me["money"]=_keep; done=True
        elif kind == "research_horizon":
            for r in _rows(me,"research"):
                if r.get("id")==text:
                    if (r.get("horizon") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer horizon is set on that research \u2014 undo the latest horizon first, nothing changed.")
                    r["horizon"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that research row is gone \u2014 its horizon receipt is dead, older horizons untouched.")
        elif kind == "task_setting":
            for t in _rows(me,"tasks"):
                if isinstance(t,dict) and str(t.get("text",""))==text:
                    if (t.get("setting") or "") != (undo.get("value") or ""):
                        return ("Undo blocked: a newer setting is set on that task \u2014 undo the latest setting first, nothing changed.")
                    t["setting"]=undo.get("prev") or ""; done=True; break
            if not done:
                return ("Undo blocked: that task is gone \u2014 its setting receipt is dead, older settings untouched.")
        elif kind == "money_floor":
            me["money_floor"] = undo.get("prev") or 0; done = True
        elif kind == "money_check":
            done = True  # check changed nothing; named undone
        elif kind == "life_plan":
            _prev = me.get("life_plan_prev") or []
            if not _prev: done = True
            _cur = {str(t.get("text", "")): t
                    for t in _rows(me, "tasks") if isinstance(t, dict)}
            if _prev and all(x in _cur for x in _prev):
                me["tasks"] = [_cur[x] for x in _prev] + \
                    [t for t in _rows(me, "tasks")
                     if str(t.get("text", "")) not in _prev]
                done = True
        elif kind == "daily":
            w = me["wallet"]
            if w.get("last_daily") == undo.get("date"):
                w["balance"] -= 2500; w["last_daily"] = ""; done = True
        if done:
            _add_receipt(me, "undo", f"undid {rec.get('action')}: {text}",
                         undoes_seq=rec.get("seq"))
            out = f"Undone: {rec.get('action')} — {text}"
            if kind == "tool" and any(
                    isinstance(r, dict) and r.get("action") == "tool.ship"
                    and text in str(r.get("detail", ""))
                    for r in _rows(me, "receipts")):
                out += (" (disk tool deleted; shipped PR is not "
                        "undone — close it on GitHub)")
            if residue:
                out += f" (residue: {', '.join(residue)})"
            return out
    return None
def _learn_identity(me, text):
    """Learn one identity field, superseding the prior value for that
    field only; old value moves to fact_history, never recalled current."""
    for field, pat in _IDENTITY_PATTERNS:
        m = pat.match(text.strip().rstrip("."))
        if not m: continue
        new = re.split(r"\s+and\s+(?:i\s|my\s)", m.group(1).strip(),
                       flags=re.I)[0].strip()
        if field == "name" and new.lower() in ("maybe", "later", "you"):
            return None
        if len(new) > 60 or (field == "currency" and not
                re.fullmatch(r"[A-Za-z]{3}|[₦$€£]", new)) or \
                (field == "language" and not
                 re.fullmatch(r"[A-Za-z][A-Za-z \-]{1,29}", new)):
            return (field + "-invalid", None, new)
        if field == "timezone":
            try:
                from zoneinfo import ZoneInfo; ZoneInfo(new)
            except Exception: return ("timezone-invalid", None, new)
        old = me.setdefault("identity", {}).get(field)
        if old == new: return (field, old, new)
        if old is not None:
            me.setdefault("fact_history", []).append(
                {"field": field, "was": old, "now": new, "t": _stamp()})
            me["fact_history"] = me["fact_history"][-100:]
        me["identity"][field] = new
        me["onboard_skipped"] = [x for x in
            (me.get("onboard_skipped") or []) if x != field]
        me.setdefault("identity_since", {})[field] = _stamp()
        return (field, old, new)
    return None
def _local_now(me):
    tz = (me.get("identity") or {}).get("timezone")
    if tz:
        try:
            from zoneinfo import ZoneInfo
            return _now().astimezone(ZoneInfo(tz)), tz
        except Exception: pass
    return _now(), "UTC (teach me: 'my timezone is Africa/Lagos')"
def load_home():
    try:
        with open(HOME_FILE, encoding="utf-8") as f: d = json.load(f)
        if isinstance(d, dict): return d
    except ValueError:
        try: os.replace(HOME_FILE, HOME_FILE + ".corrupt-" +
                        _now().strftime("%Y%m%d%H%M%S"))
        except OSError: pass
    except OSError: pass
    return {"scopes":{}}
def save_home(d):
    tmp = HOME_FILE + ".tmp"
    with open(tmp,"w",encoding="utf-8") as f: json.dump(d,f,ensure_ascii=False)
    os.replace(tmp, HOME_FILE)
def _session_sig(token):
    return hmac.new(_RECEIPT_KEY, ("guest-session:"+token).encode(),
                    hashlib.sha256).hexdigest()[:32]
def _signed_session(scope):
    if not scope.startswith("guest:"): return ""
    token = scope.split(":",1)[1]
    return token + "." + _session_sig(token)
def scope_of(session, owner_key):
    auth = globals().get("_key_authorized")
    if auth and auth(owner_key): return "owner", True
    if OWNER_KEY and isinstance(owner_key,str) and owner_key and \
            hmac.compare_digest(owner_key.encode(), OWNER_KEY.encode()): return "owner", True
    # Guest homes are server-issued only: a client-chosen/guessable
    # session id (e.g. "judge123") must never open another member's
    # home, so only our HMAC-signed token is honoured; anything else
    # gets a fresh unguessable home, returned in state.session.
    raw = str(session or "")
    token, dot, sig = raw.rpartition(".")
    if dot and re.fullmatch(r"[A-Za-z0-9_-]{16,64}", token) and \
            hmac.compare_digest(sig, _session_sig(token)):
        return "guest:"+token, False
    return "guest:"+secrets.token_urlsafe(18), False
def _now(): return datetime.datetime.now(datetime.timezone.utc)
def _stamp(): return _now().strftime("%Y-%m-%d %H:%M UTC")
def fetch_json(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent":"devon-personal"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(500_000).decode("utf-8"))
def tool_weather(place):
    g = fetch_json("https://geocoding-api.open-meteo.com/v1/search?count=1&name="
                   + urllib.parse.quote(place))
    if not g.get("results"): return f"I couldn't find '{place}' on the map."
    r0 = g["results"][0]
    w = fetch_json("https://api.open-meteo.com/v1/forecast?current="
                   "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
                   f"&latitude={r0['latitude']}&longitude={r0['longitude']}")
    c = w["current"]
    codes={0:"clear sky",1:"mostly clear",2:"partly cloudy",3:"overcast",
           45:"fog",51:"light drizzle",61:"rain",63:"rain",65:"heavy rain",
           80:"rain showers",95:"thunderstorm"}
    return (f"{r0['name']}, {r0.get('country','')}: {c['temperature_2m']}°C, "
            f"{codes.get(c['weather_code'],'code '+str(c['weather_code']))}, "
            f"humidity {c['relative_humidity_2m']}%, wind {c['wind_speed_10m']} km/h. "
            f"(Open-Meteo, live)")
def tool_news():
    d = fetch_json("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=5")
    lines = [f"• {h['title']} ({h.get('points',0)} pts)" for h in d["hits"]]
    return "Top of Hacker News right now:\n" + "\n".join(lines)
def tool_github(kind, owner):
    if kind == "prs":
        prs = gh(f"/repos/{SHIP_REPO}/pulls?state=open&per_page=5")
        if not prs: return "No open PRs on devon-canary."
        return "Open PRs:\n" + "\n".join(
            f"• #{x['number']} {x['title']} — {x['html_url']}" for x in prs)
    if kind == "issues":
        repos = gh("/user/repos?sort=updated&per_page=5")
        if not owner: repos = [r for r in repos if not r.get("private")]
        out=[]
        for r in repos[:3]:
            iss = gh(f"/repos/{r['full_name']}/issues?state=open&per_page=3")
            out += [f"• {r['full_name']} #{i['number']} {i['title']}" for i in iss]
        return "Open issues:\n" + ("\n".join(out) if out else "none on your recent repos 🎉")
    user = gh("/user"); repos = gh("/user/repos?sort=updated&per_page=6")
    if not owner: repos = [r for r in repos if not r.get("private")]
    return (f"GitHub @{user.get('login')} — {user.get('public_repos')} public repos. "
            "Most recent:\n" + "\n".join(
            f"• {r['full_name']} (updated {str(r.get('updated_at'))[:10]})"
            for r in repos))
def tool_calc(expr):
    tree = ast.parse(expr, mode="eval")
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value,(int,float)): return n.value
        if isinstance(n, ast.BinOp):
            a,b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 64 or abs(a) > 1e6):
                raise ValueError("pow too large")
            out = {ast.Add:a+b,ast.Sub:a-b,ast.Mult:a*b,ast.Div:a/b,
                    ast.Pow:a**b,ast.Mod:a%b}[type(n.op)]
            if abs(out) > 1e18: raise ValueError("result too large")
            return out
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub): return -ev(n.operand)
        raise ValueError("bad expr")
    return f"{expr} = {ev(tree)}"
def _learn_identity_multi(me, text):
    """Compound onboarding in one messy sentence: learn every named
    field, superseding per field. Returns [(field,old,new)] or None
    when fewer than two fields are named (single-field path owns it)."""
    pats = [
        ("name", r"(?:my name is|call me)\s+([^,;.]+?)(?=\s*(?:,|;|\band\b|$))"),
        ("city", r"i live in\s+([^,;.]+?)(?=\s*(?:,|;|\band\b|$))"),
        ("timezone", r"my timezone is\s+([^,;.\s]+)"),
        ("language", r"my language is\s+([^,;.]+?)(?=\s*(?:,|;|\band\b|$))"),
        ("pronouns", r"my pronouns are\s+([^,;.]+?)(?=\s*(?:,|;|\band\b|$))"),
        ("currency", r"my currency is\s+([^,;.]+?)(?=\s*(?:,|;|\band\b|$))")]
    if "?" in text or re.match(
            r"(?i)(note|add task|task|todo|journal|remind|remember|"
            r"send|email|post|comment|pay|book|buy|delete|forget|"
            r"birth|build|make|create|never|always|don't|rule)\b",
            text.strip()) or re.search(
            r"(?i)\b(said|told me|what if|not my|isn't|is not|"
            r"my sister|my brother|my friend)\b", text):
        return None
    found, dupes = [], []
    for field, pat in pats:
        if len(re.findall(pat, text, re.I)) > 1:
            dupes.append(field)
        m = re.search(pat, text, re.I)
        if m: found.append((field, m.group(1).strip()))
    if len(found) < 2: return None
    out = []
    for field in dupes:
        out.append((field + "-duplicate", None, field))
    for field, val in found:
        phrase = {"name": f"my name is {val}",
                  "city": f"i live in {val}",
                  "timezone": f"my timezone is {val}",
                  "language": f"my language is {val}",
                  "pronouns": f"my pronouns are {val}",
                  "currency": f"my currency is {val}"}[field]
        ident = _learn_identity(me, phrase)
        if ident: out.append(ident)
    return out or None
HELP = ("I'm Devon — I live on this Sprite and I remember you between visits. Try:\n"
 "• remember that my sister's birthday is in June\n"
 "• what do you know about me? · why do you know my city? · forget my city\n"
 "• add task: pull GoldenSwing and restart\n"
 "• remind me to drink water tomorrow\n"
 "• note: Septorch floor is the benchmark\n"
 "• journal: shipped the personal rebuild today\n"
 "• brief me  ·  run my morning now  ·  undo  ·  weather in Ikere-Ekiti  ·  news  ·  time\n"
 "• no — rent is the 3rd, and never comment without asking (correction + standing rule)\n"
 "• my repos / open issues / open PRs  (live via GitHub connector)\n"
 "• wallet  ·  daily  ·  slots 500  ·  flip\n"
 "• calc 15% of 240000 → calc 0.15*240000\n"
 "• birth a tool that flags stale repos — born into your home on disk, tested, run now\n"
 "• my tools · run tool repo_health_30d · delete tool repo_health_30d\n"
 "• start onboarding (name/city/timezone/language/pronouns/currency; 'skip' moves on)\n"
 "• judge run (guided first-run beats, earned from real state) · reset my demo (guest only)\n"
 "• doors: code task: build a python cli that … · show coding artifact · design brief: landing page, dark, no gradients · show design spec · research … (named unavailable until source door granted) · money balance 120000 · bill rent 80000 due 3rd · can I afford keyboard 45000 · slept 5 hours · my money/health/research · plan my day · save 200000 for laptop · snooze reminder 1 hour · remind me to take medication every day at 8am · allocate 30000 to laptop · energy 3/10 · weekly review · cancel research X · move reminder call mum to tomorrow · deallocate 10000 from laptop · mark bill rent paid · research X by friday · research brief for X add only primary sources · weight 70kg · knee pain 7/10 · remind me passport renewal every year · prioritize task ship fix · subscription netflix 4500 monthly due 5th · cancel subscription netflix · snooze research X until tomorrow · defer task ship fix to tomorrow · focus block 90 minutes tomorrow · blood pressure 120/80 · resting heart rate 58 · budget food 20000 monthly · pause subscription netflix · research X effort 90 minutes · temperature 37.5 · took my medication · task ship fix takes 45 minutes · capacity today 4 hours · task ship fix took 30 minutes · caffeine 200mg · blood sugar 95 · research X depends on Y · debt card 50000 · repay debt card 10000 · spo2 98 · task ship fix due tomorrow · research X clear dependency · lent ada 20000 · collect ada 5000 · respiratory rate 16 · task alpha depends on beta · research X blocks Y · expected income bonus 50000 on friday · received expected bonus · research solar needs 3 sources · hrv 65 · task alpha energy low · wishlist keyboard 45000 · bought wishlist keyboard · research solar tag finance · vo2 max 42 · task alpha at errands · installment phone 60000 6 months · paid installment phone · research solar format table · body fat 18 · task alpha waiting on ada · refund keyboard 45000 · received refund keyboard · research solar audience investors · muscle mass 32kg · task alpha size small · cashback groceries 5000 · received cashback groceries · research solar language es · waist 84cm · task alpha impact high · reimbursement travel 20000 · received reimbursement travel · research solar depth deep · hip 95cm · task alpha difficulty easy · deposit travel 20000 · received deposit travel · research solar tone technical · chest 95cm · task alpha context home · advance travel 20000 · received advance travel · research solar scope global · neck 38cm · task alpha urgency high · grant travel 20000 · received grant travel · research solar method experiment · calf 38cm · task alpha window morning · stipend travel 20000 · received stipend travel · research solar cadence weekly · forearm 28cm · task alpha mode solo · dividend travel 20000 · received dividend travel · research solar horizon medium · thigh 55cm · task alpha setting indoor · undo coding/design · forget my coding/design")
def chat(message, session="", owner_key="", op_id=""):
    msg = clean_request(message); low = msg.lower().strip()
    _orig = msg; _confirmed = ""
    scope, is_owner = scope_of(session, owner_key)
    # Brain doors run BEFORE the home lock: brain_call is two-phase
    # lock-safe (reserve -> call unlocked -> settle+receipt), so a
    # slow provider never blocks other scopes' deterministic turns.
    _bm = re.fullmatch(r"brain probe( fallback)?[.!? ]*", low)
    _ba = re.match(r"(?:ask brain|brain ask)\s+(.+)$", msg,
                   re.I | re.S)
    if _bm or _ba:
        _prompt = _ba.group(1).strip() if _ba else \
            "Reply with one short sentence: Devon brain probe OK."
        # Idempotent retry: same op_id + same message replays the
        # stored brain reply, never re-calls/re-spends.
        _op_h = h({"op": str(op_id)}) if op_id and \
            re.fullmatch(r"[A-Za-z0-9_\-]{8,80}", str(op_id)) else ""
        _msg_h = h({"m": _orig})
        if _op_h:
            _replay = None
            with _home_lock:
                _home = load_home()
                _sc = _home.get("scopes") if isinstance(
                    _home.get("scopes"), dict) else {}
                _me = _sanitize_me(_sc.get(scope) or _blank(), scope)
                for _r in _me.get("chat_ops") or []:
                    if _r.get("h") == _op_h and \
                            _r.get("mh") == _msg_h:
                        _replay = (_r["reply"], _r["tool"])
            if _replay:
                return {"reply": _replay[0], "tool": _replay[1],
                        "state": personal_state(
                            _signed_session(scope), owner_key),
                        "replayed": True}
        _out = _brain_call_scope(_prompt, scope, is_owner,
                                 force_fallback=bool(_bm
                                                     and _bm.group(1)))
        with _home_lock:
            _home = load_home()
            if not isinstance(_home.get("scopes"), dict):
                _home["scopes"] = {}
            _me = _sanitize_me(_home["scopes"].get(scope)
                               or _blank(), scope)
            _home["scopes"][scope] = _me
            if not _me.get("born"): _me["born"] = _stamp()
            _shown = ("[secret-shaped message refused, not stored]"
                      if _secret_shaped(_orig) else _orig)
            _me["chat"] = (_me["chat"] + [{
                "t": _stamp(), "you": _shown,
                "devon": _out["reply"], "tool": _out["tool"]}])[-100:]
            if _op_h:
                _me["chat_ops"] = ([r for r in
                                    _me.get("chat_ops") or []
                                    if r.get("h") != _op_h] +
                                   [{"h": _op_h, "mh": _msg_h,
                                     "reply": _safe_text(
                                         _out["reply"])[:2000],
                                     "tool": _out["tool"]}])[-64:]
            save_home(_home)
        return {"reply": _out["reply"], "tool": _out["tool"],
                "brain": {k: _out.get(k) for k in (
                    "provider", "model", "chain_attempted", "errors",
                    "receipt_seq", "usage", "latency_ms")},
                "state": personal_state(_signed_session(scope),
                                        owner_key)}
    with _home_lock:
        home = load_home()
        if not isinstance(home.get("scopes"), dict): home["scopes"] = {}
        scopes = home["scopes"]
        me = _sanitize_me(scopes.get(scope) or _blank(), scope)
        scopes[scope] = me
        if not me.get("born"): me["born"] = _stamp()
        reply, tool = None, "brain"
        def facts_text(): return _memory_text(me)
        # Unscripted robustness: address/filler prefixes never change
        # the ask, and never mutate stored content (content branches
        # keep their trailing words; chat log keeps the original).
        msg = msg.replace("\u2019", "'").replace("\u201c", '"') \
                 .replace("\u201d", '"')
        msg = re.sub(r"\s+", " ", msg).strip()
        _cmd = (r"(brief|help|add|remember|my|what|run|show|birth|"
                r"pay|send|comment|please|pls|plz|hi|hello|start|undo|"
                r"forget|never|always|weather|news|daily|wallet|"
                r"tasks|notes|remind|note|journal|calc|time|who|"
                r"why|how|confirm|delete|ship|book|buy|email|post|"
                r"merge|close|transfer|wipe|erase|reply|order)")
        msg = re.sub(r"(?i)^(hey|hi|hello|yo|ok|okay|so|well)"
                     r"(?:[,!.]+\s*|\s+(?=devon\b)|\s+(?=" + _cmd +
                     r"\b))", "", msg)
        msg = re.sub(r"(?i)^devon(?:[,!.]+\s*|\s+(?=" + _cmd +
                     r"\b))", "", msg)
        msg = re.sub(r"(?i)^(please|pls|plz)[,\s]+", "", msg)
        if not re.match(r"(?i)(remember|note|save note|add task|"
                        r"task|todo|remind|journal|my name is|"
                        r"call me|i live in|my timezone|my language|"
                        r"my pronouns|my currency|never|always|"
                        r"don't|do not|ask before|rule|standing rule)"
                        r"\b", msg):
            msg = re.sub(r"(?i)\s+(please|pls|plz)[.!?]*$", "", msg)
        low = msg.lower().strip()
        for _a, _b in (("breif me", "brief me"),
                       ("mornin", "morning"),
                       ("whats next", "what's next"),
                       ("what next", "what's next")):
            if low == _a: msg, low = _b, _b
        if low.startswith("confirm "):
            _confirmed = low[8:].strip()
            msg = msg[8:].lstrip(); low = msg.lower().strip()
            if re.match(r"body\s+fat\s+body\s?fat\b", low):
                msg = re.sub(r"(?i)^body\s+fat\s+", "", msg)
                low = msg.lower()
            elif re.match(r"(?:sources|tag|format|audience|language|depth|tone|scope|method|cadence|horizon)\s+research\b|"
                        r"energy\s+task\b|"
                        r"location\s+task\b|"
                        r"waiting\s+task\b|size\s+task\b|impact\s+task\b|difficulty\s+task\b|context\s+task\b|urgency\s+task\b|window\s+task\b|mode\s+task\b|setting\s+task\b|drop\s+drop\b|clear\s+(?:research|task)\b|muscle\s+muscle\b|waist\s+waist\b|hip\s+hip\b|chest\s+chest\b|neck\s+neck\b|calf\s+calf\b|forearm\s+forearm\b|thigh\s+thigh\b|task\s+task\b|research\s+research\b|money\s+(?:refund|cashback|reimbursement|deposit|advance|grant|stipend|dividend|received|drop)\b|refund\s+refund\b|cashback\s+cashback\b|reimbursement\s+reimbursement\b|deposit\s+deposit\b|advance\s+advance\b|grant\s+grant\b|stipend\s+stipend\b|dividend\s+dividend\b|grant\s+(?:received|drop|cancel|remove)\b|stipend\s+(?:received|drop|cancel|remove)\b|dividend\s+(?:received|drop|cancel|remove)\b|refund\s+(?:drop|cancel|remove)\s+refund\b|cashback\s+(?:drop|cancel|remove)\s+cashback\b|reimbursement\s+(?:drop|cancel|remove)\s+reimbursement\b|deposit\s+(?:drop|cancel|remove)\s+deposit\b|advance\s+(?:drop|cancel|remove)\s+advance\b|grant\s+(?:drop|cancel|remove)\s+grant\b|stipend\s+(?:drop|cancel|remove)\s+stipend\b|dividend\s+(?:drop|cancel|remove)\s+dividend\b|(?:received)\s+received\b|"
                        r"waiting\s+task\b|size\s+task\b|impact\s+task\b|difficulty\s+task\b|context\s+task\b|urgency\s+task\b|drop\s+drop\b|clear\s+(?:research|task)\b|muscle\s+muscle\b|waist\s+waist\b|hip\s+hip\b|chest\s+chest\b|neck\s+neck\b|task\s+task\b|research\s+research\b|coding\s+(?:code|coding)\b|design\s+design\b|code\s+code\b|money\s+(?:refund|cashback|reimbursement|deposit|advance|received|drop)\b|refund\s+refund\b|cashback\s+cashback\b|reimbursement\s+reimbursement\b|deposit\s+deposit\b|advance\s+advance\b|refund\s+(?:drop|cancel|remove)\s+refund\b|cashback\s+(?:drop|cancel|remove)\s+cashback\b|reimbursement\s+(?:drop|cancel|remove)\s+reimbursement\b|deposit\s+(?:drop|cancel|remove)\s+deposit\b|advance\s+(?:drop|cancel|remove)\s+advance\b|(?:received)\s+received\b|"
                        r"bought\s+bought\b|"
                        r"wishlist\s+wishlist\b|"
                        r"installment\s+installment\b|"
                        r"installment\s+(?:drop|cancel|remove)"
                        r"\s+installment\b|"
                        r"(?:pay|paid)\s+(?:paid|pay)\b|"
                        r"(?:health|log)\s+(?:vo2|body|muscle|waist|hip|chest|neck|calf|forearm|thigh)\b", low):
                msg = msg.split(None, 1)[1]; low = msg.lower()
        # Stale pending sync: never answer into an already-known field.
        if me.get("onboard_pending"):
            _ob0 = _onboarding_surface(me)
            if me["onboard_pending"] not in _ob0["missing"]:
                me["onboard_pending"] = _ob0["next_field"]
                me["onboard_pending_at"] = int(time.time())
        # Idempotent retry: same op_id + same message replays the
        # stored reply, never re-executes (timeout-safe retry).
        if me.get("demo_reset_pending_at") and not re.match(
                r"reset my demo( confirm)?[.!]*$", low):
            me["demo_reset_pending_at"] = 0
        _op_h = h({"op": str(op_id)}) if op_id and \
            re.fullmatch(r"[A-Za-z0-9_\-]{8,80}", str(op_id)) else ""
        _msg_h = h({"m": _orig})
        if _op_h and not re.match(
                r"reset my demo( confirm)?[.!]*$", low):
            for _r in me.get("chat_ops") or []:
                if _r.get("h") == _op_h and _r.get("mh") == _msg_h:
                    state = {"scope": "owner" if is_owner else "guest",
                             "since": me.get("born", ""),
                             "session": _signed_session(scope),
                             "identity": _safe_identity(
                                 me.get("identity", {})),
                             "facts": [_safe_text(_fact_text(f))
                                       for f in _fact_list(me)],
                             "memory": _memory_surface(me),
                             "notes": _safe_rows(me["notes"][-5:]),
                             "tasks": _safe_rows(me["tasks"]),
                             "reminders": _safe_rows(
                                 me["reminders"][-5:]),
                             "journal": _safe_rows(me["journal"][-5:]),
                             "wallet": me["wallet"]["balance"],
                             "rules": _rules_surface(me),
                             "receipts": _receipt_strip(me),
                             "tools": _tools_surface(me),
                             "proof": _proof_drawer(me),
                             "onboarding": _onboarding_surface(
                                 me, is_owner),
                             "empty_state": _empty_state(me),
                             "suggestions": _suggestions(me),
                             "judge_run": _judge_run(me, is_owner),
            "demo_script": _demo_script(me, is_owner),
            "rehearsal": _rehearsal_surface(me, is_owner),
            "operator": _operator_surface(me, is_owner),
            "brain": _brain_surface(me),
            "submission": _submission_surface(me, is_owner),
            "entry": _entry_surface(me, is_owner),
            "evidence": _evidence_surface(me, is_owner),
            "doors": _doors_surface(me),
                             "seed": _seed_surface(me),
                             "today": _today_board(me),
                             "model_key": MODEL_KEY, "mock": MOCK,
                             "key_rejected": bool(owner_key)
                             and not is_owner,
                             "replayed": True}
                    return {"reply": _r["reply"], "tool": _r["tool"],
                            "state": state, "replayed": True}
        if _secret_shaped(msg):
            reply, tool = ("That looks secret-shaped, so I won't store or echo it. "
                           "Keep credentials in the connector/env, never in chat memory."), "memory.refused-secret"
            m = None
        elif (guard := _rule_guard(me, low, _confirmed)) is not None:
            reply, tool, m = guard, "rules.blocked", None
            _add_receipt(me, "rule.blocked", msg[:120])
        elif re.fullmatch(r"(my coding|coding door|show coding|"
                          r"coding artifact|show coding artifact|"
                          r"my design|design door|show design|"
                          r"design spec|show design spec)[.!? ]*",
                          low) and not me.get("onboard_pending"):
            m = None
            _dk18 = "coding" if "coding" in low else "design"
            _rows18 = _rows(me, _dk18)
            if not _rows18:
                reply = (f"No {_dk18} artifact yet — say "
                         + ("'code task: build a python cli that …'."
                            if _dk18 == "coding" else
                            "'design brief: landing page, dark, "
                            "no gradients'."))
                tool = _dk18 + ".read"
            else:
                _r18 = _rows18[-1]
                if _dk18 == "coding":
                    _art18 = _coding_artifact(
                        _r18["task"], _r18["kind"],
                        _r18["language"], _r18["constraints"])[0]
                else:
                    _art18 = _design_artifact(
                        _r18["brief"], _r18["surface"],
                        _r18["theme"], _r18["constraints"])[0]
                _ok18 = hashlib.sha256(
                    _art18.encode()).hexdigest() == \
                    _r18["artifact_hash"]
                reply = ((f"{_dk18} door ({len(_rows18)} stored, "
                          f"latest hash {_r18['artifact_hash'][:12]} "
                          f"verified={_ok18}):\n" + _art18)
                         if _ok18 else
                         f"{_dk18} artifact hash mismatch — "
                         "refusing to show a tampered artifact.")
                tool = _dk18 + ".read"
        elif re.match(r"(run|execute|deploy|push|ship|merge)\b.*"
                      r"\b(coding|code artifact|artifact)\b", low) or \
                re.fullmatch(r"(run|execute) (my )?(coding|code)"
                             r"[.!? ]*", low):
            m = None
            reply = ("coding_execution_not_granted — I won't run, "
                     "deploy, push or merge code from this door; "
                     "the artifact is a plan/skeleton/checklist "
                     "only, nothing executed. Say 'show coding "
                     "artifact' to read it.")
            tool = "coding.refused-execution"
        elif re.match(r"(generate|make|create|draw)\b.*"
                      r"\b(image|png|jpg|jpeg|picture|photo)\b",
                      low) or re.match(
                      r"generate (a |an )?(logo|poster|banner)\b",
                      low):
            m = None
            reply = ("design_image_not_granted — no image "
                     "generator is wired here, so I won't fake "
                     "one. I can write the spec instead: "
                     "'design brief: logo for …' gives palette, "
                     "type and CSS variables, named no-image.")
            tool = "design.refused-image"
        elif (m := re.match(r"(?:drop|cancel|remove)\s+"
                            r"(coding|design)\s+(.+)", low)):
            _dk18, _q18 = m.group(1), m.group(2).strip(" ?.!")
            m = None
            _txtk18 = "task" if _dk18 == "coding" else "brief"
            _all18 = _rows(me, _dk18)
            _exact18 = [r for r in _all18
                        if r[_txtk18].lower() == _q18]
            _hits18 = _exact18 or [r for r in _all18
                                   if len(_q18) >= 3
                                   and _q18 in r[_txtk18].lower()]
            if len(_hits18) > 1:
                reply, tool = (f"Ambiguous {_dk18} — name it "
                               "exactly: " + "; ".join(
                                   r[_txtk18][:60]
                                   for r in _hits18[:5])
                               + ". Nothing dropped."), \
                    _dk18 + ".refused-ambiguous"
            elif not _hits18:
                reply, tool = (f"No {_dk18} artifact matching "
                               "that (name it)."), _dk18 + ".refused"
            else:
                _r18 = _hits18[-1]
                me[_dk18] = [r for r in _all18 if r is not _r18]
                _add_receipt(me, _dk18 + ".drop",
                             _r18[_txtk18][:100],
                             {"kind": _dk18 + "_drop",
                              "text": _r18.get("id", ""),
                              "row": dict(_r18)})
                reply, tool = (f"{_dk18} dropped: "
                               f"{_r18[_txtk18]} — receipt, "
                               f"'undo {_dk18}' restores it."), \
                    _dk18 + ".drop"
        elif (m := re.match(r"(?:code task|coding task|code plan|"
                            r"plan code|coding door|coding|"
                            r"write code for|plan the code for)"
                            r"[:\s]+(.+)", msg, re.I | re.S)) or \
                (m := re.match(r"(?:design brief|design door|"
                               r"design|redesign)[:\s]+(.+)",
                               msg, re.I | re.S)):
            _is_code18 = bool(re.match(
                r"(?:code task|coding task|code plan|plan code|"
                r"coding door|coding|write code for|"
                r"plan the code for)\b", low))
            _dk18 = "coding" if _is_code18 else "design"
            _txt18 = " ".join(m.group(1).split()).strip(" .")
            m = None
            _low18 = _txt18.lower()
            if "?" in _txt18 and re.match(
                    r"(what|how|why|when|where|who)\b", _low18):
                reply, tool = (f"That's a question, not a "
                               f"{_dk18} brief — nothing stored. "
                               + ("Say 'code task: …' with the "
                                  "thing to build."
                                  if _is_code18 else
                                  "Say 'design brief: …' with "
                                  "the surface to design.")), \
                    _dk18 + ".refused-question"
            elif re.search(r"\b(forget everything|remind me|"
                           r"money balance|slept \d|delete "
                           r"everything)\b", _low18):
                reply, tool = ("Compound door ask refused named "
                               "— one door at a time, nothing "
                               "half-done or stored."), \
                    _dk18 + ".refused-compound"
            elif len(_txt18.split()) < 3:
                reply, tool = (f"Name the {_dk18} "
                               + ("task in a few words: 'code "
                                  "task: build a python cli "
                                  "that …'."
                                  if _is_code18 else
                                  "brief in a few words: "
                                  "'design brief: landing page "
                                  "for …'.")
                               + " Nothing stored."), \
                    _dk18 + ".refused"
            elif any(r[("task" if _is_code18 else "brief")]
                     .lower() == _low18
                     for r in _rows(me, _dk18)):
                reply, tool = (f"Already stored — deduped, not "
                               f"logged twice: {_txt18} "
                               f"('show {_dk18} "
                               + ("artifact' reads it)."
                                  if _is_code18 else
                                  "spec' reads it).")), \
                    _dk18 + ".dedupe"
            elif len(_rows(me, _dk18)) >= 50:
                reply, tool = (f"{_dk18} log cap (50) — "
                               f"'forget my {_dk18}' first; "
                               "nothing evicted silently."), \
                    _dk18 + ".refused-cap"
            elif _is_code18:
                _kind18, _lang18, _cons18 = _coding_parse(
                    me, _txt18)
                _art18, _plan18, _files18, _tests18 = \
                    _coding_artifact(_txt18[:300], _kind18,
                                     _lang18, _cons18)
                _row18 = {"id": _door_id("coding", _txt18),
                          "task": _txt18[:300], "kind": _kind18,
                          "language": _lang18, "plan": _plan18,
                          "files": _files18, "tests": _tests18,
                          "constraints": _cons18,
                          "status":
                              "artifact_ready_not_executed",
                          "executed": False,
                          "artifact_hash": hashlib.sha256(
                              _art18.encode()).hexdigest(),
                          "t": _stamp()}
                me["coding"] = _rows(me, "coding") + [_row18]
                _add_receipt(me, "coding.artifact",
                             _txt18[:100],
                             {"kind": "coding",
                              "text": _row18["id"]})
                reply = (f"Coding door: artifact ready "
                         f"({_kind18}/{_lang18}, hash "
                         f"{_row18['artifact_hash'][:12]}), "
                         "receipted — 'undo coding' removes it, "
                         "'show coding artifact' re-reads it.\n"
                         + _art18)
                if re.search(r"\b(run|execute|deploy|push|"
                             r"ship|merge)\b", _low18):
                    reply += ("\ncoding_execution_not_granted: "
                              "the run/deploy/push half was NOT "
                              "executed — plan only.")
                tool = "coding.artifact"
            else:
                _surf18, _theme18, _cons18 = _design_parse(
                    me, _txt18)
                _art18, _pal18, _secs18 = _design_artifact(
                    _txt18[:300], _surf18, _theme18, _cons18)
                _row18 = {"id": _door_id("design", _txt18),
                          "brief": _txt18[:300],
                          "surface": _surf18, "theme": _theme18,
                          "palette": _pal18, "sections": _secs18,
                          "constraints": _cons18,
                          "status": "spec_ready_no_image",
                          "image_generated": False,
                          "artifact_hash": hashlib.sha256(
                              _art18.encode()).hexdigest(),
                          "t": _stamp()}
                me["design"] = _rows(me, "design") + [_row18]
                _add_receipt(me, "design.spec", _txt18[:100],
                             {"kind": "design",
                              "text": _row18["id"]})
                reply = (f"Design door: spec ready "
                         f"({_surf18}/{_theme18}, hash "
                         f"{_row18['artifact_hash'][:12]}), "
                         "receipted — 'undo design' removes it, "
                         "'show design spec' re-reads it.\n"
                         + _art18)
                if re.search(r"\b(image|png|jpg|picture|"
                             r"photo|generate)\b", _low18):
                    reply += ("\ndesign_image_not_granted: no "
                              "image was generated — spec only.")
                tool = "design.spec"
        elif re.fullmatch(r"(evidence bundle|show evidence bundle|"
                          r"evidence checklist|grants checklist|"
                          r"hand steps)[.!? ]*", low):
            ev = _evidence_surface(me, is_owner); m = None
            lines = [f"Evidence bundle (prep plan, never "
                     f"deploys/posts/submits; bundle_ready="
                     f"{ev['bundle_ready']}; submit_allowed="
                     f"{ev['submit_allowed']}):",
                     "Compile: " + ev["compile"]]
            lines += [f"{i}. {s}" for i, s in
                      enumerate(ev["hand_steps"], 1)]
            lines.append(ev["honest"])
            reply, tool = "\n".join(lines), "demo.evidence"
        elif re.fullmatch(r"(entry readiness|show entry readiness|"
                          r"entry checklist|hackmas entry|"
                          r"hack-mas entry)[.!? ]*", low):
            eb = _entry_surface(me, is_owner); m = None
            lines = [f"Entry readiness (prep plan, never "
                     f"deploys/posts/submits; entry_ready="
                     f"{eb['entry_ready']}; submit_allowed="
                     f"{eb['submit_allowed']}; deadline "
                     f"{eb['deadline']}):",
                     "Dry-run: " + eb["dry_run"]]
            lines += [f"{i}. {s}" for i, s in
                      enumerate(eb["checklist"], 1)]
            lines.append(eb["honest"])
            reply, tool = "\n".join(lines), "demo.entry"
        elif re.fullmatch(r"(automation status|automation|"
                          r"cron status|cron checklist|"
                          r"automation checklist|show automation)"
                          r"[.!? ]*", low):
            au = _automation_surface(me); m = None
            rd = au["readiness"]
            lines = [f"Automation: configured={au['configured']}; "
                     f"recorded_signed_receipt="
                     f"{au['recorded_signed_receipt']}; "
                     f"fresh_within_36h={au['fresh_within_36h']}; "
                     f"wakes={au['wakes']}. " + au["honest"] + ".",
                     "Cron spec: POST /api/automation/wake daily, "
                     "header X-Devon-Automation-Key from Sprite env "
                     "(value never here), fresh nonce per run; "
                     "generate/verify: python3 "
                     "tools/automation_readiness.py spec|verify-wake."]
            lines += [f"{i}. [{'x' if x['done'] else ' '}] {x['id']}: "
                      f"{x['hand']}" for i, x in
                      enumerate(rd["checklist"], 1)]
            lines.append("Next hand step: " + rd["next_hand_step"]
                         + ". Grants/redeploy/cron install are "
                         "operator steps — not claimed done here.")
            reply, tool = "\n".join(lines), "demo.automation"
        elif re.fullmatch(r"(brain status|brain fallback|"
                          r"show brain|brain measurement)[.!? ]*", low):
            bs = _brain_surface(me); m = None
            reply = ("Brain: Gemini primary, Groq fallback, wired "
                     f"(enabled={bs['runtime']['enabled']}; grants/"
                     "caps/DEVON_BRAIN=1 operator steps, keys "
                     "off-Sprite). Try 'brain probe' / 'brain probe "
                     "fallback' / 'ask brain …'. "
                     f"live={bs['live']}; legs="
                     f"{bs['measurement']['legs_present'] or 'none'}; "
                     + bs["measurement"]["honest"] + ". Measure: "
                     "python3 tools/brain_measure.py --expected-build "
                     "<full-40 main head> --receipt brain.json "
                     "(gate-first; blocked stamp/brain = exit 3).")
            tool = "demo.brain"
        elif re.fullmatch(r"(submission rehearsal|"
                          r"show submission rehearsal|post drafts|"
                          r"show post drafts|submission checklist|"
                          r"submission form fields)[.!? ]*", low):
            sb = _submission_surface(me, is_owner); m = None
            lines = [f"Submission rehearsal (dry-run plan, never "
                     f"posts/submits; rehearsal_ready="
                     f"{sb['rehearsal_ready']}; submit_allowed="
                     f"{sb['submit_allowed']}):",
                     "Dry-run: " + sb["dry_run"]]
            lines += [f"{i}. {s}" for i, s in
                      enumerate(sb["checklist"], 1)]
            lines.append(sb["honest"])
            reply, tool = "\n".join(lines), "demo.submission"
        elif re.match(r"(operator runbook|operator|redeploy "
                      r"checklist|runbook)\b", low):
            op = _operator_surface(me, is_owner); m = None
            lines = [f"Operator runbook (plan, not a run; "
                     f"demo_ready={op['demo_ready']}; stages "
                     f"{' + '.join(op['stages'])}):",
                     "One command: " + op["one_command"]]
            lines += [f"{i}. {s}" for i, s in
                      enumerate(op["checklist"], 1)]
            lines.append(op["honest"])
            reply, tool = "\n".join(lines), "demo.operator"
        elif re.match(r"(rehearsal|rehearse demo)\b", low):
            rh = _rehearsal_surface(me, is_owner); m = None
            lines = [f"Rehearsal recorder (plan, not a recording; "
                     f"demo_ready={rh['demo_ready']}; total execution ceiling "
                     f"{rh['total_execution_ceiling_s']}s):",
                     "Record: " + rh["recorder"]]
            if is_owner:
                lines.append("Say-lines withheld in owner home "
                             "(paste-run would mutate it): open "
                             "?demo=1 fresh guest to rehearse.")
            else:
                for b in rh["beats"]:
                    lines.append(f"{b['t']} (execution ceiling "
                                 f"{b['budget_s']}s) say '{b['say']}'"
                                 f" — show: {b['show']}")
            lines.append(rh["honest"])
            reply, tool = "\n".join(lines), "demo.rehearsal"
        elif re.match(r"(demo script|judge script|60[- ]?second "
                      r"script|demo evidence)\b", low):
            ds = _demo_script(me, is_owner); m = None
            lines = [f"60-second demo script (judge progress "
                     f"{ds['judge_progress']}; script is a plan, "
                     f"not proof; demo_ready={ds['demo_ready']})",
                     "Preflight: " + "; ".join(ds["preflight"])]
            for b in ds["beats"]:
                lines.append(f"{b['t']} say '{b['say']}' — show: "
                             f"{b['show']} (fallback: "
                             f"{b['fallback']})")
            lines.append(ds["honest"])
            reply, tool = "\n".join(lines), "demo.script"
        elif re.match(r"(judge run|judge first[- ]run|first run|"
                      r"demo run|guided demo)\b", low):
            jr = _judge_run(me, is_owner); m = None
            lines = [f"Judge first-run ({jr['progress']} earned in "
                     f"this {'owner' if is_owner else 'guest'} home; "
                     "nothing seeded but 2500 wallet play credits):"]
            for i, stp in enumerate(jr["steps"], 1):
                lines.append(f"{i}. {'✔' if stp['done'] else '○'} "
                             f"{stp['label']} — say "
                             f"'{stp['phrase']}' "
                             f"({stp['evidence']})")
            lines.append("Next: " + (jr["next_step"]["phrase"]
                         if jr["next_step"] else
                         "all beats earned here — 'show proof'"))
            lines.append("Shareable fresh guest demo: ?demo=1 · "
                         "reset this guest home: 'reset my demo'")
            reply, tool = "\n".join(lines), "judge.run"
        elif re.match(r"reset my demo( confirm)?[.!]*$", low):
            m = None
            if is_owner:
                reply = ("Demo reset is guest-only — the owner home "
                         "is never reset. Open ?demo=1 for a fresh "
                         "guest home.")
                tool = "demo.reset.refused-owner"
            elif not low.rstrip(".!").endswith("confirm"):
                me["demo_reset_pending_at"] = int(time.time())
                reply = ("Reset this guest home? Everything taught/"
                         "executed here (identity, facts, tasks, "
                         "rules, tools, receipts, chat) is purged; "
                         "wallet returns to 2500 seeded play "
                         "credits. Owner home untouched. Say "
                         "'reset my demo confirm' within 5 "
                         "minutes to do it — nothing reset yet.")
                tool = "demo.reset.confirm-required"
            elif not me.get("demo_reset_pending_at") or \
                    int(time.time()) - me["demo_reset_pending_at"] > 300:
                me["demo_reset_pending_at"] = 0
                reply = ("Reset not confirmed — say 'reset my demo' "
                         "first, then 'reset my demo confirm' "
                         "within 5 minutes. Nothing reset.")
                tool = "demo.reset.confirm-required"
            elif me.get("demo_last_reset_at") and \
                    int(time.time()) - me["demo_last_reset_at"] < 5:
                reply = "Reset cooldown — nothing reset. Try again shortly."
                tool = "demo.reset.cooldown"
            else:
                me["demo_reset_pending_at"] = 0
                _residue = _reset_demo_home(me, scope)
                if not me.get("born"): me["born"] = _stamp()
                reply = ("Guest demo reset — nothing seeded but "
                         "2500 wallet play credits (seed, not "
                         "earned; daily-claim date preserved). "
                         "Receipt history erased/seq restarted, "
                         "chat-op tombstone hashes kept, born "
                         "date + same guest session retained "
                         "(reset is not revoke). This chat row "
                         "is post-reset. Say 'judge run'.")
                if _residue:
                    reply = (f"PARTIAL reset — residue remains "
                             f"({', '.join(_residue)}), tool "
                             "registry kept for retry; not fresh.")
                tool = "demo.reset"
        elif re.match(r"(start onboarding|onboard me|get to know me|"
                      r"set me up|onboarding)\b", low):
            ob = _onboarding_surface(me, is_owner); m = None
            if ob["complete"]:
                me["onboard_pending"] = ""
                reply = ("Onboarding complete (" + ob["progress"] +
                         " known" + (", skipped: " +
                         ", ".join(ob["skipped"]) if ob["skipped"]
                         else "") + "). " + ob["honest"] + ".")
            else:
                me["onboard_pending"] = ob["missing"][0]
                me["onboard_pending_at"] = int(time.time())
                ob = _onboarding_surface(me, is_owner)
                reply = ((("Owner home recognized. " if is_owner else
                           "Guest home — separate from the owner. ") +
                          "Let's get you set up (" + ob["progress"] +
                          " known). " + ob["next_question"] +
                          f" (e.g. {ob['example']}) "
                          "Answer plainly, or say 'skip' / "
                          "'stop onboarding'."))
            tool = "onboarding.start"
        elif re.match(r"(stop|cancel|pause)( onboarding)?[.!]*$|"
                      r"(no thanks|not now|later)[.!]*$", low) and \
                me.get("onboard_pending"):
            me["onboard_pending"] = ""; m = None
            reply = ("Onboarding paused — nothing half-stored. "
                     "Say 'start onboarding' to resume.")
            tool = "onboarding.stop"
        elif low.rstrip(".!") in ("skip", "skip that", "pass") and \
                me.get("onboard_pending"):
            _f = me["onboard_pending"]; m = None
            me["onboard_skipped"] = sorted(
                set(me.get("onboard_skipped") or []) | {_f})
            ob = _onboarding_surface(me, is_owner)
            me["onboard_pending"] = ob["next_field"]
            me["onboard_pending_at"] = int(time.time())
            reply = (f"Skipped {_f}." +
                     (f" {ob['next_question']} (e.g. {ob['example']})"
                      if ob["next_field"] else
                      " Onboarding complete."))
            tool = "onboarding.skip"
        elif low.rstrip(".!") in ("thanks", "thank you", "thx",
                     "thanks a lot", "nice", "great", "cool", "ok",
                     "okay", "yes", "yep", "sure"):
            nm = _next_move(me); m = None
            reply = (f"Anytime. Next move: {nm['text']} "
                     f"({nm['why']}).")
            tool = "social.ack"
        elif re.match(r"(what'?s next|now what|what now|"
                      r"what should i do)\b", low):
            nm = _next_move(me); m = None
            reply = (f"Next move: {nm['text']} ({nm['why']}). "
                     "Or try: " + " · ".join(_suggestions(me)[:4]))
            tool = "next_move"
        elif (m := re.match(r"(?:no|correction)[\s,—:-]+(.+?)\s+is\s+"
                            r"(?:the\s+)?(.+?)(?:,?\s+and\s+((?:never|always|don't|ask before)\s+.+))?\.?$",
                            msg, re.I)) and len(m.group(1).split()) <= 4 \
                and not re.search(r"\b(she|he|they|worries|thanks|problem)\b",
                                  m.group(1), re.I):
            subject, value, rule_text = m.group(1), m.group(2), m.group(3)
            _idf = {"my name": "name", "name": "name", "my city": "city",
                    "city": "city", "my timezone": "timezone",
                    "timezone": "timezone", "my language": "language",
                    "language": "language", "my pronouns": "pronouns",
                    "pronouns": "pronouns", "my currency": "currency",
                    "currency": "currency"}
            if subject.lower().strip() in _idf:
                field = _idf[subject.lower().strip()]
                ident = _learn_identity(me, f"my {field} is {value}")
                if ident and ident[0].endswith("-invalid"):
                    reply = f"'{value}' isn't a {field} I can store — unchanged."
                    tool = "identity.refused"
                elif ident and ident[0] == "timezone-invalid":
                    reply = f"'{value}' isn't a timezone I know — unchanged."
                    tool = "identity.refused"
                else:
                    reply = f"Updated: your {field} is {value}."
                    tool = "identity.supersede"
                    _add_receipt(me, "identity.correct",
                                 f"{field} is {value}")
            else:
                old, new_text = _correct_fact(me, subject, value)
                _door_note = ""
                _subj = subject.lower().strip()
                _val_amt = _amount(value)
                _day_m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?", value)
                for _r in _rows(me, "money"):
                    if _r.get("kind") == "bill" and _subj in \
                            _r.get("label", "").lower() and _day_m \
                            and 1 <= int(_day_m.group(1)) <= 31:
                        _r["due_day"] = int(_day_m.group(1))
                        _r["due_label"] = f"due {_r['due_day']}"
                        _door_note = (f" Money door updated: "
                                      f"{_r['label']} due "
                                      f"{_r['due_day']}.")
                if _subj in ("balance", "my balance") \
                        and _val_amt is not None:
                    _row = {"id": _door_id("money", "balance"),
                            "kind": "balance", "label": "balance",
                            "amount": _val_amt, "due_day": 0,
                            "due_label": "", "t": _stamp()}
                    me["money"] = (_rows(me, "money") + [_row])[-200:]
                    _add_receipt(me, "money.balance",
                                 f"balance {_val_amt}",
                                 {"kind": "money", "text": _row["id"]})
                    _door_note = (f" Money door updated: current "
                                  f"{_money_math(me)['current']:,}.")
                if _subj in ("sleep", "my sleep"):
                    _sm = re.search(r"(\d+(?:\.\d+)?)", value)
                    if _sm and 0 < float(_sm.group(1)) <= 24:
                        _v = float(_sm.group(1))
                        _row = {"id": _door_id("health", "sleep"),
                                "kind": "sleep",
                                "text": f"slept {_v:g} hours",
                                "value": _v, "unit": "hours",
                                "date": "", "t": _stamp()}
                        me["health"] = (_rows(me, "health")
                                        + [_row])[-200:]
                        _add_receipt(me, "health.sleep", _row["text"],
                                     {"kind": "health",
                                      "text": _row["id"]})
                        _door_note = (f" Health door updated: "
                                      f"{_health_adjustment(me)['note']}.")
                reply = (f"Corrected: {new_text}" +
                         (f" (was: {old} — history kept)." if old else ".")
                         + _door_note)
                tool = "memory.correct"
            if rule_text:
                _r = _set_rule(me, rule_text)
                reply += (f" Standing rule set: {rule_text.rstrip('.')} — I'll obey it next ask."
                          if _r and _r != "cap" else
                          " Rule not stored (cap or not a rule).")
            m = None
        elif (m := re.match(r"(?:standing rule|rule)[:\s]+(.+)|"
                            r"((?:never|always|don't|do not|ask before|ask me before|only official (?:docs|sources)|no meetings before\s+\d+)\s*.*)",
                            msg, re.I)):
            rule_text = m.group(1) or m.group(2); m = None
            row = _set_rule(me, rule_text)
            reply = ("Rule cap reached (50) — forget a rule first; "
                     "nothing evicted." if row == "cap" else
                     f"Standing rule set: {row['text']} — I'll obey it next ask."
                     if row else "I can't store that as a rule — name an "
                     "action, e.g. 'never comment without asking'.")
            tool = "rules.set" if row and row != "cap" else "rules.refused"
        elif re.match(r"(my )?(standing )?rules\b|what rules", low):
            rules = _rules_surface(me)
            reply = ("Your standing rules:\n" + "\n".join(
                f"• {r['text']} (since {r['since']})" for r in rules)
                if rules else "No standing rules yet — say 'never comment without asking'.")
            tool, m = "rules.read", None
        elif (m := re.match(r"(?:forget|remove|delete) (?:my )?rule[:\s]*(.*)",
                            low)):
            _t = m.group(1).strip(); m = None
            _before = len(_rows(me, "rules"))
            me["rules"] = [r for r in _rows(me, "rules")
                           if not _t or _t not in str(r.get("text", "")).lower()]
            reply = (f"Rule removed ({_before - len(me['rules'])})."
                     if len(me["rules"]) < _before else "No matching rule.")
            tool = "rules.forget"
        elif re.match(r"(show )?(proof|proof drawer|demo evidence|"
                      r"verify receipts|tamper test)\b", low):
            _pd=_proof_drawer(me); _td=_proof_tamper_demo(me)
            reply=(f"Proof drawer — build {_pd['build']['build_sha'] or 'unstamped'} "
                   f"({ _pd['build']['build_stamp']}, exact={_pd['build']['build_exact']}; "
                   "live_walk compares full-40 to main).\n"
                   f"Receipts: {_pd['receipts']['count']} · chain_valid="
                   f"{_pd['receipts']['chain_valid']} · head #{_pd['receipts']['head_hash'] or '—'}.\n"
                   f"Tamper test: flipped copy caught={_td['caught']} "
                   "(original untouched).\n"
                   f"Brain: {_pd['brain']['mode']} "
                   f"(live={_pd['brain']['live']}). Connector: "
                   f"{_pd['connector']['status']} fresh_proven="
                   f"{_pd['connector']['fresh_call_proven']}.\n"
                   f"Keys: GitHub credential {_pd['keys']['github_credential']}; "
                   "no key values shown.\n"
                   f"Demo ready: {_pd['demo_ready']}"
                   + (f" — blockers: {', '.join(_pd['blockers'])}."
                      if _pd['blockers'] else "."))
            tool, m = "proof.drawer", None
        elif (m := re.match(r"undo\b\s*(.*)", low)):
            _t = m.group(1).strip(); m = None
            if _t == "everything":
                reply = ("Undo is one action at a time — say 'undo' "
                         "repeatedly, latest first.")
            else:
                reply = _undo_last(me, _t, scope) or \
                    "Nothing undoable matching that on your receipt strip."
            tool, m = "undo", None
        elif re.match(r"(run my morning( now)?|wake up|proactive|"
                      r"what changed|today board|my today)\b", low):
            board, changed = _wake(me, "manual")
            nm = _safe_text(board["name"])
            reply = (f"{'Morning, ' + nm if nm else 'Morning'} — "
                     f"{board['date']} {board['time']} {board['timezone']}.\n"
                     f"Next move: {board['next_move']['text']} "
                     f"({board['next_move']['why']}).\n"
                     f"Open tasks: {board['open_task_count']} · reminders: "
                     f"{len(board['reminders'])} · rules: {len(board['rules'])} · "
                     f"wallet ₦{board['wallet']:,}.\n"
                     + (f"Changed since last wake: {', '.join(changed)}.\n"
                        if changed else "Nothing changed since last wake.\n")
                     + (f"Due surfaced now: "
                        f"{', '.join(board.get('surfaced_due') or [])}.\n"
                        if board.get("surfaced_due") else "")
                     + f"Doors: money current "
                       f"{board['doors']['money']['current']} · "
                       f"health {board['doors']['health']['note']} · "
                       f"research {board['doors']['research']['status']}; "
                       f"bills due {board['doors']['money']['bills_due_total']:,} "
                       f"({'; '.join(b['label'] for b in board['doors']['money']['bills']) or 'none'}).\n"
                     + f"Proactive: {board['proactive']['honest']} "
                       f"(automation hook, wakes: {board['proactive']['wakes']}). "
                       f"Brain: {board['brain']['mode']}. Connector: "
                       f"{board['connector']['status']} (fresh call not proven).")
            tool, m = "proactive.wake", None
        elif re.search(r"\bforget everything\b", low) and \
                not re.fullmatch(
                    r"(forget everything( about me)?|forget all "
                    r"(memory|about me))[.!? ]*", low):
            m = None
            reply = ("That's two asks in one — I won't half-execute "
                     "a forget. Say 'forget everything about me' on "
                     "its own, then the other ask separately. "
                     "Nothing executed or stored from this message.")
            tool = "memory.forget-compound-refused"
        elif (m := re.match(r"(?:deallocate|release|unallocate)\s+"
                            r"(.+?)\s+from\s+"
                            r"([a-z0-9][a-z0-9' \-]{1,40})[.!? ]*$", low)):
            _amt_text = m.group(1).strip(); _lab = m.group(2).strip()
            _a = _amount(_amt_text) if (
                re.fullmatch(r"\d[\d,]*(?:\.\d+)?\s*[km]?", _amt_text)
                and ("." not in _amt_text
                     or re.search(r"[km]$", _amt_text)
                     or float(_amt_text.replace(",", ""))
                     .is_integer())
                or re.fullmatch(r"[a-z\- ]+ (thousand|million)",
                                _amt_text)) else None
            m = None
            _allocs = [r for r in _rows(me, "money")
                       if r.get("kind") == "allocation"
                       and r["label"].lower() == _lab]
            _total = sum(r["amount"] for r in _allocs)
            if not _a or _a > _total:
                reply, tool = (f"Deallocate needs a whole amount "
                               f"up to allocated {_total:,} for "
                               f"{_lab}. Nothing changed."), \
                    "money.refused"
            else:
                _prev = [dict(r, _idx=i) for i, r in
                         enumerate(_rows(me, "money"))
                         if r in _allocs]
                _left = _a
                for r in _allocs:
                    if not _left: break
                    _take = min(r["amount"], _left)
                    r["amount"] -= _take; _left -= _take
                me["money"] = [r for r in _rows(me, "money")
                               if not (r.get("kind") == "allocation"
                                       and r["amount"] <= 0)]
                _add_receipt(me, "money.deallocation",
                             f"{_lab} {_a}",
                             {"kind": "money_rows_replace",
                              "text": _lab, "rows": _prev})
                mm = _money_math(me)
                reply = (f"Deallocated {_a:,} from {_lab} back to "
                         f"the after-bills pool: goals "
                         f"{mm.get('goals')}; unallocated "
                         f"{mm.get('unallocated_after_bills')}. "
                         f"Receipt — 'undo money' restores.")
                tool = "money.deallocation"
        elif (m := re.match(r"(?:mark bill|paid bill|bill paid)\s+"
                            r"([a-z0-9][a-z0-9' \-]{1,40}?)(?:\s+paid)?[.!? ]*$", low)) or \
                (m := re.match(r"mark\s+([a-z0-9][a-z0-9' \-]{1,40}?)"
                               r"\s+bill paid[.!? ]*$", low)):
            _lab = m.group(1).strip(); m = None
            _amt_m = re.search(r"\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)$", _lab)
            _amt = _amount(_amt_m.group(1)) if _amt_m else None
            if _amt_m: _lab = _lab[:_amt_m.start()].strip()
            _bills = [r for r in _rows(me, "money")
                      if r.get("kind") == "bill"]
            _exact = [r for r in _bills
                      if r["label"].lower() == _lab
                      and (_amt is None or r["amount"] == _amt)]
            _hits = _exact or [r for r in _bills
                               if len(_lab) >= 3
                               and _lab in r["label"].lower()
                               and (_amt is None
                                    or r["amount"] == _amt)]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous bill — name it with amount: "
                               + "; ".join(
                                   f"{r['label']} {r['amount']:,}"
                                   for r in _hits[:5])
                               + ". Nothing marked."), \
                    "money.refused-ambiguous"
            elif not _hits:
                reply, tool = "No bill matching that (name it).", \
                    "money.refused"
            elif _hits[-1].get("paid"):
                reply, tool = (f"Bill {_hits[-1]['label']} already "
                               f"paid — nothing changed."), \
                    "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = ("Money ledger cap (200) — forget "
                               "first."), "money.refused"
            else:
                _row = _hits[-1]; _row["paid"] = True
                _exp = {"id": _door_id("money", _row["label"]
                                       + str(_row["amount"])),
                        "kind": "expense", "label": _row["label"][:80],
                        "amount": _row["amount"], "due_day": 0,
                        "due_label": "", "paid": False,
                        "future": False, "t": _stamp()}
                me["money"] = (_rows(me, "money") + [_exp])[-200:]
                _add_receipt(me, "money.bill_paid",
                             f"{_row['label']} {_row['amount']}",
                             {"kind": "money_bill_paid",
                              "text": _row.get("id", ""),
                              "expense_id": _exp["id"],
                              "prev_paid": False})
                mm = _money_math(me)
                reply = (f"Bill paid: {_row['label']} "
                         f"{_row['amount']:,} — expense logged so "
                         f"current drops to {mm['current']}, bills "
                         f"due now {mm['bill_total']:,}, after bills "
                         f"{mm.get('after_bills')} (seed excluded; "
                         f"paid once, never spendable twice). "
                         f"Receipt — 'undo money' restores bill "
                         f"and removes the expense.")
                tool = "money.bill_paid"
        elif (m := re.match(r"research brief for\s+(.+?)\s+add\s+(.+)",
                            low)) or (m := re.match(
                                r"add to research brief\s+(.+?):\s*(.+)",
                                low)):
            _q, _add = m.group(1).strip(" ?.!"), m.group(2).strip()
            m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend
                               if len(_q) >= 3
                               and _q in r.get("query", "").lower()]
            _priv = set()
            for _v in (me.get("identity") or {}).values():
                _priv.update(w for w in re.split(
                    r"[^a-z0-9]+", str(_v).lower()) if len(w) >= 3)
            for _k in ("notes", "journal", "tasks", "reminders",
                       "rules"):
                for _r in _rows(me, _k):
                    _priv.update(w for w in re.split(
                        r"[^a-z0-9]+",
                        str(_r.get("text", "")).lower())
                        if len(w) >= 4 and w not in (
                            "call", "with", "from", "that", "this",
                            "every", "tomorrow", "today"))
            for _r in _rows(me, "health"):
                _priv.update(w for w in re.split(
                    r"[^a-z0-9]+", str(_r.get("text", "")).lower())
                    if len(w) >= 3 and w not in ("hours",))
                if _r.get("value"):
                    _priv.add(str(_r["value"]))
                    _priv.add(str(int(_r["value"]))
                              if float(_r["value"]).is_integer()
                              else str(_r["value"]))
            for _r in _rows(me, "money"):
                _priv.update(w for w in re.split(
                    r"[^a-z0-9]+", str(_r.get("label", "")).lower())
                    if len(w) >= 3)
                if _r.get("amount"): _priv.add(str(_r["amount"]))
            for _f in _fact_list(me):
                _priv.update(w for w in re.split(
                    r"[^a-z0-9]+", _fact_text(_f).lower())
                    if len(w) >= 4)
            _add_norm = re.sub(r"(\d)[, ](?=\d)", r"\1", _add.lower())
            _add_amts = {_amount(x) for x in re.findall(
                r"\d[\d,]*(?:\.\d+)?\s*[km]?", _add_norm)}
            _add_amts.add(_amount(_add_norm))
            _money_amts = {r["amount"] for r in _rows(me, "money")
                           if r.get("amount")}
            if len(_hits) > 1:
                reply, tool = ("Ambiguous research — name it "
                               "exactly: " + "; ".join(
                                   r["query"] for r in _hits[:5])
                               + ". Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching that "
                               "(name it)."), "research.refused"
            elif re.search(r"\band\s+(prioritize|remind me|allocate|"
                           r"add task|note:|research)\b", _add.lower()):
                reply, tool = ("Compound brief ask refused named — "
                               "one door at a time. Nothing "
                               "changed."), "research.refused-compound"
            elif _secret_shaped(_add) or (
                    _priv & set(re.split(r"[^a-z0-9]+",
                                         _add.lower()))) or (
                    _add_amts & _money_amts):
                reply, tool = ("Brief refused: private/secret "
                               "content never enters a research "
                               "brief. Nothing changed."), \
                    "research.refused-private"
            elif len(_hits[-1].get("brief") or []) >= 8:
                reply, tool = ("Research brief cap (8) — nothing "
                               "evicted silently."), \
                    "research.refused-cap"
            elif _add in (_hits[-1].get("brief") or []):
                reply, tool = ("Already in the brief — deduped, "
                               "nothing changed."), "research.dedupe"
            else:
                _row = _hits[-1]
                _prev_brief = list(_row.get("brief") or [])
                _row["brief"] = _prev_brief + [_add[:160]]
                _add_receipt(me, "research.brief",
                             f"{_row['query'][:60]} +brief",
                             {"kind": "research_brief",
                              "text": _row.get("id", ""),
                              "prev_brief": _prev_brief})
                reply, tool = (f"Brief updated for "
                               f"{_row['query']}: {_row['brief']} "
                               f"(still unavailable, never faked; "
                               f"'undo research' restores)."), \
                    "research.brief"

        elif re.search(r"\b(temperature|took|missed|skipped)\b"
                       r"[^.]*\band\b[^.]*\b(medication|meds|"
                       r"slept|temperature)\b", low) or \
                re.match(r"task\s+.+\b(?:takes|estimate)\s+"
                         r"\d+\s*(?:minutes?|mins?|hours?|hrs?|h)"
                         r"\s+\S", low) or \
                re.match(r"task\s+.+doesn'?t\s+take\s+\d+", low) or \
                re.match(r"task\s+.+\btook\s+\d+\s*"
                         r"(?:minutes?|mins?|hours?|hrs?|h)"
                         r"\s+\S", low) or \
                re.match(r"task\s+.+didn'?t\s+take\s+\d+", low) or \
                re.search(r"\b(caffeine|blood sugar)\b[^.]*"
                          r"\band\b[^.]*\b(slept|medication|"
                          r"temperature|caffeine|blood sugar)\b",
                          low) or \
                re.match(r"capacity\b[^.]*\band\b", low) or \
                re.match(r"research\s+.+\bdepends on\b[^.]*"
                         r"\band\s+(cancel|remind|allocate|add|"
                         r"research|defer|snooze|forget|undo)\b",
                         low) or \
                re.match(r"task\s+.+\btook\s+"
                         r"(?:\d+\.\d+|-\d+)", low) or \
                re.match(r"task\s+.+\btook\s+\d+\s*"
                         r"(?:minutes?|mins?|hours?|hrs?|h)\?",
                         low) or \
                re.match(r"research\s+.+\bdoes(?:n't| not)\s+"
                         r"depend on\b", low) or \
                re.match(r"budget\s+.+\band\b", low) or \
                re.match(r"(?:debt|repay|pay down)\b[^.]*\band\s+"
                         r"(?:expense|repay|add|remind|research|"
                         r"spo2|slept|debt|allocate)\b", low) or \
                re.search(r"\bclear dependency\b[^.]*"
                          r"(\?|;|\btomorrow\b)", low) or \
                re.match(r"research\b[^.]*\bclear dependency\b"
                         r"[^.]*\S", low) or \
                re.match(r"(?:expense|spent)\b[^.]*\band\s+"
                         r"(?:debt|repay|spo2)\b", low) or \
                re.search(r"\bslept\b[^.]*\band\s+spo2\b", low) or \
                re.match(r"(?:spo2|oxygen saturation)[^.]*"
                         r"(?:,|\bthen\b|\band\b)[^.]*\bslept\b",
                         low) or \
                re.match(r"add task\s+.+\bdue\s+(?:tomorrow|"
                         r"monday|tuesday|wednesday|thursday|"
                         r"friday|saturday|sunday|\d{4}-)", low) or \
                re.match(r"(?:debt|repay)\b[^.]*\?", low) or \
                re.match(r"debt\s+.+\s+\d+\.\d+\s*$", low) or \
                re.search(r"\b(spo2|oxygen saturation|blood oxygen)"
                          r"\b[^.]*\band\b", low) or \
                re.search(r"\b(spo2|oxygen saturation)\b[^.]*"
                          r"\b(tomorrow|yesterday)\b", low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*"
                         r"\b(spo2|oxygen saturation|debt)\b",
                         low) or \
                re.match(r"task\s+.+\b(?:due|deadline)\b[^.]*"
                         r"\band\b", low) or \
                re.match(r"task\s+.+\b(?:due|deadline)\b[^.]*\?",
                         low) or \
                re.search(r"\bclear dependency\b[^.]*\band\b",
                          low) or \
                re.match(r"(?:don'?t|do not|never)\s+"
                         r"(?:repay|log|record)\b", low) or \
                re.match(r"(?:lent|lend|collect|collected|"
                         r"receivable)\b[^.]*\band\s+"
                         r"(?:expense|repay|add|remind|research|"
                         r"spo2|slept|debt|lent|collect|allocate)"
                         r"\b", low) or \
                re.match(r"(?:lent|lend|collect|collected)\b"
                         r"[^.]*\?", low) or \
                re.match(r"(?:lent|lend)\s+.+\s+\d+\.\d+"
                         r"\s*$", low) or \
                re.search(r"\b(respiratory rate|breathing rate)"
                          r"\b[^.]*\band\b", low) or \
                re.search(r"\b(respiratory rate|breathing rate)"
                          r"\b[^.]*\b(tomorrow|yesterday)\b",
                          low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*"
                         r"\b(respiratory rate|lent|collect)\b",
                         low) or \
                re.match(r"research\s+.+\bblocks\b[^.]*"
                         r"\band\s+(cancel|remind|allocate|add|"
                         r"research|defer|snooze|forget|undo)\b",
                         low) or \
                re.match(r"research\s+.+\bdoes(?:n't| not)\s+"
                         r"block\b", low) or \
                re.match(r"task\s+.+\b(?:depends on|blocked by)"
                         r"\b[^.]*\band\b", low) or \
                re.match(r"task\s+.+\b(?:depends on|blocked by)"
                         r"\b[^.]*\?", low) or \
                re.match(r"task\s+.+\bdoes(?:n't| not)\s+"
                         r"depend on\b", low) or \
                re.search(r"\b(repaid me|paid me back)\b"
                          r"[^.]*\band\b", low) or \
                re.match(r"(?:lent|lend|collect|collected)\b"
                         r"[^.]*\b(tomorrow|yesterday)\b", low) or \
                re.match(r"task\s+.+\b(?:depends on|blocked by)"
                         r"\b[^.]*\b(tomorrow|yesterday)\b",
                         low) or \
                re.match(r"research\s+.+\bblocks\b[^.]*"
                         r"\b(tomorrow|yesterday)\b", low) or \
                re.match(r"research\s+.+\b(?:depends on|blocks)"
                         r"\b[^.]*\?", low) or \
                re.search(r"\b(?:lent|lend|collect|collected|"
                          r"respiratory rate|breathing rate)\b"
                          r"[^.]*[;,]", low) or \
                re.match(r"(?:lent|lend|collect|collected|"
                         r"respiratory rate|breathing rate)\b"
                         r"[^.]*[;,]", low) or \
                re.match(r"task\s+.+\b(?:depends on|blocked by)"
                         r"\b[^.]*[;,]", low) or \
                re.match(r"research\s+.+\b(?:depends on|blocks)"
                         r"\b[^.]*[;,]", low) or \
                re.match(r"(?:expected income|expect|received "
                         r"expected)\b[^.]*\b(?:and|then)\b",
                         low) or \
                re.match(r"(?:expected income|expect|received "
                         r"expected)\b[^.]*[;,?]", low) or \
                re.match(r"(?:expected income|expect)\b[^.]*"
                         r"\byesterday\b", low) or \
                re.search(r"\b(?:hrv|heart rate variability)\b"
                          r"[^.]*\band\b", low) or \
                re.search(r"\b(?:hrv|heart rate variability)\b"
                          r"[^.]*\b(?:tomorrow|yesterday)\b",
                          low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*"
                         r"\bhrv\b", low) or \
                re.match(r"research\s+.+\b(?:needs|at least|"
                         r"min(?:imum)? sources)\b[^.]*"
                         r"(?:\?|;|,|\band\b|\btomorrow\b|"
                         r"\byesterday\b)", low) or \
                re.match(r"research\s+.+\bdoes(?:n't| not)\s+"
                         r"need\b", low) or \
                re.match(r"task\s+.+\b(?:energy\s+"
                         r"(?:low|medium|high)|(?:low|medium|"
                         r"high)\s+energy)\b[^.]*"
                         r"(?:\?|;|,|\band\b|\btomorrow\b|"
                         r"\byesterday\b)", low) or \
                re.match(r"research\s+.+\bneeds\s+\S+\s+"
                         r"sources?\b", low) and not re.match(
                             r"research\s+.+\bneeds\s+\d{1,2}"
                             r"\s+sources?[.! ]*$", low) or \
                re.match(r"task\s+.+\benergy\s+\S+", low) \
                and not re.match(
                    r"task\s+.+\benergy\s+(?:low|medium|high)"
                    r"[.! ]*$", low) or \
                re.match(r"(?:wishlist|add to wishlist|drop "
                         r"wishlist|remove wishlist|bought "
                         r"wishlist)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|"
                         r"\btomorrow\b|\byesterday\b)",
                         low) or \
                re.match(r"research\s+.+\b(?:tag|untag)\b[^.]*"
                         r"(?:\?|;|,|\band\b|\btomorrow\b|"
                         r"\byesterday\b)", low) or \
                re.match(r"research\s+.+\bdoes(?:n't| not)\s+"
                         r"tag\b", low) or \
                re.search(r"\bvo2 ?max\b[^.]*"
                          r"(?:\band\b|[,;?])", low) or \
                re.match(r"research\s+.+\b(?:tag|untag|tags)"
                         r"\b", low) and not re.match(
                             r"research\s+.+\s+(?:tag|untag)"
                             r"\s+[a-z][a-z0-9-]{1,23}"
                             r"[.! ]*$", low) or \
                re.match(r"task\s+.+\b(?:at|location:?)\s+"
                         r"\S+", low) and not re.match(
                             r"task\s+.+\s+(?:location|at)\s+"
                             r"(?:home|office|errands|online|"
                             r"gym|school|clinic|outdoors)"
                             r"[.! ]*$", low) or \
                re.search(r"\bvo2 ?max\b[^.]*"
                          r"\b(?:tomorrow|yesterday)\b", low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*"
                         r"\bvo2\b", low) or \
                re.match(r"task\s+.+\b(?:location|at)\s+"
                         r"(?:home|office|errands|online|gym|"
                         r"school|clinic|outdoors)\b[^.]*"
                         r"(?:\?|;|,|\band\b|\btomorrow\b|"
                         r"\byesterday\b)", low) or \
                re.match(r"task\s+.+\blocation\s+\S+", low) \
                and not re.match(
                    r"task\s+.+\blocation\s+(?:home|office|"
                    r"errands|online|gym|school|clinic|"
                    r"outdoors)[.! ]*$", low) or \
                re.match(r"(?:installment|paid installment|"
                         r"pay installment|drop installment|"
                         r"cancel installment)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|"
                         r"\btomorrow\b|\byesterday\b)", low) or \
                re.match(r"installment\s+\S+", low) and not \
                re.match(r"installment\s+[a-z][a-z' \-]{0,40}?"
                         r"\s+\d[\d,]*(?:\.\d+)?\s*[km]?"
                         r"\s+(?:over\s+)?\d{1,2}\s+months?"
                         r"[.! ]*$", low) or \
                re.match(r"research\s+.+\b(?:format|clear format)"
                         r"\b[^.]*"
                         r"(?:\?|;|,|\band\b|\btomorrow\b|"
                         r"\byesterday\b)", low) or \
                re.match(r"research\s+.+\bformat\b", low) \
                and not re.match(
                    r"research\s+.+\s+(?:format\s+(?:table|brief|"
                    r"list|timeline|comparison)|clear format|"
                    r"format clear)[.! ]*$", low) or \
                re.search(r"\bbody ?fat\b[^.]*"
                          r"(?:\band\b|[,;?])", low) or \
                re.search(r"\bbody ?fat\b[^.]*"
                          r"\b(?:tomorrow|yesterday)\b", low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*"
                         r"\bbody ?fat\b", low) or \
                re.match(r"task\s+.+\b(?:waiting on|not waiting|"
                         r"clear waiting)\b[^.]*"
                         r"(?:\?|;|,|\band\b|\btomorrow\b|"
                         r"\byesterday\b)", low) or \
                re.match(r"task\s+.+\bwaiting\b", low) \
                and not re.match(
                    r"task\s+.+\s+(?:waiting on\s+"
                    r"[a-z][a-z' \-]{0,40}?|not waiting|"
                    r"clear waiting)[.! ]*$", low) or \
                re.match(r"task\s+.+\bwaiting on\s+"
                         r"(?:not|no one)\b", low) or \
                re.match(r"task\s+.+\bwaiting on\s+\S+\s+"
                         r"(?:later|next week|on (?:monday|"
                         r"tuesday|wednesday|thursday|friday|"
                         r"saturday|sunday)|in (?:january|"
                         r"february|march|april|may|june|july|"
                         r"august|september|october|november|"
                         r"december))\b", low) or \
                re.match(r"(?:refund|received refund|drop refund|cancel refund|remove refund)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"refund\s+\S+",low) and not re.match(r"refund\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:audience|clear audience)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\baudience\b",low) and not re.match(r"research\s+.+\s+(?:audience\s+(?:self|team|investors|clients|public)|clear audience|audience clear)[.! ]*$",low) or \
                re.search(r"\bmuscle(?: mass)?\b[^?;]*?(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+audience\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+size\b",low) or \
                re.search(r"\bmuscle(?: mass)?\b[^?;]*?\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bmuscle\b",low) or \
                re.match(r"task\s+.+\b(?:size|clear size)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\bsize\b",low) and not re.match(r"task\s+.+\s+(?:size\s+(?:small|medium|large)|clear size|size clear)[.! ]*$",low) or \
                re.match(r"(?:cashback|received cashback|drop cashback|cancel cashback|remove cashback)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"cashback\s+\S+",low) and not re.match(r"cashback\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:language|clear language)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\blanguage\b",low) and not re.match(r"research\s+.+\s+(?:language\s+(?:en|es|fr|de|pt|ar|hi|yo)|clear language|language clear)[.! ]*$",low) or \
                re.search(r"\bwaist(?: circumference)?\b[^?;]*?(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+language\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+impact\b",low) or \
                re.search(r"\bwaist(?: circumference)?\b[^?;]*?\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bwaist\b",low) or \
                re.match(r"task\s+.+\b(?:impact|clear impact)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\bimpact\b",low) and not re.match(r"task\s+.+\s+(?:impact\s+(?:low|medium|high)|clear impact|impact clear)[.! ]*$",low) or \
                re.match(r"(?:reimbursement|received reimbursement|drop reimbursement|cancel reimbursement|remove reimbursement)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"reimbursement\s+\S+",low) and not re.match(r"reimbursement\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:depth|clear depth)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\bdepth\b",low) and not re.match(r"research\s+.+\s+(?:depth\s+(?:quick|standard|deep)|clear depth|depth clear)[.! ]*$",low) or \
                re.search(r"\bhip(?: circumference)?\b[^?;]*?(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+depth\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+difficulty\b",low) or \
                re.search(r"\bhip(?: circumference)?\b[^?;]*?\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bhip\b",low) or \
                re.match(r"task\s+.+\b(?:difficulty|clear difficulty)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\bdifficulty\b",low) and not re.match(r"task\s+.+\s+(?:difficulty\s+(?:easy|medium|hard)|clear difficulty|difficulty clear)[.! ]*$",low) or \
                re.match(r"(?:log\s+|record\s+)?(?:my\s+)?(?:hip|waist|chest|neck|calf|forearm|thigh)(?:\s+circumference)?(?:\s+is)?[:\s]+\d{1,3}\.\d{2,}\s*(?:cm)?[.! ]*$",low) or \
                re.match(r"(?:deposit|received deposit|drop deposit|cancel deposit|remove deposit)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"deposit\s+\S+",low) and not re.match(r"deposit\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:tone|clear tone)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\btone\b",low) and not re.match(r"research\s+.+\s+(?:tone\s+(?:formal|casual|technical)|clear tone|tone clear)[.! ]*$",low) or \
                re.search(r"\bchest(?: circumference)?\b(?:[^.]|\.(?=\d))*(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+tone\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+context\b",low) or \
                re.search(r"\bchest(?: circumference)?\b(?:[^.]|\.(?=\d))*\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bchest\b",low) or \
                re.match(r"task\s+.+\b(?:context|clear context)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\bcontext\b",low) and not re.match(r"task\s+.+\s+(?:context\s+(?:home|work|errand)|clear context|context clear)[.! ]*$",low) or \
                re.match(r"(?:advance|received advance|drop advance|cancel advance|remove advance)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"advance\s+\S+",low) and not re.match(r"advance\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:scope|clear scope)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\bscope\b",low) and not re.match(r"research\s+.+\s+(?:scope\s+(?:narrow|broad|global)|clear scope|scope clear)[.! ]*$",low) or \
                re.search(r"\bneck(?: circumference)?\b(?:[^.]|\.(?=\d))*(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+scope\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+urgency\b",low) or \
                re.search(r"\bneck(?: circumference)?\b(?:[^.]|\.(?=\d))*\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bneck\b",low) or \
                re.match(r"task\s+.+\b(?:urgency|clear urgency)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\burgency\b",low) and not re.match(r"task\s+.+\s+(?:urgency\s+(?:low|normal|high)|clear urgency|urgency clear)[.! ]*$",low) or \
                re.match(r"(?:grant|received grant|drop grant|cancel grant|remove grant)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"grant\s+\S+",low) and not re.match(r"grant\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:method|clear method)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\bmethod\b",low) and not re.match(r"research\s+.+\s+(?:method\s+(?:survey|interview|experiment)|clear method|method clear)[.! ]*$",low) or \
                re.search(r"\bcalf(?: circumference)?\b(?:[^.]|\.(?=\d))*(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+method\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+window\b",low) or \
                re.search(r"\bcalf(?: circumference)?\b(?:[^.]|\.(?=\d))*\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bcalf\b",low) or \
                re.match(r"task\s+.+\b(?:window|clear window)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\bwindow\b",low) and not re.match(r"task\s+.+\s+(?:window\s+(?:morning|afternoon|evening)|clear window|window clear)[.! ]*$",low) or \
                re.match(r"(?:stipend|received stipend|drop stipend|cancel stipend|remove stipend)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"stipend\s+\S+",low) and not re.match(r"stipend\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:cadence|clear cadence)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\bcadence\b",low) and not re.match(r"research\s+.+\s+(?:cadence\s+(?:daily|weekly|monthly)|clear cadence|cadence clear)[.! ]*$",low) or \
                re.search(r"\bforearm(?: circumference)?\b(?:[^.]|\.(?=\d))*(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+cadence\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+mode\b",low) or \
                re.search(r"\bforearm(?: circumference)?\b(?:[^.]|\.(?=\d))*\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bforearm\b",low) or \
                re.match(r"task\s+.+\b(?:mode|clear mode)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\bmode\b",low) and not re.match(r"task\s+.+\s+(?:mode\s+(?:solo|pair|group)|clear mode|mode clear)[.! ]*$",low) or \
                re.match(r"(?:dividend|received dividend|drop dividend|cancel dividend|remove dividend)\b[^.]*"
                         r"(?:\?|;|,(?!\d)|(?<!\d),|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"dividend\s+\S+",low) and not re.match(r"dividend\s+[a-z][a-z' \-]{0,40}?\s+\d[\d,]*(?:\.\d+)?\s*[km]?[.! ]*$",low) or \
                re.match(r"research\s+.+\b(?:horizon|clear horizon)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"research\s+.+\bhorizon\b",low) and not re.match(r"research\s+.+\s+(?:horizon\s+(?:short|medium|long)|clear horizon|horizon clear)[.! ]*$",low) or \
                re.search(r"\bthigh(?: circumference)?\b(?:[^.]|\.(?=\d))*(?:\band\b|\bthen\b|[,;?]|(?<!\d)\.|\.(?!\d))",low) or \
                re.match(r"research\s+.+\b(?:not|never)\s+horizon\b",low) or \
                re.match(r"task\s+.+\b(?:not|never)\s+setting\b",low) or \
                re.search(r"\bthigh(?: circumference)?\b(?:[^.]|\.(?=\d))*\b(?:tomorrow|yesterday)\b",low) or \
                re.match(r"(?:she|he|they|mum|mom|dad)\b[^.]*\bthigh\b",low) or \
                re.match(r"task\s+.+\b(?:setting|clear setting)\b[^.]*(?:\?|;|,|\band\b|\btomorrow\b|\byesterday\b)",low) or \
                re.match(r"task\s+.+\bsetting\b",low) and not re.match(r"task\s+.+\s+(?:setting\s+(?:indoor|outdoor|online)|clear setting|setting clear)[.! ]*$",low) or \
                re.match(r"(?:don'?t|do not|never)\s+"
                         r"(?:expect|log|record)\b", low):
            m = None
            reply, tool = ("Compound/malformed door ask refused "
                           "named — one door at a time, nothing "
                           "half-executed or stored."), \
                "doors.refused-compound"
        elif (m := re.match(r"(?:set\s+)?research\s+(.+?)\s+"
                            r"depends on\s+(.+?)[.! ]*$", low)):
            _q, _dep = m.group(1).strip(" ?.!"), \
                m.group(2).strip(" ?.!")
            m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            def _hits7(name):
                ex = [r for r in _pend
                      if r.get("query", "").lower() == name]
                return ex or [r for r in _pend if len(name) >= 3
                              and name in r.get("query", "").lower()]
            _h1, _h2 = _hits7(_q), _hits7(_dep)
            _cycle = False
            if len(_h1) == 1 and len(_h2) == 1:
                _seen, _cur = set(), _h2[-1].get(
                    "query", "").lower()
                while _cur and _cur not in _seen:
                    if _cur == _h1[-1].get("query", "").lower() \
                            and _seen:
                        _cycle = True; break
                    _seen.add(_cur)
                    _cur = next(
                        ((x.get("depends_on") or "").lower()
                         for x in _pend
                         if x.get("query", "").lower() == _cur), "")
            if len(_h1) > 1 or len(_h2) > 1:
                reply, tool = ("Ambiguous research — name both "
                               "exactly. Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _h1 or not _h2:
                reply, tool = ("No pending research matching that "
                               "(queue both first). Nothing "
                               "changed."), "research.refused"
            elif _h1[-1] is _h2[-1]:
                reply, tool = ("Research cannot depend on itself — "
                               "nothing changed."), \
                    "research.refused"
            elif _cycle:
                reply, tool = ("Dependency cycle refused named — "
                               "nothing changed."), \
                    "research.refused"
            elif (_h1[-1].get("depends_on") or "").lower() == \
                    _h2[-1].get("query", "").lower():
                reply, tool = ("Already depends on that — deduped, "
                               "nothing changed."), "research.dedupe"
            else:
                _row, _drow = _h1[-1], _h2[-1]
                _prev = _row.get("depends_on") or ""
                _row["depends_on"] = _drow["query"]
                _add_receipt(me, "research.dependency",
                             f"{_row['query'][:60]} depends on "
                             f"{_drow['query'][:60]}",
                             {"kind": "research_dependency",
                              "text": _row.get("id", ""),
                              "prev": _prev})
                reply = (f"Research dependency set: {_row['query']} "
                         f"blocked by {_drow['query']} while it "
                         f"stays pending (still "
                         f"research_unavailable_no_source_door, "
                         f"never faked; 'undo dependency' "
                         f"restores).")
                tool = "research.dependency"
        elif (m := re.match(r"research\s+(.+?)\s+"
                            r"(?:clear|remove) dependency[.! ]*$",
                            low)) or (m := re.match(
                                r"(?:clear|remove) dependency for "
                                r"research\s+(.+?)[.! ]*$", low)):
            _q = m.group(1).strip(" ?.!"); m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend if len(_q) >= 3
                               and _q in r.get("query", "").lower()]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous research — name it "
                               "exactly. Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching that "
                               "(name it). Nothing changed."), \
                    "research.refused"
            elif not _hits[-1].get("depends_on"):
                reply, tool = ("No dependency to clear — deduped, "
                               "nothing changed."), "research.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("depends_on") or ""
                _row["depends_on"] = ""
                _add_receipt(me, "research.dependency_clear",
                             f"{_row['query'][:60]} dependency "
                             f"cleared (was {_prev[:60]})",
                             {"kind": "research_dependency",
                              "text": _row.get("id", ""),
                              "prev": _prev})
                _ready = _doors_surface(me)["research"]["ready_queue"]
                _snoozed = bool(_row.get("snoozes")
                                and _row.get("due_at")
                                and _row["due_at"]
                                > int(time.time()))
                reply = (f"Dependency cleared: {_row['query']} "
                         + ("is snoozed, not ready until wake "
                            "(ready queue " if _snoozed else
                            "is ready (ready queue ") + f""
                         f"{[x['query'] for x in _ready]}; still "
                         f"research_unavailable_no_source_door, "
                         f"never faked; 'undo dependency' "
                         f"restores).")
                tool = "research.dependency_clear"
        elif (m := re.match(r"research\s+(.+?)\s+blocks\s+"
                            r"(.+?)[.! ]*$", low)):
            _blk, _q = m.group(1).strip(" ?.!" ), \
                m.group(2).strip(" ?.!")
            m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            def _hits9(name):
                ex = [r for r in _pend
                      if r.get("query", "").lower() == name]
                return ex or [r for r in _pend if len(name) >= 3
                              and name in r.get("query", "").lower()]
            _h1, _h2 = _hits9(_q), _hits9(_blk)
            _cycle = False
            if len(_h1) == 1 and len(_h2) == 1:
                _seen, _cur = set(), _h2[-1].get(
                    "query", "").lower()
                while _cur and _cur not in _seen:
                    if _cur == _h1[-1].get("query", "").lower() \
                            and _seen:
                        _cycle = True; break
                    _seen.add(_cur)
                    _cur = next(
                        ((x.get("depends_on") or "").lower()
                         for x in _pend
                         if x.get("query", "").lower() == _cur), "")
            if len(_h1) > 1 or len(_h2) > 1:
                reply, tool = ("Ambiguous research — name both "
                               "exactly. Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _h1 or not _h2:
                reply, tool = ("No pending research matching that "
                               "(queue both first). Nothing "
                               "changed."), "research.refused"
            elif _h1[-1] is _h2[-1]:
                reply, tool = ("Research cannot block itself — "
                               "nothing changed."), \
                    "research.refused"
            elif _cycle:
                reply, tool = ("Dependency cycle refused named — "
                               "nothing changed."), \
                    "research.refused"
            elif (_h1[-1].get("depends_on") or "").lower() == \
                    _h2[-1].get("query", "").lower():
                reply, tool = ("Already blocked by that — "
                               "deduped, nothing changed."), \
                    "research.dedupe"
            else:
                _row, _drow = _h1[-1], _h2[-1]
                _prev = _row.get("depends_on") or ""
                _row["depends_on"] = _drow["query"]
                _add_receipt(me, "research.dependency",
                             f"{_row['query'][:60]} depends on "
                             f"{_drow['query'][:60]}",
                             {"kind": "research_dependency",
                              "text": _row.get("id", ""),
                              "prev": _prev})
                _crit = _research_critical(_rows(me, "research"))
                reply = (f"Research blocks set: {_drow['query']} "
                         f"blocks {_row['query']} (critical path "
                         f"{' -> '.join(_crit['path'])}; still "
                         f"research_unavailable_no_source_door, "
                         f"never faked; 'undo dependency' "
                         f"restores).")
                tool = "research.dependency"
        elif (m := re.match(r"(?:add\s+)?debt\s+"
                            r"([a-z][a-z' \-]{1,40}?)\s+"
                            r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                            r"[.! ]*$", low)):
            _lab, _raw = m.group(1).strip(), m.group(2); m = None
            _amt = _amount(_raw)
            if not _amt or ("." in _raw
                            and not re.search(r"[km]$",
                                              _raw.strip())):
                reply, tool = ("Debt amount whole units, e.g. "
                               "'debt card 50000'. Nothing "
                               "changed."), "money.refused"
            elif "not" in re.split(r"[^a-z]+", _lab) or \
                    set(re.split(r"[^a-z]+", _lab)) & {
                    "secret", "password", "token", "key", "api"} \
                    or _secret_shaped(_lab):
                reply, tool = ("Debt label refused (secret-shaped "
                               "labels never stored). Nothing "
                               "changed."), "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = ("Money ledger cap (200) — forget "
                               "first."), "money.refused"
            elif _rows(me, "money") and _rows(me, "money")[-1].get(
                    "kind") == "debt" and _rows(
                    me, "money")[-1].get("label", "").lower() == _lab \
                    and _rows(me, "money")[-1].get("amount") == _amt:
                reply, tool = ("Debt already logged exactly — "
                               "deduped, nothing double-counted."), \
                    "money.dedupe"
            else:
                row = {"id": _door_id("money", "debt" + _lab),
                       "kind": "debt", "label": _lab[:80],
                       "amount": _amt, "due_day": 0,
                       "due_label": "", "paid": False,
                       "future": False, "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.debt", f"{_lab} {_amt}",
                             {"kind": "money_debt",
                              "text": row["id"]})
                mm = _money_math(me)
                _e = next(x for x in mm["debts"]
                          if x["label"].lower() == _lab)
                reply = (f"Debt logged: {_lab} owed "
                         f"{_e['owed']:,} (total debt "
                         f"{mm['total_debt']:,}, net position "
                         f"{mm.get('net_position')}; cash not "
                         f"invented, seed excluded; 'repay debt "
                         f"{_lab} 10000', 'undo debt' reverses).")
                tool = "money.debt"
        elif (m := re.match(r"(?:repay|pay down)\s+"
                            r"(?:debt\s+)?([a-z][a-z' \-]{1,40}?)"
                            r"\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                            r"[.! ]*$", low)) or (m := re.match(
                                r"repay\s+"
                                r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                                r"\s+(?:toward\s+)?(?:debt\s+)?"
                                r"([a-z][a-z' \-]{1,40}?)[.! ]*$",
                                low)):
            if re.match(r"repay\s+\d", low):
                _raw, _lab = m.group(1), m.group(2).strip()
            else:
                _lab, _raw = m.group(1).strip(), m.group(2)
            m = None; _amt = _amount(_raw)
            mm = _money_math(me)
            _exact = [e for e in mm["debts"]
                      if e["label"].lower() == _lab]
            _hits = _exact or [e for e in mm["debts"]
                               if len(_lab) >= 3
                               and _lab in e["label"].lower()]
            if not _amt or ("." in _raw
                            and not re.search(r"[km]$",
                                              _raw.strip())):
                reply, tool = ("Repay amount whole units, e.g. "
                               "'repay debt card 10000'. Nothing "
                               "changed."), "money.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous debt — name it exactly: "
                               + "; ".join(e["label"]
                                           for e in _hits[:5])
                               + ". Nothing changed."), \
                    "money.refused-ambiguous"
            elif not _hits or not _hits[-1]["owed"]:
                reply, tool = ("No debt owed matching that "
                               "(name it; nothing to repay). "
                               "Nothing changed."), "money.refused"
            elif _amt > _hits[-1]["owed"]:
                reply, tool = (f"Overpay refused named: owed "
                               f"{_hits[-1]['owed']:,} on "
                               f"{_hits[-1]['label']}, repay "
                               f"{_amt:,} exceeds it. Nothing "
                               f"changed."), "money.refused"
            elif len(_rows(me, "money")) >= 199:
                reply, tool = ("Money ledger cap (200) — forget "
                               "first."), "money.refused"
            else:
                _lab = _hits[-1]["label"]
                row = {"id": _door_id("money", "repay" + _lab),
                       "kind": "debt_payment", "label": _lab[:80],
                       "amount": _amt, "due_day": 0,
                       "due_label": "", "paid": False,
                       "future": False, "t": _stamp()}
                _exp = {"id": _door_id("money", "repayexp" + _lab),
                        "kind": "expense",
                        "label": ("debt " + _lab)[:80],
                        "amount": _amt, "due_day": 0,
                        "due_label": "", "paid": False,
                        "future": False, "t": _stamp()}
                me["money"] = (_rows(me, "money")
                               + [row, _exp])[-200:]
                _add_receipt(me, "money.debt_payment",
                             f"{_lab} {_amt}",
                             {"kind": "money_debt",
                              "text": row["id"],
                              "expense_id": _exp["id"]})
                mm = _money_math(me)
                _e = next(x for x in mm["debts"]
                          if x["label"].lower() == _lab.lower())
                reply = (f"Debt repaid: {_lab} {_amt:,} — owed "
                         f"now {_e['owed']:,}, total debt "
                         f"{mm['total_debt']:,}, current "
                         f"{mm['current']} (expense logged so "
                         f"cash drops once), net position "
                         f"{mm.get('net_position')} (seed "
                         f"excluded; 'undo repay' reverses "
                         f"both).")
                tool = "money.debt_payment"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?"
                            r"(?:spo2|oxygen saturation|"
                            r"blood oxygen)(?:\s+is)?[:\s]+"
                            r"(\d{2,3})\s*%?[.! ]*$", low)):
            _v = int(m.group(1)); m = None
            if len(_rows(me, "health")) >= 200:
                reply, tool = ("Health log cap (200) — forget "
                               "first, nothing evicted silently."), \
                    "health.refused"
            elif not 70 <= _v <= 100:
                reply, tool = ("SpO2 70-100%, e.g. 'spo2 98'. "
                               "Nothing logged."), "health.refused"
            else:
                row = {"id": _door_id("health", f"spo2{_v}"),
                       "kind": "spo2", "text": f"spo2 {_v}%",
                       "value": _v, "unit": "%",
                       "date": "", "t": _stamp()}
                me["health"] = (_rows(me, "health") + [row])[-200:]
                _add_receipt(me, "health.spo2", row["text"],
                             {"kind": "health", "text": row["id"]})
                adj = _health_adjustment(me)
                reply = (f"Health logged: spo2 {_v}% (recent avg "
                         f"{adj.get('spo2_avg_recent')}%). "
                         f"Tracking not diagnosis, no threshold "
                         f"verdict; 'undo spo2' reverses.")
                tool = "health.spo2"
        elif (m := re.match(r"task\s+(.+?)\s+"
                            r"(?:due|deadline)\s+(.+?)[.! ]*$",
                            low)):
            _name, _when = m.group(1).strip(" ."), \
                m.group(2).strip(" .")
            m = None
            _due, _lab, _clean = _parse_due(_when, me)
            if _when.startswith("today"):
                _due = int(time.time()) + 3600; _lab = "today"
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _open
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])" + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", "")).lower())]
            if not re.fullmatch(
                    r"(?:today|tomorrow|monday|tuesday|wednesday|"
                    r"thursday|friday|saturday|sunday|"
                    r"\d{4}-\d{2}-\d{2}|in \d{1,3} (?:days?|"
                    r"hours?|hrs?|h|minutes?|mins?))"
                    r"(?: at \d{1,2}(?::\d{2})?\s*(?:am|pm)?)?"
                    r"|at \d{1,2}(?::\d{2})?\s*(?:am|pm)?",
                    _when):
                reply, tool = ("Task deadline when refused named "
                               "(tomorrow/weekday/date/in N "
                               "days), e.g. 'task alpha due "
                               "tomorrow'. Nothing changed."), \
                    "life.refused"
            elif not _due or _due <= int(time.time()) \
                    or _due > 4102444800:
                reply, tool = ("Task deadline must be future "
                               "and within 2100, "
                               "e.g. 'task alpha due tomorrow'. "
                               "Nothing changed."), "life.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No open task matching that "
                               "(name it). Nothing changed."), \
                    "life.refused"
            elif (_hits[-1].get("deadline_at") or 0) == _due:
                reply, tool = ("Deadline already that — deduped, "
                               "nothing changed."), "life.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("deadline_at") or 0
                _prev_lab = _row.get("deadline_label", "")
                _row["deadline_at"] = _due
                _row["deadline_label"] = _lab
                _add_receipt(me, "life.task_deadline",
                             str(_row["text"]),
                             {"kind": "task_deadline",
                              "text": str(_row["text"]),
                              "prev": _prev,
                              "prev_label": _prev_lab})
                reply = (f"Deadline set: {_row['text']} due "
                         f"{_lab} (overdue named in conflicts/"
                         f"next moves once passed; 'undo "
                         f"deadline' restores).")
                tool = "life.task_deadline"
        elif (m := re.match(r"(?:lent|lend|receivable)\s+"
                            r"(?:to\s+)?([a-z][a-z' \-]{1,40}?)"
                            r"\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                            r"[.! ]*$", low)):
            _lab, _raw = m.group(1).strip(), m.group(2); m = None
            _amt = _amount(_raw)
            if not _amt or ("." in _raw
                            and not re.search(r"[km]$",
                                              _raw.strip())):
                reply, tool = ("Lent amount whole units, e.g. "
                               "'lent ada 20000'. Nothing "
                               "changed."), "money.refused"
            elif set(re.split(r"[^a-z]+", _lab)) & {
                    "secret", "password", "token", "key", "api"} \
                    or _secret_shaped(_lab):
                reply, tool = ("Receivable label refused "
                               "(secret-shaped labels never "
                               "stored). Nothing changed."), \
                    "money.refused"
            elif len(_rows(me, "money")) >= 199:
                reply, tool = ("Money ledger cap (200) — forget "
                               "first."), "money.refused"
            elif len(_rows(me, "money")) >= 2 and _rows(
                    me, "money")[-2].get("kind") == "receivable" \
                    and _rows(me, "money")[-2].get(
                        "label", "").lower() == _lab \
                    and _rows(me, "money")[-2].get(
                        "amount") == _amt:
                reply, tool = ("Lent already logged exactly — "
                               "deduped, nothing "
                               "double-counted."), "money.dedupe"
            else:
                row = {"id": _door_id("money", "recv" + _lab),
                       "kind": "receivable", "label": _lab[:80],
                       "amount": _amt, "due_day": 0,
                       "due_label": "", "paid": False,
                       "future": False, "t": _stamp()}
                _exp = {"id": _door_id("money", "lentexp" + _lab),
                        "kind": "expense",
                        "label": ("lent " + _lab)[:80],
                        "amount": _amt, "due_day": 0,
                        "due_label": "", "paid": False,
                        "future": False, "t": _stamp()}
                me["money"] = (_rows(me, "money")
                               + [row, _exp])[-200:]
                _add_receipt(me, "money.receivable",
                             f"{_lab} {_amt}",
                             {"kind": "money_receivable",
                              "text": row["id"],
                              "expense_id": _exp["id"]})
                mm = _money_math(me)
                _e = next(x for x in mm["receivables"]
                          if x["label"].lower() == _lab)
                reply = (f"Lent logged: {_lab} owes you "
                         f"{_e['owed_to_you']:,} (total "
                         f"receivable "
                         f"{mm['total_receivable']:,}, current "
                         f"{mm['current']} — expense logged so "
                         f"cash drops once, net position "
                         f"{mm.get('net_position')}; not cash "
                         f"until collected, seed excluded; "
                         f"'collect {_lab} 5000', 'undo lent' "
                         f"reverses both).")
                tool = "money.receivable"
        elif (m := re.match(r"(?:collect|collected)\s+"
                            r"(?:from\s+)?"
                            r"([a-z][a-z' \-]{1,40}?)\s+"
                            r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                            r"[.! ]*$", low)) or (m := re.match(
                                r"(?:collect|collected)\s+"
                                r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                                r"\s+from\s+"
                                r"([a-z][a-z' \-]{1,40}?)[.! ]*$",
                                low)) or (m := re.match(
                                r"([a-z][a-z' \-]{1,40}?)\s+"
                                r"(?:repaid me|paid me back)\s+"
                                r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                                r"[.! ]*$", low)):
            if re.match(r"(?:collect|collected)\s+\d", low):
                _raw, _lab = m.group(1), m.group(2).strip()
            else:
                _lab, _raw = m.group(1).strip(), m.group(2)
            m = None; _amt = _amount(_raw)
            mm = _money_math(me)
            _exact = [e for e in mm["receivables"]
                      if e["label"].lower() == _lab]
            _hits = _exact or [e for e in mm["receivables"]
                               if len(_lab) >= 3
                               and _lab in e["label"].lower()]
            if not _amt or ("." in _raw
                            and not re.search(r"[km]$",
                                              _raw.strip())):
                reply, tool = ("Collect amount whole units, "
                               "e.g. 'collect ada 5000'. "
                               "Nothing changed."), \
                    "money.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous receivable — name it "
                               "exactly: "
                               + "; ".join(e["label"]
                                           for e in _hits[:5])
                               + ". Nothing changed."), \
                    "money.refused-ambiguous"
            elif not _hits or not _hits[-1]["owed_to_you"]:
                reply, tool = ("No receivable owed matching "
                               "that (name it; nothing to "
                               "collect). Nothing changed."), \
                    "money.refused"
            elif _amt > _hits[-1]["owed_to_you"]:
                reply, tool = (f"Over-collect refused named: "
                               f"owed to you "
                               f"{_hits[-1]['owed_to_you']:,} by "
                               f"{_hits[-1]['label']}, collect "
                               f"{_amt:,} exceeds it. Nothing "
                               f"changed."), "money.refused"
            elif len(_rows(me, "money")) >= 199:
                reply, tool = ("Money ledger cap (200) — forget "
                               "first."), "money.refused"
            else:
                _lab = _hits[-1]["label"]
                row = {"id": _door_id("money", "collect" + _lab),
                       "kind": "receivable_payment",
                       "label": _lab[:80], "amount": _amt,
                       "due_day": 0, "due_label": "",
                       "paid": False, "future": False,
                       "t": _stamp()}
                _inc = {"id": _door_id("money",
                                       "collectinc" + _lab),
                        "kind": "income",
                        "label": ("collect " + _lab)[:80],
                        "amount": _amt, "due_day": 0,
                        "due_label": "", "paid": False,
                        "future": False, "t": _stamp()}
                me["money"] = (_rows(me, "money")
                               + [row, _inc])[-200:]
                _add_receipt(me, "money.receivable_payment",
                             f"{_lab} {_amt}",
                             {"kind": "money_receivable",
                              "text": row["id"],
                              "expense_id": _inc["id"]})
                mm = _money_math(me)
                _e = next(x for x in mm["receivables"]
                          if x["label"].lower() == _lab.lower())
                reply = (f"Collected: {_lab} {_amt:,} — owed "
                         f"to you now {_e['owed_to_you']:,}, "
                         f"total receivable "
                         f"{mm['total_receivable']:,}, current "
                         f"{mm['current']} (income logged so "
                         f"cash rises once), net position "
                         f"{mm.get('net_position')} (seed "
                         f"excluded; 'undo collect' reverses "
                         f"both).")
                tool = "money.receivable_payment"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?"
                            r"(?:respiratory rate|breathing rate)"
                            r"(?:\s+is)?[:\s]+(\d{1,3})"
                            r"\s*(?:/min|bpm|breaths?)?[.! ]*$",
                            low)):
            _v = int(m.group(1)); m = None
            if len(_rows(me, "health")) >= 200:
                reply, tool = ("Health log cap (200) — forget "
                               "first, nothing evicted "
                               "silently."), "health.refused"
            elif not 4 <= _v <= 60:
                reply, tool = ("Respiratory rate 4-60/min, e.g. "
                               "'respiratory rate 16'. Nothing "
                               "logged."), "health.refused"
            else:
                row = {"id": _door_id("health", f"resp{_v}"),
                       "kind": "respiratory_rate",
                       "text": f"respiratory rate {_v}/min",
                       "value": _v, "unit": "/min",
                       "date": "", "t": _stamp()}
                me["health"] = (_rows(me, "health") + [row])[-200:]
                _add_receipt(me, "health.respiratory_rate",
                             row["text"],
                             {"kind": "health", "text": row["id"]})
                adj = _health_adjustment(me)
                reply = (f"Health logged: respiratory rate "
                         f"{_v}/min (recent avg "
                         f"{adj.get('respiratory_rate_avg_recent')}"
                         f"/min). Tracking not diagnosis, no "
                         f"threshold verdict; 'undo respiratory' "
                         f"reverses.")
                tool = "health.respiratory_rate"
        elif (m := re.match(r"task\s+(.+?)\s+"
                            r"(?:clear|remove) dependency[.! ]*$",
                            low)):
            _name = m.group(1).strip(" ."); m = None
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _open
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])" + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", "")).lower())]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it "
                               "exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No open task matching that "
                               "(name it). Nothing changed."), \
                    "life.refused"
            elif not _hits[-1].get("depends_on"):
                reply, tool = ("No task dependency to clear — "
                               "deduped, nothing changed."), \
                    "life.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("depends_on") or ""
                _row["depends_on"] = ""
                _add_receipt(me, "life.task_dependency_clear",
                             str(_row["text"]),
                             {"kind": "task_dependency",
                              "text": str(_row["text"]),
                              "prev": _prev})
                reply = (f"Task dependency cleared: "
                         f"{_row['text']} (was blocked by "
                         f"{_prev}; 'undo blocked' restores).")
                tool = "life.task_dependency_clear"
        elif (m := re.match(r"task\s+(.+?)\s+"
                            r"(?:depends on|blocked by)\s+"
                            r"(.+?)[.! ]*$", low)):
            _name, _dep = m.group(1).strip(" ."), \
                m.group(2).strip(" .")
            m = None
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            def _thits(name):
                ex = [t for t in _open
                      if str(t.get("text", "")).lower() == name]
                return ex or [t for t in _open
                              if len(name) >= 3 and re.search(
                                  r"(?<![a-z])" + re.escape(name)
                                  + r"(?![a-z])",
                                  str(t.get("text", ""))
                                  .lower())]
            _h1, _h2 = _thits(_name), _thits(_dep)
            _cycle = False
            if len(_h1) == 1 and len(_h2) == 1:
                _seen, _cur = set(), str(
                    _h2[-1].get("text", "")).lower()
                while _cur and _cur not in _seen:
                    if _cur == str(_h1[-1].get(
                            "text", "")).lower() and _seen:
                        _cycle = True; break
                    _seen.add(_cur)
                    _cur = next(
                        ((x.get("depends_on") or "").lower()
                         for x in _open
                         if str(x.get("text", "")).lower()
                         == _cur), "")
            if len(_h1) > 1 or len(_h2) > 1:
                reply, tool = ("Ambiguous task — name both "
                               "exactly. Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _h1 or not _h2:
                reply, tool = ("No open task matching that "
                               "(add both first). Nothing "
                               "changed."), "life.refused"
            elif _h1[-1] is _h2[-1]:
                reply, tool = ("Task cannot depend on itself — "
                               "nothing changed."), "life.refused"
            elif _cycle:
                reply, tool = ("Task dependency cycle refused "
                               "named — nothing changed."), \
                    "life.refused"
            elif (_h1[-1].get("depends_on") or "").lower() == \
                    str(_h2[-1].get("text", "")).lower():
                reply, tool = ("Already depends on that — "
                               "deduped, nothing changed."), \
                    "life.dedupe"
            else:
                _row, _drow = _h1[-1], _h2[-1]
                _prev = _row.get("depends_on") or ""
                _row["depends_on"] = str(_drow["text"])
                _add_receipt(me, "life.task_dependency",
                             str(_row["text"]),
                             {"kind": "task_dependency",
                              "text": str(_row["text"]),
                              "prev": _prev})
                reply = (f"Task dependency set: {_row['text']} "
                         f"blocked by {_drow['text']} while it "
                         f"stays open (next moves name the "
                         f"blocker first; 'undo blocked' "
                         f"restores, 'task {_row['text']} clear "
                         f"dependency' clears).")
                tool = "life.task_dependency"
        elif (m := re.match(r"(?:expected income|expect)\s+"
                            r"(?:income\s+)?"
                            r"([a-z][a-z' \-]{0,40}?)\s+"
                            r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                            r"(?:\s+(?:(?:on|by|due)\s+)?"
                            r"((?:today|tomorrow|monday|tuesday|"
                            r"wednesday|thursday|friday|saturday|"
                            r"sunday|\d{4}-\d{2}-\d{2}|in \d{1,3} "
                            r"(?:days?|hours?|hrs?|h|minutes?|"
                            r"mins?))(?: at \d{1,2}(?::\d{2})?"
                            r"\s*(?:am|pm)?)?))?"
                            r"[.! ]*$", low)):
            _lab, _raw, _when = m.group(1).strip(), \
                m.group(2), (m.group(3) or "").strip(" .")
            m = None; _amt = _amount(_raw)
            _due, _dlab, _c = _parse_due(_when, me) if _when \
                else (0, "", "")
            if _when and not re.fullmatch(
                    r"(?:today|tomorrow|monday|tuesday|wednesday|"
                    r"thursday|friday|saturday|sunday|"
                    r"\d{4}-\d{2}-\d{2}|in \d{1,3} (?:days?|"
                    r"hours?|hrs?|h|minutes?|mins?))"
                    r"(?: at \d{1,2}(?::\d{2})?\s*(?:am|pm)?)?",
                    _when):
                reply, tool = ("Expected income when refused "
                               "named (tomorrow/weekday/date/"
                               "in N days), e.g. 'expected "
                               "income bonus 50000 on friday'. "
                               "Nothing changed."), \
                    "money.refused"
            elif _when and (not _due
                            or _due <= int(time.time())
                            or _due > 4102444800):
                reply, tool = ("Expected income date must be "
                               "future and within 2100. "
                               "Nothing changed."), \
                    "money.refused"
            elif not _amt or ("." in _raw
                              and not re.search(r"[km]$",
                                                _raw.strip())):
                reply, tool = ("Expected income amount whole "
                               "units, e.g. 'expected income "
                               "bonus 50000 on friday'. "
                               "Nothing changed."), \
                    "money.refused"
            elif set(re.split(r"[^a-z]+", _lab)) & {
                    "secret", "password", "token", "key", "api"} \
                    or _secret_shaped(_lab):
                reply, tool = ("Expected income label refused "
                               "(secret-shaped labels never "
                               "stored). Nothing changed."), \
                    "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = ("Money ledger cap (200) — "
                               "forget first."), "money.refused"
            elif any(r.get("kind") == "expected_income"
                     and r.get("label", "").lower() == _lab
                     and r.get("amount") == _amt
                     and (r.get("due_at") or 0) == _due
                     for r in _rows(me, "money")):
                reply, tool = ("Expected income already logged "
                               "exactly — deduped, nothing "
                               "double-counted."), "money.dedupe"
            else:
                row = {"id": _door_id("money", "exp" + _lab),
                       "kind": "expected_income",
                       "label": _lab[:80], "amount": _amt,
                       "due_day": 0, "due_label": _dlab,
                       "due_at": _due, "paid": False,
                       "future": True, "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.expected_income",
                             f"{_lab} {_amt}",
                             {"kind": "money_expected",
                              "text": row["id"]})
                mm = _money_math(me)
                reply = (f"Expected income logged: {_lab} "
                         f"{_amt:,}"
                         + (f" due {_dlab}" if _dlab else
                            " (undated, named)")
                         + f" — total expected "
                         f"{mm['expected_income_total']:,}, "
                         f"current {mm['current']} unchanged "
                         f"(not cash until received, seed "
                         f"excluded; projection 30d "
                         f"{mm.get('projection_30d')} includes "
                         f"expected due within 30d only; "
                         f"'received expected {_lab}' when it "
                         f"lands, 'undo expected' reverses).")
                tool = "money.expected_income"
        elif (m := re.match(r"received expected\s+"
                            r"([a-z][a-z' \-]{1,40}?)"
                            r"(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?"
                            r"[.! ]*$", low)):
            _lab, _raw = m.group(1).strip(), m.group(2)
            m = None
            _amt = _amount(_raw) if _raw else None
            _rows10 = [r for r in _rows(me, "money")
                       if r.get("kind") == "expected_income"]
            _exact = [r for r in _rows10
                      if r.get("label", "").lower() == _lab]
            _hits = _exact or [r for r in _rows10
                               if len(_lab) >= 3 and re.search(
                                   r"(?<![a-z])"
                                   + re.escape(_lab)
                                   + r"(?![a-z])",
                                   r.get("label", "").lower())]
            if _raw and (not _amt or ("." in _raw
                         and not re.search(r"[km]$",
                                           _raw.strip()))):
                reply, tool = ("Received amount whole units, "
                               "e.g. 'received expected bonus "
                               "20000'. Nothing changed."), \
                    "money.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous expected income — "
                               "name it exactly: "
                               + "; ".join(r["label"]
                                           for r in _hits[:5])
                               + ". Nothing changed."), \
                    "money.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No expected income matching "
                               "that (name it). Nothing "
                               "changed."), "money.refused"
            elif _amt is not None and _amt > _hits[-1]["amount"]:
                reply, tool = (f"Over-received refused named: "
                               f"expected "
                               f"{_hits[-1]['amount']:,} from "
                               f"{_hits[-1]['label']}, received "
                               f"{_amt:,} exceeds it. Nothing "
                               f"changed."), "money.refused"
            elif len(_rows(me, "money")) >= 200 and _amt \
                    is not None and _amt < _hits[-1]["amount"]:
                reply, tool = ("Money ledger cap (200) — "
                               "forget first."), "money.refused"
            else:
                _row = _hits[-1]; _lab = _row["label"]
                _amt = _amt if _amt is not None \
                    else _row["amount"]
                _prev_row = dict(_row)
                _inc = {"id": _door_id("money",
                                       "recvinc" + _lab),
                        "kind": "income",
                        "label": ("received " + _lab)[:80],
                        "amount": _amt, "due_day": 0,
                        "due_label": "", "due_at": 0,
                        "paid": False, "future": False,
                        "t": _stamp()}
                if _amt >= _row["amount"]:
                    me["money"] = [r for r in _rows(me, "money")
                                   if r is not _row] + [_inc]
                else:
                    _row["amount"] -= _amt
                    me["money"] = _rows(me, "money") + [_inc]
                me["money"] = me["money"][-200:]
                _add_receipt(me, "money.expected_received",
                             f"{_lab} {_amt}",
                             {"kind": "money_expected",
                              "text": _prev_row["id"],
                              "income_id": _inc["id"],
                              "row": _prev_row})
                mm = _money_math(me)
                _left = next((e["amount"] for e in
                              mm["expected_income"]
                              if e["label"].lower()
                              == _lab.lower()), 0)
                reply = (f"Received: {_lab} {_amt:,} — income "
                         f"logged so cash rises once, current "
                         f"{mm['current']}, expected left "
                         f"{_left:,} (total expected "
                         f"{mm['expected_income_total']:,}, "
                         f"seed excluded; 'undo received' "
                         f"restores the expectation).")
                tool = "money.expected_received"
        elif (m := re.match(r"research\s+(.+?)\s+"
                            r"(?:needs|at least)\s+(\d{1,2})\s+"
                            r"sources?[.! ]*$", low)) or \
                (m := re.match(r"research\s+(.+?)\s+"
                               r"min(?:imum)? sources?\s+"
                               r"(\d{1,2})[.! ]*$", low)):
            _q, _n = m.group(1).strip(" ?.!" ), int(m.group(2))
            m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend
                               if len(_q) >= 3
                               and _q in r.get("query", "")
                               .lower()]
            if not _hits:
                _hits = [r for r in _rows(me, "research")
                         if r.get("status") == "sourced"
                         and r.get("query", "").lower() == _q]
            if not 1 <= _n <= 10:
                reply, tool = ("Min sources 1-10, e.g. "
                               "'research solar needs 3 "
                               "sources'. Nothing changed."), \
                    "research.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous research — name it "
                               "exactly. Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching "
                               "that (queue it first). "
                               "Nothing changed."), \
                    "research.refused"
            elif (_hits[-1].get("min_sources") or 0) == _n:
                reply, tool = ("Min sources already that — "
                               "deduped, nothing changed."), \
                    "research.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("min_sources") or 0
                _row["min_sources"] = _n
                _add_receipt(me, "research.min_sources",
                             f"{_row['query'][:60]} needs "
                             f"{_n} sources",
                             {"kind": "research_min_sources",
                              "text": _row.get("id", ""),
                              "prev": _prev})
                reply = (f"Research brief set: {_row['query']} "
                         f"needs at least {_n} sources — a "
                         f"sourced result with fewer is "
                         f"refused at the seam (still "
                         f"research_unavailable_no_source_door, "
                         f"never faked; 'undo sources' "
                         f"restores).")
                tool = "research.min_sources"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?"
                            r"(?:hrv|heart rate variability)"
                            r"(?:\s+is)?[:\s]+(\d{1,3})"
                            r"\s*(?:ms)?[.! ]*$", low)):
            _v = int(m.group(1)); m = None
            if len(_rows(me, "health")) >= 200:
                reply, tool = ("Health log cap (200) — forget "
                               "first, nothing evicted "
                               "silently."), "health.refused"
            elif not 5 <= _v <= 300:
                reply, tool = ("HRV 5-300ms, e.g. 'hrv 65'. "
                               "Nothing logged."), \
                    "health.refused"
            else:
                row = {"id": _door_id("health", f"hrv{_v}"),
                       "kind": "hrv", "text": f"hrv {_v}ms",
                       "value": _v, "unit": "ms",
                       "date": "", "t": _stamp()}
                me["health"] = (_rows(me, "health") + [row])[-200:]
                _add_receipt(me, "health.hrv", row["text"],
                             {"kind": "health",
                              "text": row["id"]})
                adj = _health_adjustment(me)
                reply = (f"Health logged: hrv {_v}ms (recent "
                         f"avg {adj.get('hrv_avg_recent_ms')}"
                         f"ms). Tracking not diagnosis, no "
                         f"threshold verdict; 'undo hrv' "
                         f"reverses.")
                tool = "health.hrv"
        elif (m := re.match(r"task\s+(.+?)\s+energy\s+"
                            r"(low|medium|high)[.! ]*$", low)) \
                or (m := re.match(r"task\s+(.+?)\s+"
                                  r"(low|medium|high)\s+energy"
                                  r"[.! ]*$", low)):
            _name, _lvl = m.group(1).strip(" ."), m.group(2)
            m = None
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _open
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])"
                                   + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", ""))
                                   .lower())]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it "
                               "exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No open task matching that "
                               "(name it). Nothing changed."), \
                    "life.refused"
            elif (_hits[-1].get("energy_level") or "") == _lvl:
                reply, tool = ("Task energy already that — "
                               "deduped, nothing changed."), \
                    "life.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("energy_level") or ""
                _row["energy_level"] = _lvl
                _add_receipt(me, "life.task_energy",
                             str(_row["text"]),
                             {"kind": "task_energy",
                              "text": str(_row["text"]),
                              "prev": _prev})
                reply = (f"Task energy set: {_row['text']} is "
                         f"{_lvl} energy (plan puts low-energy "
                         f"ready tasks first when health says "
                         f"lighten; blockers still first; "
                         f"'undo task energy' restores).")
                tool = "life.task_energy"
        elif (m := re.match(r"(?:wishlist|add to wishlist)\s+"
                            r"([a-z][a-z' \-]{0,40}?)\s+"
                            r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                            r"[.! ]*$", low)):
            _lab, _raw = m.group(1).strip(), m.group(2)
            m = None; _amt = _amount(_raw)
            if not _amt or ("." in _raw and not re.search(
                    r"[km]$", _raw.strip())):
                reply, tool = ("Wishlist amount whole units, "
                               "e.g. 'wishlist keyboard "
                               "45000'. Nothing changed."), \
                    "money.refused"
            elif set(re.split(r"[^a-z]+", _lab)) & {
                    "secret", "password", "token", "key", "api"} \
                    or _secret_shaped(_lab):
                reply, tool = ("Wishlist label refused "
                               "(secret-shaped labels never "
                               "stored). Nothing changed."), \
                    "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = ("Money ledger cap (200) — "
                               "forget first."), "money.refused"
            elif any(r.get("kind") == "wishlist"
                     and r.get("label", "").lower() == _lab
                     and r.get("amount") == _amt
                     for r in _rows(me, "money")):
                reply, tool = ("Wishlist already logged exactly "
                               "— deduped, nothing "
                               "double-counted."), "money.dedupe"
            else:
                row = {"id": _door_id("money", "wish" + _lab),
                       "kind": "wishlist", "label": _lab[:80],
                       "amount": _amt, "due_day": 0,
                       "due_label": "", "due_at": 0,
                       "paid": False, "future": False,
                       "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.wishlist",
                             f"{_lab} {_amt}",
                             {"kind": "money_wishlist",
                              "text": row["id"]})
                mm = _money_math(me)
                _w = next(w for w in mm["wishlist"]
                          if w["label"].lower() == _lab
                          and w["amount"] == _amt)
                reply = (f"Wishlist logged: {_lab} {_amt:,} "
                         f"— total wishlist "
                         f"{mm['wishlist_total']:,}, "
                         f"affordable now "
                         f"{mm['wishlist_affordable']} "
                         f"(this one afford_now="
                         f"{_w['afford_now']}; not spent, "
                         f"current {mm['current']} unchanged, "
                         f"seed excluded; 'bought wishlist "
                         f"{_lab}' logs the expense once, "
                         f"'drop wishlist {_lab}' removes, "
                         f"'undo wishlist' reverses).")
                tool = "money.wishlist"
        elif (m := re.match(r"(?:drop|remove) wishlist\s+"
                            r"([a-z][a-z' \-]{0,40}?)[.! ]*$",
                            low)) or (m := re.match(
                                r"bought wishlist\s+"
                                r"([a-z][a-z' \-]{0,40}?)"
                                r"(?:\s+(\d[\d,]*(?:\.\d+)?"
                                r"\s*[km]?))?[.! ]*$", low)):
            _bought = low.startswith("bought")
            _lab = m.group(1).strip()
            _raw = m.group(2) if _bought else None
            _drop_amt = None
            if not _bought:
                _dm11 = re.match(
                    r"(.+?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)$",
                    _lab)
                if _dm11 and any(
                        r.get("kind") == "wishlist"
                        and r.get("label", "").lower()
                        == _dm11.group(1).strip()
                        for r in _rows(me, "money")):
                    _drop_amt = _amount(_dm11.group(2))
                    _lab = _dm11.group(1).strip()
            m = None
            _amt = _amount(_raw) if _raw else None
            _rows11 = [r for r in _rows(me, "money")
                       if r.get("kind") == "wishlist"]
            _exact = [r for r in _rows11
                      if r.get("label", "").lower() == _lab]
            _hits = _exact or [r for r in _rows11
                               if len(_lab) >= 3 and re.search(
                                   r"(?<![a-z])"
                                   + re.escape(_lab)
                                   + r"(?![a-z])",
                                   r.get("label", "").lower())]
            _want_amt = _amt if _bought else _drop_amt
            if len(_hits) > 1 and _want_amt is not None:
                _by_amt = [r for r in _hits
                           if r.get("amount") == _want_amt]
                if len(_by_amt) == 1: _hits = _by_amt
            if _raw and (not _amt or ("." in _raw
                         and not re.search(r"[km]$",
                                           _raw.strip()))):
                reply, tool = ("Bought amount whole units, "
                               "e.g. 'bought wishlist "
                               "keyboard 45000'. Nothing "
                               "changed."), "money.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous wishlist — name it "
                               "exactly: "
                               + "; ".join(r["label"]
                                           for r in _hits[:5])
                               + ". Nothing changed."), \
                    "money.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No wishlist item matching "
                               "that (name it). Nothing "
                               "changed."), "money.refused"
            else:
                _row = _hits[-1]; _lab = _row["label"]
                _prev_row = dict(_row)
                me["money"] = [r for r in _rows(me, "money")
                               if r is not _row]
                if _bought:
                    _amt = _amt if _amt is not None \
                        else _row["amount"]
                    _exp = {"id": _door_id(
                                "money", "wishbuy" + _lab),
                            "kind": "expense",
                            "label": _lab[:80],
                            "amount": _amt, "due_day": 0,
                            "due_label": "", "due_at": 0,
                            "paid": False, "future": False,
                            "t": _stamp()}
                    me["money"] = (me["money"] + [_exp])[-200:]
                    _add_receipt(
                        me, "money.wishlist_bought",
                        f"{_lab} {_amt}",
                        {"kind": "money_wishlist",
                         "text": _prev_row["id"],
                         "expense_id": _exp["id"],
                         "row": _prev_row})
                    mm = _money_math(me)
                    reply = (f"Bought: {_lab} {_amt:,} — "
                             f"expense logged once, current "
                             f"{mm['current']}, wishlist "
                             f"total "
                             f"{mm['wishlist_total']:,} "
                             + (f"(paid differs from "
                                f"wishlist price "
                                f"{_prev_row['amount']:,}, "
                                f"named) "
                                if _amt != _prev_row["amount"]
                                else "")
                             + (f"WARNING floor breached: "
                                f"after bills "
                                f"{mm.get('after_bills')} vs "
                                f"floor {mm['floor']:,} "
                                if mm.get("after_bills")
                                is not None and mm["floor"]
                                and mm["after_bills"]
                                < mm["floor"] else "")
                             + f"(seed excluded; 'undo "
                             f"bought' restores the wishlist "
                             f"item and removes the "
                             f"expense).")
                    tool = "money.wishlist_bought"
                else:
                    _add_receipt(
                        me, "money.wishlist_drop",
                        f"{_lab} {_row['amount']}",
                        {"kind": "money_wishlist",
                         "text": _prev_row["id"],
                         "row": _prev_row})
                    mm = _money_math(me)
                    reply = (f"Wishlist dropped: {_lab} "
                             f"{_row['amount']:,} — total "
                             f"wishlist "
                             f"{mm['wishlist_total']:,}, "
                             f"current {mm['current']} "
                             f"unchanged ('undo wishlist' "
                             f"restores).")
                    tool = "money.wishlist_drop"
        elif (m := re.match(r"research\s+(.+?)\s+"
                            r"(tag|untag)\s+"
                            r"([a-z][a-z0-9-]{1,23})[.! ]*$",
                            low)):
            _q, _verb, _tag = m.group(1).strip(" ?.!"), \
                m.group(2), m.group(3)
            m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend
                               if len(_q) >= 3
                               and _q in r.get("query", "")
                               .lower()]
            if _secret_shaped(_tag) or _tag in (
                    "secret", "password", "token", "key",
                    "api"):
                reply, tool = ("Tag refused (secret-shaped "
                               "never stored). Nothing "
                               "changed."), "research.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous research — name "
                               "it exactly. Nothing "
                               "changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching "
                               "that (queue it first). "
                               "Nothing changed."), \
                    "research.refused"
            elif _verb == "tag" and _tag in (
                    _hits[-1].get("tags") or []):
                reply, tool = ("Tag already there — deduped, "
                               "nothing changed."), \
                    "research.dedupe"
            elif _verb == "untag" and _tag not in (
                    _hits[-1].get("tags") or []):
                reply, tool = ("Tag not there — deduped, "
                               "nothing changed."), \
                    "research.dedupe"
            elif _verb == "tag" and len(
                    _hits[-1].get("tags") or []) >= 5:
                reply, tool = ("Research tag cap (5) — "
                               "untag first, nothing "
                               "evicted silently."), \
                    "research.refused"
            else:
                _row = _hits[-1]
                _prev = list(_row.get("tags") or [])
                _row["tags"] = (_prev + [_tag]
                                if _verb == "tag" else
                                [t for t in _prev
                                 if t != _tag])
                _add_receipt(me, "research.tag",
                             f"{_row['query'][:60]} "
                             f"{_verb} {_tag}",
                             {"kind": "research_tag",
                              "text": _row.get("id", ""),
                              "prev": _prev})
                reply = (f"Research {_verb}ged: "
                         f"{_row['query']} tags "
                         f"{_row['tags']} (still "
                         f"research_unavailable_no_source_"
                         f"door, never faked; 'undo tag' "
                         f"restores).")
                tool = "research.tag"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?"
                            r"vo2\s?max(?:\s+is)?[:\s]+"
                            r"(\d{1,3})\s*(?:ml/kg/min)?"
                            r"[.! ]*$", low)):
            _v = int(m.group(1)); m = None
            if len(_rows(me, "health")) >= 200:
                reply, tool = ("Health log cap (200) — forget "
                               "first, nothing evicted "
                               "silently."), "health.refused"
            elif not 10 <= _v <= 80:
                reply, tool = ("VO2 max 10-80, e.g. 'vo2 max "
                               "42'. Nothing logged."), \
                    "health.refused"
            elif any(r.get("kind") == "vo2_max"
                     and r.get("value") == _v
                     and str(r.get("t", ""))[:10]
                     == _stamp()[:10]
                     for r in _rows(me, "health")):
                reply, tool = ("VO2 max already logged today "
                               "at that value — deduped, "
                               "nothing double-counted."), \
                    "health.dedupe"
            else:
                row = {"id": _door_id("health", f"vo2{_v}"),
                       "kind": "vo2_max",
                       "text": f"vo2 max {_v}",
                       "value": _v, "unit": "ml/kg/min",
                       "date": "", "t": _stamp()}
                me["health"] = (_rows(me, "health") + [row])[-200:]
                _add_receipt(me, "health.vo2_max", row["text"],
                             {"kind": "health",
                              "text": row["id"]})
                adj = _health_adjustment(me)
                reply = (f"Health logged: vo2 max {_v} "
                         f"(recent avg "
                         f"{adj.get('vo2_max_avg_recent')}). "
                         f"Tracking not diagnosis, no "
                         f"threshold verdict; 'undo vo2' "
                         f"reverses.")
                tool = "health.vo2_max"
        elif (m := re.match(r"task\s+(.+?)\s+"
                            r"(?:location|at)\s+"
                            r"(home|office|errands|online|gym|"
                            r"school|clinic|outdoors)[.! ]*$",
                            low)):
            _name, _loc = m.group(1).strip(" ."), m.group(2)
            m = None
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _open
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])"
                                   + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", ""))
                                   .lower())]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it "
                               "exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No open task matching that "
                               "(name it). Nothing changed."), \
                    "life.refused"
            elif (_hits[-1].get("location") or "") == _loc:
                reply, tool = ("Task location already that — "
                               "deduped, nothing changed."), \
                    "life.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("location") or ""
                _row["location"] = _loc
                _add_receipt(me, "life.task_location",
                             str(_row["text"]),
                             {"kind": "task_location",
                              "text": str(_row["text"]),
                              "prev": _prev})
                _life = _doors_surface(me)["life"]
                reply = (f"Task location set: {_row['text']} "
                         f"at {_loc} (location counts "
                         f"{_life.get('location_counts')}; "
                         f"next moves batch same-location "
                         f"ready tasks; 'undo task location' "
                         f"restores).")
                tool = "life.task_location"
        elif (m := re.match(r"installment\s+"
                            r"([a-z][a-z' \-]{0,40}?)\s+"
                            r"(\d[\d,]*(?:\.\d+)?\s*[km]?)\s+"
                            r"(?:over\s+)?(\d{1,2})\s+months?"
                            r"[.! ]*$", low)):
            _lab, _raw, _mos = m.group(1).strip(), \
                m.group(2), int(m.group(3))
            m = None; _amt = _amount(_raw)
            if not _amt or ("." in _raw and not re.search(
                    r"[km]$", _raw.strip())) \
                    or not 2 <= _mos <= 60:
                reply, tool = ("Installment whole units over "
                               "2-60 months, e.g. 'installment "
                               "phone 60000 6 months'. Nothing "
                               "changed."), "money.refused"
            elif set(re.split(r"[^a-z]+", _lab)) & {
                    "secret", "password", "token", "key", "api"} \
                    or _secret_shaped(_lab):
                reply, tool = ("Installment label refused "
                               "(secret-shaped labels never "
                               "stored). Nothing changed."), \
                    "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = ("Money ledger cap (200) — "
                               "forget first."), "money.refused"
            elif any(r.get("kind") == "installment"
                     and r.get("label", "").lower() == _lab
                     and r.get("amount") == _amt
                     and r.get("months") == _mos
                     and (r.get("paid_amount") or 0) < _amt
                     for r in _rows(me, "money")):
                reply, tool = ("Installment already logged "
                               "exactly — deduped, nothing "
                               "double-counted."), "money.dedupe"
            else:
                row = {"id": _door_id("money", "inst" + _lab),
                       "kind": "installment", "label": _lab[:80],
                       "amount": _amt, "months": _mos,
                       "paid_amount": 0, "due_day": 0,
                       "due_label": "", "due_at": 0,
                       "paid": False, "future": False,
                       "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.installment",
                             f"{_lab} {_amt} {_mos}mo",
                             {"kind": "money_installment",
                              "text": row["id"]})
                mm = _money_math(me)
                _i = next(x for x in mm["installments"]
                          if x["label"].lower() == _lab
                          and x["amount"] == _amt
                          and x["months"] == _mos)
                reply = (f"Installment logged: {_lab} "
                         f"{_amt:,} over {_mos} months — "
                         f"{_i['monthly']:,}/month, remaining "
                         f"{_i['remaining']:,}, monthly total "
                         f"{mm['installment_monthly_total']:,} "
                         f"(not spent until paid, current "
                         f"{mm['current']} unchanged, seed "
                         f"excluded; 'paid installment "
                         f"{_lab}' logs one month once, "
                         f"'undo installment' reverses).")
                tool = "money.installment"
        elif (m := re.match(r"(?:paid|pay) installment\s+"
                            r"([a-z][a-z' \-]{0,40}?)"
                            r"(?:\s+(\d[\d,]*(?:\.\d+)?"
                            r"\s*[km]?))?[.! ]*$", low)) or \
                (m := re.match(r"(?:drop|cancel|remove) "
                               r"installment\s+"
                               r"([a-z][a-z' \-]{0,40}?)"
                               r"[.! ]*$", low)):
            _drop12 = low.split()[0] in ("drop", "cancel",
                                         "remove")
            _lab = m.group(1).strip()
            _raw = None if _drop12 else m.group(2)
            m = None
            _amt = _amount(_raw) if _raw else None
            _rows12 = [r for r in _rows(me, "money")
                       if r.get("kind") == "installment"]
            _exact = [r for r in _rows12
                      if r.get("label", "").lower() == _lab]
            _hits = _exact or [r for r in _rows12
                               if len(_lab) >= 3 and re.search(
                                   r"(?<![a-z])"
                                   + re.escape(_lab)
                                   + r"(?![a-z])",
                                   r.get("label", "").lower())]
            _active12 = [r for r in _hits
                         if (r.get("paid_amount") or 0)
                         < (r.get("amount") or 0)]
            if _active12:
                _hits = _active12
            if _raw and (not _amt or ("." in _raw
                         and not re.search(r"[km]$",
                                           _raw.strip()))):
                reply, tool = ("Installment payment whole "
                               "units, e.g. 'paid installment "
                               "phone 10000'. Nothing "
                               "changed."), "money.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous installment — name "
                               "it exactly: "
                               + "; ".join(r["label"]
                                           for r in _hits[:5])
                               + ". Nothing changed."), \
                    "money.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No installment matching that "
                               "(name it). Nothing changed."), \
                    "money.refused"
            else:
                _row = _hits[-1]; _lab = _row["label"]
                _prev_row = dict(_row)
                if _drop12:
                    me["money"] = [r for r in _rows(me, "money")
                                   if r is not _row]
                    _add_receipt(
                        me, "money.installment_drop",
                        f"{_lab} {_row['amount']}",
                        {"kind": "money_installment",
                         "text": _prev_row["id"],
                         "row": _prev_row})
                    mm = _money_math(me)
                    reply = (f"Installment dropped: {_lab} "
                             f"remaining "
                             f"{_row['amount'] - (_row.get('paid_amount') or 0):,} "
                             f"— payments already logged stay "
                             f"spent, current {mm['current']} "
                             f"('undo installment' restores "
                             f"the plan).")
                    tool = "money.installment_drop"
                else:
                    _remain = _row["amount"] - (
                        _row.get("paid_amount") or 0)
                    _monthly = -(-_row["amount"]
                                 // max(1, _row.get("months")
                                        or 1))
                    _amt = _amt if _amt is not None else min(
                        _monthly, _remain)
                    if _remain <= 0:
                        reply, tool = (
                            "Installment already fully paid "
                            "— deduped, nothing "
                            "double-counted."), "money.dedupe"
                    elif _amt > _remain:
                        reply, tool = (
                            f"Payment {_amt:,} exceeds "
                            f"remaining {_remain:,} — "
                            f"refused named, nothing "
                            f"changed."), "money.refused"
                    elif len(_rows(me, "money")) >= 200:
                        reply, tool = (
                            "Money ledger cap (200) — "
                            "forget first, payment not "
                            "half-logged."), "money.refused"
                    else:
                        _row["paid_amount"] = (
                            _row.get("paid_amount") or 0) + _amt
                        _exp = {"id": _door_id(
                                    "money", "instpay" + _lab),
                                "kind": "expense",
                                "label": _lab[:80],
                                "amount": _amt, "due_day": 0,
                                "due_label": "", "due_at": 0,
                                "paid": False, "future": False,
                                "t": _stamp()}
                        me["money"] = (_rows(me, "money")
                                       + [_exp])[-200:]
                        _add_receipt(
                            me, "money.installment_paid",
                            f"{_lab} {_amt}",
                            {"kind": "money_installment",
                             "text": _prev_row["id"],
                             "expense_id": _exp["id"],
                             "prev_paid": _prev_row.get(
                                 "paid_amount") or 0})
                        mm = _money_math(me)
                        _left = _row["amount"] - _row[
                            "paid_amount"]
                        reply = (f"Installment paid: {_lab} "
                                 f"{_amt:,} — expense logged "
                                 f"once, remaining "
                                 f"{_left:,}, current "
                                 f"{mm['current']} (seed "
                                 f"excluded; 'undo paid "
                                 f"installment' restores "
                                 f"remaining and removes the "
                                 f"expense).")
                        tool = "money.installment_paid"
        elif (m := re.match(r"research\s+(.+?)\s+"
                            r"(?:format\s+(table|brief|list|"
                            r"timeline|comparison)|"
                            r"clear format|format clear)"
                            r"[.! ]*$", low)):
            _q = m.group(1).strip(" ?.!")
            _fmt = m.group(2) or ""
            m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend
                               if len(_q) >= 3
                               and _q in r.get("query", "")
                               .lower()]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous research — name "
                               "it exactly. Nothing "
                               "changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching "
                               "that (queue it first). "
                               "Nothing changed."), \
                    "research.refused"
            elif (_hits[-1].get("format") or "") == _fmt:
                reply, tool = ("Research format already that "
                               "— deduped, nothing "
                               "changed."), "research.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("format") or ""
                _row["format"] = _fmt
                _add_receipt(me, "research.format",
                             f"{_row['query'][:60]} format "
                             f"{_fmt or 'cleared'}",
                             {"kind": "research_format",
                              "text": _row.get("id", ""),
                              "query": _row.get("query", ""),
                              "prev": _prev})
                reply = (f"Research format "
                         f"{_fmt or 'cleared'}: "
                         f"{_row['query']} (still "
                         f"research_unavailable_no_source_"
                         f"door, never faked; 'undo format' "
                         f"restores).")
                tool = "research.format"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?"
                            r"body\s?fat(?:\s+is)?[:\s]+"
                            r"(\d{1,2}(?:\.\d)?)\s*%?"
                            r"[.! ]*$", low)):
            _v = float(m.group(1)); m = None
            _vs = f"{_v:g}"
            if len(_rows(me, "health")) >= 200:
                reply, tool = ("Health log cap (200) — forget "
                               "first, nothing evicted "
                               "silently."), "health.refused"
            elif not 3 <= _v <= 60:
                reply, tool = ("Body fat 3-60%, e.g. 'body "
                               "fat 18'. Nothing logged."), \
                    "health.refused"
            elif any(r.get("kind") == "body_fat"
                     and r.get("value") == _v
                     and str(r.get("t", ""))[:10]
                     == _stamp()[:10]
                     for r in _rows(me, "health")):
                reply, tool = ("Body fat already logged "
                               "exactly today — deduped, "
                               "nothing double-counted."), \
                    "health.dedupe"
            else:
                row = {"id": _door_id("health",
                                      f"bodyfat{_vs}"),
                       "kind": "body_fat",
                       "text": f"body fat {_vs}%",
                       "value": _v, "unit": "%",
                       "date": "", "t": _stamp()}
                me["health"] = (_rows(me, "health") + [row])[-200:]
                _add_receipt(me, "health.body_fat", row["text"],
                             {"kind": "health",
                              "text": row["id"]})
                adj = _health_adjustment(me)
                reply = (f"Health logged: body fat {_vs}% "
                         f"(recent avg "
                         f"{adj.get('body_fat_avg_recent')}). "
                         f"Tracking not diagnosis, no "
                         f"threshold verdict; 'undo body "
                         f"fat' reverses.")
                tool = "health.body_fat"
        elif (m := re.match(r"task\s+(.+?)\s+"
                            r"(?:waiting on\s+"
                            r"([a-z][a-z' \-]{0,40}?)|"
                            r"(?:not waiting|clear waiting))"
                            r"[.! ]*$", low)):
            _name = m.group(1).strip(" .")
            _who = (m.group(2) or "").strip()
            m = None
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _open
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])"
                                   + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", ""))
                                   .lower())]
            if _who and (set(re.split(r"[^a-z]+", _who)) & {
                    "secret", "password", "token", "key", "api"}
                    or _secret_shaped(_who)):
                reply, tool = ("Waiting-on name refused "
                               "(secret-shaped names never "
                               "stored). Nothing changed."), \
                    "life.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it "
                               "exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No open task matching that "
                               "(name it). Nothing changed."), \
                    "life.refused"
            elif (_hits[-1].get("waiting_on") or "") == _who:
                reply, tool = ("Task waiting state already "
                               "that — deduped, nothing "
                               "changed."), "life.dedupe"
            else:
                _row = _hits[-1]
                _prev = _row.get("waiting_on") or ""
                _row["waiting_on"] = _who
                _add_receipt(me, "life.task_waiting",
                             str(_row["text"]),
                             {"kind": "task_waiting",
                              "text": str(_row["text"]),
                              "prev": _prev})
                _life = _doors_surface(me)["life"]
                reply = (f"Task waiting "
                         + (f"on {_who}: {_row['text']}"
                            if _who else
                            f"cleared: {_row['text']}")
                         + f" (waiting counts "
                         f"{_life.get('waiting_counts')}; "
                         f"next moves follow up waiting "
                         f"tasks; 'undo task waiting' "
                         f"restores).")
                tool = "life.task_waiting"
        elif (m := re.match(r"refund\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Refund whole units, e.g. 'refund keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Refund label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="refund" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Refund already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","refund"+_lab),"kind":"refund","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.refund",f"{_lab} {_amt}",{"kind":"money_refund","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Refund logged: {_lab} {_amt:,} expected — remaining {_amt:,}, refund total {mm['refund_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received refund {_lab}' logs income once, 'undo refund' reverses).")
                tool="money.refund"
        elif (m := re.match(r"received refund\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) refund\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop13=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop13 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows13=[r for r in _rows(me,"money") if r.get("kind")=="refund"]
            _exact=[r for r in _rows13 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows13 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Refund received whole units, e.g. 'received refund keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous refund — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No refund matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop13:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.refund_drop",f"{_lab} {_row['amount']}",{"kind":"money_refund","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Refund dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo refund' restores).")
                    tool="money.refund_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Refund already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Refund {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, refund not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","refundin"+_lab),"kind":"income","label":("refund "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.refund_received",f"{_lab} {_amt}",{"kind":"money_refund","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Refund received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received refund' restores remaining and removes income).")
                        tool="money.refund_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:audience\s+(self|team|investors|clients|public)|clear audience|audience clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _aud=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("audience") or "")==_aud:
                reply,tool=("Research audience already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("audience") or ""; _row["audience"]=_aud
                _add_receipt(me,"research.audience",f"{_row['query'][:60]} audience {_aud or 'cleared'}",{"kind":"research_audience","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_aud})
                reply=(f"Research audience {_aud or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo audience' restores).")
                tool="research.audience"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?muscle(?:\s+mass)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:kg)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 10<=_v<=100:
                reply,tool=("Muscle mass 10-100kg, e.g. 'muscle mass 32kg'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="muscle_mass" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Muscle mass already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"muscle{_vs}"),"kind":"muscle_mass","text":f"muscle mass {_vs}kg","value":_v,"unit":"kg","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.muscle_mass",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: muscle mass {_vs}kg (recent avg {adj.get('muscle_mass_avg_recent_kg')}kg). Tracking not diagnosis, no threshold verdict; 'undo muscle mass' reverses.")
                tool="health.muscle_mass"
        elif (m := re.match(r"task\s+(.+?)\s+(?:size\s+(small|medium|large)|clear size|size clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _size=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("size") or "")==_size:
                reply,tool=("Task size already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("size") or ""; _row["size"]=_size
                _add_receipt(me,"life.task_size",str(_row["text"]),{"kind":"task_size","text":str(_row["text"]),"prev":_prev,"value":_size})
                _life=_doors_surface(me)["life"]
                reply=(f"Task size {_size or 'cleared'}: {_row['text']} (ready size counts {_life.get('size_counts')}; next moves small ready first; 'undo task size' restores).")
                tool="life.task_size"
        elif (m := re.match(r"cashback\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Cashback whole units, e.g. 'cashback keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Cashback label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="cashback" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Cashback already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","cashback"+_lab),"kind":"cashback","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.cashback",f"{_lab} {_amt}",{"kind":"money_cashback","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Cashback logged: {_lab} {_amt:,} expected — remaining {_amt:,}, cashback total {mm['cashback_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received cashback {_lab}' logs income once, 'undo cashback' reverses).")
                tool="money.cashback"
        elif (m := re.match(r"received cashback\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) cashback\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop14=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop14 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows14=[r for r in _rows(me,"money") if r.get("kind")=="cashback"]
            _exact=[r for r in _rows14 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows14 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Cashback received whole units, e.g. 'received cashback keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous cashback — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No cashback matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop14:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.cashback_drop",f"{_lab} {_row['amount']}",{"kind":"money_cashback","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Cashback dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo cashback' restores).")
                    tool="money.cashback_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Cashback already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Cashback {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, cashback not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","cashbackin"+_lab),"kind":"income","label":("cashback "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.cashback_received",f"{_lab} {_amt}",{"kind":"money_cashback","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Cashback received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received cashback' restores remaining and removes income).")
                        tool="money.cashback_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:language\s+(en|es|fr|de|pt|ar|hi|yo)|clear language|language clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _lang=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("language") or "")==_lang:
                reply,tool=("Research language already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("language") or ""; _row["language"]=_lang
                _add_receipt(me,"research.language",f"{_row['query'][:60]} language {_lang or 'cleared'}",{"kind":"research_language","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_lang})
                reply=(f"Research language {_lang or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo language' restores).")
                tool="research.language"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?waist(?:\s+circumference)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:cm)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 40<=_v<=200:
                reply,tool=("Waist 40-200cm, e.g. 'waist 84cm'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="waist" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Waist already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"waist{_vs}"),"kind":"waist","text":f"waist {_vs}cm","value":_v,"unit":"cm","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.waist",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: waist {_vs}cm (recent avg {adj.get('waist_avg_recent_cm')}cm). Tracking not diagnosis, no threshold verdict; 'undo waist' reverses.")
                tool="health.waist"
        elif (m := re.match(r"task\s+(.+?)\s+(?:impact\s+(low|medium|high)|clear impact|impact clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _impact=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("impact") or "")==_impact:
                reply,tool=("Task impact already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("impact") or ""; _row["impact"]=_impact
                _add_receipt(me,"life.task_impact",str(_row["text"]),{"kind":"task_impact","text":str(_row["text"]),"prev":_prev,"value":_impact})
                _life=_doors_surface(me)["life"]
                reply=(f"Task impact {_impact or 'cleared'}: {_row['text']} (ready impact counts {_life.get('impact_counts')}; next moves high impact ready first; 'undo task impact' restores).")
                tool="life.task_impact"
        elif (m := re.match(r"reimbursement\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Reimbursement whole units, e.g. 'reimbursement keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Reimbursement label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="reimbursement" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Reimbursement already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","reimbursement"+_lab),"kind":"reimbursement","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.reimbursement",f"{_lab} {_amt}",{"kind":"money_reimbursement","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Reimbursement logged: {_lab} {_amt:,} expected — remaining {_amt:,}, reimbursement total {mm['reimbursement_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received reimbursement {_lab}' logs income once, 'undo reimbursement' reverses).")
                tool="money.reimbursement"
        elif (m := re.match(r"received reimbursement\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) reimbursement\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop15=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop15 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows15=[r for r in _rows(me,"money") if r.get("kind")=="reimbursement"]
            _exact=[r for r in _rows15 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows15 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Reimbursement received whole units, e.g. 'received reimbursement keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous reimbursement — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No reimbursement matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop15:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.reimbursement_drop",f"{_lab} {_row['amount']}",{"kind":"money_reimbursement","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Reimbursement dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo reimbursement' restores).")
                    tool="money.reimbursement_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Reimbursement already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Reimbursement {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, reimbursement not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","reimbursementin"+_lab),"kind":"income","label":("reimbursement "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.reimbursement_received",f"{_lab} {_amt}",{"kind":"money_reimbursement","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Reimbursement received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received reimbursement' restores remaining and removes income).")
                        tool="money.reimbursement_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:depth\s+(quick|standard|deep)|clear depth|depth clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _depth=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("depth") or "")==_depth:
                reply,tool=("Research depth already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("depth") or ""; _row["depth"]=_depth
                _add_receipt(me,"research.depth",f"{_row['query'][:60]} depth {_depth or 'cleared'}",{"kind":"research_depth","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_depth})
                reply=(f"Research depth {_depth or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo depth' restores).")
                tool="research.depth"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?hip(?:\s+circumference)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:cm)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 50<=_v<=220:
                reply,tool=("Hip 50-220cm, e.g. 'hip 95cm'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="hip" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Hip already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"hip{_vs}"),"kind":"hip","text":f"hip {_vs}cm","value":_v,"unit":"cm","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.hip",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: hip {_vs}cm (recent avg {adj.get('hip_avg_recent_cm')}cm). Tracking not diagnosis, no threshold verdict; 'undo hip' reverses.")
                tool="health.hip"
        elif (m := re.match(r"task\s+(.+?)\s+(?:difficulty\s+(easy|medium|hard)|clear difficulty|difficulty clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _difficulty=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("difficulty") or "")==_difficulty:
                reply,tool=("Task difficulty already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("difficulty") or ""; _row["difficulty"]=_difficulty
                _add_receipt(me,"life.task_difficulty",str(_row["text"]),{"kind":"task_difficulty","text":str(_row["text"]),"prev":_prev,"value":_difficulty})
                _life=_doors_surface(me)["life"]
                reply=(f"Task difficulty {_difficulty or 'cleared'}: {_row['text']} (ready difficulty counts {_life.get('difficulty_counts')}; next moves easy difficulty ready first; 'undo task difficulty' restores).")
                tool="life.task_difficulty"
        elif (m := re.match(r"deposit\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Deposit whole units, e.g. 'deposit keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Deposit label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="deposit" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Deposit already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","deposit"+_lab),"kind":"deposit","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.deposit",f"{_lab} {_amt}",{"kind":"money_deposit","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Deposit logged: {_lab} {_amt:,} expected — remaining {_amt:,}, deposit total {mm['deposit_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received deposit {_lab}' logs income once, 'undo deposit' reverses).")
                tool="money.deposit"
        elif (m := re.match(r"received deposit\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) deposit\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop16=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop16 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows16=[r for r in _rows(me,"money") if r.get("kind")=="deposit"]
            _exact=[r for r in _rows16 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows16 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Deposit received whole units, e.g. 'received deposit keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous deposit — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No deposit matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop16:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.deposit_drop",f"{_lab} {_row['amount']}",{"kind":"money_deposit","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Deposit dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo deposit' restores).")
                    tool="money.deposit_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Deposit already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Deposit {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, deposit not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","depositin"+_lab),"kind":"income","label":("deposit "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.deposit_received",f"{_lab} {_amt}",{"kind":"money_deposit","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Deposit received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received deposit' restores remaining and removes income).")
                        tool="money.deposit_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:tone\s+(formal|casual|technical)|clear tone|tone clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _tone=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("tone") or "")==_tone:
                reply,tool=("Research tone already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("tone") or ""; _row["tone"]=_tone
                _add_receipt(me,"research.tone",f"{_row['query'][:60]} tone {_tone or 'cleared'}",{"kind":"research_tone","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_tone})
                reply=(f"Research tone {_tone or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo tone' restores).")
                tool="research.tone"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?chest(?:\s+circumference)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:cm)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 50<=_v<=200:
                reply,tool=("Chest 50-200cm, e.g. 'chest 95cm'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="chest" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Chest already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"chest{_vs}"),"kind":"chest","text":f"chest {_vs}cm","value":_v,"unit":"cm","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.chest",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: chest {_vs}cm (recent avg {adj.get('chest_avg_recent_cm')}cm). Tracking not diagnosis, no threshold verdict; 'undo chest' reverses.")
                tool="health.chest"
        elif (m := re.match(r"task\s+(.+?)\s+(?:context\s+(home|work|errand)|clear context|context clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _context=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("context") or "")==_context:
                reply,tool=("Task context already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("context") or ""; _row["context"]=_context
                _add_receipt(me,"life.task_context",str(_row["text"]),{"kind":"task_context","text":str(_row["text"]),"prev":_prev,"value":_context})
                _life=_doors_surface(me)["life"]
                reply=(f"Task context {_context or 'cleared'}: {_row['text']} (ready context counts {_life.get('context_counts')}; next moves home context ready first; 'undo task context' restores).")
                tool="life.task_context"
        elif (m := re.match(r"advance\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Advance whole units, e.g. 'advance keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Advance label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="advance" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Advance already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","advance"+_lab),"kind":"advance","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.advance",f"{_lab} {_amt}",{"kind":"money_advance","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Advance logged: {_lab} {_amt:,} expected — remaining {_amt:,}, advance total {mm['advance_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received advance {_lab}' logs income once, 'undo advance' reverses).")
                tool="money.advance"
        elif (m := re.match(r"received advance\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) advance\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop17=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop17 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows17=[r for r in _rows(me,"money") if r.get("kind")=="advance"]
            _exact=[r for r in _rows17 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows17 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Advance received whole units, e.g. 'received advance keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous advance — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No advance matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop17:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.advance_drop",f"{_lab} {_row['amount']}",{"kind":"money_advance","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Advance dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo advance' restores).")
                    tool="money.advance_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Advance already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Advance {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, advance not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","advancein"+_lab),"kind":"income","label":("advance "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.advance_received",f"{_lab} {_amt}",{"kind":"money_advance","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Advance received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received advance' restores remaining and removes income).")
                        tool="money.advance_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:scope\s+(narrow|broad|global)|clear scope|scope clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _scp17=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("scope") or "")==_scp17:
                reply,tool=("Research scope already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("scope") or ""; _row["scope"]=_scp17
                _add_receipt(me,"research.scope",f"{_row['query'][:60]} scope {_scp17 or 'cleared'}",{"kind":"research_scope","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_scp17})
                reply=(f"Research scope {_scp17 or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo scope' restores).")
                tool="research.scope"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?neck(?:\s+circumference)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:cm)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 20<=_v<=80:
                reply,tool=("Neck 20-80cm, e.g. 'neck 38cm'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="neck" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Neck already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"neck{_vs}"),"kind":"neck","text":f"neck {_vs}cm","value":_v,"unit":"cm","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.neck",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: neck {_vs}cm (recent avg {adj.get('neck_avg_recent_cm')}cm). Tracking not diagnosis, no threshold verdict; 'undo neck' reverses.")
                tool="health.neck"
        elif (m := re.match(r"task\s+(.+?)\s+(?:urgency\s+(low|normal|high)|clear urgency|urgency clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _urg17=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("urgency") or "")==_urg17:
                reply,tool=("Task urgency already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("urgency") or ""; _row["urgency"]=_urg17
                _add_receipt(me,"life.task_urgency",str(_row["text"]),{"kind":"task_urgency","text":str(_row["text"]),"prev":_prev,"value":_urg17})
                _life=_doors_surface(me)["life"]
                reply=(f"Task urgency {_urg17 or 'cleared'}: {_row['text']} (ready urgency counts {_life.get('urgency_counts')}; next moves high urgency ready first; 'undo task urgency' restores).")
                tool="life.task_urgency"
        elif (m := re.match(r"grant\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Grant whole units, e.g. 'grant keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Grant label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="grant" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Grant already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","grant"+_lab),"kind":"grant","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.grant",f"{_lab} {_amt}",{"kind":"money_grant","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Grant logged: {_lab} {_amt:,} expected — remaining {_amt:,}, grant total {mm['grant_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received grant {_lab}' logs income once, 'undo grant' reverses).")
                tool="money.grant"
        elif (m := re.match(r"received grant\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) grant\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop17=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop17 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows17=[r for r in _rows(me,"money") if r.get("kind")=="grant"]
            _exact=[r for r in _rows17 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows17 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Grant received whole units, e.g. 'received grant keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous grant — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No grant matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop17:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.grant_drop",f"{_lab} {_row['amount']}",{"kind":"money_grant","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Grant dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo grant' restores).")
                    tool="money.grant_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Grant already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Grant {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, grant not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","grantin"+_lab),"kind":"income","label":("grant "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.grant_received",f"{_lab} {_amt}",{"kind":"money_grant","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Grant received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received grant' restores remaining and removes income).")
                        tool="money.grant_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:method\s+(survey|interview|experiment)|clear method|method clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _scp17=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("method") or "")==_scp17:
                reply,tool=("Research method already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("method") or ""; _row["method"]=_scp17
                _add_receipt(me,"research.method",f"{_row['query'][:60]} method {_scp17 or 'cleared'}",{"kind":"research_method","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_scp17})
                reply=(f"Research method {_scp17 or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo method' restores).")
                tool="research.method"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?calf(?:\s+circumference)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:cm)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 20<=_v<=70:
                reply,tool=("Calf 20-70cm, e.g. 'calf 38cm'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="calf" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Calf already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"calf{_vs}"),"kind":"calf","text":f"calf {_vs}cm","value":_v,"unit":"cm","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.calf",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: calf {_vs}cm (recent avg {adj.get('calf_avg_recent_cm')}cm). Tracking not diagnosis, no threshold verdict; 'undo calf' reverses.")
                tool="health.calf"
        elif (m := re.match(r"task\s+(.+?)\s+(?:window\s+(morning|afternoon|evening)|clear window|window clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _urg17=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("window") or "")==_urg17:
                reply,tool=("Task window already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("window") or ""; _row["window"]=_urg17
                _add_receipt(me,"life.task_window",str(_row["text"]),{"kind":"task_window","text":str(_row["text"]),"prev":_prev,"value":_urg17})
                _life=_doors_surface(me)["life"]
                reply=(f"Task window {_urg17 or 'cleared'}: {_row['text']} (ready window counts {_life.get('window_counts')}; next moves morning window ready first; 'undo task window' restores).")
                tool="life.task_window"
        elif (m := re.match(r"stipend\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Stipend whole units, e.g. 'stipend keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Stipend label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="stipend" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Stipend already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","stipend"+_lab),"kind":"stipend","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.stipend",f"{_lab} {_amt}",{"kind":"money_stipend","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Stipend logged: {_lab} {_amt:,} expected — remaining {_amt:,}, stipend total {mm['stipend_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received stipend {_lab}' logs income once, 'undo stipend' reverses).")
                tool="money.stipend"
        elif (m := re.match(r"received stipend\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) stipend\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop18=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop18 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows18=[r for r in _rows(me,"money") if r.get("kind")=="stipend"]
            _exact=[r for r in _rows18 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows18 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Stipend received whole units, e.g. 'received stipend keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous stipend — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No stipend matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop18:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.stipend_drop",f"{_lab} {_row['amount']}",{"kind":"money_stipend","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Stipend dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo stipend' restores).")
                    tool="money.stipend_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Stipend already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Stipend {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, stipend not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","stipendin"+_lab),"kind":"income","label":("stipend "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.stipend_received",f"{_lab} {_amt}",{"kind":"money_stipend","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Stipend received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received stipend' restores remaining and removes income).")
                        tool="money.stipend_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:cadence\s+(daily|weekly|monthly)|clear cadence|cadence clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _scp17=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("cadence") or "")==_scp17:
                reply,tool=("Research cadence already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("cadence") or ""; _row["cadence"]=_scp17
                _add_receipt(me,"research.cadence",f"{_row['query'][:60]} cadence {_scp17 or 'cleared'}",{"kind":"research_cadence","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_scp17})
                reply=(f"Research cadence {_scp17 or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo cadence' restores).")
                tool="research.cadence"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?forearm(?:\s+circumference)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:cm)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 15<=_v<=45:
                reply,tool=("Forearm 15-45cm, e.g. 'forearm 28cm'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="forearm" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Forearm already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"forearm{_vs}"),"kind":"forearm","text":f"forearm {_vs}cm","value":_v,"unit":"cm","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.forearm",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: forearm {_vs}cm (recent avg {adj.get('forearm_avg_recent_cm')}cm). Tracking not diagnosis, no threshold verdict; 'undo forearm' reverses.")
                tool="health.forearm"
        elif (m := re.match(r"task\s+(.+?)\s+(?:mode\s+(solo|pair|group)|clear mode|mode clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _urg17=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("mode") or "")==_urg17:
                reply,tool=("Task mode already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("mode") or ""; _row["mode"]=_urg17
                _add_receipt(me,"life.task_mode",str(_row["text"]),{"kind":"task_mode","text":str(_row["text"]),"prev":_prev,"value":_urg17})
                _life=_doors_surface(me)["life"]
                reply=(f"Task mode {_urg17 or 'cleared'}: {_row['text']} (ready mode counts {_life.get('mode_counts')}; next moves solo mode ready first; 'undo task mode' restores).")
                tool="life.task_mode"
        elif (m := re.match(r"dividend\s+([a-z][a-z' \-]{0,40}?)\s+(\d[\d,]*(?:\.\d+)?\s*[km]?)[.! ]*$", low)):
            _lab,_raw=m.group(1).strip(),m.group(2); m=None; _amt=_amount(_raw)
            if not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip())):
                reply,tool=("Dividend whole units, e.g. 'dividend keyboard 45000'. Nothing changed."),"money.refused"
            elif set(re.split(r"[^a-z]+",_lab)) & {"secret","password","token","key","api","apikey","not","never","received","drop","cancel","remove","refund","cashback","reimbursement","deposit","advance","grant","stipend","dividend"} or _secret_shaped(_lab):
                reply,tool=("Dividend label refused (secret/reserved/negation labels never stored). Nothing changed."),"money.refused"
            elif len(_rows(me,"money"))>=200:
                reply,tool=("Money ledger cap (200) — forget first."),"money.refused"
            elif any(r.get("kind")=="dividend" and r.get("label","").lower()==_lab and r.get("amount")==_amt and (r.get("paid_amount") or 0)<_amt for r in _rows(me,"money")):
                reply,tool=("Dividend already logged exactly — deduped, nothing double-counted."),"money.dedupe"
            else:
                row={"id":_door_id("money","dividend"+_lab),"kind":"dividend","label":_lab[:80],"amount":_amt,"paid_amount":0,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                me["money"]=(_rows(me,"money")+[row])[-200:]
                _add_receipt(me,"money.dividend",f"{_lab} {_amt}",{"kind":"money_dividend","text":row["id"],"row_amount":_amt})
                mm=_money_math(me)
                reply=(f"Dividend logged: {_lab} {_amt:,} expected — remaining {_amt:,}, dividend total {mm['dividend_remaining_total']:,} (not cash until received, current {mm['current']} unchanged, seed excluded; 'received dividend {_lab}' logs income once, 'undo dividend' reverses).")
                tool="money.dividend"
        elif (m := re.match(r"received dividend\s+([a-z][a-z' \-]{0,40}?)(?:\s+(\d[\d,]*(?:\.\d+)?\s*[km]?))?[.! ]*$", low)) or (m := re.match(r"(?:drop|cancel|remove) dividend\s+([a-z][a-z' \-]{0,40}?)[.! ]*$", low)):
            _drop19=low.split()[0] in ("drop","cancel","remove"); _lab=m.group(1).strip(); _raw=None if _drop19 else m.group(2); m=None; _amt=_amount(_raw) if _raw else None
            _rows19=[r for r in _rows(me,"money") if r.get("kind")=="dividend"]
            _exact=[r for r in _rows19 if r.get("label","").lower()==_lab]
            _hits=_exact or [r for r in _rows19 if len(_lab)>=3 and re.search(r"(?<![a-z])"+re.escape(_lab)+r"(?![a-z])",r.get("label","").lower())]
            _active=[r for r in _hits if (r.get("paid_amount") or 0)<(r.get("amount") or 0)]
            if _active and (_exact or len(_hits)==1): _hits=_active
            if _raw and (not _amt or ("." in _raw and not re.search(r"[km]$",_raw.strip()))):
                reply,tool=("Dividend received whole units, e.g. 'received dividend keyboard 45000'. Nothing changed."),"money.refused"
            elif len(_hits)>1:
                reply,tool=("Ambiguous dividend — name it exactly: "+"; ".join(r["label"] for r in _hits[:5])+". Nothing changed."),"money.refused-ambiguous"
            elif not _hits:
                reply,tool=("No dividend matching that (name it). Nothing changed."),"money.refused"
            else:
                _row=_hits[-1]; _lab=_row["label"]; _prev_row=dict(_row)
                if _drop19:
                    me["money"]=[r for r in _rows(me,"money") if r is not _row]
                    _add_receipt(me,"money.dividend_drop",f"{_lab} {_row['amount']}",{"kind":"money_dividend","text":_prev_row["id"],"row":_prev_row,"row_amount":_row["amount"]})
                    mm=_money_math(me)
                    reply=(f"Dividend dropped: {_lab} remaining {_row['amount']-(_row.get('paid_amount') or 0):,} — income already logged stays, current {mm['current']} ('undo dividend' restores).")
                    tool="money.dividend_drop"
                else:
                    _remain=_row["amount"]-(_row.get("paid_amount") or 0); _amt=_amt if _amt is not None else _remain
                    if _remain<=0:
                        reply,tool=("Dividend already fully received — deduped, nothing double-counted."),"money.dedupe"
                    elif _amt>_remain:
                        reply,tool=(f"Dividend {_amt:,} exceeds remaining {_remain:,} — refused named, nothing changed."),"money.refused"
                    elif len(_rows(me,"money"))>=200:
                        reply,tool=("Money ledger cap (200) — forget first, dividend not half-logged."),"money.refused"
                    else:
                        _row["paid_amount"]=(_row.get("paid_amount") or 0)+_amt
                        _inc={"id":_door_id("money","dividendin"+_lab),"kind":"income","label":("dividend "+_lab)[:80],"amount":_amt,"due_day":0,"due_label":"","due_at":0,"paid":False,"future":False,"t":_stamp()}
                        me["money"]=(_rows(me,"money")+[_inc])[-200:]
                        _add_receipt(me,"money.dividend_received",f"{_lab} {_amt}",{"kind":"money_dividend","text":_prev_row["id"],"income_id":_inc["id"],"prev_paid":_prev_row.get("paid_amount") or 0,"row_amount":_prev_row["amount"]})
                        mm=_money_math(me); _left=_row["amount"]-_row["paid_amount"]
                        reply=(f"Dividend received: {_lab} {_amt:,} — income logged once, remaining {_left:,}, current {mm['current']} (seed excluded; 'undo received dividend' restores remaining and removes income).")
                        tool="money.dividend_received"
        elif (m := re.match(r"research\s+(.+?)\s+(?:horizon\s+(short|medium|long)|clear horizon|horizon clear)[.! ]*$", low)):
            _q=m.group(1).strip(" ?.!"); _scp17=m.group(2) or ""; m=None
            _all=_rows(me,"research"); _exact=[r for r in _all if r.get("query","").lower()==_q and r.get("status")!="sourced"] or [r for r in _all if r.get("query","").lower()==_q]
            _hits=_exact or [r for r in _all if len(_q)>=3 and _q in r.get("query","").lower()]
            if len(_hits)>1:
                reply,tool=("Ambiguous research — name it exactly. Nothing changed."),"research.refused-ambiguous"
            elif not _hits:
                reply,tool=("No research matching that (queue it first). Nothing changed."),"research.refused"
            elif (_hits[-1].get("horizon") or "")==_scp17:
                reply,tool=("Research horizon already that — deduped, nothing changed."),"research.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("horizon") or ""; _row["horizon"]=_scp17
                _add_receipt(me,"research.horizon",f"{_row['query'][:60]} horizon {_scp17 or 'cleared'}",{"kind":"research_horizon","text":_row.get("id",""),"query":_row.get("query",""),"prev":_prev,"value":_scp17})
                reply=(f"Research horizon {_scp17 or 'cleared'}: {_row['query']} (still research_unavailable_no_source_door unless sourced, never faked; 'undo horizon' restores).")
                tool="research.horizon"
        elif (m := re.match(r"(?:log\s+|record\s+)?(?:my\s+)?thigh(?:\s+circumference)?(?:\s+is)?[:\s]+(\d{1,3}(?:\.\d)?)\s*(?:cm)?[.! ]*$", low)):
            _v=float(m.group(1)); m=None; _vs=f"{_v:g}"
            if len(_rows(me,"health"))>=200:
                reply,tool=("Health log cap (200) — forget first, nothing evicted silently."),"health.refused"
            elif not 30<=_v<=90:
                reply,tool=("Thigh 30-90cm, e.g. 'thigh 55cm'. Nothing logged."),"health.refused"
            elif any(r.get("kind")=="thigh" and r.get("value")==_v and str(r.get("t",""))[:10]==_stamp()[:10] for r in _rows(me,"health")):
                reply,tool=("Thigh already logged exactly today — deduped, nothing double-counted."),"health.dedupe"
            else:
                row={"id":_door_id("health",f"thigh{_vs}"),"kind":"thigh","text":f"thigh {_vs}cm","value":_v,"unit":"cm","date":"","t":_stamp()}
                me["health"]=(_rows(me,"health")+[row])[-200:]
                _add_receipt(me,"health.thigh",row["text"],{"kind":"health","text":row["id"]})
                adj=_health_adjustment(me)
                reply=(f"Health logged: thigh {_vs}cm (recent avg {adj.get('thigh_avg_recent_cm')}cm). Tracking not diagnosis, no threshold verdict; 'undo thigh' reverses.")
                tool="health.thigh"
        elif (m := re.match(r"task\s+(.+?)\s+(?:setting\s+(indoor|outdoor|online)|clear setting|setting clear)[.! ]*$", low)):
            _name=m.group(1).strip(" ."); _urg17=m.group(2) or ""; m=None
            _open=[t for t in _rows(me,"tasks") if isinstance(t,dict) and not t.get("done")]
            _exact=[t for t in _open if str(t.get("text","")).lower()==_name]
            _hits=_exact or [t for t in _open if len(_name)>=3 and re.search(r"(?<![a-z])"+re.escape(_name)+r"(?![a-z])",str(t.get("text","")).lower())]
            if len(_hits)>1:
                reply,tool=("Ambiguous task — name it exactly: "+"; ".join(str(t["text"]) for t in _hits[:5])+". Nothing changed."),"life.refused-ambiguous"
            elif not _hits:
                reply,tool=("No open task matching that (name it). Nothing changed."),"life.refused"
            elif (_hits[-1].get("setting") or "")==_urg17:
                reply,tool=("Task setting already that — deduped, nothing changed."),"life.dedupe"
            else:
                _row=_hits[-1]; _prev=_row.get("setting") or ""; _row["setting"]=_urg17
                _add_receipt(me,"life.task_setting",str(_row["text"]),{"kind":"task_setting","text":str(_row["text"]),"prev":_prev,"value":_urg17})
                _life=_doors_surface(me)["life"]
                reply=(f"Task setting {_urg17 or 'cleared'}: {_row['text']} (ready setting counts {_life.get('setting_counts')}; next moves indoor setting ready first; 'undo task setting' restores).")
                tool="life.task_setting"
        elif (m := re.match(r"(?:my\s+)?capacity(?:\s+today)?"
                            r"(?:\s+is)?\s+(\d{1,4})\s*"
                            r"(minutes?|mins?|hours?|hrs?|h)"
                            r"[.! ]*$", low)):
            _n, _u = int(m.group(1)), m.group(2); m = None
            _mins = _n * 60 if _u.startswith("h") else _n
            if not 30 <= _mins <= 1440:
                reply, tool = ("Capacity 30 minutes to 24 hours, "
                               "e.g. 'capacity today 4 hours'. "
                               "Nothing changed."), "life.refused"
            elif (me.get("capacity_minutes") or 0) == _mins:
                reply, tool = ("Capacity already that — deduped, "
                               "nothing changed."), "life.dedupe"
            else:
                _prev = me.get("capacity_minutes") or 0
                me["capacity_minutes"] = _mins
                _add_receipt(me, "life.capacity",
                             f"capacity {_mins}m",
                             {"kind": "life_capacity",
                              "text": f"capacity {_mins}",
                              "prev": _prev})
                _life = _doors_surface(me)["life"]
                reply = (f"Capacity set: {_mins} minutes today; "
                         f"ready estimates "
                         f"{_life.get('ready_estimate_minutes')} "
                         f"minutes (open "
                         f"{_life['open_estimate_minutes']}, "
                         f"blocked excluded), "
                         f"remaining "
                         f"{_life['capacity_remaining_minutes']} "
                         f"minutes"
                         + (" — over capacity, defer or shrink "
                            "a task." if _life["over_capacity"]
                            else ".")
                         + " 'undo capacity' restores.")
                tool = "life.capacity"
        elif (m := re.match(r"task\s+(.+?)\s+took\s+(\d{1,4})\s*"
                            r"(minutes?|mins?|hours?|hrs?|h)"
                            r"[.! ]*$", low)):
            _name, _n, _u = m.group(1).strip(" ."), \
                int(m.group(2)), m.group(3)
            m = None
            _mins = _n * 60 if _u.startswith("h") else _n
            _all = [t for t in _rows(me, "tasks")
                    if isinstance(t, dict)]
            _exact = [t for t in _all
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _all
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])" + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", "")).lower())]
            if not 1 <= _mins <= 10080:
                reply, tool = ("Task actual 1 minute to 7 days, "
                               "e.g. 'task alpha took 30 "
                               "minutes'. Nothing changed."), \
                    "life.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = "No task matching that (name it).", \
                    "life.refused"
            else:
                _row = _hits[-1]
                _prev = _row.get("actual_minutes") or 0
                _row["actual_minutes"] = _mins
                _add_receipt(me, "life.task_actual",
                             str(_row["text"]),
                             {"kind": "task_actual",
                              "text": str(_row["text"]),
                              "prev": _prev})
                _est = _row.get("estimate_minutes") or 0
                reply = (f"Actual logged: {_row['text']} {_mins} "
                         f"minutes"
                         + (f" vs estimate {_est} (variance "
                            f"{_mins - _est:+d})" if _est else
                            " (no estimate to compare)")
                         + ". 'undo actual' restores.")
                tool = "life.task_actual"
        elif (m := re.match(r"(?:my\s+)?caffeine(?:\s+is)?[:\s]+"
                            r"(\d{1,4})\s*(?:mg)?[.! ]*$", low)) or \
                (m := re.match(r"(?:had|drank)\s+(\d{1,4})\s*mg\s+"
                               r"(?:of\s+)?caffeine[.! ]*$", low)) or \
                (m := re.match(r"(?:my\s+)?blood sugar(?:\s+is)?"
                               r"[:\s]+(\d{1,3}(?:\.\d)?)\s*"
                               r"(mg/dl|mg|mmol/l|mmol)?[.! ]*$",
                               low)):
            if "blood" in low:
                _raw = m.group(1)
                _v, _u = float(_raw), (m.group(2) or "mg/dl")
                if "." in _raw and not _u.startswith("mmol"):
                    _v = -1
                m = None
                if _u.startswith("mmol"):
                    _v = round(_v * 18.01559)
                else:
                    _v = round(_v)
                if not 20 <= _v <= 600:
                    reply, tool = ("Blood sugar 20-600 mg/dL (or "
                                   "mmol/L equivalent), e.g. "
                                   "'blood sugar 95'. Nothing "
                                   "logged."), "health.refused"
                else:
                    row = {"id": _door_id("health", f"bs{_v}"),
                           "kind": "blood_sugar",
                           "text": f"blood sugar {_v} mg/dL",
                           "value": _v, "unit": "mg/dL",
                           "date": "", "t": _stamp()}
                    me["health"] = (_rows(me, "health")
                                    + [row])[-200:]
                    _add_receipt(me, "health.blood_sugar",
                                 row["text"],
                                 {"kind": "health",
                                  "text": row["id"]})
                    reply = (f"Health logged: {row['text']}. "
                             f"Tracking not diagnosis, no "
                             f"threshold verdict; 'undo blood "
                             f"sugar' reverses.")
                    tool = "health.blood_sugar"
            else:
                _v = int(m.group(1)); m = None
                if not 1 <= _v <= 2000:
                    reply, tool = ("Caffeine 1-2000mg, e.g. "
                                   "'caffeine 200mg'. Nothing "
                                   "logged."), "health.refused"
                else:
                    row = {"id": _door_id("health", f"caf{_v}"),
                           "kind": "caffeine",
                           "text": f"caffeine {_v}mg",
                           "value": _v, "unit": "mg",
                           "date": "", "t": _stamp()}
                    me["health"] = (_rows(me, "health")
                                    + [row])[-200:]
                    _add_receipt(me, "health.caffeine",
                                 row["text"],
                                 {"kind": "health",
                                  "text": row["id"]})
                    adj = _health_adjustment(me)
                    reply = (f"Health logged: {row['text']}; "
                             f"recent total "
                             f"{adj['caffeine_recent_mg']}mg in "
                             f"48h window. Tracking not "
                             f"diagnosis; 'undo caffeine' "
                             f"reverses.")
                    tool = "health.caffeine"
        elif (m := re.match(r"budget\s+([a-z][a-z' \-]{1,40}?)\s+"
                            r"(\d[\d,]*(?:\.\d+)?\s*[km]?)\s*"
                            r"(?:monthly|per month|a month)?[.! ]*$",
                            low)):
            _lab, _amt = m.group(1).strip(), _amount(m.group(2))
            _raw_amt = m.group(2); m = None
            if re.search(r"\band\b", _lab) or (
                    "." in _raw_amt
                    and not re.search(r"[km]$", _raw_amt.strip())):
                reply, tool = ("Compound/decimal budget refused "
                               "named — one whole monthly cap, "
                               "e.g. 'budget food 20000 monthly'. "
                               "Nothing changed."), \
                    "money.refused-compound"
            elif not _amt:
                reply, tool = ("Budget needs a whole monthly cap, "
                               "e.g. 'budget food 20000 monthly'. "
                               "Nothing changed."), "money.refused"
            elif _secret_shaped(_lab) or set(
                    re.split(r"[^a-z]+", _lab)) & {
                    "secret", "password", "passwd", "token",
                    "private", "api", "key", "credential"} or \
                    len(_rows(me, "money")) >= 200:
                reply, tool = ("Budget refused (secret-shaped label "
                               "or ledger cap) — nothing changed."), \
                    "money.refused"
            else:
                row = {"id": _door_id("money", "budget" + _lab),
                       "kind": "budget", "label": _lab[:80],
                       "amount": _amt, "due_day": 0,
                       "due_label": "monthly cap", "paid": False,
                       "paused": False, "future": False,
                       "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.budget", f"{_lab} {_amt}",
                             {"kind": "money_budget",
                              "text": row["id"]})
                _bd = next((x for x in _money_math(me)["budgets"]
                            if x["label"].lower() == _lab), None)
                reply = (f"Budget set: {_lab} cap {_amt:,}/month; "
                         f"spent last 30d "
                         f"{(_bd or {}).get('spent_30d', 0):,}, "
                         f"remaining "
                         f"{(_bd or {}).get('remaining', _amt):,} "
                         f"(local ledger, seed excluded; restating "
                         f"supersedes, 'undo budget' restores prior).")
                tool = "money.budget"
        elif (m := re.match(r"(pause|resume|unpause)\s+"
                            r"subscription\s+(.+)", low)):
            _act, _name = m.group(1), m.group(2).strip(" .")
            m = None
            _subs = [r for r in _rows(me, "money")
                     if r.get("kind") == "subscription"
                     and not r.get("paid")]
            _exact = [r for r in _subs
                      if r.get("label", "").lower() == _name]
            _hits = _exact or [r for r in _subs if len(_name) >= 3
                               and _name in r.get("label", "").lower()]
            if re.search(r"\band\s+(cancel|remind|allocate|add|"
                         r"research|defer|snooze|focus|blood|heart|"
                         r"forget|undo|budget)\b|,\s*(don'?t|do not)\b",
                         _name):
                reply, tool = ("Compound subscription ask refused "
                               "named — nothing changed."), \
                    "money.refused-compound"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous subscription — name it "
                               "exactly: " + "; ".join(
                                   r["label"] for r in _hits[:5])
                               + ". Nothing changed."), \
                    "money.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No subscription matching that "
                               "(name it)."), "money.refused"
            else:
                _row = _hits[-1]; _prev = bool(_row.get("paused"))
                _want = _act == "pause"
                if _prev == _want:
                    reply, tool = (f"Subscription {_row['label']} "
                                   f"already "
                                   f"{'paused' if _want else 'active'} "
                                   f"— nothing changed."), \
                        "money.dedupe"
                else:
                    _row["paused"] = _want
                    _add_receipt(
                        me, "money.subscription_" +
                        ("pause" if _want else "resume"),
                        _row["label"],
                        {"kind": "money_sub_pause",
                         "text": _row.get("id", ""),
                         "prev_paused": _prev})
                    mm = _money_math(me)
                    reply = (f"Subscription "
                             f"{'paused' if _want else 'resumed'}: "
                             f"{_row['label']} "
                             f"{_row['amount']:,}/month "
                             f"{'excluded from' if _want else 'back in'} "
                             f"bills due {mm['bill_total']:,}; "
                             f"active subscriptions "
                             f"{mm['subscriptions_monthly_total']:,}"
                             f"/month. 'undo subscription' reverses.")
                    tool = "money.subscription_pause" if _want \
                        else "money.subscription_resume"
        elif (m := re.match(r"(?:set\s+)?research\s+(.+?)\s+effort\s+"
                            r"(\d{1,4})\s*(minutes?|mins?|hours?|hrs?|h)"
                            r"[.!? ]*$", low)):
            _q, _n, _u = m.group(1).strip(" ?.!"), int(m.group(2)), \
                m.group(3)
            m = None
            _mins = _n * 60 if _u.startswith("h") else _n
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend if len(_q) >= 3
                               and _q in r.get("query", "").lower()]
            if not 5 <= _mins <= 10080:
                reply, tool = ("Research effort 5 minutes to 7 days, "
                               "e.g. 'research X effort 90 minutes'. "
                               "Nothing changed."), "research.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous research — name it "
                               "exactly: " + "; ".join(
                                   r["query"] for r in _hits[:5])
                               + ". Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching that "
                               "(name it; queue it first)."), \
                    "research.refused"
            else:
                _row = _hits[-1]
                _prev = _row.get("effort_minutes") or 0
                _row["effort_minutes"] = _mins
                _add_receipt(me, "research.effort",
                             f"{_row['query'][:80]} {_mins}m",
                             {"kind": "research_effort",
                              "text": _row.get("id", ""),
                              "prev": _prev})
                reply = (f"Research effort set: {_row['query']} "
                         f"{_mins} minutes (queue total "
                         f"{_doors_surface(me)['research']['queue_effort_minutes']} "
                         f"minutes; still "
                         f"research_unavailable_no_source_door, "
                         f"never faked; 'undo research' restores).")
                tool = "research.effort"
        elif (m := re.match(r"(?:estimate\s+)?task\s+(.+?)\s+"
                            r"(?:takes|estimate)\s+(\d{1,4})\s*"
                            r"(minutes?|mins?|hours?|hrs?|h)[.! ]*$",
                            low)):
            _name, _n, _u = m.group(1).strip(" ."), \
                int(m.group(2)), m.group(3)
            m = None
            _mins = _n * 60 if _u.startswith("h") else _n
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _open if len(_name) >= 3
                               and re.search(
                                   r"(?<![a-z])" + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", "")).lower())]
            if not 5 <= _mins <= 10080:
                reply, tool = ("Task estimate 5 minutes to 7 days, "
                               "e.g. 'task ship fix takes 45 "
                               "minutes'. Nothing changed."), \
                    "life.refused"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = "No open task matching that (name it).", \
                    "life.refused"
            else:
                _row = _hits[-1]
                _prev = _row.get("estimate_minutes") or 0
                _row["estimate_minutes"] = _mins
                _add_receipt(me, "life.task_estimate",
                             str(_row["text"]),
                             {"kind": "task_estimate",
                              "text": str(_row["text"]),
                              "prev": _prev})
                reply = (f"Estimate set: {_row['text']} {_mins} "
                         f"minutes; open non-deferred total "
                         f"{_doors_surface(me)['life']['open_estimate_minutes']} "
                         f"minutes. 'undo estimate' restores.")
                tool = "life.task_estimate"
        elif (m := re.match(r"(?:my\s+)?temperature(?:\s+is)?[:\s]+"
                            r"(\d{2,3}(?:\.\d)?)\s*(c|f|°c|°f)?"
                            r"[.!? ]*$", low)) or \
                (m := re.match(r"(took|missed|skipped)\s+(?:my\s+)?"
                               r"(medication|meds|pill|pills)"
                               r"(?:\s+today)?[.! ]*$", low)):
            if m.lastindex and m.group(1) in ("took", "missed",
                                              "skipped"):
                _kind = "medication_taken" if m.group(1) == "took" \
                    else "medication_missed"
                _text = f"{m.group(1)} medication"
                _val, _unit = 1, ""
                m = None
                row = {"id": _door_id("health", _text),
                       "kind": _kind, "text": _text, "value": _val,
                       "unit": _unit, "date": "", "t": _stamp()}
                me["health"] = (_rows(me, "health") + [row])[-200:]
                _add_receipt(me, "health." + _kind, _text,
                             {"kind": "health", "text": row["id"]})
                adj = _health_adjustment(me)
                reply = (f"Health logged: {_text}. Taken "
                         f"{adj['medication_taken_recent']}, missed "
                         f"{adj['medication_missed_recent']} in 48h "
                         f"window. Tracking not diagnosis; "
                         f"'undo health' reverses.")
                tool = "health." + _kind
            else:
                _v, _u = float(m.group(1)), (m.group(2) or "c")
                m = None
                if "f" in _u:
                    _v = round((_v - 32) * 5 / 9, 1)
                if not 30 <= _v <= 45:
                    reply, tool = ("Temperature 30-45C (or F "
                                   "equivalent), e.g. 'temperature "
                                   "37.5'. Nothing logged."), \
                        "health.refused"
                else:
                    row = {"id": _door_id("health", f"temp{_v}"),
                           "kind": "temperature",
                           "text": f"temperature {_v:g}C",
                           "value": _v, "unit": "C", "date": "",
                           "t": _stamp()}
                    me["health"] = (_rows(me, "health") + [row])[-200:]
                    _add_receipt(me, "health.temperature",
                                 row["text"],
                                 {"kind": "health",
                                  "text": row["id"]})
                    reply = (f"Health logged: {row['text']}. "
                             f"Tracking not diagnosis, no "
                             f"threshold verdict; 'undo health' "
                             f"reverses.")
                    tool = "health.temperature"
        elif (m := re.match(r"(?:subscription|subscribe to|"
                            r"recurring bill)\s+(.+)", low)):
            _rest = m.group(1).strip(" ."); m = None
            _dm = re.search(r"due\s+(?:the\s+)?(\d{1,2})"
                            r"(?:st|nd|rd|th)?\b", _rest)
            _core = re.sub(r"\bdue\b.*$", "", _rest).strip()
            _am = re.match(r"(.+?)\s+(\d[\d,]*(?:\.\d+)?"
                           r"\s*[km]?)\b(.*)$", _core)
            _amt = _amount(_am.group(2)) if _am else None
            _label = _am.group(1).strip(" ,:") if _am else _core
            if re.search(r"\band\s+(remind me|allocate|add task|"
                         r"research|prioritize|cancel|defer|"
                         r"snooze|focus|blood|heart|note|"
                         r"subscription|forget|undo|drop)\b"
                         r"|,\s*(don'?t|do not)\b", _rest):
                reply, tool = ("Compound subscription ask refused "
                               "named — one door at a time. "
                               "Nothing changed."), \
                    "money.refused-compound"
            elif re.search(r"\b(yearly|per year|annually|"
                           r"a year)\b", _rest):
                reply, tool = ("Yearly subscriptions refused "
                               "named — state the monthly "
                               "amount so bills math stays "
                               "exact. Nothing changed."), \
                    "money.refused"
            elif _amt is None or _amt == 0:
                reply, tool = ("Name a monthly amount, e.g. "
                               "'subscription netflix 4500 "
                               "monthly due 5th'."), "money.refused"
            elif any(r.get("kind") == "subscription"
                     and r.get("label","").lower() == _label
                     and not r.get("paid")
                     for r in _rows(me, "money")):
                reply, tool = (f"Subscription {_label} already "
                               "tracked — deduped, nothing "
                               "changed; cancel it first to "
                               "restate."), "money.dedupe"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = ("Money ledger cap (200) — nothing "
                               "evicted."), "money.refused"
            else:
                _dd = int(_dm.group(1)) if _dm and \
                    1 <= int(_dm.group(1)) <= 31 else 0
                row = {"id": _door_id("money", _label + str(_amt)),
                       "kind": "subscription", "label": _label[:80],
                       "amount": _amt, "due_day": _dd,
                       "due_label": f"due {_dd}" if _dd else "monthly",
                       "paid": False, "future": False,
                       "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.subscription",
                             f"{_label} {_amt}",
                             {"kind": "money_sub", "text": row["id"]})
                mm = _money_math(me)
                reply = (f"Subscription tracked: {_label} "
                         f"{_amt:,}/month"
                         + (f" due {_dd}" if _dd else "")
                         + f". Subscriptions total "
                         f"{mm['subscriptions_monthly_total']:,}"
                         f"/month, counted in bills due "
                         f"{mm['bill_total']:,}; seed excluded. "
                         f"'cancel subscription {_label}' or "
                         f"'undo money' reverses.")
                tool = "money.subscription"
        elif (m := re.match(r"(?:cancel|drop|remove|end) "
                            r"subscription\s+(.+)", low)):
            _name = m.group(1).strip(" ."); m = None
            _subs = [r for r in _rows(me, "money")
                     if r.get("kind") == "subscription"
                     and not r.get("paid")]
            _exact = [r for r in _subs
                      if r.get("label","").lower() == _name]
            _hits = _exact or [r for r in _subs if len(_name) >= 3
                               and _name in
                               r.get("label","").lower()]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous subscription — name it "
                               "exactly: " + "; ".join(
                                   r["label"] for r in _hits[:5])
                               + ". Nothing changed."), \
                    "money.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No subscription matching that "
                               "(name it)."), "money.refused"
            else:
                _row = _hits[-1]
                _idx = _rows(me, "money").index(_row)
                me["money"] = [r for r in _rows(me, "money")
                               if r is not _row]
                _add_receipt(me, "money.subscription_cancel",
                             _row["label"],
                             {"kind": "money_rows",
                              "text": _row["label"],
                              "rows": [{**_row, "_idx": _idx}]})
                mm = _money_math(me)
                reply = (f"Subscription cancelled: "
                         f"{_row['label']} "
                         f"{_row['amount']:,}/month removed; "
                         f"subscriptions now "
                         f"{mm['subscriptions_monthly_total']:,}"
                         f"/month. 'undo money' restores it.")
                tool = "money.subscription_cancel"
        elif (m := re.match(r"snooze research\s+(.+?)\s+"
                            r"(?:until|to|for)\s+(.+)", low)):
            _q, _when = m.group(1).strip(" ?.!"), \
                m.group(2).strip(" ?.!")
            m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query","").lower() == _q]
            _hits = _exact or [r for r in _pend if len(_q) >= 3
                               and _q in r.get("query","").lower()]
            _due, _lab, _c = _parse_due(
                "next week" if _when == "next week" else _when, me) \
                if _when != "next week" else \
                (int(time.time()) + 7 * 86400, "in 7d", "")
            _compound5 = bool(re.search(
                r"\band\s+(cancel|defer|remind|add|research|"
                r"allocate|prioritize|focus|blood|heart|forget|"
                r"undo)\b|,\s*(don'?t|do not)\b", _when))
            if _compound5:
                reply, tool = ("Compound snooze ask refused "
                               "named — one door at a time. "
                               "Nothing changed."), \
                    "research.refused-compound"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous research — name it "
                               "exactly: " + "; ".join(
                                   r["query"] for r in _hits[:5])
                               + ". Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching "
                               "that (name it)."), \
                    "research.refused"
            elif not _due or _due <= int(time.time()):
                reply, tool = ("Name a future snooze time, e.g. "
                               "'snooze research X until "
                               "tomorrow'. Nothing changed."), \
                    "research.refused"
            else:
                _row = _hits[-1]
                _prev = (_row.get("due_at") or 0,
                         _row.get("due_label", ""),
                         _row.get("snoozes") or 0)
                _row["due_at"] = _due; _row["due_label"] = _lab
                _row["snoozes"] = _prev[2] + 1
                _add_receipt(me, "research.snooze",
                             _row["query"][:100],
                             {"kind": "research_snooze",
                              "text": _row.get("id", ""),
                              "prev_due_at": _prev[0],
                              "prev_due_label": _prev[1],
                              "prev_snoozes": _prev[2]})
                reply = (f"Research snoozed: {_row['query']} "
                         f"until {_lab} (still "
                         f"research_unavailable_no_source_door, "
                         f"never faked; 'undo research' "
                         f"restores).")
                tool = "research.snooze"
        elif (m := re.match(r"(?:defer|postpone) task\s+(.+?)\s+"
                            r"(?:to|until)\s+(.+)", low)):
            _name, _when = m.group(1).strip(" ."), \
                m.group(2).strip(" .")
            m = None
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text","")).lower() == _name]
            _hits = _exact or [t for t in _open
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])" + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text","")).lower())]
            _due, _lab, _c = _parse_due(_when, me)
            if re.search(r"\band\s+(cancel|defer|remind|add|"
                         r"research|allocate|prioritize|focus|"
                         r"blood|heart|forget|undo)\b"
                         r"|,\s*(don'?t|do not)\b", _when):
                reply, tool = ("Compound defer ask refused "
                               "named — one door at a time. "
                               "Nothing changed."), \
                    "life.refused-compound"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it "
                               "exactly: " + "; ".join(
                                   str(t["text"])
                                   for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = "No open task matching that (name it).", \
                    "life.refused"
            elif not _due or _due <= int(time.time()):
                reply, tool = ("Name a future defer time, e.g. "
                               "'defer task ship fix to "
                               "tomorrow'. Nothing changed."), \
                    "life.refused"
            else:
                _row = _hits[-1]
                _prev = (_row.get("deferred_until") or 0,
                         _row.get("deferred_label", ""))
                _row["deferred_until"] = _due
                _row["deferred_label"] = _lab
                _add_receipt(me, "life.task_defer",
                             str(_row["text"]),
                             {"kind": "task_defer",
                              "text": str(_row["text"]),
                              "prev_until": _prev[0],
                              "prev_label": _prev[1]})
                reply = (f"Deferred: {_row['text']} until "
                         f"{_lab} — out of today's plan, back "
                         f"when the window ends; 'undo task' "
                         f"restores.")
                tool = "life.task_defer"
        elif (m := re.match(r"focus block\s+(\d{1,3})\s*"
                            r"(?:minutes?|mins?)\s*(.*)", low)):
            _mins, _rest = int(m.group(1)), m.group(2).strip()
            m = None
            _due, _lab, _clean = _parse_due(_rest or "tomorrow", me)
            if not 5 <= _mins <= 480:
                reply, tool = ("Focus block 5-480 minutes, e.g. "
                               "'focus block 90 minutes "
                               "tomorrow'. Nothing changed."), \
                    "life.refused"
            elif re.search(r"\band\s+(remind me|allocate|"
                           r"add task|research|cancel|defer|"
                           r"snooze|blood|heart|forget|undo)\b"
                           r"|,\s*(don'?t|do not)\b", _rest):
                reply, tool = ("Compound focus ask refused named "
                               "— one door at a time."), \
                    "life.refused-compound"
            elif _rest and not _due:
                reply, tool = ("Name a real focus time, e.g. "
                               "'focus block 90 minutes "
                               "tomorrow'. Nothing changed."), \
                    "life.refused"
            elif _due and _due <= int(time.time()):
                reply, tool = ("Focus time is in the past — "
                               "name a future time. Nothing "
                               "changed."), "life.refused"
            else:
                if not _due:
                    _due = int(time.time()) + 3600
                    _lab = "in 1h"
                _text = f"focus block {_mins} minutes"
                me["reminders"] = (_rows(me, "reminders") + [{
                    "text": _text, "t": _stamp(),
                    "due_at": _due, "due_label": _lab,
                    "surfaced_at": 0}])[-100:]
                _add_receipt(me, "life.focus_block", _text,
                             {"kind": "reminder_focus", "text": _text})
                reply = (f"Focus block held: {_mins} minutes, "
                         f"{_lab} — fires only when a wake "
                         f"surfaces it (held is not fired); "
                         f"'undo reminder' removes.")
                tool = "life.focus_block"
        elif (m := re.match(r"(?:prioritize|prioritise|make urgent)"
                            r"(?: task)?\s+(.+)", low)):
            _name = m.group(1).strip(" ."); m = None
            _open = [t for t in _rows(me, "tasks")
                     if isinstance(t, dict) and not t.get("done")]
            _exact = [t for t in _open
                      if str(t.get("text", "")).lower() == _name]
            _hits = _exact or [t for t in _open
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])" + re.escape(_name)
                                   + r"(?![a-z])",
                                   str(t.get("text", "")).lower())]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous task — name it exactly: "
                               + "; ".join(str(t["text"])
                                           for t in _hits[:5])
                               + ". Nothing changed."), \
                    "life.refused-ambiguous"
            elif not _hits:
                reply, tool = "No open task matching that (name it).", \
                    "life.refused"
            else:
                _row = _hits[-1]
                _prev_order = [str(t.get("text", ""))
                               for t in _rows(me, "tasks")
                               if isinstance(t, dict)]
                _prev_pri = _row.get("priority", "")
                _row["priority"] = "urgent"
                _row["deferred_until"] = 0
                _row["deferred_label"] = ""
                me["tasks"] = [_row] + [t for t in _rows(me, "tasks")
                                        if t is not _row]
                _add_receipt(me, "life.task_priority",
                             str(_row["text"]),
                             {"kind": "task_priority",
                              "text": str(_row["text"]),
                              "prev_order": _prev_order,
                              "prev_priority": _prev_pri})
                reply, tool = (f"Prioritized: {_row['text']} — "
                               f"first in your plan; 'undo task' "
                               f"restores order."), \
                    "life.task_priority"
        elif re.match(r"(weekly review|my week|week review)\b",
                      low) and not re.fullmatch(
                          r"(weekly review|my week|week review)"
                          r"[.!? ]*", low):
            m = None
            reply, tool = ("Compound weekly-review ask refused "
                           "named — say 'weekly review' on its own, "
                           "then the other ask. Nothing executed."), \
                "doors.refused-compound"
        elif re.fullmatch(r"(weekly review|my week|week review)"
                          r"[.!? ]*", low) and \
                not me.get("onboard_pending"):
            m = None; ds = _doors_surface(me); mm = _money_math(me)
            adj = _health_adjustment(me)
            reply = (f"Weekly review (local deterministic, seed "
                     f"excluded): money current {mm['current']}, "
                     f"after bills {mm.get('after_bills')}, "
                     f"projection 30d {mm.get('projection_30d')} "
                     f"({mm.get('projection_note')}); goals "
                     f"{mm.get('goals') or 'none'}; allocated "
                     f"{mm.get('allocated_total')}, unallocated "
                     f"{mm.get('unallocated_after_bills')}, "
                     f"over-allocated {mm.get('over_allocated')}; "
                     f"spent all-time by label {mm.get('spent_by_label') or {}}; "
                     f"spent 30d {mm.get('spent_30d')}, runway "
                     f"{mm.get('runway_months')} months "
                     f"({mm.get('runway_note')}); "
                     f"subscriptions "
                     f"{mm.get('subscriptions') or 'none'} "
                     f"total "
                     f"{mm.get('subscriptions_monthly_total')}"
                     f"/month; paused "
                     f"{mm.get('paused_subscriptions') or 'none'}; "
                     f"budgets {mm.get('budgets') or 'none'}; "
                     f"debts {mm.get('debts') or 'none'} total "
                     f"debt {mm.get('total_debt')}, receivables "
                     f"{mm.get('receivables') or 'none'} total "
                     f"receivable {mm.get('total_receivable')} "
                     f"(not cash until collected), net position "
                     f"{mm.get('net_position')}; expected income "
                     f"{mm.get('expected_income') or 'none'} "
                     f"total {mm.get('expected_income_total')} "
                     f"(overdue "
                     f"{mm.get('expected_income_overdue')}, not "
                     f"cash until received); wishlist "
                     f"{mm.get('wishlist') or 'none'} total "
                     f"{mm.get('wishlist_total')} affordable "
                     f"{mm.get('wishlist_affordable')} "
                     f"(not spent); installments "
                     f"{mm.get('installments') or 'none'} "
                     f"monthly "
                     f"{mm.get('installment_monthly_total')} "
                     f"remaining "
                     f"{mm.get('installment_remaining_total')}; refunds "
                     f"{mm.get('refunds') or 'none'} remaining "
                     f"{mm.get('refund_remaining_total')} (not cash until received); cashbacks "
                     f"{mm.get('cashbacks') or 'none'} remaining "
                     f"{mm.get('cashback_remaining_total')} (not cash until received); reimbursements "
                     f"{mm.get('reimbursements') or 'none'} remaining "
                     f"{mm.get('reimbursement_remaining_total')} (not cash until received); deposits "
                     f"{mm.get('deposits') or 'none'} remaining "
                     f"{mm.get('deposit_remaining_total')} (not cash until received); advances "
                     f"{mm.get('advances') or 'none'} remaining "
                     f"{mm.get('advance_remaining_total')} (not cash until received); grants "
                     f"{mm.get('grants') or 'none'} remaining "
                     f"{mm.get('grant_remaining_total')} (not cash until received); stipends "
                     f"{mm.get('stipends') or 'none'} remaining "
                     f"{mm.get('stipend_remaining_total')} (not cash until received); dividends "
                     f"{mm.get('dividends') or 'none'} remaining "
                     f"{mm.get('dividend_remaining_total')} (not cash until received). "
                     f"Health tracking not diagnosis (48h window): sleep avg "
                     f"{adj.get('sleep_avg_recent')} trend "
                     f"{adj.get('sleep_trend')}, steps avg "
                     f"{adj.get('steps_avg_recent')}, water avg "
                     f"{adj.get('water_avg_recent')}, workouts "
                     f"{adj.get('workouts_recent')}, energy "
                     f"{adj.get('energy_latest')}, mood "
                     f"{adj.get('mood_latest')}, weight "
                     f"{adj.get('weight_latest_kg')}kg delta "
                     f"{adj.get('weight_delta_kg')}, pain "
                     f"{adj.get('pain_latest')}/10, bp "
                     f"{adj.get('bp_latest')}, heart rate "
                     f"{adj.get('heart_rate_latest')} bpm, temp "
                     f"{adj.get('temperature_latest_c')}C, meds "
                     f"caffeine recent {adj.get('caffeine_recent_mg')}mg, "
                     f"blood sugar {adj.get('blood_sugar_latest_mg_dl')} mg/dL, "
                     f"spo2 {adj.get('spo2_latest')}% avg "
                     f"{adj.get('spo2_avg_recent')}%, "
                     f"respiratory rate "
                     f"{adj.get('respiratory_rate_latest')}/min "
                     f"avg "
                     f"{adj.get('respiratory_rate_avg_recent')}"
                     f"/min, hrv {adj.get('hrv_latest_ms')}ms "
                     f"avg {adj.get('hrv_avg_recent_ms')}ms, "
                     f"vo2 max {adj.get('vo2_max_latest')} avg "
                     f"{adj.get('vo2_max_avg_recent')}, "
                     f"body fat {adj.get('body_fat_latest')}% "
                     f"avg {adj.get('body_fat_avg_recent')}%, "
                     f"muscle mass {adj.get('muscle_mass_latest_kg')}kg "
                     f"avg {adj.get('muscle_mass_avg_recent_kg')}kg, "
                     f"waist {adj.get('waist_latest_cm')}cm "
                     f"avg {adj.get('waist_avg_recent_cm')}cm, "
                     f"hip {adj.get('hip_latest_cm')}cm "
                     f"avg {adj.get('hip_avg_recent_cm')}cm, "
                     f"chest {adj.get('chest_latest_cm')}cm "
                     f"avg {adj.get('chest_avg_recent_cm')}cm, "
                     f"neck {adj.get('neck_latest_cm')}cm "
                     f"avg {adj.get('neck_avg_recent_cm')}cm, "
                     f"calf {adj.get('calf_latest_cm')}cm "
                     f"avg {adj.get('calf_avg_recent_cm')}cm, "
                     f"forearm {adj.get('forearm_latest_cm')}cm "
                     f"avg {adj.get('forearm_avg_recent_cm')}cm, "
                     f"thigh {adj.get('thigh_latest_cm')}cm "
                     f"avg {adj.get('thigh_avg_recent_cm')}cm, "
                     f"taken {adj.get('medication_taken_recent')} "
                     f"missed {adj.get('medication_missed_recent')} "
                     f"(48h); "
                     f"{adj['note']}. "
                     f"Coding artifacts {ds['coding']['entries']} "
                      f"not executed; design specs "
                      f"{ds['design']['entries']} no image. "
                      f"Research {ds['research']['status']} pending "
                     f"{sum(1 for r in _rows(me, 'research') if r.get('status') != 'sourced')} "
                     f"(never faked). Life next moves: "
                     f"{_next_moves(me) or 'none'}; conflicts: "
                     f"{_life_conflicts(me) or 'none named'}.")
            tool = "doors.weekly_review"
        elif (m := re.match(r"(?:cancel|drop|remove) research\s+"
                            r"(.+)", low)):
            _q = re.sub(r"\s+tomorrow$", "",
                        m.group(1).strip(" ?.!")
                        )
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend
                               if _q in r.get("query", "").lower()]
            m = None
            if len(_hits) > 1:
                reply, tool = ("Ambiguous research — name it "
                               "exactly: " + "; ".join(
                                   r["query"] for r in _hits[:5])
                               + ". Nothing cancelled."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching that "
                               "(name it)."), "research.refused"
            else:
                _row = _hits[-1]
                me["research"] = [r for r in _rows(me, "research")
                                  if r is not _row]
                _add_receipt(me, "research.cancel", _row["query"][:100],
                             {"kind": "research_cancel",
                              "text": _row.get("id", ""),
                              "row": dict(_row)})
                reply, tool = (f"Research cancelled: {_row['query']} "
                               f"— receipt, 'undo research' "
                               f"restores it."), "research.cancel"
        elif (m := re.match(r"make research\s+(.+?)\s+"
                            r"(urgent|normal)[.!? ]*$", low)):
            _q, _pri = m.group(1).strip(), m.group(2); m = None
            _pend = [r for r in _rows(me, "research")
                     if r.get("status") != "sourced"]
            _exact = [r for r in _pend
                      if r.get("query", "").lower() == _q]
            _hits = _exact or [r for r in _pend
                               if _q in r.get("query", "").lower()]
            if len(_hits) > 1:
                reply, tool = ("Ambiguous research — name it "
                               "exactly: " + "; ".join(
                                   r["query"] for r in _hits[:5])
                               + ". Nothing changed."), \
                    "research.refused-ambiguous"
            elif not _hits:
                reply, tool = ("No pending research matching that "
                               "(name it)."), "research.refused"
            else:
                _row = _hits[-1]; _prev = _row.get("priority", "normal")
                _row["priority"] = _pri
                _add_receipt(me, "research.priority",
                             f"{_row['query'][:80]} {_pri}",
                             {"kind": "research_priority",
                              "text": _row.get("id", ""),
                              "prev": _prev})
                reply, tool = (f"Research priority {_pri}: "
                               f"{_row['query']} (still "
                               f"research_unavailable_no_source_door; "
                               f"queue order only, never faked)."), \
                    "research.priority"
        elif (m := re.match(r"(?:allocate|put aside|set aside)\s+"
                            r"(.+?)\s+(?:to|for)\s+([a-z0-9][a-z0-9' \-]{1,40})"
                            r"[.!? ]*$", low)):
            _amt_text = m.group(1).strip()
            _a = _amount(_amt_text) if (
                re.fullmatch(r"\d[\d,]*(?:\.\d+)?\s*[km]?", _amt_text)
                and ("." not in _amt_text
                     or re.search(r"[km]$", _amt_text)
                     or float(_amt_text.replace(",", ""))
                     .is_integer())
                or re.fullmatch(r"[a-z\- ]+ (thousand|million)",
                                _amt_text)) else None
            _lab = m.group(2).strip()
            m = None
            _goals = [r for r in _rows(me, "money")
                      if r.get("kind") == "goal"
                      and r["label"].lower() == _lab]
            if not _a:
                reply, tool = ("Allocate needs one whole amount: "
                               "'allocate 30000 to laptop' (no "
                               "negatives/decimals/multiple "
                               "numbers). Nothing logged."), \
                    "money.refused"
            elif _money_math(me)["current"] is None:
                reply, tool = ("Allocate needs a taught balance "
                               "first — I won't allocate from an "
                               "unknown pool (seed excluded). "
                               "Nothing logged."), "money.refused"
            elif not _goals:
                reply, tool = ("Allocate needs an existing goal: "
                               "'save 200000 for laptop' then "
                               "'allocate 30000 to laptop'. "
                               "Nothing logged."), "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = ("Money ledger cap (200) — forget "
                               "first."), "money.refused"
            else:
                row = {"id": _door_id("money", _lab + str(_a)),
                       "kind": "allocation", "label": _lab[:80],
                       "amount": _a, "due_day": 0, "due_label": "",
                       "paid": False, "future": False,
                       "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.allocation",
                             f"{_lab} {_a}",
                             {"kind": "money", "text": row["id"]})
                mm = _money_math(me)
                reply = (f"Allocated {_a:,} to {_lab} from the "
                         f"after-bills pool (seed excluded): "
                         f"goals {mm.get('goals')}; unallocated "
                         f"{mm.get('unallocated_after_bills')}, "
                         f"over-allocated "
                         f"{mm.get('over_allocated')}. Receipt — "
                         f"'undo money' reverses.")
                tool = "money.allocation"
        elif (m := re.match(r"(?:drop|remove|cancel) goal\s+"
                            r"([a-z0-9][a-z0-9' \-]{1,40})[.!? ]*$", low)):
            _lab = m.group(1).strip(); m = None
            _gone = [r for r in _rows(me, "money")
                     if r["label"].lower() == _lab
                     and r.get("kind") in ("goal", "allocation")]
            if not _gone:
                reply, tool = ("No goal matching that (name it)."), \
                    "money.refused"
            else:
                _restore = [dict(r, _idx=i) for i, r in
                            enumerate(_rows(me, "money"))
                            if r in _gone]
                me["money"] = [r for r in _rows(me, "money")
                               if r not in _gone]
                _add_receipt(me, "money.goal_drop", _lab,
                             {"kind": "money_rows", "text": _lab,
                              "rows": _restore})
                reply, tool = (f"Goal dropped: {_lab} "
                               f"({len(_gone)} rows incl. "
                               f"allocations) — receipt, 'undo money' "
                               f"restores."), "money.goal_drop"
        elif (m := re.match(r"(?:move|reschedule) reminder\s+"
                            r"(.+)", low)):
            _rest = m.group(1).strip(); m = None
            _name = _when = ""
            _parts = _rest.split(" to ")
            for _i in range(1, len(_parts)):
                _cand_name = " to ".join(_parts[:_i]).strip()
                _cand_when = " to ".join(_parts[_i:]).strip()
                if _parse_due(_cand_when, me)[0]:
                    _name, _when = _cand_name, _cand_when
            _pend = _rows(me, "reminders")
            _exact = [r for r in _pend
                      if r["text"].lower() == _name]
            _hits = _exact or [r for r in _pend
                               if len(_name) >= 3 and re.search(
                                   r"(?<![a-z])" + re.escape(_name) +
                                   r"(?![a-z])", r["text"].lower())]
            _due, _due_label, _c = _parse_due(_when, me) if _when \
                else (0, "", "")
            if re.search(r"\b(energy|mood|slept|allocate|research)\b",
                         _when):
                reply, tool = ("Compound move ask refused named — "
                               "one door at a time. Nothing "
                               "moved."), "life.refused-compound"
            elif len(_hits) > 1:
                reply, tool = ("Ambiguous reminder — name it "
                               "exactly: " + "; ".join(
                                   r["text"] for r in _hits[:5])
                               + ". Nothing moved."), \
                    "life.refused-ambiguous"
            elif not _hits or not _due or _due < int(time.time()) - 60:
                reply, tool = ("Move needs a matching reminder and "
                               "a future time: 'move reminder call "
                               "mum to tomorrow at 9am'. Nothing "
                               "moved."), "life.refused"
            else:
                r = _hits[-1]
                _prev = {"prev_due": r.get("due_at") or 0,
                         "prev_surfaced": r.get("surfaced_at") or 0,
                         "prev_snoozes": r.get("snoozes", 0),
                         "prev_label": r.get("due_label", ""),
                         "prev_anchor": r.get("anchor") or 0,
                         "prev_anchor_day": r.get("anchor_day") or 0,
                         "prev_anchor_month": r.get("anchor_month") or 0}
                r["due_at"] = _due; r["due_label"] = _due_label
                r["surfaced_at"] = 0
                if r.get("recurrence"):
                    r["anchor"] = _due
                    _ld = datetime.datetime.fromtimestamp(
                        _due, _local_now(me)[0].tzinfo)
                    if r["recurrence"] in ("monthly", "yearly"):
                        r["anchor_day"] = _ld.day
                    if r["recurrence"] == "yearly":
                        r["anchor_month"] = _ld.month
                _add_receipt(me, "life.reminder_move", r["text"],
                             {"kind": "reminder_snooze",
                              "text": r["text"], **_prev})
                reply, tool = (f"Moved '{r['text']}' to "
                               f"{_due_label} — held, fires only "
                               f"when a wake surfaces it; 'undo "
                               f"reminder' restores."), \
                    "life.reminder_move"
        elif ((m := re.match(r"(?:research|look up|show sources(?: for)?|"
                            r"what'?s true about)\s+(.+)", low))
              and not re.search(r"\b(repos?|github)\b", low)) or \
                (re.search(r"\bshow (?:your )?sources\b", low)
                 and len(low.split()) > 3
                 and not re.match(r"(remember|note)\b", low)
                 and not re.search(r"\b(repos?|github)\b", low)):
            q = (m.group(1) if m else msg).strip(" ?.!")
            q = re.sub(r"(?i),?\s*(show (your )?sources|remember the "
                       r"answer).*$", "", q).strip(" ?.!")
            q = re.sub(r"(?i)^(urgent|asap)\s+", "", q)
            q = re.sub(r"(?i)\s+(urgent|asap)$", "", q).strip()
            _due_at, _due_label = 0, ""
            _dm = re.search(
                r"\s+by\s+(next\s+)?(tomorrow|monday|tuesday|"
                r"wednesday|thursday|friday|saturday|sunday|"
                r"\d{4}-\d{2}-\d{2})"
                r"(?:\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)?$",
                q, re.I)
            if _dm:
                _due_at, _due_label, _c = _parse_due(
                    q[_dm.start():].strip(), me)
                if _due_at and _dm.group(1):
                    _due_at += 7 * 86400
                    _due_label = "next " + _due_label
                if _due_at and _due_at >= int(time.time()):
                    q = q[:_dm.start()].strip(" ?.!")
                else:
                    _due_at, _due_label = 0, ""
            m = None
            _ident_vals = [str(v).lower() for v in
                           (me.get("identity") or {}).values()
                           if len(str(v)) >= 3]
            _priv_tokens = set()
            for _v in _ident_vals:
                _priv_tokens.update(w for w in re.split(
                    r"[^a-z0-9]+", _v) if len(w) >= 3)
            for _f in _fact_list(me):
                _priv_tokens.update(w for w in re.split(
                    r"[^a-z0-9]+", _fact_text(_f).lower())
                    if len(w) >= 4 and w not in (
                        "that", "with", "from", "this", "have"))
            for _r in (_rows(me, "money")
                       + [x for x in _rows(me, "health")
                          if x.get("kind") not in ("steps", "water")]):
                _priv_tokens.update(w for w in re.split(
                    r"[^a-z0-9]+",
                    str(_r.get("label", _r.get("text", ""))).lower())
                    if len(w) >= 4)
                if _r.get("amount"):
                    _priv_tokens.add(str(_r["amount"]))
            _q_tokens = set(re.split(r"[^a-z0-9]+", q.lower()))
            _junk_q = not q or bool(re.fullmatch(
                r"(by\s+)?(next\s+)?(tomorrow|monday|tuesday|"
                r"wednesday|thursday|friday|saturday|sunday)",
                q.lower()))
            _compound_q = bool(re.search(
                r"\b(allocate|remind me|add task|note:|slept|"
                r"energy \d|budget)\b|\beffort\s+\d", q.lower()))
            if _junk_q:
                reply = ("Research needs a question, not just a "
                         "deadline — 'research solar panels by "
                         "friday'. Nothing logged.")
                tool = "research.refused"
            elif _compound_q:
                reply = ("Compound research ask refused named — "
                         "one door at a time, nothing logged or "
                         "half-executed.")
                tool = "research.refused-compound"
            elif any(v in q.lower() for v in _ident_vals) or \
                    (_priv_tokens & _q_tokens) or _secret_shaped(q):
                reply = ("Research refused: that query carries a "
                         "private fact from your home "
                         "(research_query_private_fact) — queries "
                         "never leak owner facts. Nothing logged.")
                tool = "research.refused-private"
            elif any(r.get("status") != "sourced" and
                     r.get("query", "").lower() == q.lower()
                     for r in _rows(me, "research")):
                _row = [r for r in _rows(me, "research")
                        if r.get("status") != "sourced"
                        and r.get("query", "").lower()
                        == q.lower()][-1]
                _prev = _row.get("priority", "normal")
                if re.search(r"^research\s+(urgent|asap)\b|"
                             r"\b(urgent|asap)\s*$", low):
                    _row["priority"] = "urgent"
                _prev_due = (_row.get("due_at") or 0,
                             _row.get("due_label", ""))
                if _due_at:
                    _row["due_at"] = _due_at
                    _row["due_label"] = _due_label
                if _row["priority"] != _prev or (
                        _due_at and _prev_due != (_due_at, _due_label)):
                    _add_receipt(me, "research.dedupe", q[:100],
                                 {"kind": "research_brief",
                                  "text": _row.get("id", ""),
                                  "prev_brief": list(
                                      _row.get("brief") or []),
                                  "prev_priority": _prev,
                                  "prev_due_at": _prev_due[0],
                                  "prev_due_label": _prev_due[1]})
                reply = (f"Already queued — deduped, not logged "
                         f"twice: {q} (priority "
                         f"{_row['priority']}, age "
                         f"{_research_age_days(_row)}d, "
                         f"research_unavailable_no_source_door; "
                         f"never brain-only dressed researched).")
                tool = "research.dedupe"
            elif len(_rows(me, "research")) >= 50:
                reply = ("Research log cap (50) — 'forget my "
                         "research' first; nothing evicted silently.")
                tool = "research.refused-cap"
            else:
                _official_q = any("official" in r["text"].lower()
                                  for r in _rules_surface(me))
                row = {"id": _door_id("research", q), "query": q[:300],
                       "priority": ("urgent" if re.search(
                           r"^research\s+(urgent|asap)\b|\b(urgent|asap)\s*$",
                           low) else "normal"),
                       "brief": [f"answer: {q[:120]}",
                                 "cite url+title+fetched_at+quote_hash",
                                 ("only official sources (standing rule)"
                                  if _official_q else
                                  "prefer primary/official sources"),
                                 "remember conclusion with "
                                 "provenance=research, supersede prior"],
                       "status":
                           "research_unavailable_no_source_door",
                       "due_at": _due_at, "due_label": _due_label,
                       "sources": [], "conclusion": "", "t": _stamp()}
                me["research"] = _rows(me, "research") + [row]
                _add_receipt(me, "research.unavailable",
                             q[:100],
                             {"kind": "research", "text": row["id"]})
                _official = any("official" in r["text"].lower()
                                for r in _rules_surface(me))
                reply = (f"Research door: research_unavailable_"
                         f"no_source_door — no source/fetch door is "
                         f"granted yet, so I won't dress a brain "
                         f"guess as researched. Logged your question "
                         f"with a receipt ('undo research' removes "
                         f"it); when a source door is granted the "
                         f"answer must carry sources + fetched-at + "
                         f"quote hashes"
                         + (f"; deadline {_due_label} held in queue"
                            if _due_at else "")
                         + ("; your only-official-docs rule will "
                            "filter sources." if _official else "."))
                tool = "research.unavailable"
        elif re.fullmatch(r"(my research|research log|doors|"
                          r"show doors)[.!? ]*", low) and \
                not me.get("onboard_pending"):
            ds = _doors_surface(me); m = None
            reply = (f"Doors {ds['version']}: research "
                     f"{ds['research']['status']} "
                     f"(logged {ds['research']['logged']}, sourced "
                     f"{ds['research']['sourced']}); money entries "
                     f"{ds['money']['entries']} current "
                     f"{ds['money']['current']} floor "
                     f"{ds['money']['floor']:,} seed excluded; "
                     f"health entries {ds['health']['entries']} "
                     f"({ds['health']['note']}); life due "
                     f"{len(ds['life']['due_reminders'])} conflicts "
                     f"{ds['life']['conflicts'] or 'none'}. "
                     f"Coding entries {ds['coding']['entries']} "
                     f"({ds['coding']['status']}); design entries "
                     f"{ds['design']['entries']} "
                     f"({ds['design']['status']}). "
                     f"Coding/design: {ds['coding_design']}.")
            tool = "doors.read"
        elif (m := re.match(r"(?:save|savings goal|money goal)\b[:\s]*(.*)",
                            low)) and _amount(low) is not None:
            if re.search(r"\b(remind me|note:|task:|slept|steps)\b", low) \
                    or re.match(r"save\s+(note|task)\b", low):
                reply, tool = ("Compound door ask refused named — "
                               "one door at a time, nothing half-done."), "money.refused"
                m = None
                # fallthrough marker
                a = None
            _am = re.search(r"(\d[\d,]*(?:\.\d+)?\s*[km]?)", m.group(1)) if m else None
            a = (_amount(_am.group(1)) if _am else _amount(m.group(1))) if m else None; m = None
            _lab = re.search(r"\bfor\s+([a-z0-9][a-z0-9' \-]{1,40}?)(?:\s+(?:by|and)\b|$)",
                             low)
            label = (_lab.group(1).strip() if _lab else "savings")
            label = label.strip() or "savings"
            _by = re.search(r"\bby\s+((?:next\s+)?[a-z]+(?:\s+\d{1,2})?)", low)
            if a and a < 100 and not re.search(r"\bfor\b", low):
                a = None
            if re.search(r"\b(hours?|minutes?|times)\b", low) and \
                    not re.search(r"\bfor\b.*\b(laptop|phone|rent|school|car|house)\b", low):
                a = None
            if not a:
                if tool != "money.refused":
                    reply, tool = "Name a goal amount: 'save 200000 for laptop'.", "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = "Money ledger cap (200) — forget first.", "money.refused"
            else:
                row = {"id": _door_id("money", label + str(a)),
                       "kind": "goal", "label": label[:80], "amount": a,
                       "due_day": 0,
                       "due_label": ("by " + _by.group(1)) if _by else "",
                       "paid": False, "future": False, "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _add_receipt(me, "money.goal", f"{label} {a}",
                             {"kind": "money", "text": row["id"]})
                mm = _money_math(me); g = mm.get("goal") or {}
                reply = (f"Money goal: save {a:,} for {label}"
                         + (f" {row['due_label']}" if row["due_label"] else "")
                         + (f"; after bills you have {g.get('saved_toward'):,} "
                            f"({g.get('pct')}%), {g.get('remaining'):,} to go"
                            if g.get("remaining") is not None else
                            "; teach a balance and I'll track progress")
                         + ". Local ledger, seed excluded; 'undo money' reverses.")
                tool = "money.goal"
        elif (m := re.match(r"(?:money floor|set (?:my )?money floor|"
                            r"my floor is|floor is|floor)\s+(.+)", low)):
            a = _amount(m.group(1)); m = None
            if a:
                _prev_floor = me.get("money_floor") or 0
                me["money_floor"] = a
                _add_receipt(me, "money.floor", f"floor {a}",
                             {"kind": "money_floor", "text": "floor",
                              "prev": _prev_floor})
                reply = (f"Money floor set: never plan under {a:,} "
                         f"(local ledger; play seed excluded).")
                tool = "money.floor"
            else:
                reply, tool = "Name an amount: 'money floor 50000'.", \
                    "money.refused"
        elif (m := re.search(r"can i (?:afford|buy)\b(.+)", low)):
            rest = m.group(1); m = None
            a = _amount(rest)
            _floor_m = re.search(
                r"(?:under|below|floor(?: of)?)\s+([\d,\.]+\s*[km]?)",
                rest)
            floor = _amount(_floor_m.group(1)) if _floor_m \
                else _money_floor(me)
            # purchase amount = first amount that is not the floor
            amounts = [x for x in re.findall(
                r"(\d[\d,]*(?:\.\d+)?\s*[km]?)"
                r"(?!(?:st|nd|rd|th)\b)", rest)]
            parsed = [_amount(x) for x in amounts]
            parsed = [x for x in parsed if x]
            if floor and floor in parsed and len(parsed) > 1:
                parsed.remove(floor)
            a = parsed[-1] if parsed else None
            mm = _money_math(me)
            if not a:
                reply = ("Name the price: 'can I afford keyboard "
                         "45000' — deterministic math, never brain "
                         "arithmetic.")
                tool = "money.refused"
            elif mm["current"] is None:
                reply = ("I don't have a real balance yet, so I "
                         "won't invent one (play seed 2500 excluded, "
                         "named). Teach me: 'money balance 120000', "
                         "'bill rent 80000 due 3rd', 'income salary "
                         "200000'.")
                tool = "money.insufficient-data"
            else:
                after = mm["current"] - a
                after_bills = after - mm["bill_total"] \
                    - (mm.get("effective_allocated") or 0)
                ok = after_bills >= floor
                _add_receipt(me, "money.check",
                             f"afford {a} current {mm['current']} "
                             f"bills {mm['bill_total']} floor {floor} "
                             f"ok={ok}",
                             {"kind": "money_check",
                              "text": f"afford {a}"})
                reply = (f"{'Yes' if ok else 'Not safely'} — "
                         f"deterministic: current {mm['current']:,} "
                         f"(balance {mm['base']:,} + income "
                         f"{mm['income']:,} − expense "
                         f"{mm['expense']:,}; play seed excluded) "
                         f"− purchase {a:,} = {after:,}; − bills due + allocated reserved "
                         f"{mm['bill_total']:,} = {after_bills:,}; "
                         f"floor {floor:,}"
                         + (f"; total debt {mm['total_debt']:,}, "
                            f"receivable "
                            f"{mm.get('total_receivable') or 0:,}, "
                            f"net position after purchase "
                            f"{after - mm['total_debt'] + (mm.get('total_receivable') or 0):,} "
                            f"(debt/receivable named, not in "
                            f"floor math; receivable not cash "
                            f"until collected)"
                            if mm.get("total_debt")
                            or mm.get("total_receivable") else "")
                         + (f"; upcoming income "
                            f"{mm.get('upcoming_income', 0):,} not "
                            f"counted yet" if mm.get(
                                "upcoming_income") else "")
                         + (f"; expected income "
                            f"{mm.get('expected_income_total') or 0:,} "
                            f"not counted as cash until "
                            f"received"
                            if mm.get("expected_income_total")
                            else "")
                         + (f"; allocated to goals "
                            f"{mm.get('allocated_total')} "
                            f"(unallocated after bills "
                            f"{mm.get('unallocated_after_bills')})"
                            if mm.get("allocated_total") else "")
                         + (f"; note: goal {mm['goal']['label']} needs "
                            f"{mm['goal']['remaining']:,} more after bills"
                            if mm.get("goal") and
                            mm["goal"].get("remaining") else "")
                         + ". Receipt on your strip.")
                tool = "money.check"
        elif (m := re.match(r"(?:money balance|my balance is|"
                            r"balance is|income|salary|bill|expense|"
                            r"spent)\b[:\s]*(.*)", low)) and \
                _amount(low) is not None and not re.search(
                    r"\b(wallet|slots|daily)\b", low):
            kind = ("balance" if "balance" in low else
                    "income" if re.match(r"(income|salary)\b", low) else
                    "bill" if low.startswith("bill") else "expense")
            a = _amount(m.group(1)) or _amount(low)
            label = re.sub(r"^(money balance|my balance is|balance is|"
                           r"income|salary|bill|expense|spent)\b[:\s]*",
                           "", low)
            if kind == "balance":
                label = re.sub(r"^balance\b[:\s]*", "", label)
            label = re.sub(r"^(?:on|for)\s+", "", label)
            label = re.sub(r"\b(due|this week|today|tomorrow|"
                           r"monday|tuesday|wednesday|thursday|"
                           r"friday|saturday|sunday)\b.*$", "",
                           label)
            label = re.sub(r"(?:₦|ngn)?\s*(?<![a-z0-9])\d[\d,]*(?:\.\d+)?\s*[km]?\b",
                           "", label).strip(" ,:")
            label = re.sub(r"^(?:on|for)\s+", "", label) or kind
            due_day = 0; due_label = ""
            dm = re.search(r"due\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b",
                           low)
            if dm and 1 <= int(dm.group(1)) <= 31:
                due_day = int(dm.group(1)); due_label = f"due {due_day}"
            elif re.search(r"\btomorrow\b", low):
                _loc, _tz = _local_now(me)
                due_day = (_loc + datetime.timedelta(days=1)).day
                due_label = "tomorrow"
            elif re.search(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", low):
                _wd = re.search(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", low).group(1)
                due_label = _wd
                _loc, _tz = _local_now(me)
                _days = {"monday":0,"tuesday":1,"wednesday":2,"thursday":3,"friday":4,"saturday":5,"sunday":6}
                _ahead = (_days[_wd] - _loc.weekday()) % 7
                due_day = (_loc + datetime.timedelta(days=_ahead)).day
            m = None
            if a is None or (a == 0 and kind != "balance"):
                reply, tool = "Name an amount, e.g. 'bill rent 80000 due 3rd'.", "money.refused"
            elif len(_rows(me, "money")) >= 200:
                reply, tool = "Money ledger cap (200) — forget an entry first; nothing evicted.", "money.refused"
            else:
                row = {"id": _door_id("money", label + str(a)),
                       "kind": kind, "label": label[:80], "amount": a,
                       "due_day": due_day, "due_label": due_label,
                       "paid": False,
                       "future": bool(kind in ("income", "expense")
                           and (due_label or re.search(
                               r"\bdue\b|friday|tomorrow", low))),
                       "t": _stamp()}
                me["money"] = (_rows(me, "money") + [row])[-200:]
                _auto = []
                if kind == "expense" and not row["future"]:
                    for _b in _rows(me, "money"):
                        if _b.get("kind") == "bill" and \
                                not _b.get("paid") and a >= _b["amount"] and \
                                re.search(r"(?<![a-z])" + re.escape(
                                    _b.get("label", "").lower())
                                    + r"(?![a-z])", label):
                            _b["paid"] = True; _auto.append(_b.get("id"))
                _add_receipt(me, "money." + kind,
                             f"{label} {a}",
                             {"kind": "money", "text": row["id"],
                              **({"auto_paid": _auto} if _auto else {})})
                mm = _money_math(me)
                reply = (f"Money logged: {kind} "
                         f"{label + ' ' if label != kind else ''}{a:,}"
                         + (f" ({due_label})" if due_label else "")
                         + f". Current {mm['current'] if mm['current'] is not None else 'unknown — teach a balance'}"
                         f"; bills due {mm['bill_total']:,}; floor "
                         f"{mm['floor']:,}; play seed excluded. "
                         f"Receipt — 'undo money' reverses.")
                tool = "money." + kind
        elif re.fullmatch(r"(my money|money|money door|"
                          r"what'?s due|my balance|balance)[.!? ]*",
                          low) and not me.get("onboard_pending"):
            mm = _money_math(me); m = None
            reply = ("Money door (local deterministic ledger; play "
                     "seed excluded, no bank connector claimed): "
                     f"current {mm['current']}, income "
                     f"{mm['income']:,}, expense {mm['expense']:,}, "
                     f"bills due {mm['bill_total']:,} "
                     f"({'; '.join(b['label'] + ' ' + format(b['amount'], ',') for b in mm['bills']) or 'none'}), "
                     f"floor {mm['floor']:,}; after bills "
                     f"{mm.get('after_bills')}, headroom above floor "
                     f"{mm.get('headroom_above_floor')}; goal "
                     f"{mm.get('goal') or 'none — say save 200000 for laptop'}; "
                     f"spent by label {mm.get('spent_by_label') or {}}; "
                     f"bills due soon {_bills_due_soon(me) or 'none'}; "
                     f"allocated {mm.get('allocated_total')} "
                     f"unallocated {mm.get('unallocated_after_bills')} "
                     f"over-allocated {mm.get('over_allocated')}; "
                     f"projection 30d {mm.get('projection_30d')} "
                     f"({mm.get('projection_note')}); spent 30d "
                     f"{mm.get('spent_30d')}, runway "
                     f"{mm.get('runway_months')} months "
                     f"({mm.get('runway_note')}); debts "
                     f"{mm.get('debts') or 'none'} total debt "
                     f"{mm.get('total_debt')}, receivables "
                     f"{mm.get('receivables') or 'none'} total "
                     f"receivable {mm.get('total_receivable')} "
                     f"(not cash until collected), net position "
                     f"{mm.get('net_position')}; expected income "
                     f"{mm.get('expected_income') or 'none'} "
                     f"total {mm.get('expected_income_total')} "
                     f"(overdue "
                     f"{mm.get('expected_income_overdue')}, due "
                     f"30d {mm.get('expected_income_due_30d')}; "
                     f"not cash until received); wishlist "
                     f"{mm.get('wishlist') or 'none'} total "
                     f"{mm.get('wishlist_total')} affordable "
                     f"{mm.get('wishlist_affordable')} "
                     f"(not spent); installments "
                     f"{mm.get('installments') or 'none'} "
                     f"monthly "
                     f"{mm.get('installment_monthly_total')} "
                     f"remaining "
                     f"{mm.get('installment_remaining_total')}; refunds "
                     f"{mm.get('refunds') or 'none'} remaining "
                     f"{mm.get('refund_remaining_total')} (not cash until received); cashbacks "
                     f"{mm.get('cashbacks') or 'none'} remaining "
                     f"{mm.get('cashback_remaining_total')} (not cash until received); reimbursements "
                     f"{mm.get('reimbursements') or 'none'} remaining "
                     f"{mm.get('reimbursement_remaining_total')} (not cash until received); deposits "
                     f"{mm.get('deposits') or 'none'} remaining "
                     f"{mm.get('deposit_remaining_total')} (not cash until received); advances "
                     f"{mm.get('advances') or 'none'} remaining "
                     f"{mm.get('advance_remaining_total')} (not cash until received); grants "
                     f"{mm.get('grants') or 'none'} remaining "
                     f"{mm.get('grant_remaining_total')} (not cash until received); stipends "
                     f"{mm.get('stipends') or 'none'} remaining "
                     f"{mm.get('stipend_remaining_total')} (not cash until received); dividends "
                     f"{mm.get('dividends') or 'none'} remaining "
                     f"{mm.get('dividend_remaining_total')} (not cash until received). "
                     f"Teach: 'money balance "
                     "120000', 'bill rent 80000 due 3rd'.")
            tool = "money.read"
        elif re.search(r"\b(diagnose|what'?s wrong with|is it serious|"
                       r"should i take|treatment for|do i have|"
                       r"is my \w+ broken)\b", low):
            m = None
            reply = ("I track, I don't diagnose — here's your log "
                     "to show a clinician: "
                     + ("; ".join(r["text"] for r in
                                  _rows(me, "health")[-5:])
                        or "nothing logged yet")
                     + ". Log it plainly: 'knee hurts', 'slept 5 hours'.")
            tool = "health.tracking-not-diagnosis"
        elif re.search(r"\b(slept|sleep|steps|walked|water|energy|mood|weight|weigh|pain|blood pressure|heart rate|bp \d|knee hurts|back hurts|"
                       r"headache|workout|physio|medication|"
                       r"appointment|adjust today)\b", low) and \
                not re.search(r"\bsave\s+\d", low) and \
                not re.match(r"(what|show|list|my health|add task|"
                             r"task|todo|remind me|note|my note|journal|remember|snooze|done reminder|is|forget|delete|remove)\b",
                             low):
            m = None; logged = []
            sm = re.search(r"(?:slept|sleep)\s+(\d+(?:\.\d+)?)\s*"
                           r"(?:hours?|hrs?|h)\b", low)
            if sm and re.search(r"\b(didn'?t|did not|no|not|never|"
                                r"will|tomorrow|plan to)\b", low):
                sm = None
            if sm:
                v = float(sm.group(1))
                if 0 < v <= 24:
                    row = {"id": _door_id("health", "sleep" + str(v)),
                           "kind": "sleep", "text": f"slept {v:g} hours",
                           "value": v, "unit": "hours", "date": "",
                           "t": _stamp()}
                    me["health"] = (_rows(me, "health") + [row])[-200:]
                    _add_receipt(me, "health.sleep", row["text"],
                                 {"kind": "health", "text": row["id"]})
                    logged.append(row["text"])
            for pat, kind in ((r"\b(knee hurts|back hurts|headache|"
                               r"\w+ hurts)\b", "symptom"),
                              (r"\b(workout[^,.]*|ran \d+[^,.]*|"
                               r"gym session[^,.]*)", "workout"),
                              (r"\b(physio[^,.]*|appointment[^,.]*)",
                               "appointment"),
                              (r"\b(medication[^,.]*|took my [^,.]*"
                               r"(?:pill|meds)[^,.]*)", "medication")):
                hm = re.search(pat, low)
                if hm and re.search(
                        r"\b(no|not|never|didn'?t|will|tomorrow|"
                        r"cancel|cancelled)\b", low):
                    hm = None
                if hm and kind == "medication" and (
                        low.rstrip().endswith("?")
                        or re.match(r"(did|have|has|is|are|do|"
                                    r"does|when)\b", low)
                        or re.search(r"\b(she|he|her|his|their|"
                                     r"mum|mom|dad|brother|sister|"
                                     r"i'?ll|will|tomorrow|"
                                     r"temperature)\b",
                                     low)):
                    hm = None
                if hm and kind == "symptom" and re.search(
                        r"\b(no|not|never)\s+\w*\s*$",
                        low[:hm.start()] + " "):
                    hm = None
                if hm and not (kind == "appointment"
                               and "physio" in low
                               and any("physio" in x for x in logged)):
                    text = hm.group(1).strip()
                    if any(text in x for x in logged): continue
                    row = {"id": _door_id("health", text),
                           "kind": kind, "text": text[:200],
                           "value": 0, "unit": "", "date": "",
                           "t": _stamp()}
                    me["health"] = (_rows(me, "health") + [row])[-200:]
                    _add_receipt(me, "health." + kind, text,
                                 {"kind": "health", "text": row["id"],
                                  **({"reminder": text}
                                     if kind == "appointment"
                                     else {})})
                    logged.append(text)
                    if kind == "appointment":
                        due, due_label, _c = _parse_due(low, me)
                        me["reminders"] = (_rows(me, "reminders") + [{
                            "text": text, "t": _stamp(),
                            "due_at": due, "due_label": due_label,
                            "surfaced_at": 0}])[-100:]
                        _add_receipt(me, "reminder.add", text,
                                     {"kind": "reminder", "text": text})
            _neg = bool(re.search(
                r"\b(didn'?t|did not|no|not|never|goal|tomorrow|"
                r"yesterday|will|plan to)\b", low))
            _stm = None if _neg else re.search(
                r"(\d[\d,]*)\s*steps\b", low)
            if _stm:
                v = int(_stm.group(1).replace(",", ""))
                if 0 < v <= 200000:
                    row = {"id": _door_id("health", "steps" + str(v)),
                           "kind": "steps", "text": f"{v} steps",
                           "value": v, "unit": "steps", "date": "",
                           "t": _stamp()}
                    me["health"] = (_rows(me, "health") + [row])[-200:]
                    _add_receipt(me, "health.steps", row["text"],
                                 {"kind": "health", "text": row["id"]})
                    logged.append(row["text"])
            _wm = None if _neg else re.search(r"(\d+(?:\.\d+)?)\s*(?:litres?|liters?|l)\b[^,.]*water|water[^,.]*?(\d+(?:\.\d+)?)\s*(?:litres?|liters?|l)\b", low)
            if _wm:
                v = float(_wm.group(1) or _wm.group(2))
                if 0 < v <= 20:
                    row = {"id": _door_id("health", "water" + str(v)),
                           "kind": "water", "text": f"water {v:g}l",
                           "value": v, "unit": "litres", "date": "",
                           "t": _stamp()}
                    me["health"] = (_rows(me, "health") + [row])[-200:]
                    _add_receipt(me, "health.water", row["text"],
                                 {"kind": "health", "text": row["id"]})
                    logged.append(row["text"])
            for _kind in ("energy", "mood"):
                    _em = re.search(_kind + r"(?:\s+is)?[:\s]+"
                                    r"(\d{1,2}(?:\.\d+)?)"
                                    r"(?:\s*/\s*10)?\b", low)
                    _scoped_neg = bool(_em and re.search(
                        r"\b(didn'?t|did not|no|not|never|goal|"
                        r"tomorrow|yesterday|will|plan to)\b[^,.]*$",
                        low[:_em.start()]))
                    if _em and not _scoped_neg and \
                            "remind me" not in low and \
                            1 <= float(_em.group(1)) <= 10:
                        _v = float(_em.group(1))
                        _v = int(_v) if _v.is_integer() else _v
                        row = {"id": _door_id("health",
                                              _kind + str(_v)),
                               "kind": _kind,
                               "text": f"{_kind} {_v}/10",
                               "value": _v, "unit": "/10",
                               "date": "", "t": _stamp()}
                        me["health"] = (_rows(me, "health")
                                        + [row])[-200:]
                        _add_receipt(me, "health." + _kind,
                                     row["text"],
                                     {"kind": "health",
                                      "text": row["id"]})
                        logged.append(row["text"])
            _question = bool(re.match(
                r"(how|why|what|when|where|is|are|do|does)\b", low)
                or low.rstrip().endswith("?"))
            def _scoped_ok(pos):
                seg = re.split(r"[,;]|\band\b", low[:pos])[-1]
                return not re.search(
                    r"\b(no|not|never|didn'?t|did not|will|tomorrow|"
                    r"yesterday|goal|plan to)\b", seg)
            if not _question:
                for _wtm in re.finditer(
                        r"(?:i weigh|my weight|weight)(?:\s+is)?[:\s]+"
                        r"(\d+(?:\.\d+)?)\s*(kg|lb|lbs)\b", low):
                    _pre = low[:_wtm.start()].rstrip()
                    if re.search(r"\b(package|laptop|brother|sister|"
                                 r"his|her|their|its|the|a|an)$", _pre) \
                            and "my weight" not in _wtm.group(0) \
                            and "i weigh" not in _wtm.group(0):
                        continue
                    if not _scoped_ok(_wtm.start()): continue
                    _v = float(_wtm.group(1))
                    if _wtm.group(2) in ("lb", "lbs"):
                        _v = round(_v * 0.45359237, 2)
                    if not 20 <= _v <= 500: continue
                    _v = int(_v) if float(_v).is_integer() else _v
                    row = {"id": _door_id("health", "weight" + str(_v)),
                           "kind": "weight",
                           "text": f"weight {_v}kg",
                           "value": _v, "unit": "kg", "date": "",
                           "t": _stamp()}
                    me["health"] = (_rows(me, "health") + [row])[-200:]
                    _add_receipt(me, "health.weight", row["text"],
                                 {"kind": "health", "text": row["id"]})
                    logged.append(row["text"])
                for _pnm in re.finditer(
                        r"(?:(\w+)\s+)?pain(?:\s+level|\s+is(?:\s+at)?)?"
                        r"[:\s]+(\d{1,2}(?:\.\d+)?)"
                        r"(?:\s*/\s*10)?\b", low):
                    if not _scoped_ok(_pnm.start()): continue
                    if not 0 <= float(_pnm.group(2)) <= 10: continue
                    _v = float(_pnm.group(2))
                    _v = int(_v) if _v.is_integer() else _v
                    _where = (_pnm.group(1) + " ") if _pnm.group(1) \
                        and _pnm.group(1) not in (
                            "my", "the", "a", "no", "not") else ""
                    row = {"id": _door_id("health", "pain" + str(_v)),
                           "kind": "pain",
                           "text": f"{_where}pain {_v}/10",
                           "value": _v, "unit": "/10", "date": "",
                           "t": _stamp()}
                    me["health"] = (_rows(me, "health") + [row])[-200:]
                    _add_receipt(me, "health.pain", row["text"],
                                 {"kind": "health", "text": row["id"]})
                    logged.append(row["text"])
            if not _question:
                _bpm = re.search(
                    r"(?:blood pressure|bp)(?:\s+is)?[:\s]+"
                    r"(\d{2,3})\s*/\s*(\d{2,3})\b", low)
                if _bpm and _scoped_ok(_bpm.start()) and not \
                        re.search(r"\b(mum|mom|dad|brother|"
                                  r"sister|her|his|their|dog|"
                                  r"cat|package)\b[^,.]*$",
                                  low[:_bpm.start()]) and not \
                        re.search(r"\b(tomorrow|will|don'?t|do not)\b", re.split(r"[,;]|\band\b", low[_bpm.end():])[0]):
                    _sys, _dia = int(_bpm.group(1)), \
                        int(_bpm.group(2))
                    if 60 <= _sys <= 300 and 30 <= _dia <= 200 \
                            and _dia < _sys:
                        row = {"id": _door_id(
                                   "health", f"bp{_sys}/{_dia}"),
                               "kind": "blood_pressure",
                               "text": f"blood pressure "
                                       f"{_sys}/{_dia}",
                               "value": _sys, "diastolic": _dia,
                               "unit": "mmHg", "date": "",
                               "t": _stamp()}
                        me["health"] = (_rows(me, "health")
                                        + [row])[-200:]
                        _add_receipt(me, "health.blood_pressure",
                                     row["text"],
                                     {"kind": "health",
                                      "text": row["id"]})
                        logged.append(row["text"])
                _hrm = re.search(
                    r"(?:resting\s+)?heart rate(?:\s+is)?[:\s]+"
                    r"(\d{2,3})\s*(?:bpm)?\b", low)
                if _hrm and _scoped_ok(_hrm.start()) and not \
                        re.search(r"\b(mum|mom|dad|brother|"
                                  r"sister|her|his|their|dog|"
                                  r"cat|package)\b[^,.]*$",
                                  low[:_hrm.start()]) and not \
                        re.search(r"\b(tomorrow|will|don'?t|do not)\b", re.split(r"[,;]|\band\b", low[_hrm.end():])[0]):
                    _v = int(_hrm.group(1))
                    if 30 <= _v <= 250:
                        row = {"id": _door_id("health",
                                              "hr" + str(_v)),
                               "kind": "heart_rate",
                               "text": f"heart rate {_v} bpm",
                               "value": _v, "unit": "bpm",
                               "date": "", "t": _stamp()}
                        me["health"] = (_rows(me, "health")
                                        + [row])[-200:]
                        _add_receipt(me, "health.heart_rate",
                                     row["text"],
                                     {"kind": "health",
                                      "text": row["id"]})
                        logged.append(row["text"])
            if logged and "remind me" in low and not any(
                    "appointment" in x or "physio" in x
                    for x in logged):
                _rm = re.search(r"remind me(?:\s+to)?\s+([^,.]+)",
                                low)
                if _rm:
                    _due, _lab, _clean = _parse_due(
                        _rm.group(1), me)
                    if _clean:
                        me["reminders"] = (
                            _rows(me, "reminders") + [{
                                "text": _clean, "t": _stamp(),
                                "due_at": _due,
                                "due_label": _lab,
                                "surfaced_at": 0}])[-100:]
                        _add_receipt(me, "reminder.add", _clean,
                                     {"kind": "reminder",
                                      "text": _clean})
                        logged.append(f"reminder: {_clean}")
            adj = _health_adjustment(me)
            _hint = (" Energy/mood/pain are 1-10 (pain 0-10): "
                     "'energy 3/10', 'knee pain 7/10'; weight "
                     "20-500kg: 'weight 70kg'."
                     if not logged and re.search(
                         r"\b(energy|mood|pain|weight|weigh)\b", low)
                     else "")
            reply = (("Health logged: " + "; ".join(logged) + ". "
                      if logged else
                      "Nothing health-shaped logged." + _hint + " ")
                     + adj["note"] + ". Tracking not diagnosis; "
                     "receipt — 'undo health' reverses latest.")
            tool = "health.log"
        elif re.fullmatch(r"(my health|health|health door|"
                          r"health log)[.!? ]*", low) and \
                not me.get("onboard_pending"):
            adj = _health_adjustment(me); m = None
            reply = ("Health door (tracking, not diagnosis): "
                     + ("; ".join(f"{r['kind']}: {r['text']}"
                                  for r in _rows(me, "health")[-5:])
                        or "nothing logged")
                     + f". {adj['note']}. Sleep avg recent "
                     f"{adj.get('sleep_avg_recent')}, debt vs 8h "
                     f"{adj.get('sleep_debt_hours')}h, steps latest "
                     f"{adj.get('steps_latest')}, water latest "
                     f"{adj.get('water_latest')}l; sleep trend "
                     f"{adj.get('sleep_trend')}, steps avg "
                     f"{adj.get('steps_avg_recent')}, water avg "
                     f"{adj.get('water_avg_recent')}, workouts "
                     f"{adj.get('workouts_recent')}, energy "
                     f"{adj.get('energy_latest')}, mood "
                     f"{adj.get('mood_latest')}, weight "
                     f"{adj.get('weight_latest_kg')}kg delta "
                     f"{adj.get('weight_delta_kg')}, pain "
                     f"{adj.get('pain_latest')}/10, bp "
                     f"{adj.get('bp_latest')}, heart rate "
                     f"{adj.get('heart_rate_latest')} bpm, temp "
                     f"{adj.get('temperature_latest_c')}C, meds "
                     f"caffeine recent {adj.get('caffeine_recent_mg')}mg, "
                     f"blood sugar {adj.get('blood_sugar_latest_mg_dl')} mg/dL, "
                     f"spo2 {adj.get('spo2_latest')}% avg "
                     f"{adj.get('spo2_avg_recent')}%, "
                     f"respiratory rate "
                     f"{adj.get('respiratory_rate_latest')}/min "
                     f"avg "
                     f"{adj.get('respiratory_rate_avg_recent')}"
                     f"/min, hrv {adj.get('hrv_latest_ms')}ms "
                     f"avg {adj.get('hrv_avg_recent_ms')}ms, "
                     f"vo2 max {adj.get('vo2_max_latest')} avg "
                     f"{adj.get('vo2_max_avg_recent')}, "
                     f"body fat {adj.get('body_fat_latest')}% "
                     f"avg {adj.get('body_fat_avg_recent')}%, "
                     f"muscle mass {adj.get('muscle_mass_latest_kg')}kg "
                     f"avg {adj.get('muscle_mass_avg_recent_kg')}kg, "
                     f"waist {adj.get('waist_latest_cm')}cm "
                     f"avg {adj.get('waist_avg_recent_cm')}cm, "
                     f"hip {adj.get('hip_latest_cm')}cm "
                     f"avg {adj.get('hip_avg_recent_cm')}cm, "
                     f"chest {adj.get('chest_latest_cm')}cm "
                     f"avg {adj.get('chest_avg_recent_cm')}cm, "
                     f"neck {adj.get('neck_latest_cm')}cm "
                     f"avg {adj.get('neck_avg_recent_cm')}cm, "
                     f"calf {adj.get('calf_latest_cm')}cm "
                     f"avg {adj.get('calf_avg_recent_cm')}cm, "
                     f"forearm {adj.get('forearm_latest_cm')}cm "
                     f"avg {adj.get('forearm_avg_recent_cm')}cm, "
                     f"thigh {adj.get('thigh_latest_cm')}cm "
                     f"avg {adj.get('thigh_avg_recent_cm')}cm, "
                     f"taken {adj.get('medication_taken_recent')} "
                     f"missed {adj.get('medication_missed_recent')} "
                     f"(48h), sleep range "
                     f"{adj.get('sleep_range_recent')}. "
                     f"Tracking not diagnosis.")
            tool = "health.read"
        elif re.search(r"\b(plan my (?:day|tomorrow|afternoon)|"
                       r"tomorrow'?s packed|packed tomorrow|"
                       r"life door|day plan)\b", low):
            m = None
            if "remind me" in low:
                rm = re.search(r"remind me(?:\s+to)?\s+([^,.]+)", low)
                if rm:
                    due, due_label, cleaned = _parse_due(
                        rm.group(1) + (" tomorrow" if "tomorrow" in low
                                       else ""), me)
                    me["reminders"] = (_rows(me, "reminders") + [{
                        "text": cleaned, "t": _stamp(), "due_at": due,
                        "due_label": due_label,
                        "surfaced_at": 0}])[-100:]
                    _add_receipt(me, "reminder.add", cleaned,
                                 {"kind": "reminder", "text": cleaned})
            me["life_plan_prev"] = [str(t.get("text", ""))
                                    for t in _rows(me, "tasks")
                                    if isinstance(t, dict)]
            # Lighten: workout/gym tasks move after others when
            # health says lighten; conflicts named, never hidden.
            adj = _health_adjustment(me)
            _physio_rule = any(
                "physio" in r["text"].lower() and (
                    "run" in r["text"].lower()
                    or "gym" in r["text"].lower())
                for r in _rules_surface(me))
            if any((t.get("deferred_until") or 0)
                   > int(time.time())
                   for t in _rows(me, "tasks")
                   if isinstance(t, dict)):
                me["tasks"] = sorted(
                    _rows(me, "tasks"),
                    key=lambda t: 1 if (t.get("deferred_until")
                                        or 0) > int(time.time())
                    else 0)
            if adj["lighten_today"] or "move gym" in low or \
                    "packed" in low or _physio_rule:
                me["tasks"] = sorted(
                    _rows(me, "tasks"),
                    key=lambda t: (
                        1 if (t.get("deferred_until") or 0)
                        > int(time.time()) else 0,
                        {"low": 0, "medium": 1, "": 2,
                         "high": 3}.get(
                             t.get("energy_level") or "", 2)
                        if adj["lighten_today"] else 0,
                        0 if t.get("priority") == "urgent" else 1,
                        1 if re.search(
                            r"\b(gym|run|workout)\b",
                            str(t.get("text", "")), re.I) else 0))
            _tasks9 = [t for t in _rows(me, "tasks")
                       if isinstance(t, dict)]
            _by_text = {str(t.get("text", "")).lower(): t
                        for t in _tasks9 if not t.get("done")}
            _ordered, _seen9 = [], set()
            def _visit9(t, stack):
                _k = str(t.get("text", "")).lower()
                if _k in _seen9 or _k in stack: return
                stack.add(_k)
                _dep = (t.get("depends_on") or "").lower()
                if _dep in _by_text:
                    _visit9(_by_text[_dep], stack)
                stack.discard(_k); _seen9.add(_k)
                _ordered.append(t)
            for _t9 in _tasks9:
                if not _t9.get("done"): _visit9(_t9, set())
            me["tasks"] = _ordered + [
                t for t in _tasks9 if t.get("done")]
            plan_id = _door_id("life", low)
            _add_receipt(me, "life.plan",
                         "day plan; conflicts=" +
                         str(len(_life_conflicts(me))),
                         {"kind": "life_plan", "text": plan_id})
            board = _today_board(me)
            reply = (f"Day plan — next move: "
                     f"{board['next_move']['text']} "
                     f"({board['next_move']['why']}). Open tasks: "
                     f"{', '.join(board['open_tasks']) or 'none'}. "
                     f"Due reminders: "
                     f"{[r['text'] for r in board['doors']['life']['due_reminders']] or 'none'}; "
                     f"upcoming: "
                     f"{[(r['text'], r['due_label']) for r in board['doors']['life']['upcoming_reminders']] or 'none'}. "
                     f"Health: {adj['note']}. Conflicts: "
                     f"{_life_conflicts(me) or 'none named'}. "
                     f"Next moves: {_next_moves(me) or 'none'}. "
                     f"Open task estimates total "
                     f"{board['doors']['life'].get('open_estimate_minutes')} "
                     f"minutes (deferred excluded); capacity "
                     f"{board['doors']['life'].get('capacity_minutes')} "
                     f"minutes, remaining "
                     f"{board['doors']['life'].get('capacity_remaining_minutes')}. "
                     f"Receipt — 'undo plan' restores prior order.")
            tool = "life.plan"
        elif (_multi := _learn_identity_multi(me, msg)) is not None:
            m = None; _parts = []
            for _field, _old, _new in _multi:
                if _field.endswith("-duplicate"):
                    _parts.append(f"{_new} named twice — first "
                                  "kept, duplicate not stored")
                elif _field.endswith("-invalid"):
                    _parts.append(f"{_field[:-8]} '{_new}' not "
                                  "accepted — unchanged")
                elif _field == "timezone-invalid":
                    _parts.append(f"timezone '{_new}' not known — "
                                  "unchanged")
                else:
                    _add_receipt(me, "identity.learn",
                                 f"{_field} is {_new}")
                    _parts.append(f"{_field}: {_new}" +
                                  (f" (was {_old})" if _old and
                                   _old != _new else ""))
            ob = _onboarding_surface(me, is_owner)
            reply = ("Locked in — " + " · ".join(_parts) +
                     f". Onboarding {ob['progress']} known" +
                     (f"; next: {ob['next_question']}" if
                      ob["next_field"] else "; complete."))
            tool = "identity.learn-multi"
        elif (ident := _learn_identity(me, msg)) is not None:
            field, old, new = ident; m = None
            if field.endswith("-invalid"):
                reply, tool = (f"'{new}' isn't a {field[:-8]} I can "
                               "store — unchanged."), "identity.refused"
            elif field == "timezone-invalid":
                reply, tool = (f"'{new}' isn't a timezone I know — try e.g. "
                               "'my timezone is Africa/Lagos'."), "identity.refused"
            elif old and old != new:
                reply, tool = (f"Updated: your {field} is now {new} "
                               f"(was {old} — kept in history, no longer current)."), "identity.supersede"
            else:
                reply, tool = f"Locked in: your {field} is {new}.", "identity.learn"
            if not field.endswith("-invalid") and \
                    field != "timezone-invalid":
                _add_receipt(me, "identity.learn", f"{field} is {new}")
        elif (m := re.match(r"(?:why|how) do you know (.+?)\??$|"
                            r"since when (?:do you know )?(.+?)\??$|"
                            r"where did you learn (.+?)\??$", low)):
            q = next(g for g in m.groups() if g).strip(" .?")
            q = re.sub(r"^(?:that|about)\s+", "", q); m = None
            surf = _memory_surface(me); hits = []
            field_q = re.sub(r"^my\s+", "", q)
            for r in surf["identity"]:
                if field_q == r["field"] or q in str(r["value"]).lower():
                    hits.append(f"your {r['field']} is {r['value']} — you "
                                f"taught me" + (f" on {r['since']}" if r["since"] else ""))
            for r in surf["facts"]:
                if q and q in r["text"].lower():
                    hits.append(f"'{r['text']}' — you taught me" +
                                (f" on {r['since']}" if r["since"]
                                 else " before provenance stamps"))
            for x in surf["history"]:
                if q in str(x.get("was","")).lower() or field_q == x.get("field"):
                    hits.append(f"{x.get('field')} changed {x.get('was')} → "
                                f"{x.get('now')} on {x.get('t','')} — "
                                f"{x.get('was')} is no longer current")
            reply = ("Because " + "; ".join(hits) + "." if hits else
                     "I don't have that stored, so I don't know it — teach me "
                     "and I'll remember with provenance.")
            tool = "memory.why"
        elif re.search(r"who am i|what changed", low):
            ident_now = me.get("identity") or {}; hist = me.get("fact_history") or []
            reply = ("You, as I know you:\n" + ("\n".join(
                f"• {k}: {_safe_text(str(v))}" for k, v in
                sorted(ident_now.items())
                if k in ("name", "city", "timezone", "language",
                         "pronouns", "currency"))
                or "• nothing learned yet — tell me your name, city, timezone"))
            if hist:
                reply += "\nChanged:\n" + "\n".join(
                    f"• {x['field']}: {x['was']} → {x['now']} ({x['t']})" for x in hist[-5:])
            tool = "identity.recall"; m = None
        elif (m := re.match(r"(?:please\s+)?remember(?:\s+that)?\s+(.+)", low)) or \
                re.match(r"i (?:like|love|hate|work on|am building)\s+.+", low):
            fact = (re.match(r"(?i)(?:please\s+)?remember(?:\s+that)?\s+(.+)", msg).group(1)
                    if m else msg).strip().rstrip(".")
            if _BIRTH_RE.search(fact):
                reply = ("That reads as a birth ask inside a remember — "
                         "I stored nothing and born nothing. Say it "
                         "plainly: 'birth a tool that flags stale repos'.")
                tool = "tool.birth.refused-compound"; m = None
            elif True:
                known = next((r for r in map(_fact_row, _fact_list(me))
                              if r["text"].lower() == fact.lower()), None)
                if known:
                    reply = (f"I already remember that" +
                             (f" (since {known['since']})" if known["since"] else "") +
                             f": {known['text']}")
                else:
                    me["facts"] = (_fact_list(me) + [{"text": fact, "t": _stamp(),
                                    "source": "taught"}])[-100:]
                    _add_receipt(me, "memory.write", fact)
                    reply = f"Locked in. I now remember: {fact}"
                tool = "memory.write"
        elif re.search(r"what do you (remember|know) about me|show (?:me )?"
                       r"(?:your )?memory|recall|my facts", low):
            reply, tool = ("Here's what I know about you:\n"+facts_text()+
                           "\nAsk 'why do you know …?' or 'forget …'."), "memory.recall"
        elif (m := re.match(r"forget\s+(.+?)\.?$", low)):
            target = re.sub(r"\s+please$", "", m.group(1).strip())
            target = re.sub(r"^(?:my\s+)?(?:born\s+)?tool\s+", "",
                            target)
            _forget_sub_only = target in ("subscription",
                                          "my subscription",
                                          "subscriptions")
            target = re.sub(r"^subscription\s+", "", target)
            _forget_norm = re.sub(r"^my\s+", "", target)
            _forget_norm = re.sub(r"\s+today$", "", _forget_norm)
            m = None; removed = []; _residue = []
            _wb = lambda needle, hay: bool(
                needle.lower() in hay.lower() if len(needle) >= 6
                else re.search(r"(?<![A-Za-z0-9])" + re.escape(needle) +
                               r"(?![A-Za-z0-9])", hay, re.I)
                ) if needle else False
            def _purge_rows(needle):
                for k in ("research", "money", "health",
                          "coding", "design"):
                    rows = _rows(me, k)
                    keep_rows = [r for r in rows if not _wb(
                        needle, str(r.get("text", "")) + " " +
                        str(r.get("label", "")) + " " +
                        str(r.get("query", "")) + " " +
                        str(r.get("task", "")) + " " +
                        str(r.get("brief", "")) + " " +
                        str(r.get("amount", "")))]
                    if len(keep_rows) < len(rows):
                        removed.append(k); me[k] = keep_rows
                for k in ("notes", "journal", "tasks", "reminders",
                          "rules"):
                    rows = _rows(me, k)
                    keep_rows = [r for r in rows
                                 if not _wb(needle, str(r.get("text", "")))]
                    if len(keep_rows) < len(rows):
                        removed.append(k); me[k] = keep_rows
                recs = _rows(me, "receipts")
                keep_recs = [r for r in recs if not _wb(
                    needle, str(r.get("detail", "")) + " " +
                    str((r.get("undo") or {}).get("text", "")
                        if isinstance(r.get("undo"), dict) else ""))]
                if len(keep_recs) < len(recs):
                    removed.append("receipts")
                    _authorize_prune(me, [r.get("seq") for r in recs
                                          if r not in keep_recs])
                    me["receipts"] = keep_recs
            def _purge_chat(needle):
                if not needle: return
                me["chat"] = [c for c in me.get("chat", [])
                              if needle.lower() not in
                              (str(c.get("you",""))+" "+str(c.get("devon",""))).lower()]
            if _forget_sub_only:
                _before = len(_rows(me, "money"))
                me["money"] = [r for r in _rows(me, "money")
                               if r.get("kind") != "subscription"]
                if len(me["money"]) < _before:
                    removed.append("subscriptions")
                _purge_chat("subscription"); me["chat_ops"] = []
            elif _forget_norm in ("dependency", "research dependency",
                            "dependencies", "task dependency",
                            "blocked", "task blocked"):
                _n = 0
                if _forget_norm not in ("task dependency",
                                        "blocked", "task blocked"):
                    for r in _rows(me, "research"):
                        if r.get("depends_on"):
                            r["depends_on"] = ""; _n += 1
                    if _n: removed.append("research dependency")
                _n = 0
                if _forget_norm not in ("research dependency",):
                    for t in _rows(me, "tasks"):
                        if isinstance(t, dict) and \
                                t.get("depends_on"):
                            t["depends_on"] = ""; _n += 1
                    if _n: removed.append("task dependency")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if r.get("action") not in
                         ("research.dependency",
                          "research.dependency_clear",
                          "life.task_dependency",
                          "life.task_dependency_clear")]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("dependency"); me["chat_ops"] = []
            elif _forget_norm in ("capacity",):
                if me.get("capacity_minutes"):
                    me["capacity_minutes"] = 0
                    removed.append("capacity")
                me["chat_ops"] = []
            elif _forget_norm in ("actual", "task actual", "actuals"):
                _n = 0
                for t in _rows(me, "tasks"):
                    if isinstance(t, dict) and t.get(
                            "actual_minutes"):
                        t["actual_minutes"] = 0; _n += 1
                if _n: removed.append("task actual")
                me["chat_ops"] = []
            elif _forget_norm in ("caffeine", "blood sugar",
                                  "spo2", "oxygen",
                                  "oxygen saturation"):
                _mk = {"caffeine": "caffeine",
                       "blood sugar": "blood_sugar"}.get(
                           _forget_norm, "spo2")
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if r.get("kind") != _mk]
                if len(me["health"]) < _before:
                    removed.append(_forget_norm)
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if r.get("action")
                         != "health." + _mk]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat(_forget_norm)
                if _mk == "spo2":
                    _purge_chat("spo2"); _purge_chat("oxygen")
                me["chat_ops"] = []
            elif re.fullmatch(r"(?:my\s+)?spo2\s+(\d{1,3})",
                              target):
                _sv = int(re.fullmatch(
                    r"(?:my\s+)?spo2\s+(\d{1,3})", target).group(1))
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if not (r.get("kind") == "spo2"
                                        and r.get("value") == _sv)]
                if len(me["health"]) < _before:
                    removed.append("spo2")
                me["chat_ops"] = []
            elif _forget_norm in ("debts", "repayment",
                                  "repayments"):
                _kinds = (("debt", "debt_payment")
                          if _forget_norm == "debts"
                          else ("debt_payment",))
                _before = len(_rows(me, "money"))
                me["money"] = [r for r in _rows(me, "money")
                               if r.get("kind") not in _kinds
                               and not (_forget_norm == "debts"
                                        and r.get("kind")
                                        == "expense"
                                        and str(r.get("label", ""))
                                        .lower().startswith(
                                            "debt "))]
                if len(me["money"]) < _before:
                    removed.append(_forget_norm)
                _recs = _rows(me, "receipts")
                _acts = (("money.debt", "money.debt_payment")
                         if _forget_norm == "debts"
                         else ("money.debt_payment",))
                _keep = [r for r in _recs
                         if r.get("action") not in _acts]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("debt"); me["chat_ops"] = []
            elif re.fullmatch(r"(?:my\s+)?debt(?:\s+(.+))?",
                              target):
                _dlab = re.fullmatch(
                    r"(?:my\s+)?debt(?:\s+(.+))?", target).group(1)
                _before = len(_rows(me, "money"))
                me["money"] = [r for r in _rows(me, "money")
                               if not ((r.get("kind") in
                                        ("debt", "debt_payment")
                                        or (r.get("kind")
                                            == "expense"
                                            and str(r.get(
                                                "label", ""))
                                            .lower().startswith(
                                                "debt ")))
                                       and (not _dlab or r.get(
                                           "label", "").lower()
                                       in (_dlab, "debt " + _dlab)))]
                if len(me["money"]) < _before:
                    removed.append("debt")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") in ("money.debt",
                                        "money.debt_payment")
                    and (not _dlab or str(r.get("detail", ""))
                         .lower().startswith(_dlab + " ")))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("debt " + _dlab if _dlab else "debt")
                me["chat_ops"] = []
            elif re.fullmatch(
                    r"(?:task\s+)?deadlines?(?:\s+(.+))?",
                    _forget_norm):
                _dname = re.fullmatch(
                    r"(?:task\s+)?deadlines?(?:\s+(.+))?",
                    _forget_norm).group(1)
                _n = 0
                for t in _rows(me, "tasks"):
                    if isinstance(t, dict) and t.get("deadline_at") \
                            and (not _dname or str(
                                t.get("text", "")).lower()
                                == _dname):
                        t["deadline_at"] = 0
                        t["deadline_label"] = ""; _n += 1
                if _n: removed.append("task deadline")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "life.task_deadline"
                    and (not _dname or str(r.get("detail", ""))
                         .lower() == _dname))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("deadline"); me["chat_ops"] = []
            elif _forget_norm in ("respiratory", "breathing",
                                  "respiratory rate",
                                  "breathing rate"):
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if r.get("kind")
                                != "respiratory_rate"]
                if len(me["health"]) < _before:
                    removed.append("respiratory rate")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if r.get("action")
                         != "health.respiratory_rate"]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("respiratory")
                _purge_chat("breathing"); me["chat_ops"] = []
            elif re.fullmatch(
                    r"(?:my\s+)?respiratory(?:\s+rate)?\s+(\d{1,3})",
                    target):
                _rv = int(re.fullmatch(
                    r"(?:my\s+)?respiratory(?:\s+rate)?\s+(\d{1,3})",
                    target).group(1))
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if not (
                                    r.get("kind")
                                    == "respiratory_rate"
                                    and r.get("value") == _rv)]
                if len(me["health"]) < _before:
                    removed.append("respiratory rate")
                me["chat_ops"] = []
            elif _forget_norm in ("receivables", "lent",
                                  "collections"):
                _kinds = (("receivable", "receivable_payment")
                          if _forget_norm != "collections"
                          else ("receivable_payment",))
                _before = len(_rows(me, "money"))
                me["money"] = [r for r in _rows(me, "money")
                               if r.get("kind") not in _kinds
                               and not (r.get("kind")
                                        in ("expense", "income")
                                        and str(r.get("label", ""))
                                        .lower().startswith(
                                            ("collect ",)
                                            if _forget_norm
                                            == "collections" else
                                            ("lent ", "collect ")))]
                if len(me["money"]) < _before:
                    removed.append(_forget_norm)
                _recs = _rows(me, "receipts")
                _acts = (("money.receivable",
                          "money.receivable_payment")
                         if _forget_norm != "collections"
                         else ("money.receivable_payment",))
                _keep = [r for r in _recs
                         if r.get("action") not in _acts]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("lent"); _purge_chat("collect")
                me["chat_ops"] = []
            elif re.fullmatch(
                    r"(?:my\s+)?(receivable|lent|collect)"
                    r"(?:\s+(.+))?", target):
                _rm = re.fullmatch(
                    r"(?:my\s+)?(receivable|lent|collect)"
                    r"(?:\s+(.+))?", target)
                _verb, _rlab = _rm.group(1), _rm.group(2)
                _ramt = None
                if _rlab and re.search(r"\s+\d+$", _rlab):
                    _ramt = int(_rlab.rsplit(" ", 1)[1])
                    _rlab = _rlab.rsplit(" ", 1)[0]
                _labels = {str(r.get("label", "")).lower()
                           for r in _rows(me, "money")
                           if r.get("kind") in (
                               "receivable",
                               "receivable_payment")}
                _ambig = bool(_rlab and _rlab not in _labels
                              and sum(1 for x in _labels
                                      if x.startswith(
                                          _rlab + " ")) > 1)
                if _ambig:
                    me["chat_ops"] = []
                else:
                    _kinds9 = (("receivable_payment",)
                               if _verb == "collect" else
                               ("receivable",
                                "receivable_payment"))
                    _cash9 = (("income",) if _verb == "collect"
                              else ("expense", "income"))
                    _pref9 = (("collect ",) if _verb == "collect"
                              else ("lent ", "collect "))
                    _before = len(_rows(me, "money"))
                    me["money"] = [
                        r for r in _rows(me, "money")
                        if not (((r.get("kind") in _kinds9
                                  or (r.get("kind") in _cash9
                                      and str(r.get("label", ""))
                                      .lower().startswith(_pref9)))
                                 and (not _rlab or r.get(
                                     "label", "").lower() in (
                                         _rlab, "lent " + _rlab,
                                         "collect " + _rlab))
                                 and (_ramt is None
                                      or r.get("amount")
                                      == _ramt)))]
                    if len(me["money"]) < _before:
                        removed.append("receivable")
                    _acts9 = (("money.receivable_payment",)
                              if _verb == "collect" else
                              ("money.receivable",
                               "money.receivable_payment"))
                    _recs = _rows(me, "receipts")
                    _keep = [r for r in _recs if not (
                        r.get("action") in _acts9
                        and (not _rlab or str(
                            r.get("detail", "")).lower() in (
                                _rlab + " " + str(_ramt)
                                if _ramt is not None else
                                _rlab + " " + str(
                                    r.get("detail", "")
                                    .rsplit(" ", 1)[-1]))))]
                    if len(_keep) < len(_recs):
                        _authorize_prune(
                            me, [r.get("seq") for r in _recs
                                 if r not in _keep])
                        me["receipts"] = _keep
                        removed.append("receipts")
                    if _verb != "collect":
                        _purge_chat("lent " + _rlab
                                    if _rlab else "lent")
                    _purge_chat("collect " + _rlab
                                if _rlab else "collect")
                    me["chat_ops"] = []
            elif re.fullmatch(
                    r"(?:task\s+dependency|blocked|dependency)"
                    r"\s+(.+)", _forget_norm):
                _dname = re.fullmatch(
                    r"(?:task\s+dependency|blocked|dependency)"
                    r"\s+(.+)", _forget_norm).group(1)
                _n = 0
                for t in _rows(me, "tasks"):
                    if isinstance(t, dict) and \
                            t.get("depends_on") and str(
                                t.get("text", "")).lower() \
                            == _dname:
                        t["depends_on"] = ""; _n += 1
                if _n: removed.append("task dependency")
                for r in _rows(me, "research"):
                    if r.get("depends_on") and str(
                            r.get("query", "")).lower() == _dname:
                        r["depends_on"] = ""
                        if "research dependency" not in removed:
                            removed.append("research dependency")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") in (
                        "life.task_dependency",
                        "life.task_dependency_clear",
                        "research.dependency",
                        "research.dependency_clear")
                    and str(r.get("detail", "")).lower()
                    .startswith(_dname))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("depends on"); me["chat_ops"] = []
            elif (_forget_norm in ("expected", "expected income",
                                  "received") or re.fullmatch(
                    r"(?:expected income|expected|received)"
                    r"\s+(.+)", _forget_norm)) and not _forget_norm.startswith(
                    ("received cashback", "received refund", "received reimbursement", "received deposit", "received advance", "received grant", "received stipend", "received dividend")):
                _fm10 = re.fullmatch(
                    r"(?:expected income|expected|received)"
                    r"(?:\s+(.+))?", _forget_norm)
                _verb10 = ("received" if _forget_norm.startswith(
                    "received") else "expected")
                _lab10 = _fm10.group(1) if _fm10 else None
                _labels10 = {str(r.get("label", "")).lower()
                             for r in _rows(me, "money")
                             if r.get("kind")
                             == "expected_income"}
                _amb10 = bool(_lab10 and _lab10 not in _labels10
                              and sum(1 for x in _labels10
                                      if x.startswith(
                                          _lab10 + " ")) > 1)
                if _amb10:
                    me["chat_ops"] = []
                else:
                    _before = len(_rows(me, "money"))
                    if _verb10 == "received":
                        me["money"] = [
                            r for r in _rows(me, "money")
                            if not (r.get("kind") == "income"
                                    and str(r.get("label", ""))
                                    .lower().startswith(
                                        "received ")
                                    and (not _lab10 or r.get(
                                        "label", "").lower() in (
                                            _lab10,
                                            "received "
                                            + _lab10)))]
                    else:
                        me["money"] = [
                            r for r in _rows(me, "money")
                            if not (r.get("kind")
                                    == "expected_income"
                                    and (not _lab10 or r.get(
                                        "label", "").lower()
                                        == _lab10))]
                    if len(me["money"]) < _before:
                        removed.append("expected income"
                                       if _verb10 == "expected"
                                       else "received")
                    _acts10 = ("money.expected_received",
                               "money.expected_income")
                    _recs = _rows(me, "receipts")
                    _keep = [r for r in _recs if not (
                        r.get("action") in _acts10
                        and (not _lab10 or str(
                            r.get("detail", "")).lower()
                            .startswith(_lab10 + " ")))]
                    if len(_keep) < len(_recs):
                        _authorize_prune(
                            me, [r.get("seq") for r in _recs
                                 if r not in _keep])
                        me["receipts"] = _keep
                        removed.append("receipts")
                    _purge_chat("expected")
                    _purge_chat("received expected")
                    me["chat_ops"] = []
            elif _forget_norm in ("hrv",
                                  "heart rate variability") or \
                    re.fullmatch(r"(?:my\s+)?hrv\s+(\d{1,3})",
                                 target):
                _hm10 = re.fullmatch(
                    r"(?:my\s+)?hrv\s+(\d{1,3})", target)
                _hv10 = int(_hm10.group(1)) if _hm10 else None
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if not (r.get("kind") == "hrv"
                                        and (_hv10 is None
                                             or r.get("value")
                                             == _hv10))]
                if len(me["health"]) < _before:
                    removed.append("hrv")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "health.hrv"
                    and (_hv10 is None or str(
                        r.get("detail", "")).lower()
                        == f"hrv {_hv10}ms"))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("hrv"); me["chat_ops"] = []
            elif _forget_norm in ("sources", "min sources",
                                  "research sources") or \
                    re.fullmatch(
                        r"(?:min sources|sources)\s+(.+)",
                        _forget_norm):
                _sm10 = re.fullmatch(
                    r"(?:min sources|sources)(?:\s+(.+))?",
                    _forget_norm)
                _q10 = _sm10.group(1) if _sm10 else None
                _n10 = 0
                for r in _rows(me, "research"):
                    if r.get("min_sources") and (
                            not _q10 or str(
                                r.get("query", "")).lower()
                            == _q10):
                        r["min_sources"] = 0; _n10 += 1
                if _n10: removed.append("min sources")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "research.min_sources"
                    and (not _q10 or str(
                        r.get("detail", "")).lower()
                        .startswith(_q10 + " needs ")))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("sources"); me["chat_ops"] = []
            elif _forget_norm in ("task energy", "energy task") \
                    or re.fullmatch(
                        r"task energy\s+(.+)", _forget_norm):
                _em10 = re.fullmatch(
                    r"task energy(?:\s+(.+))?", _forget_norm)
                _t10 = _em10.group(1) if _em10 else None
                _n10 = 0
                for t in _rows(me, "tasks"):
                    if isinstance(t, dict) and t.get(
                            "energy_level") and (
                            not _t10 or str(
                                t.get("text", "")).lower()
                            == _t10):
                        t["energy_level"] = ""; _n10 += 1
                if _n10: removed.append("task energy")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "life.task_energy"
                    and (not _t10 or str(
                        r.get("detail", "")).lower()
                        == _t10))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("energy"); me["chat_ops"] = []
            elif _forget_norm in ("wishlist", "bought") or \
                    re.fullmatch(
                        r"(?:wishlist|bought)\s+(.+)",
                        _forget_norm):
                _fm11 = re.fullmatch(
                    r"(?:wishlist|bought)(?:\s+(.+))?",
                    _forget_norm)
                _lab11 = _fm11.group(1) if _fm11 else None
                _labels11 = {str(r.get("label", "")).lower()
                             for r in _rows(me, "money")
                             if r.get("kind") == "wishlist"}
                _amb11 = bool(_lab11 and _lab11 not in _labels11
                              and sum(1 for x in _labels11
                                      if x.startswith(
                                          _lab11 + " ")) > 1)
                if _amb11:
                    me["chat_ops"] = []
                else:
                    _before = len(_rows(me, "money"))
                    me["money"] = [
                        r for r in _rows(me, "money")
                        if not (r.get("kind") == "wishlist"
                                and (not _lab11 or r.get(
                                    "label", "").lower()
                                    == _lab11))]
                    if len(me["money"]) < _before:
                        removed.append("wishlist")
                    _recs = _rows(me, "receipts")
                    if _forget_norm.startswith("bought"):
                        _bought_keys = {
                            (re.sub(r"\s+\d+$", "",
                                    str(r.get("detail", ""))
                                    .lower()),
                             str(r.get("detail", ""))
                             .rsplit(" ", 1)[-1])
                            for r in _recs
                            if r.get("action")
                            == "money.wishlist_bought"
                            and (not _lab11 or re.sub(
                                r"\s+\d+$", "",
                                str(r.get("detail", ""))
                                .lower()) == _lab11)}
                        _before_e = len(me["money"])
                        me["money"] = [
                            r for r in me["money"]
                            if not (r.get("kind") == "expense"
                                    and (str(r.get(
                                        "label", "")).lower(),
                                        str(r.get("amount")))
                                    in _bought_keys)]
                        if len(me["money"]) < _before_e:
                            removed.append("bought expense")
                    _keep = [r for r in _recs if not (
                        r.get("action") in (
                            "money.wishlist",
                            "money.wishlist_drop",
                            "money.wishlist_bought")
                        and (not _lab11 or re.sub(
                            r"\s+\d+$", "",
                            str(r.get("detail", "")).lower())
                            == _lab11))]
                    if len(_keep) < len(_recs):
                        _authorize_prune(
                            me, [r.get("seq") for r in _recs
                                 if r not in _keep])
                        me["receipts"] = _keep
                        removed.append("receipts")
                    _purge_chat("wishlist"); me["chat_ops"] = []
            elif _forget_norm in ("tag", "research tag", "tags") \
                    or re.fullmatch(
                        r"(?:research tag|tag)\s+(.+)",
                        _forget_norm):
                _tm11 = re.fullmatch(
                    r"(?:research tag|tag)(?:\s+(.+))?",
                    _forget_norm)
                _q11 = _tm11.group(1) if _tm11 else None
                _n11 = 0; _affected11 = set()
                for r in _rows(me, "research"):
                    if r.get("tags") and (
                            not _q11 or str(
                                r.get("query", "")).lower()
                            == _q11 or _q11 in (
                                r.get("tags") or [])):
                        _affected11.add(str(
                            r.get("query", "")).lower())
                        if _q11 and _q11 in (r.get("tags")
                                              or []) and str(
                                r.get("query", "")).lower() \
                                != _q11:
                            r["tags"] = [t for t in r["tags"]
                                         if t != _q11]
                        else:
                            r["tags"] = []
                        _n11 += 1
                if _n11: removed.append("research tag")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "research.tag"
                    and (not _q11 or re.sub(
                        r"\s+(?:tag|untag) \S+$", "",
                        str(r.get("detail", "")).lower())
                        in _affected11))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("tag"); me["chat_ops"] = []
            elif _forget_norm in ("vo2", "vo2 max", "vo2max") or \
                    re.fullmatch(r"(?:my\s+)?vo2\s?max\s+(\d{1,3})",
                                 target):
                _vm11 = re.fullmatch(
                    r"(?:my\s+)?vo2\s?max\s+(\d{1,3})", target)
                _vv11 = int(_vm11.group(1)) if _vm11 else None
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if not (r.get("kind") == "vo2_max"
                                        and (_vv11 is None
                                             or r.get("value")
                                             == _vv11))]
                if len(me["health"]) < _before:
                    removed.append("vo2 max")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "health.vo2_max"
                    and (_vv11 is None or str(
                        r.get("detail", "")).lower()
                        == f"vo2 max {_vv11}"))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("vo2"); me["chat_ops"] = []
            elif _forget_norm in ("task location", "location") \
                    or re.fullmatch(
                        r"task location\s+(.+)", _forget_norm):
                _lm11 = re.fullmatch(
                    r"task location(?:\s+(.+))?", _forget_norm)
                _t11 = _lm11.group(1) if _lm11 else None
                _n11 = 0
                for t in _rows(me, "tasks"):
                    if isinstance(t, dict) and t.get(
                            "location") and (
                            not _t11 or str(
                                t.get("text", "")).lower()
                            == _t11):
                        t["location"] = ""; _n11 += 1
                if _n11: removed.append("task location")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "life.task_location"
                    and (not _t11 or str(
                        r.get("detail", "")).lower()
                        == _t11))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("location"); me["chat_ops"] = []
            elif _forget_norm in ("installment",
                                  "paid installment") or \
                    re.fullmatch(
                        r"(?:paid )?installment\s+(.+)",
                        _forget_norm):
                _fm12 = re.fullmatch(
                    r"(paid )?installment(?:\s+(.+))?",
                    _forget_norm)
                _lab12 = _fm12.group(2) if _fm12 else None
                _paid12 = bool(_fm12 and _fm12.group(1))
                _labels12 = {str(r.get("label", "")).lower()
                             for r in _rows(me, "money")
                             if r.get("kind") == "installment"}
                _amb12 = bool(_lab12 and _lab12 not in _labels12
                              and sum(1 for x in _labels12
                                      if x.startswith(
                                          _lab12 + " ")) > 1)
                if _amb12:
                    me["chat_ops"] = []
                else:
                    _before = len(_rows(me, "money"))
                    me["money"] = [
                        r for r in _rows(me, "money")
                        if not (r.get("kind") == "installment"
                                and (not _lab12 or r.get(
                                    "label", "").lower()
                                    == _lab12))]
                    if len(me["money"]) < _before:
                        removed.append("installment")
                    _recs = _rows(me, "receipts")
                    _exp_ids12 = {
                        (r.get("undo") or {}).get("expense_id")
                        for r in _recs
                        if r.get("action")
                        == "money.installment_paid"
                        and (not _lab12 or re.sub(
                            r"\s+\d+$", "",
                            str(r.get("detail", "")).lower())
                            == _lab12)}
                    _before_e = len(me["money"])
                    me["money"] = [
                        r for r in me["money"]
                        if not (r.get("kind") == "expense"
                                and r.get("id") in _exp_ids12)]
                    if len(me["money"]) < _before_e:
                        removed.append(
                            "installment payment expense")
                    _keep = [r for r in _recs if not (
                        r.get("action") in (
                            "money.installment",
                            "money.installment_drop",
                            "money.installment_paid")
                        and (not _lab12 or re.sub(
                            r"\s+\d+(?: \d+mo)?$", "",
                            str(r.get("detail", ""))
                            .lower()) == _lab12))]
                    if len(_keep) < len(_recs):
                        _authorize_prune(
                            me, [r.get("seq") for r in _recs
                                 if r not in _keep])
                        me["receipts"] = _keep
                        removed.append("receipts")
                    _purge_chat("installment")
                    me["chat_ops"] = []
            elif _forget_norm in ("format", "research format") \
                    or re.fullmatch(
                        r"(?:research format|format)\s+(.+)",
                        _forget_norm):
                _tm12 = re.fullmatch(
                    r"(?:research format|format)(?:\s+(.+))?",
                    _forget_norm)
                _q12 = _tm12.group(1) if _tm12 else None
                _n12 = 0; _affected12 = set()
                for r in _rows(me, "research"):
                    if r.get("format") and (
                            not _q12 or str(
                                r.get("query", "")).lower()
                            == _q12 or _q12 == r.get("format")):
                        _affected12.add(str(
                            r.get("query", "")).lower())
                        r["format"] = ""; _n12 += 1
                if _n12: removed.append("research format")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "research.format"
                    and (not _q12 or re.sub(
                        r"\s+format \S+$", "",
                        str(r.get("detail", "")).lower())
                        in _affected12))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("format"); me["chat_ops"] = []
            elif _forget_norm in ("body fat", "bodyfat") or \
                    re.fullmatch(
                        r"(?:my\s+)?body\s?fat\s+"
                        r"(\d{1,2}(?:\.\d)?)%?", target):
                _bm12 = re.fullmatch(
                    r"(?:my\s+)?body\s?fat\s+"
                    r"(\d{1,2}(?:\.\d)?)%?", target)
                _bv12 = float(_bm12.group(1)) if _bm12 else None
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if not (r.get("kind") == "body_fat"
                                        and (_bv12 is None
                                             or r.get("value")
                                             == _bv12))]
                if len(me["health"]) < _before:
                    removed.append("body fat")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "health.body_fat"
                    and (_bv12 is None or str(
                        r.get("detail", "")).lower()
                        == f"body fat {_bv12:g}%"))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("body fat"); me["chat_ops"] = []
            elif _forget_norm in ("task waiting", "waiting") \
                    or re.fullmatch(
                        r"(?:task waiting|waiting)\s+(.+)",
                        _forget_norm):
                _wm12 = re.fullmatch(
                    r"(?:task waiting|waiting)(?:\s+(.+))?",
                    _forget_norm)
                _t12 = _wm12.group(1) if _wm12 else None
                _n12 = 0; _affected_w = set()
                for t in _rows(me, "tasks"):
                    if isinstance(t, dict) and (
                            not _t12 or str(
                                t.get("text", "")).lower()
                            == _t12 or str(
                                t.get("waiting_on", ""))
                            .lower() == _t12):
                        _affected_w.add(str(
                            t.get("text", "")).lower())
                        if t.get("waiting_on"):
                            t["waiting_on"] = ""; _n12 += 1
                if _n12: removed.append("task waiting")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "life.task_waiting"
                    and (not _t12 or str(
                        r.get("detail", "")).lower()
                        in _affected_w))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("waiting"); me["chat_ops"] = []
            elif _forget_norm in ("refund","received refund") or re.fullmatch(r"(?:received )?refund\s+(.+)",_forget_norm):
                _fm13=re.fullmatch(r"(received )?refund(?:\s+(.+))?",_forget_norm); _lab13=_fm13.group(2) if _fm13 else None; _amt13=None
                if _lab13:
                    _am13=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab13)
                    if _am13 and (any(r.get("kind")=="refund" and r.get("label","").lower()==_am13.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.refund","money.refund_drop","money.refund_received") and str(r.get("detail","")).lower()==_lab13 for r in _rows(me,"receipts"))):
                        _lab13=_am13.group(1); _amt13=int(_am13.group(2).replace(",",""))
                _labels13={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="refund"}
                _amb13=bool(_lab13 and _lab13 not in _labels13 and sum(1 for x in _labels13 if x.startswith(_lab13+" "))>1)
                if _amb13:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="refund" and (not _lab13 or r.get("label","").lower()==_lab13) and (_amt13 is None or r.get("amount")==_amt13))]
                    if len(me["money"])<_before: removed.append("refund")
                    _recs=_rows(me,"receipts")
                    _surv13=any(r.get("kind")=="refund" and r.get("label","").lower()==_lab13 for r in me["money"]) if _lab13 else False
                    _inc_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.refund_received" and (not _lab13 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab13 and (_amt13 is None or (r.get("undo") or {}).get("row_amount")==_amt13 or ((r.get("undo") or {}).get("row_amount") is None and not _surv13))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc_ids)]
                    if len(me["money"])<_before_i: removed.append("refund income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.refund","money.refund_drop","money.refund_received") and (not _lab13 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab13 and (_amt13 is None or (r.get("undo") or {}).get("row_amount")==_amt13 or (r.get("action")!="money.refund_received" and str(r.get("detail","")).lower()==f"{_lab13} {_amt13}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv13)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("refund")
                    me["chat_ops"]=[]
            elif _forget_norm in ("audience","research audience") or re.fullmatch(r"(?:research audience|audience)\s+(.+)",_forget_norm):
                _tm13=re.fullmatch(r"(?:research audience|audience)(?:\s+(.+))?",_forget_norm); _q13=_tm13.group(1) if _tm13 else None; _n13=0; _aff13=set()
                _name13=any(str(r.get("query","")).lower()==_q13 for r in _rows(me,"research")) if _q13 else False
                for r in _rows(me,"research"):
                    if r.get("audience") and (not _q13 or str(r.get("query","")).lower()==_q13 or (not _name13 and _q13==r.get("audience"))):
                        _aff13.add(str(r.get("query","")).lower()); r["audience"]=""; _n13+=1
                if _n13: removed.append("research audience")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.audience" and (not _q13 or str((r.get("undo") or {}).get("query","")).lower()==_q13 or str((r.get("undo") or {}).get("query","")).lower() in _aff13 or (not _name13 and str(r.get("detail","")).lower().endswith(" audience "+str(_q13)))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("audience"); me["chat_ops"]=[]
            elif _forget_norm in ("muscle","muscle mass") or re.fullmatch(r"(?:my\s+)?muscle(?: mass)?\s+(\d{1,3}(?:\.\d)?)(?:kg)?",target):
                _bm13=re.fullmatch(r"(?:my\s+)?muscle(?: mass)?\s+(\d{1,3}(?:\.\d)?)(?:kg)?",target); _bv13=float(_bm13.group(1)) if _bm13 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="muscle_mass" and (_bv13 is None or r.get("value")==_bv13))]
                if len(me["health"])<_before: removed.append("muscle mass")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.muscle_mass" and (_bv13 is None or str(r.get("detail","")).lower()==f"muscle mass {_bv13:g}kg"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("muscle"); me["chat_ops"]=[]
            elif _forget_norm in ("task size","size") or re.fullmatch(r"(?:task size|size)\s+(.+)",_forget_norm):
                _wm13=re.fullmatch(r"(?:task size|size)(?:\s+(.+))?",_forget_norm); _t13=_wm13.group(1) if _wm13 else None; _n13=0; _aff13=set()
                _name13=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t13 for t in _rows(me,"tasks")) if _t13 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t13 or str(t.get("text","")).lower()==_t13 or (not _name13 and str(t.get("size","")).lower()==_t13)):
                        _aff13.add(str(t.get("text","")).lower())
                        if t.get("size"): t["size"]=""; _n13+=1
                if _n13: removed.append("task size")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_size" and (not _t13 or str(r.get("detail","")).lower() in _aff13))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("size"); me["chat_ops"]=[]
            elif _forget_norm in ("cashback","received cashback") or re.fullmatch(r"(?:received )?cashback\s+(.+)",_forget_norm):
                _fm14=re.fullmatch(r"(received )?cashback(?:\s+(.+))?",_forget_norm); _lab14=_fm14.group(2) if _fm14 else None; _amt14=None
                if _lab14:
                    _am14=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab14)
                    if _am14 and (any(r.get("kind")=="cashback" and r.get("label","").lower()==_am14.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.cashback","money.cashback_drop","money.cashback_received") and str(r.get("detail","")).lower()==_lab14 for r in _rows(me,"receipts"))):
                        _lab14=_am14.group(1); _amt14=int(_am14.group(2).replace(",",""))
                _labels14={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="cashback"}
                _amb14=bool(_lab14 and _lab14 not in _labels14 and sum(1 for x in _labels14 if x.startswith(_lab14+" "))>1)
                if _amb14:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="cashback" and (not _lab14 or r.get("label","").lower()==_lab14) and (_amt14 is None or r.get("amount")==_amt14))]
                    if len(me["money"])<_before: removed.append("cashback")
                    _recs=_rows(me,"receipts")
                    _surv14=any(r.get("kind")=="cashback" and r.get("label","").lower()==_lab14 for r in me["money"]) if _lab14 else False
                    _inc14_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.cashback_received" and (not _lab14 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab14 and (_amt14 is None or (r.get("undo") or {}).get("row_amount")==_amt14 or ((r.get("undo") or {}).get("row_amount") is None and not _surv14))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc14_ids)]
                    if len(me["money"])<_before_i: removed.append("cashback income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.cashback","money.cashback_drop","money.cashback_received") and (not _lab14 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab14 and (_amt14 is None or (r.get("undo") or {}).get("row_amount")==_amt14 or (r.get("action")!="money.cashback_received" and str(r.get("detail","")).lower()==f"{_lab14} {_amt14}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv14)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("cashback")
                    me["chat_ops"]=[]
            elif _forget_norm in ("language","research language") or re.fullmatch(r"(?:research language|language)\s+(.+)",_forget_norm):
                _tm14=re.fullmatch(r"(?:research language|language)(?:\s+(.+))?",_forget_norm); _q14=_tm14.group(1) if _tm14 else None; _n14=0; _aff14=set()
                _name14=any(str(r.get("query","")).lower()==_q14 for r in _rows(me,"research")) if _q14 else False
                for r in _rows(me,"research"):
                    if r.get("language") and (not _q14 or str(r.get("query","")).lower()==_q14 or (not _name14 and _q14==r.get("language"))):
                        _aff14.add(str(r.get("query","")).lower()); r["language"]=""; _n14+=1
                if _n14: removed.append("research language")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.language" and (not _q14 or str((r.get("undo") or {}).get("query","")).lower()==_q14 or str((r.get("undo") or {}).get("query","")).lower() in _aff14 or (not _name14 and str(r.get("detail","")).lower().endswith(" language "+str(_q14)))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("language"); me["chat_ops"]=[]
            elif _forget_norm in ("waist","waist") or re.fullmatch(r"(?:my\s+)?waist(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target):
                _bm14=re.fullmatch(r"(?:my\s+)?waist(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target); _bv14=float(_bm14.group(1)) if _bm14 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="waist" and (_bv14 is None or r.get("value")==_bv14))]
                if len(me["health"])<_before: removed.append("waist")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.waist" and (_bv14 is None or str(r.get("detail","")).lower()==f"waist {_bv14:g}cm"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("waist"); me["chat_ops"]=[]
            elif _forget_norm in ("task impact","impact") or re.fullmatch(r"(?:task impact|impact)\s+(.+)",_forget_norm):
                _wm14=re.fullmatch(r"(?:task impact|impact)(?:\s+(.+))?",_forget_norm); _t14=_wm14.group(1) if _wm14 else None; _n14=0; _aff14=set()
                _name14=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t14 for t in _rows(me,"tasks")) if _t14 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t14 or str(t.get("text","")).lower()==_t14 or (not _name14 and str(t.get("impact","")).lower()==_t14)):
                        _aff14.add(str(t.get("text","")).lower())
                        if t.get("impact"): t["impact"]=""; _n14+=1
                if _n14: removed.append("task impact")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_impact" and (not _t14 or str(r.get("detail","")).lower() in _aff14))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("impact"); me["chat_ops"]=[]
            elif _forget_norm in ("reimbursement","received reimbursement") or re.fullmatch(r"(?:received )?reimbursement\s+(.+)",_forget_norm):
                _fm15=re.fullmatch(r"(received )?reimbursement(?:\s+(.+))?",_forget_norm); _lab15=_fm15.group(2) if _fm15 else None; _amt15=None
                if _lab15:
                    _am15=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab15)
                    if _am15 and (any(r.get("kind")=="reimbursement" and r.get("label","").lower()==_am15.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.reimbursement","money.reimbursement_drop","money.reimbursement_received") and str(r.get("detail","")).lower()==_lab15 for r in _rows(me,"receipts"))):
                        _lab15=_am15.group(1); _amt15=int(_am15.group(2).replace(",",""))
                _labels15={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="reimbursement"}
                _amb14=bool(_lab15 and _lab15 not in _labels15 and sum(1 for x in _labels15 if x.startswith(_lab15+" "))>1)
                if _amb14:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="reimbursement" and (not _lab15 or r.get("label","").lower()==_lab15) and (_amt15 is None or r.get("amount")==_amt15))]
                    if len(me["money"])<_before: removed.append("reimbursement")
                    _recs=_rows(me,"receipts")
                    _surv15=any(r.get("kind")=="reimbursement" and r.get("label","").lower()==_lab15 for r in me["money"]) if _lab15 else False
                    _inc15_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.reimbursement_received" and (not _lab15 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab15 and (_amt15 is None or (r.get("undo") or {}).get("row_amount")==_amt15 or ((r.get("undo") or {}).get("row_amount") is None and not _surv15))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc15_ids)]
                    if len(me["money"])<_before_i: removed.append("reimbursement income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.reimbursement","money.reimbursement_drop","money.reimbursement_received") and (not _lab15 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab15 and (_amt15 is None or (r.get("undo") or {}).get("row_amount")==_amt15 or (r.get("action")!="money.reimbursement_received" and str(r.get("detail","")).lower()==f"{_lab15} {_amt15}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv15)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("reimbursement")
                    me["chat_ops"]=[]
            elif _forget_norm in ("depth","research depth") or re.fullmatch(r"(?:research depth|depth)\s+(.+)",_forget_norm):
                _tm14=re.fullmatch(r"(?:research depth|depth)(?:\s+(.+))?",_forget_norm); _q15=_tm14.group(1) if _tm14 else None; _n15=0; _aff15=set()
                _name15=any(str(r.get("query","")).lower()==_q15 for r in _rows(me,"research")) if _q15 else False
                for r in _rows(me,"research"):
                    if r.get("depth") and (not _q15 or str(r.get("query","")).lower()==_q15 or (not _name15 and _q15==r.get("depth"))):
                        _aff15.add(str(r.get("query","")).lower()); r["depth"]=""; _n15+=1
                if _n15: removed.append("research depth")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.depth" and (not _q15 or str((r.get("undo") or {}).get("query","")).lower()==_q15 or str((r.get("undo") or {}).get("query","")).lower() in _aff15 or (not _name15 and str(r.get("detail","")).lower().endswith(" depth "+str(_q15)))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("depth"); me["chat_ops"]=[]
            elif _forget_norm in ("hip","hip") or re.fullmatch(r"(?:my\s+)?hip(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target):
                _bm15=re.fullmatch(r"(?:my\s+)?hip(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target); _bv15=float(_bm15.group(1)) if _bm15 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="hip" and (_bv15 is None or r.get("value")==_bv15))]
                if len(me["health"])<_before: removed.append("hip")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.hip" and (_bv15 is None or str(r.get("detail","")).lower()==f"hip {_bv15:g}cm"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("hip"); me["chat_ops"]=[]
            elif _forget_norm in ("task difficulty","difficulty") or re.fullmatch(r"(?:task difficulty|difficulty)\s+(.+)",_forget_norm):
                _wm15=re.fullmatch(r"(?:task difficulty|difficulty)(?:\s+(.+))?",_forget_norm); _t15=_wm15.group(1) if _wm15 else None; _n15=0; _aff15=set()
                _name15=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t15 for t in _rows(me,"tasks")) if _t15 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t15 or str(t.get("text","")).lower()==_t15 or (not _name15 and str(t.get("difficulty","")).lower()==_t15)):
                        _aff15.add(str(t.get("text","")).lower())
                        if t.get("difficulty"): t["difficulty"]=""; _n15+=1
                if _n15: removed.append("task difficulty")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_difficulty" and (not _t15 or str(r.get("detail","")).lower() in _aff15))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("difficulty"); me["chat_ops"]=[]
            elif _forget_norm in ("deposit","received deposit") or re.fullmatch(r"(?:received )?deposit\s+(.+)",_forget_norm):
                _fm16=re.fullmatch(r"(received )?deposit(?:\s+(.+))?",_forget_norm); _lab16=_fm16.group(2) if _fm16 else None; _amt16=None
                if _lab16:
                    _am16=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab16)
                    if _am16 and (any(r.get("kind")=="deposit" and r.get("label","").lower()==_am16.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.deposit","money.deposit_drop","money.deposit_received") and str(r.get("detail","")).lower()==_lab16 for r in _rows(me,"receipts"))):
                        _lab16=_am16.group(1); _amt16=int(_am16.group(2).replace(",",""))
                _labels16={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="deposit"}
                _amb14=bool(_lab16 and _lab16 not in _labels16 and sum(1 for x in _labels16 if x.startswith(_lab16+" "))>1)
                if _amb14:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="deposit" and (not _lab16 or r.get("label","").lower()==_lab16) and (_amt16 is None or r.get("amount")==_amt16))]
                    if len(me["money"])<_before: removed.append("deposit")
                    _recs=_rows(me,"receipts")
                    _surv16=any(r.get("kind")=="deposit" and r.get("label","").lower()==_lab16 for r in me["money"]) if _lab16 else False
                    _inc16_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.deposit_received" and (not _lab16 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab16 and (_amt16 is None or (r.get("undo") or {}).get("row_amount")==_amt16 or ((r.get("undo") or {}).get("row_amount") is None and not _surv16))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc16_ids)]
                    if len(me["money"])<_before_i: removed.append("deposit income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.deposit","money.deposit_drop","money.deposit_received") and (not _lab16 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab16 and (_amt16 is None or (r.get("undo") or {}).get("row_amount")==_amt16 or (r.get("action")!="money.deposit_received" and str(r.get("detail","")).lower()==f"{_lab16} {_amt16}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv16)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("deposit")
                    me["chat_ops"]=[]
            elif _forget_norm in ("tone","research tone") or re.fullmatch(r"(?:research tone|tone)\s+(.+)",_forget_norm):
                _tm14=re.fullmatch(r"(?:research tone|tone)(?:\s+(.+))?",_forget_norm); _q16=_tm14.group(1) if _tm14 else None; _n16=0; _aff16=set()
                _name16=any(str(r.get("query","")).lower()==_q16 for r in _rows(me,"research")) if _q16 else False
                for r in _rows(me,"research"):
                    if r.get("tone") and (not _q16 or str(r.get("query","")).lower()==_q16 or (not _name16 and _q16==r.get("tone"))):
                        _aff16.add(str(r.get("query","")).lower()); r["tone"]=""; _n16+=1
                if _n16: removed.append("research tone")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.tone" and (not _q16 or str((r.get("undo") or {}).get("query","")).lower()==_q16 or str((r.get("undo") or {}).get("query","")).lower() in _aff16 or (not _name16 and str(r.get("detail","")).lower().endswith(" tone "+str(_q16)))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("tone"); me["chat_ops"]=[]
            elif _forget_norm in ("chest","chest") or re.fullmatch(r"(?:my\s+)?chest(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target):
                _bm16=re.fullmatch(r"(?:my\s+)?chest(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target); _bv16=float(_bm16.group(1)) if _bm16 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="chest" and (_bv16 is None or r.get("value")==_bv16))]
                if len(me["health"])<_before: removed.append("chest")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.chest" and (_bv16 is None or str(r.get("detail","")).lower()==f"chest {_bv16:g}cm"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("chest"); me["chat_ops"]=[]
            elif _forget_norm in ("task context","context") or re.fullmatch(r"(?:task context|context)\s+(.+)",_forget_norm):
                _wm16=re.fullmatch(r"(?:task context|context)(?:\s+(.+))?",_forget_norm); _t16=_wm16.group(1) if _wm16 else None; _n16=0; _aff16=set()
                _name16=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t16 for t in _rows(me,"tasks")) if _t16 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t16 or str(t.get("text","")).lower()==_t16 or (not _name16 and str(t.get("context","")).lower()==_t16)):
                        _aff16.add(str(t.get("text","")).lower())
                        if t.get("context"): t["context"]=""; _n16+=1
                if _n16: removed.append("task context")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_context" and (not _t16 or str(r.get("detail","")).lower() in _aff16))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("context"); me["chat_ops"]=[]
            elif _forget_norm in ("advance","received advance") or re.fullmatch(r"(?:received )?advance\s+(.+)",_forget_norm):
                _fm17=re.fullmatch(r"(received )?advance(?:\s+(.+))?",_forget_norm); _lab17=_fm17.group(2) if _fm17 else None; _amt17=None
                if _lab17:
                    _am17=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab17)
                    if _am17 and (any(r.get("kind")=="advance" and r.get("label","").lower()==_am17.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.advance","money.advance_drop","money.advance_received") and str(r.get("detail","")).lower()==_lab17 for r in _rows(me,"receipts"))):
                        _lab17=_am17.group(1); _amt17=int(_am17.group(2).replace(",",""))
                _labels17={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="advance"}
                _amb17=bool(_lab17 and _lab17 not in _labels17 and sum(1 for x in _labels17 if x.startswith(_lab17+" "))>1)
                if _amb17:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="advance" and (not _lab17 or r.get("label","").lower()==_lab17) and (_amt17 is None or r.get("amount")==_amt17))]
                    if len(me["money"])<_before: removed.append("advance")
                    _recs=_rows(me,"receipts")
                    _surv17=any(r.get("kind")=="advance" and r.get("label","").lower()==_lab17 for r in me["money"]) if _lab17 else False
                    _inc17_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.advance_received" and (not _lab17 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab17 and (_amt17 is None or (r.get("undo") or {}).get("row_amount")==_amt17 or ((r.get("undo") or {}).get("row_amount") is None and not _surv17))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc17_ids)]
                    if len(me["money"])<_before_i: removed.append("advance income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.advance","money.advance_drop","money.advance_received") and (not _lab17 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab17 and (_amt17 is None or (r.get("undo") or {}).get("row_amount")==_amt17 or (r.get("action")!="money.advance_received" and str(r.get("detail","")).lower()==f"{_lab17} {_amt17}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv17)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("advance")
                    me["chat_ops"]=[]
            elif _forget_norm in ("scope","research scope") or re.fullmatch(r"(?:research scope|scope)\s+(.+)",_forget_norm):
                _tm17=re.fullmatch(r"(?:research scope|scope)(?:\s+(.+))?",_forget_norm); _q17=_tm17.group(1) if _tm17 else None; _n17=0; _aff17=set()
                _name17=any(str(r.get("query","")).lower()==_q17 for r in _rows(me,"research")) if _q17 else False
                for r in _rows(me,"research"):
                    if r.get("scope") and (not _q17 or str(r.get("query","")).lower()==_q17 or (not _name17 and _q17==r.get("scope"))):
                        _aff17.add(str(r.get("query","")).lower()); r["scope"]=""; _n17+=1
                if _n17: removed.append("research scope")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.scope" and (not _q17 or str((r.get("undo") or {}).get("query","")).lower()==_q17 or str((r.get("undo") or {}).get("query","")).lower() in _aff17 or (not _name17 and str(r.get("detail","")).lower().endswith(" scope "+str(_q17)))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("scope"); me["chat_ops"]=[]
            elif _forget_norm in ("neck","neck") or re.fullmatch(r"(?:my\s+)?neck(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target):
                _bm17=re.fullmatch(r"(?:my\s+)?neck(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target); _bv17=float(_bm17.group(1)) if _bm17 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="neck" and (_bv17 is None or r.get("value")==_bv17))]
                if len(me["health"])<_before: removed.append("neck")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.neck" and (_bv17 is None or str(r.get("detail","")).lower()==f"neck {_bv17:g}cm"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("neck"); me["chat_ops"]=[]
            elif _forget_norm in ("task urgency","urgency") or re.fullmatch(r"(?:task urgency|urgency)\s+(.+)",_forget_norm):
                _wm17=re.fullmatch(r"(?:task urgency|urgency)(?:\s+(.+))?",_forget_norm); _t17=_wm17.group(1) if _wm17 else None; _n17=0; _aff17=set()
                _name17=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t17 for t in _rows(me,"tasks")) if _t17 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t17 or str(t.get("text","")).lower()==_t17 or (not _name17 and str(t.get("urgency","")).lower()==_t17)):
                        _aff17.add(str(t.get("text","")).lower())
                        if t.get("urgency"): t["urgency"]=""; _n17+=1
                if _n17: removed.append("task urgency")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_urgency" and (not _t17 or str(r.get("detail","")).lower() in _aff17))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("urgency"); me["chat_ops"]=[]
            elif _forget_norm in ("grant","received grant") or re.fullmatch(r"(?:received )?grant\s+(.+)",_forget_norm):
                _fm17=re.fullmatch(r"(received )?grant(?:\s+(.+))?",_forget_norm); _lab17=_fm17.group(2) if _fm17 else None; _amt17=None
                if _lab17:
                    _am17=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab17)
                    if _am17 and (any(r.get("kind")=="grant" and r.get("label","").lower()==_am17.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.grant","money.grant_drop","money.grant_received") and str(r.get("detail","")).lower()==_lab17 for r in _rows(me,"receipts"))):
                        _lab17=_am17.group(1); _amt17=int(_am17.group(2).replace(",",""))
                _labels17={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="grant"}
                _amb17=bool(_lab17 and _lab17 not in _labels17 and sum(1 for x in _labels17 if x.startswith(_lab17+" "))>1)
                if _amb17:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="grant" and (not _lab17 or r.get("label","").lower()==_lab17) and (_amt17 is None or r.get("amount")==_amt17))]
                    if len(me["money"])<_before: removed.append("grant")
                    _recs=_rows(me,"receipts")
                    _surv17=any(r.get("kind")=="grant" and r.get("label","").lower()==_lab17 for r in me["money"]) if _lab17 else False
                    _inc17_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.grant_received" and (not _lab17 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab17 and (_amt17 is None or (r.get("undo") or {}).get("row_amount")==_amt17 or ((r.get("undo") or {}).get("row_amount") is None and not _surv17))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc17_ids)]
                    if len(me["money"])<_before_i: removed.append("grant income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.grant","money.grant_drop","money.grant_received") and (not _lab17 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab17 and (_amt17 is None or (r.get("undo") or {}).get("row_amount")==_amt17 or (r.get("action")!="money.grant_received" and str(r.get("detail","")).lower()==f"{_lab17} {_amt17}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv17)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("grant")
                    me["chat_ops"]=[]
            elif _forget_norm in ("method","research method") or re.fullmatch(r"(?:research method|method)\s+(.+)",_forget_norm):
                _tm17=re.fullmatch(r"(?:research method|method)(?:\s+(.+))?",_forget_norm); _q17=_tm17.group(1) if _tm17 else None; _n17=0; _aff17=set()
                _name17=any(str(r.get("query","")).lower()==_q17 for r in _rows(me,"research")) if _q17 else False
                for r in _rows(me,"research"):
                    if r.get("method") and (not _q17 or str(r.get("query","")).lower()==_q17 or (not _name17 and _q17==r.get("method"))):
                        _aff17.add(str(r.get("query","")).lower()); r["method"]=""; _n17+=1
                if _n17: removed.append("research method")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.method" and (not _q17 or str((r.get("undo") or {}).get("query","")).lower()==_q17 or str((r.get("undo") or {}).get("query","")).lower() in _aff17 or (not _name17 and (str(r.get("detail","")).lower().endswith(" method "+str(_q17)) or str((r.get("undo") or {}).get("prev") or "").lower()==_q17))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("method"); me["chat_ops"]=[]
            elif _forget_norm in ("calf","calf") or re.fullmatch(r"(?:my\s+)?calf(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target):
                _bm17=re.fullmatch(r"(?:my\s+)?calf(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target); _bv17=float(_bm17.group(1)) if _bm17 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="calf" and (_bv17 is None or r.get("value")==_bv17))]
                if len(me["health"])<_before: removed.append("calf")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.calf" and (_bv17 is None or str(r.get("detail","")).lower()==f"calf {_bv17:g}cm"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("calf"); me["chat_ops"]=[]
            elif _forget_norm in ("task window","window") or re.fullmatch(r"(?:task window|window)\s+(.+)",_forget_norm):
                _wm17=re.fullmatch(r"(?:task window|window)(?:\s+(.+))?",_forget_norm); _t17=_wm17.group(1) if _wm17 else None; _n17=0; _aff17=set()
                _name17=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t17 for t in _rows(me,"tasks")) if _t17 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t17 or str(t.get("text","")).lower()==_t17 or (not _name17 and str(t.get("window","")).lower()==_t17)):
                        _aff17.add(str(t.get("text","")).lower())
                        if t.get("window"): t["window"]=""; _n17+=1
                if _n17: removed.append("task window")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_window" and (not _t17 or str(r.get("detail","")).lower() in _aff17 or (not _name17 and str((r.get("undo") or {}).get("prev") or "").lower()==_t17)))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("window"); me["chat_ops"]=[]
            elif _forget_norm in ("stipend","received stipend") or re.fullmatch(r"(?:received )?stipend\s+(.+)",_forget_norm):
                _fm18=re.fullmatch(r"(received )?stipend(?:\s+(.+))?",_forget_norm); _lab18=_fm18.group(2) if _fm18 else None; _amt18=None
                if _lab18:
                    _am18=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab18)
                    if _am18 and (any(r.get("kind")=="stipend" and r.get("label","").lower()==_am18.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.stipend","money.stipend_drop","money.stipend_received") and str(r.get("detail","")).lower()==_lab18 for r in _rows(me,"receipts"))):
                        _lab18=_am18.group(1); _amt18=int(_am18.group(2).replace(",",""))
                _labels18={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="stipend"}
                _amb17=bool(_lab18 and _lab18 not in _labels18 and sum(1 for x in _labels18 if x.startswith(_lab18+" "))>1)
                if _amb17:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="stipend" and (not _lab18 or r.get("label","").lower()==_lab18) and (_amt18 is None or r.get("amount")==_amt18))]
                    if len(me["money"])<_before: removed.append("stipend")
                    _recs=_rows(me,"receipts")
                    _surv18=any(r.get("kind")=="stipend" and r.get("label","").lower()==_lab18 for r in me["money"]) if _lab18 else False
                    _inc18_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.stipend_received" and (not _lab18 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab18 and (_amt18 is None or (r.get("undo") or {}).get("row_amount")==_amt18 or ((r.get("undo") or {}).get("row_amount") is None and not _surv18))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc18_ids)]
                    if len(me["money"])<_before_i: removed.append("stipend income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.stipend","money.stipend_drop","money.stipend_received") and (not _lab18 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab18 and (_amt18 is None or (r.get("undo") or {}).get("row_amount")==_amt18 or (r.get("action")!="money.stipend_received" and str(r.get("detail","")).lower()==f"{_lab18} {_amt18}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv18)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("stipend")
                    me["chat_ops"]=[]
            elif _forget_norm in ("cadence","research cadence") or re.fullmatch(r"(?:research cadence|cadence)\s+(.+)",_forget_norm):
                _tm17=re.fullmatch(r"(?:research cadence|cadence)(?:\s+(.+))?",_forget_norm); _q18=_tm17.group(1) if _tm17 else None; _n18=0; _aff18=set()
                _name18=any(str(r.get("query","")).lower()==_q18 for r in _rows(me,"research")) if _q18 else False
                for r in _rows(me,"research"):
                    if r.get("cadence") and (not _q18 or str(r.get("query","")).lower()==_q18 or (not _name18 and _q18==r.get("cadence"))):
                        _aff18.add(str(r.get("query","")).lower()); r["cadence"]=""; _n18+=1
                if _n18: removed.append("research cadence")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.cadence" and (not _q18 or str((r.get("undo") or {}).get("query","")).lower()==_q18 or str((r.get("undo") or {}).get("query","")).lower() in _aff18 or (not _name18 and (str(r.get("detail","")).lower().endswith(" cadence "+str(_q18)) or str((r.get("undo") or {}).get("prev") or "").lower()==_q18))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("cadence"); me["chat_ops"]=[]
            elif _forget_norm in ("forearm","forearm") or re.fullmatch(r"(?:my\s+)?forearm(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target):
                _bm18=re.fullmatch(r"(?:my\s+)?forearm(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target); _bv18=float(_bm18.group(1)) if _bm18 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="forearm" and (_bv18 is None or r.get("value")==_bv18))]
                if len(me["health"])<_before: removed.append("forearm")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.forearm" and (_bv18 is None or str(r.get("detail","")).lower()==f"forearm {_bv18:g}cm"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("forearm"); me["chat_ops"]=[]
            elif _forget_norm in ("task mode","mode") or re.fullmatch(r"(?:task mode|mode)\s+(.+)",_forget_norm):
                _wm18=re.fullmatch(r"(?:task mode|mode)(?:\s+(.+))?",_forget_norm); _t18=_wm18.group(1) if _wm18 else None; _n18=0; _aff18=set()
                _name18=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t18 for t in _rows(me,"tasks")) if _t18 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t18 or str(t.get("text","")).lower()==_t18 or (not _name18 and str(t.get("mode","")).lower()==_t18)):
                        _aff18.add(str(t.get("text","")).lower())
                        if t.get("mode"): t["mode"]=""; _n18+=1
                if _n18: removed.append("task mode")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_mode" and (not _t18 or str(r.get("detail","")).lower() in _aff18 or (not _name18 and str((r.get("undo") or {}).get("prev") or "").lower()==_t18)))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("mode"); me["chat_ops"]=[]
            elif _forget_norm in ("dividend","received dividend") or re.fullmatch(r"(?:received )?dividend\s+(.+)",_forget_norm):
                _fm19=re.fullmatch(r"(received )?dividend(?:\s+(.+))?",_forget_norm); _lab18=_fm19.group(2) if _fm19 else None; _amt19=None
                if _lab18:
                    _am19=re.fullmatch(r"(.+?)\s+(\d[\d,]*)",_lab18)
                    if _am19 and (any(r.get("kind")=="dividend" and r.get("label","").lower()==_am19.group(1) for r in _rows(me,"money")) or any(r.get("action") in ("money.dividend","money.dividend_drop","money.dividend_received") and str(r.get("detail","")).lower()==_lab18 for r in _rows(me,"receipts"))):
                        _lab18=_am19.group(1); _amt19=int(_am19.group(2).replace(",",""))
                _labels19={str(r.get("label","")).lower() for r in _rows(me,"money") if r.get("kind")=="dividend"}
                _amb17=bool(_lab18 and _lab18 not in _labels19 and sum(1 for x in _labels19 if x.startswith(_lab18+" "))>1)
                if _amb17:
                    me["chat_ops"]=[]
                else:
                    _before=len(_rows(me,"money"))
                    me["money"]=[r for r in _rows(me,"money") if not (r.get("kind")=="dividend" and (not _lab18 or r.get("label","").lower()==_lab18) and (_amt19 is None or r.get("amount")==_amt19))]
                    if len(me["money"])<_before: removed.append("dividend")
                    _recs=_rows(me,"receipts")
                    _surv19=any(r.get("kind")=="dividend" and r.get("label","").lower()==_lab18 for r in me["money"]) if _lab18 else False
                    _inc18_ids={(r.get("undo") or {}).get("income_id") for r in _recs if r.get("action")=="money.dividend_received" and (not _lab18 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab18 and (_amt19 is None or (r.get("undo") or {}).get("row_amount")==_amt19 or ((r.get("undo") or {}).get("row_amount") is None and not _surv19))))}
                    _before_i=len(me["money"]); me["money"]=[r for r in me["money"] if not (r.get("kind")=="income" and r.get("id") in _inc18_ids)]
                    if len(me["money"])<_before_i: removed.append("dividend income")
                    _keep=[r for r in _recs if not (r.get("action") in ("money.dividend","money.dividend_drop","money.dividend_received") and (not _lab18 or (re.sub(r"\s+\d+$","",str(r.get("detail","")).lower())==_lab18 and (_amt19 is None or (r.get("undo") or {}).get("row_amount")==_amt19 or (r.get("action")!="money.dividend_received" and str(r.get("detail","")).lower()==f"{_lab18} {_amt19}") or ((r.get("undo") or {}).get("row_amount") is None and not _surv19)))))]
                    if len(_keep)<len(_recs):
                        _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                    if removed: _purge_chat("dividend")
                    me["chat_ops"]=[]
            elif _forget_norm in ("horizon","research horizon") or re.fullmatch(r"(?:research horizon|horizon)\s+(.+)",_forget_norm):
                _tm17=re.fullmatch(r"(?:research horizon|horizon)(?:\s+(.+))?",_forget_norm); _q18=_tm17.group(1) if _tm17 else None; _n19=0; _aff18=set()
                _name19=any(str(r.get("query","")).lower()==_q18 for r in _rows(me,"research")) if _q18 else False
                for r in _rows(me,"research"):
                    if r.get("horizon") and (not _q18 or str(r.get("query","")).lower()==_q18 or (not _name19 and _q18==r.get("horizon"))):
                        _aff18.add(str(r.get("query","")).lower()); r["horizon"]=""; _n19+=1
                if _n19: removed.append("research horizon")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="research.horizon" and (not _q18 or str((r.get("undo") or {}).get("query","")).lower()==_q18 or str((r.get("undo") or {}).get("query","")).lower() in _aff18 or (not _name19 and (str(r.get("detail","")).lower().endswith(" horizon "+str(_q18)) or str((r.get("undo") or {}).get("prev") or "").lower()==_q18))))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("horizon"); me["chat_ops"]=[]
            elif _forget_norm in ("thigh","thigh") or re.fullmatch(r"(?:my\s+)?thigh(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target):
                _bm19=re.fullmatch(r"(?:my\s+)?thigh(?: circumference)?\s+(\d{1,3}(?:\.\d)?)(?:cm)?",target); _bv19=float(_bm19.group(1)) if _bm19 else None
                _before=len(_rows(me,"health")); me["health"]=[r for r in _rows(me,"health") if not (r.get("kind")=="thigh" and (_bv19 is None or r.get("value")==_bv19))]
                if len(me["health"])<_before: removed.append("thigh")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="health.thigh" and (_bv19 is None or str(r.get("detail","")).lower()==f"thigh {_bv19:g}cm"))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("thigh"); me["chat_ops"]=[]
            elif _forget_norm in ("task setting","setting") or re.fullmatch(r"(?:task setting|setting)\s+(.+)",_forget_norm):
                _wm19=re.fullmatch(r"(?:task setting|setting)(?:\s+(.+))?",_forget_norm); _t19=_wm19.group(1) if _wm19 else None; _n19=0; _aff18=set()
                _name19=any(isinstance(t,dict) and str(t.get("text","")).lower()==_t19 for t in _rows(me,"tasks")) if _t19 else False
                for t in _rows(me,"tasks"):
                    if isinstance(t,dict) and (not _t19 or str(t.get("text","")).lower()==_t19 or (not _name19 and str(t.get("setting","")).lower()==_t19)):
                        _aff18.add(str(t.get("text","")).lower())
                        if t.get("setting"): t["setting"]=""; _n19+=1
                if _n19: removed.append("task setting")
                _recs=_rows(me,"receipts"); _keep=[r for r in _recs if not (r.get("action")=="life.task_setting" and (not _t19 or str(r.get("detail","")).lower() in _aff18 or (not _name19 and str((r.get("undo") or {}).get("prev") or "").lower()==_t19)))]
                if len(_keep)<len(_recs):
                    _authorize_prune(me,[r.get("seq") for r in _recs if r not in _keep]); me["receipts"]=_keep; removed.append("receipts")
                _purge_chat("setting"); me["chat_ops"]=[]
            elif re.fullmatch(r"(?:my\s+)?budget(?:\s+(.+))?",
                              target):
                _bl = re.fullmatch(
                    r"(?:my\s+)?budget(?:\s+(.+))?",
                    target).group(1)
                _before = len(_rows(me, "money"))
                me["money"] = [r for r in _rows(me, "money")
                               if not (r.get("kind") == "budget"
                                       and (not _bl or r.get(
                                           "label", "").lower()
                                       == _bl))]
                if len(me["money"]) < _before:
                    removed.append("budget")
                _recs = _rows(me, "receipts")
                _keep = [r for r in _recs if not (
                    r.get("action") == "money.budget" and (
                        not _bl or str(r.get("detail", ""))
                        .lower().startswith(_bl + " ")))]
                if len(_keep) < len(_recs):
                    _authorize_prune(me, [r.get("seq")
                                          for r in _recs
                                          if r not in _keep])
                    me["receipts"] = _keep
                    removed.append("receipts")
                _purge_chat("budget"); me["chat_ops"] = []
            elif target in ("pause", "paused subscription",
                            "subscription pause"):
                _n = 0
                for r in _rows(me, "money"):
                    if r.get("paused"):
                        r["paused"] = False; _n += 1
                if _n: removed.append("subscription pause")
                me["chat_ops"] = []
            elif target in ("effort", "research effort"):
                _n = 0
                for r in _rows(me, "research"):
                    if r.get("effort_minutes"):
                        r["effort_minutes"] = 0; _n += 1
                if _n: removed.append("research effort")
                me["chat_ops"] = []
            elif target in ("estimate", "task estimate",
                            "estimates"):
                _n = 0
                for t in _rows(me, "tasks"):
                    if isinstance(t, dict) and t.get(
                            "estimate_minutes"):
                        t["estimate_minutes"] = 0; _n += 1
                if _n: removed.append("task estimate")
                me["chat_ops"] = []
            elif target in ("medication taken", "medication missed"):
                _mk = "medication_" + target.split()[1]
                _before = len(_rows(me, "health"))
                me["health"] = [r for r in _rows(me, "health")
                                if r.get("kind") != _mk]
                if len(me["health"]) < _before:
                    removed.append(target)
                me["chat_ops"] = []
            elif target in ("money", "my money", "health", "my health",
                          "research", "my research",
                          "coding", "my coding",
                          "design", "my design"):
                _dk = target.replace("my ", "")
                if _rows(me, _dk) or _dk == "health":
                    removed.append(_dk + " door")
                    me[_dk] = []
                    if _dk == "money": me["money_floor"] = 0
                    if _dk == "research":
                        me["facts"] = [f for f in _fact_list(me)
                                       if not _fact_text(f).startswith(
                                           "research: ")]
                    if _dk == "health":
                        me["reminders"] = [r for r in _rows(
                            me, "reminders") if not re.search(
                            r"\b(physio|appointment|dentist|doctor)\b",
                            r.get("text", ""), re.I)]
                    _acts = {"money": ("money.",), "health": (
                        "health.",), "research": ("research.",),
                        "coding": ("coding.",),
                        "design": ("design.",)}[_dk]
                    _recs = _rows(me, "receipts")
                    _keep = [r for r in _recs if not str(
                        r.get("action", "")).startswith(_acts)
                        and not (_dk == "health" and r.get(
                            "action") == "reminder.add" and re.search(
                            r"physio|appointment|dentist|doctor",
                            str(r.get("detail", "")), re.I))]
                    if len(_keep) < len(_recs):
                        _authorize_prune(me, [r.get("seq")
                                              for r in _recs
                                              if r not in _keep])
                        me["receipts"] = _keep
                    _purge_chat(_dk)
                    me["chat_ops"] = []
            elif target in ("everything about me", "everything", "all memory",
                          "all about me"):
                removed = ([r["field"] for r in _memory_surface(me)["identity"]] +
                           [_fact_text(f) for f in _fact_list(me)] +
                           [k + " door" for k in
                            ("research", "money", "health",
                             "coding", "design")
                            if _rows(me, k)])
                me["facts"], me["identity"] = [], {}
                me["identity_since"], me["fact_history"] = {}, []
                me["chat"] = []
                for k in ("notes", "journal", "tasks", "reminders",
                          "rules", "research", "money", "health",
                          "coding", "design"):
                    me[k] = []  # wallet/born/scope retained, named in reply
                me["money_floor"] = 0; me["life_plan_prev"] = []
                me["capacity_minutes"] = 0
                _authorize_prune(me, [r.get("seq") for r in
                                      _rows(me, "receipts")])
                me["receipts"] = []
                _add_receipt(me, "memory.purge",
                             "forget everything: receipts purged, "
                             "signed tombstone kept")
                me["day"] = {"last_wake": "", "wakes": 0, "snapshot": {}}
                me["chat_ops"] = []
                me["onboard_pending"] = ""
                me["onboard_skipped"] = []
                _slugs, _residue = _purge_born_tools(me, scope)
                removed += _slugs
            elif (fm := re.fullmatch(r"my (name|city|timezone|language|"
                                     r"pronouns|currency)", target)):
                field = fm.group(1)
                if field in (me.get("identity") or {}):
                    removed.append(field)
                    _purge_chat(str(me["identity"][field]))
                    _purge_rows(str(me["identity"][field]))
                    for x in me.get("fact_history", []):
                        if isinstance(x, dict) and x.get("field") == field:
                            _purge_rows(str(x.get("was", "")))
                            _purge_rows(str(x.get("now", "")))
                    for x in me.get("fact_history", []):
                        if isinstance(x, dict) and x.get("field") == field:
                            _purge_chat(str(x.get("was","")))
                            _purge_chat(str(x.get("now","")))
                    del me["identity"][field]
                    (me.get("identity_since") or {}).pop(field, None)
                    me["fact_history"] = [x for x in me.get("fact_history", [])
                                          if x.get("field") != field]
            elif target in [str(v).lower() for v in
                            (me.get("identity") or {}).values()]:
                for field, val in list((me.get("identity") or {}).items()):
                    if str(val).lower() == target:
                        removed.append(field); _purge_chat(str(val))
                        _purge_rows(str(val)); del me["identity"][field]
                        (me.get("identity_since") or {}).pop(field, None)
            else:
                keep = []
                for f in _fact_list(me):
                    if _wb(target, _fact_text(f)):
                        removed.append(_fact_text(f)); _purge_chat(_fact_text(f))
                    else: keep.append(f)
                me["facts"] = keep
                for x in me.get("fact_history", []):
                    if isinstance(x, dict) and (target in
                            str(x.get("was","")).lower() or target in
                            str(x.get("now","")).lower()):
                        _purge_chat(str(x.get("was","")))
                        _purge_chat(str(x.get("now","")))
                        _purge_rows(str(x.get("was","")))
                        _purge_rows(str(x.get("now","")))
                hist = [x for x in me.get("fact_history", [])
                        if not isinstance(x, dict) or
                        (target not in str(x.get("was","")).lower()
                         and target not in str(x.get("now","")).lower())]
                if len(hist) < len(me.get("fact_history", [])):
                    removed.append("history"); me["fact_history"] = hist
                _deleted, _residue = _delete_born_tool(me, scope, target)
                if _deleted:
                    removed.append(target)
                _purge_rows(target); _purge_chat(target)
                me["chat_ops"] = []
            reply = (f"Forgotten ({len(removed)} item(s) removed, history "
                     "and chat purged too; wallet and home kept)."
                     if removed else "I don't have that stored.")
            if _residue:
                reply += (f" Residue remains on disk "
                          f"({', '.join(_residue)}) — not fully purged; "
                          "registry kept so forget can retry.")
            tool = "memory.forget"
        elif (m := re.match(r"(?:note|save note)[:\s]+(.+)", low)):
            me["notes"]=(me["notes"]+[{"t":_stamp(),"text":m.group(1)}])[-100:]
            _add_receipt(me, "note.add", m.group(1),
                         {"kind": "note", "text": m.group(1)})
            reply,tool = f"Noted: {m.group(1)} (receipt on your strip — 'undo' reverses)", "notes.write"
        elif re.match(r"(my )?notes\b", low):
            reply = "\n".join(f"• {n['text']} ({n['t']})" for n in me["notes"]) or "No notes yet."
            tool="notes.read"
        elif (m := re.match(r"(?:add task|task|todo)[:\s]+(.+)", low)):
            me["tasks"]=(me["tasks"]+[{"text":m.group(1),"done":False,"t":_stamp()}])[-100:]
            _add_receipt(me, "task.add", m.group(1),
                         {"kind": "task", "text": m.group(1)})
            reply,tool = f"Task added: {m.group(1)} (receipt on your strip — 'undo' reverses)", "tasks.write"
        elif (m := re.match(r"(?:done|complete|finish)\s+(\d+)", low)):
            i=int(m.group(1))-1
            if 0<=i<len(me["tasks"]):
                me["tasks"][i]["done"]=True
                _add_receipt(me, "task.done", me["tasks"][i]["text"],
                             {"kind": "task_done",
                              "text": me["tasks"][i]["text"]})
                reply=f"Done: {me['tasks'][i]['text']} ✔ (receipt — 'undo' reopens)"
            else: reply="No task with that number."
            tool="tasks.done"
        elif re.match(r"(my )?tasks\b|what.*to do", low):
            reply = "\n".join(f"{i+1}. {'✔' if t['done'] else '○'} {t['text']}"
                              for i,t in enumerate(me["tasks"])) or "No tasks. Add one: 'add task: …'"
            tool="tasks.read"
        elif (m := re.match(r"snooze(?: reminder)?\s+(.+)", low)):
            _rest = m.group(1); m = None
            _sm = re.search(r"(\d{1,3})\s*(hours?|hrs?|h|minutes?|mins?|days?)\b", _rest)
            _secs = (int(_sm.group(1)) * (86400 if _sm.group(2).startswith("d")
                     else 3600 if _sm.group(2).startswith("h") else 60)
                     if _sm else 3600)
            _name = re.sub(r"\b\d{1,3}\s*(hours?|hrs?|h|minutes?|mins?|days?)\b", "", _rest).strip(" ,")
            _cands = [r for r in _rows(me, "reminders")
                      if not _name or (len(_name) >= 3 and re.search(
                          r"(?<![a-z])" + re.escape(_name) + r"(?![a-z])",
                          r["text"].lower()))]
            if not _cands:
                reply, tool = "No matching reminder to snooze (name it).", "life.refused"
            elif _cands[-1].get("due_at") and \
                    _cands[-1]["due_at"] > int(time.time()) + _secs:
                reply, tool = (f"'{_cands[-1]['text']}' is already due "
                               f"later than that snooze — not moved "
                               f"earlier."), "life.refused"
            else:
                r = _cands[-1]
                _prev = {"prev_due": r.get("due_at") or 0,
                         "prev_surfaced": r.get("surfaced_at") or 0,
                         "prev_snoozes": r.get("snoozes", 0),
                         "prev_label": r.get("due_label", ""),
                         "prev_anchor": r.get("anchor") or 0}
                if r.get("recurrence") and not r.get("anchor"):
                    r["anchor"] = r.get("due_at") or 0
                r["due_at"] = int(time.time()) + _secs
                r["surfaced_at"] = 0; r["snoozes"] = r.get("snoozes", 0) + 1
                r["due_label"] = f"snoozed {_secs//60}m"
                _add_receipt(me, "life.snooze", r["text"],
                             {"kind": "reminder_snooze", "text": r["text"],
                              **_prev})
                reply, tool = (f"Snoozed '{r['text']}' — due again in "
                               f"{_secs//60} minutes; fires only when a "
                               f"wake surfaces it."), "life.snooze"
        elif (m := re.match(r"(?:done|complete) reminder\s+(.+)", low)):
            _name = m.group(1).strip(" ."); m = None
            _hits = [r for r in _rows(me, "reminders")
                     if len(_name) >= 3 and re.search(
                         r"(?<![a-z])" + re.escape(_name) + r"(?![a-z])",
                         r["text"].lower())]
            if not _hits:
                reply, tool = "No matching reminder (name it).", "life.refused"
            else:
                r = _hits[-1]
                if r.get("recurrence") in ("daily", "weekly", "monthly", "yearly"):
                    _base = _next_recurrence(
                        r.get("anchor") or r.get("due_at")
                        or int(time.time()), r["recurrence"],
                        max(int(time.time()),
                            r.get("due_at") or 0),
                        r.get("anchor_day") or 0,
                        r.get("anchor_month") or 0)
                    _prev_row = dict(r)
                    r["due_at"] = _base; r["anchor"] = _base
                    r["surfaced_at"] = 0
                    r["due_label"] = r["recurrence"] + " next"
                    _add_receipt(me, "life.reminder_done", r["text"],
                                 {"kind": "reminder_snooze",
                                  "text": r["text"],
                                  "prev_due": _prev_row.get("due_at") or 0,
                                  "prev_surfaced": _prev_row.get("surfaced_at") or 0,
                                  "prev_snoozes": _prev_row.get("snoozes", 0),
                                  "prev_label": _prev_row.get("due_label", "")})
                    reply, tool = (f"Done for this occurrence: {r['text']} "
                                   f"— recurring {r['recurrence']} series "
                                   f"kept, next occurrence held."), "life.reminder_done"
                else:
                    me["reminders"] = [x for x in _rows(me, "reminders")
                                       if x is not r]
                    _add_receipt(me, "life.reminder_done", r["text"],
                                 {"kind": "reminder_done",
                                  "text": r["text"], "row": dict(r)})
                    reply, tool = f"Reminder done: {r['text']}.", "life.reminder_done"
        elif (m := re.match(r"remind me(?:\s+to)?\s+(.+)", low)):
            _rec = ("daily" if re.search(r"\bevery (day|morning|night)\b|\bdaily\b", low)
                    else "yearly" if re.search(r"\bevery year\b|\b(yearly|annually)\b", low)
                    else "monthly" if re.search(r"\bevery month\b|\bmonthly\b", low)
                    else "weekly" if re.search(r"\bevery (week|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\bweekly\b", low)
                    else "")
            _due, _due_label, _cleaned = _parse_due(m.group(1), me)
            _anchor_day = 0
            if _rec == "monthly":
                _dm = re.search(r"\bon the (\d{1,2})(?:st|nd|rd|th)?\b",
                                low)
                if _dm and 1 <= int(_dm.group(1)) <= 31:
                    _anchor_day = int(_dm.group(1))
                    _loc2, _tz2 = _local_now(me)
                    _tm2 = re.search(
                        r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
                        low)
                    _hh2 = int(_tm2.group(1)) if _tm2 else 9
                    _mm2 = int(_tm2.group(2) or 0) if _tm2 else 0
                    if _tm2 and _tm2.group(3) == "pm" and _hh2 < 12:
                        _hh2 += 12
                    import calendar as _cal2
                    _cand = _loc2.replace(
                        day=min(_anchor_day, _cal2.monthrange(
                            _loc2.year, _loc2.month)[1]),
                        hour=_hh2, minute=_mm2, second=0,
                        microsecond=0)
                    if _cand <= _loc2:
                        _cand = datetime.datetime.fromtimestamp(
                            _next_recurrence(
                                int(_cand.timestamp()), "monthly",
                                int(_loc2.timestamp()), _anchor_day),
                            _loc2.tzinfo)
                    _due = int(_cand.timestamp())
                    _due_label = f"monthly on the {_anchor_day}"
                    _cleaned = re.sub(
                        r"\bon the \d{1,2}(?:st|nd|rd|th)?\b", "",
                        _cleaned)
            _cleaned = re.sub(r"\bevery (day|morning|night|week|month|year|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\b(daily|weekly|monthly|yearly|annually)\b|\bevery\b", "", _cleaned).strip(" ,") or _cleaned
            _cleaned = re.sub(r"\s+", " ", _cleaned).strip(" ,")
            if _rec and not _due:
                _due = int(time.time()) + (
                    86400 if _rec == "daily" else
                    604800 if _rec == "weekly" else
                    31536000 if _rec == "yearly" else 2592000)
                _due_label = _rec
            _hrow = None
            if re.search(r"\b(physio|appointment|dentist|doctor)\b", _cleaned) \
                    and not re.search(r"\b(cancel|cancelled|reschedule)\b", _cleaned):
                _hrow = {"id": _door_id("health", _cleaned),
                         "kind": "appointment", "text": _cleaned[:200],
                         "value": 0, "unit": "", "date": "", "t": _stamp()}
                me["health"] = (_rows(me, "health") + [_hrow])[-200:]
                _add_receipt(me, "health.appointment", _cleaned,
                             {"kind": "health", "text": _hrow["id"],
                              "reminder": _cleaned})
            me["reminders"]=(me["reminders"]+[{"text":_cleaned,"t":_stamp(),
                "due_at":_due,"due_label":_due_label,
                "surfaced_at":0,"recurrence":_rec,"snoozes":0,
                "anchor":_due if _rec else 0,
                "anchor_day":(_anchor_day or (
                    datetime.datetime.fromtimestamp(
                        _due, _local_now(me)[0].tzinfo).day
                    if _rec in ("monthly", "yearly") and _due
                    else 0)),
                "anchor_month":(
                    datetime.datetime.fromtimestamp(
                        _due, _local_now(me)[0].tzinfo).month
                    if _rec == "yearly" and _due else 0)}])[-100:]
            _add_receipt(me, "reminder.add", _cleaned,
                         {"kind": "reminder", "text": _cleaned,
                          **({"health_id": _hrow["id"]} if _hrow else {})})
            reply,tool = (f"I'll hold that for you: {_cleaned}"
                + (f" — due {_due_label}; it fires only when a wake "
                   f"surfaces it (held is not fired)"
                   if _due else " (no due time parsed — held, "
                   "surfaced on wake/board)")
                + (f"; recurring {_rec} — wake surfacing reschedules "
                   f"the next occurrence, never double-fires"
                   if _rec else "")
                + " (receipt — 'undo' reverses)"), "reminders.write"
        elif re.match(r"(my )?reminders\b", low):
            reply = "\n".join("• "+r["text"]+(f" (due {r.get('due_label')}"
                + (", fired/surfaced" if r.get("surfaced_at") else
                   ", held not fired")+")" if r.get("due_at") else "")
                for r in me["reminders"]) or "No reminders held."
            tool="reminders.read"
        elif (m := re.match(r"journal[:\s]+(.+)", low)):
            me["journal"]=(me["journal"]+[{"t":_stamp(),"text":m.group(1)}])[-200:]
            _add_receipt(me, "journal.add", m.group(1),
                         {"kind": "journal", "text": m.group(1)})
            reply,tool = "Journaled. Future-you will thank present-you. (receipt — 'undo' reverses)", "journal.write"
        elif re.match(r"(my )?journal\b", low):
            reply = "\n".join(f"• {j['t']} — {j['text']}" for j in me["journal"][-10:]) or "Journal is empty."
            tool="journal.read"
        elif re.search(r"\b(wallet|balance)\b", low):
            w=me["wallet"]; reply,tool = f"Wallet: ₦{w['balance']:,}. Say 'daily' to claim, 'slots 500' to play.", "wallet"
        elif re.match(r"daily\b|claim\b", low):
            w=me["wallet"]; today=_local_now(me)[0].strftime("%Y-%m-%d")
            if w["last_daily"]==today: reply="Daily already claimed today. Come back tomorrow."
            else:
                w["last_daily"]=today; w["balance"]+=2500
                w["history"]=(w["history"]+[f"+2500 daily {today}"])[-50:]
                _add_receipt(me, "wallet.daily", "+2500",
                             {"kind": "daily", "date": today,
                              "text": "daily"})
                reply=f"Daily claimed: +₦2,500 → ₦{w['balance']:,} (receipt — 'undo' reverses)"
            tool="wallet.daily"
        elif (m := re.match(r"slots?\s*(\d+)?", low)):
            w=me["wallet"]; bet=min(int(m.group(1) or 100), w["balance"])
            if bet<=0: reply="Wallet empty — claim your daily first."
            else:
                reels=[random.choice("🍒🍋🔔💎7️⃣") for _ in range(3)]
                mult=10 if len(set(reels))==1 else 2 if len(set(reels))==2 else 0
                delta=bet*mult-bet; w["balance"]+=delta
                _add_receipt(me, "game.slots",
                             f"bet {bet} delta {delta} (irreversible)")
                reply=f"{' '.join(reels)} — {'WIN ₦'+format(bet*mult,',') if mult else 'no match'} · wallet ₦{w['balance']:,} (receipt, irreversible)"
            tool="game.slots"
        elif re.match(r"flip\b|coin", low):
            reply,tool = random.choice(["Heads 🪙","Tails 🪙"]), "game.flip"
        elif re.match(r"(what.*)?(time|date|day is it)", low):
            loc, tzn = _local_now(me)
            reply,tool = f"{loc.strftime('%A %d %B %Y, %H:%M')} {tzn}.", "time"
        elif re.match(r"(my |born )?tools\b|list (my )?tools\b", low):
            rows = _tools_surface(me)
            reply = ("Your born tools (your scope only):\n" + "\n".join(
                f"• {t['slug']} — {t['desc']} · test {t['test']} · "
                f"uses {t['uses']} · data {t['data_source'] or '—'}"
                for t in rows)
                if rows else "No born tools yet — say 'birth a tool "
                "that flags stale repos'.")
            tool, m = "tools.read", None
        elif (m := re.match(r"(?:run|use|execute) (?:my )?(?:born )?"
                            r"(?:tool )?([a-z][a-z0-9_]{2,60})(.*)$",
                            low)) and \
                ("tool" in low or m.group(1) in
                 [t.get("slug") for t in _rows(me, "tools")] or
                 m.group(1) in _ORGANS):
            _slug, _rest = m.group(1), m.group(2).strip(" .!?")
            m = None
            if _rest:
                reply = (f"Invalid tool name — suffix '{_rest[:30]}' "
                         "not accepted; say 'run tool <slug>' exactly.")
            else:
                try:
                    reply = _run_born_tool(me, scope, _slug, is_owner) or \
                        f"No born tool {_slug} in your home — 'my tools' lists yours."
                except Exception:
                    reply = f"Running {_slug} failed honestly; nothing faked."
            tool = "tool.run"
        elif (m := re.match(r"(?:delete|remove) (?:my )?(?:born )?tool "
                            r"([a-z][a-z0-9_]{2,60})(.*)$", low)):
            _slug, _rest = m.group(1), m.group(2).strip(" .!?")
            m = None
            if _rest:
                reply = (f"Invalid tool name — suffix '{_rest[:30]}' "
                         "not accepted; nothing deleted.")
            else:
                _deleted, _residue = _delete_born_tool(me, scope, _slug)
                if _deleted:
                    _add_receipt(me, "tool.delete", _slug)
                    reply = (f"Deleted {_slug}: registry row and code/test "
                             "files removed from your scope on disk.")
                    if _residue:
                        reply += f" Residue: {', '.join(_residue)}."
                elif _residue:
                    reply = (f"Delete blocked: {_slug} files could not "
                             f"be removed ({', '.join(_residue)} "
                             "residue) — registry kept for retry.")
                else:
                    reply = f"No born tool {_slug} in your home."
            tool = "tool.delete"
        elif _BIRTH_RE.search(msg):
            _ship = bool(re.search(r"\bship\b|pull request|\bpr\b", low))
            try:
                reply, _entry = _birth_own_tool(me, scope, msg, is_owner)
                tool = "tool.birth"
                if re.search(r"\b(delete|forget)\b.*\beverything\b",
                             low):
                    reply += (" Note: the delete/forget-everything half "
                              "was NOT executed — say it separately.")
                if _ship and not is_owner:
                    reply += (" Ship refused: shipping a PR goes through "
                              "the owner's connector, so ship is "
                              "owner-only — your tool is born in your "
                              "own home, not shipped.")
                    tool = "devon.birth.refused-guest-ship"
                elif _ship:
                    try:
                        _code, _refusal = _read_tool_code(scope, _entry)
                        if _code is None:
                            raise RuntimeError(_refusal)
                        _born = {"slug": _entry["slug"],
                                 "kind": _entry["kind"],
                                 "desc": _entry["desc"], "code": _code,
                                 "test_code": _organ_test(
                                     _entry["kind"], _entry["slug"]),
                                 "code_sha256": _entry["code_sha256"],
                                 "test_result": "PASS",
                                 "catalog": [{"organ": _entry["slug"],
                                              "kind": _entry["kind"],
                                              "desc": _entry["desc"],
                                              "code_sha256":
                                                  _entry["code_sha256"],
                                              "test": "PASS"}]}
                        _shipped = ship_organ(_born, msg)
                        _add_receipt(me, "tool.ship",
                                     f"{_entry['slug']} "
                                     f"{_shipped.get('pr_url','')}")
                        reply += (f" Shipped: {_shipped.get('pr_url','(no PR)')}"
                                  + (" [MOCK]" if MOCK else "")
                                  + " (undo deletes the disk tool; the "
                                    "PR itself is not undone).")
                        tool = "devon.birth"
                    except Exception as e:
                        reply += (f" Ship failed honestly "
                                  f"({type(e).__name__}); tool stays "
                                  "born in your home, not shipped.")
                        tool = "devon.birth.ship-failed"
            except ValueError as e:
                reply, tool = str(e), "tool.birth.refused"
            except Exception as e:
                reply = f"Birth failed honestly: {e}"
                tool = "tool.birth.failed"
            m = None
        elif re.match(r"(please,? |can you please |could you please |"
                      r"can you |could you |i want you to |"
                      r"i need you to )?(comment|reply|post|send|email|"
                      r"pay|book|buy|order|transfer|merge|close|ship|"
                      r"delete|wipe|erase)\b", low) and not re.match(
                      r"(delete|remove) (my )?(born )?tool\b|"
                      r"delete rule\b", low):
            reply=("I won't execute that write — no such tool is wired "
                   "here and irreversible actions need a named gate, "
                   "not a guess. Nothing was sent, paid, booked, "
                   "commented, merged, shipped, or deleted. I can read "
                   "instead: 'my repos', 'open issues', 'brief me'.")
            tool, m = "write.refused-named", None
        elif (m := re.search(r"weather(?:\s+in)?\s+(.+)", low)):
            try: reply=tool_weather(m.group(1).strip(" ?"))
            except Exception: reply="Weather feed unreachable right now — I won't invent a forecast."
            tool="weather"
        elif re.search(r"\bnews\b|headlines", low):
            try: reply=tool_news()
            except Exception: reply="News feed unreachable right now."
            tool="news"
        elif re.search(r"pull requests|\bprs?\b", low):
            try: reply=tool_github("prs", is_owner) + ("\n[MOCK]" if MOCK else "")
            except Exception: reply="GitHub connector unreachable right now."
            tool="github.prs"
        elif re.search(r"\bissues?\b|bugs?\b", low):
            try: reply=tool_github("issues", is_owner) + ("\n[MOCK]" if MOCK else "")
            except Exception: reply="GitHub connector unreachable right now."
            tool="github.issues"
        elif re.search(r"\brepos?\b|github|projects", low):
            try: reply=tool_github("repos", is_owner) + ("\n[MOCK]" if MOCK else "")
            except Exception: reply="GitHub connector unreachable right now."
            tool="github.repos"
        elif (m := re.match(r"(?:calc|calculate)\s+(.+)", low)):
            try: reply=tool_calc(m.group(1))
            except Exception: reply="I can do + - * / ** % — try: calc 0.15*240000"
            tool="calc"
        elif re.search(r"brief|my day|morning|status", low):
            loc, tzn = _local_now(me)
            open_tasks=[t["text"] for t in me["tasks"] if not t["done"]]
            nm = (me.get("identity") or {}).get("name")
            nm = _safe_text(nm) if nm else ""
            reply=(f"Your brief{', '+nm if nm else ''} — {loc.strftime('%A %H:%M')} {tzn}.\n"
                   f"• Wallet ₦{me['wallet']['balance']:,} (play seed, not real money)\n"
                   f"• Doors: coding {_doors_surface(me)['coding']['entries']} artifact(s) not executed; design {_doors_surface(me)['design']['entries']} spec(s) no image; money current {_doors_surface(me)['money']['current']} floor {_doors_surface(me)['money']['floor']:,}; health {_doors_surface(me)['health']['note']}; research {_doors_surface(me)['research']['status']}\n"
                   f"• Open tasks: {', '.join(open_tasks) if open_tasks else 'none'}\n"
                   f"• Reminders held: {len(me['reminders'])}\n"
                   f"• I remember {len(me['facts'])} fact(s) about you.\n"
                   f"• Next move: {_next_move(me)['text']}\n"
                   f"• Standing rules: {len(_rules_surface(me))} · receipts: {len(_receipt_strip(me))}\n"
                   "Ask 'weather in …', 'news', or 'my repos' to go deeper.")
            tool="briefing"
        elif re.match(r"(hi|hello|hey|yo)\b", low):
            name = _safe_text((me.get("identity") or {}).get(
                "name", ""))
            _es = _empty_state(me)
            reply=(f"Hey{' '+name if name else ''}. I'm Devon, living on this "
                   f"Sprite since {me['born']}. I remember {len(me['facts'])} fact(s) about "
                   "you. Say 'brief me' or 'help'."
                   + ((" Owner home recognized." if is_owner else
                       " Guest home — separate from the owner.")
                      if _es["is_new_home"] else "")
                   + ("" if name else " I don't know you yet — say "
                      "'start onboarding' (what's your name? city? timezone?) and I'll ask one thing at "
                      "a time (name/city/timezone…), or teach me "
                      "directly: 'my name is …'."))
            tool="greet"
        elif re.search(r"who are you|what are you|model|brain", low):
            reply=("I'm Devon, a personal agent living on a Fly Sprite. My memory, tasks, "
                   "journal and wallet persist on this Sprite's disk. Tools: GitHub via the "
                   "Sprites connector (credential never touches this box), weather, news, "
                   "calc, games, and I can birth missing tools. Honest bit: "
                   + ("my brain is wired (Gemini primary, Groq fallback) "
                      "and enabled; live is earned only by a fresh "
                      "signed provider receipt in your scope."
                      if _brain_enabled() else
                      "my brain is wired (Gemini primary, Groq "
                      "fallback) but not enabled yet — grants, caps "
                      "and DEVON_BRAIN=1 are operator steps, so "
                      "routing is deterministic + real tools and I "
                      "won't fake being an LLM."))
            tool="identity"
        elif re.match(r"help\b|what can you do", low):
            reply,tool = HELP, "help"
        elif me.get("onboard_pending"):
            # Bare answer LAST: every known router intent above wins,
            # so commands/writes/rules/birth are never hijacked.
            _f = me["onboard_pending"]; m = None
            _ans = msg.strip().rstrip(".!")
            if "?" in msg or len(_ans) > 60 or \
                    len(_ans.split()) > 6 or _ans.lower() in (
                        "yes", "no", "ok", "okay", "thanks",
                        "thank you"):
                reply = (f"Still onboarding — "
                         f"{_onboarding_surface(me)['next_question']} "
                         "Answer plainly (short), or 'skip' / "
                         "'stop onboarding'. Nothing stored.")
                tool = "onboarding.retry"
            elif _f == "timezone" and len(_ans.split()) != 1:
                reply = ("Timezone is one word like Africa/Lagos — "
                         "or 'skip'. Nothing stored.")
                tool = "onboarding.retry"
            else:
                _phrase = {"name": f"my name is {_ans}",
                           "city": f"i live in {_ans}",
                           "timezone": f"my timezone is {_ans}",
                           "language": f"my language is {_ans}",
                           "pronouns": f"my pronouns are {_ans}",
                           "currency": f"my currency is {_ans}"}[_f]
                ident = _learn_identity(me, _phrase)
                if ident and (ident[0] == "timezone-invalid" or
                              ident[0].endswith("-invalid")):
                    reply = (f"'{_ans}' isn't a {_f} I know — "
                             "try again or 'skip'. Still "
                             "onboarding; nothing stored.")
                    tool = "onboarding.retry"
                elif ident:
                    _add_receipt(me, "identity.learn",
                                 f"{_f} is {ident[2]}")
                    ob = _onboarding_surface(me, is_owner)
                    me["onboard_pending"] = ob["next_field"]
                    me["onboard_pending_at"] = int(time.time())
                    reply = (f"Locked in: your {_f} is {ident[2]} "
                             f"({ob['progress']} known)." +
                             (f" {ob['next_question']} "
                              f"(e.g. {ob['example']}) — or 'skip'."
                              if ob["next_field"] else
                              " Onboarding complete — say "
                              "'run my morning now'."))
                    tool = "onboarding.answer"
                else:
                    reply = ("I didn't store that. Answer plainly, "
                             "or say 'skip'.")
                    tool = "onboarding.retry"
        else:
            words={w for w in re.findall(r"[a-z]{4,}", low)}
            hits=[_fact_text(f) for f in _fact_list(me)
                  if words & set(re.findall(r"[a-z]{4,}", _fact_text(f).lower()))]
            if hits:
                reply="From my memory of you:\n"+"\n".join(
                    "• "+x for x in hits)
                tool="fallback"
            elif _brain_enabled() and not MOCK:
                # Unscripted ask, brain enabled: release the home
                # lock for the provider call (two-phase inside
                # brain_call), then reload fresh scope state so a
                # concurrent turn is never clobbered by stale me.
                _home_lock.release()
                try:
                    _out = _brain_call_scope(msg, scope, is_owner,
                                             confirmed=_confirmed)
                finally:
                    _home_lock.acquire()
                home = load_home()
                if not isinstance(home.get("scopes"), dict):
                    home["scopes"] = {}
                me = _sanitize_me(home["scopes"].get(scope)
                                  or _blank(), scope)
                home["scopes"][scope] = me
                if not me.get("born"): me["born"] = _stamp()
                reply, tool = _out["reply"], _out["tool"]
            else:
                reply=("I don't have a tool or memory for that yet — "
                       "and the brain is not enabled here (grants + "
                       "caps + DEVON_BRAIN=1 owed), so nothing was "
                       "executed or stored. Try: " +
                       " · ".join(_suggestions(me)[:5]) + ".")
                tool="fallback"
        shown = ("[secret-shaped message refused, not stored]"
                 if _secret_shaped(_orig) else
                 "[forget request — purged from memory]"
                 if tool == "memory.forget" and "Forgotten" in reply
                 else "[demo reset — guest home purged]"
                 if tool == "demo.reset"
                 else _orig)
        if _op_h and tool not in ("demo.reset",
                                  "demo.reset.confirm-required"):
            me["chat_ops"] = ([r for r in me.get("chat_ops") or []
                               if r.get("h") != _op_h] +
                              [{"h": _op_h, "mh": _msg_h,
                                "reply": _safe_text(reply)[:2000],
                                "tool": tool}])[-64:]
        me["chat"]=(me["chat"]+[{"t":_stamp(),"you":shown,"devon":reply,"tool":tool}])[-100:]
        save_home(home)
        state={"scope":"owner" if is_owner else "guest","since":me["born"],
               "session":_signed_session(scope),
               "identity":_safe_identity(me.get("identity",{})),
               "facts":[_safe_text(_fact_text(f)) for f in _fact_list(me)],
               "memory":_memory_surface(me),"notes":_safe_rows(me["notes"][-5:]),
               "tasks":_safe_rows(me["tasks"]),"reminders":_safe_rows(me["reminders"][-5:]),
               "journal":_safe_rows(me["journal"][-5:]),"wallet":me["wallet"]["balance"],
               "rules":_rules_surface(me),"receipts":_receipt_strip(me),
               "tools":_tools_surface(me),"proof":_proof_drawer(me),
               "onboarding":_onboarding_surface(me, is_owner),
               "empty_state":_empty_state(me),
               "suggestions":_suggestions(me),
               "judge_run":_judge_run(me, is_owner),
            "demo_script":_demo_script(me, is_owner),
            "rehearsal":_rehearsal_surface(me, is_owner),
            "operator":_operator_surface(me, is_owner),
               "brain":_brain_surface(me),
               "submission":_submission_surface(me, is_owner),
               "entry":_entry_surface(me, is_owner),
               "evidence":_evidence_surface(me, is_owner),"doors":_doors_surface(me),
               "seed":_seed_surface(me),
               "today":_today_board(me),
               "key_rejected": bool(owner_key) and not is_owner,
               "model_key":MODEL_KEY,"mock":MOCK}
        return {"reply":reply,"tool":tool,"state":state}
def personal_state(session="", owner_key=""):
    scope,is_owner=scope_of(session,owner_key)
    with _home_lock:
        _h = load_home()
        _sc = _h.get("scopes") if isinstance(_h.get("scopes"), dict) else {}
        me=_sanitize_me(_sc.get(scope) or _blank(), scope)
    return {"scope":"owner" if is_owner else "guest","since":me.get("born",""),
            "session":_signed_session(scope),
            "identity":_safe_identity(me.get("identity",{})),
            "facts":[_safe_text(_fact_text(f)) for f in _fact_list(me)],
            "memory":_memory_surface(me),
            "tasks":_safe_rows(me["tasks"]),"notes":_safe_rows(me["notes"][-5:]),
            "reminders":_safe_rows(me["reminders"][-5:]),"journal":_safe_rows(me["journal"][-5:]),
            "wallet":me["wallet"]["balance"],"chat":_safe_chat(me["chat"][-20:]),
            "rules":_rules_surface(me),"receipts":_receipt_strip(me),
            "tools":_tools_surface(me),"proof":_proof_drawer(me),
            "onboarding":_onboarding_surface(me, is_owner),
            "empty_state":_empty_state(me),
            "suggestions":_suggestions(me),
            "judge_run":_judge_run(me, is_owner),
            "demo_script":_demo_script(me, is_owner),
            "rehearsal":_rehearsal_surface(me, is_owner),
            "operator":_operator_surface(me, is_owner),
               "brain":_brain_surface(me),
               "submission":_submission_surface(me, is_owner),
               "entry":_entry_surface(me, is_owner),
               "evidence":_evidence_surface(me, is_owner),"doors":_doors_surface(me),
            "seed":_seed_surface(me),
            "today":_today_board(me),
            "key_rejected": bool(owner_key) and not is_owner,
            "model_key":MODEL_KEY,"mock":MOCK}



HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Devon — personal agent living on a Fly Sprite: chat, today board, receipts, proof.">
<meta name="theme-color" content="#0a0618">
<title>Devon — your personal agent, living on a Sprite</title>
<style>
*{box-sizing:border-box}:root{--vio:#8b5cf6;--pink:#ec4899;--cyan:#22d3ee;--lime:#a3e635;--amber:#fbbf24}
body{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#f5f3ff;background:#0a0618;min-height:100vh}
.aurora{position:fixed;inset:-20%;z-index:-2;background:radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.55),transparent 60%),radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.45),transparent 60%),radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.35),transparent 60%),radial-gradient(500px 400px at 90% 80%,rgba(163,230,53,.25),transparent 60%),#0a0618;animation:drift 18s ease-in-out infinite alternate}
@keyframes drift{to{transform:translate(3%,-2%) scale(1.06) rotate(2deg)}}
.gridbg{position:fixed;inset:0;z-index:-1;background-image:radial-gradient(rgba(255,255,255,.13) 1px,transparent 1px);background-size:26px 26px;mask-image:radial-gradient(ellipse 80% 60% at 50% 0%,#000 40%,transparent 100%)}
.wrap{max-width:1180px;margin:0 auto;padding:22px 18px 40px}
nav{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:10px 18px;border:1px solid rgba(255,255,255,.16);border-radius:99px;background:rgba(255,255,255,.06);backdrop-filter:blur(14px)}
.logo{font-weight:900;letter-spacing:-.02em}.logo i{display:inline-block;width:12px;height:12px;border-radius:4px;background:linear-gradient(135deg,var(--vio),var(--pink),var(--amber));margin-right:8px;animation:spin 6s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.live{font-size:13px;color:#bef264}.live:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#a3e635;margin-right:7px;animation:pulse 1.6s infinite}
@keyframes pulse{50%{opacity:.25;transform:scale(1.5)}}
.hero{text-align:center;padding:38px 0 8px}
.eyebrow{display:inline-block;padding:6px 14px;border-radius:99px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);font-size:13px;color:#ddd6fe}
h1{font-size:clamp(36px,6.5vw,68px);line-height:1.02;letter-spacing:-.04em;margin:18px 0 10px;font-weight:900}
.grad{background:linear-gradient(90deg,var(--cyan),var(--vio),var(--pink),var(--amber),var(--lime));background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shine 7s linear infinite}
@keyframes shine{to{background-position:300% 0}}
.sub{max-width:720px;margin:0 auto;color:#c4b5fd;font-size:17px;line-height:1.6}
.layout{display:grid;grid-template-columns:1.7fr 1fr;gap:16px;margin-top:26px}
@media(max-width:880px){.layout{grid-template-columns:1fr}}
.card{border-radius:24px;padding:20px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(14px)}
.card h2{font-size:12px;text-transform:uppercase;letter-spacing:.16em;margin:0 0 12px;color:#c4b5fd}
#chat{height:430px;overflow-y:auto;display:flex;flex-direction:column;gap:10px;padding-right:4px}
.msg{max-width:86%;padding:12px 15px;border-radius:18px;line-height:1.55;white-space:pre-wrap;word-break:break-word;animation:rise .35s both}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
.you{align-self:flex-end;background:linear-gradient(135deg,#6d28d9,#be185d);border-bottom-right-radius:6px}
.devon{align-self:flex-start;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.14);border-bottom-left-radius:6px}
.tool{font-size:11px;color:#a5b4fc;margin-top:6px;font-family:ui-monospace,monospace}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}
.chip{font-size:13px;padding:8px 13px;border-radius:99px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.07);color:#ede9fe;cursor:pointer}
.chip:hover{border-color:var(--pink)}
.bar{display:flex;gap:10px;flex-wrap:wrap}
input{min-width:0;font:inherit;font-size:16px;padding:14px 16px;border-radius:14px;border:1px solid rgba(255,255,255,.18);background:rgba(10,6,24,.55);color:#fff}
#q{flex:1 1 280px}#k{flex:0 1 170px;font-size:14px}
button{font:inherit;font-size:16px;padding:14px 20px;border-radius:14px;border:0;background:linear-gradient(135deg,#6d28d9,#be185d);color:#fff;font-weight:800;cursor:pointer;box-shadow:0 10px 34px rgba(236,72,153,.4)}
button:hover{transform:translateY(-1px)}
.side{display:flex;flex-direction:column;gap:16px}
.item{overflow-wrap:anywhere;padding:8px 0;border-bottom:1px solid rgba(255,255,255,.09);font-size:14px;line-height:1.5}
.item:last-child{border:0}.muted{color:#b8aede;font-size:13px}
.big{font-size:32px;font-weight:900;letter-spacing:-.03em}
.pill{display:inline-block;padding:3px 10px;border-radius:99px;font-size:12px;font-weight:800;background:rgba(163,230,53,.18);color:#bef264}
.pill.warn{background:rgba(251,191,36,.18);color:#fcd34d}
a{color:#67e8f9}
:focus-visible{outline:3px solid var(--cyan);outline-offset:2px;border-radius:8px}
button,.chip,input,select{min-height:44px}
.chip{display:inline-flex;align-items:center}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.skip{position:absolute;left:12px;top:-60px;z-index:9;background:#1e1145;color:#fff;padding:12px 16px;border-radius:12px}
.skip:focus{top:12px}
label{font-size:13px;color:#ddd6fe;display:block;margin-bottom:6px}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
@media(max-width:640px){.wrap{padding:12px 10px 28px}.hero{padding:18px 0 4px}h1{font-size:32px}.sub{font-size:15px}
#chat{height:38dvh;min-height:220px}.card{padding:14px;border-radius:18px}.layout{margin-top:14px;gap:12px}
.composer{position:sticky;bottom:0;background:rgba(10,6,24,.92);padding:8px 0;z-index:2}
.sub,.eyebrow{display:none}.chips{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px}.chip{flex:0 0 auto}
#q{flex:1 1 100%}#k{flex:1 1 55%;font-size:16px}#send{flex:1 1 35%}
nav{border-radius:20px}.msg{max-width:94%}button{padding:12px 14px}}
</style></head><body>
<a class="skip" href="#q">Skip to chat input</a>
<div class="aurora" aria-hidden="true"></div><div class="gridbg" aria-hidden="true"></div>
<div class="wrap">
<nav aria-label="Devon status"><span class="logo"><i></i>DEVON</span><span class="live">living on a Fly Sprite · GitHub connector · memory on disk</span></nav>
<header class="hero">
<span class="eyebrow">Fly Hack-mas · a personal agent that lives here</span>
<h1>Hi, I'm Devon.<br><span class="grad">I do your day.</span></h1>
<p class="sub">Give me a messy ask — I plan, execute, show a receipt you can undo,
remember your corrections as standing rules, and surface your next move.
Memory underneath, never the pitch. Honest brain named below.</p>
</header>
<main class="layout" id="main">
<section class="card" aria-labelledby="h-chat">
<h2 id="h-chat">Talk to Devon</h2>
<div id="chat" role="log" aria-label="Conversation with Devon" tabindex="0"></div>
<div class="chips" id="chips" role="group" aria-label="Suggested messages"></div>
<div class="bar composer">
<label class="sr" for="q">Message Devon</label><input id="q" tabindex="-1" placeholder="remember that… / brief me / my repos / weather in Ikere-Ekiti" autocomplete="off">
<label class="sr" for="k">Owner key (optional)</label><input id="k" type="password" placeholder="owner key" autocomplete="off">
<button id="send" type="button">Send →</button>
</div>
<p class="muted">Owner key unlocks the owner home; without it you get your own guest home — separate, never the owner's.</p>
<p class="muted" id="brain"></p>
</section>
<aside class="side">
<section class="card" aria-labelledby="h-judge"><h2 id="h-judge">Judge first-run</h2><div id="demobanner"></div><div id="judge"></div>
<div class="bar" style="margin-top:10px"><button onclick="freshDemo()">Fresh guest demo (?demo=1)</button><button onclick="resetDemo()">Reset my demo</button><button onclick="exitDemo()">Exit demo</button></div>
<div id="judgeout" class="muted" style="margin-top:10px" role="status" aria-live="polite"></div>
<div id="script"></div></section>
<section class="card" aria-labelledby="h-onboard"><h2 id="h-onboard">Getting set up</h2><div id="onboard"></div></section>
<section class="card" aria-labelledby="h-today"><h2 id="h-today">Today board</h2><div id="today"></div></section>
<section class="card" aria-labelledby="h-receipts"><h2 id="h-receipts">Receipt strip</h2><div id="receipts"></div></section>
<section class="card" aria-labelledby="h-proof"><h2 id="h-proof">Proof drawer</h2><div id="proof"></div><div class="bar" style="margin-top:10px"><button onclick="proofGo()">Re-verify</button><button onclick="proofGo()">Tamper test</button></div><div id="proofout" class="muted" style="margin-top:10px" role="status" aria-live="polite"></div></section>
<section class="card" aria-labelledby="h-tools"><h2 id="h-tools">Born tools</h2><div id="tools"></div></section>
<section class="card" aria-labelledby="h-facts"><h2 id="h-facts">What Devon remembers</h2><div id="facts"></div></section>
<section class="card" aria-labelledby="h-tasks"><h2 id="h-tasks">Tasks &amp; reminders</h2><div id="tasks"></div></section>
<section class="card" aria-labelledby="h-wallet"><h2 id="h-wallet">Wallet</h2><div class="big" id="wallet">₦—</div>
<p class="muted">Starts at ₦2,500 seeded play credits (seed, not earned, not real money). Say <b>daily</b> to claim ₦2,500 · <b>slots 500</b> to play</p></section>
<section class="card" aria-labelledby="h-journal"><h2 id="h-journal">Journal</h2><div id="journal"></div></section>
<section class="card" aria-labelledby="h-sabotage"><h2 id="h-sabotage">Judge sabotage</h2>
<p class="muted">One of my tools: I seal an artifact, you sabotage it
(tamper_vault / forge_manifest / flip_byte…), I catch + repair + re-execute.</p>
<div class="bar"><label class="sr" for="jcontent">Sabotage artifact content</label><input id="jcontent" value="judge artifact alpha beta" style="flex:1 1 140px">
<label class="sr" for="jmode">Sabotage mode</label><select id="jmode" style="font:inherit;padding:12px;border-radius:14px;background:rgba(10,6,24,.55);color:#fff;border:1px solid rgba(255,255,255,.18)">
<option>flip_byte</option><option>truncate</option><option>swap</option><option>delete</option>
<option>forge_manifest</option><option>replay_receipt</option><option>tamper_vault</option></select>
<button onclick="judgeGo()">Sabotage</button></div><div id="jout" class="muted" style="margin-top:10px" role="status" aria-live="polite"></div></section>
</aside>
</main>
</div>
<script>
const esc=s=>String(s??"").replace(/[&<>\"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let sid=localStorage.getItem("devon-sid")||"";
const demoMode=sessionStorage.getItem("devon-demo")==="1"||new URLSearchParams(location.search).get("demo")==="1";
if(new URLSearchParams(location.search).get("demo")==="1"){sid="";localStorage.removeItem("devon-sid");sessionStorage.setItem("devon-demo","1");history.replaceState(null,"",location.pathname)}
function freshDemo(){localStorage.removeItem("devon-sid");sessionStorage.setItem("devon-demo","1");location.href=location.pathname+"?demo=1"}
function exitDemo(){sessionStorage.removeItem("devon-demo");location.href=location.pathname}
async function resetDemo(){const o=document.getElementById("judgeout");
 if(!confirm("Reset this guest demo home? Owner home is untouched."))return;
 o.textContent="Resetting guest home…";
 try{const headers={"content-type":"application/json"};if(k.value&&!demoMode)headers["x-devon-owner-key"]=k.value;
  const r=await fetch("/api/demo/reset",{method:"POST",headers,body:JSON.stringify({session:sid,confirm:"reset-my-demo"})});
  const d=await r.json();if(d.error)throw new Error(d.error+" — "+(d.honest||""));
  chatEl.innerHTML="";render(d.state);o.textContent=d.honest+((d.residue||[]).length?" Residue: "+d.residue.join(", "):"");
  add("Guest demo reset — fresh home, nothing seeded but 2500 wallet play credits. Say 'judge run'.","devon","demo.reset");
 }catch(e){o.textContent="Reset refused: "+e.message}}
const chatEl=document.getElementById("chat"),q=document.getElementById("q"),k=document.getElementById("k");
k.value=demoMode?"":(sessionStorage.getItem("devon-owner")||"");if(demoMode)k.disabled=true;
function add(text,who,tool){const d=document.createElement("div");d.className="msg "+who;
 d.innerHTML=esc(text).replace(/(https?:\/\/[^\s]+)/g,'<a href="$1" target="_blank" rel="noopener">$1</a>')
 +(tool?'<div class="tool">tool: '+esc(tool)+'</div>':"");
 chatEl.appendChild(d);chatEl.scrollTop=chatEl.scrollHeight}
function render(st){if(!st)return;
 if(st.session&&st.session!==sid){sid=st.session;localStorage.setItem("devon-sid",sid)}
 const mem=st.memory||{identity:[],facts:(st.facts||[]).map(t=>({text:t,since:""})),history:[]};
 document.getElementById("facts").innerHTML=((mem.identity.length||mem.facts.length)?
  mem.identity.map(r=>'<div class="item">• '+esc(r.field)+': '+esc(r.value)+(r.since?'<div class="muted">since '+esc(r.since)+' · you taught me</div>':"")+'</div>').join("")+
  mem.facts.map(r=>'<div class="item">• '+esc(r.text)+(r.since?'<div class="muted">since '+esc(r.since)+' · you taught me</div>':'<div class="muted">taught before provenance stamps</div>')+'</div>').join("")+
  (mem.history.length?'<div class="item muted">changed: '+mem.history.slice(-3).map(x=>esc(x.field)+" "+esc(x.was)+" → "+esc(x.now)).join(" · ")+'</div>':"")
  :'<div class="item muted">Nothing yet — say "remember that …"</div>')
  +'<div class="item muted">scope: '+esc(st.scope)+(st.since?' · home since '+esc(st.since):"")+'</div>';
 const open=(st.tasks||[]).map((t,i)=>'<div class="item">'+(i+1)+'. '+(t.done?"✔":"○")+" "+esc(t.text)+'</div>').join("");
 const rem=(st.reminders||[]).map(r=>'<div class="item">⏰ '+esc(r.text)+'</div>').join("");
 document.getElementById("tasks").innerHTML=(open+rem)||'<div class="item muted">No tasks yet — "add task: …"</div>';
 const td=st.today||{};
 document.getElementById("today").innerHTML=
  '<div class="item"><b>Next move:</b> '+esc((td.next_move||{}).text||"—")+
  '<div class="muted">'+esc((td.next_move||{}).why||"")+'</div></div>'+
  '<div class="item muted">'+esc(td.date||"")+' '+esc(td.time||"")+' '+esc(td.timezone||"")+
  ' · open tasks '+(td.open_task_count??0)+' · rules '+((td.rules||[]).length)+'</div>'+
  ((td.rules||[]).map(r=>'<div class="item">⚖ '+esc(r.text)+'</div>').join(""))+
  '<div class="item muted">proactive: '+esc((td.proactive||{}).honest||"automation hook")+
  ' · brain: '+esc((td.brain||{}).mode||"")+
  '<div class="item muted">doors: research '+esc(((td.doors||{}).research||{}).status||"")+' · money current '+esc(((td.doors||{}).money||{}).current)+' floor '+esc(((td.doors||{}).money||{}).floor)+' seed excluded · health '+esc(((td.doors||{}).health||{}).note||"")+' · due '+esc((((td.doors||{}).life||{}).due_reminders||[]).length)+'</div>'+
  ' · connector: '+esc((td.connector||{}).status||"")+' (fresh call not proven)</div>';
 document.getElementById("receipts").innerHTML=((st.receipts||[]).slice().reverse().map(r=>
  '<div class="item">🧾 '+esc(r.action)+' — '+esc(r.detail)+
  '<div class="muted">'+esc(r.t)+' · #'+esc(r.hash)+(r.undoable?' · say "undo"':"")+'</div></div>').join("")
  ||'<div class="item muted">No receipts yet — add a task.</div>');
 document.getElementById("tools").innerHTML=((st.tools||[]).map(t=>
  '<div class="item">🛠 '+esc(t.slug)+' — '+esc(t.desc)+
  '<div class="muted">test '+esc(t.test)+' · uses '+esc(t.uses)+
  ' · data '+esc(t.data_source||"—")+' · sha '+esc(t.code_sha256)+
  ' · say "run tool '+esc(t.slug)+'"</div></div>').join("")
  ||'<div class="item muted">None yet — "birth a tool that flags stale repos"</div>');
 const pf=st.proof||{};
 document.getElementById("proof").innerHTML=
  '<div class="item">build '+esc((pf.build||{}).build_sha||"unstamped")+
  ' · exact '+esc((pf.build||{}).build_exact)+
  '<div class="muted">live_walk compares full-40 to main</div></div>'+
  '<div class="item">receipts '+esc((pf.receipts||{}).count??0)+
  ' · chain_valid '+esc((pf.receipts||{}).chain_valid)+
  ' · head #'+esc((pf.receipts||{}).head_hash||"—")+'</div>'+
  '<div class="item muted">brain '+esc((pf.brain||{}).mode||"")+
  ' · connector '+esc((pf.connector||{}).status||"")+
  ' fresh '+esc((pf.connector||{}).fresh_call_proven)+'</div>'+
  '<div class="item muted">keys: '+esc((pf.keys||{}).github_credential||"")+
  ' · values shown: false</div>'+
  '<div class="item">demo ready: '+esc(pf.demo_ready)+
  ((pf.blockers||[]).length?'<div class="muted">blockers: '+esc(pf.blockers.join(", "))+'</div>':"")+'</div>';
 const ob=st.onboarding||{};
 document.getElementById("onboard").innerHTML=
  '<div class="item">'+(ob.complete?(ob.known&&ob.known.length?"Set up ✓ ":"Onboarding skipped "):"Onboarding ")+esc(ob.progress||"")+
  (ob.next_question?'<div class="muted">Next: '+esc(ob.next_question)+' (e.g. '+esc(ob.example||"")+')</div>':"")+
  '<div class="muted">'+esc(ob.honest||"")+'</div></div>'+
  ((st.empty_state||{}).is_new_home?'<div class="item muted">New home — nothing stored yet. Start onboarding or give me a task; receipts will appear as I execute.</div>':"");
 const jr=st.judge_run||{};
 document.getElementById("demobanner").innerHTML=demoMode?'<div class="item muted">Demo mode: fresh guest home; owner key ignored (not deleted) until Exit demo. Previous guest home is orphaned, not purged — reset first to purge it.</div>':"";
 document.getElementById("judge").innerHTML=
  '<div class="item">Progress '+esc(jr.progress||"0/5")+' earned in this '+esc(jr.scope||"guest")+' home'+
  (jr.next_step?'<div class="muted">Next: say "'+esc(jr.next_step.phrase)+'"</div>':'<div class="muted">All beats earned here — show proof</div>')+'</div>'+
  ((jr.steps||[]).map((x,i)=>'<div class="item">'+(x.done?"✔ done":"○ not done")+' '+(i+1)+'. '+esc(x.label)+'<div class="muted">'+esc(x.evidence)+'</div></div>').join(""))+
  '<div class="item muted">Seed honesty: no identity/fact/task/rule/tool/receipt seeded; wallet starts 2500 seeded play credits. Examples are examples.</div>';
 const ds=st.demo_script||{};
 document.getElementById("script").innerHTML=ds.beats?'<ol style="margin:0;padding-left:20px"><div class="item"><b>60s demo script</b> <span class="muted">(plan, not proof; demo_ready='+esc(ds.demo_ready)+')</span></div>'+ds.beats.map(b=>'<li class="item">'+esc(b.t)+' say \u201c'+esc(b.say)+'\u201d<div class="muted">show: '+esc(b.show)+' · fallback: '+esc(b.fallback)+'</div></li>').join("")+'<div class="item muted">'+esc(ds.honest||"")+'</div></ol>':"";
 if(st.suggestions&&st.suggestions.length)renderChips(st.suggestions);
 document.getElementById("wallet").textContent="₦"+Number(st.wallet||0).toLocaleString();
 document.getElementById("journal").innerHTML=(st.journal&&st.journal.length?st.journal.map(j=>'<div class="item">'+esc(j.text)+'<div class="muted">'+esc(j.t)+'</div></div>').join(""):'<div class="item muted">Empty — "journal: …"</div>');
 document.getElementById("brain").innerHTML=st.mock?'<span class="pill warn">MOCK MODE</span>'
  :(st.model_key?'<span class="pill">model key configured</span>'
   :'<span class="pill warn">honest brain: deterministic routing + real tools — no model key on this Sprite</span>');
}
function renderChips(list){const c=document.getElementById("chips");c.innerHTML="";
 list.forEach(t=>{const b=document.createElement("button");b.className="chip";
  const write=/^(add task|birth|no —|remind|note|journal|never|run my morning|start onboarding)/.test(t);
  b.textContent=t+(write?" ✎":"");b.title=write?"Fills the box — review, then Send":"One-tap action";b.setAttribute("aria-label",t+(write?" (fills the box for review)":""));
  b.onclick=()=>{if(sending)return;if(write){q.value=t;q.focus()}else send(t)};
  c.appendChild(b)})}
let sending=false,sentOnce=false,pendingOp=null;
async function send(text){const msg=(text||q.value).trim();if(!msg||sending)return;
 sending=true;sentOnce=true;const btn=document.getElementById("send");btn.disabled=true;
 document.querySelectorAll(".chip").forEach(b=>b.disabled=true);
 if(!pendingOp||pendingOp.msg!==msg)pendingOp={msg:msg,id:"op-"+Date.now()+"-"+Math.random().toString(36).slice(2,10)};
 q.value="";add(msg,"you");if(!demoMode)sessionStorage.setItem("devon-owner",k.value);
 try{const headers={"content-type":"application/json"};if(k.value&&!demoMode)headers["x-devon-owner-key"]=k.value;
  const ctl=new AbortController();const timer=setTimeout(()=>ctl.abort(),45000);
  const r=await fetch("/api/chat",{method:"POST",headers,signal:ctl.signal,body:JSON.stringify({message:msg,session:sid,op_id:pendingOp.id})});
  clearTimeout(timer);
  const d=await r.json();if(d.error)throw new Error(d.error);
  pendingOp=null;add(d.reply,"devon",d.tool);render(d.state);
 }catch(e){if(!q.value)q.value=msg;add("I hit a wall ("+(e.name==="AbortError"?"timed out after 45s — cold Sprite? It may still have landed":""+e.message)+"). Retry uses the same idempotency key, so it won't execute twice.","devon","error")}
 finally{sending=false;btn.disabled=false;document.querySelectorAll(".chip").forEach(b=>b.disabled=false);q.focus()}}
let proofBusy=false;async function proofGo(){if(proofBusy)return;proofBusy=true;const o=document.getElementById("proofout");
 o.textContent="Verifying chain, flipping a copy…";
 try{const headers={"content-type":"application/json"};if(k.value&&!demoMode)headers["x-devon-owner-key"]=k.value;
  const r=await fetch("/api/proof",{method:"POST",headers,body:JSON.stringify({session:sid})});
  const d=await r.json();
  o.textContent="chain_valid="+d.proof.receipts.chain_valid+
   " · tamper caught="+d.tamper_demo.caught+
   " · demo_ready="+d.proof.demo_ready+
   ((d.proof.blockers||[]).length?" · blockers: "+d.proof.blockers.join(", "):"");
 }catch(e){o.textContent="Failed: "+e.message}finally{proofBusy=false}}
let judgeBusy=false;async function judgeGo(){if(judgeBusy)return;judgeBusy=true;try{await judgeGoInner()}finally{judgeBusy=false}}
async function judgeGoInner(){const jout=document.getElementById("jout");
 jout.textContent="Sealing, sabotaging, checking…";
 try{const r=await fetch("/api/judge",{method:"POST",headers:{"content-type":"application/json"},
  body:JSON.stringify({action:"judge",mode:document.getElementById("jmode").value,
  content:document.getElementById("jcontent").value,name:"judge-demo",op_id:"ui-"+Date.now()})});
  const d=await r.json();
  jout.textContent=(d.caught?"Caught ✓":"NOT caught ✗")+" · "+d.mode+" · findings: "
   +((d.findings||[]).join(", ")||"none")+" · "+(d.repaired?"repaired from vault":"repair refused")
   +" · reexecute identical: "+d.identical+" · "+d.total_latency_ms+"ms";
 }catch(e){jout.textContent="Failed: "+e.message}}
document.getElementById("send").onclick=()=>send();
q.addEventListener("keydown",e=>{if(e.key==="Enter")send()});
renderChips(["start onboarding","run my morning now","add task: ship the fix",
 "no — rent is the 3rd, and never comment without asking",
 "birth a tool that flags stale repos","show proof","brief me","help"]);
(async()=>{try{const headers={};if(k.value&&!demoMode)headers["x-devon-owner-key"]=k.value;
 const r=await fetch("/api/state?session="+encodeURIComponent(sid),{headers});
 const st=await r.json();if(sentOnce)return;render(st);
 (st.chat||[]).slice(-8).forEach(c=>{add(c.you,"you");add(c.devon,"devon",c.tool)});
 if(!st.chat||!st.chat.length)add(((st.empty_state||{}).is_new_home
   ?"Hey, I'm Devon — I do your day from this Sprite. Fresh guest home, nothing seeded but 2500 wallet play credits: say 'judge run' for the guided beats, 'start onboarding', or just give me a task."
   :"Hey, I'm Devon — I do your day from this Sprite. Say 'run my morning now', give me a task, or correct me: 'no — rent is the 3rd, and never comment without asking'."),"devon","greet");
}catch(e){add("Waking up on the Sprite… try again in a few seconds.","devon","wake")}})();
</script></body></html>
"""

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
            self._json(200, {"ok": True, "mock": MOCK, **build_stamp(),
                             "sprite": sprite_name(),
                             "owner_key_configured": bool(OWNER_KEY),
                             "personal": True, "model_key": MODEL_KEY,
                             "memory": "provenance-v1", "day": "today-board-v35-doors20",
                             "judge_run": "judge-run-v1",
                             "demo_script": "demo-script-v1",
                             "rehearsal": "rehearsal-recorder-v1",
                             "operator": "operator-runbook-v2-brain-stage",
                             "submission": "submission-rehearsal-v2-brain-stage",
                             "entry": "entry-readiness-v1",
                             "brain_fallback":
                                 "brain-fallback-measurement-v1",
                             "brain_chain": ["gemini", "groq"],
                             "brain_operator":
                                 "brain-operator-stage-v1",
                             "evidence_bundle":
                                 "evidence-bundle-v1",
                             "doors":
                                 "doors-v20-coding-design-research-money-health-life",
                             "a11y": "mobile-a11y-v1",
                             "seed": "seed-honesty-v1",
                             "onboarding": "onboarding_v1",
                             "automation": "automation-wake-v1",
                             "automation_configured": _automation_configured(),
                             "brain_contract": BRAIN_CONTRACT["version"],
                             "proof": "proof-drawer-v1",
                             "brain": ("brain_wired_enabled"
                                       if _brain_enabled() else
                                       "brain_wired_not_enabled"),
                             "brain_runtime": "brain-runtime-v1",
                             "brain_enabled": _brain_enabled(),
                             "brain_live": bool(
                                 BRAIN_CONTRACT.get("live")),
                             "connector": connector_status(),
                             "connector_fresh_at": (
                                 _connector_fresh_at
                                 if not MOCK else ""),
                             "connector_fresh": _connector_fresh()})
        elif path == "/api/judge":
            q = {k: v[0] for k, v in
                 urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
            try: self._json(200, judge_api(q, write=False))
            except ValueError as e: self._json(400, {"error": str(e)})
        elif path == "/api/state":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            self._json(200, personal_state((qs.get("session") or [""])[0],
                       self.headers.get("x-devon-owner-key", "")))
        elif path == "/api/proof":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            self._json(200, proof_api((qs.get("session") or [""])[0],
                       self.headers.get("x-devon-owner-key", "")))
        elif path == "/api/automation/wake":
            self._json(405, {"error": "automation_post_only"})
        elif path == "/api/demo/reset":
            self._json(405, {"error": "demo_reset_post_only"})
        elif path == "/api/catalog":
            self._json(200, {"catalog": [],
                             "registry": sorted(REGISTRY),
                             "note": "born tools are per-scope on disk; "
                                     "no global catalog"})
        elif path == "/api/preflight":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            try: self._json(200, video_preflight(
                (qs.get("expected_build") or [None])[0]))
            except ValueError as e: self._json(400, {"error": str(e)})
        elif path == "/api/submission-packet":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            q = {k: v[0] for k, v in qs.items()}
            try: self._json(200, submission_packet(
                q.get("expected_build"),
                {"title": q.get("title"), "description": q.get("description"),
                 "repo": q.get("repo"), "video_url": q.get("video_url")}))
            except ValueError as e: self._json(400, {"error": str(e)})
        elif path == "/api/redesign-gate":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            q = {k: v[0] for k, v in qs.items()}
            try: self._json(200, redesign_gate(
                q.get("expected_build"),
                {"title": q.get("title"), "description": q.get("description"),
                 "repo": q.get("repo"), "video_url": q.get("video_url")},
                {"name": q.get("source_name"), "url": q.get("source_url"),
                 "license": q.get("source_license")},
                q.get("checklist", "").split(",") if q.get("checklist") else None,
                q.get("taps", "").split(",") if q.get("taps") else None))
            except ValueError as e: self._json(400, {"error": str(e)})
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
            if path == "/api/chat":
                self._json(200, chat(d.get("message", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("op_id", "")))
            elif path == "/api/run":
                self._json(200, run(d.get("request", ""),
                                    d.get("audience", "public"),
                                    self.headers.get("x-devon-owner-key", "")))
            elif path == "/api/judge":
                self._json(200, judge_api(d, write=True))
            elif path == "/api/repair":
                self._json(200, sabotage_repair(d.get("bundle", d)))
            elif path == "/api/proof":
                self._json(200, proof_api(d.get("session", ""),
                           self.headers.get("x-devon-owner-key", "")))
            elif path == "/api/automation/wake":
                _code, _payload = automation_wake_api(
                    self.headers.get("x-devon-automation-key", ""),
                    d.get("nonce") or self.headers.get("idempotency-key", ""),
                    d.get("session") if "session" in d else
                    (urllib.parse.parse_qs(
                        urllib.parse.urlsplit(self.path).query)
                     .get("session") or [None])[0])
                self._json(_code, _payload)
            elif path == "/api/demo/reset":
                _code, _payload = demo_reset_api(
                    d.get("session", ""),
                    self.headers.get("x-devon-owner-key", ""),
                    d.get("confirm", ""))
                self._json(_code, _payload)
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
