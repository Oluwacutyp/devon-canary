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
import base64, copy, gzip, hashlib, hmac, json, os, re, secrets, subprocess, sys, tempfile, threading, time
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
_RECEIPT_KEY_ENV = os.environ.get("DEVON_RECEIPT_KEY") or ""
_RECEIPT_KEY = (_RECEIPT_KEY_ENV or secrets.token_hex(32)).encode("utf-8")
def _receipt_key_strong():
    k = _RECEIPT_KEY_ENV
    return len(k.encode("utf-8")) >= 32 and len(set(k)) >= 8 and k.strip() == k and bool(k.strip())
# Identity key for home_id/scope_id + guest session sig: always a
# random key persisted in HOME_FILE (see _home_key), never the
# receipt key and never OWNER_KEY: client-visible HMACs would
# otherwise become an offline dictionary oracle for a human-chosen
# key, and receipt-key rotation would rotate identity too.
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

def connector_status():
    if MOCK: return "mock"
    return "gateway-cached" if _gateway else "not-yet-discovered"

# ---- Connector resilience: circuit breaker + transient retry + stats --
# Every external dependency (GitHub/Groq/weather/news/research/fetch)
# goes through one gate: failures are counted, a dead connector opens
# its circuit instead of stalling every request, half-open probe after
# cooldown, cached gateways invalidated on failure so rediscovery runs.
_CONNECTORS = ("github", "groq", "weather", "news", "research", "fetch")
_connectors = {}
_connectors_lock = threading.Lock()
_CIRCUIT_FAILS = 3
_CIRCUIT_COOLDOWN = 60.0
def _connector_reset():
    with _connectors_lock:
        _connectors.clear()
        for n in _CONNECTORS:
            _connectors[n] = {"state": "closed", "failures": 0,
                              "successes": 0, "attempts": 0,
                              "opened_at": 0.0, "last_error": "",
                              "last_ok_at": 0.0, "latency_ms": None}
_connector_reset()
def _connector_call(name, fn, retries=1, backoff=0.4):
    """Run fn through connector `name`'s circuit. Transient errors
    (timeout/connection/5xx/429) retry with backoff; other errors fail
    fast. Open circuit refuses by name until cooldown, then one probe."""
    row = _connectors.setdefault(name, {"state": "closed", "failures": 0,
        "successes": 0, "attempts": 0, "opened_at": 0.0,
        "last_error": "", "last_ok_at": 0.0, "latency_ms": None})
    with _connectors_lock:
        if row["state"] == "open":
            if time.time() - row["opened_at"] < _CIRCUIT_COOLDOWN:
                raise ValueError(f"{name} connector circuit open — "
                                 "cooling down, try again shortly")
            row["state"] = "half-open"
    last = None
    for attempt in range(retries + 1):
        t0 = time.time()
        with _connectors_lock: row["attempts"] += 1
        try:
            out = fn()
        except Exception as e:
            last = e
            code = getattr(e, "code", None)
            # Only real dependency ill-health counts: timeout/conn,
            # 429, 5xx. Guard refusals (ValueError), 404/422 etc. are
            # caller/shape errors — counting them lets any guest open
            # the circuit for everyone.
            transient = not isinstance(e, ValueError) and (
                code is None or code in (429, 500, 502, 503, 504))
            if transient:
                with _connectors_lock:
                    row["failures"] += 1
                    row["last_error"] = type(e).__name__ + \
                        (f":{code}" if code else "")
                    if row["failures"] >= _CIRCUIT_FAILS:
                        row["state"] = "open"
                        row["opened_at"] = time.time()
                # Gateway invalidation only on connection/auth-shaped
                # failure, never on 429/404 (discovery stampede).
                if code in (401, 403) or code is None:
                    if name == "github":
                        globals()["_gateway"] = None
                    if name == "groq" and "_brain_gw" in globals():
                        _brain_gw["url"] = None
                        _brain_gw["checked"] = 0.0
            if transient and attempt < retries:
                if backoff: time.sleep(backoff * (attempt + 1))
                continue
            raise
        with _connectors_lock:
            row["successes"] += 1; row["failures"] = 0
            row["state"] = "closed"; row["last_error"] = ""
            row["last_ok_at"] = time.time()
            row["latency_ms"] = round((time.time() - t0) * 1000)
        return out
    raise last  # pragma: no cover
def connector_registry_status():
    with _connectors_lock:
        return {n: {"state": r["state"], "failures": r["failures"],
                    "successes": r["successes"], "attempts": r["attempts"],
                    "last_error": r["last_error"] or None,
                    "latency_ms": r["latency_ms"]}
                for n, r in _connectors.items()}
def architecture_status():
    return {"executor": "general-v2",
            "connectors": connector_registry_status(),
            "fetch_guard": "redirect-revalidated-ssrf-v2",
            "job_ledger": "per-user status+steps, partial named",
            "brain": brain_status() if "_brain_gw" in globals() else None}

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
    _home_key()  # mint+persist on first use so preflight judges truth
    identity_persisted = _identity_key_persisted()
    receipt_key = _RECEIPT_KEY_ENV
    if not receipt_key:
        warnings.append("receipt_key_ephemeral_signed_artifacts"
                        if identity_persisted
                        else "receipt_and_identity_key_ephemeral")
    elif not _receipt_key_strong():
        warnings.append("receipt_key_weak_signed_artifacts_oracle")
    if receipt_key and not identity_persisted:
        warnings.append("identity_key_ephemeral")
    if not os.environ.get("DEVON_CANARY"):
        warnings.append("canary_ephemeral")
    ready = not missing
    return {"ok": ready, "mock": MOCK, **stamp,
            "expected_build_match": match,
            "connector": connector, "connector_ready": connector_ready,
            "operator_status": "ready" if ready else "incomplete",
            "missing": missing, "warnings": warnings, "errors": errors,
            "owner_key_configured": bool(OWNER_KEY),
            "identity_key_persisted": identity_persisted,
            "receipt_key_configured": bool(receipt_key),
            "receipt_key_strong": _receipt_key_strong(),
            "canary_configured": bool(os.environ.get("DEVON_CANARY")),
            "sprite": sprite_name(),
            "beats": ["memory", "secret_refusal", "judge_sabotage",
                      "connector_last"],
            "record_live_claim": bool(ready and match == "exact")}

_PACKET_BEATS = ["memory", "secret_refusal", "judge_sabotage", "connector_last"]
_PACKET_SECRET_RE = re.compile(
    r"(?i)(ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}|sk-[A-Za-z0-9]{8,}"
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
        if _PACKET_SECRET_RE.search(v) or CANARY in v \
                or (OWNER_KEY and OWNER_KEY in v):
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
    beats = packet.get("beats", _PACKET_BEATS)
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
    "preflight_ready", "rehearse_once", "beats_memory_secret_judge_connector"]
_REDESIGN_TAPS = ["health", "preflight", "teach_reload", "private_absent",
    "secret_refused", "judge_flip", "connector_last"]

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

def _gh_raw(path):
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

def _gh_req_raw(method, path, payload=None):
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

def gh(path):
    return _connector_call("github", lambda: _gh_raw(path), retries=1)
def gh_req(method, path, payload=None):
    # Writes are not retried (not idempotent); circuit still guards.
    return _connector_call("github",
                           lambda: _gh_req_raw(method, path, payload),
                           retries=1 if method == "GET" else 0)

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
    if _secret_shaped(request):
        raise ValueError("request contains a secret-shaped value — refused, not stored or shipped")
    if audience not in ("public", "owner"):
        raise ValueError("audience must be 'public' or 'owner'")
    authorized = _key_authorized(owner_key)
    effective = "owner" if (audience == "owner" and authorized) else "public"
    plan = compose(request)
    ship_refused = ""
    if not authorized and "github.ship" in plan:
        plan = [t for t in plan if t != "github.ship"]
        ship_refused = "ship is owner-only — born organ kept local, no PR opened"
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
            if ship_refused: out["ship_refused"] = ship_refused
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
                        "mode", "op_id", "budget_ms", "session"}
    if unknown:
        raise ValueError("unknown field(s): "
                         + ", ".join(sorted(unknown)))
    if "budget_ms" in d: kw["budget_ms"] = d["budget_ms"]
    if kw.get("name"):
        scope, _o = scope_of(str(d.get("session") or ""), "") if d.get("session") else ("anon", False)
        kw["name"] = hashlib.sha256(scope.encode()).hexdigest()[:12] + "-" + kw["name"][:60]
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
                ("OPENAI_API_KEY","ANTHROPIC_API_KEY","GEMINI_API_KEY"))
# ---- Groq brain via Sprites secure connector ----------------------------
# The credential lives in the Fly connector gateway (Custom API -> Groq);
# this Sprite never sees or stores the key. Discovery re-checks every 60s
# until connected, so adding the connector lights the brain with no restart.
import time as _time
BRAIN_MODEL = os.environ.get("DEVON_MODEL") or "openai/gpt-oss-120b"
_brain_gw = {"url": None, "checked": 0.0}
_brain_lock = threading.Lock()
def brain_gateway():
    now = _time.time()
    if _brain_gw["url"] or now - _brain_gw["checked"] < 60:
        return _brain_gw["url"]
    with _brain_lock:
        if _brain_gw["url"] or _time.time() - _brain_gw["checked"] < 60:
            return _brain_gw["url"]
        _brain_gw["checked"] = _time.time()
        for q in ("groq", "api.groq.com", "custom_api"):
            try:
                out = subprocess.run(["sprite-env", "connectors", "find", q],
                                     capture_output=True, text=True, timeout=15)
                d = json.loads(out.stdout or "{}")
                c = d.get("connector") or {}
                url = c.get("gateway_base_url") or ""
                host = str(c.get("upstream_host") or "")
                if d.get("match") == "connected" and _gateway_url_ok(url) \
                        and (q != "custom_api" or "groq" in host):
                    _brain_gw["url"] = url.rstrip("/")
                    break
            except Exception:
                pass
        return _brain_gw["url"]
def brain_live(): return bool(brain_gateway())
def brain_live_cached(): return bool(_brain_gw.get("url"))  # never blocks health on discovery
def brain_status():
    return {"provider": "groq", "model": BRAIN_MODEL,
            "via": "sprites-secure-connector" if brain_live() else None,
            "live": brain_live()}
def groq_chat(me, msg, max_tokens=800):
    gw = brain_gateway()
    if not gw: raise RuntimeError("groq connector not connected")
    facts = [_fact_text(f) for f in _fact_list(me)][:20]
    ident = {k: v for k, v in (me.get("identity") or {}).items()
             if not _secret_shaped(str(v))}
    tasks = [t["text"] for t in me.get("tasks", []) if not t.get("done")][:10]
    _loc,_tz=_local_now(me); _tom=_loc+datetime.timedelta(days=1)
    system = (f"GROUND TRUTH DATE: today is {_loc.strftime('%A %d %B %Y')}, now {_loc.strftime('%H:%M')} {_tz}; tomorrow is {_tom.strftime('%A %d %B %Y')}. Never state a different date/year/weekday. Never invent capabilities (traffic, trackers, sending messages) you do not have. "
              "You are Devon, a personal agent living on a Fly Sprite for "
              "this one user. Be direct, warm, useful; plan then act with "
              "the tools you have (memory, tasks, GitHub, weather, news, "
              "calc, wallet). Never invent tool results. When you offer next steps, end with 'What would you like to do next?' then 2-4 short bullet options (each a complete tappable request, no numbering) -- the UI renders them as buttons. What you know "
              f"Reply in language code {ident.get('language') or 'en'} unless the user writes another language; use {ident.get('currency') or 'their currency'} for money, {(me.get('settings') or {}).get('units','metric')} units, {(me.get('settings') or {}).get('style','balanced')} reply style, and their country/state/city context. "
              f"about this user: identity={json.dumps(ident)} "
              f"facts={json.dumps(facts)} open_tasks={json.dumps(tasks)}")
    history = [{"role": r, "content": clean_reply(c) if r == "assistant" else c}
               for turn in me.get("chat", [])[-6:]
               for r, c in (("user", turn.get("you", "")),
                            ("assistant", turn.get("devon", ""))) if c]
    payload = {"model": BRAIN_MODEL, "max_tokens": max_tokens,
               "reasoning_effort": "low",
               "messages": [{"role": "system", "content": system}]
                           + history + [{"role": "user", "content": msg}]}
    req = urllib.request.Request(
        gw + "/openai/v1/chat/completions",
        data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json",
                 "User-Agent": "devon-groq/1.0"})  # no auth: gateway attaches it
    def _once():
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.loads(r.read().decode())
    for attempt in range(2):
        try:
            d = _connector_call("groq", _once, retries=0)
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt: raise
            _time.sleep(14)  # Groq free-tier TPM: one honest retry, then fallback names it
    reply = (d["choices"][0]["message"]["content"] or "").strip()
    if not reply: raise RuntimeError("empty brain reply")
    return reply

# --- Voice: mic voice-notes (Groq Whisper STT via the same secure
# connector gateway; key never on the Sprite) + browser TTS reply +
# hands-free call loop in the UI. No WebRTC peer: Devon is the agent
# on the Sprite, so a call is a listen->think->speak loop, not a
# phone bridge. Audio is transcribed and discarded, never stored.
VOICE_MAX = 3_000_000
STT_MODEL = os.environ.get("DEVON_STT_MODEL") or "whisper-large-v3-turbo"
def _multipart(fields, filename, mime, data):
    boundary = "devonvoice" + secrets.token_hex(12)
    parts = []
    for k, v in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                     f'name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                 f'name="file"; filename="{filename}"\r\n'
                 f"Content-Type: {mime}\r\n\r\n".encode())
    parts.append(data)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
def transcribe(audio, mime="audio/webm"):
    gw = brain_gateway()
    if not gw: raise RuntimeError("groq connector not connected")
    ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4",
           "audio/mpeg": "mp3", "audio/wav": "wav",
           "audio/x-wav": "wav"}.get(mime.split(";")[0].strip(), "webm")
    body, ctype = _multipart(
        {"model": STT_MODEL, "response_format": "json"},
        f"voice.{ext}", mime, audio)
    req = urllib.request.Request(
        gw + "/openai/v1/audio/transcriptions", data=body, method="POST",
        headers={"Content-Type": ctype, "User-Agent": "devon-voice/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read().decode())
    return (d.get("text") or "").strip()

# --- Clean output law: the user sees a summary, never internals. -------
# No raw JSON, no <think>, no tool/receipt/validator lines in any bubble,
# history replay, or spoken reply. Steps live folded under "Thinking".
_JSONISH = re.compile(r'\{\s*"|"(?:goal|steps|next_actions|title|due|'
                      r'detail|risks|summary)"\s*:')
def _dejson(s):
    """Readable text out of a JSON fragment; plain text passes through."""
    t = str(s or "")
    if not _JSONISH.search(t):
        return t
    vals = re.findall(r'"(?:title|goal|summary|detail)"\s*:\s*'
                      r'"((?:[^"\\]|\\.)*)"', t)
    out = []
    for v in vals:
        try: v = json.loads('"' + v + '"')
        except ValueError: pass
        if v.strip() and v.strip() not in out: out.append(v.strip())
    if out: return " — ".join(out[:2])
    t = re.sub(r'"[a-z_]+"\s*:', " ", t)
    return re.sub(r'[{}\[\]"]', " ", t)
def clean_reply(text):
    """Strip internals from anything shown to the user."""
    t = str(text or "")
    t = re.sub(r"(?is)<think>.*?</think>", "", t)
    t = re.sub(r"(?is)<think>.*$", "", t)
    t = re.sub(r"(?is)```(?:json)?\s*\{.*?```", "", t)
    lines = []
    for line in t.splitlines():
        low = line.strip().lower()
        if low.startswith(("tool:", "validator repairs")): continue
        if re.match(r"receipt\s*#", low): continue
        if "· door:" in low and "saved to your home" in low: continue
        if _JSONISH.search(line):
            line = _dejson(line)
            if len(line.strip()) < 3: continue
        lines.append(line)
    t = "\n".join(lines)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t or "Done — tap Thinking for the steps."
def spoken_text(text):
    """Clean, short text for TTS: no markdown, links, receipts, tables."""
    t = re.sub(r"https?://\S+", "", clean_reply(text))
    t = re.sub(r"(?im)^.*\breceipt\b.*$", "", t)
    t = re.sub(r"[*#>|`_]", "", t)
    t = re.sub(r"(?m)^\s*[-\u2022]\s+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > 650:
        t = t[:650].rsplit(". ", 1)[0] + "."
    return t
def voice_chat(audio_b64, mime="audio/webm", session="", owner_key="", idem="", chat_id=""):
    mime = str(mime or "audio/webm").split(";")[0].strip().lower()
    if not mime.startswith("audio/"):
        raise ValueError("voice note must be audio")
    try:
        audio = base64.b64decode(str(audio_b64 or ""), validate=True)
    except Exception:
        raise ValueError("audio must be base64")
    if len(audio) < 1000:
        raise ValueError("voice note too short — hold and speak a little longer")
    if len(audio) > VOICE_MAX:
        raise ValueError("voice note too long — keep it under about a minute")
    transcript = transcribe(audio, mime)
    if not transcript:
        raise ValueError("I couldn't hear that — try again closer to the mic")
    out = chat(transcript, session, owner_key, idem, chat_id)
    out["transcript"] = transcript
    out["spoken"] = spoken_text(out.get("reply", ""))
    out["voice"] = {"stt": "groq-" + STT_MODEL, "tts": "browser-speech",
                    "input": "voice-note", "audio_stored": False}
    return out
def voice_status():
    return {"stt": "groq-" + STT_MODEL if brain_live() else None,
            "tts": "browser-speech", "call": "hands-free-voice-loop",
            "live": brain_live()}
_home_lock = threading.RLock()  # auth branches call personal_state under lock
_inflight = set()
_inflight_lock = threading.Lock()
def _item_key(x):
    if isinstance(x, dict):
        for k in ("id", "receipt"):
            if x.get(k): return (k, str(x[k]))
    return None
def _merge3(base, new, cur):
    """Three-way merge for snapshot-compute-save. `new` is what this
    request computed from `base` without holding _home_lock; `cur` is
    the live home at save time (other users/requests may have written
    meanwhile). Unchanged-by-us -> keep cur; unchanged-by-them -> take
    new; both changed -> recurse: dicts per key, lists keep concurrent
    additions and honour our deletions (forget), id-keyed rows merge,
    numbers apply our delta (wallet), other scalars take new."""
    if new == base: return cur
    if cur == base: return new
    if isinstance(base, dict) and isinstance(new, dict) and isinstance(cur, dict):
        out = {}
        for k in set(base) | set(new) | set(cur):
            if k not in new:  # we deleted it (e.g. forget)
                if k in base and cur.get(k) == base.get(k): continue
                if k in cur: out[k] = cur[k]
                continue
            if k not in cur:  # they deleted it; keep ours only if we changed it
                if base.get(k) != new[k]: out[k] = new[k]
                continue
            out[k] = _merge3(base.get(k), new[k], cur[k])
        return out
    if isinstance(base, list) and isinstance(new, list) and isinstance(cur, list):
        def keyed(rows):
            return {_item_key(r): r for r in rows if _item_key(r)}
        bk, nk = keyed(base), keyed(new)
        out = []
        for row in cur:
            k = _item_key(row)
            if k and k in bk and k not in nk:
                continue  # we deleted this row (forget/purge)
            if k and k in bk and k in nk:
                out.append(_merge3(bk[k], nk[k], row))
            elif row in base and row not in new:
                continue  # we removed this plain row
            else:
                out.append(row)
        for row in new:
            k = _item_key(row)
            if k:
                # Append rows cur lacks: brand-new rows, and rows we
                # changed that cur never had (fresh home created
                # concurrently) or deleted under us -- losing the
                # computed turn would be worse than resurrecting it.
                if all(_item_key(r) != k for r in out) and \
                        (k not in bk or nk[k] != bk[k]):
                    out.append(row)
            elif row not in base and row not in out:
                out.append(row)
        return out
    if (isinstance(base, (int, float)) and isinstance(new, (int, float))
            and isinstance(cur, (int, float))
            and not isinstance(base, bool) and not isinstance(new, bool)
            and not isinstance(cur, bool)):
        return cur + (new - base)
    return new
def _blank():
    first = _new_chat()
    return {"facts":[],"identity":{},"identity_since":{},
            "fact_history":[],"notes":[],"tasks":[],
            "reminders":[],"journal":[],"chat":[],"chats":[first],"schedules":[],"goals":[],"events":[],"activity":[],
            "active_chat":first["id"],
            "wallet":{"balance":2500,"last_daily":"","history":[]},
            "jobs":[],"artifacts":[],"files":[],"connectors":{},"born_tools":{},"push_subs":[],"notifications":[],"watches":[],"browser":{"cookies":{},"history":[],"last":None},
            "facets":{"bursaries":[],"lineage":None,"heel":[],
                      "posture":None,"honoraria":[],"methodology":None,
                      "instep":[],"tempo":None,"retainers":[],"paradigm":None,
                      "ankle":[],"cadence":None,"dividends":[],"epistemology":None,
                      "calf":[],"rhythm":None,"pensions":[],"ontology":None,
                      "thigh":[],"horizon":None,"annuities":[],"hermeneutics":None,
                      "wrist":[],"season":None,"endowments":[],"axiology":None,
                      "forearm":[],"chapter":None,"bequests":[],"teleology":None,
                      "bicep":[],"interval":None,"inheritances":[],"cosmology":None,
                      "tricep":[],"stride":None,"gratuities":[],"linguistics":None,
                      "neck":[],"momentum":None,"subsidies":[],"semiotics":None,
                      "shoulder":[],"pace":None,"allowances":[],"rhetoric":None,
                      "elbow":[],"velocity":None,"commissions":[],"heuristics":None,
                      "waist":[],"trajectory":None,"wages":[],"sampling":None,
                      "hip":[],"orientation":None,"severances":[],"citation":None,
                      "chest":[],"stance":None,"refunds":[],"taxonomy":None,
                      "ribcage":[],"compass":None,"cashbacks":[],"ethnography":None,
                      "pelvis":[],"waypoint":None,"rules":[]},
            "settings":{"theme":"aurora","style":"balanced","voice":True,
                        "suggestions":True,"reduced_motion":False,"notifications":False,"proactive":False,
                        "units":"metric","date_format":"dmy","time_format":"24h","week_start":"monday"},
            "born":"","judge_events":[],"op_ids":[],"op_tombstones":[],"demo_reset_pending":"","seed_touched":False}
_SECRET_RE = re.compile(r"(?i)(api[_-]?key|secret|password|passwd|token|private[_-]?key)"
                        r"\s*(?:[:=]|is)\s*\S+|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}"
                        r"|gsk_[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{20,}|dvk_[A-Za-z0-9_-]{16,}"
                        r"|xox[baprs]-[A-Za-z0-9-]{10,}|\b\d{8,10}:[A-Za-z0-9_-]{30,}\b"
                        r"|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
def _secret_shaped(text): return bool(_SECRET_RE.search(str(text)))
def _safe_text(text):
    """Redact secret-shaped text whole; safe text passes through."""
    t = str(text)
    return "[redacted]" if _secret_shaped(t) else t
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
    return "[secret-shaped legacy fact redacted]" if _secret_shaped(t) else t
def _fact_row(f):
    if isinstance(f, dict):
        return {"text": _fact_text(f),
                "since": f.get("t","") if isinstance(f.get("t"), str) else "",
                "source": f.get("source") if f.get("source") in
                          ("taught",) else "taught (pre-provenance)"}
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
                           "value": ("[redacted]" if _secret_shaped(str(v))
                                     else v),
                           "since": since.get(k,"") if isinstance(
                               since.get(k), str) else "",
                           "source": "taught"}
                          for k, v in sorted(ident.items())
                          if isinstance(k, str) and isinstance(v, str)],
            "facts": [_fact_row(f) for f in _fact_list(me) if _fact_text(f)],
            "history": [{"field": x.get("field"), "was": x.get("was"),
                         "now": x.get("now"), "t": x.get("t","")}
                        for x in hist if isinstance(x, dict)][-20:]}
def _memory_text(me):
    surf = _memory_surface(me); lines = []
    _set=me.get("settings"); _style=_set.get("style") if isinstance(_set,dict) else None
    if _style in ("concise","detailed"): lines.append(f"• reply style: {_style} — " + ("short, direct answers" if _style=="concise" else "thorough answers with detail"))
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
def _learn_identity(me, text):
    """Learn one identity field, superseding the prior value for that
    field only; old value moves to fact_history, never recalled current."""
    for field, pat in _IDENTITY_PATTERNS:
        m = pat.match(text.strip().rstrip("."))
        if not m: continue
        new = m.group(1).strip()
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
def _sunset_key(home_key=None):
    # Identity for rename/restore-proof markers: the persisted
    # home_key (in every restored HOME since web16), hashed. A
    # shared directory stays per-home; keyless homes keep the
    # basename markers only.
    if not (isinstance(home_key, str)
            and re.fullmatch(r"[0-9a-f]{64}", home_key)):
        home_key = None
        for path in dict.fromkeys(
                (HOME_FILE, os.path.realpath(HOME_FILE) + ".bak",
                 HOME_FILE + ".bak")):
            try:
                with open(path, encoding="utf-8") as f:
                    k = json.load(f).get("home_key")
                if isinstance(k, str) and re.fullmatch(r"[0-9a-f]{64}", k):
                    home_key = k; break
            except Exception: continue
    if not home_key: return None
    return hashlib.sha256(("legacy-sunset:" + home_key)
                          .encode()).hexdigest()[:16]
def _sunset_anchor(home=None):
    anchor = os.environ.get("DEVON_SUNSET_ANCHOR_DIR") or None
    if anchor and anchor.strip().lower() == "off": return None  # explicit operator opt-out
    if anchor is None:
        home = home or os.path.realpath(HOME_FILE)
        tmp = os.path.realpath(tempfile.gettempdir())
        if home == tmp or home.startswith(tmp + os.sep): return None
        anchor = os.path.expanduser("~")
    anchor = os.path.expanduser(anchor)
    if not os.path.isabs(anchor):  # relative: vs user home, never cwd
        anchor = os.path.join(os.path.expanduser("~"), anchor)
    anchor = os.path.realpath(anchor)
    if os.path.exists(anchor) and not os.path.isdir(anchor): return None
    return anchor
def _sunset_state_anchor(home=None):
    # Second anchor under the user state dir: primary anchor off /
    # unwritable / different-parent restore still finds a keyed
    # marker on this machine+user. Skipped for tmp homes (tests).
    if (os.environ.get("DEVON_SUNSET_ANCHOR_DIR") or "").strip().lower() == "off": return None
    home = home or os.path.realpath(HOME_FILE)
    tmp = os.path.realpath(tempfile.gettempdir())
    if home == tmp or home.startswith(tmp + os.sep) \
            or home.startswith("/tmp/") \
            or home.startswith("/private/tmp/"): return None
    base = os.environ.get("XDG_STATE_HOME") or ""
    if not os.path.isabs(base):  # relative XDG ignored per spec
        base = os.path.join(os.path.expanduser("~"), ".local", "state")
    d = os.path.realpath(os.path.join(base, "devon"))
    if os.path.exists(d) and not os.path.isdir(d): return None
    return d
def _sunset_default_state_anchor(home=None):
    # XDG-independent twin of the state anchor: prune+move with a
    # changed XDG_STATE_HOME must still find a keyed marker.
    if (os.environ.get("DEVON_SUNSET_ANCHOR_DIR") or "").strip().lower() == "off": return None
    home = home or os.path.realpath(HOME_FILE)
    tmp = os.path.realpath(tempfile.gettempdir())
    if home == tmp or home.startswith(tmp + os.sep) \
            or home.startswith("/tmp/") \
            or home.startswith("/private/tmp/"): return None
    d = os.path.realpath(os.path.join(os.path.expanduser("~"),
                                      ".local", "state", "devon"))
    if os.path.exists(d) and not os.path.isdir(d): return None
    return d
def _sunset_anchor_dirs(home=None):
    return [a for a in (_sunset_anchor(home), _sunset_state_anchor(home),
                        _sunset_default_state_anchor(home)) if a]
def _sunset_paths(home_key=None, for_read=False):
    # Marker lives outside HOME_FILE in several places: restoring a
    # pre-marker HOME/.bak (or one sidecar path being unwritable)
    # must not lose the sunset and re-arm legacy sigs. Keyed dir
    # marker survives HOME rename; keyed parent marker survives a
    # restore of the home dir's contents.
    home = os.path.realpath(HOME_FILE)
    d = os.path.dirname(home) or "."
    paths = [home + ".sunset", home + ".bak.sunset",
             os.path.join(d, "." + os.path.basename(home)
                              + ".legacy-sunset")]
    k = _sunset_key(home_key)
    if k and (os.environ.get("DEVON_SUNSET_ANCHOR_DIR") or ""
              ).strip().lower() == "off":
        return list(dict.fromkeys(paths))  # opt-out: home-dir only
    if k:
        paths.append(os.path.join(d, ".devon-legacy-sunset-" + k))
        parent = os.path.dirname(os.path.realpath(d)) or "."
        paths.append(os.path.join(parent, ".devon-legacy-sunset-" + k))
        # Ancestors + user-home anchor: restoring the home deeper or
        # under a different parent (same machine/user) must not
        # re-arm legacy sigs. Anchor overridable; skipped for tmp
        # homes so test homes never write into the real user home.
        anc = parent
        for _ in range(16):
            anc = os.path.dirname(os.path.realpath(anc)) or "."
            paths.append(os.path.join(anc, ".devon-legacy-sunset-" + k))
        anchor = _sunset_anchor(home)
        if anchor:
            paths.append(os.path.join(anchor,
                                      ".devon-legacy-sunset-" + k))
        state_anchor = _sunset_state_anchor(home)
        if state_anchor:
            paths.append(os.path.join(state_anchor,
                                      ".devon-legacy-sunset-" + k))
        default_anchor = _sunset_default_state_anchor(home)
        if default_anchor:
            paths.append(os.path.join(default_anchor,
                                      ".devon-legacy-sunset-" + k))
        if for_read:
            # Tmp restore must still FIND anchors written at a real
            # home (read-only here; record never writes via these).
            for _a in (_sunset_state_anchor(os.path.expanduser("~")),
                       _sunset_default_state_anchor(
                           os.path.expanduser("~"))):
                if _a:
                    paths.append(os.path.join(
                        _a, ".devon-legacy-sunset-" + k))
    return list(dict.fromkeys(paths))
def _sunset_sidecar(home_key=None):
    import stat as _stat
    for path in _sunset_paths(home_key, for_read=True):
        try:
            st = os.lstat(path)
            if _stat.S_ISREG(st.st_mode): return True
        except OSError: pass
    return False
def _record_sunset(home_key=None):
    # Returns how many sidecars were durably recorded. Never truncates
    # a FIFO/hardlink/symlink: O_NONBLOCK + regular-file + nlink==1.
    import stat as _stat
    ok = 0; keyed_ok = 0; outside_ok = 0; anchor_ok = 0; explicit_ok = 0
    seen_real = set()
    home_dir = os.path.dirname(os.path.realpath(HOME_FILE)) or "."
    anchor_dirs = set(_sunset_anchor_dirs())
    paths = _sunset_paths(home_key)
    def _mkdirs_nofollow(d):
        fd = os.open(os.sep, os.O_RDONLY
                     | getattr(os, "O_DIRECTORY", 0))
        try:
            for part in d.split(os.sep):
                if not part or part == ".": continue
                try:
                    nfd = os.open(part, os.O_RDONLY
                                  | getattr(os, "O_DIRECTORY", 0)
                                  | getattr(os, "O_NOFOLLOW", 0),
                                  dir_fd=fd)
                except FileNotFoundError:
                    os.mkdir(part, 0o700, dir_fd=fd)
                    nfd = os.open(part, os.O_RDONLY
                                  | getattr(os, "O_DIRECTORY", 0)
                                  | getattr(os, "O_NOFOLLOW", 0),
                                  dir_fd=fd)
                os.close(fd); fd = nfd
            os.close(fd); return True
        except OSError:
            try: os.close(fd)
            except OSError: pass
            return False
    for _anchor in anchor_dirs:
        _mkdirs_nofollow(_anchor)
    def _open_dir_nofollow(d):
        # Walk components with O_NOFOLLOW: a dir swapped for a
        # symlink after realpath must not redirect the marker.
        fd = os.open(os.sep, os.O_RDONLY
                     | getattr(os, "O_DIRECTORY", 0))
        try:
            for part in d.split(os.sep):
                if not part or part == ".": continue
                nfd = os.open(part, os.O_RDONLY
                              | getattr(os, "O_DIRECTORY", 0)
                              | getattr(os, "O_NOFOLLOW", 0), dir_fd=fd)
                os.close(fd); fd = nfd
            return fd
        except OSError:
            os.close(fd); raise
    for path in paths:
        try:
            dfd = _open_dir_nofollow(os.path.dirname(path) or ".")
            try:
                fd = os.open(os.path.basename(path),
                             os.O_WRONLY | os.O_CREAT
                             | getattr(os, "O_NOFOLLOW", 0)
                             | getattr(os, "O_NONBLOCK", 0), 0o600,
                             dir_fd=dfd)
                try:
                    st = os.fstat(fd)
                    if not _stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
                        continue
                    os.ftruncate(fd, 0)
                    with os.fdopen(os.dup(fd), "w",
                                   encoding="ascii") as f:
                        f.write("1\n"); f.flush()
                        os.fsync(f.fileno())
                finally: os.close(fd)
                os.fsync(dfd)
            finally: os.close(dfd)
            real = os.path.realpath(path)
            if real in seen_real: continue  # symlink alias: count once
            seen_real.add(real); ok += 1
            if ".devon-legacy-sunset-" in os.path.basename(path):
                keyed_ok += 1
            if os.path.dirname(real) != home_dir:
                outside_ok += 1
            if os.path.dirname(real) in anchor_dirs:
                anchor_ok += 1
            _explicit = _sunset_anchor()
            if _explicit and os.path.dirname(real) == _explicit \
                    and (os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
                         or "").strip():
                explicit_ok += 1
        except OSError: continue
    # Prune gate: with a known home_key, basename markers alone do
    # not count — a later keyed check must find a marker, or the
    # pruned tombstones re-arm. Leaf-only markers (inside the home
    # dir) never prune: restoring the home elsewhere loses them all.
    if _sunset_key(home_key):
        if not keyed_ok or not outside_ok: return 0
        # Anchors enabled (explicit or non-tmp home): prune requires
        # a marker in an anchor dir specifically, or a move that
        # loses every ancestor marker re-arms. Unwritable anchors
        # defer prune (safe direction), never fake it.
        _off = (os.environ.get("DEVON_SUNSET_ANCHOR_DIR")
                or "").strip().lower() == "off"
        if not _off and not anchor_ok: return 0  # no anchor, no prune
        if (os.environ.get("DEVON_SUNSET_ANCHOR_DIR") or "").strip() \
                and not _off and not explicit_ok: return 0
    return ok
def load_home():
    # .bak lives beside the real target (save_home writes through
    # symlinks); link.bak kept for pre-web24 homes.
    for path in dict.fromkeys(
            (HOME_FILE, os.path.realpath(HOME_FILE) + ".bak",
             HOME_FILE + ".bak")):
        try:
            with open(path, encoding="utf-8") as f: d = json.load(f)
            if isinstance(d, dict):
                if _sunset_sidecar(d.get("home_key")):
                    d["legacy_sig_sunset"] = 1
                return d
        except (ValueError, OSError, RecursionError): continue
    d = {"scopes":{}}
    if _sunset_sidecar(): d["legacy_sig_sunset"] = 1
    return d
def _ensure_sunset_key(d):
    # True only when a fresh key was minted into this snapshot:
    # prune must wait until that key is durable on disk, or a
    # failed write orphans the keyed marker and tombstones are gone.
    if isinstance(d.get("home_key"), str) and re.fullmatch(
            r"[0-9a-f]{64}", d["home_key"]): return False
    cache = globals().get("_HOME_KEY_CACHE")
    if isinstance(cache, bytes):
        try:
            k = cache.decode()
            if re.fullmatch(r"[0-9a-f]{64}", k):
                d["home_key"] = k; return False
        except Exception: pass
    d["home_key"] = secrets.token_hex(32); return True
def save_home(d):
    # Stale whole-home snapshot from a peer process must not erase the
    # identity key or legacy-sig tombstones minted since it loaded.
    try:
        disk = load_home()
        if disk.get("home_key") and not (isinstance(d.get("home_key"), str)
                and re.fullmatch(r"[0-9a-f]{64}", d["home_key"])):
            d["home_key"] = disk["home_key"]
        if time.time() > _LEGACY_SIG_CUTOFF or disk.get("legacy_sig_sunset") \
                or d.get("legacy_sig_sunset") or _sunset_sidecar(d.get("home_key")):
            # Sunset passed (or already recorded): legacy sigs are
            # refused before any tombstone check, so records can be
            # pruned instead of growing forever. The marker is kept
            # forever and unioned from disk, so a clock rollback or
            # stale peer snapshot cannot re-arm legacy sigs after
            # the tombstones are gone. Never union tombstones back.
            d["legacy_sig_sunset"] = 1; _minted = _ensure_sunset_key(d)
            _rec = _record_sunset(d.get("home_key"))
            if not _minted and _rec >= 2:  # prune only on quorum + durable key
                d.pop("legacy_sig_migrated", None)
                disk.pop("legacy_sig_migrated", None)
            # else: sidecar unwritable — keep tombstones (fail closed,
            # marker still written into HOME itself)
        if "legacy_sig_migrated" in d and \
                not isinstance(d["legacy_sig_migrated"], dict):
            d.pop("legacy_sig_migrated", None)  # type-confused: drop
        dm = disk.get("legacy_sig_migrated")
        if isinstance(dm, dict) and dm:
            m = d.setdefault("legacy_sig_migrated", {})
            if isinstance(m, dict):
                for h, t in dm.items():
                    if h not in m or (isinstance(t,(int,float))
                                      and isinstance(m[h],(int,float))
                                      and t < m[h]):
                        m[h] = t
                if len(m) > 10000:
                    # Peer snapshots can union past the mint cap.
                    # Keep the earliest tombstones (oldest first
                    # migrations stay refused longest); growth is
                    # bounded at the same 10000.
                    keep = sorted(m.items(),
                                  key=lambda kv: kv[1] if isinstance(
                                      kv[1], (int, float)) else 0)[:10000]
                    d["legacy_sig_migrated"] = dict(keep)
        _m = d.get("legacy_sig_migrated")
        if isinstance(_m, dict) and len(_m) > 10000:
            # Corrupt/inf tombstones are fail-closed records: never
            # filtered out (that would re-arm); they sort last and
            # are evicted first only past the cap.
            d["legacy_sig_migrated"] = dict(sorted(
                _m.items(), key=lambda kv: kv[1] if isinstance(
                    kv[1], (int, float)) and kv[1] == kv[1]
                    and abs(kv[1]) != float("inf") else float("inf"))[:10000])
    except Exception:
        # Fail closed: a throw in marker/union logic must not write
        # an uncapped or unmarked snapshot anyway.
        try:
            if time.time() > _LEGACY_SIG_CUTOFF or _sunset_sidecar() \
                    or d.get("legacy_sig_sunset"):
                d["legacy_sig_sunset"] = 1; _minted = _ensure_sunset_key(d)
                _rec = _record_sunset(d.get("home_key"))
                if not _minted and _rec >= 2: d.pop("legacy_sig_migrated", None)
            _m = d.get("legacy_sig_migrated")
            if "legacy_sig_migrated" in d and not isinstance(_m, dict):
                d.pop("legacy_sig_migrated", None)
            elif isinstance(_m, dict) and len(_m) > 10000:
                d["legacy_sig_migrated"] = dict(sorted(
                    _m.items(), key=lambda kv: kv[1] if isinstance(
                        kv[1], (int, float)) and kv[1] == kv[1]
                        and abs(kv[1]) != float("inf")
                    else float("inf"))[:10000])
        except Exception: pass
    # Write to the real target: replacing HOME_FILE itself would
    # destroy a symlinked home (link replaced by a regular file,
    # target left stale). Exclusive random tmp: a pre-planted tmp
    # symlink must not redirect the write.
    target = os.path.realpath(HOME_FILE)
    if os.path.isdir(target):
        raise IsADirectoryError("home target is a directory: " + target)
    parent_dir = os.path.dirname(target)
    if parent_dir: os.makedirs(parent_dir, exist_ok=True)
    tmp = target + ".tmp%d.%d.%s" % (os.getpid(),
                                     threading.get_ident(),
                                     secrets.token_hex(4))
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                     | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
            f.flush(); os.fsync(f.fileno())
        try:
            if os.path.exists(target):
                os.replace(target, target + ".bak")
        except OSError: pass
        os.replace(tmp, target)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise
    try:
        dfd = os.open(os.path.dirname(target) or ".", os.O_RDONLY)
        os.fsync(dfd); os.close(dfd)
    except OSError: pass
_HOME_KEY_CACHE = None
_LEGACY_SIG_GRACE = 600  # seconds from first legacy migration
_LEGACY_SIG_CUTOFF = 1798588800  # 2026-12-30 UTC deploy sunset, dormant or not
def _home_key():
    """Stable identity key: a random 32-byte key persisted in
    HOME_FILE so guest sessions + home_id/scope_id survive reboots
    and receipt-key rotation. Never DEVON_RECEIPT_KEY (weak values
    would be dictionary-crackable from owner home_id known
    plaintext) and never OWNER_KEY. Deployments that had a receipt
    key rotate identity once on upgrade (guest sessions re-mint,
    acctRel reads changed once: safe direction). Ephemeral cached
    fallback only if the home file is unwritable (false-changed)."""
    global _HOME_KEY_CACHE
    if _HOME_KEY_CACHE: return _HOME_KEY_CACHE
    with _home_lock:
        if _HOME_KEY_CACHE: return _HOME_KEY_CACHE
        # Multi-process first boot: flock the mint so two processes
        # cannot each mint+persist a different key (last-writer-wins
        # would orphan the loser's sessions). Unwritable lockfile
        # falls back to in-process behaviour.
        lock_fd = None
        try:
            import fcntl
            lock_fd = os.open(HOME_FILE + ".keylock",
                              os.O_WRONLY | os.O_CREAT, 0o600)
            deadline = time.time() + 2
            while True:
                try:
                    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.time() >= deadline: break
                    time.sleep(0.02)
        except (OSError, ImportError):
            if lock_fd is not None:
                try: os.close(lock_fd)
                except OSError: pass
            lock_fd = None
        try:
            home = load_home(); k = home.get("home_key")
            if not (isinstance(k, str) and re.fullmatch(r"[0-9a-f]{64}", k)):
                k = secrets.token_hex(32); home["home_key"] = k
                try: save_home(home)
                except OSError: pass
                # Adopt the on-disk key if a peer won despite the lock
                # (e.g. lockfile on a filesystem without flock).
                disk = load_home().get("home_key")
                if isinstance(disk, str) and re.fullmatch(r"[0-9a-f]{64}", disk):
                    k = disk
            _HOME_KEY_CACHE = k.encode("utf-8")
            return _HOME_KEY_CACHE
        finally:
            if lock_fd is not None:
                try: os.close(lock_fd)
                except OSError: pass
def _identity_key_persisted():
    """True only if identity HMAC key survives reboot: persisted
    home_key on disk matching the live cache. Unwritable HOME_FILE
    ephemeral fallback reads False, receipt key or not."""
    k = load_home().get("home_key")
    if not (isinstance(k, str) and re.fullmatch(r"[0-9a-f]{64}", k)):
        return False
    return _HOME_KEY_CACHE is None or _HOME_KEY_CACHE == k.encode("utf-8")
def _session_sig(token):
    return hmac.new(_home_key(), ("guest-session:"+token).encode(),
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
    if raw.startswith("auth."):
        rec = (load_home().get("auth_sessions") or {}).get(
            hashlib.sha256(raw.encode()).hexdigest())
        if isinstance(rec, dict) and rec.get("exp", 0) and rec["exp"] < _now().timestamp():
            rec = None
        if isinstance(rec, dict) and str(rec.get("scope","")).startswith("user:"):
            return rec["scope"], False
        return "guest:"+secrets.token_urlsafe(18), False
    token, dot, sig = raw.rpartition(".")
    if dot and re.fullmatch(r"[A-Za-z0-9_-]{16,64}", token) and \
            hmac.compare_digest(sig, _session_sig(token)):
        return "guest:"+token, False
    # web18 migration + web19 sunset: pre-decoupling guest sessions
    # were signed with DEVON_RECEIPT_KEY. Accept that sig for an
    # existing home only inside a grace window from its first
    # migration (state.session reissues the new sig meanwhile), then
    # refuse it forever — a weak receipt key must not stay a forge
    # oracle for a known token. Only the token hash is recorded.
    if dot and _RECEIPT_KEY_ENV and \
            re.fullmatch(r"[A-Za-z0-9_-]{16,64}", token) and \
            hmac.compare_digest(sig, hmac.new(
                _RECEIPT_KEY_ENV.encode("utf-8"),
                ("guest-session:"+token).encode(),
                hashlib.sha256).hexdigest()[:32]):
        if time.time() > _LEGACY_SIG_CUTOFF or \
                load_home().get("legacy_sig_sunset"):
            # Marker check survives clock rollback after pruning.
            # Persist the marker on refusal too: a dormant home that
            # never saves again must not re-arm on clock rollback.
            _record_sunset()
            try:
                with _home_lock:
                    _h = load_home()
                    _h["legacy_sig_sunset"] = 1
                    _h.pop("legacy_sig_migrated", None)
                    save_home(_h)
            except Exception: pass
            return "guest:"+secrets.token_urlsafe(18), False
        with _home_lock:
            home = load_home()
            if time.time() > _LEGACY_SIG_CUTOFF or \
                    home.get("legacy_sig_sunset"):
                return "guest:"+secrets.token_urlsafe(18), False
            if ("guest:"+token) in (home.get("scopes") or {}):
                mig = home.setdefault("legacy_sig_migrated", {})
                if not isinstance(mig, dict): mig = home["legacy_sig_migrated"] = {}
                th = hashlib.sha256(token.encode()).hexdigest()
                now = time.time()
                # Tombstones are kept forever: pruning an expired
                # record would let the same legacy sig re-migrate.
                first = mig.get(th)
                if first is None:
                    if len(mig) >= 10000:
                        # Bounded growth: fail closed on new first
                        # migrations rather than unbounded tombstones.
                        return "guest:"+secrets.token_urlsafe(18), False
                    mig[th] = now
                    try: save_home(home)
                    except OSError:
                        return "guest:"+secrets.token_urlsafe(18), False
                    return "guest:"+token, False
                # Corrupt/future/inf tombstone: fail closed, never re-arm.
                if isinstance(first, (int, float)) and \
                        first == first and abs(first) != float("inf") and \
                        first <= now + 60 and \
                        now - first <= _LEGACY_SIG_GRACE:
                    return "guest:"+token, False
    return "guest:"+secrets.token_urlsafe(18), False

# --- Accounts + per-account multi-chat ---
# Passwords: PBKDF2-HMAC-SHA256, per-account salt, never stored/logged raw.
# Sessions: random bearer token; only its SHA-256 is stored server-side,
# so logout truly revokes. Each account owns one home scope (user:<id>)
# with its own memory/tasks/wallet and its own chat threads.
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
def _pw_hash(password, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", password.encode(),
                               bytes.fromhex(salt_hex), 200_000).hex()
def _username_of(home, scope):
    for rec in (home.get("accounts") or {}).values():
        if isinstance(rec, dict) and rec.get("scope") == scope:
            return rec.get("username")
    return None
def _new_chat(title="New chat"):
    return {"id": secrets.token_urlsafe(9), "title": title,
            "created": _stamp(), "updated": _stamp(), "messages": []}
def _ensure_chats(me):
    chats = me.get("chats")
    legacy0 = me.get("chat") if isinstance(me.get("chat"), list) else []
    if (isinstance(chats, list) and len(chats) == 1 and legacy0
            and not (chats[0].get("messages") if isinstance(chats[0], dict) else None)):
        chats = []  # blank-seeded thread; migrate legacy below
    if not isinstance(chats, list) or not chats:
        legacy = me.get("chat") if isinstance(me.get("chat"), list) else []
        first = _new_chat()
        first["messages"] = [c for c in legacy if isinstance(c, dict)][-100:]
        if first["messages"]:
            first["title"] = str(first["messages"][0].get("you",""))[:48] or "Chat"
            first["updated"] = str(first["messages"][-1].get("t") or first["updated"])
        me["chats"] = [first]; me["active_chat"] = first["id"]
    chats = [c for c in me["chats"] if isinstance(c, dict) and c.get("id")]
    if not chats: chats = [_new_chat()]
    for c in chats:
        c.setdefault("title","New chat"); c.setdefault("messages",[])
        c.setdefault("created",_stamp()); c.setdefault("updated",c["created"])
    me["chats"] = chats[-50:]
    if me.get("active_chat") not in {c["id"] for c in me["chats"]}:
        me["active_chat"] = me["chats"][-1]["id"]
    return me["chats"]
def _active_chat(me, chat_id=""):
    chats = _ensure_chats(me)
    for c in chats:
        if chat_id and c["id"] == chat_id:
            me["active_chat"] = c["id"]; return c
    return next(c for c in chats if c["id"] == me["active_chat"])
def _chat_meta(me):
    rows = [{"id": c["id"], "title": c.get("title","New chat"),
             "created": c.get("created",""), "updated": c.get("updated",""),
             "pinned": bool(c.get("pinned")), "archived": bool(c.get("archived")),
             "messages": len(c.get("messages") or [])}
            for c in reversed(_ensure_chats(me))]
    return sorted(rows, key=lambda r: (r["archived"], not r["pinned"]))
def _issue_session(home, scope, username, device_id=None):
    token = "auth." + secrets.token_urlsafe(32)
    sess = home.setdefault("auth_sessions", {})
    sess[hashlib.sha256(token.encode()).hexdigest()] = {
        "scope": scope, "username": username, "t": _stamp(),
        "device_id": device_id,
        "exp": _now().timestamp() + 30 * 86400}
    mine = [k for k, v in sess.items() if v.get("scope") == scope]
    for k in mine[:-5]: sess.pop(k, None)
    while len(sess) > 500: sess.pop(next(iter(sess)))
    return token
_auth_fails = {}
def _auth_gate(key):
    now = _now().timestamp()
    hits = [t for t in _auth_fails.get(key, []) if now - t < 900]
    _auth_fails[key] = hits
    if len(hits) >= 10:
        raise ValueError("too many attempts — wait 15 minutes and try again")
def _auth_fail(key):
    _auth_fails.setdefault(key, []).append(_now().timestamp())
def auth_action(action, username="", password="", session="", recovery_code="", new_password="", device_pub=None, device_name=""):
    action = str(action or "").lower()
    if action == "logout_all":
        with _home_lock:
            home = load_home()
            rec = (home.get("auth_sessions") or {}).get(
                hashlib.sha256(str(session or "").encode()).hexdigest()) or {}
            home["auth_sessions"] = {k: v for k, v in
                (home.get("auth_sessions") or {}).items()
                if v.get("scope") != rec.get("scope")}
            save_home(home)
        return {"ok": True, "username": None, "session": "",
                "state": personal_state("")}
    if action == "logout":
        with _home_lock:
            home = load_home()
            (home.get("auth_sessions") or {}).pop(
                hashlib.sha256(str(session or "").encode()).hexdigest(), None)
            save_home(home)
        return {"ok": True, "username": None, "session": "",
                "state": personal_state("")}
    if not isinstance(username, str) or not isinstance(password, str):
        raise ValueError("username and password must be text")
    username = username.strip()
    if not _USERNAME_RE.match(username):
        raise ValueError("username must be 3-32 letters, numbers, _ . -")
    if action != "reset_password" and not (8 <= len(password) <= 128):
        raise ValueError("password must be 8-128 characters")
    key = username.lower()
    if action in ("login", "reset_password", "delete_account", "change_password"):
        _auth_gate(key)
    with _home_lock:
        home = load_home(); accounts = home.setdefault("accounts", {})
        scopes = home.setdefault("scopes", {})
        if device_pub and action in ("register", "login"):
            bound = _device_row(home, _device_fp(device_pub))
            if bound and bound.get("username", "").lower() != key:
                raise ValueError("this phone already belongs to account '"
                                 + str(bound.get("username")) + "' — one "
                                 "account per phone. Log in as them, or "
                                 "transfer with their password/recovery.")
        rec0 = accounts.get(key)
        def _verified():
            return bool(rec0) and hmac.compare_digest(
                _pw_hash(password, rec0["salt"]), rec0["hash"])
        if action == "recovery_code":
            if not _verified():
                _auth_fail(key); raise ValueError("username or password doesn't match")
            code = "-".join(secrets.token_hex(2).upper() for _ in range(4))
            salt = secrets.token_hex(16)
            rec0["recovery_salt"] = salt
            rec0["recovery_hash"] = _pw_hash(code.replace("-", ""), salt)
            save_home(home)
            return {"ok": True, "recovery_code": code,
                    "note": "Save this now — Devon only keeps its hash."}
        if action == "reset_password":
            code = re.sub(r"[^A-Za-z0-9]", "", str(recovery_code or "")).upper()
            if not (8 <= len(password) <= 128):
                raise ValueError("new password must be 8-128 characters")
            if not rec0 or not rec0.get("recovery_hash") or not hmac.compare_digest(
                    _pw_hash(code, rec0["recovery_salt"]), rec0["recovery_hash"]):
                _auth_fail(key); raise ValueError("recovery code doesn't match")
            salt = secrets.token_hex(16)
            rec0["salt"], rec0["hash"] = salt, _pw_hash(password, salt)
            rec0.pop("recovery_hash", None); rec0.pop("recovery_salt", None)
            home["auth_sessions"] = {k: v for k, v in
                (home.get("auth_sessions") or {}).items()
                if v.get("scope") != rec0["scope"]}
            save_home(home)
            return {"ok": True, "username": rec0["username"], "session": "",
                    "state": personal_state("")}
        if action == "change_password":
            if not _verified():
                _auth_fail(key); raise ValueError("username or password doesn't match")
            if not (8 <= len(str(new_password or "")) <= 128):
                raise ValueError("new password must be 8-128 characters")
            salt = secrets.token_hex(16)
            rec0["salt"], rec0["hash"] = salt, _pw_hash(str(new_password), salt)
            save_home(home)
            return {"ok": True, "username": rec0["username"]}
        if action == "delete_account":
            if not _verified():
                _auth_fail(key); raise ValueError("username or password doesn't match")
            scopes.pop(rec0["scope"], None); accounts.pop(key, None)
            home["devices"] = {k: v for k, v in
                (home.get("devices") or {}).items()
                if v.get("scope") != rec0["scope"]}
            home["auth_sessions"] = {k: v for k, v in
                (home.get("auth_sessions") or {}).items()
                if v.get("scope") != rec0["scope"]}
            save_home(home)
            return {"ok": True, "deleted": True, "username": None,
                    "session": "", "state": personal_state("")}
        if action == "register":
            if key in accounts: raise ValueError("that username is taken — log in instead")
            scope = "user:" + secrets.token_urlsafe(12)
            guest_scope, _ = scope_of(session, "")
            if guest_scope.startswith("guest:") and guest_scope in scopes:
                scopes[scope] = scopes.pop(guest_scope)  # guest home travels
            else:
                scopes[scope] = _blank()
            salt = secrets.token_hex(16)
            accounts[key] = {"username": username, "scope": scope,
                             "salt": salt, "hash": _pw_hash(password, salt),
                             "created": _stamp()}
        elif action == "login":
            rec = accounts.get(key)
            if not rec:
                _pw_hash(password, "00" * 16)  # timing parity, no enumeration
            if not rec or not hmac.compare_digest(
                    _pw_hash(password, rec["salt"]), rec["hash"]):
                _auth_fail(key)
                raise ValueError("username or password doesn't match")
            _auth_fails.pop(key, None)
            scope, username = rec["scope"], rec["username"]
        else:
            raise ValueError("unknown account action")
        device_row = _bind_device(home, scope, username, device_pub,
                                  device_name) if device_pub else None
        token = _issue_session(home, scope, username,
                               device_id=device_row["id"] if device_row else None)
        save_home(home)
    return {"ok": True, "username": username, "session": token,
            "device_bound": bool(device_row),
            "state": personal_state(token)}

# --- Device identity: recognition beyond accounts ---------------------
# The phone holds a non-extractable ECDSA P-256 keypair (WebCrypto,
# IndexedDB); the server only ever sees the public key. Recognition =
# sign a single-use server nonce. One account per phone: a device
# fingerprint binds to exactly one account; registering/binding a second
# account on a bound phone is refused (log in, or transfer). An account
# may hold several phones (each phone still one account). Honest limit:
# a browser cannot prove physical hardware, so this binds the browser
# profile's key — clearing site data mints a new key, recovered by
# password/recovery transfer, which can revoke the old phone.
_P256_P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
_P256_B = 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b
_P256_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
def _b64u_dec(s):
    s = str(s or "")
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
def _device_pub(pub):
    if not isinstance(pub, dict) or pub.get("crv") != "P-256":
        raise ValueError("device key must be an EC P-256 public key")
    try:
        x = int.from_bytes(_b64u_dec(pub["x"]), "big")
        y = int.from_bytes(_b64u_dec(pub["y"]), "big")
    except Exception:
        raise ValueError("device key is malformed")
    if not (0 < x < _P256_P and 0 < y < _P256_P) or \
            (y * y - (x * x * x - 3 * x + _P256_B)) % _P256_P:
        raise ValueError("device key is not on the P-256 curve")
    return x, y
def _device_fp(pub):
    x, y = _device_pub(pub)
    return hashlib.sha256(x.to_bytes(32, "big") +
                          y.to_bytes(32, "big")).hexdigest()[:32]
def _p256_add(p, q):
    if p is None: return q
    if q is None: return p
    x1, y1 = p; x2, y2 = q
    if x1 == x2 and (y1 + y2) % _P256_P == 0: return None
    lam = ((3 * x1 * x1 - 3) * pow(2 * y1, -1, _P256_P)) % _P256_P \
        if p == q else ((y2 - y1) * pow(x2 - x1, -1, _P256_P)) % _P256_P
    x3 = (lam * lam - x1 - x2) % _P256_P
    return x3, (lam * (x1 - x3) - y1) % _P256_P
def _p256_mul(k, p):
    r = None
    while k:
        if k & 1: r = _p256_add(r, p)
        p = _p256_add(p, p); k >>= 1
    return r
_P256_G = (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
           0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)
def _device_verify(pub, nonce, sig_b64):
    try:
        raw = _b64u_dec(sig_b64)
        if len(raw) != 64: return False
        r = int.from_bytes(raw[:32], "big"); s = int.from_bytes(raw[32:], "big")
    except Exception:
        return False
    if not (0 < r < _P256_N and 0 < s < _P256_N): return False
    z = int.from_bytes(hashlib.sha256(str(nonce).encode()).digest(), "big")
    w = pow(s, -1, _P256_N)
    pt = _p256_add(_p256_mul(z * w % _P256_N, _P256_G),
                   _p256_mul(r * w % _P256_N, _device_pub(pub)))
    return pt is not None and pt[0] % _P256_N == r
def _device_row(home, fp):
    return (home.get("devices") or {}).get(fp)
def _bind_device(home, scope, username, pub, name=""):
    fp = _device_fp(pub)
    devices = home.setdefault("devices", {})
    row = devices.get(fp)
    if row and row.get("scope") != scope:
        raise ValueError("this phone already belongs to account '" +
                         str(row.get("username")) + "' — one account per "
                         "phone. Log in as them, or transfer with their "
                         "password/recovery code.")
    if not row:
        row = {"id": secrets.token_urlsafe(9), "fp": fp, "scope": scope,
               "username": username, "name": str(name or "This phone")[:40],
               "bound": _stamp(), "last_seen": _stamp()}
        devices[fp] = row
    else:
        row["last_seen"] = _stamp()
        if name: row["name"] = str(name)[:40]
    return row
def _public_device(row):
    return {"id": row["id"], "name": row.get("name", "Phone"),
            "bound": row.get("bound", ""), "last_seen": row.get("last_seen", "")}
def _consume_challenge(home, pub, nonce, sig):
    fp = _device_fp(pub)
    challenges = home.setdefault("device_challenges", {})
    rec = challenges.pop(hashlib.sha256(str(nonce or "").encode())
                         .hexdigest(), None)
    if not rec or rec.get("fp") != fp or rec.get("exp", 0) < _now().timestamp():
        raise ValueError("challenge expired or already used — try again")
    if not _device_verify(pub, nonce, sig):
        raise ValueError("device signature doesn't verify — this phone "
                         "isn't the one that was bound")
    return fp
def device_action(action, session="", pub=None, name="", nonce="",
                  sig="", device_id="", username="", password="",
                  recovery_code="", revoke_others=False):
    action = str(action or "").lower()
    if action == "challenge":
        fp = _device_fp(pub)
        nonce = "devon-device:" + secrets.token_urlsafe(24)
        with _home_lock:
            home = load_home()
            ch = home.setdefault("device_challenges", {})
            now = _now().timestamp()
            for k in [k for k, v in ch.items() if v.get("exp", 0) < now]:
                ch.pop(k, None)
            ch[hashlib.sha256(nonce.encode()).hexdigest()] = \
                {"fp": fp, "exp": now + 300}
            save_home(home)
        return {"ok": True, "nonce": nonce}
    with _home_lock:
        home = load_home()
        if action == "recognize":
            fp = _consume_challenge(home, pub, nonce, sig)
            row = _device_row(home, fp)
            if not row:
                save_home(home)
                raise ValueError("this phone isn't bound to an account yet")
            row["last_seen"] = _stamp()
            token = _issue_session(home, row["scope"], row["username"],
                                   device_id=row["id"])
            save_home(home)
            return {"ok": True, "username": row["username"],
                    "session": token, "device": _public_device(row),
                    "state": personal_state(token)}
        if action == "transfer":
            # New phone, proven by password (or recovery code): bind it,
            # optionally revoke every older phone + their sessions.
            fp = _consume_challenge(home, pub, nonce, sig)
            key = str(username or "").strip().lower()
            _auth_gate(key)
            rec = (home.get("accounts") or {}).get(key)
            ok = bool(rec) and password and hmac.compare_digest(
                _pw_hash(str(password), rec["salt"]), rec["hash"])
            if not ok and rec and recovery_code and rec.get("recovery_hash"):
                code = re.sub(r"[^A-Za-z0-9]", "", str(recovery_code)).upper()
                ok = hmac.compare_digest(
                    _pw_hash(code, rec["recovery_salt"]), rec["recovery_hash"])
            if not ok:
                _auth_fail(key); save_home(home)
                raise ValueError("username or password doesn't match")
            row = _bind_device(home, rec["scope"], rec["username"], pub, name)
            if revoke_others:
                for fp2, r2 in list((home.get("devices") or {}).items()):
                    if fp2 != fp and r2.get("scope") == rec["scope"]:
                        home["devices"].pop(fp2, None)
                home["auth_sessions"] = {
                    k: v for k, v in (home.get("auth_sessions") or {}).items()
                    if v.get("scope") != rec["scope"]}
            token = _issue_session(home, rec["scope"], rec["username"],
                                   device_id=row["id"])
            save_home(home)
            return {"ok": True, "username": rec["username"],
                    "session": token, "device": _public_device(row),
                    "state": personal_state(token)}
        scope, _owner = scope_of(session, "")
        username = _username_of(home, scope)
        if not username:
            raise ValueError("log in first, then manage this phone")
        if action == "bind":
            _consume_challenge(home, pub, nonce, sig)
            row = _bind_device(home, scope, username, pub, name)
            save_home(home)
            return {"ok": True, "bound": True, "device": _public_device(row)}
        if action == "list":
            rows = [_public_device(r) for r in
                    (home.get("devices") or {}).values()
                    if r.get("scope") == scope]
            return {"ok": True, "devices": rows}
        if action == "rename":
            for r in (home.get("devices") or {}).values():
                if r.get("id") == device_id and r.get("scope") == scope:
                    r["name"] = str(name or "Phone")[:40]
                    save_home(home)
                    return {"ok": True, "device": _public_device(r)}
            raise ValueError("that device isn't on your account")
        if action == "revoke":
            for fp, r in list((home.get("devices") or {}).items()):
                if r.get("id") == device_id and r.get("scope") == scope:
                    home["devices"].pop(fp, None)
                    home["auth_sessions"] = {
                        k: v for k, v in
                        (home.get("auth_sessions") or {}).items()
                        if v.get("device_id") != device_id}
                    save_home(home)
                    return {"ok": True, "revoked": True}
            raise ValueError("that device isn't on your account")
        raise ValueError("unknown device action")

def chats_action(action, session="", owner_key="", chat_id="", title=""):
    action = str(action or "").lower()
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); scopes = home.setdefault("scopes", {})
        me = scopes.setdefault(scope, _blank())
        for k, v in _blank().items(): me.setdefault(k, v)
        chats = _ensure_chats(me)
        if action == "new":
            c = _new_chat(); chats.append(c); me["chats"] = chats[-50:]
            me["active_chat"] = c["id"]
        elif action in ("rename", "delete", "select", "pin", "archive"):
            target = next((c for c in chats if c["id"] == chat_id), None)
            if target is None: raise ValueError("that chat isn't in your account")
            if action == "rename":
                t = re.sub(r"\s+", " ", str(title or "")).strip()[:60]
                if not t: raise ValueError("give the chat a name")
                target["title"] = t; target["updated"] = _stamp()
            elif action == "select":
                me["active_chat"] = target["id"]; target["archived"] = False
            elif action == "pin":
                target["pinned"] = not target.get("pinned")
            elif action == "archive":
                target["archived"] = not target.get("archived")
                if target["archived"] and me.get("active_chat") == chat_id:
                    rest = [c for c in chats if c["id"] != chat_id and not c.get("archived")]
                    if rest: me["active_chat"] = rest[-1]["id"]
            else:
                me["chats"] = [c for c in chats if c["id"] != chat_id]
                if not me["chats"]: me["chats"] = [_new_chat()]
                if me.get("active_chat") == chat_id:
                    me["active_chat"] = me["chats"][-1]["id"]
        else:
            raise ValueError("unknown chat action")
        active = _active_chat(me)
        me["chat"] = list(active.get("messages") or [])[-100:]
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
# --- Complete system: artifacts, settings, tasks, memory, search, export ---
def _me_of(home, scope):
    me = home.setdefault("scopes", {}).setdefault(scope, _blank())
    for k, v in _blank().items(): me.setdefault(k, v)
    return me
def _ensure_artifact_ids(me):
    seen = set()
    for a in me.get("artifacts", []):
        if not isinstance(a, dict): continue
        if not a.get("id"):
            a["id"] = "art-" + hashlib.sha256(
                (str(a.get("title",""))+"\0"+str(a.get("content",""))+"\0"+str(a.get("created",""))).encode()
            ).hexdigest()[:12]
        if a["id"] in seen:  # duplicate identity: re-mint, never alias two artifacts
            a["id"] = secrets.token_urlsafe(9)
        seen.add(a["id"])
def _artifact_rows(me):
    _ensure_artifact_ids(me)
    rows = [a for a in me.get("artifacts", []) if isinstance(a, dict)]
    return sorted(rows, key=lambda a: (not a.get("pinned"), a.get("created","")), reverse=False)[::-1] if False else \
        sorted(rows, key=lambda a: (bool(a.get("pinned")), str(a.get("created",""))), reverse=True)
def _save_artifact(me, title, content, kind="note", summary=""):
    _ensure_artifact_ids(me)
    digest = hashlib.sha256((str(kind or "note")+"\0"+str(title or "Untitled")[:90]
                             +"\0"+str(content or "")[:20000]).encode()).hexdigest()
    for a in me.get("artifacts", []):
        if isinstance(a, dict) and a.get("digest") == digest:
            a["updated"] = _stamp(); return a  # same artifact, same identity
    art = {"digest": digest,"id": secrets.token_urlsafe(9), "title": str(title or "Untitled")[:90],
           "kind": str(kind or "note")[:24], "content": str(content or "")[:20000],
           "summary": str(summary or "")[:400], "pinned": False, "version": 1,
           "created": _stamp(), "updated": _stamp()}
    me["artifacts"] = (me.get("artifacts", []) + [art])[-100:]
    return art
def artifacts_action(action, session="", owner_key="", artifact_id="", title="", content="", kind="note"):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        if action == "create":
            if not str(content or "").strip(): raise ValueError("artifact needs content")
            _save_artifact(me, title, content, kind)
        elif action in ("pin", "delete", "rename"):
            target = next((a for a in me.get("artifacts", [])
                           if isinstance(a, dict) and a.get("id") == artifact_id), None)
            if target is None: raise ValueError("that artifact isn't in your home")
            if action == "pin": target["pinned"] = not target.get("pinned")
            elif action == "delete":
                me["artifacts"] = [a for a in me["artifacts"] if a.get("id") != artifact_id]
            else:
                t = re.sub(r"\s+", " ", str(title or "")).strip()[:90]
                if not t: raise ValueError("give the artifact a name")
                target["title"] = t; target["updated"] = _stamp()
                target["version"] = int(target.get("version") or 1) + 1
        elif action != "list":
            raise ValueError("unknown artifact action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))

# --- Locale: real country/state/city/language/timezone catalogs ---
# Compact rows: code|name|currency|primary tz|languages|states(; separated, optional)
_COUNTRY_ROWS = """NG|Nigeria|NGN|Africa/Lagos|en,yo,ha,ig|Abia;Adamawa;Akwa Ibom;Anambra;Bauchi;Bayelsa;Benue;Borno;Cross River;Delta;Ebonyi;Edo;Ekiti;Enugu;FCT - Abuja;Gombe;Imo;Jigawa;Kaduna;Kano;Katsina;Kebbi;Kogi;Kwara;Lagos;Nasarawa;Niger;Ogun;Ondo;Osun;Oyo;Plateau;Rivers;Sokoto;Taraba;Yobe;Zamfara
GH|Ghana|GHS|Africa/Accra|en,ak,ee|Greater Accra;Ashanti;Western;Eastern;Central;Volta;Northern;Upper East;Upper West;Bono;Bono East;Ahafo;Oti;Savannah;North East;Western North
KE|Kenya|KES|Africa/Nairobi|en,sw|Nairobi;Mombasa;Kisumu;Nakuru;Eldoret;Kiambu;Machakos;Kajiado;Nyeri;Meru;Kakamega;Kisii;Garissa;Turkana
ZA|South Africa|ZAR|Africa/Johannesburg|en,zu,xh,af|Gauteng;Western Cape;KwaZulu-Natal;Eastern Cape;Free State;Limpopo;Mpumalanga;North West;Northern Cape
EG|Egypt|EGP|Africa/Cairo|ar,en|Cairo;Giza;Alexandria;Dakahlia;Red Sea;Beheira;Faiyum;Gharbia;Ismailia;Monufia;Minya;Qalyubia;New Valley;Suez;Aswan;Assiut;Beni Suef;Port Said;Damietta;Sharkia;South Sinai;Kafr El Sheikh;Matrouh;Luxor;Qena;North Sinai;Sohag
MA|Morocco|MAD|Africa/Casablanca|ar,fr|Casablanca-Settat;Rabat-Salé-Kénitra;Marrakech-Safi;Fès-Meknès;Tanger-Tetouan-Al Hoceima;Souss-Massa;Oriental;Béni Mellal-Khénifra;Drâa-Tafilalet;Guelmim-Oued Noun;Laâyoune-Sakia El Hamra;Dakhla-Oued Ed-Dahab
DZ|Algeria|DZD|Africa/Algiers|ar,fr|Algiers;Oran;Constantine;Annaba;Blida;Tlemcen;Ouargla;Béjaïa;Sétif
TN|Tunisia|TND|Africa/Tunis|ar,fr|Tunis;Ariana;Ben Arous;Manouba;Sfax;Sousse;Monastir;Gabès
ET|Ethiopia|ETB|Africa/Addis_Ababa|am,en|Oromia;Amhara;Tigray;Sidama;Somali;Afar;Harari;Gambela;Benishangul-Gumuz;South West Ethiopia;Central Ethiopia;South Ethiopia;Addis Ababa;Dire Dawa
TZ|Tanzania|TZS|Africa/Dar_es_Salaam|sw,en|Dar es Salaam;Mwanza;Arusha;Dodoma;Mbeya;Morogoro;Tanga;Zanzibar
UG|Uganda|UGX|Africa/Kampala|en,sw|Central;Eastern;Northern;Western;Kampala
CI|Côte d'Ivoire|XOF|Africa/Abidjan|fr|Abidjan;Yamoussoukro;Bouaké;Daloa;San Pedro
CM|Cameroon|XAF|Africa/Douala|fr,en|Centre;Littoral;West;Northwest;Southwest;Adamawa;East;Far North;North;South
SN|Senegal|XOF|Africa/Dakar|fr,wo|Dakar;Thiès;Saint-Louis;Diourbel;Kaolack
ML|Mali|XOF|Africa/Bamako|fr,bm|Bamako;Sikasso;Ségou;Kayes;Koulikoro
BF|Burkina Faso|XOF|Africa/Ouagadougou|fr|Centre;Hauts-Bassins;Centre-Ouest;Boucle du Mouhoun
AO|Angola|AOA|Africa/Luanda|pt|Luanda;Benguela;Huíla;Cabinda;Huambo
MZ|Mozambique|MZN|Africa/Maputo|pt|Maputo;Sofala;Nampula;Zambezia;Tete
ZM|Zambia|ZMW|Africa/Lusaka|en| Lusaka;Copperbelt;Southern;Eastern;Central
ZW|Zimbabwe|USD|Africa/Harare|en,sn,nd|Harare;Bulawayo;Manicaland;Mashonaland Central;Mashonaland East;Mashonaland West;Masvingo;Matabeleland North;Matabeleland South;Midlands
RW|Rwanda|RWF|Africa/Kigali|rw,en,fr|Kigali;Northern;Southern;Eastern;Western
US|United States|USD|America/New_York|en,es|Alabama;Alaska;Arizona;Arkansas;California;Colorado;Connecticut;Delaware;District of Columbia;Florida;Georgia;Hawaii;Idaho;Illinois;Indiana;Iowa;Kansas;Kentucky;Louisiana;Maine;Maryland;Massachusetts;Michigan;Minnesota;Mississippi;Missouri;Montana;Nebraska;Nevada;New Hampshire;New Jersey;New Mexico;New York;North Carolina;North Dakota;Ohio;Oklahoma;Oregon;Pennsylvania;Rhode Island;South Carolina;South Dakota;Tennessee;Texas;Utah;Vermont;Virginia;Washington;West Virginia;Wisconsin;Wyoming
CA|Canada|CAD|America/Toronto|en,fr|Alberta;British Columbia;Manitoba;New Brunswick;Newfoundland and Labrador;Nova Scotia;Ontario;Prince Edward Island;Quebec;Saskatchewan;Northwest Territories;Nunavut;Yukon
MX|Mexico|MXN|America/Mexico_City|es|Mexico City;Jalisco;Nuevo León;Puebla;Guanajuato;Veracruz;Yucatán;Quintana Roo;Baja California;Chihuahua
BR|Brazil|BRL|America/Sao_Paulo|pt|São Paulo;Rio de Janeiro;Minas Gerais;Bahia;Paraná;Rio Grande do Sul;Pernambuco;Ceará;Pará;Santa Catarina;Goiás;Maranhão;Amazonas;Distrito Federal
AR|Argentina|ARS|America/Argentina/Buenos_Aires|es|Buenos Aires;Córdoba;Santa Fe;Mendoza;Tucumán;Salta
CL|Chile|CLP|America/Santiago|es|Santiago;Valparaíso;Biobío;Antofagasta;La Araucanía
CO|Colombia|COP|America/Bogota|es|Bogotá;Antioquia;Valle del Cauca;Atlántico;Santander
PE|Peru|PEN|America/Lima|es,qu|Arequipa;Cusco;La Libertad;Lima;Piura
GB|United Kingdom|GBP|Europe/London|en|England;Scotland;Wales;Northern Ireland
IE|Ireland|EUR|Europe/Dublin|en,ga|Leinster;Munster;Connacht;Ulster
FR|France|EUR|Europe/Paris|fr|Île-de-France;Auvergne-Rhône-Alpes;Hauts-de-France;Nouvelle-Aquitaine;Occitanie;Grand Est;Provence-Alpes-Côte d'Azur;Pays de la Loire;Bretagne;Normandie
DE|Germany|EUR|Europe/Berlin|de|Bavaria;Baden-Württemberg;North Rhine-Westphalia;Berlin;Hamburg;Hesse;Saxony;Lower Saxony
ES|Spain|EUR|Europe/Madrid|es,ca,gl,eu|Andalusia;Catalonia;Madrid;Valencia;Galicia;Castile and León;Basque Country;Canary Islands
PT|Portugal|EUR|Europe/Lisbon|pt|Lisbon;Porto;Braga;Coimbra;Faro;Aveiro
IT|Italy|EUR|Europe/Rome|it|Lombardy;Lazio;Campania;Sicily;Veneto;Emilia-Romagna;Piedmont;Apulia;Tuscany
NL|Netherlands|EUR|Europe/Amsterdam|nl|North Holland;South Holland;Utrecht;North Brabant;Gelderland
BE|Belgium|EUR|Europe/Brussels|nl,fr,de|Flanders;Wallonia;Brussels
CH|Switzerland|CHF|Europe/Zurich|de,fr,it|Zurich;Bern;Vaud;Aargau;St. Gallen;Geneva
AT|Austria|EUR|Europe/Vienna|de|Vienna;Lower Austria;Upper Austria;Styria;Tyrol
SE|Sweden|SEK|Europe/Stockholm|sv|Stockholm;Västra Götaland;Skåne;Uppsala
NO|Norway|NOK|Europe/Oslo|no|Oslo;Viken;Vestland;Trøndelag;Rogaland
DK|Denmark|DKK|Europe/Copenhagen|da|Capital Region;Central Denmark;Southern Denmark;North Denmark;Zealand
FI|Finland|EUR|Europe/Helsinki|fi,sv|Uusimaa;Pirkanmaa;Southwest Finland;North Ostrobothnia
PL|Poland|PLN|Europe/Warsaw|pl|Masovia;Silesia;Greater Poland;Lesser Poland;Lower Silesia
CZ|Czechia|CZK|Europe/Prague|cs|Prague;Central Bohemia;South Moravia;Moravian-Silesian
GR|Greece|EUR|Europe/Athens|el|Attica;Central Macedonia;Thessaly;Crete
TR|Türkiye|TRY|Europe/Istanbul|tr|Istanbul;Ankara;Izmir;Bursa;Antalya
UA|Ukraine|UAH|Europe/Kyiv|uk|Kyiv;Lviv;Odesa;Dnipro;Kharkiv
RU|Russia|RUB|Europe/Moscow|ru|Moscow;Saint Petersburg;Novosibirsk;Yekaterinburg;Kazan
SA|Saudi Arabia|SAR|Asia/Riyadh|ar|Riyadh;Makkah;Eastern Province;Madinah;Asir
AE|United Arab Emirates|AED|Asia/Dubai|ar,en|Dubai;Abu Dhabi;Sharjah;Ajman;Ras Al Khaimah;Fujairah;Umm Al Quwain
QA|Qatar|QAR|Asia/Qatar|ar,en|Doha;Al Rayyan;Al Wakrah;Al Khor
KW|Kuwait|KWD|Asia/Kuwait|ar,en|Capital;Hawalli;Farwaniya;Ahmadi;Jahra;Mubarak Al-Kabeer
IL|Israel|ILS|Asia/Jerusalem|he,ar,en|Jerusalem;Tel Aviv;Haifa;Central;Southern;Northern
IR|Iran|IRR|Asia/Tehran|fa|Tehran;Isfahan;Fars;Razavi Khorasan;Khuzestan
IQ|Iraq|IQD|Asia/Baghdad|ar,ku|Baghdad;Basra;Erbil;Nineveh;Najaf
PK|Pakistan|PKR|Asia/Karachi|ur,en|Punjab;Sindh;Khyber Pakhtunkhwa;Balochistan;Islamabad
IN|India|INR|Asia/Kolkata|hi,en,bn,te,mr,ta,ur,gu,kn,ml,pa|Andhra Pradesh;Arunachal Pradesh;Assam;Bihar;Chhattisgarh;Goa;Gujarat;Haryana;Himachal Pradesh;Jharkhand;Karnataka;Kerala;Madhya Pradesh;Maharashtra;Manipur;Meghalaya;Mizoram;Nagaland;Odisha;Punjab;Rajasthan;Sikkim;Tamil Nadu;Telangana;Tripura;Uttar Pradesh;Uttarakhand;West Bengal;Delhi;Jammu and Kashmir;Ladakh;Puducherry
BD|Bangladesh|BDT|Asia/Dhaka|bn,en|Dhaka;Chattogram;Khulna;Rajshahi;Barishal;Sylhet;Rangpur;Mymensingh
LK|Sri Lanka|LKR|Asia/Colombo|si,ta,en|Western;Central;Southern;Northern;Eastern
NP|Nepal|NPR|Asia/Kathmandu|ne,en|Bagmati;Gandaki;Lumbini;Koshi;Madhesh
CN|China|CNY|Asia/Shanghai|zh|Beijing;Shanghai;Guangdong;Jiangsu;Zhejiang;Sichuan;Hubei;Hunan;Fujian;Shandong
JP|Japan|JPY|Asia/Tokyo|ja|Tokyo;Osaka;Kyoto;Hokkaido;Aichi;Fukuoka;Kanagawa
KR|South Korea|KRW|Asia/Seoul|ko|Seoul;Busan;Incheon;Daegu;Gyeonggi
TW|Taiwan|TWD|Asia/Taipei|zh|Taipei;New Taipei;Taichung;Kaohsiung;Tainan
HK|Hong Kong|HKD|Asia/Hong_Kong|zh,en|Hong Kong Island;Kowloon;New Territories
SG|Singapore|SGD|Asia/Singapore|en,zh,ms,ta|Central;East;North;North-East;West
MY|Malaysia|MYR|Asia/Kuala_Lumpur|ms,en,zh,ta|Kuala Lumpur;Selangor;Johor;Penang;Sabah;Sarawak;Perak
ID|Indonesia|IDR|Asia/Jakarta|id|Jakarta;West Java;East Java;Central Java;Bali;North Sumatra;South Sulawesi
TH|Thailand|THB|Asia/Bangkok|th|Bangkok;Chiang Mai;Phuket;Khon Kaen;Nakhon Ratchasima
VN|Vietnam|VND|Asia/Ho_Chi_Minh|vi|Ho Chi Minh City;Hanoi;Da Nang;Hai Phong;Can Tho
PH|Philippines|PHP|Asia/Manila|en,tl|Metro Manila;Cebu;Davao;Calabarzon;Central Luzon
MM|Myanmar|MMK|Asia/Yangon|my|Yangon;Mandalay;Naypyidaw;Shan;Sagaing
KH|Cambodia|KHR|Asia/Phnom_Penh|km|Phnom Penh;Siem Reap;Battambang;Preah Sihanouk
AU|Australia|AUD|Australia/Sydney|en|New South Wales;Victoria;Queensland;Western Australia;South Australia;Tasmania;Australian Capital Territory;Northern Territory
NZ|New Zealand|NZD|Pacific/Auckland|en,mi|Auckland;Wellington;Canterbury;Waikato;Bay of Plenty
FJ|Fiji|FJD|Pacific/Fiji|en,fj|Central;Western;Northern;Eastern
JM|Jamaica|JMD|America/Jamaica|en|Kingston;St Andrew;St Catherine;St James;Clarendon
TT|Trinidad and Tobago|TTD|America/Port_of_Spain|en|Port of Spain;San Fernando;Chaguanas;Arima
GY|Guyana|GYD|America/Guyana|en|Demerara-Mahaica;East Berbice-Corentyne;Essequibo Islands-West Demerara
BS|Bahamas|BSD|America/Nassau|en|New Providence;Grand Bahama;Abaco;Eleuthera
BB|Barbados|BBD|America/Barbados|en|Saint Michael;Christ Church;Saint Philip;Saint James
IS|Iceland|ISK|Atlantic/Reykjavik|is|Capital Region;Southern;Western;Northern;Eastern
MT|Malta|EUR|Europe/Malta|mt,en|Malta;Gozo
CY|Cyprus|EUR|Asia/Nicosia|el,tr,en|Nicosia;Limassol;Larnaca;Famagusta;Paphos
EE|Estonia|EUR|Europe/Tallinn|et|Harju;Tartu;Ida-Viru;Pärnu
LV|Latvia|EUR|Europe/Riga|lv|Riga;Vidzeme;Latgale;Kurzeme;Zemgale
LT|Lithuania|EUR|Europe/Vilnius|lt|Vilnius;Kaunas;Klaipėda;Šiauliai
SK|Slovakia|EUR|Europe/Bratislava|sk|Bratislava;Košice;Prešov;Žilina
SI|Slovenia|EUR|Europe/Ljubljana|sl|Ljubljana;Maribor;Celje;Kranj
HR|Croatia|EUR|Europe/Zagreb|hr|Zagreb;Split-Dalmatia;Primorje-Gorski Kotar;Osijek-Baranja
RS|Serbia|RSD|Europe/Belgrade|sr|Belgrade;Vojvodina;Šumadija;Southern and Eastern Serbia
BA|Bosnia and Herzegovina|BAM|Europe/Sarajevo|bs,hr,sr|Federation of Bosnia and Herzegovina;Republika Srpska;Brčko District
ME|Montenegro|EUR|Europe/Podgorica|cnr|Podgorica;Nikšić;Herceg Novi;Bar
AL|Albania|ALL|Europe/Tirane|sq|Tirana;Durrës;Vlorë;Shkodër
MK|North Macedonia|MKD|Europe/Skopje|mk|Skopje;Bitola;Kumanovo;Prilep
BG|Bulgaria|BGN|Europe/Sofia|bg|Sofia;Plovdiv;Varna;Burgas
RO|Romania|RON|Europe/Bucharest|ro|Bucharest;Cluj;Timiș;Iași;Constanța
HU|Hungary|HUF|Europe/Budapest|hu|Budapest;Pest;Borsod-Abaúj-Zemplén;Csongrád-Csanád
"""
_LANGUAGES = [("en","English"),("yo","Yorùbá"),("ha","Hausa"),("ig","Igbo"),("pcm","Nigerian Pidgin"),("fr","Français"),("es","Español"),("pt","Português"),("ar","العربية"),("de","Deutsch"),("it","Italiano"),("nl","Nederlands"),("ru","Русский"),("uk","Українська"),("pl","Polski"),("tr","Türkçe"),("fa","فارسی"),("ur","اردو"),("hi","हिन्दी"),("bn","বাংলা"),("pa","ਪੰਜਾਬੀ"),("gu","ગુજરાતી"),("mr","मराठी"),("ta","தமிழ்"),("te","తెలుగు"),("kn","ಕನ್ನಡ"),("ml","മലയാളം"),("si","සිංහල"),("ne","नेपाली"),("zh","中文"),("ja","日本語"),("ko","한국어"),("vi","Tiếng Việt"),("th","ไทย"),("id","Bahasa Indonesia"),("ms","Bahasa Melayu"),("tl","Tagalog"),("sw","Kiswahili"),("am","አማርኛ"),("ak","Akan"),("ee","Ewe"),("wo","Wolof"),("bm","Bamanankan"),("zu","isiZulu"),("xh","isiXhosa"),("af","Afrikaans"),("sn","chiShona"),("rw","Kinyarwanda"),("he","עברית"),("el","Ελληνικά"),("cs","Čeština"),("sk","Slovenčina"),("sl","Slovenščina"),("hr","Hrvatski"),("sr","Српски"),("bs","Bosanski"),("bg","Български"),("ro","Română"),("hu","Magyar"),("sv","Svenska"),("no","Norsk"),("da","Dansk"),("fi","Suomi"),("is","Íslenska"),("ga","Gaeilge"),("cy","Cymraeg"),("et","Eesti"),("lv","Latviešu"),("lt","Lietuvių"),("sq","Shqip"),("mk","Македонски"),("my","မြန်မာ"),("km","ខ្មែរ"),("lo","ລາວ"),("ka","ქართული"),("hy","Հայերեն"),("az","Azərbaycan"),("kk","Қазақша"),("uz","Oʻzbek"),("qu","Runasimi"),("mi","te reo Māori"),("fj","Na Vosa Vakaviti")]
def _countries():
    out=[]
    for row in _COUNTRY_ROWS.strip().splitlines():
        f=row.split("|"); out.append({"code":f[0],"name":f[1],"currency":f[2],"timezone":f[3],
            "languages":f[4].split(","),"states":[x.strip() for x in f[5].split(";")] if len(f)>5 else []})
    return out
def locale_catalog():
    from zoneinfo import available_timezones
    countries=_countries()
    return {"countries":countries,
            "languages":[{"code":c,"name":n} for c,n in _LANGUAGES],
            "timezones":sorted(t for t in available_timezones() if "/" in t or t=="UTC"),
            "currencies":sorted({c["currency"] for c in countries})}
def _ip_fetch(ip):
    for url in (f"https://ipapi.co/{ip}/json/", f"http://ip-api.com/json/{ip}?fields=status,countryCode,country,regionName,city,timezone,currency"):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"devon-locale/1.0"})
            with urllib.request.urlopen(req,timeout=6) as r: d=json.loads(r.read().decode())
            if d.get("country_code") or d.get("countryCode"):
                return {"country_code":d.get("country_code") or d.get("countryCode"),
                        "country_name":d.get("country_name") or d.get("country"),
                        "region":d.get("region") or d.get("regionName"),"city":d.get("city"),
                        "timezone":d.get("timezone"),"currency":d.get("currency"),
                        "languages":d.get("languages") or ""}
        except Exception: continue
    return {}
def detect_locale(ip="", browser=None, fetcher=None):
    browser=browser or {}; ip=str(ip or "").split(",")[0].strip()
    import ipaddress
    public=False
    try: public=ipaddress.ip_address(ip).is_global
    except Exception: pass
    d=(fetcher or _ip_fetch)(ip) if public else {}
    if d.get("country_code"):
        return {"source":"ip","country":d["country_code"],"country_name":d.get("country_name",""),
                "state":d.get("region",""),"city":d.get("city",""),
                "timezone":d.get("timezone",""),"currency":d.get("currency",""),
                "language":(str(d.get("languages") or "").split(",")[0].split("-")[0] or "")}
    tz=str(browser.get("timezone") or ""); lang=str(browser.get("language") or "").split("-")[0]
    match=next((c for c in _countries() if c["timezone"]==tz),None)
    return {"source":"browser" if (tz or lang) else "none",
            "country":match["code"] if match else "","country_name":match["name"] if match else "",
            "state":"","city":"","timezone":tz,
            "currency":match["currency"] if match else "","language":lang}
def locale_action(action="catalog", ip="", browser=None):
    if action=="detect": return {"detected":detect_locale(ip,browser)}
    if action=="catalog": return {"catalog":locale_catalog()}
    raise ValueError("unknown locale action")

def settings_action(action, session="", owner_key="", settings=None, profile=None):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        cur = dict(_blank()["settings"]); cur.update(me.get("settings") or {})
        for k, v in (settings or {}).items():
            if k == "theme" and v in ("auto", "aurora", "light", "midnight"): cur[k] = v
            elif k == "style" and v in ("concise", "balanced", "detailed"): cur[k] = v
            elif k in ("voice", "suggestions", "reduced_motion", "notifications", "proactive"): cur[k] = bool(v)
            elif k == "units" and v in ("metric", "imperial"): cur[k] = v
            elif k == "date_format" and v in ("dmy", "mdy", "ymd"): cur[k] = v
            elif k == "time_format" and v in ("24h", "12h"): cur[k] = v
            elif k == "week_start" and v in ("monday", "sunday", "saturday"): cur[k] = v
            elif k in ("units", "date_format", "time_format", "week_start"):
                raise ValueError(f"that {k.replace('_',' ')} isn't recognised")
        me["settings"] = cur
        for field in ("name", "country", "state", "city", "timezone", "language", "pronouns", "currency"):
            if profile and field in profile:
                val = re.sub(r"\s+", " ", str(profile[field] or "")).strip()[:80]
                if field == "country" and val and val.upper() not in {c["code"] for c in _countries()}:
                    raise ValueError("that country isn't recognised")
                if field == "country": val = val.upper()
                if field == "language" and val and val.lower() not in {c for c,_ in _LANGUAGES}:
                    raise ValueError("that language isn't recognised")
                if field == "language": val = val.lower()
                if field == "currency" and val and val.upper() not in {c["currency"] for c in _countries()}:
                    raise ValueError("that currency isn't recognised")
                if field == "currency": val = val.upper()
                if field == "timezone" and val:
                    try:
                        from zoneinfo import ZoneInfo; ZoneInfo(val)
                    except Exception: raise ValueError("that timezone isn't recognised")
                if val:
                    old = me.setdefault("identity", {}).get(field)
                    if old and old != val:
                        me.setdefault("fact_history", []).append(
                            {"field": field, "was": old, "now": val, "t": _stamp()})
                    me["identity"][field] = val
                    me.setdefault("identity_since", {})[field] = _stamp()
                else:
                    (me.get("identity") or {}).pop(field, None)
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
def tasks_action(action, session="", owner_key="", index=-1, text="", due=""):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        tasks = me.setdefault("tasks", [])
        if action == "add":
            t = str(text or "").strip()[:200]
            if not t: raise ValueError("task needs text")
            d = str(due or "").strip()[:16]
            if d and not re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2})?", d): raise ValueError("due date must be YYYY-MM-DD")
            tasks.append({"text": t, "done": False, "t": _stamp(), **({"due": d} if d else {})}); me["tasks"] = tasks[-100:]
        elif action in ("toggle", "delete"):
            if not (0 <= int(index) < len(tasks)): raise ValueError("no task there")
            if action == "toggle": tasks[int(index)]["done"] = not tasks[int(index)].get("done")
            else: tasks.pop(int(index))
        elif action == "clear_done":
            me["tasks"] = [t for t in tasks if not t.get("done")]
        elif action == "delete_reminder":
            rems = me.setdefault("reminders", [])
            if not (0 <= int(index) < len(rems)): raise ValueError("no reminder there")
            rems.pop(int(index))
        else: raise ValueError("unknown task action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
def memory_action(action, session="", owner_key="", text=""):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        if action == "delete_fact":
            me["facts"] = [f for f in _fact_list(me) if _fact_text(f) != str(text)]
        elif action == "add_fact":
            t = str(text or "").strip()[:300]
            if not t or _secret_shaped(t): raise ValueError("that fact can't be stored")
            me["facts"] = (_fact_list(me) + [{"text": t, "t": _stamp(), "source": "taught"}])[-100:]
        else: raise ValueError("unknown memory action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
def notes_action(action, session="", owner_key="", index=-1, text=""):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        if action == "add":
            t = str(text or "").strip()[:500]
            if not t: raise ValueError("note needs text")
            me["notes"] = (me.setdefault("notes", []) + [{"t": _stamp(), "text": t}])[-100:]
        elif action == "delete":
            notes = me.setdefault("notes", [])
            if not (0 <= int(index) < len(notes)): raise ValueError("no note there")
            notes.pop(int(index))
        elif action == "journal_add":
            t = str(text or "").strip()[:500]
            if not t: raise ValueError("journal entry needs text")
            me["journal"] = (me.setdefault("journal", []) + [{"t": _stamp(), "text": t}])[-200:]
        else: raise ValueError("unknown note action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
def search_all(session="", owner_key="", query=""):
    scope, is_owner = scope_of(session, owner_key)
    q = str(query or "").strip().lower()
    if len(q) < 2: return {"hits": []}
    with _home_lock:
        home = load_home(); me = _me_of(home, scope); hits = []
        for c in _ensure_chats(me):
            for m in c.get("messages", []):
                blob = str(m.get("you","")) + " " + str(m.get("devon",""))
                if q in blob.lower():
                    hits.append({"kind": "chat", "id": c["id"], "title": c.get("title",""),
                                 "snippet": blob[:180]})
        for a in me.get("artifacts", []):
            if q in (str(a.get("title","")) + " " + str(a.get("content",""))).lower():
                hits.append({"kind": "artifact", "id": a.get("id"), "title": a.get("title",""),
                             "snippet": str(a.get("summary") or a.get("content",""))[:180]})
        for t in me.get("tasks", []):
            if q in str(t.get("text","")).lower():
                hits.append({"kind": "task", "title": t.get("text",""), "snippet": ""})
        for n in me.get("notes", []):
            if q in str(n.get("text", "")).lower():
                hits.append({"kind": "note", "title": n.get("text", ""), "snippet": ""})
        for j in me.get("journal", []):
            if q in str(j.get("text", "")).lower():
                hits.append({"kind": "journal", "title": j.get("text", ""), "snippet": ""})
        for g in me.get("goals") or []:
            if q in str(g.get("text","")).lower():
                hits.append({"kind": "goal", "id": g.get("id"), "title": g.get("text",""), "snippet": ""})
        for e in me.get("events") or []:
            if q in str(e.get("text","")).lower():
                hits.append({"kind": "event", "id": e.get("id"), "title": e.get("text",""), "snippet": e.get("start","")})
        for fl in me.get("files") or []:
            if q in (str(fl.get("name","")) + " " + str(fl.get("preview",""))).lower():
                hits.append({"kind": "file", "id": fl.get("id"), "title": fl.get("name",""),
                             "snippet": str(fl.get("preview",""))[:180]})
        for f in _fact_list(me):
            if q in _fact_text(f).lower():
                hits.append({"kind": "memory", "title": _fact_text(f), "snippet": ""})
        return {"hits": hits[:30]}
def export_data(session="", owner_key=""):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        clean = {k: v for k, v in me.items() if k not in ("idem", "connectors")}
        return {"exported": _stamp(), "account": _username_of(home, scope),
                "scope": "owner" if is_owner else "user" if _username_of(home, scope) else "guest",
                "home": clean}

# --- System organs: recurring schedules, goals, calendar, import ------
# Devon-grade completeness: a personal agent must run recurring work,
# track durable goals, hold a calendar, and restore its own export.
def _activity(me, kind, text):
    me["activity"] = (me.get("activity") or [])[-199:] + \
        [{"t": _stamp(), "kind": kind, "text": str(text)[:200]}]
_CADENCES = ("daily", "weekdays", "weekly")
def _next_due(cadence, at, loc):
    hh, mm = int(at[:2]), int(at[3:5])
    cand = loc.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if cand <= loc: cand += datetime.timedelta(days=1)
    if cadence == "weekly" and cand.date() == loc.date():
        cand += datetime.timedelta(days=7)
    while cadence == "weekdays" and cand.weekday() >= 5:
        cand += datetime.timedelta(days=1)
    return cand.strftime("%Y-%m-%d %H:%M")
def _advance_due(row, loc):
    cadence, at = row.get("cadence", "daily"), row.get("at", "09:00")
    nxt = _next_due(cadence, at, loc)
    if cadence == "weekly":
        base = datetime.datetime.strptime(row.get("next_due") or nxt, "%Y-%m-%d %H:%M")
        while base.strftime("%Y-%m-%d %H:%M") <= loc.strftime("%Y-%m-%d %H:%M"):
            base += datetime.timedelta(days=7)
        nxt = base.strftime("%Y-%m-%d %H:%M")
    row["next_due"] = nxt
def schedules_action(action, session="", owner_key="", schedule_id="",
                     text="", cadence="daily", at="09:00", kind="notify"):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        rows = me.setdefault("schedules", [])
        if action == "add":
            t = str(text or "").strip()[:200]
            if not t: raise ValueError("schedule needs text")
            if cadence not in _CADENCES: raise ValueError("cadence must be daily, weekdays or weekly")
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(at or "")):
                raise ValueError("time must be HH:MM")
            loc, _tz = _local_now(me)
            if kind not in ("notify", "job"):
                raise ValueError("schedule kind must be notify or job")
            row = {"id": secrets.token_hex(6), "text": t, "cadence": cadence,
                   "at": at, "active": True, "fires": 0, "t": _stamp(),
                   "kind": kind, "last_status": "", "last_receipt": "",
                   "next_due": _next_due(cadence, at, loc)}
            rows.append(row); me["schedules"] = rows[-50:]
            _activity(me, "schedule", f"{cadence} {at}: {t}")
        elif action in ("pause", "resume", "delete"):
            row = next((r for r in rows if r.get("id") == schedule_id), None)
            if row is None: raise ValueError("no schedule there")
            if action == "delete": rows.remove(row)
            else:
                row["active"] = action == "resume"
                if row["active"]:
                    loc, _tz = _local_now(me); _advance_due(row, loc)
            _activity(me, "schedule", f"{action}: {row.get('text','')}")
        else: raise ValueError("unknown schedule action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
def _goal_row(g):
    target = float(g.get("target") or 0); prog = float(g.get("progress") or 0)
    return {**g, "pct": int(min(100, prog * 100 / target)) if target else 0}
def goals_action(action, session="", owner_key="", goal_id="", text="",
                 target=0, unit="", amount=0):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        rows = me.setdefault("goals", [])
        if action == "add":
            t = str(text or "").strip()[:200]
            if not t: raise ValueError("goal needs text")
            try: tgt = float(target or 0)
            except (TypeError, ValueError): raise ValueError("target must be a number")
            if tgt <= 0: raise ValueError("goal needs a positive target")
            rows.append({"id": secrets.token_hex(6), "text": t, "target": tgt,
                         "unit": str(unit or "")[:30], "progress": 0,
                         "streak": 0, "last_checkin": "", "checkins": [],
                         "done": False, "t": _stamp()})
            me["goals"] = rows[-50:]; _activity(me, "goal", f"new goal: {t}")
        elif action in ("progress", "checkin", "delete", "complete"):
            row = next((r for r in rows if r.get("id") == goal_id), None)
            if row is None: raise ValueError("no goal there")
            if action == "delete": rows.remove(row)
            elif action == "progress":
                row["progress"] = max(0, float(row.get("progress") or 0) + float(amount or 0))
                if row["progress"] >= float(row.get("target") or 0): row["done"] = True
                _activity(me, "goal", f"progress {row['progress']}/{row['target']}: {row['text']}")
            elif action == "complete":
                row["done"] = True; _activity(me, "goal", f"completed: {row['text']}")
            else:
                today = _local_now(me)[0].strftime("%Y-%m-%d")
                yday = (_local_now(me)[0] - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
                if row.get("last_checkin") != today:
                    row["streak"] = int(row.get("streak") or 0) + 1 \
                        if row.get("last_checkin") == yday else 1
                    row["last_checkin"] = today
                row["checkins"] = (row.get("checkins") or [])[-49:] + \
                    [{"t": _stamp(), "text": str(text or "")[:200]}]
                _activity(me, "goal", f"check-in: {row['text']}")
        else: raise ValueError("unknown goal action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
def calendar_action(action, session="", owner_key="", event_id="", text="",
                    start="", end="", place=""):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        rows = me.setdefault("events", [])
        if action == "add":
            t = str(text or "").strip()[:200]
            if not t: raise ValueError("event needs a title")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", str(start or "")):
                raise ValueError("start must be YYYY-MM-DD HH:MM")
            e = str(end or "")
            if e and (not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", e) or e <= start):
                raise ValueError("end must be after start")
            rows.append({"id": secrets.token_hex(6), "text": t, "start": start,
                         "end": e, "place": str(place or "")[:120], "t": _stamp()})
            rows.sort(key=lambda r: r["start"]); me["events"] = rows[-200:]
            _activity(me, "event", f"{start}: {t}")
        elif action == "delete":
            row = next((r for r in rows if r.get("id") == event_id), None)
            if row is None: raise ValueError("no event there")
            rows.remove(row); _activity(me, "event", f"deleted: {row['text']}")
        elif action == "ics":
            def esc(x): return str(x).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")
            lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Devon//Canary//EN"]
            for r in rows:
                lines += ["BEGIN:VEVENT", f"UID:{r['id']}@devon-canary",
                          "DTSTART:" + r["start"].replace("-", "").replace(":", "").replace(" ", "T") + "00",
                          "SUMMARY:" + esc(r["text"])]
                if r.get("end"):
                    lines.append("DTEND:" + r["end"].replace("-", "").replace(":", "").replace(" ", "T") + "00")
                if r.get("place"): lines.append("LOCATION:" + esc(r["place"]))
                lines.append("END:VEVENT")
            lines.append("END:VCALENDAR")
            return {"ics": "\r\n".join(lines) + "\r\n", "events": len(rows)}
        else: raise ValueError("unknown calendar action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))
_IMPORT_KEYS = ("facts", "identity", "notes", "tasks", "reminders", "journal",
                "schedules", "goals", "events", "artifacts", "settings")
def import_data(session="", owner_key="", payload=None, mode="merge"):
    if payload is None and isinstance(owner_key, (dict, str)) and owner_key:
        payload, owner_key = owner_key, ""
    if isinstance(payload, str):
        try: payload = json.loads(payload)
        except ValueError: raise ValueError("import payload is not valid JSON")
    if not isinstance(payload, dict) or not isinstance(payload.get("home"), dict):
        raise ValueError("import needs a Devon export object with a home")
    if mode not in ("merge", "replace"): raise ValueError("mode must be merge or replace")
    scope, is_owner = scope_of(session, owner_key)
    src = payload["home"]
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        for key in _IMPORT_KEYS:
            val = src.get(key)
            if val is None: continue
            if key == "facts":
                clean = [f for f in val if not _secret_shaped(_fact_text(f))] \
                    if isinstance(val, list) else []
                if mode == "replace": me["facts"] = clean[-100:]
                else:
                    have = {_fact_text(f) for f in _fact_list(me)}
                    me["facts"] = (_fact_list(me) +
                        [f for f in clean if _fact_text(f) not in have])[-100:]
            elif key in ("identity", "settings"):
                if isinstance(val, dict):
                    clean = {k: v for k, v in val.items()
                             if not _secret_shaped(f"{k}={v}")}
                    me[key] = clean if mode == "replace" else {**me.get(key, {}), **clean}
            elif isinstance(val, list):
                clean = [x for x in val if not _secret_shaped(json.dumps(x, default=str))]
                if mode == "replace": me[key] = clean[-200:]
                else:
                    have = {json.dumps(x, sort_keys=True, default=str) for x in me.get(key) or []}
                    me[key] = ((me.get(key) or []) +
                        [x for x in clean if json.dumps(x, sort_keys=True, default=str) not in have])[-200:]
        # Never import credentials, push endpoints, browser cookies or sessions.
        _activity(me, "import", f"{mode} import from export {payload.get('exported','')}")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))

# --- Files library + generic per-user connectors (refill organs) -----
_FILE_MAX = 2_000_000
def _file_meta(f):
    return {k: f.get(k, "") for k in ("id", "name", "mime", "size", "preview", "t", "sha256")}
def files_action(action, session="", owner_key="", file_id="", name="",
                 mime="", data_b64="", query=""):
    scope, is_owner = scope_of(session, owner_key)
    action = str(action or "").lower()
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        rows = me.setdefault("files", [])
        if action == "upload":
            nm = re.sub(r"[\\/:*?\"<>|]+", "_", str(name or "file")).strip()[:120] or "file"
            try: raw = base64.b64decode(str(data_b64 or ""), validate=True)
            except Exception: raise ValueError("file data is not valid base64")
            if not raw: raise ValueError("file is empty")
            if len(raw) > _FILE_MAX: raise ValueError("file too large — 2 MB max per file")
            if len(rows) >= 50: raise ValueError("files library full (50) — delete one first")
            text = raw.decode("utf-8", "replace")
            printable = sum(c.isprintable() or c in "\n\t" for c in text[:2000])
            preview = re.sub(r"\s+", " ", text).strip()[:400] if printable > len(text[:2000]) * 0.8 else ""
            row = {"id": secrets.token_hex(8), "name": nm,
                   "mime": str(mime or "application/octet-stream")[:80],
                   "size": len(raw), "preview": preview, "t": _stamp(),
                   "sha256": hashlib.sha256(raw).hexdigest()[:16],
                   "data_b64": base64.b64encode(raw).decode()}
            rows.append(row); _activity(me, "file", f"uploaded {nm} ({len(raw)} bytes)")
        elif action in ("download", "delete", "attach", "read"):
            row = next((r for r in rows if r.get("id") == file_id), None)
            if row is None: raise ValueError("that file isn't in your library")
            if action == "download":
                return {"ok": True, "file": _file_meta(row), "data_b64": row.get("data_b64", "")}
            if action == "read":
                return {"ok": True, "file": _file_meta(row),
                        "text": base64.b64decode(row.get("data_b64", "")).decode("utf-8", "replace")[:20000]}
            if action == "delete":
                rows.remove(row); _activity(me, "file", f"deleted {row.get('name','')}")
            else:  # attach to chat work: artifact Devon can cite + activity
                text = base64.b64decode(row.get("data_b64", "")).decode("utf-8", "replace")
                _save_artifact(me, f"📎 {row.get('name','file')}", text[:20000],
                               kind="file", summary=(row.get("preview") or "")[:200])
                _activity(me, "file", f"attached {row.get('name','')} to chat work")
        elif action == "list":
            q = str(query or "").lower()
            out = [_file_meta(r) for r in rows
                   if not q or q in (r.get("name", "") + " " + r.get("preview", "")).lower()]
            return {"ok": True, "files": out}
        else: raise ValueError("unknown files action")
        save_home(home)
        return _state_of(me, scope, is_owner, _username_of(home, scope))

def _connector_http(url, headers):
    """One GET, no redirects (auth header must never bounce hosts)."""
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={"User-Agent": "Devon/1.0", **headers})
    try:
        with opener.open(req, timeout=12) as r:
            return r.status, r.read(200_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(20_000).decode("utf-8", "replace")
def _connector_public(me):
    return [{"name": n, "base_url": r.get("base_url", ""),
             "auth_header": r.get("auth_header", ""),
             "auth_masked": "••••" + r.get("auth_last4", ""),
             "test_path": r.get("test_path", "/"), "created": r.get("created", ""),
             "last_test": r.get("last_test", ""), "last_status": r.get("last_status", "")}
            for n, r in sorted((me.get("connectors") or {}).items())]
def _connector_call_user(me, name, path):
    rec = (me.get("connectors") or {}).get(str(name or "").lower())
    if not rec: raise ValueError(f"no connector named {name} — add it in Connectors")
    rel = str(path or "/")
    if not rel.startswith("/") or rel.startswith("//") or ".." in rel:
        raise ValueError("connector path must be a relative /path")
    url = rec["base_url"].rstrip("/") + rel
    _public_url_guard(url)
    headers = {}
    if rec.get("auth_enc"):
        headers[rec.get("auth_header") or "Authorization"] = _tg_decrypt(rec["auth_enc"])
    status, body = _connector_http(url, headers)
    return status, body
def connectors_action(action, session="", owner_key="", name="", base_url="",
                      auth_header="Authorization", auth_value="", test_path="/", path=""):
    scope, is_owner = scope_of(session, owner_key)
    action = str(action or "").lower()
    with _home_lock:
        home = load_home(); username = _username_of(home, scope); me = _me_of(home, scope)
    if not username and not is_owner:
        raise ValueError("create an account first — connector keys bind to your account home")
    if action == "add":
        nm = re.sub(r"[^a-z0-9_-]", "", str(name or "").lower())[:32]
        if not nm: raise ValueError("connector needs a name (letters, numbers, -_)")
        base = str(base_url or "").strip().rstrip("/")
        if not base.startswith("https://"):
            raise ValueError("connector base URL must be https")
        _public_url_guard(base + "/", resolve=False)
        hdr = str(auth_header or "Authorization").strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,60}", hdr):
            raise ValueError("auth header name looks wrong")
        tp = str(test_path or "/")
        if not tp.startswith("/") or ".." in tp: raise ValueError("test path must be a relative /path")
        val = str(auth_value or "")
        with _home_lock:
            home = load_home(); me = _me_of(home, scope)
            conns = me.setdefault("connectors", {})
            if nm not in conns and len(conns) >= 10:
                raise ValueError("connector limit reached (10)")
            conns[nm] = {"base_url": base, "auth_header": hdr,
                         "auth_enc": _tg_encrypt(val) if val else None,
                         "auth_last4": val[-4:] if val else "",
                         "test_path": tp, "created": _stamp(),
                         "last_test": "", "last_status": ""}
            _activity(me, "connector", f"added connector {nm} ({base})")
            save_home(home)
            return _state_of(me, scope, is_owner, username)
    if action == "delete":
        with _home_lock:
            home = load_home(); me = _me_of(home, scope)
            if str(name).lower() not in (me.get("connectors") or {}):
                raise ValueError("no connector there")
            del me["connectors"][str(name).lower()]
            _activity(me, "connector", f"deleted connector {name}")
            save_home(home)
            return _state_of(me, scope, is_owner, username)
    if action in ("test", "call"):
        with _home_lock:
            home = load_home(); me = copy.deepcopy(_me_of(home, scope))
        rec = (me.get("connectors") or {}).get(str(name or "").lower())
        if not rec: raise ValueError("no connector there")
        status, body = _connector_call_user(me, name, path or rec.get("test_path", "/"))
        detail = re.sub(r"\s+", " ", body).strip()[:400]
        with _home_lock:
            home = load_home(); me2 = _me_of(home, scope)
            r2 = (me2.get("connectors") or {}).get(str(name or "").lower())
            if r2: r2["last_test"] = _stamp(); r2["last_status"] = f"HTTP {status}"
            _activity(me2, "connector", f"{action} {name}: HTTP {status}")
            save_home(home)
        return {"ok": 200 <= status < 300, "status": status, "detail": detail,
                "name": str(name).lower()}
    if action == "list":
        with _home_lock:
            home = load_home(); me = _me_of(home, scope)
            return {"ok": True, "connectors": _connector_public(me)}
    raise ValueError("unknown connectors action")


def _now(): return datetime.datetime.now(datetime.timezone.utc)
def _stamp(): return _now().strftime("%Y-%m-%d %H:%M UTC")
def fetch_json(url, timeout=10, connector="research"):
    def _once():
        req = urllib.request.Request(url, headers={"User-Agent":"devon-personal"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(500_000).decode("utf-8"))
    return _connector_call(connector, _once, retries=1)
def tool_weather(place):
    g = fetch_json("https://geocoding-api.open-meteo.com/v1/search?count=1&name="
                   + urllib.parse.quote(place), connector="weather")
    if not g.get("results"): return f"I couldn't find '{place}' on the map."
    r0 = g["results"][0]
    w = fetch_json("https://api.open-meteo.com/v1/forecast?current="
                   "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
                   f"&latitude={r0['latitude']}&longitude={r0['longitude']}", connector="weather")
    c = w["current"]
    codes={0:"clear sky",1:"mostly clear",2:"partly cloudy",3:"overcast",
           45:"fog",48:"rime fog",51:"light drizzle",53:"drizzle",55:"dense drizzle",
           56:"freezing drizzle",57:"freezing drizzle",61:"light rain",63:"rain",
           65:"heavy rain",66:"freezing rain",67:"freezing rain",71:"light snow",
           73:"snow",75:"heavy snow",77:"snow grains",80:"light rain showers",
           81:"rain showers",82:"violent rain showers",85:"snow showers",
           86:"snow showers",95:"thunderstorm",96:"thunderstorm with hail",
           99:"thunderstorm with hail"}
    return (f"{r0['name']}, {r0.get('country','')}: {c['temperature_2m']}°C, "
            f"{codes.get(c['weather_code'],'code '+str(c['weather_code']))}, "
            f"humidity {c['relative_humidity_2m']}%, wind {c['wind_speed_10m']} km/h. "
            f"(Open-Meteo, live)")
def tool_news():
    d = fetch_json("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=5", connector="news")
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
HELP = ("I'm Devon — I live on this Sprite and I remember you between visits. Doors: Do my day · Life ops · Research desk · Money desk · Health & study · Create studio · Repo rescue · Memory vault — or just give me a messy job. Try:\n"
 "• remember that my sister's birthday is in June\n"
 "• what do you know about me? · why do you know my city? · forget my city\n"
 "• add task: book the dentist\n"
 "• remind me to drink water tomorrow\n"
 "• note: gift idea for Mum — a plant\n"
 "• journal: shipped the personal rebuild today\n"
 "• brief me  ·  weather in your city  ·  news  ·  time\n"
 "• my repos / open issues / open PRs  (live via GitHub connector)\n"
 "• /game  ·  mines 100 3  ·  slots 100 x5  ·  duel 100  ·  daily quests\n"
 "• generate image of a purple robot ninja, anime style  (free, no key)\n"
 "• calc 15% of 240000 → calc 0.15*240000\n"
 "• birth a tool that flags stale repos (one of my tools, not my whole personality)\n"
 "• Artifacts panel: every finished job is saved there — pin, rename, download.\n"
 "• Settings panel: profile, theme, reply style, voice, export my data, recovery code.")
DOORS = {
 "day":      {"label":"🌅 Do my day", "deliver":"a timed sequence for today/tomorrow: now, next, later, tonight; protect one deep-work block and one rest block"},
 "life":     {"label":"🧩 Life ops", "deliver":"one finished brief: what matters today, errands/reminders sorted, weather-aware moves, nothing left dangling"},
 "research": {"label":"🔎 Research desk", "deliver":"a sourced mini-brief: what the evidence says, where sources agree/disagree, what is still unknown, a decision or next probe; cite source names inline, never invent a source"},
 "money":    {"label":"💰 Money desk", "deliver":"a money plan with real arithmetic shown: goal, gap, per-day/per-week amount needed, what to cut or claim first; wallet figures are in-app Devon coins, say so; no financial-advice guarantees"},
 "health":   {"label":"🌿 Health & study", "deliver":"a realistic health+study day: study blocks with breaks, movement that fits the weather, sleep/wind-down; general wellness only, no diagnosis, name that limit once"},
 "create":   {"label":"🎨 Create studio", "deliver":"a creation pack: 3 angles/hooks, an outline or shot list, a caption draft, and a posting checklist; grounded in the user's notes/journal/news evidence"},
 "repo":     {"label":"🛠 Repo rescue", "deliver":"a sequenced ship plan from the GitHub evidence: fix order, what to ship first, risks, next 3 actions"},
 "memory":   {"label":"🧠 Memory vault", "deliver":"a memory audit: what Devon knows, what changed, gaps worth teaching, and one thing to forget or correct; only from stored memory evidence"},
}
def classify_door(msg):
    low=msg.lower()
    for key,pat in (("research",r"research desk|research|investigate|compare|deep dive|what is the evidence"),
                    ("money",r"money desk|budget|save up|saving|spend|afford|money plan|₦|naira"),
                    ("health",r"health & study|health:|health|study|exam|fitness|workout|sleep|revision|learn .+ in"),
                    ("create",r"create studio|create:|write (a|me)|poem|content|post ideas|caption|video idea|write a post|creator"),
                    ("memory",r"memory vault|memory audit|audit what you know"),
                    ("repo",r"repo rescue|repos|github|open issues|ship plan|pull request"),
                    ("life",r"life ops|brief me|errands|life admin|handle this messy"),
                    ("day",r"do my day|plan my|my tomorrow|my day|schedule")):
        if re.search(pat,low): return key
    return "day"
def tool_research(topic):
    topic=re.sub(r"(?i)research desk[:\s]*|research[:\s]*|investigate|deep dive( on)?|compare","",topic).strip(" :?.")[:120] or "personal agents"
    out=[f"Topic: {topic}"]
    d=fetch_json("https://hn.algolia.com/api/v1/search?hitsPerPage=5&query="+urllib.parse.quote(topic))
    hits=d.get("hits") or []
    out.append("Hacker News (Algolia, live): "+("; ".join(f"{h.get('title')} ({h.get('points',0)} pts, {h.get('num_comments',0)} comments)" for h in hits) or "no hits"))
    w=fetch_json("https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=3&srsearch="+urllib.parse.quote(topic))
    rows=(w.get("query") or {}).get("search") or []
    out.append("Wikipedia (live): "+("; ".join(re.sub(r"<[^>]+>","",r.get("title","")+": "+r.get("snippet",""))[:220] for r in rows) or "no hits"))
    return "\n".join(out)
def tool_money(me,msg):
    w=me["wallet"]; amounts=[int(a.replace(",","")) for a in re.findall(r"(?:₦|NGN\s*)?([\d,]{4,})",msg)]
    lines=[f"Devon wallet (in-app coins): 🪙{w['balance']:,}; daily quests earned by playing (say 'daily quests')",
           "Recent wallet history: "+(", ".join(w.get("history",[])[-5:]) or "none")]
    if amounts:
        goal=max(amounts); gap=max(0,goal-w["balance"])
        lines.append(f"Arithmetic (calc tool): goal {goal:,} coins − wallet {w['balance']:,} = gap {gap:,}; "
                     f"that is {gap/30:,.0f} coins/day over 30 days or {gap/7:,.0f} coins/day over 7 days; "
                     f"quest/game earnings close it — say 'daily quests' to see today's board.")
    return "\n".join(lines)
# ---- Planner-JSON + validator ------------------------------------------
# The brain must return ONE JSON object; anything else is repaired
# deterministically into the same shape (never shown raw, never faked).
# Validator: caps, dedupe, markdown strip, due dates never in the past
# (past dues are shifted forward and the repair is named in the plan).
def _clean_text(s, cap=220):
    s = re.sub(r"[*_`#>]+", "", _dejson(s))
    s = re.sub(r"\s+", " ", s).strip(" -•\t")
    return s[:cap].strip()
def _norm_key(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()
def _repair_due(due, now, repairs):
    """Return ISO due ('YYYY-MM-DD' or 'YYYY-MM-DD HH:MM') >= now, or ''."""
    due = str(due or "").strip()
    if not due: return ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:[T ](\d{1,2}):(\d{2}))?", due)
    if not m:
        repairs.append(f"dropped unparseable due {due[:24]!r}")
        return ""
    try:
        day = datetime.date.fromisoformat(m.group(1))
    except ValueError:
        repairs.append(f"dropped invalid due {due[:24]!r}")
        return ""
    if m.group(2) is None:
        if day < now.date():
            repairs.append(f"due {day} was in the past -> {now.date()}")
            day = now.date()
        return day.isoformat()
    cand = datetime.datetime(day.year, day.month, day.day,
                             int(m.group(2)), int(m.group(3)),
                             tzinfo=now.tzinfo)
    if cand < now:
        orig = cand
        while cand < now:
            cand += datetime.timedelta(days=1)
        repairs.append(f"due {orig:%Y-%m-%d %H:%M} was in the past "
                       f"-> {cand:%Y-%m-%d %H:%M}")
    return cand.strftime("%Y-%m-%d %H:%M")
def _plan_items(rows, now, repairs, cap, with_detail=False):
    out, seen = [], set()
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict):
            title = _clean_text(r.get("title") or r.get("action")
                                or r.get("step") or r.get("text"))
            due = _repair_due(r.get("due") or r.get("when"), now, repairs)
            detail = _clean_text(r.get("detail") or r.get("why"), 300)
        else:
            title, due, detail = _clean_text(r), "", ""
        key = _norm_key(title)
        if len(title) < 3 or key in seen: continue
        seen.add(key)
        item = {"title": title, "due": due}
        if with_detail and detail: item["detail"] = detail
        out.append(item)
        if len(out) >= cap: break
    return out
def validate_plan(obj, now):
    repairs = []
    if not isinstance(obj, dict): obj = {}
    plan = {"summary": _clean_text(obj.get("summary"), 300),
            "goal": _clean_text(obj.get("goal"), 200) or "Finish the job",
            "steps": _plan_items(obj.get("steps"), now, repairs, 8, True),
            "next_actions": _plan_items(obj.get("next_actions")
                                        or obj.get("next"), now,
                                        repairs, 3),
            "risks": [], "done_already": [], "repairs": repairs}
    for field, cap in (("risks", 5), ("done_already", 5)):
        seen = set()
        for r in obj.get(field) if isinstance(obj.get(field), list) else []:
            t = _clean_text(r.get("title") if isinstance(r, dict) else r)
            if len(t) >= 3 and _norm_key(t) not in seen:
                seen.add(_norm_key(t)); plan[field].append(t)
            if len(plan[field]) >= cap: break
    if not plan["next_actions"] and plan["steps"]:
        plan["next_actions"] = [{"title": s["title"], "due": s["due"]}
                                for s in plan["steps"][:3]]
        repairs.append("next_actions derived from first steps")
    return plan
def _plan_from_markdown(raw, now):
    goal, steps, nxt, risks, section = "", [], [], [], "steps"
    for line in str(raw).splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"[|\-:\s]+", line): continue
        low = line.lower().strip("*# ")
        if low.startswith("next action"): section = "next"; continue
        if low.startswith(("risk", "blocker")): section = "risks"; continue
        if low.startswith("goal") and not goal:
            goal = _clean_text(re.sub(r"(?i)^goal:?\s*", "", line)); continue
        if _JSONISH.search(line): line = _dejson(line)
        cells = [c.strip() for c in line.strip("|").split("|") if c.strip()]
        text = _clean_text(" — ".join(cells) if len(cells) > 1 else line)
        if len(text) < 3 or text.lower() in ("time — task", "task"): continue
        if section == "next": nxt.append(text)
        elif section == "risks": risks.append(text)
        else: steps.append(text)
    return validate_plan({"goal": goal, "steps": steps,
                          "next_actions": nxt, "risks": risks}, now)
def _close_truncated(blob):
    """Close brackets/strings a token-cap truncation left open."""
    stack, in_str, esc = [], False, False
    for ch in blob:
        if in_str:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == '"': in_str = False
            continue
        if ch == '"': in_str = True
        elif ch in "{[": stack.append(ch)
        elif ch in "}]" and stack: stack.pop()
    out = blob.rstrip().rstrip(",")
    if in_str: out += '"'
    out = re.sub(r':\s*$', ': ""', out)
    return out + "".join("}" if c == "{" else "]" for c in reversed(stack))
def _plan_from_fields(text, now):
    """Last resort: pull goal/summary/titles out of broken JSON text."""
    def field(name):
        m = re.search(r'"' + name + r'"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
        if not m: return ""
        try: return json.loads('"' + m.group(1) + '"')
        except ValueError: return m.group(1)
    items = [{"title": t, "due": d, "detail": det} for t, d, det in
             re.findall(r'"title"\s*:\s*"((?:[^"\\]|\\.)*)"'
                        r'(?:\s*,\s*"due"\s*:\s*"([^"]*)")?'
                        r'(?:\s*,\s*"detail"\s*:\s*"((?:[^"\\]|\\.)*)")?',
                        text)]
    if not items: return None
    risks = []
    rm = re.search(r'"risks"\s*:\s*\[([^\]]*)', text)
    if rm: risks = re.findall(r'"((?:[^"\\]|\\.)*)"', rm.group(1))
    return validate_plan({"summary": field("summary"),
                          "goal": field("goal"), "steps": items,
                          "next_actions": items[:3], "risks": risks}, now)
def parse_planner(raw, now):
    """(plan, how): 'planner-json' | 'planner-repaired'. Never raw."""
    text = re.sub(r"(?is)<think>.*?(?:</think>|$)", "",
                  str(raw or "")).strip()
    cand = re.sub(r"^```(?:json)?\s*|\s*```$", "", text,
                  flags=re.IGNORECASE | re.MULTILINE).strip()
    blobs = [cand]
    if "{" in cand:
        frag = cand[cand.find("{"):]
        blobs += [frag[:frag.rfind("}") + 1] if "}" in frag else frag,
                  _close_truncated(frag)]
    for blob in blobs:
        if not blob: continue
        try:
            obj = json.loads(blob)
        except ValueError:
            continue
        if isinstance(obj, dict) and (obj.get("steps")
                                      or obj.get("next_actions")):
            return validate_plan(obj, now), "planner-json"
    if _JSONISH.search(cand):
        plan = _plan_from_fields(cand, now)
        if plan: return plan, "planner-repaired"
    return _plan_from_markdown(text, now), "planner-repaired"
def render_plan(plan):
    lines = [f"Goal: {plan['goal']}"]
    if plan.get("done_already"):
        lines.append("Already done: " + "; ".join(plan["done_already"]))
    if plan.get("steps"):
        lines.append("Plan:")
        for i, s in enumerate(plan["steps"], 1):
            due = f" (due {s['due']})" if s.get("due") else ""
            det = f" — {s['detail']}" if s.get("detail") else ""
            lines.append(f"{i}. {s['title']}{due}{det}")
    if plan.get("next_actions"):
        lines.append("Next 3 actions:")
        for a in plan["next_actions"]:
            due = f" (due {a['due']})" if a.get("due") else ""
            lines.append(f"- {a['title']}{due}")
    if plan.get("risks"):
        lines.append("Risks: " + "; ".join(plan["risks"]))
    return "\n".join(lines)
_GENERIC_ACTIONS = {"pick the first open item above",
                    "report back here for the next step",
                    "timebox 45 minutes on it"}
def _add_job_tasks(me, plan, receipt):
    """Next-actions -> tasks, capped + deduped + receipt-linked, so
    repeated door runs cannot pollute the task list without bound."""
    open_tasks = [t for t in me["tasks"] if not t.get("done")]
    known = {_norm_key(t["text"]) for t in open_tasks}
    added = 0
    for a in plan.get("next_actions", []):
        if len(open_tasks) + added >= 12: break
        key = _norm_key(a["title"])
        if key in known or key in _GENERIC_ACTIONS: continue
        known.add(key); added += 1
        me["tasks"] = (me["tasks"] + [{
            "text": a["title"], "done": False, "t": _stamp(),
            "due": a.get("due", ""), "source": "job:" + receipt}])[-100:]
    return added

def _pretty_due(due):
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?: (\d{2}:\d{2}))?", str(due or ""))
    if not m: return ""
    try:
        day = datetime.date.fromisoformat(m.group(1))
    except ValueError:
        return str(due)
    return day.strftime("%a %d %b") + (f" {m.group(2)}" if m.group(2) else "")
def plan_summary(plan):
    """The bubble: brain summary (or honest deterministic one) + next."""
    head = (plan.get("summary") or "").strip()
    if not head:
        head = "Done — " + plan["goal"].rstrip(".") + "."
    elif head[-1] not in ".!?":
        head += "."
    nxt = plan.get("next_actions") or []
    if nxt:
        first = nxt[0]["title"]
        due = _pretty_due(nxt[0].get("due"))
        head += f" First move: {first}" + (f" ({due})" if due else "") + "."
    return head + "\nSaved to your home — tap Thinking for the full steps."

# --- General task engine: tasks nobody coded for ----------------------
# A door is a predicted shape; this is the unpredicted one. The brain
# decomposes any task into steps over a tool registry (real tools:
# calc/weather/news/research/github/fetch/memory/tasks/notes/artifact/
# sandbox), the executor runs them in sequence gathering evidence, a
# blocked step recovers via a named fallback, and when no tool fits the
# brain births one — AST-whitelisted, sandbox-tested, saved per-user,
# reused next time. Every run ends as artifact + receipt + next actions.
import ast as _ast, ipaddress as _ip, socket as _socket
_SANDBOX_IMPORTS = {"math", "json", "datetime", "statistics", "re",
                    "fractions", "decimal", "itertools", "collections"}
def _sandbox_check(code):
    try: tree = _ast.parse(str(code or ""))
    except SyntaxError as e: raise ValueError(f"sandbox code doesn't parse: {e.msg}")
    for node in _ast.walk(tree):
        if isinstance(node, (_ast.Import, _ast.ImportFrom)):
            mods = [a.name for a in node.names] \
                if isinstance(node, _ast.Import) else \
                [(node.module or "")]
            if any(m not in _SANDBOX_IMPORTS for m in mods):
                raise ValueError("sandbox refuses import: " + ", ".join(mods))
        if isinstance(node, _ast.Constant) and isinstance(node.value, str) \
                and re.search(r"\{[^}]*\.[_A-Za-z]", node.value):
            raise ValueError("sandbox refuses format attribute traversal")
        if isinstance(node, _ast.Attribute) and node.attr.startswith("_"):
            raise ValueError("sandbox refuses private attribute access")
        if isinstance(node, _ast.Name) and node.id in (
                "open", "eval", "exec", "compile", "__import__", "input",
                "globals", "locals", "vars", "getattr", "setattr"):
            raise ValueError(f"sandbox refuses {node.id}")
    return tree
_SANDBOX_RUNNER = r'''
import sys, json, builtins
payload = json.load(sys.stdin)
allowed = {"math","json","datetime","statistics","re","fractions",
           "decimal","itertools","collections"}
real_import = builtins.__import__
def guarded(name, *a, **k):
    if name not in allowed:
        raise ImportError("import refused: " + name)
    return real_import(name, *a, **k)
safe = {n: getattr(builtins, n) for n in
        ("abs","all","any","bool","dict","divmod","enumerate","float",
         "format","int","len","list","max","min","pow","print","range",
         "repr","reversed","round","set","sorted","str","sum","tuple",
         "zip","isinstance","ValueError","TypeError","KeyError",
         "ZeroDivisionError","Exception")}
safe["__import__"] = guarded
_budget = [20000]
_real_print = print
def _capped_print(*a, **k):
    text = " ".join(str(x) for x in a)
    _budget[0] -= len(text)
    if _budget[0] < 0: raise ValueError("sandbox output limit")
    _real_print(*a, **k)
safe["print"] = _capped_print
env = {"__builtins__": safe}
exec(payload["code"], env)
if payload.get("call"):
    out = env[payload["call"]](payload.get("arg"))
    print(json.dumps({"result": out}, default=str))
'''
def sandbox_python(code, call="", arg=None, timeout=4):
    """Run untrusted-ish code isolated: AST whitelist first, then a
    subprocess with no site, restricted builtins/imports, hard timeout.
    Refusals raise ValueError naming the guard — never silent."""
    _sandbox_check(code)
    try:
        import resource
        def _limits():
            resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
            resource.setrlimit(resource.RLIMIT_AS,
                               (256 * 1024 * 1024, 256 * 1024 * 1024))
    except Exception:
        _limits = None
    try:
        p = subprocess.run([sys.executable, "-I", "-c", _SANDBOX_RUNNER],
                           input=json.dumps({"code": str(code),
                                             "call": call, "arg": arg}),
                           capture_output=True, text=True, timeout=timeout,
                           env={"PATH": "/usr/bin:/bin",
                                "PYTHONHASHSEED": "0"},
                           preexec_fn=_limits)
    except subprocess.TimeoutExpired:
        raise ValueError("sandbox timed out — code ran too long")
    if p.returncode != 0:
        tail = (p.stderr or "").strip().splitlines()
        raise ValueError("sandbox error: " + (tail[-1][:200] if tail else "?"))
    return p.stdout.strip()[:4000]
def _public_url_guard(url, resolve=True):
    """SSRF guard for one hop: http(s), no credentials, host resolves
    to public addresses only. Called again on every redirect hop."""
    u = urllib.parse.urlsplit(str(url or ""))
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("fetch needs a public http(s) URL")
    if u.username or u.password:
        raise ValueError("fetch refused: credentials in URL")
    if u.port and u.port not in (80, 443):
        raise ValueError("fetch refused: non-standard port")
    try:
        _lit = _ip.ip_address(u.hostname)
        if not _lit.is_global: raise ValueError("fetch refused: non-public address")
    except ValueError as e:
        if "non-public" in str(e): raise
    if not resolve: return str(url)
    try:
        infos = _socket.getaddrinfo(u.hostname, None)
    except OSError:
        raise ValueError("that host doesn't resolve")
    for info in infos:
        ip = _ip.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError("fetch refused: non-public address")
    return str(url)
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
def _fetch_once(url, timeout=10):
    opener = urllib.request.build_opener(
        _NoRedirect, urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={"User-Agent": "Devon/1.0"})
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read(200_001)
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            return e.code, dict(e.headers or {}), b""
        raise
def tool_fetch_url(url):
    """Fetch a public page as evidence. Redirects are followed manually
    (max 3) and every hop re-runs the SSRF guard, so a public URL
    cannot bounce Devon into loopback/private/metadata space."""
    def _run():
        cur = _public_url_guard(url)
        for _hop in range(4):
            status, headers, raw_b = _fetch_once(cur, timeout=10)
            if status in (301, 302, 303, 307, 308):
                loc = headers.get("Location") or headers.get("location")
                if not loc:
                    raise ValueError("fetch redirect without location")
                nxt = urllib.parse.urljoin(cur, loc)
                if cur.startswith("https://") and nxt.startswith("http://"):
                    raise ValueError("fetch refused: https downgrade redirect")
                cur = _public_url_guard(nxt)
                continue
            if len(raw_b) > 200_000:
                raw_b = raw_b[:200_000]
            raw = raw_b.decode("utf-8", "replace")
            text = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
            text = re.sub(r"<[^>]+>", " ", text)
            return re.sub(r"\s+", " ", text).strip()[:3000]
        raise ValueError("fetch refused: too many redirects")
    return _connector_call("fetch", _run, retries=0)
def _birth_tool(me, name, purpose, sample):
    """No tool fits -> birth one: brain writes solve(x), whitelist +
    sandbox test on the sample, saved per-user for reuse."""
    name = re.sub(r"[^a-z0-9_]", "_", str(name or "tool").lower())[:32]
    raw = groq_chat(me, "Write ONE Python function solve(x) that does: "
                    + str(purpose)[:300] + ". Reply with ONLY the code, "
                    "no markdown. Imports allowed: math, json, datetime, "
                    "statistics, re. No file/network access.", max_tokens=600)
    code = re.sub(r"^```(?:python)?|```$", "", raw.strip(),
                  flags=re.M).strip()
    _sandbox_check(code)
    out = sandbox_python(code, call="solve", arg=sample)
    result = json.loads(out.splitlines()[-1])["result"]
    me.setdefault("born_tools", {})[name] = {
        "code": code, "purpose": str(purpose)[:200],
        "born": _stamp(), "uses": 1}
    return f"born tool {name}({sample!r}) = {result} — saved to your home, reusable"
def _run_born(me, name, arg):
    row = (me.get("born_tools") or {}).get(str(name))
    if not row: raise ValueError(f"no born tool named {name}")
    out = sandbox_python(row["code"], call="solve", arg=arg)
    row["uses"] = row.get("uses", 0) + 1
    return f"{name}({arg!r}) = {json.loads(out.splitlines()[-1])['result']}"
def _files_read_tool(me, query):
    q = str(query or "").lower()
    for r in me.get("files") or []:
        if not q or q in (r.get("name", "") + " " + r.get("preview", "")).lower():
            return (r.get("name", "file") + ":\n" +
                    base64.b64decode(r.get("data_b64", "")).decode("utf-8", "replace")[:3000])
    raise ValueError("no file in your library matches that")
def _tool_registry(me, is_owner):
    return {
        "calc": ("arithmetic, args {expr}",
                 lambda a: str(tool_calc(str(a.get("expr", ""))))),
        "weather": ("live weather, args {place}",
                    lambda a: tool_weather(str(a.get("place", "")))),
        "news": ("live headlines", lambda a: tool_news()),
        "research": ("HN+Wikipedia live, args {topic}",
                     lambda a: tool_research(str(a.get("topic", "")))),
        "github.repos": ("user repos via connector",
                         lambda a: tool_github("repos", is_owner)),
        "github.issues": ("open issues via connector",
                          lambda a: tool_github("issues", is_owner)),
        "fetch": ("public web page text, args {url}",
                  lambda a: tool_fetch_url(str(a.get("url", "")))),
        "browser": ("Devon's own browser: open page, title/text/links, args {url}",
                    lambda a: tool_browser(str(a.get("url", "")))),
        "memory": ("what Devon knows about this user",
                   lambda a: _memory_text(me)),
        "tasks.add": ("add a task, args {text}",
                      lambda a: (me.setdefault("tasks", []).append(
                          {"text": str(a.get("text", ""))[:200],
                           "done": False, "t": _stamp()}),
                          "task added")[1]),
        "notes.add": ("save a note, args {text}",
                      lambda a: (me.setdefault("notes", []).append(
                          {"text": str(a.get("text", ""))[:500],
                           "t": _stamp()}), "note saved")[1]),
        "artifact.save": ("save deliverable, args {title,content}",
                          lambda a: (_save_artifact(
                              me, str(a.get("title", "Result"))[:90],
                              str(a.get("content", ""))[:4000],
                              kind="general"), "artifact saved")[1]),
        "sandbox": ("run Python (math/json/datetime/statistics/re), "
                    "args {code}; print the result",
                    lambda a: sandbox_python(str(a.get("code", "")))),
        "birth": ("create a new tool when none fits, args "
                  "{name,purpose,sample}",
                  lambda a: _birth_tool(me, a.get("name"),
                                        a.get("purpose"), a.get("sample"))),
        "born": ("run a previously born tool, args {name,arg}",
                 lambda a: _run_born(me, a.get("name"), a.get("arg"))),
        "connector.call": ("call user's own API connector, args {name,path}",
                 lambda a: (lambda r: f"HTTP {r[0]}: {r[1][:1500]}")(
                     _connector_call_user(me, a.get("name"), a.get("path", "/")))),
        "files.read": ("read a file from user's library by name/query, args {query}",
                 lambda a: _files_read_tool(me, a.get("query", ""))),
    }
_TOOL_META = {  # kind drives dedupe/recovery law; arg types validated
    "calc": ("read", {"expr": str}), "weather": ("read", {"place": str}),
    "news": ("read", {}), "research": ("read", {"topic": str}),
    "github.repos": ("read", {}), "github.issues": ("read", {}),
    "fetch": ("read", {"url": str}), "memory": ("read", {}),
    "tasks.add": ("write", {"text": str}),
    "notes.add": ("write", {"text": str}),
    "artifact.save": ("write", {"title": str, "content": str}),
    "sandbox": ("read", {"code": str}),
    "birth": ("write", {"name": str, "purpose": str}),
    "born": ("read", {"name": str}),
    "connector.call": ("read", {"name": str, "path": str}),
    "files.read": ("read", {"query": str}),
}
def _validate_step(st, registry):
    if not isinstance(st, dict):
        raise ValueError("plan step is not an object")
    tool = st.get("tool")
    if not isinstance(tool, str) or tool not in registry:
        raise ValueError(f"unknown tool {tool!r}")
    args = st.get("args") or {}
    if not isinstance(args, dict):
        raise ValueError(f"{tool} args must be an object")
    for field, typ in _TOOL_META.get(tool, ("read", {}))[1].items():
        if field in args and not isinstance(args[field], typ):
            raise ValueError(f"{tool}.{field} must be {typ.__name__}")
    return tool, args
def _chain_args(args, outputs):
    """{{stepN}} / {{prev}} in string args = earlier step output."""
    def sub(v):
        if isinstance(v, str):
            def rep(m):
                key = m.group(1)
                idx = len(outputs) if key == "prev" else int(key[4:])
                if not (1 <= idx <= len(outputs)):
                    raise ValueError(f"step reference {key} has no output yet")
                return outputs[idx - 1][:500]
            return re.sub(r"\{\{(step\d+|prev)\}\}", rep, v)
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        if isinstance(v, list):
            return [sub(x) for x in v]
        return v
    return sub(args)
def general_job(me, msg, is_owner):
    """Unpredicted task -> decompose -> validated, chained execution ->
    evidence ledger -> artifact + receipt. Status is complete only if
    every step ran; partial/blocked is named in the reply, never
    dressed as success. Duplicate write steps execute once."""
    loc, tzn = _local_now(me)
    registry = _tool_registry(me, is_owner)
    catalog = "\n".join(f"- {k}: {v[0]}" for k, v in registry.items())
    born = ", ".join(sorted((me.get("born_tools") or {}).keys())) or "none"
    prompt = (f"TASK from user: {msg}\nNow is "
              f"{loc.strftime('%A %d %B %Y %H:%M')} {tzn}.\n"
              "You are Devon's general executor. Decompose this task "
              "into at most 6 tool steps. Tools:\n" + catalog +
              f"\nBorn tools already saved: {born} (run via 'born').\n"
              "Later steps may reference earlier output as {{step1}} "
              "or {{prev}} inside string args. "
              "If no tool can do a step, use 'birth' to create one. "
              "Reply ONLY one JSON object: {\"summary\": str, \"steps\": "
              "[{\"tool\": str, \"args\": {}, \"why\": str}], "
              "\"next_actions\": [str]}. summary: 1-2 plain sentences.")
    steps, evidence, brain = [], {}, ""
    started = _stamp(); job_id = secrets.token_hex(8)
    try:
        raw = groq_chat(me, prompt, max_tokens=1200)
        blob = raw[raw.find("{"):raw.rfind("}") + 1]
        plan = json.loads(blob)
        if not isinstance(plan, dict) or not isinstance(
                plan.get("steps"), list):
            raise ValueError("planner returned no steps list")
        brain = "groq.brain+general-planner"
    except Exception as e:
        brain = "deterministic-fallback:" + type(e).__name__
        plan = {"summary": "Brain unavailable — I searched live sources "
                           "and saved what I found.",
                "steps": [{"tool": "research", "args": {"topic": msg[:120]},
                           "why": "gather evidence without the brain"}],
                "next_actions": ["Ask again when the brain is back"]}
    outputs, ledger, seen_writes = [], [], set()
    ok_count = 0
    for i, st in enumerate((plan.get("steps") or [])[:6]):
        tool = str(st.get("tool", "?")) if isinstance(st, dict) else "?"
        name = f"{i + 1}. {tool}"
        t0 = time.time()
        try:
            tool, args = _validate_step(st, registry)
            args = _chain_args(args, outputs)
            kind = _TOOL_META.get(tool, ("read", {}))[0]
            if kind == "write":
                sig = tool + ":" + json.dumps(args, sort_keys=True,
                                              default=str)
                if sig in seen_writes:
                    evidence[name] = "duplicate write step — executed once"
                    steps.append(f"= {name} duplicate, skipped")
                    ledger.append({"step": i + 1, "tool": tool,
                                   "status": "deduped",
                                   "ms": round((time.time() - t0) * 1000)})
                    outputs.append(evidence[name]); continue
            out = str(registry[tool][1](args))[:2000]
            if kind == "write": seen_writes.add(sig)
            evidence[name] = out; steps.append(f"✓ {name}")
            outputs.append(out); ok_count += 1
            ledger.append({"step": i + 1, "tool": tool, "status": "ok",
                           "ms": round((time.time() - t0) * 1000)})
        except Exception as e:
            evidence[name] = f"blocked ({e})"
            steps.append(f"✗ {name} blocked: {e}")
            outputs.append("")
            ledger.append({"step": i + 1, "tool": tool,
                           "status": "blocked", "error": str(e)[:200],
                           "ms": round((time.time() - t0) * 1000)})
            # Recovery only for read steps: a failed write is not
            # "recovered" by searching the web about it.
            if _TOOL_META.get(tool, ("read", {}))[0] == "read" \
                    and tool != "research" \
                    and not re.search(r"refused|unknown tool|must be|"
                                      r"no output yet", str(e)):
                try:
                    out = str(tool_research(msg[:120]))[:1500]
                    evidence[name + " (recovery)"] = out
                    steps.append(f"↻ {name} recovered via research")
                except Exception:
                    evidence[name + " (recovery)"] = \
                        "unavailable — named, not faked"
    total = len(ledger)
    status = ("complete" if total and ok_count == total else
              "partial" if ok_count else "blocked")
    planned = _clean_text(plan.get("summary") or
                          "Worked the task through tools.", 300)
    if status == "complete":
        summary = planned
    elif status == "partial":
        summary = (f"Partial — {ok_count}/{total} steps finished; "
                   "the blocked step is named in Thinking and the "
                   "finished work is saved.")
    else:
        summary = ("Blocked — no step could run; the exact guard is "
                   "named in Thinking, nothing was faked.")
    thinking = ("General task (" + status + ") — steps:\n"
                + "\n".join(steps) + "\n\nEvidence:\n" + "\n".join(
                    f"• {k}: {str(v)[:300]}" for k, v in evidence.items()))
    artifact = {"id": job_id, "t": started, "started_at": started,
                "finished_at": _stamp(), "status": status,
                "ledger": ledger, "door": "general", "job": msg[:200],
                "steps": steps, "evidence": sorted(evidence),
                "evidence_detail": [{"name": k,
                                     "ok": not str(v).startswith("blocked"),
                                     "detail": str(v)[:600]}
                                    for k, v in sorted(evidence.items())],
                "plan": thinking[:4000],
                "plan_json": {"goal": msg[:120],
                              "next_actions": [{"title": str(a)[:120]}
                                               for a in
                                               (plan.get("next_actions")
                                                or [])[:3]
                                               if isinstance(a, str)]},
                "brain": brain, "thinking": thinking[:4000],
                "summary": summary}
    saved = _save_artifact(me, msg[:90],
                   summary + "\n\n" + thinking, kind="general",
                   summary=summary)
    artifact["artifact_id"] = saved.get("id", "")
    receipt = hashlib.sha256(json.dumps(
        artifact, sort_keys=True).encode()).hexdigest()[:16]
    artifact["receipt"] = receipt
    me.setdefault("jobs", []).append(artifact); me["jobs"] = me["jobs"][-20:]
    return summary, "devon.general+" + brain, artifact

def messy_job(me,msg,is_owner):
    """Finish a messy real job through a door: real evidence -> Groq plan -> saved artifact+tasks -> receipt."""
    door=classify_door(msg); spec=DOORS[door]
    loc,tzn=_local_now(me); steps=[]; evidence={}
    def step(name,fn):
        try: evidence[name]=fn(); steps.append(f"✓ {name}")
        except Exception as e: evidence[name]=f"unavailable ({type(e).__name__}) — continued without it"; steps.append(f"↻ {name} blocked, recovered")
    step("memory+tasks",lambda:_memory_text(me)+" | open: "+(", ".join(t["text"] for t in me["tasks"] if not t["done"]) or "none")
         +" | reminders: "+(", ".join(r["text"] for r in me["reminders"][-5:]) or "none"))
    city=(me.get("identity") or {}).get("city")
    wm=re.search(r"weather(?:\s+in)?\s+([A-Za-z\- ]+?)(?:,| and |$)",msg,re.I)
    place=(wm.group(1).strip() if wm else city)
    if door in ("day","life","health") or wm:
        if place: step("weather",lambda:tool_weather(place))
        else: evidence["weather"]="no city known yet — teach me 'i live in …'"; steps.append("↻ weather needs a city")
    if door in ("day","life","create") or re.search(r"news|market|world",msg,re.I):
        step("news",tool_news)
    if door=="research": step("research.sources",lambda:tool_research(msg))
    if door=="money": step("wallet+calc",lambda:tool_money(me,msg))
    if door=="health":
        step("journal+load",lambda:f"journal entries held: {len(me['journal'])}; open tasks: {sum(1 for t in me['tasks'] if not t['done'])}; local time {loc.strftime('%H:%M')} {tzn}")
    if door=="create":
        step("notes+journal",lambda:"notes: "+("; ".join(n['text'] for n in me['notes'][-5:]) or "none")+" | journal: "+("; ".join(j['text'] for j in me['journal'][-5:]) or "none"))
    if door=="repo" or re.search(r"\brepos?\b|github|open issues|pull requests?",msg,re.I):
        step("github.repos",lambda:tool_github("repos",is_owner))
        step("github.issues",lambda:tool_github("issues",is_owner))
    prompt=(f"DOOR: {spec['label']}. MESSY JOB from user: {msg}\n"
      f"Now is {loc.strftime('%A %d %B %Y %H:%M')} {tzn}. "
      f"REAL EVIDENCE gathered by tools:\n{json.dumps(evidence)[:4200]}\n"
      f"Finish it as Devon. Deliverable: {spec['deliver']}. "
      "Reply with ONLY one JSON object, no markdown, no prose: "
      '{"summary": str, "goal": str, "steps": [{"title": str, "due": "YYYY-MM-DD HH:MM", '
      '"detail": str}], "next_actions": [{"title": str, "due": '
      '"YYYY-MM-DD"}], "risks": [str], "done_already": [str]}. '
      "summary: 1-2 plain sentences for the user, the outcome and "
      "the shape of the plan, no internal terms. "
      "steps: at most 8, sequenced; next_actions: exactly 3. "
      "Every due date must be today or later, and a time today must be "
      f"after {loc.strftime('%H:%M')} {tzn} — never schedule the past; "
      "if today is full, use tomorrow. Use ONLY evidence above; name "
      "anything unavailable in risks. No invented dates, prices, "
      "sources or capabilities.")
    try:
        raw=groq_chat(me,prompt,max_tokens=1600)
        plan_obj,how=parse_planner(raw,loc)
        brain="groq.brain+"+how
    except Exception as e:
        brain="deterministic-fallback:"+type(e).__name__+str(getattr(e,"code",""))
        plan_obj=validate_plan({
            "summary":("I gathered the evidence and sequenced the "
                       "next moves for you."),
            "goal":"Work the "+spec['label']+" job from gathered evidence",
            "steps":[{"title":f"Review {k}: {str(v)[:120]}"}
                     for k,v in evidence.items()],
            "next_actions":[{"title":"Pick the first open item in the evidence"},
                            {"title":"Timebox 45 minutes on it"},
                            {"title":"Report back here for the next step"}],
            "risks":[("brain unavailable — deterministic plan, "
                      "evidence still real")],
            "done_already":steps},loc)
    plan=render_plan(plan_obj)
    thinking=("Evidence gathered:\n"+"\n".join(steps)
              +"\n\n"+plan)
    artifact={"t":_stamp(),"door":door,"job":msg[:200],"steps":steps,
              "evidence":sorted(evidence),
              "evidence_detail":[{"name":k,
                  "ok":not str(v).startswith("unavailable"),
                  "detail":str(v)[:400]}
                  for k,v in sorted(evidence.items())],
              "plan":plan[:4000],"plan_json":plan_obj,"brain":brain,
              "thinking":thinking[:4000],
              "summary":plan_summary(plan_obj)}
    saved=_save_artifact(me, (plan_obj.get("goal") or msg)[:90],
                   plan + "\n\nEvidence: " + ", ".join(sorted(evidence)),
                   kind=door, summary=plan_summary(plan_obj))
    artifact["artifact_id"]=saved.get("id","")
    receipt=hashlib.sha256(json.dumps(artifact,sort_keys=True).encode()).hexdigest()[:16]
    artifact["receipt"]=receipt
    me.setdefault("jobs",[]).append(artifact); me["jobs"]=me["jobs"][-20:]
    _add_job_tasks(me,plan_obj,receipt)
    reply=plan_summary(plan_obj)
    return reply,f"devon.door.{door}+"+brain,artifact

def extract_suggestions(reply):
    """Tappable next-step options from a brain reply's closing list.

    Only a list the reply itself offers as a choice (a 'what next /
    would you like / pick' lead-in, or items phrased as questions)
    becomes buttons -- evidence/plan bullets stay plain text.
    Returns (display_reply_without_the_list, [option, ...])."""
    lines=str(reply or "").split("\n")
    items=[]  # (index, text)
    for i,line in enumerate(lines):
        m=re.match(r"\s*(?:[-*\u2022]|\d+[.)])\s+(.{3,90}?)\s*$",line)
        if m: items.append((i,m.group(1).strip().strip("*")))
    if len(items)<2: return reply,[]
    # last contiguous-ish run of items
    run=[items[-1]]
    for it in reversed(items[:-1]):
        if run[0][0]-it[0]<=2: run.insert(0,it)
        else: break
    if len(run)<2: return reply,[]
    lead=" ".join(lines[max(0,run[0][0]-3):run[0][0]]).lower()
    offered=any(w in lead for w in ("what would you","what next","would you like",
        "choose","pick one","next step","options","shall i","want me to"))
    questions=sum(1 for _,t in run if t.endswith("?"))
    if not offered and questions<len(run): return reply,[]
    opts=[]
    for _,t in run[:4]:
        t=re.sub(r"\*\*","",t).strip().rstrip("?").strip()
        if t and t.lower() not in [o.lower() for o in opts]: opts.append(t)
    if len(opts)<2: return reply,[]
    drop={i for i,_ in run}
    kept=[l for i,l in enumerate(lines) if i not in drop]
    dedup=[]
    for l in kept:  # brain sometimes repeats the lead-in line
        if l.strip() and dedup and dedup[-1].strip()==l.strip(): continue
        if not l.strip() and dedup and not dedup[-1].strip(): continue
        dedup.append(l)
    display="\n".join(dedup).strip()
    return display,opts

# ---- Game v2 + free image generation (owner 2026-12-28 09:08) ----
# Reasonable game, not daily-claim crap: daily = quest board earned by
# playing/doing, progression (XP/level/streak/title), real gameplay
# (Mines stateful picks + cashout, Slots weighted reels with honest RTP
# + quantity + progressive jackpot, Dice Duel vs Devon, Number Guess),
# shop where coins buy real things (streak freeze, image variations,
# titles), anti-farm (bet cap by level, daily quest rewards once,
# jackpot fed by bets). Economy connected: wallet <-> shop <-> image
# variations <-> quests. Coins are in-app play credits, never money.
# Image gen: free no-key ladder, verified live 2026-12-28:
# Pollinations image.pollinations.ai (free tier 1 image/45s/network,
# 402 FREE_LIMIT names retry-after) -> honest local SVG art fallback
# (labelled, never passed off as AI). Gallery artifact saved per image.
import math as _math
from math import comb as _comb

class ImageGenError(Exception):
    pass

_GAME_SHOP = [
    ("streak freeze", 500, "protects your play streak for one missed day"),
    ("image variation", 150, "one extra variation of your last generated image"),
    ("title: Arcade Royalty", 2000, "wear the Arcade Royalty title on your profile"),
    ("title: Minesweeper Legend", 1500, "wear the Minesweeper Legend title"),
    ("jackpot ticket", 300, "enter tonight's jackpot draw (pool grows with every bet)"),
]
_SLOT_REELS = [("🍒", 30), ("🍋", 25), ("🔔", 20), ("⭐", 12), ("💎", 8), ("7️⃣", 5)]
_SLOT_PAY = {"🍒": 3, "🍋": 4, "🔔": 6, "⭐": 10, "💎": 25, "7️⃣": 60}
def _slot_rtp():
    total = sum(w for _, w in _SLOT_REELS)
    rtp = 0.0
    for sym, w in _SLOT_REELS:
        p = w / total
        rtp += (p ** 3) * _SLOT_PAY[sym]          # three of a kind
        rtp += 3 * (p ** 2) * (1 - p) * 1.5      # exactly a pair pays 1.5x
    return rtp

def _game(me):
    g = me.setdefault("game", {})
    for k, v in (("xp", 0), ("streak", 0), ("last_play", ""), ("quests", {}),
                 ("stats", {}), ("mines", None), ("guess", None),
                 ("inventory", []), ("title", ""), ("jackpot", 10000),
                 ("tickets", 0), ("earned_today", {})):
        g.setdefault(k, copy.deepcopy(v))
    return g
def _level(g): return 1 + int(_math.sqrt(max(0, g["xp"]) // 100))
def _bet_cap(g): return 250 * _level(g)
def _award_xp(me, g, xp, why):
    before = _level(g); g["xp"] += xp
    return f" Level up! You are now level {_level(g)} — bet cap 🪙{_bet_cap(g):,}." if _level(g) > before else ""
def _wallet_add(me, delta, why):
    w = me["wallet"]; w["balance"] += delta
    w["history"] = (w.get("history", []) + [f"{delta:+} {why}"]) [-50:]
    return w["balance"]
def _touch_streak(me, g):
    today = _local_now(me)[0].strftime("%Y-%m-%d")
    if g["last_play"] == today: return ""
    yest = (_local_now(me)[0] - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    if g["last_play"] == yest:
        g["streak"] += 1
    elif g["last_play"] and "streak freeze" in g["inventory"]:
        g["inventory"].remove("streak freeze"); g["streak"] += 1
        g["last_play"] = today
        return " Streak freeze used — streak protected."
    else:
        g["streak"] = 1
    g["last_play"] = today
    return f" Play streak: {g['streak']} day(s)."
def _quests(me, g):
    today = _local_now(me)[0].strftime("%Y-%m-%d")
    q = g.get("quests") or {}
    if q.get("date") != today:
        lvl = _level(g)
        q = {"date": today, "claimed": [], "items": [
            {"id": "play3", "label": "Play 3 games (any)", "need": 3, "have": 0, "reward": 100 + 25 * lvl},
            {"id": "win1", "label": "Win 1 game", "need": 1, "have": 0, "reward": 150 + 25 * lvl},
            {"id": "image1", "label": "Create 1 image in Create studio", "need": 1, "have": 0, "reward": 100 + 25 * lvl},
        ]}
        g["quests"] = q
    return q
def _quest_progress(me, g, qid, n=1):
    q = _quests(me, g)
    for it in q["items"]:
        if it["id"] == qid:
            it["have"] = min(it["need"], it["have"] + n)
def _next(opts):
    return "\nWhat would you like to do next?\n" + "\n".join("- " + o for o in opts[:4])
def _game_hub(me, g):
    q = _quests(me, g); w = me["wallet"]
    lines = [f"🎮 Devon Arcade — Level {_level(g)} · {g['xp']} XP · streak {g['streak']}d"
             + (f" · {g['title']}" if g["title"] else ""),
             f"Wallet 🪙{w['balance']:,} · jackpot pool 🪙{g['jackpot']:,} · bet cap 🪙{_bet_cap(g):,}/bet (rises with level)",
             "Games: 💣 Mines (pick tiles, cash out before the mine) · 🎰 Slots (honest RTP, quantity spins) · 🎲 Duel (dice vs Devon) · 🔢 Guess (1-100, hints)",
             "Daily quests (earned, not handed out):"]
    for it in q["items"]:
        done = it["have"] >= it["need"]; claimed = it["id"] in q["claimed"]
        lines.append(f"{'✅' if done else '⬜'} {it['label']} — {it['have']}/{it['need']} · reward 🪙{it['reward']}"
                     + (" · claimed" if claimed else " · say 'claim quests'" if done else ""))
    lines.append("Shop: say 'game shop' — coins buy streak freezes, image variations, titles, jackpot tickets.")
    return "\n".join(lines) + _next(["mines 100 3", "slots 100 x5", "duel 100", "game shop"])
def _check_bet(me, g, bet):
    if bet <= 0: return "Bet must be at least 🪙10."
    if bet < 10: return "Minimum bet is 🪙10."
    if bet > _bet_cap(g):
        return (f"That bet is over your level cap (🪙{_bet_cap(g):,} at level {_level(g)}) — "
                "the cap stops farming and rises as you level. Bet the cap or less.")
    if bet > me["wallet"]["balance"]:
        return f"Bet 🪙{bet:,} is more than your wallet 🪙{me['wallet']['balance']:,}. I won't silently go all-in."
    return ""
def _play_done(me, g, won, xp):
    _quest_progress(me, g, "play3")
    if won: _quest_progress(me, g, "win1")
    return _touch_streak(me, g) + _award_xp(me, g, xp, "play")

def _slots(me, g, bet, qty):
    err = _check_bet(me, g, bet)
    if err: return err + _next(["slots 100 x5", "/game"])
    qty = max(1, min(20, qty))
    if bet * qty > me["wallet"]["balance"]:
        qty = max(1, me["wallet"]["balance"] // bet)
    pool = [s for s, w in _SLOT_REELS for _ in range(w)]
    spins, total_win, jackpot_hit = [], 0, False
    for _ in range(qty):
        reels = [random.choice(pool) for _ in range(3)]
        g["jackpot"] += max(1, bet // 50)  # 2% of every bet feeds the pool
        if len(set(reels)) == 1:
            win = bet * _SLOT_PAY[reels[0]]
            if reels[0] == "7️⃣":
                win += g["jackpot"]; jackpot_hit = True; g["jackpot"] = 10000
        elif len(set(reels)) == 2:
            win = int(bet * 1.5)
        else:
            win = 0
        total_win += win
        spins.append(" ".join(reels) + (f" +🪙{win:,}" if win else ""))
    delta = total_win - bet * qty
    bal = _wallet_add(me, delta, f"slots x{qty}")
    st = g["stats"]; st["slots"] = st.get("slots", 0) + qty
    extra = _play_done(me, g, total_win > bet * qty, 5 * qty)
    head = (f"🎰 {qty} spins at 🪙{bet:,} — won 🪙{total_win:,}, net {delta:+,} · wallet 🪙{bal:,}"
            + (" · 🎉 JACKPOT!" if jackpot_hit else f" · jackpot pool 🪙{g['jackpot']:,}"))
    return head + "\n" + "\n".join(spins[:10]) + extra + _next(
        [f"slots {bet} x{qty}", "mines 100 3", "claim quests", "/game"])
def _mines_mult(total, mines, picked):
    if picked <= 0: return 1.0
    return round(0.97 * _comb(total, picked) / _comb(total - mines, picked), 2)
def _mines_start(me, g, bet, mines):
    err = _check_bet(me, g, bet)
    if err: return err + _next(["mines 100 3", "/game"])
    mines = max(1, min(10, mines))
    _wallet_add(me, -bet, "mines bet")
    g["jackpot"] += max(1, bet // 50)
    g["mines"] = {"bet": bet, "mines": mines, "picked": [],
                  "bombs": sorted(random.sample(range(1, 26), mines))}
    nxt = _mines_mult(25, mines, 1)
    return (f"💣 Mines: 🪙{bet:,} on a 5×5 grid with {mines} mines hidden. "
            f"Pick a tile 1-25. First safe pick pays {nxt}x, every pick raises the multiplier — "
            "cash out any time before you hit a mine. House edge 3%, shown in the multiplier."
            + _next(["pick 13", "pick 7", "pick 19", "/game"]))
def _mines_board(m):
    cells = []
    for i in range(1, 26):
        cells.append("💎" if i in m["picked"] else "⬜")
    return "\n".join(" ".join(cells[r * 5:(r + 1) * 5]) for r in range(5))
def _mines_pick(me, g, tile):
    m = g.get("mines")
    if not m: return "No Mines game running — start one first." + _next(["mines 100 3", "/game"])
    if tile < 1 or tile > 25: return "Tiles are 1-25." + _next(["pick 13", "cash out"])
    if tile in m["picked"]: return f"Tile {tile} already picked — pick another." + _next(["cash out", "/game"])
    if tile in m["bombs"]:
        g["mines"] = None
        extra = _play_done(me, g, False, 8)
        return (f"💥 BOOM — tile {tile} was a mine. Lost 🪙{m['bet']:,}. "
                f"Mines were at {', '.join(map(str, m['bombs']))}. Wallet 🪙{me['wallet']['balance']:,}."
                + extra + _next(["mines 100 3", "slots 100 x5", "/game"]))
    m["picked"].append(tile)
    mult = _mines_mult(25, m["mines"], len(m["picked"]))
    nxt = _mines_mult(25, m["mines"], len(m["picked"]) + 1)
    safe_left = 25 - m["mines"] - len(m["picked"])
    return (f"💎 Safe! {len(m['picked'])} picked · multiplier {mult}x · cash out now for "
            f"🪙{int(m['bet'] * mult):,}, or risk it for {nxt}x ({safe_left} safe tiles left, "
            f"{m['mines']} mines among {25 - len(m['picked'])} tiles).\n" + _mines_board(m)
            + _next(["cash out", f"pick {next(i for i in range(1, 26) if i not in m['picked'])}", "/game"]))
def _mines_cashout(me, g):
    m = g.get("mines")
    if not m: return "No Mines game running." + _next(["mines 100 3", "/game"])
    if not m["picked"]:
        return "Pick at least one tile before cashing out." + _next(["pick 13", "/game"])
    mult = _mines_mult(25, m["mines"], len(m["picked"]))
    win = int(m["bet"] * mult); g["mines"] = None
    bal = _wallet_add(me, win, "mines cashout")
    extra = _play_done(me, g, win > m["bet"], 10 + 2 * len(m["picked"]))
    return (f"💰 Cashed out at {mult}x — +🪙{win:,} (bet 🪙{m['bet']:,}) · wallet 🪙{bal:,}."
            + extra + _next(["mines 100 3", "claim quests", "/game"]))
def _duel(me, g, bet):
    err = _check_bet(me, g, bet)
    if err: return err + _next(["duel 100", "/game"])
    g["jackpot"] += max(1, bet // 50)
    you = [random.randint(1, 6), random.randint(1, 6)]
    dev = [random.randint(1, 6), random.randint(1, 6)]
    ys, ds = sum(you), sum(dev)
    if ys > ds:
        delta, verdict = bet, "You win"
    elif ys < ds:
        delta, verdict = -bet, "Devon wins"
    else:
        delta, verdict = 0, "Tie — bet returned"
    bal = _wallet_add(me, delta, "duel")
    extra = _play_done(me, g, ys > ds, 6)
    return (f"🎲 You rolled {you[0]}+{you[1]}={ys} · Devon rolled {dev[0]}+{dev[1]}={ds} — "
            f"{verdict} ({delta:+,} coins) · wallet 🪙{bal:,}." + extra
            + _next([f"duel {bet}", "mines 100 3", "/game"]))
def _guess(me, g, num):
    cur = g.get("guess")
    if num is None:
        g["guess"] = {"n": random.randint(1, 100), "tries": 0}
        return ("🔢 I'm thinking of a number 1-100. Guess it in as few tries as you can — "
                "fewer tries, more coins (up to 🪙500) and XP."
                + _next(["guess 50", "/game"]))
    if not cur:
        g["guess"] = {"n": random.randint(1, 100), "tries": 0}; cur = g["guess"]
    cur["tries"] += 1
    if num == cur["n"]:
        tries = cur["tries"]; g["guess"] = None
        prize = max(50, 550 - 50 * tries)
        bal = _wallet_add(me, prize, "guess prize")
        extra = _play_done(me, g, True, max(5, 30 - 3 * tries))
        return (f"🎯 {num} — correct in {tries} tries! Prize 🪙{prize:,} · wallet 🪙{bal:,}."
                + extra + _next(["guess", "claim quests", "/game"]))
    hint = "higher ⬆️" if num < cur["n"] else "lower ⬇️"
    return f"{num} — go {hint} (try {cur['tries']})." + _next(
        [f"guess {max(1, min(100, num + (25 if num < cur['n'] else -25)))}", "/game"])

# ---- Image generation: free no-key ladder ----
_IMG_STYLES = {
    "anime": "anime style, vibrant, clean line art",
    "photo": "photorealistic, 85mm lens, natural light, ultra detailed",
    "realistic": "photorealistic, ultra detailed",
    "3d": "3d render, octane render, soft studio light",
    "pixel": "pixel art, retro game sprite",
    "painting": "oil painting, visible brushstrokes, gallery quality",
    "cyberpunk": "cyberpunk, neon glow, rain, cinematic",
    "logo": "minimal logo design, flat vector, centered, plain background",
    "poster": "movie poster composition, dramatic lighting, bold colors",
}
def _image_fetch(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": "DevonCanary/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(2_500_000)
            return data, r.headers.get_content_type() or "image/jpeg"
    except urllib.error.HTTPError as e:
        body = ""
        try: body = e.read(600).decode("utf-8", "replace")
        except Exception: pass
        m = re.search(r"Retry after (\d+)s", body)
        if e.code == 402 or "FREE_LIMIT" in body:
            raise ImageGenError("free limit reached (1 image every 45 seconds on the free "
                                f"no-key tier{', retry after ' + m.group(1) + 's' if m else ''})")
        raise ImageGenError(f"image endpoint HTTP {e.code}")
    except Exception as e:
        raise ImageGenError(f"image endpoint unreachable ({type(e).__name__})")
def _svg_fallback(prompt, seed):
    hsh = hashlib.sha256((prompt + str(seed)).encode()).digest()
    hues = [hsh[i] % 360 for i in range(4)]
    shapes = "".join(
        f'<circle cx="{40 + hsh[i] % 440}" cy="{40 + hsh[i + 4] % 440}" r="{30 + hsh[i + 8] % 90}" '
        f'fill="hsl({hues[i % 4]},80%,60%)" opacity="0.55"/>' for i in range(6))
    words = re.sub(r"[^A-Za-z0-9 ]", "", prompt)[:42]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512">'
           f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
           f'<stop offset="0" stop-color="hsl({hues[0]},75%,22%)"/>'
           f'<stop offset="1" stop-color="hsl({hues[1]},75%,12%)"/></linearGradient></defs>'
           f'<rect width="512" height="512" fill="url(#g)"/>{shapes}'
           f'<text x="256" y="478" font-family="sans-serif" font-size="21" fill="#fff" '
           f'text-anchor="middle">{words}</text></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
def _gen_image(me, prompt, style="", size="square", seed=None):
    """Returns (data_uri, source_label, enhanced_prompt, note)."""
    enhanced = prompt.strip()
    if style and style in _IMG_STYLES:
        enhanced += ", " + _IMG_STYLES[style]
    enhanced += ", high quality, detailed"
    w, hgt = {"square": (768, 768), "portrait": (640, 896),
              "landscape": (896, 640), "wide": (1024, 576)}.get(size, (768, 768))
    seed = seed if seed is not None else random.randint(1, 999999)
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(enhanced)
           + f"?width={w}&height={hgt}&seed={seed}&model=turbo&nologo=true")
    try:
        data, ctype = _image_fetch(url)
        if not data or not ctype.startswith("image/"):
            raise ImageGenError("endpoint returned no image")
        uri = f"data:{ctype};base64," + base64.b64encode(data).decode()
        return uri, "Pollinations (free, no key)", enhanced, "", seed
    except ImageGenError as e:
        return (_svg_fallback(prompt, seed), "local SVG art fallback",
                enhanced, str(e), seed)
def _image_command(me, g, msg, low):
    m = re.match(r"(?i)(?:/image|generate image|create image|draw|paint|make (?:me )?an? image|image[:\s])\s*(?:of\s+)?(.+)", msg)
    if not m: return None
    prompt = m.group(1).strip().rstrip(".")
    style = next((s for s in _IMG_STYLES if re.search(r"\b" + s + r"\b", prompt.lower())), "")
    size = ("portrait" if re.search(r"portrait|vertical|phone wallpaper", prompt.lower())
            else "landscape" if re.search(r"landscape|horizontal", prompt.lower())
            else "wide" if re.search(r"\bwide\b|banner|cover", prompt.lower()) else "square")
    prompt = re.sub(r"(?i),?\s*(anime|photo|realistic|3d|pixel|painting|cyberpunk|logo|poster)\s*style\b", "", prompt).strip(" ,")
    prompt = re.sub(r"(?i),?\s*(portrait|landscape|wide|square)\b\s*$", "", prompt).strip(" ,")
    if len(prompt) < 3:
        return ("Tell me what to draw — e.g. 'generate image of a purple robot ninja, anime style, portrait'. "
                "Free, no key needed." + _next(["generate image of a golden city at dawn, poster style", "/game"]),
                "image.help")
    uri, source, enhanced, note, seed = _gen_image(me, prompt, style, size)
    gallery = me.setdefault("gallery", [])
    row = {"id": secrets.token_urlsafe(9), "t": _stamp(), "prompt": prompt,
           "style": style or "auto", "size": size, "source": source,
           "seed": seed, "data_uri": uri[:400000]}
    gallery.append(row); me["gallery"] = gallery[-24:]
    _save_artifact(me, "Image: " + prompt[:70],
                   f"Prompt: {prompt}\nEnhanced: {enhanced}\nStyle: {style or 'auto'} · Size: {size} · "
                   f"Seed: {seed}\nSource: {source}\nGallery id: {row['id']}",
                   kind="image", summary=f"{source} · {size} · seed {seed}")
    _quest_progress(me, g, "image1")
    lines = [f"🎨 {prompt} ({style or 'auto'} style, {size}) — via {source}."]
    if note:
        lines.append(f"Honest note: the free AI endpoint said {note}, so this is the local "
                     "SVG art fallback, not AI-generated. Ask again in a bit for the real thing.")
    lines.append(f"![{prompt}]({uri})")
    lines.append("Saved to your gallery (Artifacts page). Variations cost 🪙150 from the game shop, first image is free.")
    return "\n".join(lines) + _next(
        [f"generate image of {prompt}, {('photo' if style != 'photo' else 'anime')} style",
         "my gallery", "/game"]), "image.generate"

def _game_command(me, msg, low):
    """Returns (reply, tool) or None. Owns game/wallet/daily/image routes."""
    g = _game(me); _quests(me, g)
    t = low.strip().rstrip(".!")
    img = _image_command(me, g, msg, low)
    if img: return img
    if t in ("my gallery", "gallery", "my images"):
        rows = me.get("gallery") or []
        if not rows:
            return ("Gallery is empty — generate your first image free."
                    + _next(["generate image of a purple robot ninja, anime style", "/game"]), "image.gallery")
        last = rows[-1]
        return (f"🖼 Gallery: {len(rows)} image(s). Latest: {last['prompt']} ({last['source']}).\n"
                f"![{last['prompt']}]({last['data_uri']})"
                + _next(["generate image of a golden city at dawn, poster style", "/game"]), "image.gallery")
    if t in ("/game", "game", "games", "play", "arcade", "game hub", "my level", "level"):
        return _game_hub(me, g), "game.hub"
    if t in ("daily", "daily quests", "quests", "my quests"):
        return _game_hub(me, g), "game.quests"
    if re.match(r"claim( quests| daily| rewards)?$", t):
        q = _quests(me, g); ready = [it for it in q["items"]
                                      if it["have"] >= it["need"] and it["id"] not in q["claimed"]]
        if not ready:
            pending = "; ".join(f"{it['label']} {it['have']}/{it['need']}" for it in q["items"]
                                if it["id"] not in q["claimed"]) or "all claimed today"
            return (f"Nothing to claim yet — daily rewards are earned from quests, not handed out. "
                    f"Open: {pending}." + _next(["mines 100 3", "slots 100 x5",
                    "generate image of a purple robot ninja, anime style"]), "game.claim")
        total = sum(it["reward"] for it in ready)
        streak_bonus = min(200, 25 * g["streak"])
        q["claimed"] += [it["id"] for it in ready]
        bal = _wallet_add(me, total + streak_bonus, "quest rewards")
        xp_note = _award_xp(me, g, 20 * len(ready), "quests")
        return (f"✅ Claimed {len(ready)} quest reward(s): 🪙{total:,}"
                + (f" + streak bonus 🪙{streak_bonus:,}" if streak_bonus else "")
                + f" · wallet 🪙{bal:,}." + xp_note
                + _next(["/game", "game shop", "mines 100 3"]), "game.claim")
    if re.match(r"(game )?shop$", t):
        lines = [f"🛒 Game shop — wallet 🪙{me['wallet']['balance']:,} (coins are play credits, earned from games/quests):"]
        for name, price, desc in _GAME_SHOP:
            owned = " · owned" if name in g["inventory"] or g["title"] == name.replace("title: ", "") else ""
            lines.append(f"• {name} — 🪙{price:,} · {desc}{owned}")
        return "\n".join(lines) + _next(["buy streak freeze", "buy jackpot ticket", "/game"]), "game.shop"
    if (m := re.match(r"buy (.+)$", t)):
        want = m.group(1).strip()
        item = next((x for x in _GAME_SHOP if want in x[0] or x[0].endswith(want)), None)
        if not item:
            return "That isn't in the shop — say 'game shop' to browse." + _next(["game shop", "/game"]), "game.buy"
        name, price, desc = item
        if me["wallet"]["balance"] < price:
            return (f"{name} costs 🪙{price:,}, wallet is 🪙{me['wallet']['balance']:,}. "
                    "Earn from quests/games first." + _next(["daily quests", "mines 100 3"]), "game.buy")
        _wallet_add(me, -price, "shop: " + name)
        if name.startswith("title: "):
            g["title"] = name.replace("title: ", ""); got = f"Title equipped: {g['title']}."
        elif name == "jackpot ticket":
            g["tickets"] += 1; got = f"Jackpot ticket held ({g['tickets']}). Pool is 🪙{g['jackpot']:,} and grows with every bet."
        elif name == "image variation":
            g["inventory"].append(name)
            got = "Image variation credit saved — say 'variation' after generating an image to spend it."
        else:
            g["inventory"].append(name); got = f"{name} added to your inventory — {desc}."
        return (f"🛒 Bought {name} for 🪙{price:,}. {got} Wallet 🪙{me['wallet']['balance']:,}."
                + _next(["/game", "game shop"]), "game.buy")
    if t == "variation":
        rows = me.get("gallery") or []
        if not rows:
            return "Generate an image first, then ask for a variation." + _next(
                ["generate image of a purple robot ninja, anime style"]), "image.variation"
        if "image variation" not in g["inventory"]:
            return ("Variations cost 🪙150 — buy one in the game shop (coins earned from quests/games)."
                    + _next(["buy image variation", "game shop"]), "image.variation")
        g["inventory"].remove("image variation")
        last = rows[-1]
        return _image_command(me, g, "generate image of " + last["prompt"] +
                              (f", {last['style']} style" if last["style"] != "auto" else ""), low)
    if t in ("wallet", "balance", "my wallet", "my balance", "coins", "my coins"):
        return (f"Wallet: 🪙{me['wallet']['balance']:,} coins · Level {_level(g)} · "
                f"jackpot pool 🪙{g['jackpot']:,}. Earn from daily quests and games, spend in the game shop."
                + _next(["daily quests", "game shop", "/game"]), "wallet")
    if (m := re.match(r"slots?\s+odds$", t)):
        return (f"🎰 Slots paytable (3 reels, weighted): "
                + " · ".join(f"{s}×3 = {p}x" for s, p in _SLOT_PAY.items())
                + f" · any pair = 1.5x · 7️⃣×3 also takes the jackpot pool (now 🪙{g['jackpot']:,}, "
                f"fed by 2% of every bet). Honest RTP: {_slot_rtp() * 100:.1f}% before jackpot."
                + _next(["slots 100 x5", "/game"]), "game.slots.odds")
    if re.match(r"slots?\s*-", t):
        return "Negative bets aren't a thing — bet a positive number, like 'slots 100'." + _next(["slots 100 x5", "/game"]), "game.slots"
    if (m := re.match(r"slots?\s*(\d+)?(?:\s*x\s*(\d+))?$", t)):
        return _slots(me, g, int(m.group(1) or 100), int(m.group(2) or 1)), "game.slots"
    if (m := re.match(r"(?:play )?mines?\s*(\d+)?(?:\s+(\d+))?$", t)):
        return _mines_start(me, g, int(m.group(1) or 100), int(m.group(2) or 3)), "game.mines"
    if (m := re.match(r"pick\s+(\d+)$", t)):
        return _mines_pick(me, g, int(m.group(1))), "game.mines.pick"
    if t in ("cash out", "cashout"):
        return _mines_cashout(me, g), "game.mines.cashout"
    if (m := re.match(r"duel\s*(\d+)?$", t)):
        return _duel(me, g, int(m.group(1) or 100)), "game.duel"
    if (m := re.match(r"guess(?:\s+(\d+))?$", t)):
        return _guess(me, g, int(m.group(1)) if m.group(1) else None), "game.guess"
    if t in ("flip", "coin flip"):
        return random.choice(["Heads 🪙", "Tails 🪙"]) + _next(["duel 100", "/game"]), "game.flip"
    return None
def _game_surface(me):
    g = _game(me); q = _quests(me, g)
    return {"level": _level(g), "xp": g["xp"], "streak": g["streak"],
            "title": g["title"], "jackpot": g["jackpot"],
            "bet_cap": _bet_cap(g), "inventory": list(g["inventory"]),
            "tickets": g["tickets"],
            "quests": [{"label": it["label"], "have": it["have"], "need": it["need"],
                        "reward": it["reward"], "claimed": it["id"] in q["claimed"]}
                       for it in q["items"]],
            "mines_active": bool(g.get("mines"))}


# ---- Media system: video/music/voice/image-edit/gallery/transcribe ----
# Free no-key ladder verified live 2026-12-28: Pollinations image works
# no-key; Pollinations gen audio/video = HTTP 401 key required (named,
# never faked); Google Translate TTS works no-key (mp3); HuggingFace
# inference no-key dead. Fallbacks are real local synthesis/motion art,
# labelled as such: procedural WAV music, animated SVG motion.
import io as _io, struct as _struct, wave as _wave
class MediaError(Exception):
    pass
_TTS_LANGS = {"english": "en", "spanish": "es", "french": "fr", "german": "de",
              "portuguese": "pt", "italian": "it", "yoruba": "yo", "hausa": "ha",
              "igbo": "ig", "arabic": "ar", "hindi": "hi", "japanese": "ja",
              "korean": "ko", "chinese": "zh-CN", "russian": "ru", "dutch": "nl",
              "turkish": "tr", "swahili": "sw", "pidgin": "en-NG", "nigerian": "en-NG"}
def office_status():
    return "office3d-v1-webgl-walk-orbit-joystick-2d-fallback"
def media_status():
    return {"ladder": "media: image=pollinations-nokey+svg, voice=google-tts-nokey, "
            "music=local-synthesis, video=pollinations-key-required+animated-svg-fallback, "
            "transcribe=groq-whisper", "gallery": "unified-media+artifacts-v1"}
def _media_save(me, kind, prompt, source, data_uri, note=""):
    row = {"id": secrets.token_urlsafe(9), "t": _stamp(), "kind": kind,
           "prompt": str(prompt)[:200], "source": source, "note": note[:200],
           "data_uri": data_uri[:900000]}
    me["media"] = (me.get("media") or [])[-24:] + [row]
    _save_artifact(me, f"{kind.title()}: " + str(prompt)[:60],
                   f"Kind: {kind}\nPrompt: {prompt}\nSource: {source}\nMedia id: {row['id']}"
                   + (f"\nNote: {note}" if note else ""),
                   kind=kind, summary=f"{source} · {kind}")
    return row
def _video_fetch(prompt):
    url = "https://gen.pollinations.ai/video/" + urllib.parse.quote(prompt)
    req = urllib.request.Request(url, headers={"User-Agent": "DevonCanary/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read(3_000_000)
            ctype = r.headers.get_content_type() or ""
            if not ctype.startswith("video/") or not data:
                raise MediaError("video endpoint returned no video")
            return f"data:{ctype};base64," + base64.b64encode(data).decode()
    except urllib.error.HTTPError as e:
        raise MediaError(f"free video endpoint HTTP {e.code} (API key required on that tier)")
    except MediaError:
        raise
    except Exception as e:
        raise MediaError(f"video endpoint unreachable ({type(e).__name__})")
def _motion_svg(prompt, seed):
    hsh = hashlib.sha256((prompt + str(seed)).encode()).digest()
    hues = [hsh[i] % 360 for i in range(5)]
    shapes = "".join(
        f'<circle cx="{60 + hsh[i] % 400}" cy="{60 + hsh[i+5] % 300}" r="{26 + hsh[i+10] % 70}" '
        f'fill="hsl({hues[i % 5]},85%,62%)" opacity="0.6">'
        f'<animate attributeName="cx" values="{60 + hsh[i] % 400};{420 - hsh[i] % 300};{60 + hsh[i] % 400}" dur="{3 + i}s" repeatCount="indefinite"/>'
        f'<animate attributeName="cy" values="{60 + hsh[i+5] % 300};{300 - hsh[i+5] % 200};{60 + hsh[i+5] % 300}" dur="{4 + i}s" repeatCount="indefinite"/></circle>'
        for i in range(6))
    words = re.sub(r"[^A-Za-z0-9 ]", "", prompt)[:44]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400" viewBox="0 0 640 400">'
           f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
           f'<stop offset="0" stop-color="hsl({hues[0]},75%,24%)"/>'
           f'<stop offset="1" stop-color="hsl({hues[1]},75%,14%)"/></linearGradient></defs>'
           f'<rect width="640" height="400" fill="url(#g)"/>{shapes}'
           f'<text x="320" y="372" font-family="sans-serif" font-size="22" fill="#fff" '
           f'text-anchor="middle">{words}</text></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
def _music_wav(prompt):
    low = prompt.lower()
    bpm = 90
    m = re.search(r"(\d{2,3})\s*bpm", low)
    if m: bpm = max(50, min(180, int(m.group(1))))
    genre = next((g for g in ("lofi", "afrobeats", "amapiano", "trap", "jazz", "chill", "piano", "drill") if g in low), "chill")
    if genre == "afrobeats" and not m: bpm = 105
    if genre == "amapiano" and not m: bpm = 112
    if genre == "trap" and not m: bpm = 140
    seed = int(hashlib.sha256(prompt.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    sr, beats, spb = 22050, 16, 60.0 / bpm
    n = int(sr * beats * spb)
    roots = [220.0, 174.61, 196.0, 164.81]  # Am F G E-ish progression
    scale = [0, 3, 5, 7, 10, 12, 15]
    samples = [0.0] * n
    def add_tone(freq, start, dur, amp, decay=3.0):
        s0, s1 = int(start * sr), min(n, int((start + dur) * sr))
        for i in range(s0, s1):
            t = (i - s0) / sr
            samples[i] += amp * _math.sin(2 * _math.pi * freq * t) * _math.exp(-decay * t)
    for bar in range(4):
        root = roots[bar % 4]; t0 = bar * 4 * spb
        for semi in (0, 3, 7):
            add_tone(root * 2 ** (semi / 12), t0, 4 * spb, 0.10, 0.7)
        add_tone(root / 2, t0, spb, 0.28, 2.0)
        add_tone(root / 2, t0 + 2 * spb, spb, 0.24, 2.0)
        for beat in range(4):
            bt = t0 + beat * spb
            if genre not in ("piano", "jazz"):
                add_tone(58, bt, 0.18, 0.5, 14)  # kick
                if beat in (1, 3): add_tone(190, bt, 0.09, 0.22, 30)  # snare-ish
            if rng.random() < 0.85:
                semi = rng.choice(scale)
                add_tone(root * 2 * 2 ** (semi / 12), bt + rng.choice([0, spb / 2]), spb, 0.16, 2.5)
    peak = max(0.01, max(abs(s) for s in samples))
    buf = _io.BytesIO()
    with _wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(_struct.pack("<h", int(max(-1, min(1, s / peak * 0.9)) * 32767)) for s in samples))
    return buf.getvalue(), genre, bpm
def _tts_fetch(text, lang):
    chunks, cur = [], ""
    for word in text.split():
        if len(cur) + len(word) + 1 > 180:
            chunks.append(cur); cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur: chunks.append(cur)
    out = b""
    for chunk in chunks[:6]:
        url = ("https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl="
               + urllib.parse.quote(lang) + "&q=" + urllib.parse.quote(chunk))
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read(600000)
        except Exception as e:
            raise MediaError(f"free TTS endpoint unreachable ({type(e).__name__})")
        if not data or data[:1] not in (b"\xff", b"I"):
            raise MediaError("free TTS endpoint returned no audio")
        out += data
    return out
def _media_command(me, msg, low):
    t = low.strip().rstrip(".!")
    if t in ("media", "media studio", "my media", "media gallery"):
        rows = me.get("media") or []
        imgs = me.get("gallery") or []
        if not rows and not imgs:
            return ("🎬 Media studio — generate video, music, voice and images, all free. "
                    "Try 'generate music lofi beat', 'generate video of a purple robot', "
                    "'say \"hello\" in spanish', or open the Media page to upload audio for transcription."
                    + _next(["generate music lofi beat at 90 bpm", "generate video of a purple robot waving",
                             "generate image of a golden city, poster style"]), "media.hub")
        lines = [f"🎬 Media gallery: {len(rows)} media item(s), {len(imgs)} image(s). Latest:"]
        for r in rows[-5:]:
            lines.append(f"• {r['kind']} — {r['prompt']} ({r['source']})")
        return "\n".join(lines) + _next(["generate music afrobeats groove", "media studio"]), "media.gallery"
    if (m := re.match(r"(?i)(?:/video|generate video|make (?:me )?a video|create video|video[:\s])\s*(?:of\s+)?(.+)", msg)):
        prompt = m.group(1).strip().rstrip(".")
        if len(prompt) < 3:
            return ("Tell me the scene — e.g. 'generate video of a purple robot waving'. "
                    + _next(["generate video of a purple robot waving"]), "media.video.help")
        try:
            uri = _video_fetch(prompt)
            row = _media_save(me, "video", prompt, "Pollinations video (free tier)", uri)
            return (f"🎬 {prompt} — via Pollinations video.\n[video]({uri})\nSaved to Media gallery."
                    + _next(["generate music lofi beat", "my media"]), "media.video")
        except MediaError as e:
            uri = _motion_svg(prompt, random.randint(1, 999999))
            _media_save(me, "video", prompt, "local animated motion art fallback", uri, str(e))
            return (f"🎬 {prompt}\nHonest note: {e}, so this is local animated motion art, "
                    f"not AI video — it moves, it's yours, and it's labelled.\n![{prompt}]({uri})\n"
                    "Saved to Media gallery. When a free video tier opens, this same command upgrades."
                    + _next(["generate music lofi beat at 90 bpm", "generate image of " + prompt + ", poster style",
                             "my media"]), "media.video")
    if (m := re.match(r"(?i)(?:/music|generate music|make (?:me )?(?:a )?(?:song|beat|music|track)|create music|compose)\s*(.*)", msg)):
        prompt = (m.group(1) or "chill groove").strip().rstrip(".") or "chill groove"
        wav, genre, bpm = _music_wav(prompt)
        uri = "data:audio/wav;base64," + base64.b64encode(wav).decode()
        _media_save(me, "music", prompt, f"local synthesis ({genre}, {bpm}bpm)", uri)
        return (f"🎵 {prompt} — {genre}, {bpm}bpm, 16 beats. Made by local synthesis "
                f"(chords, bass, drums, melody composed on the Sprite — not an AI music model, "
                f"no free no-key music endpoint verified).\n[audio]({uri})\nSaved to Media gallery."
                + _next(["generate music afrobeats groove", "generate music amapiano at 112 bpm",
                         "my media"]), "media.music")
    if (m := re.match(r"(?i)(?:say|speak|voice[:\s])\s*[\"“](.+?)[\"”](?:\s+in\s+(\w+))?", msg)) or \
       (m := re.match(r"(?i)(?:say|speak)\s+(.+?)(?:\s+in\s+(english|spanish|french|german|portuguese|italian|yoruba|hausa|igbo|arabic|hindi|japanese|korean|chinese|russian|dutch|turkish|swahili|pidgin))?$", msg)):
        text = m.group(1).strip()[:600]
        lang_name = (m.group(2) or "english").lower()
        lang = _TTS_LANGS.get(lang_name, "en")
        try:
            mp3 = _tts_fetch(text, lang)
        except MediaError as e:
            return (f"Voice studio: {e}. Browser spoken replies still work — tap 🔊 Hear it on any reply."
                    + _next(["media studio"]), "media.voice")
        uri = "data:audio/mpeg;base64," + base64.b64encode(mp3).decode()
        _media_save(me, "voice", text[:80], f"Google TTS free no-key ({lang_name})", uri)
        return (f"🗣 \"{text}\" — {lang_name} voice via free no-key TTS.\n[audio]({uri})\n"
                "Saved to Media gallery."
                + _next([f'say "Devon is live" in yoruba', "generate music lofi beat", "my media"]),
                "media.voice")
    if (m := re.match(r"(?i)edit (?:last |my )?image\s*(.*)", msg)):
        rows = me.get("gallery") or []
        if not rows:
            return ("Generate an image first, then tell me the edit."
                    + _next(["generate image of a purple robot ninja, anime style"]), "media.image.edit")
        edit = (m.group(1) or "a new variation").strip()
        last = rows[-1]
        new_prompt = f"{last['prompt']}, {edit}"
        uri, source, enhanced, note, seed = _gen_image(
            me, new_prompt, last.get("style") if last.get("style") != "auto" else "", last.get("size", "square"))
        row = {"id": secrets.token_urlsafe(9), "t": _stamp(), "prompt": new_prompt,
               "style": last.get("style", "auto"), "size": last.get("size", "square"),
               "source": source, "seed": seed, "data_uri": uri[:400000]}
        me["gallery"] = (rows + [row])[-24:]
        _media_save(me, "image", new_prompt, source, uri, note)
        lines = [f"🖼 Edited: {edit} — new version of \"{last['prompt']}\" via {source}."]
        if note:
            lines.append(f"Honest note: free endpoint said {note}; local SVG fallback shown, not AI.")
        lines.append("Free tiers don't offer true img2img editing, so Devon re-generates from the "
                     "edited prompt — same scene direction, new render.")
        lines.append(f"![{new_prompt}]({uri})")
        return "\n".join(lines) + _next(["edit last image make it golden hour", "my gallery", "my media"]), "media.image.edit"
    if t in ("transcribe", "transcription", "transcribe audio"):
        return ("🎙 Transcription: open the Media page and upload an audio file (mp3/wav/webm, "
                "under ~3MB), or send a voice note in chat — Devon transcribes with Whisper and "
                "saves the transcript as an artifact."
                + _next(["media studio"]), "media.transcribe.help")
    return None
def media_action(action, session="", owner_key="", prompt="", kind="",
                 audio_b64="", mime="audio/webm", media_id=""):
    scope, is_owner = scope_of(session, owner_key)
    if action == "transcribe":
        mime = str(mime or "audio/webm").split(";")[0].strip().lower()
        if not mime.startswith("audio/"):
            raise ValueError("upload must be audio")
        try:
            audio = base64.b64decode(str(audio_b64 or ""), validate=True)
        except Exception:
            raise ValueError("audio must be base64")
        if len(audio) < 500:
            raise ValueError("audio file too small")
        if len(audio) > VOICE_MAX:
            raise ValueError("audio too large — keep it under about 3MB")
        text = transcribe(audio, mime)
        if not text:
            raise ValueError("no speech heard in that file")
        with _home_lock:
            home = load_home(); me = _me_of(home, scope)
            _media_save(me, "transcript", text[:80], "Groq Whisper transcription", "", text[:400])
            _save_artifact(me, "Transcript: " + text[:60], text, kind="transcript",
                           summary=f"{len(text.split())} words")
            save_home(home)
            return {"transcript": text, "media": (me.get("media") or [])[-12:],
                    "state": _state_of(me, scope, is_owner, _username_of(home, scope))}
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        if action == "delete":
            before = len(me.get("media") or [])
            me["media"] = [r for r in me.get("media") or [] if r.get("id") != media_id]
            if len(me["media"]) == before:
                raise ValueError("that media isn't in your home")
        elif action in ("video", "music", "voice", "image-edit"):
            cmd = {"video": "generate video of ", "music": "generate music ",
                   "voice": "say ", "image-edit": "edit last image "}[action] + str(prompt or "")
            out = _media_command(me, cmd, cmd.lower())
            if not out:
                raise ValueError("media command not understood")
        elif action != "list":
            raise ValueError("unknown media action")
        save_home(home)
        return {"media": (me.get("media") or [])[-12:], "gallery": (me.get("gallery") or [])[-8:],
                "state": _state_of(me, scope, is_owner, _username_of(home, scope))}

# ---- Doors34 native facets (recarry into planner-live architecture) --
# bursary (money) / lineage (research) / heel (health) / posture (life),
# re-originated natively: per-scope home state, snapshot-merge safe,
# sanitized on every read/write, reserved-label + confirm guards.
_FACET_RESERVED = {"prize","voucher","coupon","award","rebate","grant",
                   "salary","income","bursary","lineage","heel","posture",
                   "honorarium","methodology","instep","tempo","stipend",
                   "fellowship","royalty","please","bursaries","honoraria",
                   "methodologies","tempos","prizes","vouchers","coupons",
                   "awards","rebates","grants","salaries","incomes",
                   "lineages","heels","postures","instep","stipends",
                   "fellowships","royalties","retainer","retainers","paradigm",
                   "paradigms","ankle","ankles","cadence","cadences","honorariums",
                   "insteps","received","confirm","dividend","dividends","epistemology",
                   "epistemologies","calf","calves","rhythm","rhythms","pension",
                   "pensions","ontology","ontologies","thigh","thighs",
                   "horizon","horizons","flat","nested","networked","dawn",
                   "midday","dusk","morning","evening","flexible","empiricist",
                   "rationalist","constructivist","research","task","never",
                   "clear","forget","minus","annuity","annuities","hermeneutics","hermeneutic","wrist",
                   "wrists","season","seasons","literal","contextual","symbolic",
                   "spring","summer","autumn","winter","endowment","endowments",
                   "axiology","axiologies","forearm","forearms","chapter","chapters",
                   "intrinsic","instrumental","relational","opening","middle","closing",
                   "bequest","bequests","teleology","teleologies","bicep","biceps",
                   "interval","intervals","purposeful","functional","emergent",
                   "focused","spaced","restful","inheritance","inheritances",
                   "cosmology","cosmologies","tricep","triceps","stride",
                   "strides","expanding","contracting","cyclic","measured",
                   "unhurried","deliberate","gratuity","gratuities",
                   "linguistics","linguistic","neck","necks","momentum","momentums","momenta",
                   "descriptive","prescriptive","generative","rising",
                   "easing","coasting","subsidy","subsidies",
                   "semiotics","semiotic","shoulder","shoulders","pace","paces",
                   "denotative","connotative","referential","swift",
                   "moderate","leisurely","allowance","allowances",
                   "rhetoric","rhetorical","elbow","elbows","velocity","velocities",
                   "ethos","pathos","logos","accelerating",
                   "cruising","braking","commission","commissions",
                   "heuristics","heuristic","waist","waists","trajectory","trajectories",
                   "availability","representativeness","anchoring","ascending",
                   "plateauing","descending","wage","wages",
                   "sampling","sample","samples","samplings","sampled","hip","hips","orientation","orientations",
                   "systematic","stratified","convenience","widening",
                   "narrowing","stabilizing","severance","severances",
                   "citation","citations","cite","cites","cited","chest","chests","stance","stances",
                   "apa","mla","chicago","advancing","pausing","retreating",
                   "citing","citings","stancing","chesting","chested","severancing","severanced","orienting",
                   "refund","refunds","refunded","refunding","taxonomy","taxonomies","taxonomic",
                   "ribcage","ribcages","ribcaging","ribcaged","rib","ribs","compass","compasses","compassing",
                   "hierarchical","faceted","folksonomy","inward","outward","onward",
                   "folksonomies","inwards","outwards","onwards","taxonomist","taxonomists","taxonomical","folksonomic","hierarchic","hierarchies","hierarchically","faceting","facets","inwardly","outwardly","onwardly","compassed","refundable","refunder","ribcagey",
                   "cashback","cashbacks","ethnography","participant","observational",
                   "autoethnographic","pelvis","waypoint","approaching","resting","departing",
                   "ethnographies","ethnographic","ethnographer","ethnographers","ethnographing","participants","observationally","autoethnography","autoethnographies","pelvises","pelvic","pelvising","pelvised","waypoints","waypointing","approachably","restingly","departed","departure","departures","departs","cashbackable","cashbacker","cashbacking","cashbacked","ethnographist","waypointed","ethnographically","participatory","pelvically","approachable","approaches","approached","rests","rested","departingness","approach","rest","depart","autoethnographer","autoethnographically"}
def _facet_secret(text):
    t = str(text).lower().replace("-", " ")
    return bool(_secret_shaped(text) or _secret_shaped(t) or re.search(
        r"\b(api keys?|private keys?|tokens?|passwords?|secrets?) is\b", t)
        or re.search(r"\b(ghp|sk)[ _][a-z0-9]{6,}", t)
        or re.search(r"\b(api keys?|private keys?|tokens?|passwords?|secrets?|credentials?|privatekey) [a-z0-9]{3,}\b", t)
        or re.search(r"\b[a-z0-9]{4,} (password|token|secret|credential)\b", t)
        or re.search(r"\b(ghp|sk) [a-z0-9]{5,}\b", t)
        or re.search(r"(password|passwd|apikey|privatekey|credential)[a-z0-9]|(secret|token)\d", t.replace(" ", ""))
        or re.search(r"[a-z0-9](password|passwd|apikey|privatekey|credential)", t.replace(" ", ""))
        or re.search(r"\bpass word\b", t))
def _facets(me):
    f = me.get("facets")
    if not isinstance(f, dict): f = {}
    out = {"bursaries": [], "lineage": None, "heel": [],
           "posture": None, "honoraria": [], "methodology": None,
           "instep": [], "tempo": None, "retainers": [],
           "paradigm": None, "ankle": [], "cadence": None,
           "dividends": [], "epistemology": None, "calf": [],
           "rhythm": None, "pensions": [], "ontology": None,
           "thigh": [], "horizon": None, "annuities": [],
           "hermeneutics": None, "wrist": [], "season": None,
           "endowments": [], "axiology": None, "forearm": [],
           "chapter": None, "bequests": [], "teleology": None,
           "bicep": [], "interval": None, "inheritances": [],
           "cosmology": None, "tricep": [], "stride": None, "gratuities": [],
           "linguistics": None, "neck": [], "momentum": None, "subsidies": [],
           "semiotics": None, "shoulder": [], "pace": None, "allowances": [],
           "rhetoric": None, "elbow": [], "velocity": None, "commissions": [],
           "heuristics": None, "waist": [], "trajectory": None, "wages": [],
           "sampling": None, "hip": [], "orientation": None, "severances": [],
           "citation": None, "chest": [], "stance": None, "refunds": [],
           "taxonomy": None, "ribcage": [], "compass": None, "cashbacks": [],
           "ethnography": None, "pelvis": [], "waypoint": None, "rules": []}
    for _kind in ("bursaries", "honoraria", "retainers", "dividends", "pensions", "annuities", "endowments", "bequests", "inheritances", "gratuities", "subsidies", "allowances", "commissions", "wages", "severances", "refunds", "cashbacks"):
     for row in (f.get(_kind) if isinstance(f.get(_kind), list) else []):
        if not isinstance(row, dict): continue
        if not isinstance(row.get("label"), str): continue
        label = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 -]", "",
                       row["label"].lower()).replace("-", " ")).strip()
        amt, got = row.get("amount"), row.get("received", 0)
        import math as _math
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or not isinstance(amt, (int, float)) or isinstance(amt, bool)
                or amt <= 0 or amt > 10**12 or not _math.isfinite(amt)
                or not isinstance(got, (int, float)) or isinstance(got, bool)
                or got < 0 or got > 10**12 or not _math.isfinite(got)
                or amt != int(amt) or got != int(got)
                or _facet_secret(label)):
            continue
        got = min(got, amt)  # concurrent receipts clamp, row never vanishes
        if any(r["label"] == label for r in out[_kind]): continue
        out[_kind].append({"id": {"bursaries":"bursary-","honoraria":"honorarium-","retainers":"retainer-","dividends":"dividend-","pensions":"pension-","annuities":"annuity-","endowments":"endowment-","bequests":"bequest-","inheritances":"inheritance-","gratuities":"gratuity-","subsidies":"subsidy-","allowances":"allowance-","commissions":"commission-","wages":"wage-","severances":"severance-","refunds":"refund-","cashbacks":"cashback-"}[_kind] + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": got,
            "status": "received" if got == amt else
                      "partial" if got else "expected",
            "t": row["t"][:32] if isinstance(row.get("t"), str)
                 and not _facet_secret(row["t"]) else ""})
    out["bursaries"] = out["bursaries"][:50]
    out["honoraria"] = out["honoraria"][:50]
    out["retainers"] = out["retainers"][:50]
    out["dividends"] = out["dividends"][:50]
    out["pensions"] = out["pensions"][:50]
    out["annuities"] = out["annuities"][:50]
    out["endowments"] = out["endowments"][:50]
    out["bequests"] = out["bequests"][:50]
    out["inheritances"] = out["inheritances"][:50]
    out["gratuities"] = out["gratuities"][:50]
    out["subsidies"] = out["subsidies"][:50]
    out["allowances"] = out["allowances"][:50]
    out["commissions"] = out["commissions"][:50]
    out["wages"] = out["wages"][:50]
    out["severances"] = out["severances"][:50]
    out["refunds"] = out["refunds"][:50]
    out["cashbacks"] = out["cashbacks"][:50]
    if f.get("lineage") in ("documented", "traced", "unknown"):
        out["lineage"] = f["lineage"]
    for row in (f.get("heel") if isinstance(f.get("heel"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 20 <= v <= 45:
            out["heel"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["heel"] = out["heel"][-50:]
    if f.get("posture") in ("seated", "standing", "walking"):
        out["posture"] = f["posture"]
    if f.get("methodology") in ("qualitative", "quantitative", "mixed"):
        out["methodology"] = f["methodology"]
    for row in (f.get("instep") if isinstance(f.get("instep"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 15 <= v <= 40 and round(v, 2) == v:
            out["instep"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["instep"] = out["instep"][-50:]
    if f.get("tempo") in ("steady", "brisk", "gentle"):
        out["tempo"] = f["tempo"]
    if f.get("paradigm") in ("positivist", "interpretivist", "pragmatic"):
        out["paradigm"] = f["paradigm"]
    for row in (f.get("ankle") if isinstance(f.get("ankle"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 12 <= v <= 45 and round(v, 2) == v:
            out["ankle"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["ankle"] = out["ankle"][-50:]
    if f.get("cadence") in ("daily", "weekly", "monthly"):
        out["cadence"] = f["cadence"]
    if f.get("epistemology") in ("empiricist", "rationalist", "constructivist"):
        out["epistemology"] = f["epistemology"]
    for row in (f.get("calf") if isinstance(f.get("calf"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 20 <= v <= 60 and round(v, 2) == v:
            out["calf"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["calf"] = out["calf"][-50:]
    if f.get("rhythm") in ("morning", "evening", "flexible"):
        out["rhythm"] = f["rhythm"]
    if f.get("ontology") in ("flat", "nested", "networked"):
        out["ontology"] = f["ontology"]
    for row in (f.get("thigh") if isinstance(f.get("thigh"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 30 <= v <= 80 and round(v, 2) == v:
            out["thigh"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["thigh"] = out["thigh"][-50:]
    if f.get("horizon") in ("dawn", "midday", "dusk"):
        out["horizon"] = f["horizon"]
    if f.get("hermeneutics") in ("literal", "contextual", "symbolic"):
        out["hermeneutics"] = f["hermeneutics"]
    for row in (f.get("wrist") if isinstance(f.get("wrist"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 10 <= v <= 30 and round(v, 2) == v:
            out["wrist"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["wrist"] = out["wrist"][-50:]
    if f.get("season") in ("spring", "summer", "autumn"):
        out["season"] = f["season"]
    if f.get("axiology") in ("intrinsic", "instrumental", "relational"):
        out["axiology"] = f["axiology"]
    for row in (f.get("forearm") if isinstance(f.get("forearm"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 20 <= v <= 40 and round(v, 2) == v:
            out["forearm"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["forearm"] = out["forearm"][-50:]
    if f.get("chapter") in ("opening", "middle", "closing"):
        out["chapter"] = f["chapter"]
    if f.get("teleology") in ("purposeful", "functional", "emergent"):
        out["teleology"] = f["teleology"]
    for row in (f.get("bicep") if isinstance(f.get("bicep"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 20 <= v <= 50 and round(v, 2) == v:
            out["bicep"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["bicep"] = out["bicep"][-50:]
    if f.get("interval") in ("focused", "spaced", "restful"):
        out["interval"] = f["interval"]
    if f.get("cosmology") in ("expanding", "contracting", "cyclic"):
        out["cosmology"] = f["cosmology"]
    for row in (f.get("tricep") if isinstance(f.get("tricep"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 20 <= v <= 50 and round(v, 2) == v:
            out["tricep"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["tricep"] = out["tricep"][-50:]
    if f.get("stride") in ("measured", "unhurried", "deliberate"):
        out["stride"] = f["stride"]
    if f.get("linguistics") in ("descriptive", "prescriptive", "generative"):
        out["linguistics"] = f["linguistics"]
    for row in (f.get("neck") if isinstance(f.get("neck"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 25 <= v <= 50 and round(v, 2) == v:
            out["neck"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["neck"] = out["neck"][-50:]
    if f.get("momentum") in ("rising", "easing", "coasting"):
        out["momentum"] = f["momentum"]
    if f.get("semiotics") in ("denotative", "connotative", "referential"):
        out["semiotics"] = f["semiotics"]
    for row in (f.get("shoulder") if isinstance(f.get("shoulder"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 30 <= v <= 60 and round(v, 2) == v:
            out["shoulder"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["shoulder"] = out["shoulder"][-50:]
    if f.get("pace") in ("swift", "moderate", "leisurely"):
        out["pace"] = f["pace"]
    if f.get("rhetoric") in ("ethos", "pathos", "logos"):
        out["rhetoric"] = f["rhetoric"]
    for row in (f.get("elbow") if isinstance(f.get("elbow"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 20 <= v <= 40 and round(v, 2) == v:
            out["elbow"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["elbow"] = out["elbow"][-50:]
    if f.get("velocity") in ("accelerating", "cruising", "braking"):
        out["velocity"] = f["velocity"]
    if f.get("heuristics") in ("availability", "representativeness", "anchoring"):
        out["heuristics"] = f["heuristics"]
    for row in (f.get("waist") if isinstance(f.get("waist"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 50 <= v <= 150 and round(v, 2) == v:
            out["waist"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["waist"] = out["waist"][-50:]
    if f.get("trajectory") in ("ascending", "plateauing", "descending"):
        out["trajectory"] = f["trajectory"]
    if f.get("sampling") in ("systematic", "stratified", "convenience"):
        out["sampling"] = f["sampling"]
    for row in (f.get("hip") if isinstance(f.get("hip"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 70 <= v <= 150 and round(v, 2) == v:
            out["hip"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["hip"] = out["hip"][-50:]
    if f.get("orientation") in ("widening", "narrowing", "stabilizing"):
        out["orientation"] = f["orientation"]
    if f.get("citation") in ("apa", "mla", "chicago"):
        out["citation"] = f["citation"]
    for row in (f.get("chest") if isinstance(f.get("chest"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 60 <= v <= 160 and round(v, 2) == v:
            out["chest"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["chest"] = out["chest"][-50:]
    if f.get("stance") in ("advancing", "pausing", "retreating"):
        out["stance"] = f["stance"]
    if f.get("taxonomy") in ("hierarchical", "faceted", "folksonomy"):
        out["taxonomy"] = f["taxonomy"]
    for row in (f.get("ribcage") if isinstance(f.get("ribcage"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 60 <= v <= 140 and round(v, 2) == v:
            out["ribcage"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["ribcage"] = out["ribcage"][-50:]
    if f.get("compass") in ("inward", "outward", "onward"):
        out["compass"] = f["compass"]
    if f.get("ethnography") in ("participant", "observational", "autoethnographic"):
        out["ethnography"] = f["ethnography"]
    for row in (f.get("pelvis") if isinstance(f.get("pelvis"), list) else []):
        v = row.get("cm") if isinstance(row, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) \
                and v == v and 70 <= v <= 130 and round(v, 2) == v:
            out["pelvis"].append({"cm": v, "t": row["t"][:32] if isinstance(row.get("t"), str) and not _facet_secret(row["t"]) else ""})
    out["pelvis"] = out["pelvis"][-50:]
    if f.get("waypoint") in ("approaching", "resting", "departing"):
        out["waypoint"] = f["waypoint"]
    _rules = f.get("rules") if isinstance(f.get("rules"), list) else []
    out["rules"] = list(dict.fromkeys(
        r for r in _rules if r in ("never-received", "never-clear-lineage",
                                   "never-clear-posture",
                                   "never-received-honorarium",
                                   "never-clear-methodology",
                                   "never-clear-tempo", "never-received-retainer",
                                   "never-clear-paradigm",
                                   "never-clear-cadence", "never-received-dividend",
                                   "never-clear-epistemology",
                                   "never-clear-rhythm", "never-received-pension",
                                   "never-clear-ontology",
                                   "never-clear-horizon", "never-received-annuity",
                                   "never-clear-hermeneutics",
                                   "never-clear-season", "never-received-endowment",
                                   "never-clear-axiology",
                                   "never-clear-chapter", "never-received-bequest",
                                   "never-clear-teleology",
                                   "never-clear-interval",
                                   "never-received-inheritance",
                                   "never-clear-cosmology",
                                   "never-clear-stride",
                                   "never-received-gratuity",
                                   "never-clear-linguistics",
                                   "never-clear-momentum",
                                   "never-received-subsidy",
                                   "never-clear-semiotics",
                                   "never-clear-pace",
                                   "never-received-allowance",
                                   "never-clear-rhetoric",
                                   "never-clear-velocity",
                                   "never-received-commission",
                                   "never-clear-heuristics",
                                   "never-clear-trajectory",
                                   "never-received-wage",
                                   "never-clear-sampling",
                                   "never-clear-orientation",
                                   "never-received-severance",
                                   "never-clear-citation",
                                   "never-clear-stance",
                                   "never-received-refund",
                                   "never-clear-taxonomy",
                                   "never-clear-compass",
                                   "never-received-cashback",
                                   "never-clear-ethnography",
                                   "never-clear-waypoint")))
    me["facets"] = out
    return out
def _facet_surface(me):
    f = _facets(me)
    exp = sum(r["amount"] - r["received"] for r in f["bursaries"])
    hexp = sum(r["amount"] - r["received"] for r in f["honoraria"])
    rexp = sum(r["amount"] - r["received"] for r in f["retainers"])
    dexp = sum(r["amount"] - r["received"] for r in f["dividends"])
    pexp = sum(r["amount"] - r["received"] for r in f["pensions"])
    aexp = sum(r["amount"] - r["received"] for r in f["annuities"])
    eexp = sum(r["amount"] - r["received"] for r in f["endowments"])
    bexp = sum(r["amount"] - r["received"] for r in f["bequests"])
    iexp = sum(r["amount"] - r["received"] for r in f["inheritances"])
    gexp = sum(r["amount"] - r["received"] for r in f["gratuities"])
    sexp = sum(r["amount"] - r["received"] for r in f["subsidies"])
    alexp = sum(r["amount"] - r["received"] for r in f["allowances"])
    comexp = sum(r["amount"] - r["received"] for r in f["commissions"])
    wageexp = sum(r["amount"] - r["received"] for r in f["wages"])
    sevexp = sum(r["amount"] - r["received"] for r in f["severances"])
    refexp = sum(r["amount"] - r["received"] for r in f["refunds"])
    cbexp = sum(r["amount"] - r["received"] for r in f["cashbacks"])
    nxt = ("chase the expected honorarium — it is not cash until received"
           if hexp else
           "chase the expected bursary — it is not cash until received"
           if exp else "chase the expected retainer — it is not cash until received"
           if rexp else "chase the expected dividend — it is not cash until received"
           if dexp else "chase the expected pension — it is not cash until received"
           if pexp else "chase the expected annuity — it is not cash until received"
           if aexp else "chase the expected endowment — it is not cash until received"
           if eexp else "chase the expected bequest — it is not cash until received"
           if bexp else "chase the expected inheritance — it is not cash until received"
           if iexp else "chase the expected gratuity — it is not cash until received"
           if gexp else "chase the expected subsidy — it is not cash until received"
           if sexp else "chase the expected allowance — it is not cash until received"
           if alexp else "chase the expected refund — it is not cash until received"
           if refexp else "chase the expected cashback — it is not cash until received"
           if cbexp else "chase the expected severance — it is not cash until received"
           if sevexp else "chase the expected wage — it is not cash until received"
           if wageexp else "chase the expected commission — it is not cash until received"
           if comexp else "seated-first: start the task seated, then stand"
           if f["posture"] else "steady-first: one steady block, then review"
           if f["tempo"] else "daily-first: one small daily block, then review"
           if f["cadence"] else {"morning": "morning-first: one morning block, then review",
               "evening": "evening-first: one evening block, then review",
               "flexible": "flexible-first: one block when energy peaks, then review"}[f["rhythm"]]
           if f["rhythm"] else {"dawn": "dawn-first: one dawn block, then review",
               "midday": "midday-first: one midday block, then review",
               "dusk": "dusk-first: one dusk block, then review"}[f["horizon"]]
           if f["horizon"] else {"spring": "spring-first: one spring block, then review",
               "summer": "summer-first: one summer block, then review",
               "autumn": "autumn-first: one autumn block, then review"}[f["season"]]
           if f["season"] else {"opening": "opening-first: one opening block, then review",
               "middle": "middle-first: one middle block, then review",
               "closing": "closing-first: one closing block, then review"}[f["chapter"]]
           if f["chapter"] else {"focused": "focused-first: one focused block, then review",
               "spaced": "spaced-first: one spaced block, then review",
               "restful": "restful-first: one restful block, then review"}[f["interval"]]
           if f["interval"] else {"measured": "measured-first: one measured block, then review",
               "unhurried": "unhurried-first: one unhurried block, then review",
               "deliberate": "deliberate-first: one deliberate block, then review"}[f["stride"]]
           if f["stride"] else {"rising": "rising-first: one rising block, then review",
               "easing": "easing-first: one easing block, then review",
               "coasting": "coasting-first: one coasting block, then review"}[f["momentum"]]
           if f["momentum"] else {"swift": "swift-first: one swift block, then review",
               "moderate": "moderate-first: one moderate block, then review",
               "leisurely": "leisurely-first: one leisurely block, then review"}[f["pace"]]
           if f["pace"] else {"accelerating": "accelerating-first: one accelerating block, then review",
               "cruising": "cruising-first: one cruising block, then review",
               "braking": "braking-first: one braking block, then review"}[f["velocity"]]
           if f["velocity"] else {"ascending": "ascending-first: one ascending block, then review",
               "plateauing": "plateauing-first: one plateauing block, then review",
               "descending": "descending-first: one descending block, then review"}[f["trajectory"]]
           if f["trajectory"] else {"widening": "widening-first: one widening block, then review",
               "narrowing": "narrowing-first: one narrowing block, then review",
               "stabilizing": "stabilizing-first: one stabilizing block, then review"}[f["orientation"]]
           if f["orientation"] else {"advancing": "advancing-first: one advancing block, then review",
               "pausing": "pausing-first: one pausing block, then review",
               "retreating": "retreating-first: one retreating block, then review"}[f["stance"]]
           if f["stance"] else {"inward": "inward-first: one inward block, then review",
               "outward": "outward-first: one outward block, then review",
               "onward": "onward-first: one onward block, then review"}[f["compass"]]
           if f["compass"] else {"approaching": "approaching-first: one approaching block, then review",
               "resting": "resting-first: one resting block, then review",
               "departing": "departing-first: one departing block, then review"}[f["waypoint"]]
           if f["waypoint"] else None)
    return {**f, "bursary_expected_total": exp,
            "honorarium_expected_total": hexp, "retainer_expected_total": rexp,
            "dividend_expected_total": dexp, "pension_expected_total": pexp,
            "annuity_expected_total": aexp, "endowment_expected_total": eexp, "bequest_expected_total": bexp, "inheritance_expected_total": iexp, "gratuity_expected_total": gexp, "subsidy_expected_total": sexp, "allowance_expected_total": alexp, "commission_expected_total": comexp, "wage_expected_total": wageexp, "severance_expected_total": sevexp, "refund_expected_total": refexp, "cashback_expected_total": cbexp,
            "next_move": nxt,
            "heel_tracking_not_diagnosis": True,
            "instep_tracking_not_diagnosis": True,
            "lineage_declared_not_verified": True,
            "methodology_declared_not_verified": True,
            "ankle_tracking_not_diagnosis": True,
            "paradigm_declared_not_verified": True,
            "calf_tracking_not_diagnosis": True,
            "epistemology_declared_not_verified": True,
            "thigh_tracking_not_diagnosis": True,
            "ontology_declared_not_verified": True,
            "wrist_tracking_not_diagnosis": True,
            "hermeneutics_declared_not_verified": True,
            "forearm_tracking_not_diagnosis": True,
            "axiology_declared_not_verified": True,
            "bicep_tracking_not_diagnosis": True,
            "teleology_declared_not_verified": True,
            "tricep_tracking_not_diagnosis": True,
            "cosmology_declared_not_verified": True,
            "neck_tracking_not_diagnosis": True,
            "linguistics_declared_not_verified": True,
            "shoulder_tracking_not_diagnosis": True,
            "semiotics_declared_not_verified": True,
            "elbow_tracking_not_diagnosis": True,
            "rhetoric_declared_not_verified": True,
            "waist_tracking_not_diagnosis": True,
            "heuristics_declared_not_verified": True,
            "hip_tracking_not_diagnosis": True,
            "sampling_declared_not_verified": True,
            "chest_tracking_not_diagnosis": True,
            "citation_declared_not_verified": True,
            "ribcage_tracking_not_diagnosis": True,
            "taxonomy_declared_not_verified": True,
            "pelvis_tracking_not_diagnosis": True,
            "ethnography_declared_not_verified": True}
def _facet_chat(me, msg, low):
    """Returns (reply, tool) or None. Guards mirror doors33 breaker:
    reserved labels refused (never accepted-then-vanished), forget
    received bursary not shadowed, confirm only overrides its own rule."""
    t = re.sub(r"\s+please[.!]?$", "", low.strip().rstrip(".!"))
    t = re.sub(r"^please\s+", "", t)
    f = _facets(me)
    def find(label):
        return next((r for r in f["bursaries"] if r["label"] == label), None)
    m = re.fullmatch(r"never received(?: bursary)?", t)
    if m:
        if "never-received" not in f["rules"]: f["rules"].append("never-received")
        return ("Rule locked: bursary receipts are blocked unless you say "
                "'confirm received bursary …'."), "doors34.rule"
    m = re.fullmatch(r"never clear (lineage|posture|methodology|tempo|paradigm|cadence|epistemology|rhythm|ontology|horizon|hermeneutics|season|axiology|chapter|teleology|interval|cosmology|stride|linguistics|momentum|semiotics|pace|rhetoric|velocity|heuristics|trajectory|sampling|orientation|citation|stance|taxonomy|compass|ethnography|waypoint)", t)
    if m:
        r = "never-clear-" + m.group(1)
        if r not in f["rules"]: f["rules"].append(r)
        return (f"Rule locked: {m.group(1)} won't clear without "
                f"'confirm clear {m.group(1)}'."), "doors34.rule"
    m = re.fullmatch(r"(confirm )?received bursary ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0:
            return "Refused: received amount must be positive.", "doors34.refused-amount"
        if "never-received" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received rule — say 'confirm "
                    "received bursary …' to override that rule only."), \
                   "doors34.refused-rule"
        row = find(label)
        if not row:
            return (f"No expected bursary '{label}' logged — log it first: "
                    f"'bursary {label} {amt}'."), "doors34.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives bursary {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors34.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Bursary {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors34.bursary-received"
    m = re.fullmatch(r"bursary ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m:
        label = re.sub(r"\s+", " ", m.group(1)).replace("-", " ").strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12:
            return "Refused: bursary amount out of range.", "doors34.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a bursary needs its own name, not prize/voucher/"
                    "coupon/award."), "doors34.refused-reserved"
        if find(label):
            return f"Bursary {label} is already logged.", "doors34.bursary-dupe"
        if len(f["bursaries"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors34.refused-cap"
        f["bursaries"].append({"id": "bursary-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Bursary {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors34.bursary"
    m = re.fullmatch(r"(?:drop|forget) (received )?bursary ([a-z0-9 -]+)", t)
    if m:
        row = find(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such bursary stored.", "doors34.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Bursary {row['label']} exists but nothing received "
                    "yet — 'forget bursary …' removes it."), "doors34.forget-miss"
        f["bursaries"].remove(row)
        needle = "bursary " + row["label"]
        me["chat"] = [c for c in me.get("chat", [])
                      if needle not in str(c).lower()]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if needle not in str(c).lower()]
            if needle in str(th.get("title", "")).lower():
                th["title"] = "New chat"
        return "Forgotten: bursary (chat purged too).", "doors34.forget"
    m = re.fullmatch(r"forget (posture|lineage|heel|methodology|tempo|instep|paradigm|cadence|ankle|epistemology|rhythm|calf|ontology|horizon|thigh|hermeneutics|season|wrist|axiology|chapter|forearm|teleology|interval|bicep|cosmology|stride|tricep|linguistics|momentum|neck|semiotics|pace|shoulder|rhetoric|velocity|elbow|heuristics|trajectory|waist|sampling|orientation|hip|citation|stance|chest|taxonomy|compass|ribcage|ethnography|waypoint|pelvis)", t)
    if m:
        kind = m.group(1)
        if f"never-clear-{kind}" in f["rules"]:
            return (f"Blocked by your never-clear-{kind} rule — say "
                    f"'confirm clear {kind}'."), "doors35.refused-rule"
        if not f[kind]:
            _ns = "doors50" if kind in ("ethnography", "waypoint", "pelvis") else "doors49" if kind in ("taxonomy", "compass", "ribcage") else "doors48" if kind in ("citation", "stance", "chest") else "doors47" if kind in ("sampling", "orientation", "hip") else "doors46" if kind in ("heuristics", "trajectory", "waist") else "doors45" if kind in ("rhetoric", "velocity", "elbow") else "doors44" if kind in ("semiotics", "pace", "shoulder") else "doors43" if kind in ("linguistics", "momentum", "neck") else "doors42" if kind in ("cosmology", "stride", "tricep") else "doors41" if kind in ("teleology", "interval", "bicep") else "doors40" if kind in ("axiology", "chapter", "forearm") else "doors39" if kind in ("hermeneutics", "season", "wrist") else "doors38" if kind in ("ontology", "horizon", "thigh") else "doors37" if kind in ("epistemology", "rhythm", "calf") else "doors36"
            return f"No {kind} stored — nothing to forget.", f"{_ns}.forget-miss"
        if kind in ("heel", "instep", "ankle", "calf", "thigh", "wrist", "forearm", "bicep", "tricep", "neck", "shoulder", "elbow", "waist", "hip", "chest", "ribcage", "pelvis"): f[kind] = []
        else: f[kind] = None
        _hit = (lambda txt: bool(re.search(r"\b" + kind + r"\b", txt))) if kind in ("pace", "velocity", "rhetoric", "elbow", "trajectory", "heuristics", "waist", "orientation", "sampling", "hip", "stance", "citation", "chest", "compass", "taxonomy", "ribcage", "waypoint", "ethnography", "pelvis") else (lambda txt: kind in txt)
        me["chat"] = [c for c in me.get("chat", [])
                      if not _hit(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _hit(str(c).lower())]
            if _hit(str(th.get("title", "")).lower()):
                th["title"] = "New chat"
        return f"Forgotten: {kind}.", ("doors50.forget" if kind in ("ethnography", "waypoint", "pelvis") else "doors49.forget" if kind in ("taxonomy", "compass", "ribcage") else "doors48.forget" if kind in ("citation", "stance", "chest") else "doors47.forget" if kind in ("sampling", "orientation", "hip") else "doors46.forget" if kind in ("heuristics", "trajectory", "waist") else "doors45.forget" if kind in ("rhetoric", "velocity", "elbow") else "doors44.forget" if kind in ("semiotics", "pace", "shoulder") else "doors43.forget" if kind in ("linguistics", "momentum", "neck") else "doors42.forget" if kind in ("cosmology", "stride", "tricep") else "doors41.forget" if kind in ("teleology", "interval", "bicep") else "doors40.forget" if kind in ("axiology", "chapter", "forearm") else "doors39.forget" if kind in ("hermeneutics", "season", "wrist") else "doors38.forget" if kind in ("ontology", "horizon", "thigh") else "doors35.forget")
    m = re.fullmatch(r"(?:research )?lineage (documented|traced|unknown)", t)
    if m:
        f["lineage"] = m.group(1)
        return (f"Research lineage declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors34.lineage"
    m = re.fullmatch(r"(confirm )?clear (lineage|posture|methodology|tempo|paradigm|cadence|epistemology|rhythm|ontology|horizon|hermeneutics|season|axiology|chapter|teleology|interval|cosmology|stride|linguistics|momentum|semiotics|pace|rhetoric|velocity|heuristics|trajectory|sampling|orientation|citation|stance|taxonomy|compass|ethnography|waypoint)", t)
    if m:
        kind = m.group(2)
        if f"never-clear-{kind}" in f["rules"] and not m.group(1):
            return (f"Blocked by your never-clear-{kind} rule — say "
                    f"'confirm clear {kind}'."), "doors34.refused-rule"
        was = f[kind]; f[kind] = None
        if was and kind in ("epistemology", "rhythm", "ontology", "horizon", "hermeneutics", "season", "axiology", "chapter", "teleology", "interval", "cosmology", "stride", "linguistics", "momentum", "semiotics", "pace", "rhetoric", "velocity", "heuristics", "trajectory", "sampling", "orientation", "citation", "stance", "taxonomy", "compass", "ethnography", "waypoint"):
            _hit = (lambda txt: bool(re.search(r"\b(?:" + kind + "|" + was + r")\b", txt))) if kind in ("pace", "velocity", "rhetoric", "elbow", "trajectory", "heuristics", "waist", "orientation", "sampling", "hip", "stance", "citation", "chest", "compass", "taxonomy", "ribcage", "waypoint", "ethnography", "pelvis") else (lambda txt: kind in txt or was in txt)
            me["chat"] = [c for c in me.get("chat", [])
                          if not _hit(str(c).lower())]
            for th in _ensure_chats(me):
                th["messages"] = [c for c in th.get("messages", [])
                                  if not _hit(str(c).lower())]
                if _hit(str(th.get("title", "")).lower()):
                    th["title"] = "New chat"
        return (f"Cleared: {kind}." if was else
                f"{kind} was already clear — nothing to do."), "doors34.clear"
    m = re.fullmatch(r"heel(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 20 <= v <= 45:
            return ("Refused: heel circumference tracking range is "
                    "20–45cm — check the measurement."), "doors34.refused-range"
        f["heel"].append({"cm": v, "t": _stamp()}); f["heel"] = f["heel"][-50:]
        return (f"Heel {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors34.heel"
    if re.fullmatch(r"heel(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: heel needs at most two decimals, 20–45cm."), \
               "doors34.refused-range"
    m = re.fullmatch(r"(?:task )?posture (seated|standing|walking)", t)
    if m:
        f["posture"] = m.group(1)
        return (f"Task posture: {m.group(1)}. Next move seated-first: "
                "start seated, then stand for the next block."), \
               "doors34.posture"
    # ---- Doors35 facets: honorarium/methodology/instep/tempo ----
    m = re.fullmatch(r"never received honorarium", t)
    if m:
        if "never-received-honorarium" not in f["rules"]:
            f["rules"].append("never-received-honorarium")
        return ("Rule locked: honorarium receipts are blocked unless you "
                "say 'confirm received honorarium …'."), "doors35.rule"
    def hfind(label):
        return next((r for r in f["honoraria"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received honorarium ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0:
            return "Refused: received amount must be positive.", "doors35.refused-amount"
        if "never-received-honorarium" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-honorarium rule — say "
                    "'confirm received honorarium …' to override that rule "
                    "only."), "doors35.refused-rule"
        row = hfind(label)
        if not row:
            return (f"No expected honorarium '{label}' logged — log it "
                    f"first: 'honorarium {label} {amt}'."), "doors35.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives honorarium {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors35.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Honorarium {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors35.honorarium-received"
    m = re.fullmatch(r"honorarium ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m:
        label = re.sub(r"\s+", " ", m.group(1)).replace("-", " ").strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12:
            return "Refused: honorarium amount out of range.", "doors35.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "an honorarium needs its own name, not bursary/prize/"
                    "voucher/coupon/award."), "doors35.refused-reserved"
        if hfind(label):
            return f"Honorarium {label} is already logged.", "doors35.honorarium-dupe"
        if len(f["honoraria"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors35.refused-cap"
        f["honoraria"].append({"id": "honorarium-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Honorarium {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors35.honorarium"
    m = re.fullmatch(r"(?:drop|forget) (received )?honorarium ([a-z0-9 -]+)", t)
    if m:
        row = hfind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such honorarium stored.", "doors35.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Honorarium {row['label']} exists but nothing received "
                    "yet — 'forget honorarium …' removes it."), "doors35.forget-miss"
        f["honoraria"].remove(row)
        needle = "honorarium " + row["label"]
        me["chat"] = [c for c in me.get("chat", [])
                      if needle not in str(c).lower()]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if needle not in str(c).lower()]
            if needle in str(th.get("title", "")).lower():
                th["title"] = "New chat"
        return "Forgotten: honorarium (chat purged too).", "doors35.forget"
    m = re.fullmatch(r"(?:research )?methodology (qualitative|quantitative|mixed)", t)
    if m:
        f["methodology"] = m.group(1)
        return (f"Research methodology declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors35.methodology"
    m = re.fullmatch(r"instep(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 15 <= v <= 40:
            return ("Refused: instep circumference tracking range is "
                    "15–40cm — check the measurement."), "doors35.refused-range"
        f["instep"].append({"cm": v, "t": _stamp()}); f["instep"] = f["instep"][-50:]
        return (f"Instep {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors35.instep"
    if re.fullmatch(r"instep(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: instep needs at most two decimals, 15–40cm."), \
               "doors35.refused-range"
    m = re.fullmatch(r"(?:task )?tempo (steady|brisk|gentle)", t)
    if m:
        f["tempo"] = m.group(1)
        return (f"Task tempo: {m.group(1)}. Next move steady-first: "
                "one steady block, then review."), "doors35.tempo"
    # ---- Doors36 facets: retainer/paradigm/ankle/cadence ----
    m = re.fullmatch(r"never received retainer", t)
    if m:
        if "never-received-retainer" not in f["rules"]:
            f["rules"].append("never-received-retainer")
        return ("Rule locked: retainer receipts are blocked unless you "
                "say 'confirm received retainer …'."), "doors36.rule"
    def rfind(label):
        return next((r for r in f["retainers"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received retainer ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors36.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0:
            return "Refused: received amount must be positive.", "doors36.refused-amount"
        if "never-received-retainer" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-retainer rule — say "
                    "'confirm received retainer …' to override that rule "
                    "only."), "doors36.refused-rule"
        row = rfind(label)
        if not row:
            return (f"No expected retainer '{label}' logged — log it "
                    f"first: 'retainer {label} {amt}'."), "doors36.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives retainer {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors36.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Retainer {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors36.retainer-received"
    m = re.fullmatch(r"retainer ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors36.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1)).replace("-", " ").strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12:
            return "Refused: retainer amount out of range.", "doors36.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a retainer needs its own name, not bursary/honorarium/"
                    "prize/voucher/coupon/award."), "doors36.refused-reserved"
        if rfind(label):
            return f"Retainer {label} is already logged.", "doors36.retainer-dupe"
        if len(f["retainers"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors36.refused-cap"
        f["retainers"].append({"id": "retainer-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Retainer {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors36.retainer"
    m = re.fullmatch(r"(?:drop|forget) (received )?retainer ([a-z0-9 -]+)", t)
    if m:
        row = rfind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such retainer stored.", "doors36.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Retainer {row['label']} exists but nothing received "
                    "yet — 'forget retainer …' removes it."), "doors36.forget-miss"
        f["retainers"].remove(row)
        _pat = re.compile(r"retainer " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            if _pat.search(str(th.get("title", "")).lower()):
                th["title"] = "New chat"
        return "Forgotten: retainer (chat purged too).", "doors36.forget"
    m = re.fullmatch(r"(?:research )?paradigm (positivist|interpretivist|pragmatic)", t)
    if m:
        f["paradigm"] = m.group(1)
        return (f"Research paradigm declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors36.paradigm"
    m = re.fullmatch(r"ankle(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 12 <= v <= 45:
            return ("Refused: ankle circumference tracking range is "
                    "12–45cm — check the measurement."), "doors36.refused-range"
        f["ankle"].append({"cm": v, "t": _stamp()}); f["ankle"] = f["ankle"][-50:]
        return (f"Ankle {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors36.ankle"
    if re.fullmatch(r"ankle(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: ankle needs at most two decimals, 12–45cm."), \
               "doors36.refused-range"
    m = re.fullmatch(r"(?:task )?cadence (daily|weekly|monthly)", t)
    if m:
        f["cadence"] = m.group(1)
        return (f"Task cadence: {m.group(1)}. Next move daily-first: "
                "one small daily block, then review."), "doors36.cadence"
    # ---- Doors37 facets: dividend/epistemology/calf/rhythm ----
    m = re.fullmatch(r"never received dividend", t)
    if m:
        if "never-received-dividend" not in f["rules"]:
            f["rules"].append("never-received-dividend")
        return ("Rule locked: dividend receipts are blocked unless you "
                "say 'confirm received dividend …'."), "doors37.rule"
    def dfind(label):
        return next((r for r in f["dividends"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received dividend ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors37.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0:
            return "Refused: received amount must be positive.", "doors37.refused-amount"
        if "never-received-dividend" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-dividend rule — say "
                    "'confirm received dividend …' to override that rule "
                    "only."), "doors37.refused-rule"
        row = dfind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected dividend '{_sh}' logged — log it "
                    f"first: 'dividend {_sh} {amt}'."), "doors37.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives dividend {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors37.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Dividend {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors37.dividend-received"
    m = re.fullmatch(r"dividend ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors37.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1)).replace("-", " ").strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12:
            return "Refused: dividend amount out of range.", "doors37.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a dividend needs its own name, not retainer/bursary/"
                    "honorarium/prize/voucher/coupon/award."), "doors37.refused-reserved"
        if dfind(label):
            return f"Dividend {label} is already logged.", "doors37.dividend-dupe"
        if len(f["dividends"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors37.refused-cap"
        f["dividends"].append({"id": "dividend-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Dividend {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors37.dividend"
    m = re.fullmatch(r"(?:drop|forget) (received )?dividend ([a-z0-9 -]+)", t)
    if m:
        row = dfind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such dividend stored.", "doors37.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Dividend {row['label']} exists but nothing received "
                    "yet — 'forget dividend …' removes it."), "doors37.forget-miss"
        f["dividends"].remove(row)
        _pat = re.compile(r"dividend " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = str(th.get("title", "")).lower()
            if _pat.search(_ti) or ("dividend " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: dividend (chat purged too).", "doors37.forget"
    m = re.fullmatch(r"(?:research )?epistemology (empiricist|rationalist|constructivist)", t)
    if m:
        if "never-clear-epistemology" in f["rules"] and f["epistemology"] and f["epistemology"] != m.group(1):
            return ("Blocked by your never-clear-epistemology rule — say "
                    "'confirm clear epistemology' first."), "doors37.refused-rule"
        f["epistemology"] = m.group(1)
        return (f"Research epistemology declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors37.epistemology"
    m = re.fullmatch(r"calf(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 20 <= v <= 60:
            return ("Refused: calf circumference tracking range is "
                    "20–60cm — check the measurement."), "doors37.refused-range"
        f["calf"].append({"cm": v, "t": _stamp()}); f["calf"] = f["calf"][-50:]
        return (f"Calf {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors37.calf"
    if re.fullmatch(r"calf(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: calf needs at most two decimals, 20–60cm."), \
               "doors37.refused-range"
    m = re.fullmatch(r"(?:task )?rhythm (morning|evening|flexible)", t)
    if m:
        if "never-clear-rhythm" in f["rules"] and f["rhythm"] and f["rhythm"] != m.group(1):
            return ("Blocked by your never-clear-rhythm rule — say "
                    "'confirm clear rhythm' first."), "doors37.refused-rule"
        f["rhythm"] = m.group(1)
        _mv = {"morning": "morning-first: one morning block, then review",
               "evening": "evening-first: one evening block, then review",
               "flexible": "flexible-first: one block when energy peaks, then review"}[m.group(1)]
        return f"Task rhythm: {m.group(1)}. Next move {_mv}.", "doors37.rhythm"
    # ---- Doors38 facets: pension/ontology/thigh/horizon ----
    m = re.fullmatch(r"never received pension", t)
    if m:
        if "never-received-pension" not in f["rules"]:
            f["rules"].append("never-received-pension")
        return ("Rule locked: pension receipts are blocked unless you "
                "say 'confirm received pension …'."), "doors38.rule"
    def pfind(label):
        return next((r for r in f["pensions"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received pension ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors38.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors38.refused-amount"
        if "never-received-pension" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-pension rule — say "
                    "'confirm received pension …' to override that rule "
                    "only."), "doors38.refused-rule"
        row = pfind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected pension '{_sh}' logged — log it "
                    f"first: 'pension {_sh} {amt}'."), "doors38.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives pension {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors38.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Pension {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors38.pension-received"
    m = re.fullmatch(r"pension ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors38.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: pension amount out of range.", "doors38.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a pension needs its own name, not dividend/retainer/"
                    "bursary/honorarium/prize/voucher/coupon/award."), "doors38.refused-reserved"
        if pfind(label):
            return f"Pension {label} is already logged.", "doors38.pension-dupe"
        if len(f["pensions"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors38.refused-cap"
        f["pensions"].append({"id": "pension-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Pension {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors38.pension"
    m = re.fullmatch(r"(?:drop|forget) (received )?pension ([a-z0-9 -]+)", t)
    if m:
        row = pfind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such pension stored.", "doors38.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Pension {row['label']} exists but nothing received "
                    "yet — 'forget pension …' removes it."), "doors38.forget-miss"
        f["pensions"].remove(row)
        _pat = re.compile(r"pension " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("pension " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: pension (chat purged too).", "doors38.forget"
    m = re.fullmatch(r"(?:research )?ontology (flat|nested|networked)", t)
    if m:
        if "never-clear-ontology" in f["rules"] and f["ontology"] != m.group(1):
            return ("Blocked by your never-clear-ontology rule — say "
                    "'confirm clear ontology' first."), "doors38.refused-rule"
        f["ontology"] = m.group(1)
        return (f"Research ontology declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors38.ontology"
    m = re.fullmatch(r"thigh(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 30 <= v <= 80:
            return ("Refused: thigh circumference tracking range is "
                    "30–80cm — check the measurement."), "doors38.refused-range"
        if len(f["thigh"]) >= 50:
            return "Refused: 50 stored already — forget thigh first.", "doors38.refused-cap"
        f["thigh"].append({"cm": v, "t": _stamp()}); f["thigh"] = f["thigh"][-50:]
        return (f"Thigh {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors38.thigh"
    if re.fullmatch(r"thigh(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: thigh needs at most two decimals, 30–80cm."), \
               "doors38.refused-range"
    m = re.fullmatch(r"(?:task )?horizon (dawn|midday|dusk)", t)
    if m:
        if "never-clear-horizon" in f["rules"] and f["horizon"] != m.group(1):
            return ("Blocked by your never-clear-horizon rule — say "
                    "'confirm clear horizon' first."), "doors38.refused-rule"
        f["horizon"] = m.group(1)
        _mv = {"dawn": "dawn-first: one dawn block, then review",
               "midday": "midday-first: one midday block, then review",
               "dusk": "dusk-first: one dusk block, then review"}[m.group(1)]
        return f"Task horizon: {m.group(1)}. Next move {_mv}.", "doors38.horizon"
    # ---- Doors39 facets: annuity/hermeneutics/wrist/season ----
    m = re.fullmatch(r"never received annuity", t)
    if m:
        if "never-received-annuity" not in f["rules"]:
            f["rules"].append("never-received-annuity")
        return ("Rule locked: annuity receipts are blocked unless you "
                "say 'confirm received annuity …'."), "doors39.rule"
    def afind(label):
        return next((r for r in f["annuities"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received annuity ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors39.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors39.refused-amount"
        if "never-received-annuity" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-annuity rule — say "
                    "'confirm received annuity …' to override that rule "
                    "only."), "doors39.refused-rule"
        row = afind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected annuity '{_sh}' logged — log it "
                    f"first: 'annuity {_sh} {amt}'."), "doors39.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives annuity {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors39.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Annuity {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors39.annuity-received"
    m = re.fullmatch(r"annuity ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors39.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: annuity amount out of range.", "doors39.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "an annuity needs its own name, not pension/dividend/"
                    "retainer/bursary/honorarium/prize/voucher/coupon/award."), "doors39.refused-reserved"
        if afind(label):
            return f"Annuity {label} is already logged.", "doors39.annuity-dupe"
        if len(f["annuities"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors39.refused-cap"
        f["annuities"].append({"id": "annuity-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Annuity {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors39.annuity"
    m = re.fullmatch(r"(?:drop|forget) (received )?annuity ([a-z0-9 -]+)", t)
    if m:
        row = afind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such annuity stored.", "doors39.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Annuity {row['label']} exists but nothing received "
                    "yet — 'forget annuity …' removes it."), "doors39.forget-miss"
        f["annuities"].remove(row)
        _pat = re.compile(r"annuity " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("annuity " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: annuity (chat purged too).", "doors39.forget"
    m = re.fullmatch(r"(?:research )?hermeneutics (literal|contextual|symbolic)", t)
    if m:
        if "never-clear-hermeneutics" in f["rules"] and f["hermeneutics"] != m.group(1):
            return ("Blocked by your never-clear-hermeneutics rule — say "
                    "'confirm clear hermeneutics' first."), "doors39.refused-rule"
        f["hermeneutics"] = m.group(1)
        return (f"Research hermeneutics declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors39.hermeneutics"
    m = re.fullmatch(r"wrist(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 10 <= v <= 30:
            return ("Refused: wrist circumference tracking range is "
                    "10–30cm — check the measurement."), "doors39.refused-range"
        if len(f["wrist"]) >= 50:
            return "Refused: 50 stored already — forget wrist first.", "doors39.refused-cap"
        f["wrist"].append({"cm": v, "t": _stamp()}); f["wrist"] = f["wrist"][-50:]
        return (f"Wrist {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors39.wrist"
    if re.fullmatch(r"wrist(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: wrist needs at most two decimals, 10–30cm."), \
               "doors39.refused-range"
    m = re.fullmatch(r"(?:task )?season (spring|summer|autumn)", t)
    if m:
        if "never-clear-season" in f["rules"] and f["season"] != m.group(1):
            return ("Blocked by your never-clear-season rule — say "
                    "'confirm clear season' first."), "doors39.refused-rule"
        f["season"] = m.group(1)
        _mv = {"spring": "spring-first: one spring block, then review",
               "summer": "summer-first: one summer block, then review",
               "autumn": "autumn-first: one autumn block, then review"}[m.group(1)]
        return f"Task season: {m.group(1)}. Next move {_mv}.", "doors39.season"
    # ---- Doors40 facets: endowment/axiology/forearm/chapter ----
    m = re.fullmatch(r"never received endowment", t)
    if m:
        if "never-received-endowment" not in f["rules"]:
            f["rules"].append("never-received-endowment")
        return ("Rule locked: endowment receipts are blocked unless you "
                "say 'confirm received endowment …'."), "doors40.rule"
    def efind(label):
        return next((r for r in f["endowments"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received endowment ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors40.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors40.refused-amount"
        if "never-received-endowment" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-endowment rule — say "
                    "'confirm received endowment …' to override that rule "
                    "only."), "doors40.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected endowment '{_sh}' logged — log it "
                    f"first: 'endowment {_sh} {amt}'."), "doors40.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives endowment {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors40.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Endowment {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors40.endowment-received"
    m = re.fullmatch(r"endowment ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors40.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: endowment amount out of range.", "doors40.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "an endowment needs its own name, not annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors40.refused-reserved"
        if efind(label):
            return f"Endowment {label} is already logged.", "doors40.endowment-dupe"
        if len(f["endowments"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors40.refused-cap"
        f["endowments"].append({"id": "endowment-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Endowment {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors40.endowment"
    m = re.fullmatch(r"(?:drop|forget) (received )?endowment ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such endowment stored.", "doors40.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Endowment {row['label']} exists but nothing received "
                    "yet — 'forget endowment …' removes it."), "doors40.forget-miss"
        f["endowments"].remove(row)
        _pat = re.compile(r"endowment " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("endowment " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: endowment (chat purged too).", "doors40.forget"
    m = re.fullmatch(r"(?:research )?axiology (intrinsic|instrumental|relational)", t)
    if m:
        if "never-clear-axiology" in f["rules"] and f["axiology"] != m.group(1):
            return ("Blocked by your never-clear-axiology rule — say "
                    "'confirm clear axiology' first."), "doors40.refused-rule"
        f["axiology"] = m.group(1)
        return (f"Research axiology declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors40.axiology"
    m = re.fullmatch(r"forearm(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 20 <= v <= 40:
            return ("Refused: forearm circumference tracking range is "
                    "20–40cm — check the measurement."), "doors40.refused-range"
        if len(f["forearm"]) >= 50:
            return "Refused: 50 stored already — forget forearm first.", "doors40.refused-cap"
        f["forearm"].append({"cm": v, "t": _stamp()}); f["forearm"] = f["forearm"][-50:]
        return (f"Forearm {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors40.forearm"
    if re.fullmatch(r"forearm(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: forearm needs at most two decimals, 20–40cm."), \
               "doors40.refused-range"
    m = re.fullmatch(r"(?:task )?chapter (opening|middle|closing)", t)
    if m:
        if "never-clear-chapter" in f["rules"] and f["chapter"] != m.group(1):
            return ("Blocked by your never-clear-chapter rule — say "
                    "'confirm clear chapter' first."), "doors40.refused-rule"
        f["chapter"] = m.group(1)
        _mv = {"opening": "opening-first: one opening block, then review",
               "middle": "middle-first: one middle block, then review",
               "closing": "closing-first: one closing block, then review"}[m.group(1)]
        return f"Task chapter: {m.group(1)}. Next move {_mv}.", "doors40.chapter"
    if re.match(r"(?:please )?(?:endowment|endowments|axiology|axiologies|forearm|forearms|chapter|chapters)\b", t) or \
            re.match(r"(?:my (?:axiology|chapter) is|(?:delete|remove|erase) (?:endowment|axiology|forearm|chapter))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:endowment|endowments|axiology|axiologies|forearm|forearms|chapter|chapters)\b", t) or \
            re.match(r"my (?:endowment|axiology|forearm|chapter) is\b", t) or \
            re.fullmatch(r"endowment [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:endowment|endowments|axiology|axiologies|forearm|forearms|chapter|chapters)\b", t) or \
            re.search(r"\b(?:endowment|axiology|forearm|chapter)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:endowment|endowments|axiology|axiologies|forearm|forearms|chapter|chapters)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'endowment "
                "<name> <amount>', 'axiology intrinsic|instrumental|relational', "
                "'forearm 28cm', 'chapter opening|middle|closing'."), \
               "doors40.refused-compound"
    # ---- Doors50 facets: cashback/ethnography/pelvis/waypoint ----
    m = re.fullmatch(r"never received cashback", t)
    if m:
        if "never-received-cashback" not in f["rules"]:
            f["rules"].append("never-received-cashback")
        return ("Rule locked: cashback receipts are blocked unless you "
                "say 'confirm received cashback …'."), "doors50.rule"
    def efind(label):
        return next((r for r in f["cashbacks"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received cashback ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors50.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors50.refused-amount"
        if "never-received-cashback" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-cashback rule — say "
                    "'confirm received cashback …' to override that rule "
                    "only."), "doors50.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected cashback '{_sh}' logged — log it "
                    f"first: 'cashback {_sh} {amt}'."), "doors50.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives cashback {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors50.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Cashback {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors50.cashback-received"
    m = re.fullmatch(r"cashback ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors50.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: cashback amount out of range.", "doors50.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a cashback needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors50.refused-reserved"
        if efind(label):
            return f"Cashback {label} is already logged.", "doors50.cashback-dupe"
        if len(f["cashbacks"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors50.refused-cap"
        f["cashbacks"].append({"id": "cashback-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Cashback {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors50.cashback"
    m = re.fullmatch(r"(?:drop|forget) (received )?cashback ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such cashback stored.", "doors50.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Cashback {row['label']} exists but nothing received "
                    "yet — 'forget cashback …' removes it."), "doors50.forget-miss"
        f["cashbacks"].remove(row)
        _pat = re.compile(r"cashback " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("cashback " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: cashback (chat purged too).", "doors50.forget"
    m = re.fullmatch(r"(?:research )?ethnography (participant|observational|autoethnographic)", t)
    if m:
        if "never-clear-ethnography" in f["rules"] and f["ethnography"] != m.group(1):
            return ("Blocked by your never-clear-ethnography rule — say "
                    "'confirm clear ethnography' first."), "doors50.refused-rule"
        f["ethnography"] = m.group(1)
        return (f"Research ethnography declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "ethnographies live sources or names them unavailable."), \
               "doors50.ethnography"
    m = re.fullmatch(r"pelvis(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 70 <= v <= 130:
            return ("Refused: pelvis circumference tracking range is "
                    "70–130cm — check the measurement."), "doors50.refused-range"
        if len(f["pelvis"]) >= 50:
            return "Refused: 50 stored already — forget pelvis first.", "doors50.refused-cap"
        f["pelvis"].append({"cm": v, "t": _stamp()}); f["pelvis"] = f["pelvis"][-50:]
        return (f"Pelvis {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors50.pelvis"
    if re.fullmatch(r"pelvis(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: pelvis needs at most two decimals, 70–130cm."), \
               "doors50.refused-range"
    m = re.fullmatch(r"(?:task )?waypoint (approaching|resting|departing)", t)
    if m:
        if "never-clear-waypoint" in f["rules"] and f["waypoint"] != m.group(1):
            return ("Blocked by your never-clear-waypoint rule — say "
                    "'confirm clear waypoint' first."), "doors50.refused-rule"
        f["waypoint"] = m.group(1)
        _mv = {"approaching": "approaching-first: one approaching block, then review",
               "resting": "resting-first: one resting block, then review",
               "departing": "departing-first: one departing block, then review"}[m.group(1)]
        return f"Task waypoint: {m.group(1)}. Next move {_mv}.", "doors50.waypoint"
    if re.match(r"(?:please )?(?:cashback|cashbacks|cashbacking|cashbacked|ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|pelvis|pelvises|pelvising|pelvised|waypoint|waypoints|waypointing|waypoints|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation)\b", t) or \
            re.match(r"(?:my (?:ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|waypoint|waypoints|waypointing|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation) is|(?:delete|remove|erase) (?:cashback|ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|pelvis|waypoint|waypoints|waypointing|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:cashback|cashbacks|cashbacking|cashbacked|ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|pelvis|pelvises|pelvising|pelvised|waypoint|waypoints|waypointing|waypoints|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation)\b", t) or \
            re.match(r"my (?:cashback|ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|pelvis|waypoint|waypoints|waypointing|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation) is\b", t) or \
            re.fullmatch(r"cashback [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:cashback|cashbacks|cashbacking|cashbacked|ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|pelvis|pelvises|pelvising|pelvised|waypoint|waypoints|waypointing|waypoints|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation)\b", t) or \
            re.search(r"\b(?:cashback|ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|pelvis|waypoint|waypoints|waypointing|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:cashback|cashbacks|cashbacking|cashbacked|ethnography|ethnographic|ethnographies|ethnographies|ethnographic|ethnographic|ethnographies|pelvis|pelvises|pelvising|pelvised|waypoint|waypoints|waypointing|waypoints|ethnographies|ethnographic|ethnographer|ethnographers|ethnographing|participants|observationally|autoethnography|autoethnographies|pelvises|pelvic|pelvising|pelvised|waypoints|waypointing|approachably|restingly|departed|departure|departures|departs|cashbackable|cashbacker|cashbacking|cashbacked|ethnographist|waypointed|ethnographically|participatory|pelvically|approachable|approaches|approached|rests|rested|departingness|approach|rest|depart|autoethnographer|autoethnographically|participant-observer|participant-observation)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'cashback "
                "<name> <amount>', 'ethnography participant|observational|autoethnographic', "
                "'pelvis 98cm', 'waypoint approaching|resting|departing'."), \
               "doors50.refused-compound"
    # ---- Doors49 facets: refund/taxonomy/ribcage/compass ----
    m = re.fullmatch(r"never received refund", t)
    if m:
        if "never-received-refund" not in f["rules"]:
            f["rules"].append("never-received-refund")
        return ("Rule locked: refund receipts are blocked unless you "
                "say 'confirm received refund …'."), "doors49.rule"
    def efind(label):
        return next((r for r in f["refunds"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received refund ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors49.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors49.refused-amount"
        if "never-received-refund" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-refund rule — say "
                    "'confirm received refund …' to override that rule "
                    "only."), "doors49.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected refund '{_sh}' logged — log it "
                    f"first: 'refund {_sh} {amt}'."), "doors49.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives refund {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors49.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Refund {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors49.refund-received"
    m = re.fullmatch(r"refund ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors49.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: refund amount out of range.", "doors49.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a refund needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors49.refused-reserved"
        if efind(label):
            return f"Refund {label} is already logged.", "doors49.refund-dupe"
        if len(f["refunds"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors49.refused-cap"
        f["refunds"].append({"id": "refund-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Refund {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors49.refund"
    m = re.fullmatch(r"(?:drop|forget) (received )?refund ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such refund stored.", "doors49.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Refund {row['label']} exists but nothing received "
                    "yet — 'forget refund …' removes it."), "doors49.forget-miss"
        f["refunds"].remove(row)
        _pat = re.compile(r"refund " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("refund " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: refund (chat purged too).", "doors49.forget"
    m = re.fullmatch(r"(?:research )?taxonomy (hierarchical|faceted|folksonomy)", t)
    if m:
        if "never-clear-taxonomy" in f["rules"] and f["taxonomy"] != m.group(1):
            return ("Blocked by your never-clear-taxonomy rule — say "
                    "'confirm clear taxonomy' first."), "doors49.refused-rule"
        f["taxonomy"] = m.group(1)
        return (f"Research taxonomy declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "taxonomies live sources or names them unavailable."), \
               "doors49.taxonomy"
    m = re.fullmatch(r"ribcage(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 60 <= v <= 140:
            return ("Refused: ribcage circumference tracking range is "
                    "60–140cm — check the measurement."), "doors49.refused-range"
        if len(f["ribcage"]) >= 50:
            return "Refused: 50 stored already — forget ribcage first.", "doors49.refused-cap"
        f["ribcage"].append({"cm": v, "t": _stamp()}); f["ribcage"] = f["ribcage"][-50:]
        return (f"Ribcage {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors49.ribcage"
    if re.fullmatch(r"ribcage(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: ribcage needs at most two decimals, 60–140cm."), \
               "doors49.refused-range"
    m = re.fullmatch(r"(?:task )?compass (inward|outward|onward)", t)
    if m:
        if "never-clear-compass" in f["rules"] and f["compass"] != m.group(1):
            return ("Blocked by your never-clear-compass rule — say "
                    "'confirm clear compass' first."), "doors49.refused-rule"
        f["compass"] = m.group(1)
        _mv = {"inward": "inward-first: one inward block, then review",
               "outward": "outward-first: one outward block, then review",
               "onward": "onward-first: one onward block, then review"}[m.group(1)]
        return f"Task compass: {m.group(1)}. Next move {_mv}.", "doors49.compass"
    if re.match(r"(?:please )?(?:refund|refunds|refunding|refunded|taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|ribcage|ribcages|ribcaging|ribcaged|rib|ribs|compass|compasses|compassing|compasses|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey)\b", t) or \
            re.match(r"(?:my (?:taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|compass|compasses|compassing|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey) is|(?:delete|remove|erase) (?:refund|taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|ribcage|compass|compasses|compassing|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:refund|refunds|refunding|refunded|taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|ribcage|ribcages|ribcaging|ribcaged|rib|ribs|compass|compasses|compassing|compasses|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey)\b", t) or \
            re.match(r"my (?:refund|taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|ribcage|compass|compasses|compassing|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey) is\b", t) or \
            re.fullmatch(r"refund [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:refund|refunds|refunding|refunded|taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|ribcage|ribcages|ribcaging|ribcaged|rib|ribs|compass|compasses|compassing|compasses|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey)\b", t) or \
            re.search(r"\b(?:refund|taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|ribcage|compass|compasses|compassing|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:refund|refunds|refunding|refunded|taxonomy|taxonomic|taxonomies|taxonomies|taxonomic|taxonomic|taxonomies|ribcage|ribcages|ribcaging|ribcaged|rib|ribs|compass|compasses|compassing|compasses|folksonomies|inwards|outwards|onwards|taxonomist|taxonomists|taxonomical|folksonomic|hierarchic|hierarchies|hierarchically|faceting|facets|inwardly|outwardly|onwardly|compassed|refundable|refunder|ribcagey)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'refund "
                "<name> <amount>', 'taxonomy hierarchical|faceted|folksonomy', "
                "'ribcage 92cm', 'compass inward|outward|onward'."), \
               "doors49.refused-compound"
    # ---- Doors48 facets: severance/citation/chest/stance ----
    m = re.fullmatch(r"never received severance", t)
    if m:
        if "never-received-severance" not in f["rules"]:
            f["rules"].append("never-received-severance")
        return ("Rule locked: severance receipts are blocked unless you "
                "say 'confirm received severance …'."), "doors48.rule"
    def efind(label):
        return next((r for r in f["severances"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received severance ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors48.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors48.refused-amount"
        if "never-received-severance" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-severance rule — say "
                    "'confirm received severance …' to override that rule "
                    "only."), "doors48.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected severance '{_sh}' logged — log it "
                    f"first: 'severance {_sh} {amt}'."), "doors48.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives severance {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors48.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Severance {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors48.severance-received"
    m = re.fullmatch(r"severance ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors48.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: severance amount out of range.", "doors48.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a severance needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors48.refused-reserved"
        if efind(label):
            return f"Severance {label} is already logged.", "doors48.severance-dupe"
        if len(f["severances"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors48.refused-cap"
        f["severances"].append({"id": "severance-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Severance {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors48.severance"
    m = re.fullmatch(r"(?:drop|forget) (received )?severance ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such severance stored.", "doors48.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Severance {row['label']} exists but nothing received "
                    "yet — 'forget severance …' removes it."), "doors48.forget-miss"
        f["severances"].remove(row)
        _pat = re.compile(r"severance " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("severance " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: severance (chat purged too).", "doors48.forget"
    m = re.fullmatch(r"(?:research )?citation (apa|mla|chicago)", t)
    if m:
        if "never-clear-citation" in f["rules"] and f["citation"] != m.group(1):
            return ("Blocked by your never-clear-citation rule — say "
                    "'confirm clear citation' first."), "doors48.refused-rule"
        f["citation"] = m.group(1)
        return (f"Research citation declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors48.citation"
    m = re.fullmatch(r"chest(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 60 <= v <= 160:
            return ("Refused: chest circumference tracking range is "
                    "60–160cm — check the measurement."), "doors48.refused-range"
        if len(f["chest"]) >= 50:
            return "Refused: 50 stored already — forget chest first.", "doors48.refused-cap"
        f["chest"].append({"cm": v, "t": _stamp()}); f["chest"] = f["chest"][-50:]
        return (f"Chest {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors48.chest"
    if re.fullmatch(r"chest(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: chest needs at most two decimals, 60–160cm."), \
               "doors48.refused-range"
    m = re.fullmatch(r"(?:task )?stance (advancing|pausing|retreating)", t)
    if m:
        if "never-clear-stance" in f["rules"] and f["stance"] != m.group(1):
            return ("Blocked by your never-clear-stance rule — say "
                    "'confirm clear stance' first."), "doors48.refused-rule"
        f["stance"] = m.group(1)
        _mv = {"advancing": "advancing-first: one advancing block, then review",
               "pausing": "pausing-first: one pausing block, then review",
               "retreating": "retreating-first: one retreating block, then review"}[m.group(1)]
        return f"Task stance: {m.group(1)}. Next move {_mv}.", "doors48.stance"
    if re.match(r"(?:please )?(?:severance|severances|severancing|severanced|citation|cite|cites|citations|cited|citing|citings|chest|chests|chesting|chested|stance|stances|stancing|stances)\b", t) or \
            re.match(r"(?:my (?:citation|cite|cites|citations|cited|citing|citings|stance|stances|stancing) is|(?:delete|remove|erase) (?:severance|citation|cite|cites|citations|cited|citing|citings|chest|stance|stances|stancing))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:severance|severances|severancing|severanced|citation|cite|cites|citations|cited|citing|citings|chest|chests|chesting|chested|stance|stances|stancing|stances)\b", t) or \
            re.match(r"my (?:severance|citation|cite|cites|citations|cited|citing|citings|chest|stance|stances|stancing) is\b", t) or \
            re.fullmatch(r"severance [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:severance|severances|severancing|severanced|citation|cite|cites|citations|cited|citing|citings|chest|chests|chesting|chested|stance|stances|stancing|stances)\b", t) or \
            re.search(r"\b(?:severance|citation|cite|cites|citations|cited|citing|citings|chest|stance|stances|stancing)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:severance|severances|severancing|severanced|citation|cite|cites|citations|cited|citing|citings|chest|chests|chesting|chested|stance|stances|stancing|stances)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'severance "
                "<name> <amount>', 'citation apa|mla|chicago', "
                "'chest 98cm', 'stance advancing|pausing|retreating'."), \
               "doors48.refused-compound"
    # ---- Doors47 facets: wage/sampling/hip/orientation ----
    m = re.fullmatch(r"never received wage", t)
    if m:
        if "never-received-wage" not in f["rules"]:
            f["rules"].append("never-received-wage")
        return ("Rule locked: wage receipts are blocked unless you "
                "say 'confirm received wage …'."), "doors47.rule"
    def efind(label):
        return next((r for r in f["wages"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received wage ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors47.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors47.refused-amount"
        if "never-received-wage" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-wage rule — say "
                    "'confirm received wage …' to override that rule "
                    "only."), "doors47.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected wage '{_sh}' logged — log it "
                    f"first: 'wage {_sh} {amt}'."), "doors47.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives wage {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors47.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Wage {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors47.wage-received"
    m = re.fullmatch(r"wage ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors47.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: wage amount out of range.", "doors47.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a wage needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors47.refused-reserved"
        if efind(label):
            return f"Wage {label} is already logged.", "doors47.wage-dupe"
        if len(f["wages"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors47.refused-cap"
        f["wages"].append({"id": "wage-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Wage {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors47.wage"
    m = re.fullmatch(r"(?:drop|forget) (received )?wage ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such wage stored.", "doors47.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Wage {row['label']} exists but nothing received "
                    "yet — 'forget wage …' removes it."), "doors47.forget-miss"
        f["wages"].remove(row)
        _pat = re.compile(r"wage " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("wage " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: wage (chat purged too).", "doors47.forget"
    m = re.fullmatch(r"(?:research )?sampling (systematic|stratified|convenience)", t)
    if m:
        if "never-clear-sampling" in f["rules"] and f["sampling"] != m.group(1):
            return ("Blocked by your never-clear-sampling rule — say "
                    "'confirm clear sampling' first."), "doors47.refused-rule"
        f["sampling"] = m.group(1)
        return (f"Research sampling declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors47.sampling"
    m = re.fullmatch(r"hip(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 70 <= v <= 150:
            return ("Refused: hip circumference tracking range is "
                    "70–150cm — check the measurement."), "doors47.refused-range"
        if len(f["hip"]) >= 50:
            return "Refused: 50 stored already — forget hip first.", "doors47.refused-cap"
        f["hip"].append({"cm": v, "t": _stamp()}); f["hip"] = f["hip"][-50:]
        return (f"Hip {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors47.hip"
    if re.fullmatch(r"hip(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: hip needs at most two decimals, 70–150cm."), \
               "doors47.refused-range"
    m = re.fullmatch(r"(?:task )?orientation (widening|narrowing|stabilizing)", t)
    if m:
        if "never-clear-orientation" in f["rules"] and f["orientation"] != m.group(1):
            return ("Blocked by your never-clear-orientation rule — say "
                    "'confirm clear orientation' first."), "doors47.refused-rule"
        f["orientation"] = m.group(1)
        _mv = {"widening": "widening-first: one widening block, then review",
               "narrowing": "narrowing-first: one narrowing block, then review",
               "stabilizing": "stabilizing-first: one stabilizing block, then review"}[m.group(1)]
        return f"Task orientation: {m.group(1)}. Next move {_mv}.", "doors47.orientation"
    if re.match(r"(?:please )?(?:wage|wages|sampling|sample|samples|samplings|sampled|hip|hips|orientation|orientations|orienting|orientations)\b", t) or \
            re.match(r"(?:my (?:sampling|sample|samples|samplings|sampled|orientation|orientations|orienting) is|(?:delete|remove|erase) (?:wage|sampling|sample|samples|samplings|sampled|hip|orientation|orientations|orienting))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:wage|wages|sampling|sample|samples|samplings|sampled|hip|hips|orientation|orientations|orienting|orientations)\b", t) or \
            re.match(r"my (?:wage|sampling|sample|samples|samplings|sampled|hip|orientation|orientations|orienting) is\b", t) or \
            re.fullmatch(r"wage [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:wage|wages|sampling|sample|samples|samplings|sampled|hip|hips|orientation|orientations|orienting|orientations)\b", t) or \
            re.search(r"\b(?:wage|sampling|sample|samples|samplings|sampled|hip|orientation|orientations|orienting)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:wage|wages|sampling|sample|samples|samplings|sampled|hip|hips|orientation|orientations|orienting|orientations)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'wage "
                "<name> <amount>', 'sampling systematic|stratified|convenience', "
                "'hip 92cm', 'orientation widening|narrowing|stabilizing'."), \
               "doors47.refused-compound"
    # ---- Doors46 facets: commission/heuristics/waist/trajectory ----
    m = re.fullmatch(r"never received commission", t)
    if m:
        if "never-received-commission" not in f["rules"]:
            f["rules"].append("never-received-commission")
        return ("Rule locked: commission receipts are blocked unless you "
                "say 'confirm received commission …'."), "doors46.rule"
    def efind(label):
        return next((r for r in f["commissions"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received commission ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors46.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors46.refused-amount"
        if "never-received-commission" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-commission rule — say "
                    "'confirm received commission …' to override that rule "
                    "only."), "doors46.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected commission '{_sh}' logged — log it "
                    f"first: 'commission {_sh} {amt}'."), "doors46.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives commission {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors46.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Commission {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors46.commission-received"
    m = re.fullmatch(r"commission ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors46.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: commission amount out of range.", "doors46.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a commission needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors46.refused-reserved"
        if efind(label):
            return f"Commission {label} is already logged.", "doors46.commission-dupe"
        if len(f["commissions"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors46.refused-cap"
        f["commissions"].append({"id": "commission-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Commission {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors46.commission"
    m = re.fullmatch(r"(?:drop|forget) (received )?commission ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such commission stored.", "doors46.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Commission {row['label']} exists but nothing received "
                    "yet — 'forget commission …' removes it."), "doors46.forget-miss"
        f["commissions"].remove(row)
        _pat = re.compile(r"commission " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("commission " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: commission (chat purged too).", "doors46.forget"
    m = re.fullmatch(r"(?:research )?heuristics (availability|representativeness|anchoring)", t)
    if m:
        if "never-clear-heuristics" in f["rules"] and f["heuristics"] != m.group(1):
            return ("Blocked by your never-clear-heuristics rule — say "
                    "'confirm clear heuristics' first."), "doors46.refused-rule"
        f["heuristics"] = m.group(1)
        return (f"Research heuristics declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors46.heuristics"
    m = re.fullmatch(r"waist(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 50 <= v <= 150:
            return ("Refused: waist circumference tracking range is "
                    "50–150cm — check the measurement."), "doors46.refused-range"
        if len(f["waist"]) >= 50:
            return "Refused: 50 stored already — forget waist first.", "doors46.refused-cap"
        f["waist"].append({"cm": v, "t": _stamp()}); f["waist"] = f["waist"][-50:]
        return (f"Waist {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors46.waist"
    if re.fullmatch(r"waist(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: waist needs at most two decimals, 50–150cm."), \
               "doors46.refused-range"
    m = re.fullmatch(r"(?:task )?trajectory (ascending|plateauing|descending)", t)
    if m:
        if "never-clear-trajectory" in f["rules"] and f["trajectory"] != m.group(1):
            return ("Blocked by your never-clear-trajectory rule — say "
                    "'confirm clear trajectory' first."), "doors46.refused-rule"
        f["trajectory"] = m.group(1)
        _mv = {"ascending": "ascending-first: one ascending block, then review",
               "plateauing": "plateauing-first: one plateauing block, then review",
               "descending": "descending-first: one descending block, then review"}[m.group(1)]
        return f"Task trajectory: {m.group(1)}. Next move {_mv}.", "doors46.trajectory"
    if re.match(r"(?:please )?(?:commission|commissions|heuristics|heuristic|waist|waists|trajectory|trajectories|trajectories)\b", t) or \
            re.match(r"(?:my (?:heuristics|heuristic|trajectory|trajectories) is|(?:delete|remove|erase) (?:commission|heuristics|heuristic|waist|trajectory|trajectories))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:commission|commissions|heuristics|heuristic|waist|waists|trajectory|trajectories|trajectories)\b", t) or \
            re.match(r"my (?:commission|heuristics|heuristic|waist|trajectory|trajectories) is\b", t) or \
            re.fullmatch(r"commission [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:commission|commissions|heuristics|heuristic|waist|waists|trajectory|trajectories|trajectories)\b", t) or \
            re.search(r"\b(?:commission|heuristics|heuristic|waist|trajectory|trajectories)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:commission|commissions|heuristics|heuristic|waist|waists|trajectory|trajectories|trajectories)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'commission "
                "<name> <amount>', 'heuristics availability|representativeness|anchoring', "
                "'waist 82cm', 'trajectory ascending|plateauing|descending'."), \
               "doors46.refused-compound"
    # ---- Doors45 facets: allowance/rhetoric/elbow/velocity ----
    m = re.fullmatch(r"never received allowance", t)
    if m:
        if "never-received-allowance" not in f["rules"]:
            f["rules"].append("never-received-allowance")
        return ("Rule locked: allowance receipts are blocked unless you "
                "say 'confirm received allowance …'."), "doors45.rule"
    def efind(label):
        return next((r for r in f["allowances"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received allowance ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors45.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors45.refused-amount"
        if "never-received-allowance" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-allowance rule — say "
                    "'confirm received allowance …' to override that rule "
                    "only."), "doors45.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected allowance '{_sh}' logged — log it "
                    f"first: 'allowance {_sh} {amt}'."), "doors45.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives allowance {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors45.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Allowance {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors45.allowance-received"
    m = re.fullmatch(r"allowance ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors45.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: allowance amount out of range.", "doors45.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "an allowance needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors45.refused-reserved"
        if efind(label):
            return f"Allowance {label} is already logged.", "doors45.allowance-dupe"
        if len(f["allowances"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors45.refused-cap"
        f["allowances"].append({"id": "allowance-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Allowance {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors45.allowance"
    m = re.fullmatch(r"(?:drop|forget) (received )?allowance ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such allowance stored.", "doors45.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Allowance {row['label']} exists but nothing received "
                    "yet — 'forget allowance …' removes it."), "doors45.forget-miss"
        f["allowances"].remove(row)
        _pat = re.compile(r"allowance " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("allowance " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: allowance (chat purged too).", "doors45.forget"
    m = re.fullmatch(r"(?:research )?rhetoric (ethos|pathos|logos)", t)
    if m:
        if "never-clear-rhetoric" in f["rules"] and f["rhetoric"] != m.group(1):
            return ("Blocked by your never-clear-rhetoric rule — say "
                    "'confirm clear rhetoric' first."), "doors45.refused-rule"
        f["rhetoric"] = m.group(1)
        return (f"Research rhetoric declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors45.rhetoric"
    m = re.fullmatch(r"elbow(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 20 <= v <= 40:
            return ("Refused: elbow circumference tracking range is "
                    "20–40cm — check the measurement."), "doors45.refused-range"
        if len(f["elbow"]) >= 50:
            return "Refused: 50 stored already — forget elbow first.", "doors45.refused-cap"
        f["elbow"].append({"cm": v, "t": _stamp()}); f["elbow"] = f["elbow"][-50:]
        return (f"Elbow {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors45.elbow"
    if re.fullmatch(r"elbow(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: elbow needs at most two decimals, 20–40cm."), \
               "doors45.refused-range"
    m = re.fullmatch(r"(?:task )?velocity (accelerating|cruising|braking)", t)
    if m:
        if "never-clear-velocity" in f["rules"] and f["velocity"] != m.group(1):
            return ("Blocked by your never-clear-velocity rule — say "
                    "'confirm clear velocity' first."), "doors45.refused-rule"
        f["velocity"] = m.group(1)
        _mv = {"accelerating": "accelerating-first: one accelerating block, then review",
               "cruising": "cruising-first: one cruising block, then review",
               "braking": "braking-first: one braking block, then review"}[m.group(1)]
        return f"Task velocity: {m.group(1)}. Next move {_mv}.", "doors45.velocity"
    if re.match(r"(?:please )?(?:allowance|allowances|rhetoric|rhetorical|elbow|elbows|velocity|velocities|velocities)\b", t) or \
            re.match(r"(?:my (?:rhetoric|rhetorical|velocity|velocities) is|(?:delete|remove|erase) (?:allowance|rhetoric|rhetorical|elbow|velocity|velocities))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:allowance|allowances|rhetoric|rhetorical|elbow|elbows|velocity|velocities|velocities)\b", t) or \
            re.match(r"my (?:allowance|rhetoric|rhetorical|elbow|velocity|velocities) is\b", t) or \
            re.fullmatch(r"allowance [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:allowance|allowances|rhetoric|rhetorical|elbow|elbows|velocity|velocities|velocities)\b", t) or \
            re.search(r"\b(?:allowance|rhetoric|rhetorical|elbow|velocity|velocities)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:allowance|allowances|rhetoric|rhetorical|elbow|elbows|velocity|velocities|velocities)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'allowance "
                "<name> <amount>', 'rhetoric ethos|pathos|logos', "
                "'elbow 32cm', 'velocity accelerating|cruising|braking'."), \
               "doors45.refused-compound"
    # ---- Doors44 facets: subsidy/semiotics/shoulder/pace ----
    m = re.fullmatch(r"never received subsidy", t)
    if m:
        if "never-received-subsidy" not in f["rules"]:
            f["rules"].append("never-received-subsidy")
        return ("Rule locked: subsidy receipts are blocked unless you "
                "say 'confirm received subsidy …'."), "doors44.rule"
    def efind(label):
        return next((r for r in f["subsidies"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received subsidy ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors44.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors44.refused-amount"
        if "never-received-subsidy" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-subsidy rule — say "
                    "'confirm received subsidy …' to override that rule "
                    "only."), "doors44.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected subsidy '{_sh}' logged — log it "
                    f"first: 'subsidy {_sh} {amt}'."), "doors44.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives subsidy {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors44.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Subsidy {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors44.subsidy-received"
    m = re.fullmatch(r"subsidy ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors44.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: subsidy amount out of range.", "doors44.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a subsidy needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors44.refused-reserved"
        if efind(label):
            return f"Subsidy {label} is already logged.", "doors44.subsidy-dupe"
        if len(f["subsidies"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors44.refused-cap"
        f["subsidies"].append({"id": "subsidy-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Subsidy {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors44.subsidy"
    m = re.fullmatch(r"(?:drop|forget) (received )?subsidy ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such subsidy stored.", "doors44.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Subsidy {row['label']} exists but nothing received "
                    "yet — 'forget subsidy …' removes it."), "doors44.forget-miss"
        f["subsidies"].remove(row)
        _pat = re.compile(r"subsidy " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("subsidy " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: subsidy (chat purged too).", "doors44.forget"
    m = re.fullmatch(r"(?:research )?semiotics (denotative|connotative|referential)", t)
    if m:
        if "never-clear-semiotics" in f["rules"] and f["semiotics"] != m.group(1):
            return ("Blocked by your never-clear-semiotics rule — say "
                    "'confirm clear semiotics' first."), "doors44.refused-rule"
        f["semiotics"] = m.group(1)
        return (f"Research semiotics declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors44.semiotics"
    m = re.fullmatch(r"shoulder(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 30 <= v <= 60:
            return ("Refused: shoulder circumference tracking range is "
                    "30–60cm — check the measurement."), "doors44.refused-range"
        if len(f["shoulder"]) >= 50:
            return "Refused: 50 stored already — forget shoulder first.", "doors44.refused-cap"
        f["shoulder"].append({"cm": v, "t": _stamp()}); f["shoulder"] = f["shoulder"][-50:]
        return (f"Shoulder {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors44.shoulder"
    if re.fullmatch(r"shoulder(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: shoulder needs at most two decimals, 30–60cm."), \
               "doors44.refused-range"
    m = re.fullmatch(r"(?:task )?pace (swift|moderate|leisurely)", t)
    if m:
        if "never-clear-pace" in f["rules"] and f["pace"] != m.group(1):
            return ("Blocked by your never-clear-pace rule — say "
                    "'confirm clear pace' first."), "doors44.refused-rule"
        f["pace"] = m.group(1)
        _mv = {"swift": "swift-first: one swift block, then review",
               "moderate": "moderate-first: one moderate block, then review",
               "leisurely": "leisurely-first: one leisurely block, then review"}[m.group(1)]
        return f"Task pace: {m.group(1)}. Next move {_mv}.", "doors44.pace"
    if re.match(r"(?:please )?(?:subsidy|subsidies|semiotics|semiotic|shoulder|shoulders|pace|paces|paces)\b", t) or \
            re.match(r"(?:my (?:semiotics|semiotic|pace|paces) is|(?:delete|remove|erase) (?:subsidy|semiotics|semiotic|shoulder|pace|paces))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:subsidy|subsidies|semiotics|semiotic|shoulder|shoulders|pace|paces|paces)\b", t) or \
            re.match(r"my (?:subsidy|semiotics|semiotic|shoulder|pace|paces) is\b", t) or \
            re.fullmatch(r"subsidy [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:subsidy|subsidies|semiotics|semiotic|shoulder|shoulders|pace|paces|paces)\b", t) or \
            re.search(r"\b(?:subsidy|semiotics|semiotic|shoulder|pace|paces)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:subsidy|subsidies|semiotics|semiotic|shoulder|shoulders|pace|paces|paces)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'subsidy "
                "<name> <amount>', 'semiotics denotative|connotative|referential', "
                "'shoulder 32cm', 'pace swift|moderate|leisurely'."), \
               "doors44.refused-compound"
    # ---- Doors43 facets: gratuity/linguistics/neck/momentum ----
    m = re.fullmatch(r"never received gratuity", t)
    if m:
        if "never-received-gratuity" not in f["rules"]:
            f["rules"].append("never-received-gratuity")
        return ("Rule locked: gratuity receipts are blocked unless you "
                "say 'confirm received gratuity …'."), "doors43.rule"
    def efind(label):
        return next((r for r in f["gratuities"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received gratuity ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors43.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors43.refused-amount"
        if "never-received-gratuity" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-gratuity rule — say "
                    "'confirm received gratuity …' to override that rule "
                    "only."), "doors43.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected gratuity '{_sh}' logged — log it "
                    f"first: 'gratuity {_sh} {amt}'."), "doors43.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives gratuity {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors43.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Gratuity {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors43.gratuity-received"
    m = re.fullmatch(r"gratuity ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors43.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: gratuity amount out of range.", "doors43.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a gratuity needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors43.refused-reserved"
        if efind(label):
            return f"Gratuity {label} is already logged.", "doors43.gratuity-dupe"
        if len(f["gratuities"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors43.refused-cap"
        f["gratuities"].append({"id": "gratuity-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Gratuity {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors43.gratuity"
    m = re.fullmatch(r"(?:drop|forget) (received )?gratuity ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such gratuity stored.", "doors43.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Gratuity {row['label']} exists but nothing received "
                    "yet — 'forget gratuity …' removes it."), "doors43.forget-miss"
        f["gratuities"].remove(row)
        _pat = re.compile(r"gratuity " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("gratuity " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: gratuity (chat purged too).", "doors43.forget"
    m = re.fullmatch(r"(?:research )?linguistics (descriptive|prescriptive|generative)", t)
    if m:
        if "never-clear-linguistics" in f["rules"] and f["linguistics"] != m.group(1):
            return ("Blocked by your never-clear-linguistics rule — say "
                    "'confirm clear linguistics' first."), "doors43.refused-rule"
        f["linguistics"] = m.group(1)
        return (f"Research linguistics declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors43.linguistics"
    m = re.fullmatch(r"neck(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 25 <= v <= 50:
            return ("Refused: neck circumference tracking range is "
                    "25–50cm — check the measurement."), "doors43.refused-range"
        if len(f["neck"]) >= 50:
            return "Refused: 50 stored already — forget neck first.", "doors43.refused-cap"
        f["neck"].append({"cm": v, "t": _stamp()}); f["neck"] = f["neck"][-50:]
        return (f"Neck {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors43.neck"
    if re.fullmatch(r"neck(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: neck needs at most two decimals, 25–50cm."), \
               "doors43.refused-range"
    m = re.fullmatch(r"(?:task )?momentum (rising|easing|coasting)", t)
    if m:
        if "never-clear-momentum" in f["rules"] and f["momentum"] != m.group(1):
            return ("Blocked by your never-clear-momentum rule — say "
                    "'confirm clear momentum' first."), "doors43.refused-rule"
        f["momentum"] = m.group(1)
        _mv = {"rising": "rising-first: one rising block, then review",
               "easing": "easing-first: one easing block, then review",
               "coasting": "coasting-first: one coasting block, then review"}[m.group(1)]
        return f"Task momentum: {m.group(1)}. Next move {_mv}.", "doors43.momentum"
    if re.match(r"(?:please )?(?:gratuity|gratuities|linguistics|linguistic|neck|necks|momentum|momentums|momenta)\b", t) or \
            re.match(r"(?:my (?:linguistics|linguistic|momentum|momenta) is|(?:delete|remove|erase) (?:gratuity|linguistics|linguistic|neck|momentum|momenta))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:gratuity|gratuities|linguistics|linguistic|neck|necks|momentum|momentums|momenta)\b", t) or \
            re.match(r"my (?:gratuity|linguistics|linguistic|neck|momentum|momenta) is\b", t) or \
            re.fullmatch(r"gratuity [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:gratuity|gratuities|linguistics|linguistic|neck|necks|momentum|momentums|momenta)\b", t) or \
            re.search(r"\b(?:gratuity|linguistics|linguistic|neck|momentum|momenta)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:gratuity|gratuities|linguistics|linguistic|neck|necks|momentum|momentums|momenta)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'gratuity "
                "<name> <amount>', 'linguistics descriptive|prescriptive|generative', "
                "'neck 32cm', 'momentum rising|easing|coasting'."), \
               "doors43.refused-compound"
    # ---- Doors42 facets: inheritance/cosmology/tricep/stride ----
    m = re.fullmatch(r"never received inheritance", t)
    if m:
        if "never-received-inheritance" not in f["rules"]:
            f["rules"].append("never-received-inheritance")
        return ("Rule locked: inheritance receipts are blocked unless you "
                "say 'confirm received inheritance …'."), "doors42.rule"
    def efind(label):
        return next((r for r in f["inheritances"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received inheritance ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors42.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors42.refused-amount"
        if "never-received-inheritance" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-inheritance rule — say "
                    "'confirm received inheritance …' to override that rule "
                    "only."), "doors42.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected inheritance '{_sh}' logged — log it "
                    f"first: 'inheritance {_sh} {amt}'."), "doors42.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives inheritance {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors42.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Inheritance {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors42.inheritance-received"
    m = re.fullmatch(r"inheritance ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors42.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: inheritance amount out of range.", "doors42.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "an inheritance needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors42.refused-reserved"
        if efind(label):
            return f"Inheritance {label} is already logged.", "doors42.inheritance-dupe"
        if len(f["inheritances"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors42.refused-cap"
        f["inheritances"].append({"id": "inheritance-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Inheritance {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors42.inheritance"
    m = re.fullmatch(r"(?:drop|forget) (received )?inheritance ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such inheritance stored.", "doors42.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Inheritance {row['label']} exists but nothing received "
                    "yet — 'forget inheritance …' removes it."), "doors42.forget-miss"
        f["inheritances"].remove(row)
        _pat = re.compile(r"inheritance " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("inheritance " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: inheritance (chat purged too).", "doors42.forget"
    m = re.fullmatch(r"(?:research )?cosmology (expanding|contracting|cyclic)", t)
    if m:
        if "never-clear-cosmology" in f["rules"] and f["cosmology"] != m.group(1):
            return ("Blocked by your never-clear-cosmology rule — say "
                    "'confirm clear cosmology' first."), "doors42.refused-rule"
        f["cosmology"] = m.group(1)
        return (f"Research cosmology declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors42.cosmology"
    m = re.fullmatch(r"tricep(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 20 <= v <= 50:
            return ("Refused: tricep circumference tracking range is "
                    "20–50cm — check the measurement."), "doors42.refused-range"
        if len(f["tricep"]) >= 50:
            return "Refused: 50 stored already — forget tricep first.", "doors42.refused-cap"
        f["tricep"].append({"cm": v, "t": _stamp()}); f["tricep"] = f["tricep"][-50:]
        return (f"Tricep {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors42.tricep"
    if re.fullmatch(r"tricep(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: tricep needs at most two decimals, 20–50cm."), \
               "doors42.refused-range"
    m = re.fullmatch(r"(?:task )?stride (measured|unhurried|deliberate)", t)
    if m:
        if "never-clear-stride" in f["rules"] and f["stride"] != m.group(1):
            return ("Blocked by your never-clear-stride rule — say "
                    "'confirm clear stride' first."), "doors42.refused-rule"
        f["stride"] = m.group(1)
        _mv = {"measured": "measured-first: one measured block, then review",
               "unhurried": "unhurried-first: one unhurried block, then review",
               "deliberate": "deliberate-first: one deliberate block, then review"}[m.group(1)]
        return f"Task stride: {m.group(1)}. Next move {_mv}.", "doors42.stride"
    if re.match(r"(?:please )?(?:inheritance|inheritances|cosmology|cosmologies|tricep|triceps|stride|strides)\b", t) or \
            re.match(r"(?:my (?:cosmology|stride) is|(?:delete|remove|erase) (?:inheritance|cosmology|tricep|stride))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:inheritance|inheritances|cosmology|cosmologies|tricep|triceps|stride|strides)\b", t) or \
            re.match(r"my (?:inheritance|cosmology|tricep|stride) is\b", t) or \
            re.fullmatch(r"inheritance [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:inheritance|inheritances|cosmology|cosmologies|tricep|triceps|stride|strides)\b", t) or \
            re.search(r"\b(?:inheritance|cosmology|tricep|stride)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:inheritance|inheritances|cosmology|cosmologies|tricep|triceps|stride|strides)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'inheritance "
                "<name> <amount>', 'cosmology expanding|contracting|cyclic', "
                "'tricep 32cm', 'stride measured|unhurried|deliberate'."), \
               "doors42.refused-compound"
    # ---- Doors41 facets: bequest/teleology/bicep/interval ----
    m = re.fullmatch(r"never received bequest", t)
    if m:
        if "never-received-bequest" not in f["rules"]:
            f["rules"].append("never-received-bequest")
        return ("Rule locked: bequest receipts are blocked unless you "
                "say 'confirm received bequest …'."), "doors41.rule"
    def efind(label):
        return next((r for r in f["bequests"] if r["label"] == label), None)
    m = re.fullmatch(r"(confirm )?received bequest ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(2).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors41.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip()
        amt = int(m.group(3).replace(",", ""))
        if amt <= 0 or m.group(2).strip().startswith("-"):
            return "Refused: received amount must be positive.", "doors41.refused-amount"
        if "never-received-bequest" in f["rules"] and not m.group(1):
            return ("Blocked by your never-received-bequest rule — say "
                    "'confirm received bequest …' to override that rule "
                    "only."), "doors41.refused-rule"
        row = efind(label)
        if not row:
            _sh = "[redacted]" if _facet_secret(label) else label
            return (f"No expected bequest '{_sh}' logged — log it "
                    f"first: 'bequest {_sh} {amt}'."), "doors41.refused-unknown"
        if row["received"] + amt > row["amount"]:
            return (f"Refused: that over-receives bequest {label} "
                    f"({row['received']:,} of {row['amount']:,} already in)."), \
                   "doors41.refused-over"
        row["received"] += amt
        row["status"] = "received" if row["received"] == row["amount"] else "partial"
        return (f"Bequest {label}: {row['received']:,} of "
                f"{row['amount']:,} received ({row['status']}). "
                + ("Fully in — counted once." if row["status"] == "received"
                   else "Remainder still expected, not cash yet.")), \
               "doors41.bequest-received"
    m = re.fullmatch(r"bequest ([a-z0-9 -]+?) (\d{1,3}(?:,\d{3})*|\d+)", t)
    if m and (m.group(1).strip().endswith("-") or " - " in t):
        return "Refused: amount must be positive, no minus sign.", "doors41.refused-amount"
    if m:
        label = re.sub(r"\s+", " ", m.group(1).replace("-", " ")).strip()
        amt = int(m.group(2).replace(",", ""))
        if amt <= 0 or amt > 10**12 or m.group(1).strip().startswith("-"):
            return "Refused: bequest amount out of range.", "doors41.refused-amount"
        if (not label or len(label) > 40
                or any(w in _FACET_RESERVED for w in re.split(r"[^a-z]+", label))
                or label.replace(" ", "") in _FACET_RESERVED
                or _facet_secret(label)):
            shown = "[redacted]" if _facet_secret(label) else label
            return (f"Refused: '{shown}' is a reserved/other-kind label — "
                    "a bequest needs its own name, not endowment/annuity/pension/"
                    "dividend/retainer/bursary/honorarium/prize/voucher/"
                    "coupon/award."), "doors41.refused-reserved"
        if efind(label):
            return f"Bequest {label} is already logged.", "doors41.bequest-dupe"
        if len(f["bequests"]) >= 50:
            return "Refused: 50 stored already — forget one first.", "doors41.refused-cap"
        f["bequests"].append({"id": "bequest-" + label.replace(" ", "-"),
            "label": label, "amount": amt, "received": 0,
            "status": "expected", "t": _stamp()})
        return (f"Bequest {label} logged: {amt:,} expected — not cash "
                "until received. Next move: chase it."), "doors41.bequest"
    m = re.fullmatch(r"(?:drop|forget) (received )?bequest ([a-z0-9 -]+)", t)
    if m:
        row = efind(re.sub(r"\s+", " ", m.group(2).replace("-", " ")).strip())
        if not row:
            return "No such bequest stored.", "doors41.forget-miss"
        if m.group(1) and not row["received"]:
            return (f"Bequest {row['label']} exists but nothing received "
                    "yet — 'forget bequest …' removes it."), "doors41.forget-miss"
        f["bequests"].remove(row)
        _pat = re.compile(r"bequest " + re.escape(row["label"]).replace(r"\ ", r"[ -]")
                          + r"(?![a-z0-9-])")
        me["chat"] = [c for c in me.get("chat", [])
                      if not _pat.search(str(c).lower())]
        for th in _ensure_chats(me):
            th["messages"] = [c for c in th.get("messages", [])
                              if not _pat.search(str(c).lower())]
            _ti = re.sub(r"^please ", "", str(th.get("title", "")).lower())
            if _pat.search(_ti) or ("bequest " + row["label"]).startswith(_ti) and len(_ti) >= 40:
                th["title"] = "New chat"
        return "Forgotten: bequest (chat purged too).", "doors41.forget"
    m = re.fullmatch(r"(?:research )?teleology (purposeful|functional|emergent)", t)
    if m:
        if "never-clear-teleology" in f["rules"] and f["teleology"] != m.group(1):
            return ("Blocked by your never-clear-teleology rule — say "
                    "'confirm clear teleology' first."), "doors41.refused-rule"
        f["teleology"] = m.group(1)
        return (f"Research teleology declared: {m.group(1)} — your "
                "declaration, not a verified source; research still "
                "cites live sources or names them unavailable."), \
               "doors41.teleology"
    m = re.fullmatch(r"bicep(?: circumference)? (\d+(?:\.\d{1,2})?)\s*cm", t)
    if m:
        v = float(m.group(1))
        if not 20 <= v <= 50:
            return ("Refused: bicep circumference tracking range is "
                    "20–50cm — check the measurement."), "doors41.refused-range"
        if len(f["bicep"]) >= 50:
            return "Refused: 50 stored already — forget bicep first.", "doors41.refused-cap"
        f["bicep"].append({"cm": v, "t": _stamp()}); f["bicep"] = f["bicep"][-50:]
        return (f"Bicep {v:g}cm logged — tracking only, not a diagnosis."), \
               "doors41.bicep"
    if re.fullmatch(r"bicep(?: circumference)? [\d.]+\s*cm", t):
        return ("Refused: bicep needs at most two decimals, 20–50cm."), \
               "doors41.refused-range"
    m = re.fullmatch(r"(?:task )?interval (focused|spaced|restful)", t)
    if m:
        if "never-clear-interval" in f["rules"] and f["interval"] != m.group(1):
            return ("Blocked by your never-clear-interval rule — say "
                    "'confirm clear interval' first."), "doors41.refused-rule"
        f["interval"] = m.group(1)
        _mv = {"focused": "focused-first: one focused block, then review",
               "spaced": "spaced-first: one spaced block, then review",
               "restful": "restful-first: one restful block, then review"}[m.group(1)]
        return f"Task interval: {m.group(1)}. Next move {_mv}.", "doors41.interval"
    if re.match(r"(?:please )?(?:bequest|bequests|teleology|teleologies|bicep|biceps|interval|intervals)\b", t) or \
            re.match(r"(?:my (?:teleology|interval) is|(?:delete|remove|erase) (?:bequest|teleology|bicep|interval))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:bequest|bequests|teleology|teleologies|bicep|biceps|interval|intervals)\b", t) or \
            re.match(r"my (?:bequest|teleology|bicep|interval) is\b", t) or \
            re.fullmatch(r"bequest [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:bequest|bequests|teleology|teleologies|bicep|biceps|interval|intervals)\b", t) or \
            re.search(r"\b(?:bequest|teleology|bicep|interval)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:bequest|bequests|teleology|teleologies|bicep|biceps|interval|intervals)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'bequest "
                "<name> <amount>', 'teleology purposeful|functional|emergent', "
                "'bicep 32cm', 'interval focused|spaced|restful'."), \
               "doors41.refused-compound"
    if re.match(r"(?:please )?(?:annuity|annuities|hermeneutics|hermeneutic|wrist|wrists|season|seasons)\b", t) or \
            re.match(r"(?:my (?:hermeneutics|hermeneutic|season) is|(?:delete|remove|erase) (?:annuity|hermeneutics|hermeneutic|wrist|season))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:annuity|annuities|hermeneutics|hermeneutic|wrist|wrists|season|seasons)\b", t) or \
            re.match(r"my (?:annuity|hermeneutics|hermeneutic|wrist|season) is\b", t) or \
            re.fullmatch(r"annuity [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:annuity|annuities|hermeneutics|hermeneutic|wrist|wrists|season|seasons)\b", t) or \
            re.search(r"\b(?:annuity|hermeneutics|hermeneutic|wrist|season)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:annuity|annuities|hermeneutics|hermeneutic|wrist|wrists|season|seasons)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'annuity "
                "<name> <amount>', 'hermeneutics literal|contextual|symbolic', "
                "'wrist 17cm', 'season spring|summer|autumn'."), \
               "doors39.refused-compound"
    if re.match(r"(?:please )?(?:bursary|bursaries|lineage|lineages|heel|heels|posture|postures|honorarium|honoraria|honorariums|methodology|methodologies|instep|insteps|tempo|tempos|retainer|retainers|paradigm|paradigms|ankle|ankles|cadence|cadences|dividend|dividends|epistemology|epistemologies|calf|calves|rhythm|rhythms|pension|pensions|ontology|ontologies|thigh|thighs|horizon|horizons)\b", t) or \
            re.match(r"(?:my (?:paradigm|cadence|methodology|tempo|posture|lineage|epistemology|rhythm|ontology|horizon) is|(?:delete|remove|erase) (?:retainer|paradigm|ankle|cadence|honorarium|bursary|methodology|tempo|posture|lineage|heel|instep|dividend|epistemology|calf|rhythm|pension|ontology|thigh|horizon))\b", t) or \
            re.match(r"(?:please )?(?:add|log|track|declare|update|set|wipe|cancel|kindly|remember|note:?|add task) (?:my )?(?:dividend|dividends|epistemology|calf|calves|rhythm|rhythms|pension|pensions|ontology|ontologies|thigh|thighs|horizon|horizons)\b", t) or \
            re.match(r"my (?:dividend|epistemology|calf|rhythm|pension|ontology|thigh|horizon) is\b", t) or \
            re.fullmatch(r"(?:dividend|pension) [a-z0-9 -]+? -\d+", t) or \
            re.match(r"(?:please |kindly )?(?:my|the|a|record|save|create|store|enter|change|switch|move|got|i received|kindly delete|kindly forget|remember that|note that|don.t clear|do not clear) (?:my )?(?:pension|pensions|ontology|ontologies|thigh|thighs|horizon|horizons)\b", t) or \
            re.search(r"\b(?:pension|ontology|thigh|horizon)\b", t) and re.match(r"(?:remember|note)\b", t) or \
            (re.search(r"\b(?:bursary|bursaries|lineage|lineages|heel|heels|posture|postures|honorarium|honoraria|honorariums|methodology|methodologies|instep|insteps|tempo|tempos|retainer|retainers|paradigm|paradigms|ankle|ankles|cadence|cadences|dividend|dividends|epistemology|epistemologies|calf|calves|rhythm|rhythms|pension|pensions|ontology|ontologies|thigh|thighs|horizon|horizons)\b", t) and
             re.search(r"^(confirm|clear|forget|drop|received|never|task|research|delete|remove|erase)\b", t)):
        return ("Refused compound/unknown facet form — try 'bursary "
                "<name> <amount>', 'received bursary <name> <amount>', "
                "'lineage documented|traced|unknown', 'heel 30cm', "
                "'posture seated|standing|walking', 'honorarium <name> "
                "<amount>', 'methodology qualitative|quantitative|mixed', "
                "'instep 25cm', 'tempo steady|brisk|gentle', 'retainer "
                "<name> <amount>', 'paradigm positivist|interpretivist|"
                "pragmatic', 'ankle 22cm', 'cadence daily|weekly|monthly', "
                "'dividend <name> <amount>', 'epistemology "
                "empiricist|rationalist|constructivist', 'calf 35cm', "
                "'rhythm morning|evening|flexible', 'pension <name> "
                "<amount>', 'ontology flat|nested|networked', "
                "'thigh 55cm', 'horizon dawn|midday|dusk'."), \
               "doors34.refused-compound"
    return None

def _parse_reminder(raw, me):
    text = str(raw or "").strip()
    loc, _tz = _local_now(me)
    due = None
    day = None
    m = re.search(r"\b(today|tomorrow)\b", text, re.I)
    if m:
        day = loc.date() + datetime.timedelta(days=1 if m.group(1).lower() == "tomorrow" else 0)
        text = (text[:m.start()] + text[m.end():]).strip(" ,")
    t = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text, re.I) or \
        re.search(r"\b([01]\d|2[0-3]):([0-5]\d)\b", text)
    hh = mm = None
    if t:
        hh = int(t.group(1)); mm = int(t.group(2) or 0)
        ap = (t.group(3) or "").lower() if t.lastindex and t.lastindex >= 3 else ""
        if ap == "pm" and hh < 12: hh += 12
        if ap == "am" and hh == 12: hh = 0
        text = (text[:t.start()] + text[t.end():]).strip(" ,")
    text = re.sub(r"^to\s+", "", re.sub(r"\s+", " ", text)).strip()
    if day is not None or hh is not None:
        d = day or loc.date()
        when = datetime.datetime(d.year, d.month, d.day, hh if hh is not None else 9, mm or 0)
        if day is None and when <= loc.replace(tzinfo=None):
            when += datetime.timedelta(days=1)
        due = when.strftime("%Y-%m-%d %H:%M")
    return text or str(raw or "").strip(), due

def chat(message, session="", owner_key="", idem="", chat_id="", op_id=""):
    idem = idem or op_id
    msg = clean_request(message); low = msg.lower().strip()
    scope, is_owner = scope_of(session, owner_key)
    idem = re.sub(r"[^A-Za-z0-9_-]", "", str(idem or ""))[:64]
    flight = (scope, str(chat_id or ""), idem or hashlib.sha256(
        msg.lower().encode()).hexdigest()[:16])
    with _inflight_lock:
        if flight in _inflight:
            return {"reply": "Still working on that exact job — one "
                    "moment, no need to send it twice.",
                    "tool": "devon.busy", "state": None, "busy": True}
        _inflight.add(flight)
    try:
        return _chat_locked(msg, low, scope, is_owner, idem, owner_key, chat_id)
    finally:
        with _inflight_lock: _inflight.discard(flight)
def _chat_locked(msg, low, scope, is_owner, idem="", owner_key="", chat_id=""):
    """Snapshot-compute-save: _home_lock is held only to snapshot this
    scope and, later, to merge+save. The compute below (brain, weather,
    GitHub, messy jobs) runs unlocked, so one slow job never stalls
    other users; concurrent writes to the same home are preserved by
    _merge3 at save time."""
    job = None
    with _home_lock:
        home = load_home(); scopes = home.setdefault("scopes",{})
        if len(scopes) > 300 and scope not in scopes:
            for k in [k for k in scopes if k.startswith("guest:")][:50]: del scopes[k]
        me0 = scopes.setdefault(scope, _blank())
        for k, v in _blank().items(): me0.setdefault(k, v)
        if not me0.get("born"): me0["born"] = _stamp()
        thread0 = _active_chat(me0, str(chat_id or ""))
        me0["chat"] = list(thread0.get("messages") or [])[-100:]
        username = _username_of(home, scope)
        if idem and isinstance(me0.get("idem"), dict) and idem in me0["idem"]:
            prev = me0["idem"][idem]
            state = _state_of(me0, scope, is_owner, username)
            disp,opts=extract_suggestions(clean_reply(prev["reply"]))
            return {"reply": disp, "suggestions": opts,
                    "thinking": prev.get("thinking", ""),
                    "tool": prev["tool"] + "+idempotent-replay",
                    "state": state, "job": prev.get("job"),
                    "chat_id": thread0["id"]}
        if idem and idem in (me0.get("op_tombstones") or []):
            return {"reply": "That operation was purged by demo reset "
                    "— it will not resurrect. Send it fresh if you "
                    "still want it.", "suggestions": [],
                    "thinking": "", "tool": "demo.reset.tombstone",
                    "state": _state_of(me0, scope, is_owner, username),
                    "job": None, "chat_id": thread0["id"]}
        base = copy.deepcopy(me0)
        me = copy.deepcopy(me0)
    thread = _active_chat(me, str(chat_id or ""))
    me["chat"] = list(thread.get("messages") or [])[-100:]
    reply, tool = None, "brain"
    def facts_text(): return _memory_text(me)
    if _secret_shaped(msg):
        reply, tool = ("That looks secret-shaped, so I won't store or echo it. "
                       "Keep credentials in the connector/env, never in chat memory."), "memory.refused-secret"
        m = None
    elif re.fullmatch(r"judge run[.!]?", low):
        jr = _judge_run(me, is_owner,
                        "user" if username else "guest")
        nxt = jr["next_step"]
        reply = (f"Judge run {jr['progress']} — beats earned from "
                 "real state only. Seed honesty: nothing seeded but "
                 "2500 seeded play credits (not money, not earned). "
                 + (f"Next: {nxt['label']} — say '{nxt['prompt']}'."
                    if nxt else "All five beats earned."))
        tool = "judge.run"; m = None
    elif re.fullmatch(r"reset my demo( confirm)?[.!]?", low):
        m = None
        if is_owner:
            reply, tool = ("Demo reset is guest-only — the owner home "
                           "is never purged by it."), "demo.reset.refused-owner"
        elif not scope.startswith("guest:"):
            reply, tool = ("Demo reset is guest-only — account homes "
                           "use account deletion in Settings."), "demo.reset.refused-guest-only"
        elif _never_delete_rule(me):
            reply, tool = ("Blocked by your rule: never delete. "
                           "Remove that rule first if you mean it."), "rules.blocked"
        elif low.startswith("reset my demo confirm"):
            if not me.get("demo_reset_pending"):
                me["demo_reset_pending"] = _stamp()
                reply, tool = ("Confirm first: this purges only this "
                               "guest demo home. Say 'reset my demo "
                               "confirm' again to do it."), "demo.reset.confirm-required"
            else:
                keep_thread = thread
                purged = _demo_purge(me)
                me.clear(); me.update(purged)
                me["_demo_reset_force"] = True
                thread = _active_chat(me, "")
                reply, tool = ("Demo reset done — this guest home is "
                               "fresh: nothing seeded but 2500 seeded "
                               "play credits. Daily-claim date kept, "
                               "so reset cannot farm it."), "demo.reset"
        else:
            me["demo_reset_pending"] = _stamp()
            reply, tool = ("This purges only this guest demo home "
                           "(memory, tasks, jobs, chats; wallet back "
                           "to the 2500 seed). Say 'reset my demo "
                           "confirm' to do it."), "demo.reset.confirm-required"
    elif re.fullmatch(r"show proof[.!]?", low):
        jobs = [j for j in me.get("jobs") or [] if isinstance(j, dict)]
        proofs = [j for j in jobs if j.get("receipt")]
        reply = ("✅ Proof — finished jobs with verifiable receipts:\n"
            + "\n".join(
            f"• {str(j.get('job') or 'job')[:80]} — receipt "
            f"{j['receipt']} · artifact {j.get('artifact_id','-')}"
            for j in proofs[-5:])
            + "\nOpen Artifacts to read the saved plan, or tap "
              "Verify receipt on the result card to recompute it."
            if proofs else
            "No receipt yet — tap Finish it on the landing job, "
            "then proof is saved here with its artifact.")
        tool = "proof.show"; m = None
    elif (media_out := _media_command(me, msg, low)) is not None:
        reply, tool = media_out; m = None
    elif (game_out := _game_command(me, msg, low)) is not None:
        reply, tool = game_out; m = None
    elif (m := re.match(r"what(?:'s| is) my (.+?)\??$", low)) and _fact_list(me):
        qwords=[w for w in re.findall(r"[a-z0-9]+",m.group(1)) if len(w)>2]
        hits=[r["text"] for r in map(_fact_row,_fact_list(me))
              if qwords and all(w in r["text"].lower() for w in qwords)]
        if hits:
            reply,tool=("From your memory: "+" ; ".join(hits[-3:])),"memory.recall"
        else:
            reply,tool=(f"I don't have your {m.group(1)} stored yet — teach me: 'remember my {m.group(1)} is …'"),"memory.recall"
        m=None
    elif (facet := _facet_chat(me, msg, low)) is not None:
        reply, tool = facet; m = None
    elif (m := re.match(r"never\s+(.+?)[.!]?$", low)):
        rule = m.group(1).strip(); m = None
        rules = me.setdefault("facets", {}).setdefault("rules", [])
        if rule not in [str(r.get("text", "")) for r in rules
                        if isinstance(r, dict)]:
            rules.append({"text": rule, "t": _stamp()})
        ev = me.setdefault("judge_events", [])
        if "correct" not in ev: ev.append("correct")
        reply, tool = f"Rule held: never {rule}.", "rules.write"
    elif re.match(r"(no|actually|correction)\b", low) and \
            re.search(r"\bis\b|never\s+", low):
        m = None
        never = re.search(r"never\s+(.+?)[.!]?$", low)
        if never:
            rules = me.setdefault("facets", {}).setdefault("rules", [])
            if never.group(1).strip() not in [
                    str(r.get("text", "")) for r in rules
                    if isinstance(r, dict)]:
                rules.append({"text": never.group(1).strip(),
                              "t": _stamp()})
        fact = re.sub(r"^(no|actually|correction)[\s,—-]+", "", msg,
                      flags=re.I).strip()
        me["facts"] = (_fact_list(me) + [{"text": fact, "t": _stamp(),
                        "source": "correction"}])[-100:]
        me.setdefault("fact_history", []).append(
            {"field": "correction", "was": "prior", "now": fact,
             "t": _stamp()})
        ev = me.setdefault("judge_events", [])
        if "correct" not in ev: ev.append("correct")
        reply, tool = (f"Corrected — superseded: {fact}"), "memory.correct"
    elif re.match(r"(my )?jobs\b|job history", low):
        jobs=me.get("jobs",[])
        reply=("\n\n".join(
            f"• {j['t']} [{j.get('door','job')}] {j['job']}"
            + ("\n  next: " + "; ".join(
                a.get("title","") for a in
                (j.get("plan_json") or {}).get("next_actions",[]))
               if (j.get("plan_json") or {}).get("next_actions") else "")
            for j in jobs[-5:]) or "No jobs yet — pick a door or give me a messy one.")
        tool="devon.jobs"
    elif (m := re.match(r"(?:browse|open|visit)\s+(https?://\S+|\S+\.\S+)", low)):
        url = m.group(1)
        if not url.startswith("http"): url = "https://" + url
        try:
            final, raw, jar, _status = _browser_fetch(
                url, (me.get("browser") or {}).get("cookies"))
            page = _parse_page(final, raw)
            prof = _browser_profile(me); prof["cookies"] = jar
            prof["history"] = (prof["history"] + [
                {"url": final, "title": page["title"], "t": _stamp()}])[-50:]
            prof["last"] = {k: page[k] for k in
                            ("url", "title", "headings", "text", "links", "forms")}
            _save_artifact(me, "Browser: " + page["title"],
                           final + "\n\n" + page["text"][:4000],
                           kind="browser", summary=page["text"][:200])
            links = "\n".join("• " + l["text"] for l in page["links"][:6])
            reply = (f"🌐 {page['title']} ({final})\n\n"
                     + page["text"][:1200]
                     + (f"\n\nLinks I can follow:\n{links}" if links else "")
                     + "\n\nOpen the Devon browser page to tap links, "
                       "submit forms, or watch it for changes.")
            tool = "browser.open"
        except ValueError as e:
            reply, tool = f"My browser refused: {e}", "browser.refused"
    elif (m := re.match(r"watch\s+(https?://\S+|\S+\.\S+)", low)):
        url = m.group(1)
        if not url.startswith("http"): url = "https://" + url
        try:
            _browser_guard(url)
            me.setdefault("watches", []).append(
                {"id": secrets.token_urlsafe(9), "url": url[:500],
                 "label": url[:80], "interval_min": 60, "hash": "",
                 "last_check": "", "last_check_ts": 0})
            me["watches"] = me["watches"][-20:]
            reply = (f"👀 Watching {url} — I'll check in the background "
                     "and push this phone if it changes (notifications "
                     "on in Settings → Phone permissions).")
            tool = "browser.watch"
        except ValueError as e:
            reply, tool = f"Can't watch that: {e}", "browser.refused"
    elif re.match(r"(general\s+)?task[:\s]", low) and not re.match(
            r"(add task|note|remind me|remember)\b", low):
        reply,tool,job=general_job(me,re.sub(r"(?i)^(general\s+)?task[:\s]*","",msg),is_owner)
    elif not re.match(r"(add task|todo|note|save note|remind me|"
            r"remember|journal)[:\s]", low) and (
            re.search(r"^(finish|do|handle|sort|plan|run|take|work on|help me|i need|goal[:\s]|job[:\s])\b",low) and len(msg)>25 or
            re.search(r"messy|finish this|do my day|get .* done|plan my|sort .* out|research desk|money desk|life ops|repo rescue|create studio|create:|memory vault|health & study|health:|research .{8,}|budget|save up",low)):
        reply,tool,job=messy_job(me,msg,is_owner)
    elif (ident := _learn_identity(me, msg)) is not None:
        field, old, new = ident; m = None
        if field == "timezone-invalid":
            reply, tool = (f"'{new}' isn't a timezone I know — try e.g. "
                           "'my timezone is Africa/Lagos'."), "identity.refused"
        elif old and old != new:
            reply, tool = (f"Updated: your {field} is now {new} "
                           f"(was {old} — kept in history, no longer current)."), "identity.supersede"
        else:
            reply, tool = f"Locked in: your {field} is {new}.", "identity.learn"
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
            f"• {k}: {v}" for k, v in sorted(ident_now.items()))
            or "• nothing learned yet — tell me your name, city, timezone"))
        if hist:
            reply += "\nChanged:\n" + "\n".join(
                f"• {x['field']}: {x['was']} → {x['now']} ({x['t']})" for x in hist[-5:])
        tool = "identity.recall"; m = None
    elif (m := re.match(r"(?:please\s+)?remember(?:\s+that)?\s+(.+)", low)) or \
            re.match(r"i (?:like|love|hate|work on|am building)\s+.+", low):
        fact = (re.match(r"(?i)(?:please\s+)?remember(?:\s+that)?\s+(.+)", msg).group(1)
                if m else msg).strip().rstrip(".")
        known = next((r for r in map(_fact_row, _fact_list(me))
                      if r["text"].lower() == fact.lower()), None)
        if known:
            reply = (f"I already remember that" +
                     (f" (since {known['since']})" if known["since"] else "") +
                     f": {known['text']}")
        else:
            me["facts"] = (_fact_list(me) + [{"text": fact, "t": _stamp(),
                            "source": "taught"}])[-100:]
            reply = f"Locked in. I now remember: {fact}"
        tool = "memory.write"
    elif re.search(r"what do you (remember|know) about me|show (?:me )?"
                   r"(?:your )?memory|recall|my facts", low):
        reply, tool = ("Here's what I know about you:\n"+facts_text()+
                       "\nAsk 'why do you know …?' or 'forget …'."), "memory.recall"
    elif (m := re.match(r"(?:please\s+)?forget\s+(.+?)[.!?]*$", low)):
        target = re.sub(r"\s+please[.!]?$", "", m.group(1).strip().rstrip(".!?"))
        m = None; removed = []
        def _purge_chat(needle):
            if not needle: return
            keep = lambda c: needle.lower() not in \
                (str(c.get("you",""))+" "+str(c.get("devon",""))).lower()
            me["chat"] = [c for c in me.get("chat", []) if keep(c)]
            for th in _ensure_chats(me):
                th["messages"] = [c for c in th.get("messages", []) if keep(c)]
        if target in ("everything about me", "everything", "all memory",
                      "all about me", "everything about myself",
                      "all my memory", "everything i told you", "all"):
            _ff = _facets(me)
            removed = ([r["field"] for r in _memory_surface(me)["identity"]] +
                       [_fact_text(f) for f in _fact_list(me)] +
                       [r["label"] for r in _ff["bursaries"]] +
                       [r["label"] for r in _ff["honoraria"]] +
                       ([_ff["lineage"]] if _ff["lineage"] else []) +
                       ([_ff["posture"]] if _ff["posture"] else []) +
                       ([_ff["methodology"]] if _ff["methodology"] else []) +
                       ([_ff["tempo"]] if _ff["tempo"] else []) +
                       [r["label"] for r in _ff["retainers"]] +
                       ([_ff["paradigm"]] if _ff["paradigm"] else []) +
                       ([_ff["cadence"]] if _ff["cadence"] else []) +
                       (["ankle"] if _ff["ankle"] else []) +
                       (["heel"] if _ff["heel"] else []) +
                       (["instep"] if _ff["instep"] else []) +
                       [r["label"] for r in _ff["dividends"]] +
                       ([_ff["epistemology"]] if _ff["epistemology"] else []) +
                       ([_ff["rhythm"]] if _ff["rhythm"] else []) +
                       (["calf"] if _ff["calf"] else []) +
                       [r["label"] for r in _ff["pensions"]] +
                       ([_ff["ontology"]] if _ff["ontology"] else []) +
                       ([_ff["horizon"]] if _ff["horizon"] else []) +
                       (["thigh"] if _ff["thigh"] else []) +
                       [r["label"] for r in _ff["annuities"]] +
                       ([_ff["hermeneutics"]] if _ff["hermeneutics"] else []) +
                       ([_ff["season"]] if _ff["season"] else []) +
                       (["wrist"] if _ff["wrist"] else []) +
                       [r["label"] for r in _ff["endowments"]] +
                       ([_ff["axiology"]] if _ff["axiology"] else []) +
                       ([_ff["chapter"]] if _ff["chapter"] else []) +
                       (["forearm"] if _ff["forearm"] else []) +
                       [r["label"] for r in _ff["bequests"]] +
                       ([_ff["teleology"]] if _ff["teleology"] else []) +
                       ([_ff["interval"]] if _ff["interval"] else []) +
                       (["bicep"] if _ff["bicep"] else []) +
                       [r["label"] for r in _ff["inheritances"]] +
                       ([_ff["cosmology"]] if _ff["cosmology"] else []) +
                       ([_ff["stride"]] if _ff["stride"] else []) +
                       (["tricep"] if _ff["tricep"] else []) +
                       [r["label"] for r in _ff["gratuities"]] +
                       ([_ff["linguistics"]] if _ff["linguistics"] else []) +
                       ([_ff["momentum"]] if _ff["momentum"] else []) +
                       (["neck"] if _ff["neck"] else []) +
                       [r["label"] for r in _ff["subsidies"]] +
                       ([_ff["semiotics"]] if _ff["semiotics"] else []) +
                       ([_ff["pace"]] if _ff["pace"] else []) +
                       (["shoulder"] if _ff["shoulder"] else []) +
                       [r["label"] for r in _ff["allowances"]] +
                       ([_ff["rhetoric"]] if _ff["rhetoric"] else []) +
                       ([_ff["velocity"]] if _ff["velocity"] else []) +
                       (["elbow"] if _ff["elbow"] else []) +
                       [r["label"] for r in _ff["commissions"]] +
                       ([_ff["heuristics"]] if _ff["heuristics"] else []) +
                       ([_ff["trajectory"]] if _ff["trajectory"] else []) +
                       (["waist"] if _ff["waist"] else []) +
                       [r["label"] for r in _ff["wages"]] +
                       ([_ff["sampling"]] if _ff["sampling"] else []) +
                       ([_ff["orientation"]] if _ff["orientation"] else []) +
                       (["hip"] if _ff["hip"] else []) +
                       [r["label"] for r in _ff["severances"]] +
                       ([_ff["citation"]] if _ff["citation"] else []) +
                       ([_ff["stance"]] if _ff["stance"] else []) +
                       (["chest"] if _ff["chest"] else []) +
                       [r["label"] for r in _ff["refunds"]] +
                       ([_ff["taxonomy"]] if _ff["taxonomy"] else []) +
                       ([_ff["compass"]] if _ff["compass"] else []) +
                       (["ribcage"] if _ff["ribcage"] else []) +
                       [r["label"] for r in _ff["cashbacks"]] +
                       ([_ff["ethnography"]] if _ff["ethnography"] else []) +
                       ([_ff["waypoint"]] if _ff["waypoint"] else []) +
                       (["pelvis"] if _ff["pelvis"] else []))
            me["facts"], me["identity"] = [], {}
            me["identity_since"], me["fact_history"] = {}, []
            me["chat"] = []
            fresh = _new_chat(); me["chats"] = [fresh]
            me["active_chat"] = fresh["id"]; thread = fresh
            me["facets"] = {"bursaries":[],"lineage":None,"heel":[],
                            "posture":None,"honoraria":[],
                            "methodology":None,"instep":[],"tempo":None,
                            "retainers":[],"paradigm":None,"ankle":[],
                            "cadence":None,"dividends":[],
                            "epistemology":None,"calf":[],"rhythm":None,
                            "pensions":[],"ontology":None,"thigh":[],
                            "horizon":None,"annuities":[],"hermeneutics":None,
                            "wrist":[],"season":None,"endowments":[],
                            "axiology":None,"forearm":[],"chapter":None,
                            "bequests":[],"teleology":None,"bicep":[],
                            "interval":None,"inheritances":[],
                            "cosmology":None,"tricep":[],"stride":None,
                            "gratuities":[],"linguistics":None,
                            "neck":[],"momentum":None,
                            "subsidies":[],"semiotics":None,
                            "shoulder":[],"pace":None,
                            "allowances":[],"rhetoric":None,
                            "elbow":[],"velocity":None,
                            "commissions":[],"heuristics":None,
                            "waist":[],"trajectory":None,
                            "wages":[],"sampling":None,
                            "hip":[],"orientation":None,
                            "severances":[],"citation":None,
                            "chest":[],"stance":None,
                            "refunds":[],"taxonomy":None,
                            "ribcage":[],"compass":None,
                            "cashbacks":[],"ethnography":None,
                            "pelvis":[],"waypoint":None,"rules":[]}
            for k in ("notes", "journal", "tasks", "reminders",
                      "jobs", "artifacts"):
                me[k] = []  # wallet/born/scope retained, named in reply
            me["idem"] = {}
        elif (fm := re.fullmatch(r"my (name|city|timezone|language|"
                                 r"pronouns|currency)", target)):
            field = fm.group(1)
            if field in (me.get("identity") or {}):
                removed.append(field); _purge_chat(str(me["identity"][field]))
                for x in me.get("fact_history", []):
                    if isinstance(x, dict) and x.get("field") == field:
                        _purge_chat(str(x.get("was","")))
                        _purge_chat(str(x.get("now","")))
                del me["identity"][field]
                (me.get("identity_since") or {}).pop(field, None)
                me["fact_history"] = [x for x in me.get("fact_history", [])
                                      if x.get("field") != field]
        else:
            keep = []
            for f in _fact_list(me):
                if target in _fact_text(f).lower():
                    removed.append(_fact_text(f)); _purge_chat(_fact_text(f))
                else: keep.append(f)
            me["facts"] = keep
            for x in me.get("fact_history", []):
                if isinstance(x, dict) and (target in
                        str(x.get("was","")).lower() or target in
                        str(x.get("now","")).lower()):
                    _purge_chat(str(x.get("was","")))
                    _purge_chat(str(x.get("now","")))
            hist = [x for x in me.get("fact_history", [])
                    if not isinstance(x, dict) or
                    (target not in str(x.get("was","")).lower()
                     and target not in str(x.get("now","")).lower())]
            if len(hist) < len(me.get("fact_history", [])):
                removed.append("history"); me["fact_history"] = hist
            for k in ("notes", "journal", "tasks", "reminders"):
                rows = me.get(k) if isinstance(me.get(k), list) else []
                keep_rows = [r for r in rows if target not in
                             str(r.get("text","") if isinstance(r, dict)
                                 else r).lower()]
                if len(keep_rows) < len(rows):
                    removed.append(k); me[k] = keep_rows
        reply = (f"Forgotten ({len(removed)} item(s) removed, history "
                 "and chat purged too; wallet and home kept)."
                 if removed else "I don't have that stored.")
        tool = "memory.forget"
    elif (m := re.match(r"(?:note|save note)[:\s]+(.+)", msg, re.I)):
        me["notes"]=(me["notes"]+[{"t":_stamp(),"text":m.group(1)}])[-100:]
        reply,tool = f"Noted: {m.group(1)}", "notes.write"
    elif re.match(r"(my )?notes\b", low):
        reply = "\n".join(f"• {n['text']} ({n['t']})" for n in me["notes"]) or "No notes yet."
        tool="notes.read"
    elif (m := re.match(r"(?:add task|task|todo)[:\s]+(.+)", msg, re.I)):
        me["tasks"]=(me["tasks"]+[{"text":m.group(1),"done":False,"t":_stamp()}])[-100:]
        reply,tool = f"Task added: {m.group(1)}", "tasks.write"
    elif (m := re.match(r"(?:done|complete|finish)\s+(\d+)", low)):
        i=int(m.group(1))-1
        if 0<=i<len(me["tasks"]):
            me["tasks"][i]["done"]=True
            reply=f"Done: {me['tasks'][i]['text']} ✔"
        else: reply="No task with that number."
        tool="tasks.done"
    elif re.match(r"(my )?tasks\b|what.*to do", low):
        reply = "\n".join(f"{i+1}. {'✔' if t['done'] else '○'} {t['text']}"
                          for i,t in enumerate(me["tasks"])) or "No tasks. Add one: 'add task: …'"
        tool="tasks.read"
    elif (m := re.match(r"every\s+(day|weekday|week)s?\s+at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s+(?:remind me(?:\s+to)?\s+)?(.+)", msg, re.I)):
        hh = int(m.group(2)); ap = (m.group(4) or "").lower()
        if ap == "pm" and hh < 12: hh += 12
        if ap == "am" and hh == 12: hh = 0
        cadence = {"day": "daily", "weekday": "weekdays", "week": "weekly"}[m.group(1).lower()]
        at = f"{hh:02d}:{int(m.group(3) or 0):02d}"; text = m.group(5).strip()
        loc, _tz = _local_now(me)
        me.setdefault("schedules", []).append({"id": secrets.token_hex(6), "text": text,
            "cadence": cadence, "at": at, "active": True, "fires": 0, "t": _stamp(),
            "next_due": _next_due(cadence, at, loc)})
        me["schedules"] = me["schedules"][-50:]; _activity(me, "schedule", f"{cadence} {at}: {text}")
        reply, tool = f"Recurring schedule set — {cadence} at {at}: {text}. Next: {me['schedules'][-1]['next_due']}.", "schedules.write"
    elif re.match(r"(my )?schedules\b", low):
        reply = "\n".join(f"• {r['cadence']} {r['at']} — {r['text']} (next {r.get('next_due','')}{'' if r.get('active') else ', paused'})" for r in me.get("schedules") or []) or "No recurring schedules. Try: 'every weekday at 7am remind me to stretch'."
        tool = "schedules.read"
    elif (m := re.match(r"(?:add goal|goal)[:\s]+(.+?)(?:\s+target\s+(\d+(?:\.\d+)?)\s*(\w*))?$", msg, re.I)) and "goal" in low[:9]:
        tgt = float(m.group(2) or 1)
        me.setdefault("goals", []).append({"id": secrets.token_hex(6), "text": m.group(1).strip(),
            "target": tgt, "unit": m.group(3) or "", "progress": 0, "streak": 0,
            "last_checkin": "", "checkins": [], "done": False, "t": _stamp()})
        _activity(me, "goal", f"new goal: {m.group(1).strip()}")
        reply, tool = f"Goal set: {m.group(1).strip()} (target {tgt:g} {m.group(3) or ''}). Say 'my goals' anytime.", "goals.write"
    elif re.match(r"(my )?goals\b", low):
        reply = "\n".join(f"• {g['text']} — {g.get('progress',0):g}/{g.get('target',0):g} {g.get('unit','')} ({_goal_row(g)['pct']}%, streak {g.get('streak',0)})" for g in me.get("goals") or []) or "No goals yet. Try: 'add goal: read 12 books target 12'."
        tool = "goals.read"
    elif (m := re.match(r"(?:add event|event)[:\s]+(.+)", msg, re.I)):
        text, due = _parse_reminder(m.group(1), me)
        if not due:
            reply, tool = "Give the event a time too — e.g. 'add event: Team call tomorrow 3pm'.", "calendar.write"
        else:
            me.setdefault("events", []).append({"id": secrets.token_hex(6), "text": text,
                "start": due, "end": "", "place": "", "t": _stamp()})
            me["events"].sort(key=lambda r: r["start"]); _activity(me, "event", f"{due}: {text}")
            reply, tool = f"Event added: {text} — {due}.", "calendar.write"
    elif re.match(r"(my )?(events|calendar)\b", low):
        reply = "\n".join(f"• {e['start']} — {e['text']}" for e in me.get("events") or []) or "Calendar is empty. Try: 'add event: Team call tomorrow 3pm'."
        tool = "calendar.read"
    elif (m := re.match(r"remind me(?:\s+to)?\s+(.+)", msg, re.I)):
        text, due = _parse_reminder(m.group(1), me)
        row = {"text": text, "t": _stamp()}
        if due: row["due"] = due
        me["reminders"]=(me["reminders"]+[row])[-100:]
        reply,tool = (f"Reminder set for {due}: {text}" if due else
                      f"I'll hold that for you (no time parsed — say 'tomorrow 9am' for a timed reminder): {text}"), "reminders.write"
    elif re.match(r"(my )?reminders\b", low):
        reply = "\n".join("• "+r["text"]+(f" (due {r['due']})" if r.get("due") else "") for r in me["reminders"]) or "No reminders held."
        tool="reminders.read"
    elif (m := re.match(r"journal[:\s]+(.+)", msg, re.I)):
        me["journal"]=(me["journal"]+[{"t":_stamp(),"text":m.group(1)}])[-200:]
        reply,tool = "Journaled. Future-you will thank present-you.", "journal.write"
    elif re.match(r"(my )?journal\b", low):
        reply = "\n".join(f"• {j['t']} — {j['text']}" for j in me["journal"][-10:]) or "Journal is empty."
        tool="journal.read"
    elif re.match(r"(what.*)?(time|date|day is it)", low):
        loc, tzn = _local_now(me)
        reply,tool = f"{loc.strftime('%A %d %B %Y, %H:%M')} {tzn}.", "time"
    elif (m := re.search(r"weather(?:\s+in)?\s*(.*)", low)):
        place = re.sub(r"\b(where i live|today|tomorrow|now|please)\b", "",
                       m.group(1)).strip(" ?")
        place = place or str((me.get("identity") or {}).get("city") or "")
        try: reply=(tool_weather(place) if place else
                    "Which city? Teach me once: 'i live in …' and weather just works.")
        except Exception: reply="Weather feed unreachable right now — I won't invent a forecast."
        tool="weather"
    elif re.search(r"\bnews\b|headlines", low):
        try: reply=tool_news()
        except Exception: reply="News feed unreachable right now."
        tool="news"
    elif _BIRTH_RE.search(msg) and not (is_owner or username):
        reply = ("Tool-birth ships real code to GitHub, so it needs an "
                 "account — create one above (20 seconds) and ask again. "
                 "Everything else works as guest.")
        tool = "devon.birth-gated"
    elif re.search(r"pull requests|\bprs?\b", low):
        try: reply=tool_github("prs", is_owner)
        except Exception: reply="GitHub connector unreachable right now."
        tool="github.prs"
    elif re.search(r"\bissues?\b|bugs?\b", low):
        try: reply=tool_github("issues", is_owner)
        except Exception: reply="GitHub connector unreachable right now."
        tool="github.issues"
    elif re.search(r"\brepos?\b|github|projects", low):
        try: reply=tool_github("repos", is_owner)
        except Exception: reply="GitHub connector unreachable right now."
        tool="github.repos"
    elif (m := re.match(r"(?:calc|calculate)\s+(.+)", low)):
        try: reply=tool_calc(m.group(1))
        except Exception: reply="I can do + - * / ** % — try: calc 0.15*240000"
        tool="calc"
    elif _BIRTH_RE.search(msg):
        try:
            b=run(msg, "owner" if is_owner else "public", owner_key)
            born=b["results"].get("devon.birth",{}); ship=b["results"].get("github.ship",{})
            reply=(f"Born: {born.get('slug','organ')} — test {born.get('test_result')} "
                   f"on this Sprite, registered. Shipped: {ship.get('pr_url','(no PR)')}")
        except Exception as e: reply=f"Birth failed honestly: {type(e).__name__}"
        tool="devon.birth"
    elif re.search(r"brief|my day|morning|status", low):
        loc, tzn = _local_now(me)
        open_tasks=[t["text"] for t in me["tasks"] if not t["done"]]
        nm = (me.get("identity") or {}).get("name")
        reply=(f"Your brief{', '+nm if nm else ''} — {loc.strftime('%A %H:%M')} {tzn}.\n"
               f"• Wallet 🪙 {me['wallet']['balance']:,} coins\n"
               f"• Open tasks: {', '.join(open_tasks) if open_tasks else 'none'}\n"
               f"• Reminders held: {len(me['reminders'])}\n"
               f"• I remember {len(me['facts'])} fact(s) about you.\n"
               "Ask 'weather in …', 'news', or 'my repos' to go deeper.")
        _save_artifact(me, "Morning brief", reply, kind="briefing",
                       summary=reply[:200])
        ev = me.setdefault("judge_events", [])
        for e in ("morning",):  # proof needs a receipted job
            if e not in ev: ev.append(e)
        tool="briefing"
    elif re.match(r"(hi|hello|hey|yo)\b", low):
        name = (me.get("identity") or {}).get("name", "")
        reply=(f"Hey{' '+name if name else ''}. I'm Devon, living on this "
               f"Sprite since {me['born']}. I remember {len(me['facts'])} fact(s) about "
               "you. Say 'brief me' or 'help'."
               + ("" if name else " I don't know you yet — what's your name? "
                  "('my name is …', 'i live in …', 'my timezone is …')"))
        tool="greet"
    elif re.search(r"who are you|what are you|model|brain", low):
        reply=("I'm Devon, a personal agent living on a Fly Sprite. My memory, tasks, "
               "journal and wallet persist on this Sprite's disk. Tools: GitHub via the "
               "Sprites connector (credential never touches this box), weather, news, "
               "calc, games, and I can birth missing tools. Honest bit: "
               + (f"my brain is {BRAIN_MODEL} on Groq via the Sprites secure "
                  "connector — the key never touches this box." if brain_live() else
                  "the Groq brain connector isn't connected yet, so for now my "
                  "brain is deterministic routing + real tools — I won't fake "
                  "being an LLM."))
        tool="identity"
    elif re.match(r"help\b|what can you do", low):
        reply,tool = HELP, "help"
    else:
        try:
            reply, tool = clean_reply(groq_chat(me, msg)), "groq.brain"
        except Exception:
            reply = None
        if reply is None:
            words={w for w in re.findall(r"[a-z]{4,}", low)}
            hits=[_fact_text(f) for f in _fact_list(me)
                  if words & set(re.findall(r"[a-z]{4,}", _fact_text(f).lower()))]
            reply=(("From my memory of you:\n"+"\n".join("• "+x for x in hits)) if hits else
                   "I don't have a tool or memory for that yet — and the Groq brain "
                   "connector isn't connected yet to improvise with. Teach me "
                   "('remember that …'), give me a task, or say 'help' for "
                   "everything I can actually do.")
            tool="fallback"
    reply = clean_reply(reply)
    thinking = (job or {}).get("thinking", "") if job else ""
    if not thinking and tool not in ("fallback",):
        thinking = "Route: " + str(tool) + " — real tool result above, saved to your chat."
    shown = ("[secret-shaped message refused, not stored]"
             if _secret_shaped(msg) or _facet_secret(msg) else
             "[forget request — purged from memory]"
             if tool in ("memory.forget", "doors34.forget", "doors35.forget", "doors36.forget", "doors37.forget", "doors38.forget", "doors39.forget", "doors40.forget", "doors41.forget", "doors42.forget", "doors43.forget", "doors44.forget", "doors45.forget", "doors46.forget", "doors47.forget", "doors48.forget", "doors49.forget", "doors50.forget") and "Forgotten" in reply else msg)
    turn = {"t":_stamp(),"you":shown,"devon":re.sub(r"data:(?:image|audio|video)/[^\s)]+","[media saved to gallery]",reply),"tool":tool}
    if thinking: turn["thinking"] = thinking
    thread["messages"] = (list(thread.get("messages") or []) + [turn])[-100:]
    thread["updated"] = turn["t"]
    if thread.get("title") in ("", "New chat") and shown and not shown.startswith("["):
        thread["title"] = shown[:48]
    me["chat"] = list(thread["messages"])
    if idem:
        ops = me.setdefault("op_ids", [])
        if idem not in ops: ops.append(idem)
        me["op_ids"] = ops[-100:]
        rec = me.setdefault("idem", {})
        rec[idem] = {"reply": reply, "tool": tool, "job": job,
                     "thinking": thinking, "t": _stamp()}
        while len(rec) > 20: rec.pop(next(iter(rec)))
    disp,opts=extract_suggestions(reply)
    if job and not opts:
        opts=[a["title"] for a in
              (job.get("plan_json") or {}).get("next_actions",[])][:3]
    with _home_lock:
        home = load_home(); scopes = home.setdefault("scopes", {})
        cur = scopes.get(scope)
        if idem and isinstance((cur or {}).get("idem"), dict) \
                and idem in cur["idem"] and idem not in (base.get("idem") or {}):
            prev = cur["idem"][idem]  # twin finished while we computed
            disp,opts=extract_suggestions(clean_reply(prev["reply"]))
            return {"reply": disp, "suggestions": opts,
                    "thinking": prev.get("thinking", ""),
                    "tool": prev["tool"] + "+idempotent-replay",
                    "state": _state_of(cur, scope, is_owner,
                                       _username_of(home, scope)),
                    "job": prev.get("job"), "chat_id": thread["id"]}
        force = me.pop("_demo_reset_force", False)
        merged = me if (cur is None or force) else _merge3(base, me, cur)
        for k, cap in (("chat",100),("facts",100),("notes",100),
                       ("tasks",100),("reminders",100),("journal",200),
                       ("jobs",20),("chats",50)):
            if isinstance(merged.get(k), list):
                merged[k] = merged[k][-cap:]
        for th in merged.get("chats") or []:
            if isinstance(th, dict) and isinstance(th.get("messages"), list):
                th["messages"] = th["messages"][-100:]
        scopes[scope] = merged
        save_home(home)
        state = _state_of(merged, scope, is_owner,
                          _username_of(home, scope))
    return {"reply":disp,"suggestions":opts,"thinking":thinking,
            "tool":tool, "state":state,
            "job":job, "chat_id":thread["id"]}
def _seed_surface(me):
    w = me.get("wallet") or {}
    touched = bool(me.get("seed_touched") or w.get("last_daily")
                   or w.get("history") or w.get("balance", 2500) != 2500)
    return {"version": "seed-honesty-v1", "data_seeded": False,
            "wallet_untouched_seed": not touched,
            "seeded": [{"kind": "wallet", "amount": 2500,
                        "earned": False,
                        "label": "seeded play credits, not money"}]}

def _sanitize_me(me, scope=""):
    """Untrusted home shape -> safe blank-defaulted copy. Planted
    identity/tasks/history earn no judge beats: only provenance-
    stamped real actions count, and claimed judge_events are dropped."""
    out = _blank()
    if isinstance(me, dict):
        for k, v in me.items():
            if k in out and k not in ("judge_events", "op_tombstones"):
                out[k] = copy.deepcopy(v)
    if not isinstance(out.get("identity"), dict): out["identity"] = {}
    for k in ("facts", "fact_history", "notes", "tasks", "reminders",
              "journal", "jobs", "artifacts", "chats"):
        if not isinstance(out.get(k), list): out[k] = _blank()[k]
    if not isinstance(out.get("wallet"), dict):
        out["wallet"] = _blank()["wallet"]
    return out

def _judge_events(me):
    ev = {e for e in (me.get("judge_events") or [])
          if e in ("teach", "task", "correct", "morning", "proof")}
    # Provenance-stamped real state earns beats (migration for homes
    # created before judge_events); unstamped planted junk earns none.
    if me.get("identity_since") or any(
            isinstance(f, dict) and f.get("t") for f in _fact_list(me)):
        ev.add("teach")
    if any(isinstance(t, dict) and t.get("t")
           for t in me.get("tasks") or []):
        ev.add("task")  # morning is earned by a job/wake, not a task
    if any(isinstance(x, dict) and x.get("t")
           for x in me.get("fact_history") or []):
        ev.add("correct")
    jobs = [j for j in me.get("jobs") or [] if isinstance(j, dict)]
    if jobs: ev.add("morning")
    if any(j.get("receipt") and j.get("artifact_id") for j in jobs):
        ev.add("proof")
    return ev

def _judge_run(me, is_owner=False, scope="guest"):
    """First-60-seconds arc, beats earned from real state only.
    Canonical beats teach/task/correct/morning/proof; job and
    correction_rule rows are aliases of morning/correct."""
    ev = _judge_events(me)
    rows = [
        ("teach", "Teach her one thing",
         "remember that I am testing Devon for the first time"),
        ("task", "Give her a task to hold",
         "add task: try the messy job below"),
        ("morning", "Run my morning / finish a messy job",
         "run my morning now"),
        ("job", "Finish a messy job",
         "Do my day: plan my tomorrow around deep work and rest"),
        ("proof", "Artifact + receipt saved", "show proof"),
        ("correct", "Correct her — she supersedes",
         "no — that changed, and never comment without asking"),
        ("correction_rule", "Correction + rule held",
         "never comment without asking"),
    ]
    alias = {"job": "morning", "correction_rule": "correct"}
    steps = [{"id": i, "label": label, "prompt": prompt,
              "done": alias.get(i, i) in ev} for i, label, prompt in rows]
    done = len(ev)
    nxt = next((s for s in steps
                if s["id"] in ("teach", "task", "morning", "proof",
                               "correct") and not s["done"]), None)
    return {"version": "judge-run-v1",
            "scope": "owner" if is_owner else scope,
            "steps": steps, "progress": f"{done}/5",
            "next_step": ({"id": nxt["id"], "label": nxt["label"],
                           "prompt": nxt["prompt"]} if nxt else None)}

def _demo_purge(me):
    """Fresh guest home; daily-claim date, seed-touched honesty and
    op tombstones survive so reset cannot farm or resurrect."""
    fresh = _blank()
    w = me.get("wallet") or {}
    fresh["wallet"]["last_daily"] = w.get("last_daily", "")
    fresh["seed_touched"] = bool(me.get("seed_touched")
                                 or w.get("last_daily") or w.get("history"))
    fresh["op_tombstones"] = list(dict.fromkeys(
        list(me.get("op_tombstones") or [])
        + list(me.get("op_ids") or [])
        + list((me.get("idem") or {}).keys()))) [-100:]
    fresh["born"] = me.get("born", "")
    g = me.get("game") or {}
    if g:
        fresh["game"] = {"quests": g.get("quests") or {},
                         "streak": g.get("streak", 0),
                         "last_play": g.get("last_play", "")}
        if g.get("xp"): fresh["seed_touched"] = True
    return fresh

def demo_reset_api(session="", owner_key="", confirm=""):
    if owner_key and _key_authorized(owner_key):
        return 403, {"error": "demo_reset_guest_only"}
    if not session:
        return 400, {"error": "demo_reset_session_required"}
    scope, is_owner = scope_of(session, "")
    if is_owner or not scope.startswith("guest:"):
        return 403, {"error": "demo_reset_guest_only"}
    if confirm != "reset-my-demo":
        return 400, {"error": "demo_reset_confirm_required"}
    with _home_lock:
        home = load_home(); scopes = home.setdefault("scopes", {})
        me = scopes.get(scope) or _blank()
        if _never_delete_rule(me):
            return 403, {"error": "rules_blocked_never_delete"}
        scopes[scope] = _demo_purge(me)
        save_home(home)
        return 200, {"ok": True, "tool": "demo.reset",
                     "state": _state_of(scopes[scope], scope, False)}

def _never_delete_rule(me):
    rules = ((me.get("facets") or {}).get("rules") or [])
    return any("delete" in str(r.get("text", r) if isinstance(r, dict)
                                else r).lower() for r in rules)

def verify_receipt_api(session="", owner_key="", receipt=""):
    """Recompute a job receipt in the caller's own home only."""
    scope, _ = scope_of(session, owner_key)
    receipt = str(receipt or "").strip()[:64]
    with _home_lock:
        me = load_home().get("scopes", {}).get(scope) or {}
    job = next((j for j in me.get("jobs", [])
                if isinstance(j, dict)
                and j.get("receipt") == receipt), None)
    if not job:
        return {"valid": False, "reason": "receipt not in your home"}
    core = {k: v for k, v in job.items() if k != "receipt"}
    calc = hashlib.sha256(json.dumps(
        core, sort_keys=True).encode()).hexdigest()[:16]
    return {"valid": calc == receipt, "receipt": receipt,
            "door": job.get("door", ""), "t": job.get("t", ""),
            "artifact_id": job.get("artifact_id", ""),
            "reason": ("hash matches the saved job — untampered"
                       if calc == receipt else
                       "hash mismatch — job changed since receipt")}
def _public_job(j):
    if not isinstance(j, dict): return j
    out = {k: v for k, v in j.items()
           if k not in ("evidence_detail", "brain")}
    pj = dict(out.get("plan_json") or {})
    pj.pop("repairs", None)
    if pj: out["plan_json"] = pj
    return out
def _state_of(me, scope, is_owner, username=None, chat_id=""):
    thread = _active_chat(me, str(chat_id or ""))
    return {"scope":"owner" if is_owner else "user" if username else "guest",
            "scope_id":hmac.new(_home_key(),("scope-id:"+scope).encode(),hashlib.sha256).hexdigest()[:32],
            "home_id":hmac.new(_home_key(),("home-id:"+scope).encode(),hashlib.sha256).hexdigest()[:32],
            "account":username,"since":me.get("born",""),
            "session":_signed_session(scope),
            "identity":me.get("identity",{}),
            "facts":[_fact_text(f) for f in _fact_list(me)],
            "memory":_memory_surface(me),"notes":me["notes"][-20:],"notes_offset":max(0,len(me["notes"])-20),
            "tasks":me["tasks"],"reminders":me["reminders"][-5:],"reminders_offset":max(0,len(me["reminders"])-5),
            "journal":me["journal"][-20:],
            "counts":{"files":len(me.get("files",[])),"connectors":len(me.get("connectors",{})),"schedules":len(me.get("schedules",[])),"goals":len(me.get("goals",[])),"events":len(me.get("events",[])),"jobs":len(me.get("jobs",[])),"artifacts":len(me.get("artifacts",[])),"notes":len(me.get("notes",[])),"chats":len(_ensure_chats(me))},
            "jobs":[_public_job(j) for j in me.get("jobs",[])[-5:]],
            "judge_run":_judge_run(me, is_owner, "user" if username else "guest"),"seed":_seed_surface(me),
            "artifacts":_artifact_rows(me)[:30],
            "settings":{**_blank()["settings"], **(me.get("settings") or {})},
            "wallet":me["wallet"]["balance"],"game":_game_surface(me),"gallery":(me.get("gallery") or [])[-8:],"media":(me.get("media") or [])[-12:],"born_tools":sorted((me.get("born_tools") or {}).keys()),"facets":_facet_surface(me),
            "chats":_chat_meta(me),"active_chat":thread["id"],"chat_total":len(list(thread.get("messages") or [])),
            "chat":[{**c, "devon": clean_reply(c.get("devon", ""))}
                    for c in list(thread.get("messages") or [])[-30:]],
            "files":[_file_meta(f) for f in me.get("files") or []],"connectors":_connector_public(me),"schedules":me.get("schedules") or [],"goals":[_goal_row(g) for g in me.get("goals") or []],"events":me.get("events") or [],"activity":(me.get("activity") or [])[-30:],"notifications":[n for n in me.get("notifications") or [] if not n.get("read")][-10:],"watches":me.get("watches") or [],"push_subs":len(me.get("push_subs") or []),"browser_history":(me.get("browser") or {}).get("history",[])[-10:],"telegram":_tg_status(_tg_rec_for_scope(load_home(),scope)),"model_key":brain_live(),"brain":brain_status(),"mock":MOCK}
def personal_state(session="", owner_key="", chat_id=""):
    scope,is_owner=scope_of(session,owner_key)
    expired = str(session or "").startswith("auth.") and not _username_of(load_home(), scope)
    with _home_lock:
        home=load_home()
        me=home.get("scopes",{}).get(scope) or _blank()
        for k, v in _blank().items(): me.setdefault(k, v)
        st = _state_of(me, scope, is_owner, _username_of(home, scope), chat_id)
        if expired: st["session_expired"] = True
        return st



# --- Offline agent + Support system (owner 2026-12-28) ---
# Offline: shell/state cached on device, deterministic local brain in the
# page, queued ops sync here idempotently on reconnect (SW background
# sync or page online event) and execute for real, with a notification.
# Support: bug/suggestion tickets with captured context, instant known-fix
# diagnosis, status/replies for the reporter, owner-gated admin triage.
_SUPPORT_CATS = ("bug", "suggestion", "question", "account", "other")
_SUPPORT_KNOWN = [
    (("mic", "voice", "call", "microphone"),
     "Voice/mic: allow microphone permission for this site (browser site settings), use Chrome for call recognition, and check Settings > Phone permissions > mic test. Voice notes work even where call recognition does not."),
    (("offline", "no internet", "connection", "network"),
     "Offline: Devon keeps working locally (calc, memory, tasks, notes, games) and queues AI jobs in the outbox; they run automatically on reconnect and notify you. Install the app for background sync."),
    (("login", "log in", "password", "account", "sign in"),
     "Account: use Account page to log in; a bound phone auto-recognizes you. Password reset needs your recovery code from registration."),
    (("notification", "push", "alert"),
     "Notifications: install Devon, then Settings > Phone permissions > Enable notifications, and send the test notification. Denied permission means in-app only."),
    (("install", "home screen", "app icon"),
     "Install: tap Install app when offered, or browser menu > Add to Home screen. Installed Devon gets offline shell, background sync and push."),
    (("slow", "loading", "stuck", "freeze"),
     "Slow/stuck: first load after sleep can take a few seconds while the Sprite wakes. If a reply hangs, your message returns to the composer for retry; queued taps are never dropped."),
    (("telegram",),
     "Telegram: Settings/connectors lets each user attach their own BotFather bot and talk to their Devon from Telegram."),
]
def _support_diagnose(title, body, category):
    blob = (title + " " + body).lower()
    for keys, fix in _SUPPORT_KNOWN:
        if any(k in blob for k in keys):
            return "Instant diagnosis (known fix): " + fix
    if category == "suggestion":
        return ("Instant diagnosis: logged as a suggestion for triage. "
                "Suggestions that unblock many users ship first; you will "
                "see status changes and replies here.")
    return ("Instant diagnosis: no known fix matched yet — ticket triaged "
            "with your page/build/device context attached so it can be "
            "reproduced. Add a screenshot or exact steps if you can.")
def _support_row(t, admin=False):
    row = {k: t.get(k) for k in ("id", "category", "title", "body",
           "status", "priority", "diagnosis", "context", "replies",
           "created", "updated")}
    row["has_screenshot"] = bool(t.get("screenshot"))
    if admin:
        row["scope_kind"] = str(t.get("scope", "")).split(":")[0]
        row["username"] = t.get("username")
    return row
def support_action(action, session="", owner_key="", payload=None):
    payload = payload if isinstance(payload, dict) else {}
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        tickets = home.setdefault("support_tickets", [])
        def mine(tid):
            for t in tickets:
                if t.get("id") == tid and t.get("scope") == scope:
                    return t
            raise ValueError("ticket not found")
        if action == "create":
            title = str(payload.get("title") or "").strip()[:120]
            body = str(payload.get("body") or "").strip()[:4000]
            if not title and not body:
                raise ValueError("describe the bug or suggestion first")
            if not title: title = body[:60]
            shot = str(payload.get("screenshot") or "")
            if shot and not (shot.startswith("data:image/") and len(shot) <= 900000):
                raise ValueError("screenshot must be an image under ~650KB")
            cat = str(payload.get("category") or "").lower()
            blob = (title + " " + body).lower()
            if cat not in _SUPPORT_CATS:
                cat = ("suggestion" if any(w in blob for w in
                       ("suggestion", "please add", "feature request", "add a", "add an"))
                       else "account" if any(w in blob for w in ("login", "password", "account"))
                       else "question" if blob.strip().endswith("?") else "bug")
            for t in tickets:  # duplicate merge, same reporter+title open
                if (t.get("scope") == scope and t.get("title", "").lower() == title.lower()
                        and t.get("status") not in ("closed", "resolved")):
                    t["replies"].append({"from": "user", "text": body or title,
                                         "t": _stamp()})
                    t["updated"] = _stamp(); save_home(home)
                    return {"ok": True, "ticket": _support_row(t), "merged": True}
            ctx = payload.get("context") if isinstance(payload.get("context"), dict) else {}
            ctx = {k: str(ctx.get(k, ""))[:200] for k in
                   ("page", "build", "ua", "viewport", "online", "lang")}
            prio = ("high" if any(w in blob for w in
                    ("crash", "cannot", "can't", "broken", "data loss", "lost"))
                    else "normal")
            t = {"id": "SUP-" + secrets.token_hex(3).upper(), "scope": scope,
                 "username": _username_of(home, scope), "category": cat,
                 "title": title, "body": body, "status": "triaged",
                 "priority": prio, "context": ctx, "screenshot": shot,
                 "diagnosis": _support_diagnose(title, body, cat),
                 "replies": [{"from": "ai", "text": _support_diagnose(title, body, cat),
                              "t": _stamp()}],
                 "created": _stamp(), "updated": _stamp()}
            tickets.append(t); home["support_tickets"] = tickets[-500:]
            save_home(home)
            return {"ok": True, "ticket": _support_row(t)}
        if action == "list":
            return {"ok": True, "tickets": [_support_row(t) for t in reversed(tickets)
                                            if t.get("scope") == scope][:50]}
        if action in ("reply", "close"):
            t = mine(str(payload.get("id") or ""))
            if action == "close": t["status"] = "closed"
            else:
                text = str(payload.get("text") or "").strip()[:2000]
                if not text: raise ValueError("reply needs text")
                t["replies"].append({"from": "user", "text": text, "t": _stamp()})
                if t["status"] in ("answered", "resolved", "closed"):
                    t["status"] = "open"
            t["updated"] = _stamp(); save_home(home)
            return {"ok": True, "ticket": _support_row(t)}
        if action in ("admin_list", "admin_reply", "admin_status"):
            if not is_owner:
                raise ValueError("support admin is owner-gated")
            if action == "admin_list":
                return {"ok": True, "tickets": [_support_row(t, admin=True)
                                                for t in reversed(tickets)][:200]}
            t = next((x for x in tickets if x.get("id") == str(payload.get("id") or "")),
                     None)
            if not t: raise ValueError("ticket not found")
            if action == "admin_reply":
                text = str(payload.get("text") or "").strip()[:2000]
                if not text: raise ValueError("reply needs text")
                t["replies"].append({"from": "support", "text": text, "t": _stamp()})
                t["status"] = str(payload.get("status") or "answered")
                # notify reporter in their home
                rme = _me_of(home, t["scope"])
                rme.setdefault("notifications", []).append(
                    {"id": secrets.token_urlsafe(6), "title": "Support replied " + t["id"],
                     "body": text[:160], "url": "/#/support", "read": False,
                     "t": _stamp()})
            else:
                st = str(payload.get("status") or "")
                if st not in ("open", "triaged", "answered", "resolved", "closed"):
                    raise ValueError("unknown status")
                t["status"] = st
            t["updated"] = _stamp(); save_home(home)
            return {"ok": True, "ticket": _support_row(t, admin=True)}
        raise ValueError("unknown support action")
def offline_sync(session="", owner_key="", ops=None):
    """Execute queued offline ops idempotently; AI/chat ops run for real
    on reconnect and leave a notification. Replays are duplicates."""
    scope, is_owner = scope_of(session, owner_key)
    if not isinstance(ops, list):
        raise ValueError("offline ops must be a list of queued operations")
    if len(ops) > 50: raise ValueError("too many queued ops")
    results = []
    for op in ops:
        if not isinstance(op, dict):
            results.append({"op_id": "", "status": "failed",
                            "error": "queued op is not an object"}); continue
        op_id = str(op.get("op_id") or "")[:64]
        kind = str(op.get("kind") or "chat")
        text = str(op.get("text") or "")[:2000]
        with _home_lock:
            home = load_home(); me = _me_of(home, scope)
            seen = me.setdefault("offline_op_ids", [])
            if op_id and op_id in seen:
                results.append({"op_id": op_id, "status": "duplicate"}); continue
            if op_id: me["offline_op_ids"] = (seen + [op_id])[-200:]
            save_home(home)
        try:
            if kind == "task":
                tasks_action("add", session, owner_key, -1, text)
                results.append({"op_id": op_id, "status": "done", "kind": kind})
            elif kind == "note":
                notes_action("add", session, owner_key, -1, text)
                results.append({"op_id": op_id, "status": "done", "kind": kind})
            elif kind == "memory":
                memory_action("add_fact", session, owner_key, text)
                results.append({"op_id": op_id, "status": "done", "kind": kind})
            elif kind == "support":
                r = support_action("create", session, owner_key,
                                   {"title": op.get("title") or text[:60],
                                    "body": op.get("body") or text,
                                    "category": op.get("category") or "",
                                    "context": op.get("context") or {}})
                results.append({"op_id": op_id, "status": "done", "kind": kind,
                                "ticket": r["ticket"]["id"]})
            else:  # chat / AI job queued offline
                out = chat(text, session, owner_key, op_id or "")
                reply = str(out.get("reply", "")) if isinstance(out, dict) else ""
                with _home_lock:
                    home = load_home(); me = _me_of(home, scope)
                    me.setdefault("notifications", []).append(
                        {"id": secrets.token_urlsafe(6),
                         "title": "Devon finished your offline job",
                         "body": reply[:160], "url": "/#/chat",
                         "read": False, "t": _stamp()})
                    save_home(home)
                results.append({"op_id": op_id, "status": "done", "kind": "chat",
                                "reply": reply[:500]})
        except Exception as e:
            results.append({"op_id": op_id, "status": "failed",
                            "error": str(e)[:160]})
    return {"ok": True, "results": results, "synced_at": _stamp()}


# --- Phone permissions, background work, Devon's own browser ----------
# Push: real Web Push (VAPID ES256, stdlib P-256 sign). Payload is a
# tickle (no body): the service worker wakes, reads the session it holds
# in IndexedDB, fetches /api/push pending and shows the real text — so
# notification content never travels through the push service.
# Background: a server worker thread fires due reminders, page watches
# and a proactive daily check while the Sprite is awake; the phone adds
# Background Sync (offline outbox) + Periodic Background Sync where the
# browser grants it. Honest limits are named in background_status().
# Browser: Devon has her own server-side browser profile (cookies +
# history per user home, never the user's). SSRF-guarded every hop,
# password forms refused by name, snapshot card is an SVG render of the
# page structure (pixel screenshot only if a headless Chrome exists).
_push_sent = []          # test/observability record of tickle attempts
_bg_state = {"last_tick": "", "ticks": 0, "fired": 0}
def _b64u_enc(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
def _p256_sign(d, msg):
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = secrets.randbelow(_P256_N - 1) + 1
        r = _p256_mul(k, _P256_G)[0] % _P256_N
        if not r: continue
        s = (pow(k, -1, _P256_N) * (z + r * d)) % _P256_N
        if s: return r.to_bytes(32, "big") + s.to_bytes(32, "big")
def _p256_verify(pub_raw, msg, sig_raw):
    if len(pub_raw) != 65 or pub_raw[0] != 4 or len(sig_raw) != 64:
        return False
    x = int.from_bytes(pub_raw[1:33], "big")
    y = int.from_bytes(pub_raw[33:], "big")
    r = int.from_bytes(sig_raw[:32], "big")
    s = int.from_bytes(sig_raw[32:], "big")
    if not (0 < r < _P256_N and 0 < s < _P256_N): return False
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    w = pow(s, -1, _P256_N)
    pt = _p256_add(_p256_mul(z * w % _P256_N, _P256_G),
                   _p256_mul(r * w % _P256_N, (x, y)))
    return pt is not None and pt[0] % _P256_N == r
def _vapid_keys(home):
    row = home.get("vapid")
    if not (isinstance(row, dict) and row.get("d")):
        d = secrets.randbelow(_P256_N - 1) + 1
        x, y = _p256_mul(d, _P256_G)
        row = {"d": format(d, "064x"),
               "pub": _b64u_enc(b"\x04" + x.to_bytes(32, "big")
                                + y.to_bytes(32, "big"))}
        home["vapid"] = row
    return row
def vapid_public_key():
    with _home_lock:
        home = load_home(); row = _vapid_keys(home); save_home(home)
        return row["pub"]
def _vapid_jwt(endpoint):
    u = urllib.parse.urlsplit(str(endpoint))
    aud = f"{u.scheme}://{u.netloc}"
    with _home_lock:
        home = load_home(); row = _vapid_keys(home); save_home(home)
    head = _b64u_enc(json.dumps({"typ": "JWT", "alg": "ES256"},
                                separators=(",", ":")).encode())
    claims = _b64u_enc(json.dumps(
        {"aud": aud, "exp": int(_time.time()) + 12 * 3600,
         "sub": "mailto:devon@peacethefirst.cv"},
        separators=(",", ":")).encode())
    sig = _p256_sign(int(row["d"], 16), (head + "." + claims).encode())
    return head + "." + claims + "." + _b64u_enc(sig)
def _push_tickle(endpoint):
    """Empty-payload Web Push. Returns HTTP status or 0 on error."""
    _push_sent.append(endpoint)
    if MOCK: return 201
    try:
        req = urllib.request.Request(
            endpoint, data=b"", method="POST",
            headers={"TTL": "86400", "Urgency": "normal",
                     "Authorization": "vapid t=" + _vapid_jwt(endpoint)
                     + ", k=" + vapid_public_key()})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, OSError, ValueError):
        return 0
def _notify_me(me, title, body, url="/#/chat"):
    row = {"id": secrets.token_urlsafe(9), "title": str(title)[:90],
           "body": str(body)[:240], "url": str(url)[:200],
           "t": _stamp(), "read": False}
    me["notifications"] = (me.get("notifications") or [])[-49:] + [row]
    return row
def _notify_scope(scope, title, body, url="/#/chat"):
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        row = _notify_me(me, title, body, url)
        subs = list(me.get("push_subs") or [])
        save_home(home)
    dead = [s["endpoint"] for s in subs
            if _push_tickle(s["endpoint"]) in (404, 410)]
    if dead:
        with _home_lock:
            home = load_home(); me = _me_of(home, scope)
            me["push_subs"] = [s for s in me.get("push_subs") or []
                               if s["endpoint"] not in dead]
            save_home(home)
    return row
def push_action(action, session="", owner_key="", subscription=None,
                endpoint="", ids=None):
    scope, _o = scope_of(session, owner_key)
    action = str(action or "").lower()
    if action == "vapid":
        return {"ok": True, "public_key": vapid_public_key()}
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        subs = me.setdefault("push_subs", [])
        if action == "subscribe":
            sub = subscription if isinstance(subscription, dict) else {}
            ep = str(sub.get("endpoint") or "")
            u = urllib.parse.urlsplit(ep)
            host = u.hostname or ""
            if u.scheme != "https" or not host or \
                    host in ("localhost",) or _is_private_host(host):
                raise ValueError("push endpoint must be a public https URL")
            if not any(s["endpoint"] == ep for s in subs):
                subs.append({"endpoint": ep[:600],
                             "keys": sub.get("keys") or {},
                             "t": _stamp()})
                me["push_subs"] = subs[-5:]
            (me.setdefault("settings", {}))["notifications"] = True
            save_home(home)
            return {"ok": True, "subscriptions": len(me["push_subs"])}
        if action == "unsubscribe":
            me["push_subs"] = [s for s in subs
                               if s["endpoint"] != str(endpoint)]
            save_home(home)
            return {"ok": True, "subscriptions": len(me["push_subs"])}
        if action == "pending":
            rows = [n for n in me.get("notifications") or []
                    if not n.get("read")]
            return {"ok": True, "notifications": rows[-20:],
                    "subscriptions": len(subs)}
        if action == "ack":
            want = {str(i) for i in (ids or [])}
            for n in me.get("notifications") or []:
                if n["id"] in want: n["read"] = True
            save_home(home)
            return {"ok": True}
        if action == "status":
            return {"ok": True, "subscriptions": len(subs),
                    "unread": sum(1 for n in me.get("notifications") or []
                                  if not n.get("read")),
                    "background": background_status()}
    if action == "test":
        _notify_scope(scope, "Devon test notification",
                      "Push works — Devon can reach this phone even "
                      "when the app is closed.")
        return {"ok": True, "sent": True}
    raise ValueError("unknown push action")
def _is_private_host(host):
    try:
        ip = _ip.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local \
            or ip.is_reserved or ip.is_multicast or ip.is_unspecified
    except ValueError:
        return False
def background_status():
    return {"worker": "server-thread-60s", "ticks": _bg_state["ticks"],
            "last_tick": _bg_state["last_tick"],
            "fired_total": _bg_state["fired"],
            "push": "web-push-vapid-tickle",
            "honest_limits": [
                ("Server checks run while the Sprite is awake; a sleeping "
                 "Sprite pauses them until the next visit or keep-awake."),
                ("Periodic Background Sync timing is chosen by the phone "
                 "browser (installed app, Chrome/Android); it is a "
                 "check-in, not a cron."),
                ("Push needs notification permission on the phone; "
                 "denied permission means in-app notifications only.")]}
def background_tick(force_watches=False):
    """One background pass over every home: due reminders, watches,
    proactive daily check. Returns how many notifications fired."""
    fired = 0
    now = _now()
    with _home_lock:
        home = load_home(); scopes = home.get("scopes") or {}
        plan = []
        for scope, me in scopes.items():
            if not isinstance(me, dict): continue
            loc, _tz = _local_now(me)
            for r in me.get("reminders") or []:
                due = str(r.get("due") or "")
                if due and not r.get("fired") and \
                        due <= loc.strftime("%Y-%m-%d %H:%M"):
                    r["fired"] = _stamp()
                    plan.append((scope, "⏰ Reminder", r.get("text", ""),
                                 "/#/tasks"))
            for r in me.get("schedules") or []:
                if r.get("active") and str(r.get("next_due") or "") and \
                        r["next_due"] <= loc.strftime("%Y-%m-%d %H:%M"):
                    r["fires"] = int(r.get("fires") or 0) + 1
                    r["last_fired"] = _stamp(); _advance_due(r, loc)
                    if r.get("kind") == "job":
                        _activity(me, "schedule", f"schedule job started: {r.get('text','')}")
                        plan.append(("schedjob", scope, dict(r)))
                    else:
                        _activity(me, "schedule", f"fired: {r.get('text','')}")
                        plan.append((scope, "🔁 Devon schedule", r.get("text", ""), "/#/tasks"))
            for w in me.get("watches") or []:
                last = float(w.get("last_check_ts") or 0)
                if force_watches or now.timestamp() - last >= \
                        int(w.get("interval_min") or 60) * 60:
                    plan.append(("watch", scope, w))
            st = me.get("settings") or {}
            if st.get("proactive") and loc.hour >= 7 and \
                    me.get("proactive_day") != loc.strftime("%Y-%m-%d"):
                me["proactive_day"] = loc.strftime("%Y-%m-%d")
                open_tasks = [t["text"] for t in me.get("tasks") or []
                              if not t.get("done")][:3]
                dues = [r["text"] for r in me.get("reminders") or []
                        if str(r.get("due") or "")[:10]
                        == loc.strftime("%Y-%m-%d")][:3]
                bits = dues + open_tasks
                if bits:
                    plan.append((scope, "🌅 Devon — today",
                                 "; ".join(bits), "/#/tasks"))
        save_home(home)
    for item in plan:
        if item[0] == "schedjob":
            _t, scope, row = item
            try:
                with _home_lock:
                    home = load_home(); base = copy.deepcopy(_me_of(home, scope))
                    me = copy.deepcopy(base)
                text = str(row.get("text", ""))
                if text.lower().startswith("task:"):
                    reply, _tool, job = general_job(me, text, False)
                else:
                    reply, _tool, job = messy_job(me, text, False)
                status = job.get("status", "complete")
                _activity(me, "schedule",
                          f"schedule job finished ({status}): {text[:120]}")
                for r in me.get("schedules") or []:
                    if r.get("id") == row.get("id"):
                        r["last_status"] = status
                        r["last_receipt"] = job.get("receipt", "")
                with _home_lock:
                    home = load_home(); cur = _me_of(home, scope)
                    merged = _merge3(base, me, cur)
                    home["scopes"][scope] = merged; save_home(home)
                _notify_scope(scope, "🔁 Devon schedule job finished",
                              (reply or text)[:200], "/#/artifacts")
            except Exception as e:
                with _home_lock:
                    home = load_home(); me = _me_of(home, scope)
                    _activity(me, "schedule",
                              f"schedule job blocked: {row.get('text','')[:100]} ({type(e).__name__})")
                    for r in me.get("schedules") or []:
                        if r.get("id") == row.get("id"): r["last_status"] = "blocked"
                    save_home(home)
                _notify_scope(scope, "🔁 Devon schedule job blocked",
                              str(row.get("text", ""))[:160], "/#/schedules")
            fired += 1
        elif item[0] == "watch":
            _t, scope, w = item
            try:
                raw = _browser_fetch(w["url"])[1]
                digest = hashlib.sha256(
                    _page_text(raw).encode()).hexdigest()
            except (ValueError, OSError, urllib.error.URLError):
                continue
            with _home_lock:
                home = load_home(); me = _me_of(home, scope)
                row = next((x for x in me.get("watches") or []
                            if x.get("id") == w.get("id")), None)
                if row is None: continue
                changed = bool(row.get("hash")) and row["hash"] != digest
                row["hash"] = digest
                row["last_check_ts"] = now.timestamp()
                row["last_check"] = _stamp()
                save_home(home)
            if changed:
                _notify_scope(scope, "👀 " + str(w.get("label") or "Page changed"),
                              w["url"] + " changed since Devon last looked.",
                              "/#/browser")
                fired += 1
        else:
            scope, title, body, url = item
            _notify_scope(scope, title, body, url)
            fired += 1
    _bg_state.update(last_tick=_stamp(), ticks=_bg_state["ticks"] + 1,
                     fired=_bg_state["fired"] + fired)
    return fired
def _background_loop():
    while True:
        _time.sleep(60)
        try: background_tick()
        except (ValueError, OSError, KeyError, TypeError):
            pass  # next tick retries; a bad home must not kill the loop
_bg_thread = None
def start_background():
    global _bg_thread
    if _bg_thread is None:
        _bg_thread = threading.Thread(target=_background_loop, daemon=True)
        _bg_thread.start()
    return _bg_thread
# --- Automation wake (Sprites cron) -------------------------------------
# POST /api/automation/wake wakes a sleeping Sprite on schedule and runs
# one background pass (due reminders, watches, proactive daily check).
# Fail-closed: DEVON_AUTOMATION=1 + strong DEVON_AUTOMATION_KEY (>=32,
# mixed) in Sprite env only; header X-Devon-Automation-Key, JSON nonce
# unique per run. Receipt is HMAC-signed (receipt key); planted/unsigned
# home fields earn nothing in automation_status(). Replay of a nonce
# returns the same receipt; at most one new wake/minute. Key never
# stored or echoed. Cron install/deploy are operator hand steps.
_auto_failures = []
def _automation_key_ok(k):
    return isinstance(k, str) and len(k) >= 32 and len(set(k)) >= 8 and \
        sum(bool(re.search(c, k)) for c in (r"[a-z]", r"[A-Z0-9]", r"[^A-Za-z0-9]")) >= 2
def _automation_configured():
    return os.environ.get("DEVON_AUTOMATION") == "1" and \
        _automation_key_ok(os.environ.get("DEVON_AUTOMATION_KEY", ""))
def _automation_receipt_ok(r):
    if not isinstance(r, dict): return False
    core = {k: r.get(k) for k in ("action", "source", "wake_at", "nonce_hash", "seq", "fired")}
    return r.get("action") == "proactive.wake" and \
        isinstance(r.get("wake_at"), (int, float)) and \
        hmac.compare_digest(str(r.get("sig") or ""), sign(core))
def automation_status():
    last = None
    try:
        r = (load_home().get("automation") or {}).get("last_receipt")
        if _automation_receipt_ok(r): last = r
    except Exception: pass
    fresh = bool(last) and (_now().timestamp() - float(last["wake_at"])) <= 36 * 3600
    return {"configured": _automation_configured(),
            "endpoint": "/api/automation/wake",
            "recorded_signed_receipt": bool(last),
            "fresh_within_36h": fresh,
            "last_wake_at": last["wake_at"] if last else None,
            "seq": last["seq"] if last else 0,
            "blocker": None if fresh else
                ("proactive_automation_not_recorded" if _automation_configured()
                 else "proactive_automation_not_configured")}
def automation_wake_api(key, nonce, session=None):
    if not _automation_configured():
        return 503, {"ok": False, "error": "automation_not_configured",
                     "automation": automation_status()}
    if session not in (None, ""):
        return 403, {"ok": False, "error": "automation_owner_only"}
    now = _now().timestamp()
    _auto_failures[:] = [t for t in _auto_failures if now - t < 600]
    want = os.environ["DEVON_AUTOMATION_KEY"].encode()
    if not isinstance(key, str) or not hmac.compare_digest(key.encode(), want):
        _auto_failures.append(now)
        if len(_auto_failures) >= 10:
            return 429, {"ok": False, "error": "automation_rate_limited"}
        return 401, {"ok": False, "error": "automation_unauthorized"}
    if not isinstance(nonce, str) or not re.fullmatch(r"[A-Za-z0-9._-]{8,128}", nonce):
        return 400, {"ok": False, "error": "automation_nonce_required"}
    nh = h(nonce)
    with _home_lock:
        home = load_home(); auto = home.setdefault("automation", {})
        nonces = [n for n in auto.get("nonces") or [] if isinstance(n, dict)]
        last = auto.get("last_receipt")
        if any(n.get("h") == nh for n in nonces) and _automation_receipt_ok(last) \
                and last.get("nonce_hash") == nh:
            return 200, {"ok": True, "replayed": True,
                         "wake_receipt": last, "wake_receipt_seq": last["seq"],
                         "automation": automation_status()}
        if _automation_receipt_ok(last) and now - float(last["wake_at"]) < 60:
            return 429, {"ok": False, "error": "automation_rate_limited",
                         "automation": automation_status()}
    fired = background_tick()
    with _home_lock:
        home = load_home(); auto = home.setdefault("automation", {})
        seq = int(auto.get("seq") or 0) + 1
        core = {"action": "proactive.wake", "source": "sprites-cron",
                "wake_at": int(now), "nonce_hash": nh, "seq": seq,
                "fired": fired}
        receipt = {**core, "sig": sign(core)}
        auto.update(seq=seq, last_receipt=receipt,
                    nonces=([n for n in auto.get("nonces") or []
                             if isinstance(n, dict)][-99:] + [{"h": nh, "seq": seq}]))
        save_home(home)
    return 200, {"ok": True, "replayed": False, "wake_receipt": receipt,
                 "wake_receipt_seq": seq, "fired": fired,
                 "automation": automation_status()}
def watch_action(action, session="", owner_key="", url="", label="",
                 watch_id="", interval_min=60):
    scope, _o = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        watches = me.setdefault("watches", [])
        if action == "add":
            _browser_guard(url)
            row = {"id": secrets.token_urlsafe(9), "url": str(url)[:500],
                   "label": str(label or url)[:80],
                   "interval_min": max(15, min(1440, int(interval_min or 60))),
                   "hash": "", "last_check": "", "last_check_ts": 0}
            watches.append(row); me["watches"] = watches[-20:]
        elif action == "delete":
            me["watches"] = [w for w in watches if w.get("id") != watch_id]
        elif action != "list":
            raise ValueError("unknown watch action")
        save_home(home)
        return {"ok": True, "watches": me["watches"]}
# --- Devon's own browser -------------------------------------------------
def _browser_guard(url):
    u = urllib.parse.urlsplit(str(url or ""))
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("browser needs a public http(s) URL")
    if u.username or u.password:
        raise ValueError("browser refuses URLs with embedded credentials")
    if u.port and u.port not in (80, 443):
        raise ValueError("browser refused: non-standard port")
    try:
        _lit = _ip.ip_address(u.hostname)
        if not _lit.is_global: raise ValueError("fetch refused: non-public address")
    except ValueError as e:
        if "non-public" in str(e): raise
    try:
        infos = _socket.getaddrinfo(u.hostname, None)
    except OSError:
        raise ValueError("that host doesn't resolve")
    for info in infos:
        if _is_private_host(info[4][0]):
            raise ValueError("browser refused: non-public address")
    return str(url)
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
def _browser_fetch(url, cookies=None, data=None):
    """Fetch with manual redirects (SSRF re-checked every hop), cookie
    jar in/out. Returns (final_url, html, set_cookies, status)."""
    url = _browser_guard(url)
    jar = dict(cookies or {})
    jar_host = urllib.parse.urlsplit(url).hostname
    for _hop in range(6):
        headers = {"User-Agent": "DevonBrowser/1.0 (+personal agent)",
                   "Accept": "text/html,application/xhtml+xml"}
        # Cookies are host-scoped: a redirect to another host must not
        # carry this site's session cookies with it.
        if jar and urllib.parse.urlsplit(url).hostname == jar_host:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in jar.items())
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method="POST" if data else "GET")
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            with opener.open(req, timeout=15) as r:
                status, hdrs = r.status, r.headers
                raw = r.read(600_000).decode(
                    r.headers.get_content_charset() or "utf-8", "replace")
        except urllib.error.HTTPError as e:
            status, hdrs = e.code, e.headers
            raw = e.read(600_000).decode("utf-8", "replace") \
                if e.fp else ""
        for sc in (hdrs.get_all("Set-Cookie") or []
                   if urllib.parse.urlsplit(url).hostname == jar_host
                   else []):
            pair = sc.split(";")[0]
            if "=" in pair:
                k, v = pair.split("=", 1)
                jar[k.strip()] = v.strip()[:300]
        loc = hdrs.get("Location")
        if status in (301, 302, 303, 307, 308) and loc:
            url = _browser_guard(urllib.parse.urljoin(url, loc))
            if status == 303: data = None
            continue
        return url, raw, jar, status
    raise ValueError("too many redirects")
def _page_text(raw):
    text = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", raw or "")
    text = re.sub(r"<[^>]+>", " ", text)
    import html as _html
    return re.sub(r"\s+", " ", _html.unescape(text)).strip()
def _parse_page(url, raw):
    import html as _html
    title = ""
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw or "")
    if m: title = re.sub(r"\s+", " ", _html.unescape(m.group(1))).strip()
    heads = [re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()
             for h in re.findall(r"(?is)<h[12][^>]*>(.*?)</h[12]>", raw or "")][:12]
    links, seen = [], set()
    for href, label in re.findall(
            r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', raw or ""):
        full = urllib.parse.urljoin(url, _html.unescape(href))
        if not full.startswith(("http://", "https://")) or full in seen:
            continue
        seen.add(full)
        text = re.sub(r"\s+", " ",
                      _html.unescape(re.sub(r"<[^>]+>", " ", label))).strip()
        links.append({"text": (text or full)[:90], "url": full[:500]})
        if len(links) >= 40: break
    forms = []
    for attrs, inner in re.findall(
            r"(?is)<form([^>]*)>(.*?)</form>", raw or ""):
        action = re.search(r'(?i)action=["\']([^"\']*)["\']', attrs)
        method = re.search(r'(?i)method=["\'](\w+)["\']', attrs)
        fields = []
        for tag in re.findall(r"(?is)<input[^>]*>", inner):
            name = re.search(r'(?i)name=["\']([^"\']+)["\']', tag)
            typ = re.search(r'(?i)type=["\'](\w+)["\']', tag)
            if name:
                fields.append({"name": name.group(1)[:60],
                               "type": (typ.group(1) if typ else "text").lower()})
        forms.append({"action": urllib.parse.urljoin(
                          url, _html.unescape(action.group(1)) if action else url)[:500],
                      "method": (method.group(1) if method else "get").lower(),
                      "fields": fields[:12],
                      "has_password": any(f["type"] == "password"
                                          for f in fields)})
        if len(forms) >= 8: break
    return {"url": url, "title": title[:160] or url, "headings": heads,
            "text": _page_text(raw)[:6000], "links": links, "forms": forms}
def _snapshot_svg(page):
    import html as _html
    esc = lambda s: _html.escape(str(s)[:110])
    lines = [page["title"], page["url"]] + page["headings"][:4] + \
        [page["text"][i:i + 100] for i in range(0, 500, 100)]
    body = "".join(
        f'<text x="36" y="{86 + i * 34}" font-size="{26 if i == 0 else 17}" '
        f'fill="{"#ffffff" if i == 0 else "#cfc4f5"}" '
        f'font-family="sans-serif" font-weight="{"700" if i == 0 else "400"}">'
        f'{esc(t)}</text>' for i, t in enumerate(lines) if t)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="900" height="560">'
            '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#2a1656"/>'
            '<stop offset="1" stop-color="#0a0618"/></linearGradient></defs>'
            '<rect width="900" height="560" fill="url(#g)"/>'
            '<rect x="24" y="24" width="852" height="512" rx="24" '
            'fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.25)"/>'
            + body + '<text x="36" y="516" font-size="15" fill="#a78bfa" '
            'font-family="sans-serif">Devon browser snapshot · structure '
            'render, not a pixel screenshot</text></svg>')
def _browser_profile(me):
    prof = me.setdefault("browser", {"cookies": {}, "history": [],
                                     "last": None})
    prof.setdefault("cookies", {}); prof.setdefault("history", [])
    return prof
def browser_action(action, session="", owner_key="", url="", form=0,
                   fields=None):
    scope, _o = scope_of(session, owner_key)
    action = str(action or "").lower()
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        prof = _browser_profile(me)
        cookies = dict(prof["cookies"]); last = prof.get("last")
    if action == "history":
        return {"ok": True, "history": prof["history"][-20:]}
    if action == "clear":
        with _home_lock:
            home = load_home(); me = _me_of(home, scope)
            me["browser"] = {"cookies": {}, "history": [], "last": None}
            save_home(home)
        return {"ok": True, "cleared": True}
    data = None
    if action == "submit":
        if not last or not last.get("forms"):
            raise ValueError("open a page with a form first")
        idx = int(form or 0)
        if not (0 <= idx < len(last["forms"])):
            raise ValueError("no form there")
        f = last["forms"][idx]
        if f["has_password"]:
            raise ValueError("Devon's browser refuses password forms — "
                             "she never types your credentials")
        vals = {k: str(v)[:300] for k, v in (fields or {}).items()
                if k in {x["name"] for x in f["fields"]}}
        if f["method"] == "post":
            url = f["action"]
            data = urllib.parse.urlencode(vals).encode()
        else:
            url = f["action"] + ("&" if "?" in f["action"] else "?") + \
                urllib.parse.urlencode(vals)
    elif action in ("open", "follow"):
        url = _browser_guard(url)
    else:
        raise ValueError("unknown browser action")
    final, raw, jar, status = _browser_fetch(url, cookies, data)
    page = _parse_page(final, raw)
    page["status"] = status
    page["snapshot_svg"] = _snapshot_svg(page)
    with _home_lock:
        home = load_home(); me = _me_of(home, scope)
        prof = _browser_profile(me)
        prof["cookies"] = {k: v for k, v in jar.items()} 
        prof["history"] = (prof["history"] + [
            {"url": final, "title": page["title"], "t": _stamp()}])[-50:]
        prof["last"] = {k: page[k] for k in
                        ("url", "title", "headings", "text", "links", "forms")}
        _save_artifact(me, "Browser: " + page["title"],
                       page["url"] + "\n\n" + page["text"][:4000],
                       kind="browser", summary=page["text"][:200])
        save_home(home)
    return {"ok": True, "page": page}
def tool_browser(url):
    final, raw, _jar, status = _browser_fetch(str(url or ""))
    page = _parse_page(final, raw)
    links = "; ".join(l["text"] + " -> " + l["url"]
                      for l in page["links"][:8])
    return (f"[{status}] {page['title']} ({final})\n{page['text'][:1800]}"
            + (f"\nLinks: {links}" if links else ""))

# --- DX + DI: developer surface + design/data intelligence (owner 09:08) ---
# API keys: raw shown once, only SHA-256 stored, scoped read/write, revocable.
# Webhooks: HMAC-SHA256 signed, SSRF-guarded, delivery log per user.
# Docs: generated from the live tool registry + doors + born tools.
# Traces/insights: from the user's real home data, never invented.
# Design: tokens parsed from the live CSS :root, components checked present.
_webhook_sender = None
_DEV_EVENTS = ["task.created", "artifact.saved", "note.saved", "webhook.test"]
_DEV_READ = {"whoami", "state", "memory", "calc", "weather", "news",
             "research", "fetch", "github.repos", "github.issues", "born"}
def _dev_me(home, scope):
    me = home.setdefault("scopes", {}).setdefault(scope, _blank())
    for k, v in _blank().items(): me.setdefault(k, v)
    for k in ("api_keys", "webhooks", "webhook_deliveries", "traces"):
        me.setdefault(k, [])
    return me
def _trace(me, kind, ok, ms=0, detail=""):
    me.setdefault("traces", []).append(
        {"t": _stamp(), "kind": str(kind)[:60], "ok": bool(ok),
         "ms": int(ms), "detail": str(detail)[:160]})
    me["traces"] = me["traces"][-200:]
def _key_row(r):
    return {"id": r["id"], "name": r["name"], "prefix": r["prefix"],
            "scopes": r.get("scopes", []), "created": r.get("created", ""),
            "last_used": r.get("last_used", ""), "revoked": bool(r.get("revoked"))}
def _hook_row(r):
    return {"id": r["id"], "url": r["url"], "events": r.get("events", []),
            "created": r.get("created", ""),
            "secret_hint": "whsec_…" + r.get("secret", "")[-4:]}
def _send_webhook(url, body, headers):
    if _webhook_sender is not None:
        return _webhook_sender(url, body, headers)
    _public_url_guard(url)
    req = urllib.request.Request(url, data=body.encode(),
        headers={"content-type": "application/json", **headers}, method="POST")
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=5) as r: return r.status
    except urllib.error.HTTPError as e: return e.code
def _fire_webhooks(me, event, data):
    out = []
    for hook in me.get("webhooks") or []:
        if event not in (hook.get("events") or []): continue
        body = canon({"event": event, "t": _stamp(), "data": data})
        sig = "sha256=" + hmac.new(hook["secret"].encode(),
                                   body.encode(), hashlib.sha256).hexdigest()
        t0 = time.time()
        try: status = int(_send_webhook(hook["url"], body,
                                         {"x-devon-signature": sig,
                                          "x-devon-event": event}))
        except Exception: status = 0
        row = {"t": _stamp(), "event": event, "url": hook["url"],
               "status": status, "ms": int((time.time() - t0) * 1000),
               "webhook_id": hook["id"]}
        me.setdefault("webhook_deliveries", []).append(row)
        me["webhook_deliveries"] = me["webhook_deliveries"][-100:]
        out.append(row)
    return out
def _dev_docs(me):
    reg = _tool_registry(me, False)
    tools = [{"name": n, "desc": d,
              "kind": _TOOL_META.get(n, ("read", {}))[0],
              "args": sorted(_TOOL_META.get(n, ("read", {}))[1])}
             for n, (d, _f) in sorted(reg.items())]
    born = [{"name": n, "purpose": (v or {}).get("purpose", "")}
            for n, v in sorted((me.get("born_tools") or {}).items())]
    endpoints = [
        {"method": "POST", "path": "/api/v1/call",
         "desc": "call a tool/method with your API key (Bearer dvk_…)"},
        {"method": "POST", "path": "/api/dev",
         "desc": "keys, webhooks, docs, traces, insights, design (session)"},
        {"method": "POST", "path": "/api/chat", "desc": "talk to Devon"},
        {"method": "GET", "path": "/api/state", "desc": "your home state"},
        {"method": "GET", "path": "/api/health", "desc": "build/brain health"},
        {"method": "GET", "path": "/api/catalog", "desc": "organ registry"}]
    base = "https://devon-canary-camdj.sprites.app"
    snippets = {
      "curl": "curl -X POST " + base + "/api/v1/call \\\n"
              "  -H 'Authorization: Bearer dvk_YOUR_KEY' \\\n"
              "  -H 'content-type: application/json' \\\n"
              "  -d '{\"method\":\"tasks.add\",\"args\":{\"text\":\"ship it\"}}'",
      "python": "import requests\n"
                "r = requests.post('" + base + "/api/v1/call',\n"
                "  headers={'Authorization': 'Bearer dvk_YOUR_KEY'},\n"
                "  json={'method': 'calc', 'args': {'expr': '2+3'}})\n"
                "print(r.json())",
      "javascript": "const r = await fetch('" + base + "/api/v1/call', {\n"
                    "  method: 'POST',\n"
                    "  headers: {'Authorization': 'Bearer dvk_YOUR_KEY',\n"
                    "            'content-type': 'application/json'},\n"
                    "  body: JSON.stringify({method: 'memory', args: {}})});\n"
                    "console.log(await r.json());"}
    return {"tools": tools, "born_tools": born,
            "doors": sorted(DOORS), "events": _DEV_EVENTS,
            "endpoints": endpoints, "snippets": snippets,
            "auth": "Authorization: Bearer dvk_… (create a key below; "
                    "raw key shown once, only its hash is stored)",
            "webhook_signing": "x-devon-signature: sha256=HMAC(secret, body)"}
def _dev_insights(me):
    traces = me.get("traces") or []
    facts = [_fact_text(f) for f in _fact_list(me)]
    nodes = ([{"id": "you", "label": (me.get("identity") or {}).get("name") or "you",
               "kind": "identity"}] +
             [{"id": "fact%d" % i, "label": f[:60], "kind": "fact"}
              for i, f in enumerate(facts[:30])] +
             [{"id": "task%d" % i, "label": str(t.get("text", ""))[:60],
               "kind": "task"} for i, t in enumerate((me.get("tasks") or [])[:20])])
    edges = [{"from": "you", "to": n["id"]} for n in nodes[1:]]
    jobs = me.get("jobs") or []
    return {"usage": {"api_calls": sum(1 for t in traces if t["kind"].startswith("api.")),
                      "traces": len(traces),
                      "chats": len(_ensure_chats(me)),
                      "messages": sum(len(c.get("messages") or [])
                                      for c in _ensure_chats(me)),
                      "jobs": len(jobs), "artifacts": len(me.get("artifacts") or [])},
            "tasks": {"open": sum(1 for t in me.get("tasks") or [] if not t.get("done")),
                      "done": sum(1 for t in me.get("tasks") or [] if t.get("done"))},
            "memory": {"facts": len(facts),
                       "identity_fields": sorted((me.get("identity") or {}).keys())},
            "memory_graph": {"nodes": nodes, "edges": edges},
            "errors": {"total": sum(1 for t in traces if not t["ok"]),
                       "recent": [t for t in traces if not t["ok"]][-5:]},
            "wallet_coins": (me.get("wallet") or {}).get("balance"),
            "note": "computed from your home only; nothing leaves it"}
def _dev_design():
    m = re.search(r":root\{([^}]+)\}", HTML)
    tokens = {}
    if m:
        for part in m.group(1).split(";"):
            if ":" in part:
                k, v = part.split(":", 1); tokens[k.strip()] = v.strip()
    comps = []
    for name, cls in (("button", "button{"), ("card", ".card{"),
                      ("chip", ".chip{"), ("navbtn", ".navbtn{"),
                      ("door", ".door{"), ("suggest", ".suggest{"),
                      ("tabbtn", ".tabbtn{"), ("mini", ".mini{")):
        comps.append({"name": name, "present": cls in HTML,
                      "tap_min_px": 40})
    return {"tokens": tokens, "components": comps,
            "a11y": {"focus_visible": ":focus-visible" in HTML,
                     "reduced_motion": "prefers-reduced-motion" in HTML,
                     "aria_live_chat": 'aria-live="polite"' in HTML,
                     "skip_link": 'class="skiplink"' in HTML,
                     "tap_targets_min_px": 40},
            "i18n": {"rtl_languages": ["ar", "he", "fa", "ur"],
                     "dir_switch": "document.documentElement.dir" in HTML,
                     "lang_switch": "document.documentElement.lang" in HTML}}
def dev_action(action, session="", owner_key="", name="", scopes=None,
               key_id="", url="", events=None, webhook_id="", message=""):
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); me = _dev_me(home, scope)
        if action == "create_key":
            raw = "dvk_" + secrets.token_urlsafe(24)
            sc = [s for s in (scopes or ["read", "write"])
                  if s in ("read", "write")] or ["read"]
            row = {"id": secrets.token_hex(6), "name": str(name or "key")[:40],
                   "prefix": raw[:12],
                   "hash": hashlib.sha256(raw.encode()).hexdigest(),
                   "scopes": sc, "created": _stamp(), "last_used": "",
                   "revoked": False}
            me["api_keys"] = (me["api_keys"] + [row])[-20:]
            _trace(me, "dev.create_key", True, detail=row["name"])
            save_home(home)
            return {"ok": True, "api_key": raw, "key": _key_row(row),
                    "note": "shown once — store it now"}
        if action == "list_keys":
            return {"ok": True, "keys": [_key_row(r) for r in me["api_keys"]]}
        if action == "revoke_key":
            hit = False
            for r in me["api_keys"]:
                if r["id"] == key_id: r["revoked"] = True; hit = True
            save_home(home)
            return {"ok": hit, "keys": [_key_row(r) for r in me["api_keys"]]}
        if action == "create_webhook":
            u = str(url or "")
            if not u.startswith("https://") and _webhook_sender is None:
                raise ValueError("webhook URL must be https")
            if _webhook_sender is None:
                _public_url_guard(u)  # SSRF: public hosts only
            elif re.search(r"://(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|localhost)", u):
                raise ValueError("webhook refused: non-public address")
            ev = [e for e in (events or []) if e in _DEV_EVENTS]
            if not ev: raise ValueError("pick at least one known event")
            row = {"id": secrets.token_hex(6), "url": u[:300], "events": ev,
                   "secret": "whsec_" + secrets.token_urlsafe(24),
                   "created": _stamp()}
            me["webhooks"] = (me["webhooks"] + [row])[-10:]
            save_home(home)
            return {"ok": True, "webhook": _hook_row(row),
                    "secret": row["secret"],
                    "note": "signing secret shown once"}
        if action == "list_webhooks":
            return {"ok": True,
                    "webhooks": [_hook_row(r) for r in me["webhooks"]],
                    "events": _DEV_EVENTS}
        if action == "delete_webhook":
            me["webhooks"] = [r for r in me["webhooks"] if r["id"] != webhook_id]
            save_home(home)
            return {"ok": True,
                    "webhooks": [_hook_row(r) for r in me["webhooks"]]}
        if action == "test_webhook":
            hook = next((r for r in me["webhooks"] if r["id"] == webhook_id), None)
            if not hook: raise ValueError("no such webhook")
            saved = hook["events"]; hook["events"] = ["webhook.test"]
            try: out = _fire_webhooks(me, "webhook.test",
                                      {"hello": "from Devon"})
            finally: hook["events"] = saved
            save_home(home)
            return {"ok": bool(out), "deliveries": out}
        if action == "deliveries":
            return {"ok": True,
                    "deliveries": list(reversed(me["webhook_deliveries"][-30:]))}
        if action == "docs": return {"ok": True, **_dev_docs(me)}
        if action == "traces":
            return {"ok": True, "traces": list(reversed(me["traces"][-50:]))}
        if action == "insights":
            return {"ok": True, "insights": _dev_insights(me)}
        if action == "design": return {"ok": True, "design": _dev_design()}
        if action == "telemetry":
            _trace(me, "client_error", False, detail=str(message)[:160])
            save_home(home); return {"ok": True, "recorded": True}
        if action == "overview":
            return {"ok": True, "keys": [_key_row(r) for r in me["api_keys"]],
                    "webhooks": [_hook_row(r) for r in me["webhooks"]],
                    "events": _DEV_EVENTS, "docs": _dev_docs(me),
                    "insights": _dev_insights(me), "design": _dev_design(),
                    "traces": list(reversed(me["traces"][-30:])),
                    "deliveries": list(reversed(me["webhook_deliveries"][-20:]))}
        raise ValueError("unknown dev action " + str(action))
def dev_api_call(api_key, method, args=None):
    """Public API: Bearer dvk_ key -> tool/method in that user's home."""
    args = args if isinstance(args, dict) else {}
    method = str(method or "")
    digest = hashlib.sha256(str(api_key or "").encode()).hexdigest()
    with _home_lock:
        home = load_home()
        for scope, me0 in (home.get("scopes") or {}).items():
            if not isinstance(me0, dict): continue
            for row in me0.get("api_keys") or []:
                if row.get("revoked"): continue
                if not hmac.compare_digest(str(row.get("hash", "")), digest):
                    continue
                me = _dev_me(home, scope)
                need = "read" if method in _DEV_READ else "write"
                if need not in (row.get("scopes") or []):
                    _trace(me, "api." + method, False,
                           detail="scope denied")
                    save_home(home)
                    return {"ok": False,
                            "error": "key lacks " + need + " scope"}
                row["last_used"] = _stamp(); t0 = time.time()
                try:
                    if method == "whoami":
                        result = {"scope": "owner" if scope == "owner" else
                                  "user" if scope.startswith("user:") else "guest",
                                  "key": row["name"], "scopes": row["scopes"]}
                    elif method == "state":
                        result = {"tasks_open": sum(
                            1 for t in me.get("tasks") or [] if not t.get("done")),
                            "facts": len(_fact_list(me)),
                            "artifacts": len(me.get("artifacts") or []),
                            "wallet_coins": (me.get("wallet") or {}).get("balance")}
                    else:
                        reg = _tool_registry(me, scope == "owner")
                        if method not in reg:
                            raise ValueError("unknown method " + method)
                        result = {"result": str(reg[method][1](args))[:4000]}
                except Exception as e:
                    _trace(me, "api." + method, False,
                           int((time.time() - t0) * 1000), str(e))
                    save_home(home)
                    return {"ok": False, "error": str(e)[:200]}
                _trace(me, "api." + method, True,
                       int((time.time() - t0) * 1000))
                event = {"tasks.add": "task.created",
                         "notes.add": "note.saved",
                         "artifact.save": "artifact.saved"}.get(method)
                if event:
                    _fire_webhooks(me, event, {"method": method,
                                               "args": {k: str(v)[:120]
                                                        for k, v in args.items()}})
                save_home(home)
                return {"ok": True, "method": method, **result}
    return {"ok": False, "error": "invalid or revoked API key"}

def manifest():
    return {"name": "Devon — personal agent", "short_name": "Devon",
            "id": "/", "start_url": "/", "scope": "/",
            "display": "standalone",
            "display_override": ["window-controls-overlay", "standalone"],
            "background_color": "#f5f3ff", "theme_color": "#8b5cf6",
            "categories": ["productivity", "utilities"],
            "description": "Give Devon a messy job. She finishes it, "
                           "remembers you, and can notify this phone.",
            "icons": [{"src": "/icon.svg", "sizes": "any",
                       "type": "image/svg+xml", "purpose": "any"},
                      {"src": "/icon.svg", "sizes": "any",
                       "type": "image/svg+xml", "purpose": "maskable"}],
            "shortcuts": [
                {"name": "Chat with Devon", "url": "/#/chat",
                 "icons": [{"src": "/icon.svg", "sizes": "any"}]},
                {"name": "Tasks & reminders", "url": "/#/tasks",
                 "icons": [{"src": "/icon.svg", "sizes": "any"}]},
                {"name": "Support", "url": "/#/support",
                 "icons": [{"src": "/icon.svg", "sizes": "any"}]},
                {"name": "Devon browser", "url": "/#/browser",
                 "icons": [{"src": "/icon.svg", "sizes": "any"}]}]}
SW_JS = r"""
const C='devon-v11';
function idb(){return new Promise((res,rej)=>{const r=indexedDB.open('devon-sw',1);
 r.onupgradeneeded=()=>{r.result.createObjectStore('kv')};
 r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);r.onblocked=()=>rej(new Error('idb blocked'))})}
async function kvGet(k){try{const db=await idb();return await new Promise(res=>{
 const tx=db.transaction('kv');const q=tx.objectStore('kv').get(k);
 q.onsuccess=()=>res(q.result);q.onerror=()=>res(null);tx.onabort=()=>res(null)})}catch(e){return null}}
async function kvSet(k,v){try{const db=await idb();return await new Promise(res=>{
 const tx=db.transaction('kv','readwrite');const q=tx.objectStore('kv').put(v,k);
 q.onsuccess=()=>res(1);q.onerror=()=>res(0);tx.onabort=()=>res(0)})}catch(e){return 0}}
async function kvDel(k){try{const db=await idb();return await new Promise(res=>{
 const tx=db.transaction('kv','readwrite');const q=tx.objectStore('kv').delete(k);
 q.onsuccess=()=>res(1);q.onerror=()=>res(0);tx.onabort=()=>res(0)})}catch(e){return 0}}
async function kvGetE(k){try{const db=await idb();return await new Promise(res=>{
 const tx=db.transaction('kv');const q=tx.objectStore('kv').get(k);
 q.onsuccess=()=>res([0,q.result]);q.onerror=()=>res([1,null]);
 tx.onabort=()=>res([1,null])})}catch(e){return[1,null]}}
self.addEventListener('install',e=>{e.waitUntil(
 caches.open(C).then(c=>c.addAll(['/','/icon.svg','/manifest.webmanifest'])).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(
 caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k))))
 .then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{if(e.request.method!=='GET'||e.request.url.includes('/api/'))return;
 e.respondWith(fetch(e.request).then(r=>{const x=r.clone();
  caches.open(C).then(c=>c.put(e.request,x));return r})
  .catch(()=>caches.match(e.request).then(m=>m||caches.match('/'))))});
let _pendingChain=Promise.resolve();
function showPending(){const run=_pendingChain.then(_showPending,_showPending);_pendingChain=run.catch(()=>{});return run}
async function _showPending(){
 // No kvLock across the fetch: holding it wedged switch/flush behind
 // a stalled pending call and made the session recheck dead code
 // (session only changes under the lock). Fetch outside, recheck
 // the live session before surfacing or acking anything.
 const sess=await kvGet('session');
 if(!sess){await self.registration.showNotification('Devon',
  {body:'Something needs you — open Devon.',icon:'/icon.svg',data:{url:'/#/chat'}});return}
 const _ac2=('AbortController' in self)?new AbortController():null;
 const _at2=_ac2?setTimeout(()=>_ac2.abort(),15000):0;
 try{const r=await fetch('/api/push',{method:'POST',
   headers:{'content-type':'application/json'},
   signal:_ac2?_ac2.signal:undefined,
   body:JSON.stringify({action:'pending',session:sess})});
  const d=await r.json();const rows=d.notifications||[];
  // Account switched while pending was in flight: never surface or
  // ack the old account's notifications under the new session.
  if((await kvGet('session'))!==sess)return;
  if(!rows.length){await self.registration.showNotification('Devon',
   {body:'Checking in — all quiet.',icon:'/icon.svg',data:{url:'/#/chat'}});return}
  // Shown-id ledger: if ack fails after showing, the next pending
  // must not re-show duplicates. Record before ack, bounded/pruned.
  let ledger=(await kvGet('shown'))||{};
  if(ledger.sess!==sess||typeof ledger.ids!=='object'||!ledger.ids)
   ledger={sess:sess,ids:{}};
  const shown=ledger.ids;const nowS=Date.now();
  for(const id of Object.keys(shown))if(!(shown[id]>nowS-604800000))delete shown[id];
  const persist=async()=>{if((await kvGet('session'))!==sess)return;
   const keepS=Object.entries(shown).sort((a,b)=>b[1]-a[1]).slice(0,200);
   await kvSet('shown',{sess:sess,ids:Object.fromEntries(keepS)})};
  for(const n of rows){if((await kvGet('session'))!==sess)return;
   if(shown[n.id])continue;
   await self.registration.showNotification(n.title,
   {body:n.body,icon:'/icon.svg',badge:'/icon.svg',tag:n.id,data:{url:n.url||'/#/chat'}});
   shown[n.id]=nowS;await persist()}
  if((await kvGet('session'))!==sess)return;
  const _ac3=('AbortController' in self)?new AbortController():null;
  const _at3=_ac3?setTimeout(()=>_ac3.abort(),15000):0;
  try{await fetch('/api/push',{method:'POST',headers:{'content-type':'application/json'},
   signal:_ac3?_ac3.signal:undefined,
   body:JSON.stringify({action:'ack',session:sess,ids:rows.map(n=>n.id)})})}
  catch(e){/* ack failure: ledger suppresses re-show, next pending retries ack */}
  finally{if(_at3)clearTimeout(_at3)}
 }catch(e){if((await kvGet('session'))!==sess)return;
  await self.registration.showNotification('Devon',
  {body:'Something needs you — open Devon.',icon:'/icon.svg',data:{url:'/#/chat'}})}finally{if(_at2)clearTimeout(_at2)}}
self.addEventListener('push',e=>{e.waitUntil(showPending())});
self.addEventListener('notificationclick',e=>{e.notification.close();
 const url=(e.notification.data&&e.notification.data.url)||'/#/chat';
 e.waitUntil(clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{
  for(const c of cs){if('focus' in c){c.navigate(url);return c.focus()}}
  return clients.openWindow(url)}))});
self.addEventListener('sync',e=>{if(e.tag==='devon-outbox')e.waitUntil(flushOutbox())});
// Serialize flush vs session/outbox messages: a switch-clear or new
// ops landing mid-flush must not be overwritten by the flush's stale
// kvSet (resurrected cleared ops / lost new ops), and the session
// must not swap under an in-flight flush. Chain never wedges.
let _kvChain=Promise.resolve();
function kvLock(fn){const run=_kvChain.then(fn,fn);_kvChain=run.catch(()=>{});return run}
function flushOutbox(){return kvLock(_flushOutbox)}
async function _flushOutbox(){
 const box=(await kvGet('outbox'))||[];const sess=await kvGet('session');
 if(!box.length)return;
 const ops=box.map((m,i)=>typeof m==='string'?{op_id:'sw-'+i+'-'+m.length,kind:'chat',text:m}:m);
 const _ac=('AbortController' in self)?new AbortController():null;
 const _at=_ac?setTimeout(()=>_ac.abort(),30000):0;
 let d;try{const r=await fetch('/api/offline',{method:'POST',
  headers:{'content-type':'application/json'},signal:_ac?_ac.signal:undefined,
  body:JSON.stringify({session:sess||'',ops})});
  if(!r.ok)throw new Error('sync failed');
  d=await r.json()}finally{if(_at)clearTimeout(_at)}
 const left=[];
 (d.results||[]).forEach((res,i)=>{if(res.status==='failed')left.push(box[i])});
 await kvSet('outbox',left);
 const done=(d.results||[]).filter(x=>x.status==='done');
 if(done.length)await Promise.race([self.registration.showNotification('Devon synced offline work',
  {body:done.length+' queued item(s) finished. '+(done[0].reply||'').slice(0,140),
   icon:'/icon.svg',data:{url:'/#/chat'}}),
  new Promise(res=>setTimeout(res,5000))]);
 if(left.length)throw new Error('outbox not flushed')}
self.addEventListener('periodicsync',e=>{
 if(e.tag==='devon-check')e.waitUntil(showPending())});
self.addEventListener('message',e=>{const d=e.data||{};
 if(d.type==='switch'||d.type==='session'||d.type==='outbox')
  e.waitUntil(kvLock(async()=>{
   // 'switch' sets session+outbox atomically under one lock: a sync
   // dispatch can never flush the old account's ops under the new
   // session between two separate messages. Legacy session/outbox
   // carry the same seq and the same guard: a stale tab's legacy
   // messages must not flip the session the switch guard protected.
   if(typeof d.session!=='string')return; // sessionless: no pending claim
   if(d.outbox!==undefined&&!Array.isArray(d.outbox))return;
   const _e1=await kvGetE('switchseq');if(_e1[0])return;
   const _ls0=_e1[1];
   const _lsn=(typeof _ls0==='number'||(typeof _ls0==='string'&&_ls0.trim()!==''))?Number(_ls0):NaN;
   const _ls=isFinite(_lsn)?_lsn:null;
   const _e2=await kvGetE('switchsession');if(_e2[0])return;
   let _lss=(typeof _e2[1]==='string')?_e2[1]:null;
   if(_lss===null&&_ls!==null){
    // Upgrade floor without a lock: seed from the live session
    // ("" sentinel if none) so equal-seq stays locked, fail closed.
    const _e3=await kvGetE('session');if(_e3[0])return;
    _lss=(typeof _e3[1]==='string')?_e3[1]:"";
    if(!await kvSet('switchsession',_lss))return}
   if(typeof d.seq==='number'&&isFinite(d.seq)){
    const _now=Date.now()*1000;
    if(d.seq>_now+10000000)return; // poisoned future seq (>10s skew)
    if(d.seq<_now-120000000)return; // captured replay: legit switches re-stamp fresh at post
    if(_ls!==null&&_ls>_now+10000000){
     // Floor itself poisoned (pre-v9 far-future seq): a fresh,
     // in-window switch recovers instead of being locked out until
     // wall-clock catches up; a stale replay does not.
     if(d.seq<_now-5000000)return; // recovery: fresh only, no stale replay
     if(typeof d.session!=='string')return; // no sessionless claim
     if(!await kvSet('switchseq',d.seq))return;
     const _ds0=(typeof d.session==='string')?d.session:null;
     if(!await kvSet('switchsession',
      _ds0===null?'\u0000pending':_ds0))return;
     if(!await kvSet('switchapplied',
      JSON.stringify({seq:d.seq,types:[d.type]})))return}
    else if(_ls!==null&&d.seq<_ls)return;
    const _ds=(typeof d.session==='string')?d.session:null;
    if(_ls!==null&&d.seq===_ls){
     // Equal seq is the same-switch family only (legacy triple +
     // atomic switch for one session): a different-session or
     // sessionless replay at the floor must not flip session/outbox.
     // A sessionless legacy outbox at a fresh seq leaves a pending
     // lock the same switch's session message then claims.
     if(_lss==='\u0000pending'){
      if(_ds!==null&&!await kvSet('switchsession',_ds))return}
     else if(_lss!==null&&_ds!==_lss)return;
     else if(_lss===null&&!await kvSet('switchsession',
      _ds===null?'\u0000pending':_ds))return;
     // Same-seq same-session replay: each message type applies once
     // per seq (legacy outbox+session+switch family), a replayed
     // switch cannot resurrect a flushed/cleared outbox.
     const _ea=await kvGetE('switchapplied');if(_ea[0])return;
     let _ap=null;try{_ap=JSON.parse(_ea[1]||'null')}catch(e){}
     if(_ap&&_ap.seq===d.seq&&Array.isArray(_ap.types)){
      if(_ap.types.includes(d.type))return;
      _ap.types.push(d.type)}
     else if(_ea[1]===undefined&&_lss==='\u0000pending')
      _ap={seq:d.seq,types:[d.type]}; // sessionless first leg, pre-applied
     else return; // corrupt/deleted applied at floor: fail closed
     if(!await kvSet('switchapplied',JSON.stringify(_ap)))return}
    else{if(!await kvSet('switchseq',d.seq))return;
     if(!await kvSet('switchsession',
      _ds===null?'\u0000pending':_ds))return;
     if(!await kvSet('switchapplied',
      JSON.stringify({seq:d.seq,types:[d.type]})))return}}
   else if(_ls!==null)return; // no-seq legacy after seq floor: stale page
   if(d.type==='switch'){
    // Outbox first + checked: a failed write must not leave the old
    // account's ops queued under the new session; retry stays open
    // by un-recording this type from applied on failure.
    if(!await kvSet('outbox',d.outbox||[])){
     const _ea2=await kvGetE('switchapplied');
     try{const _ap2=JSON.parse(_ea2[1]||'null');
      if(_ap2&&_ap2.seq===d.seq){_ap2.types=_ap2.types.filter(t=>t!=='switch');
       await kvSet('switchapplied',JSON.stringify(_ap2))}}catch(e){}
     return}
    if((await kvGet('session'))!==d.session)await kvDel('shown');
    await kvSet('session',d.session)}
   else if(d.type==='session')await kvSet('session',d.session);
   else await kvSet('outbox',d.outbox||[])}))});
"""

# --- Per-user Telegram bot connector (owner 2026-12-28) -----------------
# Each account connects ITS OWN BotFather bot: token validated via getMe,
# stored encrypted (HMAC-CTR + encrypt-then-MAC, server key file 0600 /
# DEVON_TELEGRAM_KEY), never logged, never returned (masked last-4 only).
# Webhook per bot with a secret_token whose SHA-256 only is stored;
# Telegram sends it back in X-Telegram-Bot-Api-Secret-Token. A one-time
# link code binds exactly one Telegram user id to the account; anyone
# else talking to that bot gets the lock message, never the home.
_TG_TOKEN_RE = re.compile(r"^(\d{5,16}):[A-Za-z0-9_-]{30,}$")
def _tg_key():
    env = os.environ.get("DEVON_TELEGRAM_KEY", "")
    if env: return hashlib.sha256(("devon-tg:" + env).encode()).digest()
    path = HOME_FILE + ".tgkey"
    try:
        with open(path, encoding="ascii") as f: raw = bytes.fromhex(f.read().strip())
        if len(raw) >= 32: return hashlib.sha256(raw).digest()
    except (OSError, ValueError): pass
    raw = secrets.token_bytes(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as f: f.write(raw.hex())
    return hashlib.sha256(raw).digest()
def _tg_encrypt(token):
    key = _tg_key(); nonce = secrets.token_bytes(16)
    data = token.encode()
    stream = b"".join(hmac.new(key, nonce + i.to_bytes(4, "big"),
                                hashlib.sha256).digest()
                       for i in range((len(data) + 31) // 32))
    ct = bytes(a ^ b for a, b in zip(data, stream))
    mac = hmac.new(key, b"mac" + nonce + ct, hashlib.sha256).hexdigest()
    return {"nonce": base64.b64encode(nonce).decode(),
            "ct": base64.b64encode(ct).decode(), "mac": mac}
def _tg_decrypt(enc):
    key = _tg_key()
    nonce = base64.b64decode(enc["nonce"]); ct = base64.b64decode(enc["ct"])
    mac = hmac.new(key, b"mac" + nonce + ct, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac, enc.get("mac", "")):
        raise ValueError("telegram token vault integrity check failed")
    stream = b"".join(hmac.new(key, nonce + i.to_bytes(4, "big"),
                                hashlib.sha256).digest()
                       for i in range((len(ct) + 31) // 32))
    return bytes(a ^ b for a, b in zip(ct, stream)).decode()
def _tg_api(token, method, payload=None):
    """Real Bot API call. Token rides only in the request URL path to
    api.telegram.org; errors name the refusal, never echo the token."""
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/" + method,
        data=json.dumps(payload or {}).encode(),
        headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            out = json.loads(r.read(200_000).decode("utf-8"))
    except urllib.error.HTTPError as e:
        try: desc = json.loads(e.read(20_000).decode()).get("description", "")
        except Exception: desc = ""
        raise ValueError("telegram refused: " + (desc or ("HTTP " + str(e.code))))
    except Exception:
        raise ValueError("telegram unreachable — try again in a moment")
    if not out.get("ok"):
        raise ValueError("telegram refused: " + str(out.get("description", "unknown")))
    return out.get("result")
def _tg_public_url():
    url = os.environ.get("DEVON_PUBLIC_URL", "").strip().rstrip("/")
    if url.startswith("https://"): return url
    return "https://devon-canary-camdj.sprites.app"
def _tg_registry(home):
    reg = home.get("telegram_bots")
    if not isinstance(reg, dict): reg = {}; home["telegram_bots"] = reg
    return reg
def _tg_status(rec, link_code=None):
    if not rec: return {"connected": False}
    out = {"connected": True, "bot_id": rec.get("bot_id"),
           "bot_username": rec.get("bot_username"),
           "token_masked": "••••" + rec.get("token_last4", ""),
           "linked": bool(rec.get("tg_user_id")),
           "created": rec.get("created", ""),
           "last_message": rec.get("last_message", ""),
           "messages": rec.get("messages", 0),
           "webhook": rec.get("webhook", "")}
    if link_code: out["link_code"] = link_code
    return out
def _tg_rec_for_scope(home, scope):
    for rec in _tg_registry(home).values():
        if isinstance(rec, dict) and rec.get("scope") == scope: return rec
    return None
def telegram_status_for(scope):
    with _home_lock:
        return _tg_status(_tg_rec_for_scope(load_home(), scope))
def telegram_action(action, session="", owner_key="", token=""):
    action = str(action or "").lower()
    scope, is_owner = scope_of(session, owner_key)
    with _home_lock:
        home = load_home(); username = _username_of(home, scope)
    if not username and not is_owner:
        raise ValueError("create an account first — your Telegram bot "
                         "binds to your account home, never a guest home")
    if action == "status":
        return {"ok": True, "telegram": telegram_status_for(scope)}
    if action == "disconnect":
        with _home_lock:
            home = load_home(); rec = _tg_rec_for_scope(home, scope)
            if not rec: return {"ok": True, "telegram": {"connected": False}}
            try: plain = _tg_decrypt(rec["token_enc"])
            except Exception: plain = ""
            _tg_registry(home).pop(str(rec.get("bot_id")), None)
            save_home(home)
        if plain:
            try: _tg_api(plain, "deleteWebhook", {"drop_pending_updates": True})
            except Exception: pass  # revoked locally regardless; named in UI
        return {"ok": True, "telegram": {"connected": False}}
    if action == "relink":
        with _home_lock:
            home = load_home(); rec = _tg_rec_for_scope(home, scope)
            if not rec: raise ValueError("no Telegram bot connected yet")
            code = secrets.token_urlsafe(9).replace("-", "").replace("_", "")[:12].upper()
            rec["link_code_hash"] = hashlib.sha256(code.encode()).hexdigest()
            rec["link_exp"] = _now().timestamp() + 900
            rec["tg_user_id"] = None
            save_home(home)
            return {"ok": True, "telegram": _tg_status(rec, code)}
    if action != "connect":
        raise ValueError("unknown telegram action")
    token = str(token or "").strip()
    m = _TG_TOKEN_RE.match(token)
    if not m:
        raise ValueError("that does not look like a BotFather token "
                         "(digits, colon, long secret) — paste the whole token")
    me_bot = _tg_api(token, "getMe")
    if not isinstance(me_bot, dict) or not me_bot.get("is_bot"):
        raise ValueError("telegram says that token is not a bot")
    bot_id = str(me_bot.get("id") or m.group(1))
    with _home_lock:
        home = load_home(); reg = _tg_registry(home)
        existing = reg.get(bot_id)
        if existing and existing.get("scope") != scope:
            raise ValueError("that bot is already connected to another "
                             "Devon account — disconnect it there first")
        old = _tg_rec_for_scope(home, scope)
        if old and str(old.get("bot_id")) != bot_id:
            reg.pop(str(old.get("bot_id")), None)
        secret = secrets.token_urlsafe(32)
        code = secrets.token_urlsafe(9).replace("-", "").replace("_", "")[:12].upper()
        rec = {"scope": scope, "bot_id": bot_id,
               "bot_username": me_bot.get("username", ""),
               "token_enc": _tg_encrypt(token), "token_last4": token[-4:],
               "secret_hash": hashlib.sha256(secret.encode()).hexdigest(),
               "link_code_hash": hashlib.sha256(code.encode()).hexdigest(),
               "link_exp": _now().timestamp() + 900,
               "tg_user_id": (existing or {}).get("tg_user_id"),
               "created": _stamp(), "last_message": "", "messages": 0,
               "webhook": "pending"}
        reg[bot_id] = rec; save_home(home)
    hook_url = _tg_public_url() + "/api/telegram/webhook/" + bot_id
    try:
        _tg_api(token, "setWebhook", {
            "url": hook_url, "secret_token": secret,
            "allowed_updates": ["message"], "drop_pending_updates": True})
        state = "live"
    except ValueError as e:
        state = "webhook failed: " + str(e)
    with _home_lock:
        home = load_home(); rec = _tg_registry(home).get(bot_id)
        if rec: rec["webhook"] = state; save_home(home)
        return {"ok": True, "telegram": _tg_status(rec, code)}
def telegram_webhook(bot_id, secret, update):
    """One Telegram update -> that account's Devon. Secret header must
    match the stored hash; only the linked Telegram user reaches chat."""
    bot_id = str(bot_id or "")
    with _home_lock:
        home = load_home(); rec = _tg_registry(home).get(bot_id)
        if not rec: raise ValueError("unknown bot")
        want = rec.get("secret_hash", "")
        got = hashlib.sha256(str(secret or "").encode()).hexdigest()
        if not want or not hmac.compare_digest(got, want):
            raise ValueError("bad webhook secret")
        scope = rec["scope"]; plain = _tg_decrypt(rec["token_enc"])
        linked = rec.get("tg_user_id")
    msg = (update or {}).get("message") or {}
    frm = msg.get("from") or {}; chat_obj = msg.get("chat") or {}
    tg_uid = frm.get("id"); tg_chat = chat_obj.get("id")
    text = str(msg.get("text") or "").strip()
    if not tg_uid or not tg_chat or not text:
        return {"ok": True, "ignored": True}
    def reply(t):
        for i in range(0, max(len(t), 1), 3900):
            _tg_api(plain, "sendMessage",
                    {"chat_id": tg_chat, "text": t[i:i + 3900]})
    if text.startswith("/start"):
        parts = text.split(None, 1)
        code = parts[1].strip().upper() if len(parts) > 1 else ""
        with _home_lock:
            home = load_home(); rec = _tg_registry(home).get(bot_id)
            ok = bool(code and rec and rec.get("link_code_hash")
                      and hmac.compare_digest(
                          hashlib.sha256(code.encode()).hexdigest(),
                          rec["link_code_hash"])
                      and rec.get("link_exp", 0) > _now().timestamp())
            if ok:
                rec["tg_user_id"] = tg_uid; rec["link_code_hash"] = ""
                save_home(home)
        reply("Linked ✓ — I'm your Devon, same memory, tasks and chats "
              "as the web app. Talk to me here." if ok else
              "This bot belongs to a Devon account. Open Devon → Settings "
              "→ Telegram, then send /start <your link code> here.")
        return {"ok": True, "linked": ok}
    if linked != tg_uid:
        reply("🔒 This Devon is linked to its owner's Telegram only. "
              "If that's you, send /start <link code> from Devon → "
              "Settings → Telegram.")
        return {"ok": True, "locked": True}
    if not _rate_ok("tg:" + bot_id + ":" + str(tg_uid), 20, 60):
        reply("Slow down a moment — rate limit, try again shortly.")
        return {"ok": True, "rate_limited": True}
    try: _tg_api(plain, "sendChatAction",
                 {"chat_id": tg_chat, "action": "typing"})
    except Exception: pass
    out = _chat_locked(clean_request(text), text.lower().strip(), scope,
                       False, "tg" + str((update or {}).get("update_id", "")),
                       "", "")
    reply(out.get("reply") or "…")
    with _home_lock:
        home = load_home(); rec = _tg_registry(home).get(bot_id)
        if rec:
            rec["messages"] = rec.get("messages", 0) + 1
            rec["last_message"] = _stamp(); save_home(home)
    return {"ok": True, "replied": True}


HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><script data-navboot>document.documentElement.dataset.boot=(location.hash.replace(/^#\//,"").split("/")[0]||"landing")</script>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#8b5cf6">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/icon.svg">
<title>Devon — your personal agent, living on a Sprite</title>
<style>
*{box-sizing:border-box}:root{--vio:#8b5cf6;--pink:#ec4899;--cyan:#22d3ee;--lime:#a3e635;--amber:#fbbf24;--surface:rgba(255,255,255,.07);--surface2:rgba(255,255,255,.11);--line:rgba(255,255,255,.16);--radius:18px;--shadow:0 18px 50px rgba(0,0,0,.42);--ink:#f5f3ff;--mut:#b8aede;--side:272px;--rail:76px}
body{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#f5f3ff;background:#f5f3ff;height:100dvh;overflow:hidden}
.aurora{position:fixed;inset:-20%;z-index:-2;background:radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.55),transparent 60%),radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.45),transparent 60%),radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.35),transparent 60%),radial-gradient(500px 400px at 90% 80%,rgba(163,230,53,.25),transparent 60%),#f5f3ff;animation:drift 18s ease-in-out infinite alternate}
@keyframes drift{to{transform:translate(3%,-2%) scale(1.06) rotate(2deg)}}
.gridbg{position:fixed;inset:0;z-index:-1;background-image:radial-gradient(rgba(255,255,255,.13) 1px,transparent 1px);background-size:26px 26px;mask-image:radial-gradient(ellipse 80% 60% at 50% 0%,#000 40%,transparent 100%)}
.wrap{height:100dvh;display:flex;flex-direction:column;padding:0}
nav{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:10px 18px;border:1px solid rgba(255,255,255,.16);border-radius:99px;background:rgba(255,255,255,.06);backdrop-filter:blur(14px)}
.logo{font-weight:900;letter-spacing:-.02em}.logo i{display:inline-block;width:12px;height:12px;border-radius:4px;background:linear-gradient(135deg,var(--vio),var(--pink),var(--amber));margin-right:8px;animation:spin 6s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.live{font-size:13px;color:#bef264}.live:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#a3e635;margin-right:7px;animation:pulse 1.6s infinite}
@keyframes pulse{50%{opacity:.25;transform:scale(1.5)}}
.hero{text-align:center;padding:26px 0 8px;max-width:1080px;margin:0 auto;width:100%}
.eyebrow{display:inline-block;padding:6px 14px;border-radius:99px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);font-size:13px;color:#ddd6fe}
h1{font-size:clamp(36px,6.5vw,68px);line-height:1.02;letter-spacing:-.04em;margin:18px 0 10px;font-weight:900}
.grad{background:linear-gradient(90deg,var(--cyan),var(--vio),var(--pink),var(--amber),var(--lime));background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shine 7s linear infinite}
@keyframes shine{to{background-position:300% 0}}
.sub{max-width:720px;margin:0 auto;color:#c4b5fd;font-size:17px;line-height:1.6}
.pages{flex:1;min-height:0;position:relative}
.page{display:none;height:100%;overflow-y:auto;padding:16px 18px 28px}
.page.active{display:flex;flex-direction:column}
#page-chat{overflow:hidden;padding:10px 14px 12px}
#talk{flex:1;display:flex;flex-direction:column;min-height:0}
.chatwrap{flex:1;min-height:0}.chatmain{display:flex;flex-direction:column;min-height:0;flex:1}
.page .card{max-width:860px;width:100%;margin:0 auto 14px}
.modal{position:fixed;inset:0;z-index:60;display:none;align-items:center;justify-content:center;background:rgba(8,4,20,.72);backdrop-filter:blur(6px);padding:16px}
.modal.open{display:flex}
.modalcard{width:min(94vw,500px);max-height:92dvh;overflow-y:auto}
#toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%) translateY(20px);z-index:80;background:#1e1038;border:1px solid rgba(196,181,253,.6);color:#ede9fe;padding:12px 18px;border-radius:14px;font-size:14px;font-weight:700;opacity:0;pointer-events:none;transition:.25s;max-width:92vw;text-align:center}
#toast.show{opacity:1;transform:translateX(-50%)}
.navbtn.active{background:rgba(139,92,246,.28);border-color:rgba(196,181,253,.55)}
.hitbtn{display:block;width:100%;text-align:left;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);box-shadow:none;margin:6px 0;padding:12px 14px}
.proof{display:flex;gap:10px;flex-wrap:wrap;justify-content:center;margin:20px auto 0;max-width:860px}
.proof button{flex:1 1 150px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.18);box-shadow:none;padding:14px}
.proof b{display:block;font-size:22px}.proof span{font-size:12px;color:#c4b5fd;text-transform:uppercase;letter-spacing:.1em}
.herojob{max-width:820px;margin:24px auto 0;text-align:left;background:rgba(255,255,255,.08);border:1px solid rgba(196,181,253,.45);border-radius:24px;padding:16px;box-shadow:0 24px 70px rgba(0,0,0,.45)}
.herojob label{font-size:12px;font-weight:900;letter-spacing:.12em;text-transform:uppercase;color:#c4b5fd}
.herojob textarea{width:100%;margin-top:8px;font:inherit;font-size:17px;line-height:1.5;padding:14px;border-radius:16px;border:1px solid rgba(255,255,255,.2);background:rgba(10,6,24,.6);color:#fff;resize:vertical}
.herojob .rowbtns{margin-top:12px}.herojob #finishit{min-height:56px;padding:14px 28px;font-size:17px;border-radius:99px}
.arc{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;margin:16px auto 0;max-width:860px}
.arc button{box-shadow:none;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.16);border-radius:99px;padding:10px 14px;font-size:13px;font-weight:700;color:#ede9fe;min-height:44px}
.arc button.done{border-color:#a3e635;color:#d9f99d}.arc button.next{border-color:#fbbf24;color:#fde68a}
.resultcard{margin-top:12px;border:1px solid rgba(163,230,53,.5);background:linear-gradient(160deg,rgba(163,230,53,.12),rgba(139,92,246,.14));border-radius:18px;padding:14px}
.resultcard b.rc-title{display:block;font-size:16px}.resultcard .rc-ev{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}
.resultcard .rc-ev span{font-size:12px;font-weight:700;padding:5px 10px;border-radius:99px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18)}
.resultcard .rc-receipt{font-family:ui-monospace,monospace;font-size:12px;color:#d9f99d;word-break:break-all}
.ctarow{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-top:22px}
.ctarow button{min-height:56px;padding:14px 26px;font-size:17px;border-radius:99px}
.card{border-radius:24px;padding:20px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(14px)}
.card h2{font-size:12px;text-transform:uppercase;letter-spacing:.16em;margin:0 0 12px;color:#c4b5fd}
#chat{flex:1;min-height:0;overflow-y:auto;display:flex;flex-direction:column;gap:10px;padding:6px 4px}
#talk.fullscreen{position:fixed;inset:0;z-index:60;margin:0;border-radius:0;background:rgba(10,6,24,.98)}
#talk:fullscreen{background:rgba(10,6,24,.98)}
#newmsg:not([hidden]){display:block;margin:6px auto 0;box-shadow:0 8px 28px rgba(0,0,0,.45)}
#call{z-index:70}
.msg{max-width:86%;padding:12px 15px;border-radius:18px;line-height:1.55;white-space:pre-wrap;word-break:break-word;animation:rise .35s both}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
.you{align-self:flex-end;background:linear-gradient(135deg,var(--vio),var(--pink));border-bottom-right-radius:6px}
.devon{align-self:flex-start;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.14);border-bottom-left-radius:6px}
.tool{font-size:11px;color:#a5b4fc;margin-top:6px;font-family:ui-monospace,monospace}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}
.chip{font-size:13px;padding:8px 13px;border-radius:99px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.07);color:#ede9fe;cursor:pointer}
.chip:hover{border-color:var(--pink)}
.chip{min-height:44px}
.suggests{display:flex;flex-direction:column;gap:8px;align-self:flex-start;width:min(86%,520px);margin:-2px 0 4px}
.suggest{text-align:left;font-size:15px;font-weight:600;padding:13px 16px;min-height:48px;border-radius:14px;border:1.5px dashed rgba(196,181,253,.65);background:rgba(139,92,246,.14);color:#ede9fe;box-shadow:none;cursor:pointer;transition:border-color .15s,background .15s,transform .15s}
.suggest:hover{border-color:var(--pink);background:rgba(236,72,153,.18);transform:translateY(-1px)}
.suggest:active{transform:scale(.99)}
.suggest:focus-visible,.chip:focus-visible,.door:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
.suggest:disabled{opacity:.5;cursor:wait}
.suggest.used{border-style:solid;border-color:rgba(163,230,53,.7);background:rgba(163,230,53,.14)}
.bar{display:flex;gap:10px;flex-wrap:wrap}
.vbtn{flex:0 0 auto;min-width:54px;min-height:54px;font-size:21px;padding:12px 14px;background:rgba(255,255,255,.09);border:1.5px solid rgba(196,181,253,.55);box-shadow:none}
.vbtn.on{background:linear-gradient(135deg,var(--vio),var(--pink));border-color:transparent}
.vbtn.rec{background:#dc2626;animation:recpulse 1s infinite}
@keyframes recpulse{50%{transform:scale(1.07);box-shadow:0 0 0 10px rgba(220,38,38,.25)}}
.msg audio{width:min(280px,70vw);display:block;margin-top:8px}
.speakbtn{display:inline-block;margin-top:8px;padding:6px 12px;min-height:36px;font-size:13px;border-radius:99px;background:rgba(139,92,246,.18);border:1px solid rgba(196,181,253,.5);box-shadow:none}
#call{position:fixed;inset:0;z-index:70;display:none;align-items:center;justify-content:center;background:rgba(8,4,20,.92);backdrop-filter:blur(8px)}
#call.open{display:flex}
.callcard{text-align:center;padding:34px 26px;max-width:92vw}
.callava{width:118px;height:118px;margin:0 auto 16px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:54px;background:linear-gradient(135deg,var(--vio),var(--pink));box-shadow:0 18px 60px rgba(236,72,153,.45)}
.callava.listening{animation:pulse 1.2s infinite}
.callava.speaking{animation:pulse .55s infinite}
#callstatus{color:#ede9fe;font-size:17px;min-height:26px;margin:8px 0 4px}
#callsub{color:#b8aede;font-size:14px;max-width:420px;margin:0 auto 20px;line-height:1.5}
.callbtns{display:flex;gap:14px;justify-content:center}
.callbtns button{min-width:64px;min-height:64px;border-radius:50%;font-size:24px;padding:0}
#callend{background:#dc2626;box-shadow:0 10px 34px rgba(220,38,38,.45)}
input{font:inherit;font-size:16px;padding:14px 16px;border-radius:14px;border:1px solid rgba(255,255,255,.18);background:rgba(10,6,24,.55);color:#fff}
#q{flex:1 1 280px}#k{flex:0 1 170px;font-size:14px}
button{font:inherit;font-size:16px;padding:14px 20px;border-radius:14px;border:0;background:linear-gradient(135deg,var(--vio),var(--pink));color:#fff;font-weight:800;cursor:pointer;box-shadow:0 10px 34px rgba(236,72,153,.4)}
button:hover{transform:translateY(-1px)}
.doors{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px auto 4px;max-width:1080px;text-align:left}@media(max-width:980px){.doors{grid-template-columns:repeat(2,1fr)}}@media(max-width:520px){.doors{grid-template-columns:1fr}}.door{text-align:left;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.18);border-radius:20px;padding:18px;box-shadow:none}.door b{display:block;font-size:18px;margin-bottom:6px}.door span{display:block;color:#ede9fe;font-weight:600;font-size:14px;line-height:1.45}.door em{display:block;margin-top:10px;font-style:normal;font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.04em;color:#c4b5fd;opacity:.85}.door{position:relative;overflow:hidden;transition:transform .18s,border-color .18s}.door:before{content:'';position:absolute;inset:0 0 auto 0;height:4px;background:var(--acc,#8b5cf6)}.door:hover{transform:translateY(-3px);border-color:var(--acc,#8b5cf6)}.d-day{--acc:#fbbf24}.d-life{--acc:#22d3ee}.d-research{--acc:#818cf8}.d-money{--acc:#a3e635}.d-health{--acc:#34d399}.d-create{--acc:#ec4899}.d-repo{--acc:#f97316}.d-memory{--acc:#c084fc}.side{display:flex;flex-direction:column;gap:16px}
.item{padding:8px 0;border-bottom:1px solid rgba(255,255,255,.09);font-size:14px;line-height:1.5}
.item:last-child{border:0}.muted{color:#b8aede;font-size:13px}
details.job summary{cursor:pointer;list-style:none}details.job summary::-webkit-details-marker{display:none}
details.job summary:focus-visible{outline:2px solid var(--cyan);outline-offset:3px;border-radius:8px}
details.think{margin-top:10px;border-top:1px solid rgba(255,255,255,.14);padding-top:8px}
details.think summary{cursor:pointer;list-style:none;color:#ede9fe;font-size:13px;font-weight:800;min-height:40px;display:inline-flex;align-items:center;gap:7px;padding:8px 14px;border:1.5px solid rgba(196,181,253,.7);border-radius:99px;background:rgba(139,92,246,.22)}
details.think summary::-webkit-details-marker{display:none}
details.think summary:before{content:"▸";transition:transform .15s}
details.think[open ] summary:before{transform:rotate(90deg)}
details.think summary:focus-visible{outline:2px solid var(--cyan);outline-offset:3px;border-radius:8px}
.thinkbody{margin-top:8px;padding:10px 12px;border-radius:12px;background:rgba(10,6,24,.45);border:1px solid rgba(255,255,255,.12);white-space:pre-wrap;word-break:break-word;font-size:13px;line-height:1.55;color:#ddd6fe}
.jobsteps{margin-top:8px}.jobplan{margin-top:8px;padding:10px 12px;border-radius:12px;background:rgba(10,6,24,.45);border:1px solid rgba(255,255,255,.12);white-space:pre-wrap;word-break:break-word;font-size:13px;line-height:1.55;max-height:320px;overflow-y:auto}
.big{font-size:32px;font-weight:900;letter-spacing:-.03em}
.pill{display:inline-block;padding:3px 10px;border-radius:99px;font-size:12px;font-weight:800;background:rgba(163,230,53,.18);color:#bef264}
.pill.warn{background:rgba(251,191,36,.18);color:#fcd34d}
a{color:#67e8f9}
.chathead{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px}
.chathead h2{margin:0;flex:1}
.smallbtn{padding:9px 14px;min-height:44px;font-size:14px;border-radius:99px;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.25);box-shadow:none}
.chatwrap{position:relative;display:flex;gap:14px}
.chatmain{flex:1;min-width:0}
#chatside{display:block;margin-top:6px}
.thread{display:flex;align-items:center;gap:6px;padding:10px;border-radius:14px;cursor:pointer;border:1px solid transparent}
.thread:hover{background:rgba(255,255,255,.07)}
.thread.active{background:rgba(139,92,246,.22);border-color:rgba(196,181,253,.55)}
.thread .tt{flex:1;min-width:0;font-size:14px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.thread .tm{font-size:11px;color:#b8aede;font-weight:400}
.iconbtn{padding:6px 8px;min-height:36px;font-size:14px;background:transparent;box-shadow:none;border-radius:10px}
.acct{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.acct input{flex:1 1 130px;padding:11px 13px;font-size:15px}
.acct .who{font-weight:800;color:#bef264}
#acctmsg{width:100%}

body.light{color:#1e1b4b;background:#f5f3ff}body.light .aurora{background:radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.35),transparent 60%),radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.28),transparent 60%),radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.25),transparent 60%),#f5f3ff}body.light .herojob{background:rgba(255,255,255,.88)}body.light .arc button{background:rgba(255,255,255,.85);color:#1e1b4b;border-color:rgba(91,33,182,.35)}body.light .arc button.done{color:#3f6212;border-color:#65a30d}body.light .arc button.next{color:#92400e;border-color:#d97706}body.light .eyebrow{color:#5b21b6;background:rgba(255,255,255,.8)}body.light .card,body.light nav{background:rgba(255,255,255,.85)}
body.light .sub,body.light .muted{color:#5b21b6}body.light .devon{background:#fff;color:#1e1b4b}
body.light input,body.light select,body.light textarea{background:#fff;color:#1e1b4b}
body.midnight{background:#241243}body.midnight .aurora{opacity:.35}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
body.reduced *{animation:none!important;transition:none!important}
textarea{font:inherit;font-size:16px;padding:14px 16px;border-radius:14px;border:1px solid rgba(255,255,255,.18);background:rgba(10,6,24,.55);color:#fff;resize:vertical}
#q{flex:1 1 280px;min-height:54px}
.rowbtns{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.mini{padding:7px 11px;min-height:36px;font-size:13px;border-radius:99px;background:rgba(139,92,246,.18);border:1px solid rgba(196,181,253,.5);box-shadow:none}
.taskrow{display:flex;gap:8px;align-items:flex-start;padding:8px 0;border-bottom:1px solid rgba(255,255,255,.09)}
.taskrow input[type=checkbox]{width:22px;height:22px;margin-top:2px}
.searchbox{width:100%;margin-bottom:10px}
.setgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.setgrid label{font-size:13px;color:#c4b5fd}
.setgrid input,.setgrid select{width:100%;margin-top:4px;padding:10px}
select{font:inherit;border-radius:12px;background:rgba(10,6,24,.55);color:#fff;border:1px solid rgba(255,255,255,.18)}
#offline{display:none;background:#92400e;color:#fff;padding:10px 14px;border-radius:14px;margin-bottom:12px}

#sidebar{position:fixed;left:0;top:0;bottom:0;width:264px;z-index:40;padding:18px 14px;overflow-y:auto;background:rgba(14,8,32,.92);border-right:1px solid rgba(255,255,255,.16);backdrop-filter:blur(16px)}
#sidebar .logo{font-size:19px;display:block;margin:4px 6px 16px}
.navbtn{display:flex;width:100%;text-align:left;align-items:center;gap:10px;padding:12px 13px;min-height:48px;margin:3px 0;border-radius:14px;background:transparent;border:1px solid transparent;box-shadow:none;font-size:15px}
.navbtn:hover{background:rgba(255,255,255,.09);transform:none}
.navbtn.primary{background:linear-gradient(135deg,var(--vio),var(--pink))}
.navhead{font-size:11px;text-transform:uppercase;letter-spacing:.15em;color:#b8aede;margin:18px 8px 6px}
.wrap{margin-left:264px}nav{margin:10px 14px 0;flex:none}
#menubtn{display:none}
@media(max-width:900px){#sidebar{transform:translateX(-105%);transition:transform .22s;width:min(84vw,300px)}
 #sidebar.open{transform:none;box-shadow:0 24px 70px rgba(0,0,0,.6)}
 .wrap{margin-left:0}#menubtn{display:inline-block}nav{margin:8px 8px 0}.page{padding:12px 10px 24px}#page-chat{padding:8px 8px 10px}}
body.light #sidebar{background:rgba(255,255,255,.94)}

/* Navigation architecture v2 — sourced: 21st chat-sidebar (rail, pinned/recent),
   Uiverse glass controls, assistant header/content/composer bands. */
#sidebar{width:var(--side);display:flex;flex-direction:column;transition:width .22s,transform .22s}
.wrap{margin-left:var(--side);transition:margin .22s}
#sidebar .navscroll{flex:1;overflow-y:auto;min-height:0;padding-right:2px}
#navfoot{flex:none;border-top:1px solid var(--line);padding-top:10px;margin-top:10px}
.navbtn{position:relative}
.navbtn.active:before{content:"";position:absolute;left:-14px;top:8px;bottom:8px;width:4px;border-radius:99px;background:linear-gradient(var(--cyan),var(--pink))}
.navbtn:focus-visible,.tabbtn:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#railbtn{align-self:flex-end;width:auto;padding:8px 11px;min-height:40px}
body.rail #sidebar{width:var(--rail);padding:16px 10px}
body.rail .wrap{margin-left:var(--rail)}
body.rail .nl,body.rail .navhead,body.rail #chatside,body.rail #nav-account{display:none}
body.rail .navbtn{justify-content:center;font-size:19px;padding:12px 4px}
body.rail #railbtn{align-self:center}
#scrim{position:fixed;inset:0;z-index:39;background:rgba(4,2,12,.62);backdrop-filter:blur(3px);opacity:0;pointer-events:none;transition:opacity .2s}
#scrim.show{opacity:1;pointer-events:auto}
#crumb{display:flex;align-items:center;gap:8px;font-weight:800;min-width:0}
#crumb .sep{color:var(--mut);font-weight:400}
#crumbpage{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kbd{font-family:ui-monospace,monospace;font-size:11px;border:1px solid var(--line);border-bottom-width:2px;border-radius:6px;padding:1px 6px;color:var(--mut)}
#tabbar{display:none}
.threadgroup{font-size:11px;text-transform:uppercase;letter-spacing:.14em;color:var(--mut);margin:12px 6px 4px}
#palette{align-items:flex-start;padding-top:8dvh}
.palettecard{width:min(94vw,620px);padding:14px}
#paletteq{width:100%;font-size:18px}
#palettehits{max-height:52dvh;overflow-y:auto;margin-top:8px}
.page{scroll-behavior:smooth}
@media(max-width:900px){
 .wrap{margin-left:0}
 nav{flex-wrap:nowrap;padding:8px 10px}
 #brainpill,#searchbtn .kbd,#crumb .sep,#crumbpage,#accountbtn{display:none}
 #accountbtn{white-space:nowrap}
 body.rail #sidebar{width:min(84vw,300px)}body.rail .wrap{margin-left:0}
 body.rail .nl,body.rail .navhead,body.rail #chatside,body.rail #nav-account{display:block}
 body.rail .navbtn{justify-content:flex-start;font-size:15px;padding:12px 13px}
 #railbtn{display:none}
 #tabbar{display:grid;grid-template-columns:repeat(5,1fr);position:fixed;left:10px;right:10px;bottom:calc(10px + env(safe-area-inset-bottom));z-index:45;
  background:rgba(18,10,40,.88);border:1px solid var(--line);border-radius:22px;backdrop-filter:blur(18px);box-shadow:var(--shadow);padding:6px}
 .tabbtn{background:transparent;box-shadow:none;border-radius:16px;min-height:56px;padding:6px 2px;font-size:11px;font-weight:800;color:var(--mut);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px}
 .tabbtn .ti{font-size:20px;line-height:1}
 .tabbtn.active{background:linear-gradient(135deg,rgba(139,92,246,.5),rgba(236,72,153,.4));color:#fff}
 .page{padding-bottom:104px}#page-chat{padding-bottom:96px}
 nav{border-radius:20px}
 #toast{bottom:calc(96px + env(safe-area-inset-bottom))}
}
body.light .navbtn,body.light .door,body.light .proof button,body.light .chip,body.light .suggest{color:#1e1b4b}
body.light .navhead,body.light .threadgroup{color:#5b21b6}
body.light .smallbtn,body.light .mini,body.light .iconbtn,body.light .hitbtn{color:#1e1b4b}body.light .thread,body.light .item{color:#1e1b4b}body.light .thread.active{background:rgba(139,92,246,.16)}body.light .thread .tm{color:#5b21b6}body.light .smallbtn,body.light .hitbtn{border-color:rgba(91,33,182,.4)}body.light .item a{color:#0369a1}
body.rail .logo{font-size:0}body.rail .logo i{margin:0}
@media(max-width:900px){#sidebar{visibility:hidden}#sidebar.open{visibility:visible}}
#paletteclose{float:right}
body.light #tabbar{background:rgba(255,255,255,.92)}body.light .tabbtn{color:#5b21b6}body.light .tabbtn.active{color:#fff}
/* mobile-density-v1: owner — displays so big screen crowded. Compact
   type/spacing/hierarchy on phones; tap targets stay >=40px. */
@media(max-width:600px){
 .page{padding:8px 12px 104px}
 nav{margin:6px 8px 0;padding:6px 8px;border-radius:18px}
 .smallbtn{min-height:40px;padding:7px 12px;font-size:13px}
 .hero{padding:12px 0 4px;text-align:left}
 .eyebrow{font-size:11px;padding:4px 10px}
 h1{font-size:28px;line-height:1.08;margin:10px 0 6px;letter-spacing:-.03em}
 .sub{font-size:14.5px;line-height:1.45;margin:0}
 .herojob{margin-top:14px;padding:12px;border-radius:18px}
 .herojob label{font-size:10.5px;letter-spacing:.08em}
 .herojob textarea{font-size:15px;line-height:1.4;padding:10px 12px;height:78px;border-radius:12px}
 .herojob #finishit{min-height:48px;padding:10px 20px;font-size:15px}
 .mini{min-height:40px;padding:6px 12px;font-size:12.5px}
 .arc{gap:6px;margin-top:10px;justify-content:flex-start}
 .arc button{min-height:40px;padding:7px 11px;font-size:12px}
 .herojob .muted{font-size:12px}
 .ctarow{gap:8px;margin-top:14px;justify-content:flex-start}
 .ctarow button{min-height:48px;padding:10px 18px;font-size:15px}
 .proof{gap:8px;margin-top:14px}
 .proof button{flex:1 1 42%;padding:10px}
 .proof b{font-size:18px}.proof span{font-size:10.5px}
 .doors{grid-template-columns:1fr 1fr;gap:8px;margin-top:14px}
 .door{padding:12px;border-radius:16px}
 .door b{font-size:14.5px;margin-bottom:3px}
 .door span{font-size:12.5px;line-height:1.35}
 .door em{font-size:10px;margin-top:6px}
 .card{padding:14px;border-radius:18px}
 .msg{max-width:92%;padding:10px 12px;font-size:14.5px}
 #tabbar{left:8px;right:8px;padding:4px;border-radius:18px}
 .tabbtn{min-height:50px;font-size:10.5px}.tabbtn .ti{font-size:18px}
}
/* compact-chat-v1: owner 08:49 — chat still crowdy, grid taking way more
   space, button text invisible. Inline wrap chips (not full-width bars),
   one scroll row of quick chips, single-row composer, explicit contrast
   both themes. Tap targets stay >=40px, visuals shrink. */
#page-chat{padding:6px 8px 92px}
.card#talk{padding:10px;border-radius:18px}
#talk.fullscreen{padding:8px 8px calc(8px + env(safe-area-inset-bottom))}
.chathead{flex-wrap:nowrap;gap:6px;margin-bottom:6px}
.chathead h2{font-size:12px;letter-spacing:.14em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#ede9fe;min-width:0}
.smallbtn{color:#f5f3ff;background:rgba(139,92,246,.34);border:1px solid rgba(196,181,253,.8);min-height:40px;padding:6px 11px;font-size:12.5px;white-space:nowrap;flex:0 0 auto}
#chat{gap:8px;padding:4px 2px}
.msg{padding:10px 12px}
.suggests{display:flex;flex-direction:row;flex-wrap:wrap;gap:6px;width:auto;max-width:94%;align-self:flex-start;margin:0 0 2px}
.suggest{width:auto;max-width:100%;text-align:left;font-size:13px;font-weight:700;padding:8px 12px;min-height:40px;border-radius:99px;color:#f5f3ff;background:rgba(139,92,246,.40);border:1.5px dashed rgba(221,214,254,.95)}
.suggest.used{color:#ecfccb;background:rgba(101,163,13,.45);border-color:#bef264}
.chips{flex-wrap:nowrap;overflow-x:auto;gap:6px;margin:6px 0;padding-bottom:2px;scrollbar-width:none}
.chips::-webkit-scrollbar{display:none}
.chip{flex:0 0 auto;min-height:40px;padding:7px 11px;font-size:12.5px;color:#f5f3ff;background:rgba(139,92,246,.32);border:1px solid rgba(196,181,253,.75);white-space:nowrap}
.bar{flex-wrap:nowrap;align-items:flex-end;gap:6px}
#q{flex:1 1 auto;min-width:64px;min-height:40px;height:40px;max-height:120px;padding:9px 11px;font-size:15px;border-radius:14px;resize:none}
.vbtn{min-width:40px;min-height:40px;width:40px;height:40px;padding:0;font-size:17px;border-radius:13px;flex:0 0 auto;color:#f5f3ff}
#send{min-height:40px;height:40px;padding:8px 13px;font-size:14px;border-radius:14px;flex:0 0 auto}
.mini{min-height:40px;padding:5px 10px;font-size:12.5px;color:#f5f3ff;background:rgba(139,92,246,.36);border:1px solid rgba(196,181,253,.8)}
details.think{margin-top:8px;padding-top:6px}
details.think summary{min-height:40px;padding:6px 11px;font-size:12.5px;color:#f5f3ff;background:rgba(91,33,182,.6);border:1.5px solid rgba(221,214,254,.9)}
.rowbtns{gap:6px;margin-top:6px}
#talk p.muted{margin:4px 2px 0;font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
body.light .vbtn{color:#312e81;background:#e0e7ff;border-color:#818cf8}
.iconbtn,.hitbtn,.arc button,.proof button,.door,.navbtn{color:#f5f3ff}
.tabbtn{color:#ddd6fe}
body.light .smallbtn,body.light .mini,body.light .chip{color:#312e81;background:#e0e7ff;border-color:#818cf8}
body.light .suggest{color:#312e81;background:#ede9fe;border-color:#7c3aed}
body.light .suggest.used{color:#365314;background:#ecfccb;border-color:#65a30d}
body.light details.think summary{color:#312e81;background:#ede9fe;border-color:#7c3aed}
body.light .chathead h2{color:#5b21b6}
body.light .navbtn,body.light .door,body.light .arc button,body.light .proof button,body.light .hitbtn,body.light .iconbtn{color:#1e1b4b}
body.light .tabbtn{color:#4338ca}
@media(max-width:600px){
 .chathead .smallbtn{font-size:11.5px;padding:6px 8px}
 .chathead h2{display:none}
 .msg{max-width:94%}
 #send{padding:8px 10px}
}

/* grid-proportions-v1: owner 08:59 — keep purple Devon identity/cards/glow,
   fix only grid proportions: oversized/stretched cells, gaps, padding.
   ChatGPT compared for spacing proportions only. Equal auto-fit cells,
   align-items:start (no tall stretch), composer textarea full row with
   controls balanced under it, one-row chip grid, compact foot row. */
.chathead{display:grid;grid-template-columns:auto minmax(0,1fr) auto auto;align-items:center;gap:6px;margin-bottom:8px}
.chathead h2{text-align:center;margin:0}
#chat{gap:10px;padding:8px 2px}
.msg{max-width:min(88%,640px);padding:11px 14px}
.suggests{display:grid;grid-template-columns:repeat(auto-fit,minmax(104px,1fr));gap:6px;width:min(100%,560px);max-width:100%;align-items:start;margin:0}
.suggest{min-height:40px;height:auto;padding:8px 10px;text-align:center;line-height:1.3}
.chips{display:grid;grid-auto-flow:column;grid-auto-columns:max-content;gap:6px;overflow-x:auto;margin:8px 0 0;padding-bottom:2px;scrollbar-width:none}
.chip{min-height:36px;padding:6px 10px;font-size:12px;line-height:1.25;text-align:center}
.bar{display:grid;grid-template-columns:40px 40px 40px 40px minmax(0,1fr) auto;grid-template-areas:"q q q q q q" "attach mic call tts . send";gap:6px;align-items:center;margin-top:8px;padding:8px;border-radius:20px;background:rgba(139,92,246,.12);border:1px solid rgba(196,181,253,.45)}
#q{grid-area:q;width:100%;min-width:0;min-height:44px;height:44px;max-height:120px;padding:10px 12px;border-radius:14px}
#attachbtn{grid-area:attach}#mic{grid-area:mic}#callbtn{grid-area:call}#ttsbtn{grid-area:tts}
#send{grid-area:send;min-height:40px;height:40px;padding:8px 16px}
.vbtn{width:40px;height:40px;min-width:40px;min-height:40px}
.chatfoot{display:grid;grid-template-columns:minmax(0,1fr) auto auto;align-items:center;gap:6px;margin-top:6px}
.chatfoot .muted{margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11.5px}
.chatfoot .mini{min-height:36px;padding:5px 10px;font-size:12px}
.msgactions{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:8px}
.msgactions .mini{min-height:36px;padding:6px 4px;font-size:12px;white-space:nowrap}
details.think summary{min-height:36px;padding:5px 11px}
.doors{grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;align-items:start}
.door{height:auto;padding:14px}
.proof{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;align-items:start}
.proof button{height:auto;padding:12px}
.arc{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:6px;align-items:start}
.arc button{height:auto;min-height:40px;padding:8px 10px}
.setgrid{grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;align-items:start}
body.light .bar{background:rgba(139,92,246,.10);border-color:#a78bfa}
@media(max-width:600px){
 .chathead{grid-template-columns:auto auto auto;justify-content:space-between}
 .msg{max-width:94%}
 .doors{grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:8px}
 .door{padding:12px}
 .proof{grid-template-columns:repeat(auto-fit,minmax(104px,1fr))}
 .arc{grid-template-columns:repeat(auto-fit,minmax(104px,1fr))}
 .bar{grid-template-columns:40px 40px 40px 40px minmax(0,1fr) auto;padding:7px}
}
/* grid-v2: 8px rhythm, measured proportions, no stretched cells */.page{padding:16px}.card{padding:20px;margin-bottom:16px}#page-chat{padding:8px 16px}.chathead{margin-bottom:8px}#chat{gap:16px}.msg.you{margin-top:16px}.bar{border-radius:28px;padding:8px;gap:8px}#q{background:transparent;border:none;box-shadow:none}.bar:focus-within{border-color:#a78bfa;box-shadow:0 0 0 3px rgba(167,139,250,.35)}.chip{max-width:46vw;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-height:40px}.doors,.proof,.arc,.setgrid{align-items:start}.door,.proof button,.arc button{height:auto}.rowbtns{gap:8px}.item{margin:8px 0}@media(max-width:600px){.page{padding:12px 16px 104px}.card{padding:16px}}html[data-boot="chat"] #page-chat{display:block}html[data-boot="chat"] .page:not(#page-chat){display:none}html[data-boot="search"] #page-search{display:block}html[data-boot="search"] .page:not(#page-search){display:none}html[data-boot="artifacts"] #page-artifacts{display:block}html[data-boot="artifacts"] .page:not(#page-artifacts){display:none}html[data-boot="tasks"] #page-tasks{display:block}html[data-boot="tasks"] .page:not(#page-tasks){display:none}html[data-boot="memory"] #page-memory{display:block}html[data-boot="memory"] .page:not(#page-memory){display:none}html[data-boot="notes"] #page-notes{display:block}html[data-boot="notes"] .page:not(#page-notes){display:none}html[data-boot="settings"] #page-settings{display:block}html[data-boot="settings"] .page:not(#page-settings){display:none}html[data-boot="account"] #page-account{display:block}html[data-boot="account"] .page:not(#page-account){display:none}html[data-boot="browser"] #page-browser{display:block}html[data-boot="browser"] .page:not(#page-browser){display:none}.page.active{animation:pagein .16s ease-out}@keyframes pagein{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}@media(prefers-reduced-motion:reduce){.page.active{animation:none}}/* proportions-v1: ChatGPT/Gemini measured, purple Devon kept */#page-chat .card{max-width:768px;margin-left:auto;margin-right:auto}.page .card{max-width:768px}#chat{gap:16px;padding:8px 4px 16px}.msg.you{margin-top:24px}.navbtn{min-height:36px;padding:8px 12px;margin:1px 0;border-radius:10px;font-size:14px}.bar{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.18);border-radius:28px;padding:6px;align-items:flex-end}body.light .bar{background:rgba(255,255,255,.75);border-color:rgba(91,33,182,.25)}#q{background:transparent;border:none;box-shadow:none;padding:10px 8px}#q:focus{outline:none}.bar:focus-within{border-color:#a78bfa;box-shadow:0 0 0 3px rgba(167,139,250,.35)}.chips{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin:8px 0}.chip{flex:0 0 auto;min-height:40px;max-height:46px}@media(max-width:900px){#sidebar{width:min(80vw,300px)}.navbtn{min-height:44px}.page{padding-left:16px;padding-right:16px}}
/* dx-di-v1 */
.skiplink{position:absolute;left:-999px;top:8px;z-index:99;background:#1e1038;color:#ede9fe;padding:12px 18px;border-radius:12px;font-weight:800}
.skiplink:focus{left:8px}
.devgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;align-items:start;margin:12px 0}
.devstat{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);border-radius:16px;padding:14px}
.devstat b{display:block;font-size:24px}.devstat span{font-size:12px;color:#c4b5fd;text-transform:uppercase;letter-spacing:.08em}
body.light .devstat{background:rgba(255,255,255,.85)}body.light .devstat span{color:#5b21b6}
pre.code{background:rgba(10,6,24,.65);border:1px solid rgba(255,255,255,.16);border-radius:14px;padding:14px;overflow-x:auto;font-size:13px;line-height:1.55;color:#ddd6fe;white-space:pre}
body.light pre.code{background:#1e1b4b;color:#ede9fe}
.swatch{display:inline-block;width:22px;height:22px;border-radius:7px;border:1px solid rgba(255,255,255,.35);vertical-align:middle;margin-right:8px}
[dir="rtl"] .navbtn{text-align:right}[dir="rtl"] .you{align-self:flex-start}[dir="rtl"] .devon{align-self:flex-end}
html[data-boot="files"] #page-files,html[data-boot="schedules"] #page-schedules,html[data-boot="goals"] #page-goals,html[data-boot="calendar"] #page-calendar,html[data-boot="activity"] #page-activity,html[data-boot="connectors"] #page-connectors{display:block}/* light-aurora-v1: owner hates black backgrounds. Default light aurora,
   dark = deep violet ink never pure black, purple identity kept.
   Suggestion chips proper pills, never ovals. */
body{background:#f5f3ff;color:#1e1b4b}
body .aurora{background:radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.38),transparent 60%),radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.30),transparent 60%),radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.28),transparent 60%),radial-gradient(500px 400px at 90% 80%,rgba(163,230,53,.22),transparent 60%),#f5f3ff}
body.midnight{background:#241243;color:#f5f3ff}
body.midnight .aurora{background:radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.55),transparent 60%),radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.42),transparent 60%),radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.32),transparent 60%),#241243}
body.light #sidebar{background:rgba(255,255,255,.94);border-right-color:rgba(91,33,182,.18)}
body.midnight #sidebar{background:rgba(36,18,67,.94)}
body.light nav,body.light .card{background:rgba(255,255,255,.88);border-color:rgba(91,33,182,.18);color:#1e1b4b}
body.light .bar{background:rgba(255,255,255,.92);border-color:#a78bfa}
body.light #q{background:transparent;color:#1e1b4b}
body.light .herojob textarea,body.light input,body.light select,body.light textarea{background:#fff;color:#1e1b4b;border-color:rgba(91,33,182,.3)}
body.light .devon{background:#fff;color:#1e1b4b;border-color:rgba(91,33,182,.16)}
body.light .door,body.light .proof button,body.light .arc button{background:rgba(255,255,255,.88);color:#1e1b4b;border-color:rgba(91,33,182,.22)}
body.light .door span{color:#312e81}body.light .door em,body.light .card h2{color:#6d28d9}
body.light h1,body.light .logo,body.light .chathead h2{color:#1e1b4b}
body.light .sub,body.light .muted,body.light .navhead{color:#5b21b6}
body.light #tabbar{background:rgba(255,255,255,.94)}
body.light #talk.fullscreen,body.light #talk:fullscreen{background:#f5f3ff}
body.midnight #talk.fullscreen,body.midnight #talk:fullscreen{background:#241243}
body.light .thinkbody,body.light .jobplan{background:#ede9fe;color:#312e81}
.suggests{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;width:min(100%,560px);max-width:100%;align-items:start;margin:0}
.suggest-text{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.suggest{display:block;border-radius:20px;min-height:44px;height:64px;max-height:64px;padding:10px 14px;font-size:12.5px;text-align:left;line-height:1.35;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;align-self:start}
.genimg{max-width:100%;border-radius:14px;display:block;margin:8px 0}
#page-office .card{max-width:1080px}#office-wrap{position:relative;border-radius:20px;overflow:hidden;background:linear-gradient(180deg,#eef2ff,#f5f3ff);border:1px solid rgba(91,33,182,.22)}#office-canvas{display:block;width:100%;height:min(62vh,560px);min-height:340px;touch-action:none;cursor:grab}#office-joy{position:absolute;left:16px;bottom:16px;width:104px;height:104px;border-radius:50%;background:rgba(255,255,255,.55);border:2px solid rgba(124,58,237,.45);touch-action:none}#office-knob{position:absolute;left:50%;top:50%;width:44px;height:44px;margin:-22px;border-radius:50%;background:linear-gradient(135deg,#8b5cf6,#ec4899);box-shadow:0 4px 14px rgba(124,58,237,.4)}#office-desks{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
</style></head><body class="light aurora-theme">
<div class="aurora"></div><div class="gridbg"></div>
<aside id="sidebar" aria-label="Devon navigation">
<button class="navbtn" data-page="landing" type="button"><span class="logo"><i></i>DEVON</span></button>
<button class="smallbtn" id="railbtn" type="button" aria-label="Collapse navigation" aria-expanded="true">⇤</button>
<div class="navscroll">
<button class="navbtn primary" id="nav-new" type="button">＋ <span class="nl">New chat</span></button>
<button class="navbtn" data-page="chat" type="button">💬 <span class="nl">Chat</span></button>
<button class="navbtn" id="nav-search" type="button">⌕ <span class="nl">Search everything</span></button>
<div class="navhead">My chats</div>
<aside id="chatside" aria-label="Your chats"></aside>
<div class="navhead">Doors — tap to run</div>
<button class="navbtn" data-door="Do my day: plan my tomorrow around my commitments, deep work and rest, use what you know about me" type="button">🌅 <span class="nl">Do my day</span></button>
<button class="navbtn" data-door="Life ops: brief me, weather where I live, top news, my open tasks and reminders in one finished plan" type="button">🧩 <span class="nl">Life ops</span></button>
<button class="navbtn" data-door="Research desk: pick a topic from what you know about me, gather live evidence, and brief me with unknowns named" type="button">🔎 <span class="nl">Research desk</span></button>
<button class="navbtn" data-door="Money desk: help me save up for a goal in 30 days — use my wallet, show the arithmetic and my first moves" type="button">💰 <span class="nl">Money desk</span></button>
<button class="navbtn" data-door="Health &amp; study: build me a study day with breaks, movement that fits the weather, and a wind-down" type="button">🌿 <span class="nl">Health &amp; study</span></button>
<button class="navbtn" data-door="Create studio: turn my notes and todays news into 3 post angles with hooks and a caption draft" type="button">🎨 <span class="nl">Create studio</span></button>
<button class="navbtn" data-door="Repo rescue: check my repos and open issues, plan my next ship, and save the plan" type="button">🛠 <span class="nl">Repo rescue</span></button>
<button class="navbtn" data-door="Memory vault: audit what you know about me, what changed, and what I should teach you next" type="button">🧠 <span class="nl">Memory vault</span></button>
<div class="navhead">Your home</div>
<button class="navbtn" data-page="artifacts" type="button">🗂 <span class="nl">Artifacts</span></button>
<button class="navbtn" data-page="tasks" type="button">✔ <span class="nl">Tasks &amp; reminders</span></button>
<button class="navbtn" data-page="memory" type="button">🧠 <span class="nl">Memory &amp; journal</span></button>
<button class="navbtn" data-page="notes" type="button">📝 <span class="nl">Notes</span></button>
<button class="navbtn" data-page="files" type="button">📁 <span class="nl">Files</span></button>
<button class="navbtn" data-page="schedules" type="button">🔁 <span class="nl">Schedules</span></button>
<button class="navbtn" data-page="goals" type="button">🎯 <span class="nl">Goals</span></button>
<button class="navbtn" data-page="calendar" type="button">📅 <span class="nl">Calendar</span></button>
<button class="navbtn" data-page="activity" type="button">🧾 <span class="nl">Activity</span></button>
<button class="navbtn" data-page="connectors" type="button">🔌 <span class="nl">Connectors</span></button>
<button class="navbtn" data-page="media" type="button">🎬 <span class="nl">Media studio</span></button>
<button class="navbtn" data-page="office" type="button">🏢 <span class="nl">3D office</span></button>
<button class="navbtn" data-page="browser" type="button">🌐 <span class="nl">Devon browser</span></button>
<button class="navbtn" data-page="developer" type="button">🧑‍💻 <span class="nl">Developer</span></button>
<button class="navbtn" data-page="settings" type="button">⚙ <span class="nl">Settings</span></button>
<button class="navbtn" data-page="account" type="button">👤 <span class="nl">Account</span></button>
<button class="navbtn" data-page="support" type="button">🛟 <span class="nl">Support</span></button>
</div>
<div id="navfoot">
<div class="muted" id="nav-account" style="padding:4px 8px">Guest</div>
<button class="navbtn" id="nav-call" type="button">📞 <span class="nl">Voice call</span></button>
</div>
</aside>
<div id="scrim" aria-hidden="true"></div>
<a class="skiplink" href="#main">Skip to content</a><div class="wrap" id="main"><div id="offline" role="alert">You are offline — drafts are kept here; Devon will answer when you reconnect.</div>
<nav><button class="smallbtn" id="menubtn" type="button" aria-label="Open navigation" aria-expanded="false" aria-controls="sidebar">☰</button>
<button class="smallbtn" id="backbtn" type="button" hidden>← Landing</button>
<span id="crumb"><span class="logo"><i></i>DEVON</span><span class="sep">/</span><span id="crumbpage">Home</span></span><span class="live" id="brainpill">waking…</span>
<span><button class="smallbtn" id="installbtn" type="button" hidden>Install app</button>
<button class="smallbtn" id="searchbtn" type="button">⌕ Search <span class="kbd">Ctrl K</span></button>
<button class="smallbtn" id="accountbtn" type="button">👤 Account</button></span></nav>
<div class="pages">
<section class="page active" id="page-landing">
<header class="hero">
<span class="eyebrow">Fly Hack-mas · a personal agent that lives here</span>
<h1>Not just coding.<br><span class="grad">Devon does your day.</span></h1>
<p class="sub">Give her a messy job. She gathers real evidence first — weather, news,
GitHub, your memory and tasks — plans with a live brain, saves the plan to your
home, and hands you tappable next steps. Talk, type, or call.</p>
<form class="herojob" id="heroform"><label for="herojob">Give her a messy job — finished in one run</label>
<textarea id="herojob" rows="3" maxlength="2000">Do my day: plan my tomorrow around deep work, errands and rest — use what you know about me, check the weather and news, save the plan and give me my first moves</textarea>
<div class="rowbtns"><button id="finishit" type="submit">Finish it →</button>
<button class="mini" type="button" onclick="heroExample(this)" data-hero="Research desk: brief me on one live topic with sources and unknowns named, save it">Research brief</button>
<button class="mini" type="button" onclick="heroExample(this)" data-hero="Money desk: help me save up for a goal in 30 days — show the arithmetic and my first moves">Save-up plan</button>
<button class="mini" type="button" onclick="heroExample(this)" data-hero="task: convert 84 kg to lb, save the answer as a note, and tell me what tool you used">Unpredicted task</button></div>
<p class="muted" style="margin:14px 2px 6px"><b>60-second judge run</b> — tap each beat; progress is earned from your real state, nothing seeded.</p>
<div class="arc" id="judgerun" aria-label="Judge first-run progress"></div>
<div class="rowbtns"><button class="mini" type="button" id="sharedemo">↗ Share demo</button><button class="mini" type="button" id="exportdemo">⬇ Export demo</button></div>
<p class="muted" id="demobanner" hidden>Demo mode (?demo=1): owner key ignored (not deleted); any account session is orphaned, not purged. <button class="mini" type="button" id="demoreset">Reset my demo</button></p>
<p class="muted" style="margin:10px 2px 0">Real evidence first, then a saved artifact + a receipt you can verify. Wallet coins are seeded play credits, not money.</p></form>
<div class="ctarow"><button id="startchat" type="button">Start chat →</button>
<button class="smallbtn" id="startcall" type="button">📞 Voice call</button>
<button class="smallbtn" id="startaccount" type="button">Create account</button></div>
<div class="proof">
<button type="button" data-page="chat"><b id="proof-chats">–</b><span>your chats</span></button>
<button type="button" data-page="artifacts"><b id="proof-artifacts">–</b><span>artifacts saved</span></button>
<button type="button" data-page="tasks"><b id="proof-tasks">–</b><span>open tasks</span></button>
<button type="button" data-page="memory"><b id="proof-facts">–</b><span>things remembered</span></button>
</div>
<div class="doors">
<button class="door d-day" onclick="send('Do my day: plan my tomorrow around my commitments, deep work and rest, use what you know about me')"><b>🌅 Do my day</b><span>Timed sequence for today &amp; tomorrow</span><em>memory · tasks · weather · news</em></button>
<button class="door d-life" onclick="send('Life ops: brief me, weather where I live, top news, my open tasks and reminders in one finished plan')"><b>🧩 Life ops</b><span>Errands, brief, weather — nothing dangling</span><em>weather · news · reminders</em></button>
<button class="door d-research" onclick="send('Research desk: pick a topic from what you know about me, gather live evidence, and brief me with unknowns named')"><b>🔎 Research desk</b><span>Sourced mini-brief, unknowns named</span><em>Hacker News · Wikipedia · live</em></button>
<button class="door d-money" onclick="send('Money desk: help me save up for a goal in 30 days — use my wallet, show the arithmetic and my first moves')"><b>💰 Money desk</b><span>Goal → gap → per-day plan, math shown</span><em>wallet · calc · daily quests</em></button>
<button class="door d-health" onclick="send('Health & study: build me a study day with breaks, movement that fits the weather, and a wind-down')"><b>🌿 Health &amp; study</b><span>Study blocks, movement, sleep — realistic</span><em>weather · journal · tasks</em></button>
<button class="door d-create" onclick="send('Create studio: turn my notes and todays news into 3 post angles with hooks and a caption draft')"><b>🎨 Create studio</b><span>Hooks, outline, caption, checklist</span><em>notes · journal · news</em></button>
<button class="door d-repo" onclick="send('Repo rescue: check my repos and open issues, plan my next ship, and save the plan')"><b>🛠 Repo rescue</b><span>GitHub evidence → sequenced ship plan</span><em>GitHub connector · issues</em></button>
<button class="door d-memory" onclick="send('Memory vault: audit what you know about me, what changed, and what I should teach you next')"><b>🧠 Memory vault</b><span>What she knows, changed, and lacks</span><em>provenance memory · on disk</em></button>
</div>
<p class="muted" style="margin-top:18px">Every door runs live and saves its plan.
<a href="https://github.com/Oluwacutyp/devon-canary" target="_blank" rel="noopener" style="display:inline-block;padding:12px 4px">Code on GitHub</a></p>
</header>
<section class="card"><h2>Judge sabotage — try to break her</h2>
<p class="muted">Devon seals an artifact, you sabotage it, she catches + repairs + re-executes.</p>
<div class="bar"><input id="jcontent" value="judge artifact alpha beta" style="flex:1 1 140px" aria-label="Artifact content">
<select id="jmode" aria-label="Sabotage mode" style="font:inherit;padding:12px;border-radius:14px;background:rgba(10,6,24,.55);color:#fff;border:1px solid rgba(255,255,255,.18)">
<option>flip_byte</option><option>truncate</option><option>swap</option><option>delete</option>
<option>forge_manifest</option><option>replay_receipt</option><option>tamper_vault</option></select>
<button id="judgebtn" type="button">Sabotage</button></div><div id="jout" class="muted" style="margin-top:10px"></div></section>
</section>
<section class="page" id="page-chat">
<section class="card" id="talk">
<div class="chathead"><button id="chatsbtn" class="smallbtn" type="button" aria-label="Open your chats">☰ Chats</button>
<h2>Talk to Devon</h2><button id="fullbtn" class="smallbtn" type="button" aria-pressed="false" aria-label="Fullscreen chat">⛶ Fullscreen</button><button id="newchat" class="smallbtn" type="button">+ New chat</button></div>
<div class="chatwrap"><div class="chatmain">
<div id="chat" role="log" aria-live="polite" aria-label="Conversation with Devon"></div>
<button id="newmsg" class="smallbtn" type="button" hidden>↓ New messages</button>
<div class="chips" id="chips"></div>
<div class="bar">
<textarea id="q" rows="1" maxlength="2000" placeholder="Message…" aria-label="Message Devon"></textarea>
<input id="attach" type="file" accept=".txt,.md,.csv,.json,text/plain" hidden>
<button id="attachbtn" class="vbtn" type="button" title="Attach a text file" aria-label="Attach a text file">📎</button>
<button id="mic" class="vbtn" type="button" title="Voice note" aria-label="Record a voice note">🎙</button>
<button id="callbtn" class="vbtn" type="button" title="Voice call with Devon" aria-label="Start a voice call with Devon">📞</button>
<button id="ttsbtn" class="vbtn on" type="button" title="Devon speaks replies" aria-label="Toggle spoken replies">🔊</button>
<button id="send" type="button">Send →</button>
</div>
<div class="chatfoot"><p class="muted"><span id="brain"></span> · <span id="qcount">0/2000</span></p>
<button class="mini" id="exportchat" type="button">Export (.md)</button>
<button class="mini" id="clearbtn" type="button">Clear draft</button></div>
</div></div>
</section>
</section>
<section class="page" id="page-search"><section class="card"><h2>Search everything</h2>
<input class="searchbox" id="globalsearch" placeholder="Chats, artifacts, tasks, memory… (Ctrl+K)" aria-label="Search everything">
<div id="searchhits"><div class="item muted">Type at least 2 characters — tap a hit to open it.</div></div></section></section>
<section class="page" id="page-artifacts"><section class="card"><h2>Artifacts</h2>
<input class="searchbox" id="artsearch" placeholder="Search artifacts…" aria-label="Search artifacts">
<div id="artifacts"></div><div id="jobs"></div></section></section>
<section class="page" id="page-tasks"><section class="card"><h2>Tasks &amp; reminders</h2><div id="tasks"></div></section>
<section class="card"><h2>Wallet</h2><div class="big" id="wallet">🪙 — coins</div>
<div class="rowbtns"><button class="mini" id="gamebtn" type="button">🎮 Arcade · daily quests</button>
<button class="mini" id="imagebtn" type="button">🎨 Generate image (free)</button></div><div id="gamestate" class="muted"></div></section></section>
<section class="page" id="page-memory"><section class="card"><h2>What Devon remembers</h2><div id="facts"></div>
<div class="rowbtns"><input id="newfact" placeholder="Teach Devon a fact…" style="flex:1;padding:10px" aria-label="Teach Devon a fact">
<button class="mini" id="addfact" type="button">Remember</button></div></section>
<section class="card"><h2>Journal</h2><div id="journal"></div>
<div class="rowbtns"><input id="newjournal" placeholder="Journal entry…" style="flex:1;padding:10px" aria-label="Journal entry">
<button class="mini" id="addjournal" type="button">Add entry</button></div></section></section>
<section class="page" id="page-notes"><section class="card"><h2>Notes</h2><div id="notes"></div>
<div class="rowbtns"><input id="newnote" placeholder="Write a note…" style="flex:1;padding:10px" aria-label="Write a note">
<button class="mini" id="addnote" type="button">Add note</button></div></section></section>
<section class="page" id="page-browser"><section class="card"><h2>🌐 Devon's own browser</h2><p class="muted">Her own profile on the Sprite — cookies and history are hers, never yours. She refuses private addresses and password forms.</p><div class="bar"><input id="browser-url" placeholder="example.com" aria-label="URL for Devon to open" style="flex:1"><button id="browser-go" type="button">Open →</button></div><div class="rowbtns"><button class="mini" id="browser-history" type="button">History</button><button class="mini" id="browser-clear" type="button">Clear her profile</button></div><div id="browserout"><p class="muted">Give Devon a URL — she opens it, reads it, follows links and submits safe forms.</p></div></section></section>
<section class="page" id="page-support"><section class="card"><h2>🛟 Support — report a bug or suggest</h2>
<p class="muted">Instant diagnosis first, ticket tracked here, replies land in your notifications. Page, build and device context attach automatically. Works offline — reports queue and send on reconnect.</p>
<div class="bar" style="display:grid;grid-template-columns:minmax(120px,auto) 1fr;gap:8px"><select id="support-cat" style="min-height:44px" aria-label="Category"><option value="">Auto-detect</option><option value="bug">Bug</option><option value="suggestion">Suggestion</option><option value="question">Question</option><option value="account">Account</option><option value="other">Other</option></select>
<input id="support-title" placeholder="Short title…" style="width:100%;min-height:44px" aria-label="Title"></div>
<textarea id="support-body" rows="4" placeholder="What happened? Steps to reproduce, or the idea…" style="width:100%" aria-label="Details"></textarea>
<div class="rowbtns"><label class="mini">📎 Screenshot <input id="support-screenshot" type="file" accept="image/*" hidden></label><span class="muted" id="support-shot-name"></span>
<button class="mini" id="support-send" type="button">Send report</button>
<button class="mini" id="support-refresh" type="button">My tickets</button>
<button class="mini" id="support-admin" type="button">Admin triage (owner)</button></div>
<div id="support-out"><p class="muted">No tickets loaded yet.</p></div></section></section>
<section class="page" id="page-files"><section class="card"><h2>📁 Files library</h2>
<p class="muted">Your files, per account. Upload, search, download, or attach one to chat work — Devon can read it in tasks.</p>
<input class="searchbox" id="filesearch" placeholder="Search files…" aria-label="Search files">
<div class="rowbtns"><input id="fileup" type="file" aria-label="Upload a file"><button class="mini" id="fileupbtn" type="button">Upload</button></div>
<div id="fileslist"></div></section></section>
<section class="page" id="page-schedules"><section class="card"><h2>🔁 Schedules</h2>
<p class="muted">Notify reminds you. Job runs Devon herself — artifact saved, push when finished.</p>
<div class="setgrid"><label>What<input id="sched-text" placeholder="Do my day / task: … / drink water"></label>
<label>Cadence<select id="sched-cadence"><option value="daily">Daily</option><option value="weekdays">Weekdays</option><option value="weekly">Weekly</option></select></label>
<label>Time<input id="sched-at" type="time" value="09:00"></label>
<label>Kind<select id="sched-kind"><option value="notify">Notify me</option><option value="job">Run as job</option></select></label></div>
<div class="rowbtns"><button class="mini" id="sched-add" type="button">Add schedule</button></div>
<div id="scheduleslist"></div></section></section>
<section class="page" id="page-goals"><section class="card"><h2>🎯 Goals</h2>
<div class="setgrid"><label>Goal<input id="goal-text" placeholder="Ship Devon"></label>
<label>Target<input id="goal-target" type="number" min="1" value="10"></label>
<label>Unit<input id="goal-unit" placeholder="releases"></label></div>
<div class="rowbtns"><button class="mini" id="goal-add" type="button">Add goal</button></div>
<div id="goalslist"></div></section></section>
<section class="page" id="page-calendar"><section class="card"><h2>📅 Calendar</h2>
<div class="setgrid"><label>Event<input id="cal-text" placeholder="Demo day"></label>
<label>Start<input id="cal-start" type="datetime-local"></label>
<label>Place<input id="cal-place" placeholder="Online"></label></div>
<div class="rowbtns"><button class="mini" id="cal-add" type="button">Add event</button>
<button class="mini" id="cal-ics" type="button">Download .ics</button></div>
<div id="calendarlist"></div></section></section>
<section class="page" id="page-activity"><section class="card"><h2>🧾 Activity</h2>
<p class="muted">Everything Devon did in your home — schedules, jobs, files, connectors, goals.</p>
<div id="activitylist"></div></section></section>
<section class="page" id="page-connectors"><section class="card"><h2>🔌 Your connectors</h2>
<p class="muted">Connect your own API. Keys are vaulted server-side, masked here, never shown again. Devon can call it in tasks: “task: use myapi /data”.</p>
<div class="setgrid"><label>Name<input id="conn-name" placeholder="myapi"></label>
<label>Base URL<input id="conn-base" placeholder="https://api.example.com/v1"></label>
<label>Auth header<input id="conn-header" value="Authorization"></label>
<label>Key / token<input id="conn-value" type="password" autocomplete="off" placeholder="paste once — vaulted"></label>
<label>Test path<input id="conn-test" value="/"></label></div>
<div class="rowbtns"><button class="mini" id="conn-add" type="button">Add connector</button></div>
<div id="connectorslist"></div>
<p class="muted">Telegram + GitHub live in Settings → Connectors.</p></section></section>
<section class="page" id="page-media"><section class="card"><h2>🎬 Media studio</h2>
<p class="muted">Video, music, voice, image edits and transcription — free ladder, honest fallbacks labelled. Nothing here needs a key.</p>
<div class="setgrid"><label>Prompt<input id="media-prompt" placeholder="a purple robot waving / lofi beat / hello in spanish"></label>
<label>Kind<select id="media-kind"><option value="video">🎬 Video</option><option value="music">🎵 Music</option><option value="voice">🗣 Voice</option><option value="image-edit">🖼 Edit last image</option></select></label></div>
<div class="rowbtns"><button class="mini" id="media-go" type="button">Generate</button></div>
<p class="muted" id="media-msg"></p>
<h3>🎙 Transcribe audio</h3>
<div class="rowbtns"><input id="media-audio" type="file" accept="audio/*" aria-label="Upload audio to transcribe"><button class="mini" id="media-transcribe" type="button">Transcribe</button></div>
<div id="media-out"></div>
<h3>Gallery</h3><div id="medialist"></div></section></section>
<section class="page" id="page-office"><section class="card"><h2>🏢 3D agent office</h2><p class="muted" id="office-status">Loading live status…</p><div id="office-wrap"><canvas id="office-canvas" aria-label="3D office: desks for Devon, Vrede, Anu, Merlin and striker"></canvas><div id="office-joy" aria-label="Walk joystick"><div id="office-knob"></div></div></div><div class="rowbtns"><button class="mini" id="office-mode" type="button">🚶 Walk (WASD / joystick)</button></div><p class="muted" id="office-note">Orbit: drag to look around, scroll to zoom, tap a desk to open it. Screens show real jobs, tasks and activity from your home.</p><div id="office-desks"></div></section></section>
<section class="page" id="page-settings"><section class="card"><h2>Settings</h2><div id="settings"></div></section><section class="card"><h2>📱 Phone permissions &amp; background</h2><div id="perms"><p class="muted">Checking this phone…</p></div></section><section class="card"><h2>🔌 Connectors</h2><div id="connectors"><p class="muted">Loading…</p></div></section></section>
<section class="page" id="page-developer"><section class="card"><h2>🧑‍💻 Developer — API, webhooks, insights</h2>
<p class="muted">Your keys call your Devon from anywhere. Raw key shown once; only its hash is stored. Webhooks are HMAC-signed. Docs below are generated from the live tool registry.</p>
<div id="devout"><p class="muted">Loading your developer home…</p></div></section></section>
<section class="page" id="page-account"><section class="card"><h2>Account</h2>
<div class="acct" id="acct"></div><div id="devices"></div>
<p class="muted">Guest home, chats, memory and artifacts migrate into your account when you register — nothing is lost.</p>
</section></section>
</div>
</div>
<nav id="tabbar" aria-label="Primary">
<button class="tabbtn" data-tab="landing" type="button"><span class="ti">⌂</span>Home</button>
<button class="tabbtn" data-tab="chat" type="button"><span class="ti">💬</span>Chat</button>
<button class="tabbtn" data-tab="search" type="button"><span class="ti">⌕</span>Search</button>
<button class="tabbtn" data-tab="tasks" type="button"><span class="ti">✔</span>Tasks</button>
<button class="tabbtn" id="tab-more" type="button" aria-expanded="false" aria-controls="sidebar"><span class="ti">☰</span>More</button>
</nav>
<div class="modal" id="palette" role="dialog" aria-label="Search everything">
<section class="card palettecard"><button class="smallbtn" id="paletteclose" type="button" aria-label="Close search">✕</button><input id="paletteq" placeholder="Search chats, artifacts, tasks, memory…" aria-label="Search everything">
<div id="palettehits"><div class="item muted">Type at least 2 characters — tap a hit to open it. Esc closes.</div></div></section></div>
<div class="modal" id="onboard" role="dialog" aria-label="Make Devon yours">
<section class="card modalcard"><h2>Make Devon yours in 20 seconds</h2>
<p class="muted">Name, city and timezone make briefs, weather and plans land right. Guest is fine — create an account later and this home travels with you.</p>
<div class="setgrid"><label>Your name<input id="ob-name" autocomplete="name"></label>
<label>Country / nation<select id="ob-country"><option value="">Detecting…</option></select></label>
<label>State / region<select id="ob-state"><option value="">Choose state…</option></select></label>
<label>City<input id="ob-city" placeholder="Your city"></label>
<label>Timezone<select id="ob-tz"><option value="">Choose timezone…</option></select></label>
<label>Language<select id="ob-lang"><option value="">Choose language…</option></select></label></div>
<p class="muted" id="ob-detectmsg">Detecting country, state, city and timezone from your connection…</p>
<div class="rowbtns"><button class="smallbtn" id="ob-save" type="button">Save &amp; start</button>
<button class="smallbtn" id="ob-skip" type="button">Skip for now</button></div></section></div>
<div id="toast" role="status" aria-live="polite"></div>
<div id="call" role="dialog" aria-label="Voice call with Devon"><div class="callcard">
<div class="callava" id="callava">🥷🏼</div>
<h2 style="margin:0">Devon</h2>
<div id="callstatus">Connecting…</div>
<div id="callsub">Talk naturally. Devon listens, thinks, and answers out loud.</div>
<div class="callbtns">
<button id="callmute" type="button" aria-label="Mute">🎙</button>
<button id="callend" type="button" aria-label="End call">📞</button>
</div></div></div>
<script>
const esc=s=>String(s??"").replace(/[&<>\"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let _compEndAt=0,_compEndWall=0,_compEndTarget=null,_compEndId="",_compEndSig="";const _imeSpent=new WeakMap();let _compGen=0;
const _imeSig=t=>t?[t.tagName||"",t.type||"",t.name||"",t.placeholder||"",t.getAttribute?t.getAttribute("aria-label")||"":""].join("|"):"";
const _imeMemo=new WeakMap();
const _imeSame=t=>{if(!t||!_compEndTarget)return false;if(t===_compEndTarget)return true;
 const detached=!document.contains||!document.contains(_compEndTarget);if(!detached)return false;
 const strong=_compEndSig.split("|").slice(2).join("");
 return _compEndId?t.id===_compEndId&&(!strong||_imeSig(t)===_compEndSig):!!strong&&_imeSig(t)===_compEndSig};
const imeKey=(e,now)=>{if(!e)return false;if(_imeMemo.has(e))return _imeMemo.get(e);
 let r=!!(e.isComposing||e.keyCode===229);
 if(r&&(e.key==="Enter"||e.key==="Escape")){
  if(!_compEndTarget||e.target===_compEndTarget){_compEndTarget=null;_compEndId="";_compEndSig=""}
  else if(_imeSame(e.target))_imeSpent.set(e.target,_compGen)}
 if(!r&&(e.key==="Enter"||e.key==="Escape")&&_compEndTarget){
  const d=now!==undefined?now-_compEndAt
   :(e.timeStamp&&_compEndAt?e.timeStamp-_compEndAt:Date.now()-_compEndWall);
  const same=_imeSame(e.target);
  if(same&&d>=0&&d<=50&&!(e.target&&_imeSpent.get(e.target)===_compGen)){r=true;
   if(e.target===_compEndTarget){_compEndTarget=null;_compEndId="";_compEndSig=""}
   else if(e.target)_imeSpent.set(e.target,_compGen)}}
 _imeMemo.set(e,r);return r};
const ambigErr=e=>!!e&&(/took too long/.test(e.message||"")||e.name==="TypeError"||e.name==="AbortError"||e.name==="SyntaxError"||/failed to fetch|network|load failed/i.test(e.message||""));
const awayWatch=btn=>{let away=false,lastOther=null;const foc=t=>{if(!t)return null;let c=null;if(t.closest)c=t.closest("button,a,input,textarea,select,summary,[tabindex]");if(!c&&(/^(BUTTON|A|INPUT|TEXTAREA|SELECT|SUMMARY)$/.test(t.tagName||"")||(typeof t.tabIndex==="number"&&t.tabIndex>=0)||(t.dataset&&["artpin","artdel","artren","artdl","artcont","artclose","artid"].some(k=>t.dataset[k]))))c=t;if(!c)return null;if(c.disabled)return null;if(c.tagName==="A"&&!c.getAttribute?.("href")&&!c.href&&!(typeof c.tabIndex==="number"&&c.tabIndex>=0))return null;if(c.tagName==="INPUT"&&c.type==="hidden")return null;return c};const h=e=>{let back=e.target===btn||(btn.contains&&e.target&&btn.contains(e.target));if(!back&&e.clientX!==undefined&&btn.getBoundingClientRect){const r=btn.getBoundingClientRect();back=r.width>0&&r.height>0&&e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom&&e.target&&e.target.contains&&e.target.contains(btn)}away=!back;if(away){const f=foc(e.target);if(f)lastOther=f}else lastOther=null};const sc=e=>{if(e&&e.clientX!==undefined&&btn.getBoundingClientRect){const r=btn.getBoundingClientRect();if(r.width>0&&r.height>0&&e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom)return}away=true};const kh=e=>{const t=e.target,body=t===document.body||t===document.documentElement,edit=t&&(/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName||"")||t.isContentEditable);const other=t&&t!==btn&&!(btn.contains&&btn.contains(t));const txt=t&&(t.tagName==="TEXTAREA"||t.isContentEditable||(t.tagName==="INPUT"&&!["checkbox","radio","file","color","button","submit","reset","image","range","hidden"].includes(t.type)));const act=other&&!txt&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!imeKey(e)&&e.keyCode!==229&&[" ","Spacebar","Enter"].includes(e.key)&&foc(t);const ctl=other&&!t.disabled&&(t.tagName==="SELECT"||(t.tagName==="INPUT"&&["range","radio","checkbox","number","date","datetime-local","month","week","time"].includes(t.type)))&&["ArrowUp","ArrowDown","ArrowLeft","ArrowRight","Home","End","PageUp","PageDown"].includes(e.key);if(act||ctl){away=true;const f=foc(t);if(f)lastOther=f}else if((body&&["PageUp","PageDown","Home","End","ArrowUp","ArrowDown"," "].includes(e.key))||(!edit&&["PageUp","PageDown","Home","End","ArrowUp","ArrowDown","ArrowLeft","ArrowRight"].includes(e.key)))away=true};document.addEventListener("pointerdown",h,true);document.addEventListener("focusin",h,true);document.addEventListener("wheel",sc,{capture:true,passive:true});document.addEventListener("touchmove",sc,{capture:true,passive:true});document.addEventListener("keydown",kh,true);return{get away(){return away},get lastOther(){return lastOther},stop:()=>{document.removeEventListener("pointerdown",h,true);document.removeEventListener("focusin",h,true);document.removeEventListener("wheel",sc,true);document.removeEventListener("touchmove",sc,true);document.removeEventListener("keydown",kh,true)}}};
document.addEventListener("compositionend",e=>{_compEndAt=e.timeStamp||0;_compEndWall=Date.now();_compEndTarget=e.target;_compEndId=(e.target&&e.target.id)||"";_compEndSig=_imeSig(e.target);_compGen++},true);
document.addEventListener("keydown",e=>{if(_imeSame(e.target)&&!e.isComposing&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&((e.key&&[...e.key].length===1)||e.key==="Backspace"||e.key==="Delete")){_compEndTarget=null;_compEndId="";_compEndSig=""}},true);
const normTitle=t=>[...String(t||"").replace(/[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\u001c-\u001f\u0085]+/g," ").replace(/^ +| +$/g,"")].slice(0,90).join("");
let sid=localStorage.getItem("devon-auth")||localStorage.getItem("devon-sid")||"";
let threadFilter="";let lastState=null;let activeChat=localStorage.getItem("devon-chat")||"",account=null,_acctGen=0,_lastAuthAction="",_homeId="",_scope="",_scopeId="";
const acctRel=(name0,sid0,home0,scope0,scopeId0)=>scopeId0&&scopeId0!==_scopeId?"changed":scope0&&scope0!==_scope?"changed":home0?(_homeId&&home0===_homeId?"same":"changed"):account===name0&&sid===sid0?"same":"changed";
const origHome=name0=>name0?"the original account":"your original guest home";
let curPage="landing";let chatPinned=true;
const PAGE_TITLES={landing:"Home",chat:"Chat",search:"Search",artifacts:"Artifacts",
 tasks:"Tasks & reminders",memory:"Memory & journal",notes:"Notes",settings:"Settings",account:"Account",browser:"Devon browser",support:"Support",files:"Files",schedules:"Schedules",goals:"Goals",calendar:"Calendar",activity:"Activity",connectors:"Connectors",media:"Media studio",office:"3D office"};
let lastFocus=null;
function closeDrawer(){const wasOpen=document.getElementById("sidebar").classList.contains("open");
 document.getElementById("sidebar").classList.remove("open");
 document.getElementById("scrim").classList.remove("show");
 document.getElementById("menubtn").setAttribute("aria-expanded","false");
 const tm=document.getElementById("tab-more");if(tm)tm.setAttribute("aria-expanded","false");
 if(wasOpen&&lastFocus&&lastFocus.focus)lastFocus.focus({preventScroll:true})}
function openDrawer(){lastFocus=document.activeElement;
 document.getElementById("sidebar").classList.add("open");
 document.getElementById("scrim").classList.add("show");
 document.getElementById("menubtn").setAttribute("aria-expanded","true");
 const tm=document.getElementById("tab-more");if(tm)tm.setAttribute("aria-expanded","true");
 const first=document.querySelector("#sidebar .navbtn");if(first)first.focus({preventScroll:true})}
function paintNav(name){
 document.querySelectorAll("#sidebar [data-page],#tabbar [data-tab]").forEach(b=>{
  const on=(b.dataset.page||b.dataset.tab)===name;
  b.classList.toggle("active",on);
  if(on)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
 const more=document.getElementById("tab-more");
 if(more)more.classList.toggle("active",["artifacts","memory","notes","settings","account"].includes(name));
 const cp=document.getElementById("crumbpage");
 if(cp)cp.textContent=PAGE_TITLES[name]||name;
 document.title="Devon — "+(PAGE_TITLES[name]||name)}
function showPage(name){curPage=name;
 document.querySelectorAll(".page").forEach(pg=>pg.classList.toggle("active",pg.id==="page-"+name));
 paintNav(name);
 document.getElementById("backbtn").hidden=name==="landing";
 closeDrawer();
 if(name==="chat"&&chatPinned)setTimeout(()=>{chatEl.scrollTop=chatEl.scrollHeight},40);
 if(name==="search")setTimeout(()=>document.getElementById("globalsearch").focus(),60)}
function scrollToChat(force){showPage("chat");
 setTimeout(()=>{if(force||chatPinned)pinChat()},60)}
let _toastGen=0;
function toast(t,gen0){if(gen0!==undefined&&gen0!==_acctGen)return;const el=document.getElementById("toast");const g=_toastGen;
 el.textContent=String(t==null?"":t).slice(0,300);
 el.classList.add("show");clearTimeout(el._t);
 el._t=setTimeout(()=>{if(g!==_toastGen)return;el.classList.remove("show");el.textContent=""},3400)}
function toastClear(){_toastGen++;const el=document.getElementById("toast");
 if(el){clearTimeout(el._t);el.classList.remove("show");el.textContent=""}}
window.addEventListener("unhandledrejection",e=>toast("That didn't work: "+((e.reason&&e.reason.message)||e.reason||"try again")))
const chatEl=document.getElementById("chat"),q=document.getElementById("q");
function pinChat(){chatPinned=true;const n=document.getElementById("newmsg");if(n)n.hidden=true;
 chatEl.scrollTop=chatEl.scrollHeight}
function maybeScroll(who){if(chatPinned||who==="you")pinChat();
 else{const n=document.getElementById("newmsg");if(n)n.hidden=false}}
chatEl.addEventListener("scroll",()=>{const gap=chatEl.scrollHeight-chatEl.scrollTop-chatEl.clientHeight;
 chatPinned=gap<80;if(chatPinned){const n=document.getElementById("newmsg");if(n)n.hidden=true}},{passive:true});
document.getElementById("newmsg").onclick=()=>{pinChat();q.focus({preventScroll:true})};
const k={value:""};sessionStorage.removeItem("devon-owner");
const DEMO=new URLSearchParams(location.search).get("demo")==="1";
if(DEMO){document.body.classList.add("devon-demo");k.value="";const b=document.getElementById("demobanner");if(b)b.hidden=false}
document.getElementById("demoreset")?.addEventListener("click",()=>send("reset my demo"));
function md(t){const imgs=[];t=String(t||"").replace(/\[(audio|video)\]\((data:(?:audio|video)\/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=]+)\)/g,(m,k,u)=>{imgs.push('<'+k+' controls style="width:100%;max-width:520px" src="'+u+'"></'+k+'>');return "\u0001IMG"+(imgs.length-1)+"\u0001"}).replace(/!\[[^\]]*\]\((data:image\/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=]+)\)/g,(m,u)=>{imgs.push('<img class="genimg" alt="Generated image" src="'+u+'">');return "\u0001IMG"+(imgs.length-1)+"\u0001"});return esc(t).split("\n").filter(l=>!/^[|\-:\s]+$/.test(l))
 .map(l=>l.replace(/^\s*#{1,4}\s*/,"").replace(/\|/g," · ")
 .replace(/\*\*([^*]+)\*\*/g,"<b>$1</b>")).join("\n")
 .replace(/(https?:\/\/[^\s<]+)/g,'<a href="$1" target="_blank" rel="noopener">$1</a>').replace(/\u0001IMG(\d+)\u0001/g,(m,i)=>imgs[Number(i)]||"")}
function splitSuggest(text){const lines=String(text||"").split("\n");const items=[];
 lines.forEach((l,i)=>{const m=l.match(/^\s*(?:[-*\u2022]|\d+[.)])\s+(.{3,90}?)\s*$/);if(m)items.push([i,m[1].trim()])});
 if(items.length<2)return[text,[]];
 let run=[items[items.length-1]];
 for(let j=items.length-2;j>=0;j--){if(run[0][0]-items[j][0]<=2)run.unshift(items[j]);else break}
 if(run.length<2)return[text,[]];
 const lead=lines.slice(Math.max(0,run[0][0]-3),run[0][0]).join(" ").toLowerCase();
 const offered=["what would you","what next","would you like","choose","pick one","next step","options","shall i","want me to"].some(w=>lead.includes(w));
 if(!offered&&!run.every(x=>x[1].endsWith("?")))return[text,[]];
 const drop=new Set(run.map(x=>x[0]));
 return[lines.filter((_,i)=>!drop.has(i)).join("\n").trim(),
  run.slice(0,4).map(x=>x[1].replace(/\*\*/g,"").replace(/\?$/,"").trim())]}
function thinkHtml(thinking){return thinking?'<details class="think"><summary>💭 Thinking · tap to see steps</summary><div class="thinkbody">'+md(thinking)+"</div></details>":""}
function add(text,who,tool,suggestions,thinking){let opts=suggestions||[];
 if(who==="devon"&&!opts.length){const sp=splitSuggest(text);text=sp[0];opts=sp[1]}
 const d=document.createElement("div");d.className="msg "+who;
 d.innerHTML=md(text)+thinkHtml(thinking);
 chatEl.appendChild(d);
 if(who==="devon")appendSuggests(d,opts);
 maybeScroll(who);return d}
function appendSuggests(anchor,opts){if(!opts||!opts.length||anchor.dataset.suggests)return;
 anchor.dataset.suggests="1";const box=document.createElement("div");box.className="suggests";
  box.setAttribute("role","group");box.setAttribute("aria-label","Suggested next steps");
  opts.forEach(o=>{const b=document.createElement("button");b.type="button";b.className="suggest";
   b.innerHTML="<span class=\"suggest-text\"></span>";b.firstChild.textContent=o;b.title=o;b.onclick=()=>{if(inflight||authBusy||chatsBusy){send(o);return}
    box.querySelectorAll(".suggest").forEach(x=>{x.disabled=true});
    b.classList.add("used");send(o)};
   box.appendChild(b)});
  anchor.after(box)}
// Thinking seam: one wait row, staged live steps, settled in place exactly once.
function startThinking(turnId){const row=add("Working it live…","devon","inflight");
 row.dataset.turn=turnId||("ui-"+Date.now()+"-"+Math.random().toString(36).slice(2));
 row.dataset.thinkstate="thinking";
 const t0=Date.now();
 const paint=()=>{if(row.dataset.settled)return;
  const secs=Math.round((Date.now()-t0)/1000);
  row.innerHTML=md("Working it live… ("+secs+"s)")+'<details class="think" open><summary>💭 Thinking</summary><div class="thinkbody">Real steps appear here when the job finishes — no fake progress.</div></details>'};
 paint();
 const t1=setInterval(paint,1000);const t2=t1;
 return{row,
  settle(reply,suggestions,thinking,job){if(row.dataset.settled)return false;
   row.dataset.settled="1";row.dataset.thinkstate="settled";clearInterval(t1);
   let opts=suggestions||[],text=reply;
   if(!opts.length){const sp=splitSuggest(text);text=sp[0];opts=sp[1]}
   row.innerHTML=md(text)+resultCard(job)+thinkHtml(thinking);wireResultCard(row);
   appendSuggests(row,opts);appendDevonActions(row,text);
   maybeScroll("devon");return true},
  fail(message){if(row.dataset.settled)return false;
   row.dataset.settled="1";row.dataset.thinkstate="settled";clearInterval(t1);
   row.innerHTML=md(message);maybeScroll("devon");return true}}}
function thinkingStream(turnId,chunk){const row=chatEl.querySelector('[data-turn="'+CSS.escape(String(turnId))+'"]');
 if(!row||row.dataset.thinkstate!=="thinking"||row.dataset.settled)return false;
 let det=row.querySelector("details.think");
 if(!det){det=document.createElement("details");det.className="think";det.open=true;
  det.innerHTML="<summary>💭 Thinking</summary><div class=\"thinkbody\"></div>";row.appendChild(det)}
 det.querySelector(".thinkbody").textContent+=String(chunk??"");maybeScroll("devon");return true}
function renderJudgeRun(st){const el=document.getElementById("judgerun");if(!el||!st.judge_run)return;
 el.innerHTML=st.judge_run.steps.map(s=>'<button type="button" class="'+(s.done?"done":(st.judge_run.next_step&&st.judge_run.next_step.id===s.id?"next":""))+'" data-beat="'+esc(s.prompt)+'">'+(s.done?"✓ ":"")+esc(s.label)+"</button>").join("")
  +'<span class="muted" style="align-self:center">'+esc(st.judge_run.progress)+" beats earned from real state</span>";
 el.querySelectorAll("[data-beat]").forEach(b=>b.onclick=()=>send(b.dataset.beat))}
function resultCard(job){if(!job||!job.receipt)return "";
 const goal=(job.plan_json&&job.plan_json.goal)||job.job||"Finished job";
 const ev=(job.evidence||[]).map(e=>"<span>✓ "+esc(e)+"</span>").join("");
 return '<div class="resultcard"><b class="rc-title">✅ Finished — artifact saved</b>'
  +'<div>'+esc(goal)+'</div><div class="rc-ev">'+ev+"</div>"
  +'<div class="rc-receipt">receipt '+esc(job.receipt)+" · "+esc(job.t||"")+'</div>'
  +'<div class="rowbtns"><button class="mini" type="button" data-rc-open="'+esc(job.artifact_id||"")+'">Open artifact</button>'
  +'<button class="mini" type="button" data-rc-verify="'+esc(job.receipt)+'">Verify receipt</button>'
  +'<button class="mini" type="button" data-rc-copy="'+esc(job.receipt)+'">Copy receipt</button></div>'
  +'<div class="muted" data-rc-out></div></div>'}
function wireResultCard(row){row.querySelectorAll("[data-rc-open]").forEach(b=>b.onclick=()=>{
  showPage("artifacts");const d=document.querySelector('details[data-artid="'+CSS.escape(b.dataset.rcOpen)+'"]');
  if(d){d.open=true;d.scrollIntoView({behavior:"smooth",block:"center"})}else toast("Artifact is in your Artifacts page.")});
 row.querySelectorAll("[data-rc-verify]").forEach(b=>b.onclick=async()=>{b.disabled=true;
  const out=row.querySelector("[data-rc-out]");
  try{const r=await fetch("/api/receipt",{method:"POST",headers:{"content-type":"application/json"},
   body:JSON.stringify({session:sid,receipt:b.dataset.rcVerify})});const d=await r.json();
   out.textContent=(d.valid?"✓ Receipt verified — ":"✗ ")+d.reason}catch(e){out.textContent="Verify failed: "+e.message}
  b.disabled=false});
 row.querySelectorAll("[data-rc-copy]").forEach(b=>b.onclick=async()=>{
  try{await navigator.clipboard.writeText(b.dataset.rcCopy);b.textContent="Copied ✓"}catch(e){b.textContent="Copy failed"}})}
let _expiredSid="";
function render(st){if(!st)return;
 if(st.session_expired&&sid&&_expiredSid!==sid){_expiredSid=sid;_acctGen++;
  const _draft=(typeof q!=="undefined"&&q)?q.value:"";
  if(st.session){sid=st.session;try{localStorage.setItem("devon-sid",sid)}catch(e){}}
  acctSwitchClear(false,false);
  try{localStorage.removeItem("devon-state-cache");cacheBkClear();localStorage.removeItem("devon-auth")}catch(e){}
  if(_draft&&typeof q!=="undefined"&&q){q.value=_draft;
   try{localStorage.setItem("devon-draft",_draft)}catch(e){}qPaint()}
  toast("Session expired — log in again, your account home is safe.")}const _ownCounts=!!(st.counts&&"artifacts"in st.counts);if(!st.counts&&lastState&&lastState.counts&&(!st.scope_id||!lastState.scope_id||st.scope_id===lastState.scope_id)&&(!st.account||st.account===lastState.account))st={...lastState,...st};lastState=st;if(_ownCounts){const _cs=st.session||sid;try{const _ce=Date.now()+259200000,_cw=st.wallet,_ct=(st.tasks||[]).slice(-50).map(t=>({text:String((t&&t.text)||"").slice(0,500),done:!!(t&&t.done),due:String((t&&t.due)||"").slice(0,32)})),_cn=(st.notes||[]).slice(-20).map(n=>typeof n==="string"?n.slice(0,500):{text:String((n&&n.text)||"").slice(0,500)}),_cf=(st.facts||[]).slice(-50).map(f=>String(f).slice(0,500));cacheWrite(_cs,_ce,_cw,_ct,_cn,_cf)}catch(e){cacheClearOwn(_cs)}}applySettings(st);renderJudgeRun(st);
 if(st.session&&st.session!==sid){sid=st.session;localStorage.setItem("devon-sid",sid)}
 const mem=st.memory||{identity:[],facts:(st.facts||[]).map(t=>({text:t,since:""})),history:[]};
 document.getElementById("facts").innerHTML=((mem.identity.length||mem.facts.length)?
  mem.identity.map(r=>'<div class="item">• '+esc(r.field)+': '+esc(r.value)+(r.since?'<div class="muted">since '+esc(r.since)+' · you taught me</div>':"")+'</div>').join("")+
  mem.facts.map(r=>'<div class="item">• '+esc(r.text)+' <button class="mini" data-delfact="'+esc(r.text)+'" aria-label="Forget this fact">forget</button>'+(r.since?'<div class="muted">since '+esc(r.since)+' · you taught me</div>':'<div class="muted">taught before provenance stamps</div>')+'</div>').join("")+
  (mem.history.length?'<div class="item muted">changed: '+mem.history.slice(-3).map(x=>esc(x.field)+" "+esc(x.was)+" → "+esc(x.now)).join(" · ")+'</div>':"")
  :'<div class="item muted">Nothing remembered yet — say "remember that …" and it lands here with provenance</div>')
  +'<div class="item muted">scope: '+esc(st.scope)+(st.since?' · home since '+esc(st.since):"")+'</div>';
 const open=(st.tasks||[]).map((t,i)=>'<div class="taskrow"><input type="checkbox" data-task="'+i+'" '+(t.done?"checked":"")+' aria-label="Complete task"><span style="flex:1;'+(t.done?"text-decoration:line-through;opacity:.6":"")+'">'+esc(t.text)+(t.due?'<div class="muted">due '+esc(t.due)+'</div>':"")+'</span><button class="mini" data-deltask="'+i+'" aria-label="Delete task">✕</button></div>').join("");
 const rem=(st.reminders||[]).map((r,i)=>'<div class="item">⏰ '+esc(r.text)+' <button class="mini" data-delrem="'+((st.reminders_offset||0)+i)+'">✕</button></div>').join("");
 const keepTask=(document.getElementById("newtask")||{}).value||"",
  keepDue=(document.getElementById("newtaskdue")||{}).value||"",
  aeK=document.activeElement,focusTask=!!(aeK&&(aeK.id==="newtask"||aeK.id==="newtaskdue"))?aeK.id:"",
  selK=focusTask==="newtask"?[aeK.selectionStart,aeK.selectionEnd]:null;
 document.getElementById("tasks").innerHTML=(open+rem||'<div class="item muted">No tasks yet — add one below, or say “add task: …” in chat.</div>')
  +'<div class="rowbtns"><input id="newtask" placeholder="Add a task…" style="flex:1;padding:10px" aria-label="Add a task">'
  +'<input id="newtaskdue" type="date" style="padding:10px" aria-label="Due date (optional)">'
  +'<button class="mini" id="addtask">Add</button><button class="mini" id="cleardone">Clear done</button></div>';
 wireTasks();
 if(keepTask)document.getElementById("newtask").value=keepTask;
 if(keepDue)document.getElementById("newtaskdue").value=keepDue;
 if(focusTask){const n=document.getElementById(focusTask);n.focus();
  if(selK)try{n.setSelectionRange(Math.min(selK[0]??n.value.length,n.value.length),
   Math.min(selK[1]??n.value.length,n.value.length))}catch(e){}}
 document.getElementById("wallet").textContent="🪙 "+Number(st.wallet||0).toLocaleString()+" coins";
 const gs=document.getElementById("gamestate");if(gs&&st.game)gs.textContent="Level "+st.game.level+" · "+st.game.xp+" XP · streak "+st.game.streak+"d · jackpot 🪙"+Number(st.game.jackpot).toLocaleString()+" · quests "+st.game.quests.map(q=>q.have+"/"+q.need).join(" · ");
 if("account"in st)account=st.account||null;if("home_id"in st)_homeId=st.home_id||"";if("scope"in st)_scope=st.scope||"";if("scope_id"in st)_scopeId=st.scope_id||"";
 renderArtifacts(st); renderNotes(st); renderSettings(st); if(window.renderOrgans)renderOrgans(st);if(window.renderMedia)renderMedia(st); if(window.renderTelegram)renderTelegram(st.telegram);
 document.getElementById("jobs").innerHTML=st.counts?'<div class="item muted">'+st.counts.artifacts+' artifact(s) · '+st.counts.jobs+' finished job(s) · '+st.counts.chats+' chat(s)</div>':"";
 document.getElementById("journal").innerHTML=(st.journal&&st.journal.length?st.journal.map(j=>'<div class="item">'+esc(j.text)+'<div class="muted">'+esc(j.t)+'</div></div>').join(""):'<div class="item muted">Empty — "journal: …"</div>');
 if("account"in st)account=st.account||null;if("home_id"in st)_homeId=st.home_id||"";if("scope"in st)_scope=st.scope||"";if("scope_id"in st)_scopeId=st.scope_id||"";
 const na=document.getElementById("nav-account");
 if(na)na.textContent=account?("👤 "+account):"Guest";
 document.getElementById("accountbtn").textContent=account?("👤 "+account):"👤 Account";
 if(st.active_chat){activeChat=st.active_chat;localStorage.setItem("devon-chat",activeChat)}
 renderAccount();renderDevices();renderThreads(st.chats||[]);
 const brainHtml=st.mock?'<span class="pill warn">MOCK MODE</span>'
  :(st.model_key?'<span class="pill">brain live: Groq via secure connector</span>'
   :'<span class="pill warn">honest brain: deterministic routing + real tools — Groq connector not connected yet</span>');
 document.getElementById("brain").innerHTML=brainHtml;
 document.getElementById("brainpill").textContent=st.mock?"mock mode":(st.model_key?"brain live":"tools live");
 const pc=document.getElementById("proof-chats");if(pc&&st.counts){pc.textContent=st.counts.chats;
  document.getElementById("proof-artifacts").textContent=st.counts.artifacts;
  document.getElementById("proof-tasks").textContent=(st.tasks||[]).filter(t=>!t.done).length;
  document.getElementById("proof-facts").textContent=(mem.facts||[]).length}
}
// Device identity: non-extractable P-256 keypair in IndexedDB; server
// sees only the public key. Recognition = sign a single-use nonce.
let _devKey=null,_devKeyP=null,_devTried=false,_devPersisted=true;
function _idb(){return new Promise((res,rej)=>{const r=indexedDB.open("devon-device",1);
 r.onupgradeneeded=()=>r.result.createObjectStore("keys");r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)})}
function deviceKey(){if(_devKey)return Promise.resolve(_devKey);
 if(!_devKeyP)_devKeyP=(async()=>{const db=await _idb();
  const got=await new Promise(res=>{const q=db.transaction("keys").objectStore("keys").get("main");
   q.onsuccess=()=>res(q.result);q.onerror=()=>res(null)});
  if(got){_devKey=got;return got}
  const kp=await crypto.subtle.generateKey({name:"ECDSA",namedCurve:"P-256"},false,["sign","verify"]);
  _devPersisted=await new Promise(res=>{const q=db.transaction("keys","readwrite").objectStore("keys").put(kp,"main");
   q.onsuccess=()=>res(true);q.onerror=()=>res(false)});
  _devKey=kp;return kp})().catch(e=>{_devKeyP=null;throw e});
 return _devKeyP}
const _b64u=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
async function devicePub(){const kp=await deviceKey();
 const j=await crypto.subtle.exportKey("jwk",kp.publicKey);
 return {kty:"EC",crv:"P-256",x:j.x,y:j.y}}
async function deviceApi(action,extra){const pub=await Promise.race([devicePub(),
  new Promise((_,rej)=>setTimeout(()=>rej(new Error("This phone's key took too long — try again.")),8000))]);
 const ch=await fetchJsonTimeout("/api/device",{method:"POST",headers:{"content-type":"application/json"},
  body:JSON.stringify({action:"challenge",pub})},15000);
 if(ch.error)throw new Error(ch.error);
 const kp=await deviceKey();
 const sig=await crypto.subtle.sign({name:"ECDSA",hash:"SHA-256"},kp.privateKey,
  new TextEncoder().encode(ch.nonce));
 const d=await fetchJsonTimeout("/api/device",{method:"POST",headers:{"content-type":"application/json"},
  body:JSON.stringify(Object.assign({action,pub,nonce:ch.nonce,sig:_b64u(sig),session:sid},extra||{}))},15000);
 if(d.error)throw new Error(d.error);return d}
async function recognizeDevice(manual){const _g0=_acctGen;
 if(authBusy||inflight||chatsBusy){if(manual)toast("Wait for the current action to finish first.");return}
 const seq=_recSeq,draft0=q.value,prevAcct=account;authBusy=true;
 try{const d=await deviceApi("recognize");
  if(seq!==_recSeq)return;
  sid=d.session;localStorage.setItem("devon-auth",sid);_acctGen++;try{localStorage.removeItem("devon-state-cache");cacheBkClear()}catch(e){}acctSwitchClear(prevAcct&&prevAcct===d.username,prevAcct&&prevAcct===d.username,draft0);render(d.state);showStateChat(d.state);
  toast("Welcome back, "+d.username+" — this phone recognized you");renderDevices(true);
 }catch(e){if(manual)toast(e.message,_g0)}finally{authBusy=false}}
let _devAccount="\0",_devSeq=0;
async function renderDevices(force){const el=document.getElementById("devices");if(!el)return;
 if(!force&&curPage!=="account"&&_devAccount===String(account))return;
 _devAccount=String(account);const seq=++_devSeq;
 if(!account){el.innerHTML='<h3>This phone</h3><p class="muted">One account per phone: bind this phone to your account and Devon recognizes you without a password. New phone? Log in there and transfer — old phone can be revoked.</p>'
  +'<button class="smallbtn" type="button" id="dev-recognize">Continue as recognized account</button>';
  document.getElementById("dev-recognize").onclick=()=>recognizeDevice(true);return}
 try{const d=await fetchJsonTimeout("/api/device",{method:"POST",headers:{"content-type":"application/json"},
   body:JSON.stringify({action:"list",session:sid})},15000);
  if(seq!==_devSeq)return;
  const keepName=(document.getElementById("dev-name")||{}).value||"";
  const rows=(d.devices||[]).map(v=>'<div class="item">📱 '+esc(v.name)
   +'<div class="muted">bound '+esc(v.bound)+' · last seen '+esc(v.last_seen)+'</div>'
   +'<button class="mini" data-revdev="'+esc(v.id)+'">Revoke phone</button></div>').join("");
  el.innerHTML='<h3>Your phones</h3>'+(rows||'<p class="muted">No phone bound yet.</p>')
   +'<div class="rowbtns"><input id="dev-name" placeholder="Phone name (e.g. My phone)" style="flex:1;padding:10px">'
   +'<button class="smallbtn" type="button" id="dev-bind">Bind this phone</button></div>'
   +'<p class="muted">One account per phone. Binding a phone already on another account is refused; transfer from the new phone with password/recovery and revoke the old one here.</p>';
  if(keepName)document.getElementById("dev-name").value=keepName;
  document.getElementById("dev-bind").onclick=async e=>{const b=e.target;
   if(b.disabled||window._bindBusy)return;window._bindBusy=true;const _g0=_acctGen;b.disabled=true;try{
    await deviceApi("bind",{name:document.getElementById("dev-name").value||"This phone"});
    toast(_devPersisted?"Phone bound — Devon will recognize you here"
     :"Bound for now, but this browser could not save the phone key — recognition may not survive reload.",_g0);
    if(_g0===_acctGen)renderDevices(true)}
   catch(err){toast(err.message,_g0);b.disabled=false}finally{window._bindBusy=false}};
  el.querySelectorAll("[data-revdev]").forEach(b=>b.onclick=async()=>{const _g0=_acctGen;
    if(b.disabled)return;b.disabled=true;
    try{const d2=await fetchJsonTimeout("/api/device",{method:"POST",headers:{"content-type":"application/json"},
      body:JSON.stringify({action:"revoke",session:sid,device_id:b.dataset.revdev})},15000);
     toast(d2.error||"Phone revoked — its sessions are dead",_g0);renderDevices(true)}
    catch(err){toast(err.message,_g0);b.disabled=false}});
 }catch(e){if(seq===_devSeq)el.innerHTML='<p class="muted">Devices unavailable: '+esc(e.message)+'</p>'}}
function renderAccount(){const el=document.getElementById("acct");
 const aeA=document.activeElement,focusA=aeA&&(aeA.id==="au"||aeA.id==="ap")?aeA.id:"";
 const keepAu=(document.getElementById("au")||{}).value||"",
  keepAp=(focusA==="ap"||authBusy)?((document.getElementById("ap")||{}).value||""):"",
  selA=focusA?[aeA.selectionStart,aeA.selectionEnd]:null;
 if(account){el.innerHTML='<span class="who">👤 '+esc(account)+'</span>'
  +'<span class="muted">your chats &amp; memory follow your account</span>'
  +'<button class="smallbtn" type="button" id="logout">Log out</button>'
  +'<span class="muted" id="acctmsg"></span>';
  document.getElementById("logout").onclick=()=>authGo("logout");return}
 el.innerHTML='<input id="au" placeholder="username" autocomplete="username">'
  +'<input id="ap" type="password" placeholder="password (8+)" autocomplete="current-password">'
  +'<button class="smallbtn" type="button" id="login">Log in</button>'
  +'<button class="smallbtn" type="button" id="register">Create account</button>'
  +'<span class="muted" id="acctmsg">Guest now — create an account and this home + chats become yours everywhere.</span>';
 if(keepAu)document.getElementById("au").value=keepAu;
 if(keepAp)document.getElementById("ap").value=keepAp;
 if(focusA){const n=document.getElementById(focusA);n.focus();
  try{n.setSelectionRange(Math.min(selA[0]??n.value.length,n.value.length),
   Math.min(selA[1]??n.value.length,n.value.length))}catch(e){}}
 document.getElementById("login").onclick=()=>authGo("login");
 document.getElementById("register").onclick=()=>authGo("register");
 document.getElementById("ap").addEventListener("keydown",e=>{if(e.key==="Enter"&&!imeKey(e))authGo("login")})}
function showStateChat(st){chatEl.innerHTML="";
 (st.chat||[]).slice(-20).forEach(c=>{add(c.you,"you");add(c.devon,"devon",null,null,c.thinking)});
 if(!st.chat||!st.chat.length)add("Hey, I'm Devon — give me a messy job, or tap a door in the menu. I gather real evidence, plan it, and save it to your home.","devon");
 chatEl.scrollTop=chatEl.scrollHeight}
async function fetchTimeout(url,opts,ms){const c=new AbortController();const t=setTimeout(()=>c.abort(),ms||20000);
 try{return await fetch(url,{...opts,signal:c.signal})}catch(e){if(e.name==="AbortError")throw new Error("That took too long — check your connection and try again.");throw e}finally{clearTimeout(t)}}
async function fetchJsonTimeout(url,opts,ms){const c=new AbortController();const t=setTimeout(()=>c.abort(),ms||20000);
 try{const r=await fetch(url,{...opts,signal:c.signal});return await r.json()}catch(e){if(e.name==="AbortError")throw new Error("That took too long — check your connection and try again.");throw e}finally{clearTimeout(t)}}
async function refreshState(){const gen0=_acctGen;try{const headers={};if(k.value)headers["x-devon-owner-key"]=k.value;
 const st=await fetchJsonTimeout("/api/state?session="+encodeURIComponent(sid)+"&chat="+encodeURIComponent(activeChat),{headers},15000);
 if(gen0!==_acctGen)return false;
 if(st&&!st.error){render(st);return true}}catch(e){}return false}
let authBusy=false;async function authGo(action){if(authBusy){toast("Account action already running — wait for it to finish.");return}authBusy=true;try{return await authGoInner(action)}finally{authBusy=false}}
let _recSeq=0;
async function authGoInner(action){_recSeq++;const draft0=q.value,prevAcct=account;if(inflight){toast("Wait for Devon to finish this reply first.");return}
 if(chatsBusy){toast("Chat action running — wait for it first.");return}const msg=document.getElementById("acctmsg");
 const body={action,session:sid};let devBindWarn=false;
 if(action!=="logout"&&action!=="logout_all"){body.username=document.getElementById("au").value.trim();
  body.password=document.getElementById("ap").value;
  try{body.device_pub=await Promise.race([devicePub(),new Promise((_,rej)=>setTimeout(()=>rej(new Error("device timeout")),8000))]);body.device_name="";if(!_devPersisted)devBindWarn=true}catch(e){devBindWarn=true}}
 try{const d=await fetchJsonTimeout("/api/auth",{method:"POST",
   headers:{"content-type":"application/json"},body:JSON.stringify(body)},20000);
  if(d.error)throw new Error(d.error);
  if(action==="logout"||action==="logout_all"){localStorage.removeItem("devon-auth");try{localStorage.removeItem("devon-sw-intent")}catch(e){}
   localStorage.setItem("devon-recognize","off");
   sid=d.state.session||"";localStorage.setItem("devon-sid",sid)}
  else{sid=d.session;localStorage.setItem("devon-auth",sid);
   localStorage.removeItem("devon-recognize")}
  _lastAuthAction=action;_acctGen++;try{localStorage.removeItem("devon-state-cache");cacheBkClear()}catch(e){}acctSwitchClear(action==="register"||(prevAcct&&prevAcct===d.username),action==="register"||(prevAcct&&prevAcct===d.username),draft0);render(d.state);showStateChat(d.state);scrollToChat(true);
  if(devBindWarn||(body.device_pub&&!d.device_bound))
   toast("Logged in, but this phone was NOT bound — tap Bind this phone on the Account page.");
  add((action==="logout"||action==="logout_all")?"Logged out — you're a guest again. Your account chats are safe."
   :"Welcome"+(action==="register"?" aboard":" back")+", "+d.username+" — your chats and memory are yours now.",
   "devon","account");
 }catch(e){const m=document.getElementById("acctmsg");if(m)m.textContent=e.message;else add(e.message,"devon","account")}}
function threadRow(t){return '<div class="thread'+(t.id===activeChat?" active":"")
   +'" data-id="'+esc(t.id)+'" tabindex="0" role="button" aria-label="Open chat '+esc(t.title)+'"><div class="tt">'+esc(t.title)+(t.archived?' <span class="muted">[archived]</span>':"")
   +'<div class="tm">'+t.messages+' messages · '+esc(t.updated)+'</div></div>'
   +'<button class="iconbtn" type="button" title="Pin" aria-label="Pin chat" data-pin="'+esc(t.id)+'">'+(t.pinned?"📌":"📍")+'</button>'
   +'<button class="iconbtn" type="button" title="'+(t.archived?"Unarchive":"Archive")+'" aria-label="'+(t.archived?"Unarchive":"Archive")+' chat" data-arch="'+esc(t.id)+'">🗄</button>'
   +'<button class="iconbtn" type="button" title="Rename" aria-label="Rename chat" data-ren="'+esc(t.id)+'">✎</button>'
   +'<button class="iconbtn" type="button" title="Delete" aria-label="Delete chat" data-del="'+esc(t.id)+'">🗑</button></div>'}
let lastThreads=[],lastThreadAccount=null;
const escSel=x=>(window.CSS&&CSS.escape)?CSS.escape(String(x)):String(x).replace(/["\\]/g,"\\$&");
function renderThreads(threads){const el=document.getElementById("chatside");
 const aeT=document.activeElement,focusSearch=!!(aeT&&aeT.id==="threadsearch");
 const inThreads=!!(aeT&&el.contains(aeT)&&aeT!==el&&aeT.id!=="threadsearch");
 const focusKind=inThreads&&aeT.dataset?(aeT.dataset.pin?"pin":aeT.dataset.arch?"arch"
  :aeT.dataset.ren?"ren":aeT.dataset.del?"del":aeT.dataset.id?"thread":""):"";
 const focusId=focusKind?(aeT.dataset[focusKind==="thread"?"id":focusKind]||""):"";
 let listEl=document.getElementById("threadlist");
 if(!listEl||!document.getElementById("threadsearch")){
  el.innerHTML='<div class="muted" id="threadhead" style="margin:2px 4px 8px"></div>'
  +'<input id="threadsearch" class="searchbox" placeholder="Filter chats…" aria-label="Filter chats" value="'+esc(threadFilter)+'">'
  +'<div id="threadlist"></div>';
  const ts0=document.getElementById("threadsearch");let composing=false;
  ts0.addEventListener("compositionstart",()=>composing=true);
  ts0.addEventListener("compositionend",()=>{composing=false;threadFilter=ts0.value;renderThreads(lastThreads)});
  ts0.oninput=()=>{if(composing)return;threadFilter=ts0.value;renderThreads(lastThreads)};
  ts0.addEventListener("keydown",e=>{if(e.key==="Escape"&&!imeKey(e)&&ts0.value){e.preventDefault();e.stopPropagation();ts0.value="";threadFilter="";renderThreads(lastThreads)}});
  listEl=document.getElementById("threadlist")}
 lastThreads=threads;
 if(lastThreadAccount!==null&&lastThreadAccount!==(account||"")){threadFilter="";
  const tsA=document.getElementById("threadsearch");if(tsA)tsA.value=""}
 lastThreadAccount=account||"";
 const th=document.getElementById("threadhead");
 if(th)th.textContent=account?account+"'s chats":"Guest chats — log in to keep them";
 const tsKeep=document.getElementById("threadsearch");
 if(tsKeep&&!focusSearch&&tsKeep.value!==threadFilter)tsKeep.value=threadFilter;
 listEl.innerHTML=(()=>{const f=threadFilter.trim().toLowerCase();const vis=t=>{if(!f)return true;
   const hay=(String(t.title||"")+" "+String(t.updated||"")).toLowerCase();
   return f.split(/\s+/).every(w=>w==="archived"?!!t.archived
    :w==="pinned"?!!t.pinned
    :(w==="message"||w==="messages")?true
    :/^\d+$/.test(w)?(w.length>=4?String(t.updated||"").includes(w):(t.messages||0)===+w)
    :hay.includes(w))};
   const pin=threads.filter(t=>t.pinned&&!t.archived&&vis(t)),rec=threads.filter(t=>!t.pinned&&!t.archived&&vis(t)),arc=threads.filter(t=>t.archived&&vis(t));
   return (pin.length?'<div class="threadgroup">Pinned</div>'+pin.map(threadRow).join(""):"")
   +(rec.length?'<div class="threadgroup">Recent</div>'+rec.map(threadRow).join(""):"")
   +(arc.length?'<div class="threadgroup">Archived ('+arc.length+') — tap 🗄 to restore</div>'+arc.map(threadRow).join(""):"")
   +(!pin.length&&!rec.length&&!arc.length?'<div class="item muted">'+(f?"No chats match that filter.":"No chats yet — start one and it lands here.")+'</div>':"")})();
 if(focusKind&&focusId){const sel=focusKind==="thread"
   ?'.thread[data-id="'+escSel(focusId)+'"]'
   :'[data-'+focusKind+'="'+escSel(focusId)+'"]';
  const n=el.querySelector(sel)||el.querySelector('.thread[data-id="'+escSel(focusId)+'"]');
  if(n)n.focus();else{const tsF=document.getElementById("threadsearch");if(tsF)tsF.focus()}}
 el.querySelectorAll(".thread").forEach(th=>{
  th.onclick=e=>{if(e.target.dataset.ren||e.target.dataset.del||e.target.dataset.pin||e.target.dataset.arch)return;selectChat(th.dataset.id)};
  th.onkeydown=e=>{if(e.target!==th||e.repeat)return;if(e.key==="Enter"||e.key===" "){e.preventDefault();selectChat(th.dataset.id)}}});
 el.querySelectorAll("[data-pin]").forEach(b=>b.onclick=()=>chatsGo("pin",b.dataset.pin,""));
 el.querySelectorAll("[data-arch]").forEach(b=>b.onclick=()=>chatsGo("archive",b.dataset.arch,""));
 el.querySelectorAll("[data-ren]").forEach(b=>b.onclick=async()=>{
   const cur=(threads.find(x=>x.id===b.dataset.ren)||{}).title||"";const t=prompt("Rename this chat:",cur);if(t&&t.trim()&&t.trim()!==cur)await chatsGo("rename",b.dataset.ren,t.trim())});
 el.querySelectorAll("[data-del]").forEach(b=>b.onclick=async()=>{
   if(confirm("Delete this chat thread?"))await chatsGo("delete",b.dataset.del,"")})}
let chatsBusy=false;async function chatsGo(action,chatId,title){if(authBusy){toast("Account action running — wait for it first.");return}if(inflight){toast("Wait for Devon to finish this reply first.");return}if(chatsBusy){toast("Chat action already running — wait a moment.");return}chatsBusy=true;const gen0=_acctGen;try{
  const st=await fetchJsonTimeout("/api/chats",{method:"POST",
   headers:{"content-type":"application/json"},
   body:JSON.stringify({action,session:sid,chat_id:chatId||"",title:title||""})},20000);
  if(st.error)throw new Error(st.error);
  if(gen0!==_acctGen)return null;
  render(st);showStateChat(st);return st;
 }catch(e){add(e.message,"devon","chats")}finally{chatsBusy=false}}
async function selectChat(id){const prev=activeChat;activeChat=id;localStorage.setItem("devon-chat",id);
 scrollToChat();
 const st=await chatsGo("select",id,"");if(st)scrollToChat();
 else{activeChat=(lastState&&lastState.active_chat)||prev;localStorage.setItem("devon-chat",activeChat)}}
document.getElementById("chatsbtn").onclick=()=>{
 if(window.innerWidth<=900)openDrawer();
 else{const ts=document.getElementById("threadsearch");if(ts)ts.focus()}};
document.getElementById("newchat").onclick=async()=>{
 await chatsGo("new","","");scrollToChat();q.focus()};
let inflight=false;const sendQueue=[];
function swSwitch(w,session,outbox){if(!w)return;
 // Old SW ignores "switch": legacy outbox first (empty-clear removes
 // ops before the session swap can flush them; non-empty posts are
 // same-account queueing), then legacy session, then atomic switch.
 // Web Locks serialize the 3-message sequence across tabs so another
 // tab's switch cannot interleave between legacy clear and session.
 const _g0=_acctGen;let _posted=false;
 let _t=Date.now()*1000;let _seq=_t;
 const _post=()=>{if(_posted)return;_posted=true;
  if(_g0!==_acctGen&&session!==sid)return; // stale queued switch
  _t=Date.now()*1000;_seq=_t; // re-stamp: lock delay must not regress intent
  // Cross-tab intent order: a switch queued behind the lock in a
  // stale tab must not overwrite a newer tab's switch intent, and
  // intent never regresses (same-bind stale switches drop too).
  let _cur=null;
  try{_cur=JSON.parse(localStorage.getItem("devon-sw-intent")||"null")}
  catch(e){try{localStorage.removeItem("devon-sw-intent")}catch(_){}return}
  if(_cur&&!(typeof _cur.t==="number"&&isFinite(_cur.t)
      &&typeof _cur.seq==="number"&&isFinite(_cur.seq)
      &&_cur.seq<=_t+10000000&&_cur.t<=_t+10000000)){
   // Shape-invalid intent: a far-future seq is poison (proceed and
   // overwrite); anything else drops this switch and repairs, so a
   // stale tab cannot ride a corrupt intent past the guard.
   if(!(typeof _cur.seq==="number"&&typeof _cur.t==="number"&&(_cur.seq>_t+10000000||_cur.t>_t+10000000))){
    try{localStorage.removeItem("devon-sw-intent")}catch(_){}return}
   if(_cur.bind!==cacheBind(session))_cur=null} // same-bind rollback keeps cur
  if(_cur&&_cur.t>_t&&_cur.t-_t<=10000000
     &&_cur.bind!==cacheBind(session))return; // newer other-tab intent wins; same-bind = clock rollback, proceed seq+1
  // seq never regresses within SW window; rollback >10s posts fresh
  // (SW poisoned-floor recovery) and t never regresses either.
  _seq=(_cur&&_cur.seq+1<=_t+9999000)?Math.max(_t,_cur.seq+1):_t;
  try{localStorage.setItem("devon-sw-intent",
   JSON.stringify({t:Math.max(_t,_cur?_cur.t:0),seq:_seq,
    bind:cacheBind(session)}))}catch(e){}
  try{w.postMessage({type:"outbox",session:session,outbox:outbox||[],seq:_seq});
   w.postMessage({type:"session",session:session,seq:_seq})}catch(e){}
  try{w.postMessage({type:"switch",session:session,outbox:outbox||[],seq:_seq})}catch(e){}};
 try{if(navigator.locks&&navigator.locks.request){
   navigator.locks.request("devon-sw-switch",_post).catch(()=>{if(!_posted)_post()});return}}catch(e){}
 _post()}
function acctSwitchClear(keepOutbox,keepLocal,draft0){lastState=null;toastClear();if(!keepLocal){sendQueue.length=0;try{if(q.value===(draft0||"")||!q.value){q.value="";localStorage.removeItem("devon-draft")}else localStorage.setItem("devon-draft",q.value);qPaint()}catch(e){}}if(!keepOutbox){try{localStorage.removeItem("devon-outbox")}catch(e){}}try{const _ob=keepOutbox?outboxOps():[];swReady().then(reg=>{const w=reg&&(reg.active||reg.waiting||reg.installing);swSwitch(w,sid,_ob)})}catch(e){}try{paintOffline()}catch(e){}}
window.addEventListener("storage",e=>{if(e.key==="devon-auth"||e.key==="devon-sid")location.reload()});
let _swResyncAt=0;
const _swResync=()=>{try{
  if(Date.now()-_swResyncAt<1000)return;_swResyncAt=Date.now();
  const _sid0=sid,_gen0=_acctGen;
  if(!_storedSidOk(_sid0))return; // stale tab never re-claims SW
  swReady().then(reg=>{const w=reg&&(reg.active||reg.waiting||reg.installing);
   if(w&&sid===_sid0&&_acctGen===_gen0&&_storedSidOk(_sid0))
    swSwitch(w,_sid0,outboxOps())})}catch(e){}};
try{window.addEventListener("focus",_swResync);
 document.addEventListener("visibilitychange",()=>{
  if(!document.hidden)_swResync()})}catch(e){}
async function send(text){if(authBusy||chatsBusy){if(text&&!q.value.trim()){q.value=text;qPaint()}
  toast((authBusy?"Account":"Chat")+" action running — wait for it, then send. Your draft is kept.");return}
 const msg=(text||q.value).trim();
 if(!msg){toast("Type a message first — or tap a door.");q.focus();return}
 if(inflight){if(sendQueue.length>=3){toast("Queue full — wait for Devon to finish.");return}
  sendQueue.push(msg);if(!text){q.value="";localStorage.removeItem("devon-draft");qPaint()}
  toast("Queued — Devon will run it next ("+sendQueue.length+" waiting).");scrollToChat();return}
 if(!text||q.value.trim()===msg){q.value="";localStorage.removeItem("devon-draft");qPaint()}scrollToChat();
 inflight=true;
 const btns=document.querySelectorAll(".door,.chip,.suggest,#send,#nav-new,#newchat");
 btns.forEach(b=>{b.style.opacity=.75});/* stays tappable: taps queue, never vanish */
 add(msg,"you");
 if(!navigator.onLine){const local=await offlineBrain(msg);
  if(local)add(local,"devon");
  else{queueOp({kind:"chat",text:msg});
   add("Offline — this needs my full brain, so it's queued. It runs automatically on reconnect and I'll notify you.","devon")}
  inflight=false;btns.forEach(b=>{b.style.opacity=""});
  if(sendQueue.length)send(sendQueue.shift());return}
 const idem=(crypto.randomUUID?crypto.randomUUID():"ui-"+Date.now()+"-"+Math.random().toString(36).slice(2));
 const gen0=_acctGen;const wait=startThinking(idem);
 try{const headers={"content-type":"application/json"};if(k.value)headers["x-devon-owner-key"]=k.value;
  const d=await fetchJsonTimeout("/api/chat",{method:"POST",headers,
   body:JSON.stringify({message:msg,session:sid,chat_id:activeChat,idempotency_key:idem})},90000);
  if(d.error)throw new Error(d.error);
  if(gen0!==_acctGen){d._genStale=true;wait.fail("Account changed — that reply landed in your original home.");return d}
  wait.settle(d.reply,d.suggestions,d.thinking,d.job);render(d.state);scrollToChat();return d;
 }catch(e){if(!navigator.onLine&&typeof queueOffline==="function"){
   queueOffline(msg);
   wait.fail("You're offline — queued in Devon's outbox. Background sync will send it and notify you when she replies.")}
  else{if(!q.value.trim()||q.value.trim()===msg){q.value=msg;qPaint()}
   wait.fail("I hit a wall: "+e.message+" — your message is back in the composer, tap Send to retry.")}}
 finally{inflight=false;btns.forEach(b=>{b.style.opacity=""});
  if(sendQueue.length)send(sendQueue.shift())}}
let judgeBusy=false;async function judgeGo(){if(judgeBusy){toast("Judge already running — wait for the verdict.");return}judgeBusy=true;const jb=document.getElementById("judgebtn");const jout=document.getElementById("jout");
 try{jb.disabled=true;jout.textContent="Sealing, sabotaging, checking…";
  const jkey=document.getElementById("jmode").value+"\n"+document.getElementById("jcontent").value;
  if(!window._judgeOp||window._judgeOp.key!==jkey)window._judgeOp={key:jkey,id:"ui-"+Date.now()+"-"+Math.random().toString(36).slice(2)};
  const d=await fetchJsonTimeout("/api/judge",{method:"POST",headers:{"content-type":"application/json"},
  body:JSON.stringify({action:"judge",mode:document.getElementById("jmode").value,
  content:document.getElementById("jcontent").value,name:"judge-demo",session:sid,op_id:window._judgeOp.id})},30000);
  if(d.error)throw new Error(d.error);window._judgeOp=null;
  jout.textContent=(d.caught?"Caught ✓":"NOT caught ✗")+" · "+d.mode+" · findings: "
   +((d.findings||[]).join(", ")||"none")+" · "+(d.repaired?"repaired from vault":"repair refused")
   +" · reexecute identical: "+d.identical+" · "+d.total_latency_ms+"ms";
 }catch(e){jout.textContent="Failed: "+e.message}finally{judgeBusy=false;jb.disabled=false}}
document.getElementById("send").onclick=()=>send();
document.getElementById("judgebtn").onclick=judgeGo;
document.getElementById("jcontent").addEventListener("keydown",e=>{if(e.key==="Enter"&&!imeKey(e))judgeGo()});
// --- Voice: notes (mic -> Whisper) + spoken replies + call loop ---
let speakGen=0;
let ttsOn=localStorage.getItem("devon-tts")!=="off";
const ttsBtn=document.getElementById("ttsbtn");
function paintTts(){ttsBtn.classList.toggle("on",ttsOn);ttsBtn.textContent=ttsOn?"🔊":"🔇"}
paintTts();
ttsBtn.onclick=()=>{ttsOn=!ttsOn;localStorage.setItem("devon-tts",ttsOn?"on":"off");
 paintTts();if(!ttsOn){speakGen++;if(window.speechSynthesis)speechSynthesis.cancel()}};
function cleanSpoken(t){return String(t||"").replace(/https?:\/\/\S+/g,"")
 .replace(/^.*\breceipt\b.*$/gim,"").replace(/[*#>|`_]/g,"")
 .replace(/^\s*[-\u2022]\s+/gm,"").replace(/\s+/g," ").trim().slice(0,650)}
function speakChunks(t){const safe=t.replace(/(\d)\.(\d)/g,"$1\u0001$2")
 .replace(/\b(Dr|Mr|Mrs|Ms|St|e\.g|i\.e)\./g,"$1\u0001");
 const parts=(safe.match(/[^.!?]+[.!?]+|[^.!?]+$/g)||[safe]).map(x=>x.replace(/\u0001/g,"."));const out=[];
 for(const part of parts){let cur=part.trim();while(cur.length>180){let cut=cur.lastIndexOf(" ",180);
   if(cut<60)cut=180;out.push(cur.slice(0,cut).trim());cur=cur.slice(cut).trim()}
  if(cur)out.push(cur)}return out}
function speak(text){const gen=++speakGen;return new Promise(done=>{
 if(!ttsOn||!window.speechSynthesis||(typeof callOn!=="undefined"&&callOn&&callMuted))return done();
 const t=cleanSpoken(text);if(!t)return done();
 speechSynthesis.cancel();
 const v=speechSynthesis.getVoices().find(x=>/en[-_]/i.test(x.lang)&&/female|zira|samantha|google uk english female/i.test(x.name))
  ||speechSynthesis.getVoices().find(x=>/^en/i.test(x.lang));
 const chunks=speakChunks(t);let i=0,settled=false;
 const fin=()=>{if(!settled){settled=true;done()}};
 const next=()=>{if(gen!==speakGen||i>=chunks.length)return fin();
  const u=new SpeechSynthesisUtterance(chunks[i++]);u.rate=1.02;u.lang="en-US";if(v)u.voice=v;
  u.onend=u.onerror=next;speechSynthesis.speak(u)};
 next();setTimeout(fin,Math.min(90000,2500+t.length*90))})}
function appendDevonActions(d,text){if(d.dataset.actions)return;d.dataset.actions="1";
  const row=document.createElement("div");row.className="rowbtns msgactions";
  const b=document.createElement("button");b.type="button";b.className="mini";b.textContent="🔊 Hear it";
  b.onclick=()=>{ttsOn=true;paintTts();speak(text)};row.appendChild(b);
  const cp=document.createElement("button");cp.type="button";cp.className="mini";cp.textContent="Copy";
  cp.onclick=async()=>{try{await navigator.clipboard.writeText(text);cp.textContent="Copied ✓"}catch(e){cp.textContent="Copy failed"}};row.appendChild(cp);
  const sv=document.createElement("button");sv.type="button";sv.className="mini";sv.textContent="Save artifact";
  sv.onclick=async()=>{if(sv.disabled||sv.dataset.saved)return;sv.disabled=true;const aw=awayWatch(sv);let name0=account,sid0=sid,home0=_homeId,scope0=_scope,scopeId0=_scopeId;
   try{if(!home0&&!scopeId0){const _g0=_acctGen,_s0=sid;const _ok=await refreshState();if(!_ok||_g0!==_acctGen||_s0!==sid){sv.disabled=false;toast("Account changed — tap Save again in this account.");return}name0=account;sid0=sid;home0=_homeId;scope0=_scope;scopeId0=_scopeId}await apiPost("/api/artifacts",{action:"create",title:[...text].slice(0,60).join(""),content:text,kind:"reply"});
    if(!home0&&!scopeId0)await refreshState();
    if(acctRel(name0,sid0,home0,scope0,scopeId0)==="changed"){const okR=await refreshState();const sentT=[...text].slice(0,60).join(""),sentC=[...text].slice(0,20000).join("");
     const here=okR&&lastState&&(lastState.artifacts||[]).some(a=>a.kind==="reply"&&a.title===sentT&&a.content===sentC);
     if(here){sv.dataset.saved="1";sv.disabled=false;sv.setAttribute("aria-disabled","true");sv.textContent="Saved ✓";toast("Saved ✓ — it is in this account.")}
     else if(document.contains&&document.contains(sv)){sv.disabled=false;sv.textContent="Saved in original — save here too";toast("Saved in "+origHome(name0)+" — account changed while saving; tap again to save a copy here.")}
     else toast("Saved in "+origHome(name0)+" — account changed while saving.")}
    else{sv.dataset.saved="1";sv.disabled=false;sv.setAttribute("aria-disabled","true");sv.textContent="Saved ✓"}
    if(!aw.away&&document.activeElement===document.body)sv.focus()}
   catch(e){
    if(ambigErr(e)){toast("Save may have landed — checking before you retry…");const ok=await refreshState();
     const rel=acctRel(name0,sid0,home0,scope0,scopeId0),sameAcct=rel!=="changed";
     const sentTitle=[...text].slice(0,60).join(""),sentContent=[...text].slice(0,20000).join("");
     const found=ok&&sameAcct&&lastState&&(lastState.artifacts||[]).some(a=>a.kind==="reply"&&a.title===sentTitle&&a.content===sentContent);
     const otherKind=ok&&sameAcct&&lastState&&(lastState.artifacts||[]).some(a=>a.kind!=="reply"&&a.content===sentContent);
     const otherTitle=ok&&sameAcct&&lastState&&(lastState.artifacts||[]).some(a=>a.kind==="reply"&&a.title!==sentTitle&&a.content===sentContent);
     const beyond=ok&&sameAcct&&lastState&&lastState.counts&&lastState.counts.artifacts>(lastState.artifacts||[]).length;
     if(found){sv.dataset.saved="1";sv.disabled=false;sv.setAttribute("aria-disabled","true");sv.textContent="Saved ✓";
      toast("It landed — saved ✓")}
     else{sv.disabled=false;
      toast(!ok?"Refresh failed — check your connection before saving again.":!sameAcct?"Account changed while saving — check Artifacts in "+origHome(name0)+" before saving again.":otherTitle?"That text is saved under another title — saving again adds another copy.":otherKind?"That text is saved under another kind — saving again adds a reply copy.":beyond?"Not in the visible list — it may be beyond it (full or pinned list); check Artifacts before saving again.":"Not visible in Artifacts — saving again will not duplicate it.")}}
    else{sv.disabled=false;toast("Save failed: "+e.message)}
    if(document.activeElement===document.body&&(!aw.away||!aw.lastOther))sv.focus({preventScroll:aw.away})}
   finally{aw.stop()}};row.appendChild(sv);
  d.appendChild(row)}
const _add=add;
add=function(text,who,tool,suggestions,thinking){const d=_add(text,who,tool,suggestions,thinking);
 if(who==="devon"&&tool!=="inflight"&&tool!=="error")appendDevonActions(d,text);
 return d};
function blobB64(blob){return new Promise((res,rej)=>{const r=new FileReader();
 r.onload=()=>res(String(r.result).split(",")[1]||"");r.onerror=rej;
 r.readAsDataURL(blob)})}
async function postVoice(blob){const gen0=_acctGen,sid0=sid,chat0=activeChat;const headers={"content-type":"application/json"};
 if(k.value)headers["x-devon-owner-key"]=k.value;
 const r=await fetch("/api/voice",{method:"POST",headers,body:JSON.stringify({
  audio_b64:await blobB64(blob),mime:blob.type||"audio/webm",session:sid0,chat_id:chat0,
  idempotency_key:(crypto.randomUUID?crypto.randomUUID():"v-"+Date.now())})});
 const d=await r.json();if(d.error)throw new Error(d.error);d._genStale=gen0!==_acctGen;return d}
let recorder=null,recChunks=[];
const micBtn=document.getElementById("mic");
async function toggleMic(){if(recorder&&recorder.state==="recording"){recorder.stop();return}
 if(!navigator.mediaDevices||!window.MediaRecorder){
  add("Voice notes need a browser with microphone recording — try Chrome.","devon","voice");return}
 let stream;try{stream=await navigator.mediaDevices.getUserMedia({audio:true})}
 catch(e){add("Mic permission was blocked — allow the microphone and tap 🎙 again.","devon","voice");return}
 recChunks=[];recorder=new MediaRecorder(stream);
 recorder.ondataavailable=e=>{if(e.data.size)recChunks.push(e.data)};
 recorder.onstop=async()=>{stream.getTracks().forEach(t=>t.stop());
  micBtn.classList.remove("rec");micBtn.textContent="🎙";
  const blob=new Blob(recChunks,{type:recorder.mimeType||"audio/webm"});
  const note=add("🎙 Voice note — transcribing…","you");
  const au=document.createElement("audio");au.controls=true;
  au.src=URL.createObjectURL(blob);note.appendChild(au);
  chatEl.scrollTop=chatEl.scrollHeight;
  try{const d=await postVoice(blob);
   if(d._genStale){note.childNodes[0].textContent="🎙 Voice note";toast("Account changed — that voice reply landed in your original home.");return}
   note.childNodes[0].textContent="🎙 "+d.transcript;
   add(d.reply,"devon",null,d.suggestions,d.thinking);render(d.state);
   speak(d.spoken||d.reply);
  }catch(e){note.childNodes[0].textContent="🎙 Voice note";
   add("I couldn't use that voice note: "+e.message,"devon","voice")}};
 recorder.start();micBtn.classList.add("rec");micBtn.textContent="⏹";
 setTimeout(()=>{if(recorder&&recorder.state==="recording")recorder.stop()},60000)}
micBtn.onclick=toggleMic;
// Call: hands-free listen -> think -> speak loop, explicit state machine.
// Phases: idle|connecting|greeting|listening|thinking|speaking|muted|error
let callOn=false,callMuted=false,recog=null,callPhase="idle",callGen=0,
 recogWatch=null,recogRetries=0,listenPending=false;
const callEl=document.getElementById("call"),callStatus=document.getElementById("callstatus"),
 callSub=document.getElementById("callsub"),callAva=document.getElementById("callava");
function callState(st,sub){callStatus.textContent=st;if(sub)callSub.textContent=sub;
 callAva.className="callava"+(st.startsWith("Listening")?" listening":
  st.startsWith("Devon is speaking")?" speaking":"")}
function setPhase(ph){callPhase=ph;callEl.dataset.phase=ph}
function stopRecog(){clearTimeout(recogWatch);recogWatch=null;
 if(recog){const r=recog;recog=null;r.onresult=r.onerror=r.onend=null;
  try{r.stop()}catch(_){}}}
function stopCallRec(){if(callRec&&callRec.state==="recording")try{callRec.stop()}catch(_){}}
async function callTurn(text){const gen=callGen;
 if(!callOn||callPhase!=="listening"||!text)return;
 setPhase("thinking");callState("Devon is thinking…",text);
 const d=await send(text);if(!callOn||gen!==callGen)return;
 if(d&&d._genStale){callState("Account changed","That reply landed in your original home.");if(callMuted)setPhase("muted");else listen();return}
 setPhase("speaking");
 callState("Devon is speaking…",cleanSpoken(d&&d.reply).slice(0,220));
 await speak(d&&d.reply);if(!callOn||gen!==callGen)return;
 if(callMuted){setPhase("muted");callState("Muted","Tap 🎙 to talk again.")}
 else listen()}
function listen(){if(!callOn)return;
 if(callMuted){setPhase("muted");return}
 if(callPhase==="thinking"||callPhase==="speaking"||callPhase==="greeting"){
  listenPending=true;return}
 listenPending=false;setPhase("listening");
 const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!SR){recordCallTurn();return}
 stopRecog();const gen=callGen;const r=new SR();recog=r;
 r.lang="en-US";r.interimResults=true;r.continuous=false;
 callState("Listening…","Talk naturally — pause when you're done.");
 const armWatch=()=>{clearTimeout(recogWatch);recogWatch=setTimeout(()=>{
   if(!callOn||gen!==callGen||callPhase!=="listening"||callMuted)return;
   stopRecog();recogRetries++;
   if(recogRetries>=1){recordCallTurn()}else{recogRetries++;listen()}},12000)};
 armWatch();
 r.onresult=e=>{if(gen!==callGen)return;armWatch();
  let fin="",inter="";
  for(const x of e.results){if(x.isFinal)fin+=x[0].transcript;else inter+=x[0].transcript}
  if(inter)callSub.textContent=inter;
  if(fin.trim()){recogRetries=0;stopRecog();callTurn(fin.trim())}};
 r.onerror=e=>{if(!callOn||gen!==callGen)return;clearTimeout(recogWatch);
  if(e.error==="not-allowed"||e.error==="service-not-allowed"){stopRecog();recordCallTurn()}
  else if(e.error==="aborted"){}
  else if(!callMuted&&callPhase==="listening"&&recogRetries<1){recogRetries++;
   setTimeout(()=>{if(gen===callGen)listen()},700)}
  else if(!callMuted&&callPhase==="listening")recordCallTurn()};
 r.onend=()=>{if(!callOn||gen!==callGen||callMuted||callPhase!=="listening")return;
  clearTimeout(recogWatch);
  if(recogRetries<1){recogRetries++;
   setTimeout(()=>{if(gen===callGen&&callPhase==="listening"&&!callMuted)listen()},350)}
  else recordCallTurn()};
 try{r.start()}catch(_){if(recogRetries<1){recogRetries++;
   setTimeout(()=>{if(gen===callGen)listen()},600)}else recordCallTurn()}}
async function recordCallTurn(){const gen=callGen;
 if(!callOn||callMuted||!callStream)return;
 setPhase("listening");
 callState("Listening…","Talk, then pause — Devon answers out loud.");
 const chunks=[];let rec;
 try{rec=new MediaRecorder(callStream)}catch(e){
  setPhase("error");
  callState("Call audio unavailable","This browser can't record — use 🎙 voice notes in chat.");return}
 callRec=rec;rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
 let stopped=false;const stopRec=()=>{if(!stopped&&rec.state==="recording"){
  stopped=true;try{rec.stop()}catch(_){}}};
 // Silence-aware chunking: stop after speech + 1.2s quiet, cap 15s, no-speech 8s.
 let analyser=null;try{const AC=window.AudioContext||window.webkitAudioContext;
  if(AC){const ctx=new AC();const src=ctx.createMediaStreamSource(callStream);
   analyser=ctx.createAnalyser();analyser.fftSize=512;src.connect(analyser);
   rec._ctx=ctx}}catch(_){}
 const t0=Date.now();let heard=false,quietSince=0;
 const tick=setInterval(()=>{if(gen!==callGen||callMuted||!callOn){clearInterval(tick);return}
  const el=Date.now()-t0;
  if(analyser){const buf=new Uint8Array(analyser.frequencyBinCount);
   analyser.getByteTimeDomainData(buf);
   let sum=0;for(const v of buf)sum+=(v-128)*(v-128);
   const rms=Math.sqrt(sum/buf.length);
   if(rms>6){heard=true;quietSince=0}
   else if(heard){if(!quietSince)quietSince=Date.now();
    else if(Date.now()-quietSince>1200){clearInterval(tick);stopRec();return}}}
  if(el>15000||(!heard&&el>8000)){clearInterval(tick);stopRec()}},250);
 rec.onstop=async()=>{clearInterval(tick);
  if(rec._ctx)try{rec._ctx.close()}catch(_){}
  if(!callOn||gen!==callGen||callMuted)return;
  const blob=new Blob(chunks,{type:rec.mimeType||"audio/webm"});
  if(blob.size<1200||!heard&&analyser){setTimeout(()=>{if(gen===callGen)recordCallTurn()},400);return}
  setPhase("thinking");callState("Devon is thinking…","");
  try{const d=await postVoice(blob);
   if(!callOn||gen!==callGen)return;
   if(d._genStale){callState("Account changed","That reply landed in your original home.");setPhase("listening");recordCallTurn();return}
   add("🎙 "+d.transcript,"you");add(d.reply,"devon",null,d.suggestions,d.thinking);render(d.state);
   setPhase("speaking");
   callState("Devon is speaking…",cleanSpoken(d.reply).slice(0,220));
   await speak(d.spoken||d.reply);
  }catch(e){if(gen===callGen)callState("Didn't catch that","Talk again — Devon is listening.")}
  if(!callOn||gen!==callGen)return;
  if(callMuted){setPhase("muted")}else recordCallTurn()};
 rec.start()}
let callStream=null,callRec=null;
async function startCall(){if(callOn)return;callGen++;const gen=callGen;
 callOn=true;callMuted=false;recogRetries=0;listenPending=false;
 setPhase("connecting");callEl.classList.add("open");
 document.getElementById("callmute").textContent="🎙";
 document.getElementById("callmute").setAttribute("aria-pressed","false");
 callState("Connecting…","Devon is picking up — allow the microphone.");
 ttsOn=true;paintTts();
 try{callStream=await navigator.mediaDevices.getUserMedia({audio:true})}
 catch(e){callOn=false;setPhase("ended");
  callState("Mic blocked","Allow the microphone for this site, then tap 📞 again.");
  setTimeout(()=>{if(gen===callGen&&!callOn)callEl.classList.remove("open")},2600);
  return}
 if(!callOn||gen!==callGen)return;
 setPhase("greeting");callState("Devon is speaking…","Hey, it's Devon. Talk to me.");
 await speak("Hey, it's Devon. Talk to me.");
 if(!callOn||gen!==callGen)return;
 if(callMuted){setPhase("muted");callState("Muted","Tap 🎙 to talk again.")}
 else listen()}
function endCall(){if(!callOn&&(callPhase==="idle"||callPhase==="ended"))return;
 const wasOn=callOn;callGen++;callOn=false;callMuted=false;listenPending=false;setPhase("ended");speakGen++;
 callEl.classList.remove("open");stopRecog();stopCallRec();
 if(callStream){callStream.getTracks().forEach(t=>t.stop());callStream=null}
 if(window.speechSynthesis)speechSynthesis.cancel();
 if(wasOn)add("📞 Call ended.","devon","voice.call")}
document.getElementById("callbtn").onclick=startCall;
document.getElementById("callend").onclick=endCall;
document.getElementById("callmute").onclick=e=>{if(!callOn)return;
 callMuted=!callMuted;
 e.target.textContent=callMuted?"🔇":"🎙";
 e.target.setAttribute("aria-pressed",String(callMuted));
 if(callMuted){stopRecog();stopCallRec();speakGen++;
  if(window.speechSynthesis)speechSynthesis.cancel();
  if(callPhase==="listening"||callPhase==="speaking"||callPhase==="greeting"){setPhase("muted");
   callState("Muted","Tap 🎙 to talk again.")}}
 else if(callPhase==="muted"||listenPending){listenPending=false;listen()}};
q.value=localStorage.getItem("devon-draft")||"";
function qPaint(){document.getElementById("qcount").textContent=q.value.length+"/2000";
 q.style.height="44px";q.style.height=Math.min(120,Math.max(44,q.scrollHeight))+"px";
 localStorage.setItem("devon-draft",q.value)}
q.addEventListener("input",qPaint);qPaint();
q.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&imeKey(e)){e.preventDefault();return}if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send()}});
["Do my day: plan my tomorrow","Research desk: AI agents on a server","Money desk: save up for a goal in 30 days","my jobs","what do you know about me?","brief me","/game","help"].forEach(c=>{
 const b=document.createElement("button");b.className="chip";b.textContent=c;b.onclick=()=>send(c);
 document.getElementById("chips").appendChild(b)});

// --- Complete system UI ---
async function apiPost(path,body){
 if(authBusy&&!["/api/auth","/api/locale","/api/search"].includes(path))
  throw new Error("Account action running — wait for it, then retry.");
 const headers={"content-type":"application/json"};const gen0=_acctGen;
 if(k.value)headers["x-devon-owner-key"]=k.value;
 const _sid0=body&&body._sid0;if(body)delete body._sid0;
 const d=await fetchJsonTimeout(path,{method:"POST",headers,body:JSON.stringify({session:_sid0||sid,...body})},30000);
 if(d.error)throw new Error(d.error);
 d._genStale=gen0!==_acctGen;
 if(!d._genStale&&(d.artifacts||d.settings||d.tasks))render(d);return d}
const renderFresh=d=>{if(d&&!d._genStale)render(d)};
function download(name,text,type){const a=document.createElement("a");
 a.href=URL.createObjectURL(new Blob([text],{type:type||"text/markdown"}));
 a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)}
function applySettings(st){const set=st.settings||{},idn=st.identity||{};
 if(idn.language){document.documentElement.lang=idn.language;
  document.documentElement.dir=["ar","he","fa","ur"].includes(idn.language)?"rtl":"ltr"}
 const osReduced=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
 /* light-aurora-v1: default aurora/auto/light = light aurora (never black,
    OS dark does not force it); saved midnight respected as deep violet. */
 document.body.classList.toggle("midnight",set.theme==="midnight");
 document.body.classList.toggle("light",set.theme!=="midnight");
  document.body.classList.toggle("reduced",set.reduced_motion!=null?!!set.reduced_motion:osReduced);
 if(typeof set.voice==="boolean"&&set.voice!==window._srvVoice){window._srvVoice=set.voice;ttsOn=set.voice;try{localStorage.setItem("devon-tts",ttsOn?"on":"off")}catch(e){}paintTts()}
 const ob=document.getElementById("onboard");
 if(ob){const was=ob.classList.contains("open");const open=!((st.identity||{}).name)&&localStorage.getItem("devon-onboard")!=="done"&&((st.counts||{}).jobs||0)>=1;
  ob.classList.toggle("open",open);if(open&&!was){const oe=ob.querySelector(".oberr");if(oe)oe.textContent=""}}}
const openArtifacts=new Set();
function renderArtifacts(st){const el=document.getElementById("artifacts");if(!el)return;
 el.querySelectorAll("details[data-artid]").forEach(d=>{
  if(d.open)openArtifacts.add(d.dataset.artid);else openArtifacts.delete(d.dataset.artid)});
 const qv=(document.getElementById("artsearch").value||"").toLowerCase();
 const all=st.artifacts||[];const ids=new Set(all.map(a=>String(a.id)));
 for(const id of [...openArtifacts])if(!ids.has(String(id)))openArtifacts.delete(id);
 const rows=all.filter(a=>!qv||qv.split(/\s+/).every(w=>w==="pinned"?!!a.pinned
  :((a.title||"")+" "+(a.content||"")).toLowerCase().includes(w)));
 el.innerHTML=rows.length?rows.map(a=>'<details class="item job" data-artid="'+esc(a.id)+'" data-artversion="'+esc(a.version||1)+'"'+(openArtifacts.has(a.id)?" open":"")+'><summary><b>'+(a.pinned?"📌 ":"")+esc(a.title)
  +'</b><div class="muted">'+esc(a.kind)+' · v'+esc(a.version||1)+' · '+esc(a.created)+'</div></summary>'
  +(a.summary?'<div class="item">'+esc(a.summary)+'</div>':"")+(a.kind==="image"&&st.gallery?(()=>{const g=st.gallery.find(x=>(a.content||"").includes(x.id));return g?'<img class="genimg" alt="Generated image" src="'+g.data_uri+'">':""})():"")
  +'<div class="jobplan">'+esc(a.content)+'</div><div class="rowbtns">'
  +'<button class="mini" data-artpin="'+esc(a.id)+'">'+(a.pinned?"Unpin":"Pin")+'</button>'
  +'<button class="mini" data-artren="'+esc(a.id)+'">Rename</button>'
  +'<button class="mini" data-artdl="'+esc(a.id)+'">Download .md</button>'
  +'<button class="mini" data-artcont="'+esc(a.id)+'">Continue</button>'
  +'<button class="mini" data-artdel="'+esc(a.id)+'">Delete</button>'
  +'<button class="mini" data-artclose="'+esc(a.id)+'">Close</button></div></details>').join("")
  :(qv?'<div class="item muted">No artifacts match “'+esc(qv)+'” — clear the search to see all.</div>'
   :'<div class="item muted">No artifacts yet — finish a door job, or Save artifact on any reply.</div>');
 el.querySelectorAll("details[data-artid]").forEach(d=>d.addEventListener("toggle",()=>{
  if(d.open)openArtifacts.add(d.dataset.artid);else openArtifacts.delete(d.dataset.artid)}));
 el.querySelectorAll("[data-artclose]").forEach(b=>b.onclick=()=>{
  openArtifacts.delete(b.dataset.artclose);
  const d=el.querySelector('details[data-artid="'+CSS.escape(b.dataset.artclose)+'"]');
  if(d){d.open=false;d.querySelector("summary")?.focus()}});
 const artGo=async(b,body,focusSel,verify)=>{const beforeN=lastState&&lastState.counts?lastState.counts.artifacts:null;let name0=account,sid0=sid,home0=_homeId,scope0=_scope,scopeId0=_scopeId;if(window._artBusy){toast("Artifact change running — wait a moment.");return false}
  window._artBusy=true;b.disabled=true;const aw=awayWatch(b);
  const refocus=preferBtn=>{const ae=document.activeElement;
   if(aw.away){const lo=aw.lastOther;if(!lo&&(ae===document.body||!document.contains(ae))){const n=focusSel?el.querySelector(focusSel):null;if(n&&!n.disabled)n.focus({preventScroll:true});else{const as=document.getElementById("artsearch");if(as)as.focus({preventScroll:true})}}
    if(lo&&(ae===document.body||!document.contains(ae))){let done=false;const artRel=lo.id==="artsearch"||(lo.dataset&&(lo.dataset.artid||Object.keys(lo.dataset).some(k=>k.startsWith("art"))))||lo.tagName==="SUMMARY";
     if(lo.id==="artsearch"){const n=document.getElementById("artsearch");if(n){n.focus();done=true}}
     if(!done&&lo.dataset)for(const k of["artpin","artdel","artren","artdl","artcont","artclose"]){if(lo.dataset[k]){const n=el.querySelector("[data-"+k+'="'+escSel(lo.dataset[k])+'"]');if(n){n.focus();done=true;break}}}
     if(!done&&lo.tagName==="SUMMARY"&&lo.parentElement&&lo.parentElement.dataset&&lo.parentElement.dataset.artid){const d=el.querySelector('details[data-artid="'+escSel(lo.parentElement.dataset.artid)+'"] summary');if(d){d.focus();done=true}}
     if(!done&&lo.tagName==="DETAILS"&&lo.dataset&&lo.dataset.artid){const d=el.querySelector('details[data-artid="'+escSel(lo.dataset.artid)+'"] summary');if(d){d.focus();done=true}}
     if(!done&&document.contains(lo)&&lo.focus){lo.focus({preventScroll:true});done=true}
     if(!done&&artRel){const as=document.getElementById("artsearch");if(as)as.focus()}}return}
   if(ae===document.body||ae===b||!document.contains(ae)){
    const n=focusSel?el.querySelector(focusSel):null;
    if(preferBtn&&document.contains(b)&&!b.disabled)b.focus();else if(n&&!n.disabled)n.focus();else{const as=document.getElementById("artsearch");if(as)as.focus()}}};
  try{if(!home0&&!scopeId0){const _g0=_acctGen,_s0=sid;const _ok=await refreshState();if(!_ok||_g0!==_acctGen||_s0!==sid){b.disabled=false;toast("Account changed — try that artifact action again.");refocus(true);return false}name0=account;sid0=sid;home0=_homeId;scope0=_scope;scopeId0=_scopeId}await apiPost("/api/artifacts",body);
   if(!home0&&!scopeId0)await refreshState();
   if(acctRel(name0,sid0,home0,scope0,scopeId0)==="changed"){b.disabled=false;toast(!name0&&account?"Account changed — that change landed before the switch; check Artifacts.":"Account changed — that change landed in "+origHome(name0)+".");refocus(true);return false}
   refocus();return true}
  catch(e){b.disabled=false;
   if(ambigErr(e)){toast("That may have landed — checking before you retry…");
    const ok=await refreshState();
    const sameAcct=acctRel(name0,sid0,home0,scope0,scopeId0)!=="changed";
    const landed=ok&&sameAcct&&verify?verify(lastState,beforeN):null;
    toast(!ok?"Refresh failed — check your connection before retrying."
     :!sameAcct?"Account changed — check the artifact in "+origHome(name0)+" before retrying."
     :landed===true?"It landed ✓ — no need to retry."
     :landed===false?"It did not land — safe to retry."
     :"Refreshed — check the artifact before retrying.");
    refocus()}
   else{toast(e.message);if(aw.away)refocus();else if(document.activeElement===document.body&&document.contains(b))b.focus()}
   return false}
  finally{aw.stop();window._artBusy=false}};
 el.querySelectorAll("[data-artpin]").forEach(b=>b.onclick=()=>{
  artGo(b,{action:"pin",artifact_id:b.dataset.artpin},'[data-artpin="'+escSel(b.dataset.artpin)+'"]',
   ()=>null)});
 el.querySelectorAll("[data-artdel]").forEach(b=>b.onclick=()=>{if(confirm("Delete this artifact?"))
  artGo(b,{action:"delete",artifact_id:b.dataset.artdel},"",
   st=>(st.artifacts||[]).some(x=>String(x.id)===b.dataset.artdel)?false:null)});
 el.querySelectorAll("[data-artren]").forEach(b=>b.onclick=async()=>{
  const cur=((lastState.artifacts||[]).find(x=>String(x.id)===b.dataset.artren)||{}).title||"";
  const t=prompt("Rename artifact:",cur);if(t===null)return;
  const nt=normTitle(t),over=[...t.replace(/[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\u001c-\u001f\u0085]+/g," ").replace(/^ +| +$/g,"")].length>90;
  if(!nt){toast("Rename needs a title — kept the old one.");return}
  if(nt===normTitle(cur)){if(over)toast("Title is already at the 90-character limit — kept it.");return}
  const ok=await artGo(b,{action:"rename",artifact_id:b.dataset.artren,title:nt},
   '[data-artren="'+escSel(b.dataset.artren)+'"]',
   st=>{const a=(st.artifacts||[]).find(x=>String(x.id)===b.dataset.artren);
    return a?a.title===nt:null});
  if(ok&&over)toast("Title trimmed to 90 characters.")});
 el.querySelectorAll("[data-artdl]").forEach(b=>b.onclick=()=>{const a=(lastState.artifacts||[]).find(x=>x.id===b.dataset.artdl);
  if(a)download(a.title.replace(/[^\w-]+/g,"-")+".md","# "+a.title+"\n\n"+a.content)});
 el.querySelectorAll("[data-artcont]").forEach(b=>b.onclick=()=>{const a=(lastState.artifacts||[]).find(x=>x.id===b.dataset.artcont);
  if(a)send("Continue this artifact and finish the next step: "+a.title+" — "+(a.summary||a.content.slice(0,300)))})}
document.getElementById("artsearch").addEventListener("input",()=>{if(lastState)renderArtifacts(lastState)});
document.getElementById("artsearch").addEventListener("keydown",e=>{if(e.key==="Escape"&&!imeKey(e)&&e.target.value){e.preventDefault();e.stopPropagation();e.target.value="";if(lastState)renderArtifacts(lastState)}});
function renderNotes(st){const el=document.getElementById("notes");if(!el)return;
 el.innerHTML=(st.notes&&st.notes.length)?st.notes.slice().reverse().map((n,i)=>'<div class="item">'+esc(n.text)
  +' <button class="mini" data-delnote="'+((st.notes_offset||0)+st.notes.length-1-i)+'" aria-label="Delete note">✕</button>'
  +'<div class="muted">'+esc(n.t)+'</div></div>').join("")
  :'<div class="item muted">No notes yet — add one below, or say "note: …" in chat.</div>';
 el.querySelectorAll("[data-delnote]").forEach(b=>b.onclick=()=>mutGo(()=>apiPost("/api/notes",{action:"delete",index:+b.dataset.delnote})));paintMut()}
let mutBusy=false;function paintMut(){document.querySelectorAll("[data-task],[data-deltask],[data-delrem],[data-delnote],[data-delfact],#cleardone").forEach(x=>x.disabled=mutBusy)}
async function mutGo(fn){if(mutBusy){toast("One change at a time — wait for the last to land.");return}mutBusy=true;paintMut();const _g0=_acctGen;
 try{await fn()}catch(e){toast(e.message,_g0);await refreshState()}finally{mutBusy=false;paintMut()}}
function wireTasks(){paintMut();const once=(el,fn)=>()=>mutGo(fn);
 document.querySelectorAll("[data-task]").forEach(c=>c.onchange=once(c,()=>apiPost("/api/tasks",{action:"toggle",index:+c.dataset.task})));
 document.querySelectorAll("[data-deltask]").forEach(b=>b.onclick=once(b,()=>apiPost("/api/tasks",{action:"delete",index:+b.dataset.deltask})));
 document.querySelectorAll("[data-delrem]").forEach(b=>b.onclick=once(b,()=>apiPost("/api/tasks",{action:"delete_reminder",index:+b.dataset.delrem})));
 const add=document.getElementById("addtask");
 const addTask=async()=>{const el=document.getElementById("newtask"),v=el.value.trim();
  if(!v||el.dataset.busy)return;el.dataset.busy="1";
  try{await apiPost("/api/tasks",{action:"add",text:v,due:(document.getElementById("newtaskdue")||{}).value||""});
   const n=document.getElementById("newtask");if(n&&n.value.trim()===v)n.value=""}
  catch(err){toast(err.message)}finally{delete el.dataset.busy}};
 if(add){add.onclick=addTask;
  document.getElementById("newtask").addEventListener("keydown",e=>{if(e.key==="Enter"&&!imeKey(e))addTask()})}
 const cd=document.getElementById("cleardone");if(cd)cd.onclick=()=>mutGo(()=>apiPost("/api/tasks",{action:"clear_done"}));
 document.querySelectorAll("[data-delfact]").forEach(b=>b.onclick=once(b,()=>apiPost("/api/memory",{action:"delete_fact",text:b.dataset.delfact})))}
let localeCat=null;
async function loadLocale(){if(localeCat)return localeCat;
 const d=await apiPost("/api/locale",{action:"catalog"});localeCat=d.catalog;return localeCat}
function opt(v,label,sel){return '<option value="'+esc(v)+'"'+(v===sel?" selected":"")+'>'+esc(label)+'</option>'}
let _setSeq=0;
function renderSettings(st){const el=document.getElementById("settings");if(!el)return;
 if(el.dataset.dirty==="1"&&document.getElementById("set-save"))return;
 const set=st.settings||{},id=st.identity||{},seq=++_setSeq;
 const aeS=document.activeElement,focusS=aeS&&el.contains(aeS)&&aeS.id?aeS.id:"";
 let setPtr=false;const onSetPtr=()=>{setPtr=true};
 document.addEventListener("pointerdown",onSetPtr);
 if(!document.getElementById("set-save"))el.innerHTML='<p class="muted">Loading locale lists…</p>';
 loadLocale().then(cat=>{
  document.removeEventListener("pointerdown",onSetPtr);
  if(seq!==_setSeq||el.dataset.dirty==="1")return;
  const aeR=document.activeElement;
  const focusR=aeR&&el.contains(aeR)&&aeR.id?aeR.id:(aeR===document.body&&!setPtr?focusS:"");
  const selR=focusR&&aeR&&aeR.id===focusR?[aeR.selectionStart,aeR.selectionEnd]:null;
  const country=cat.countries.find(c=>c.code===id.country);
  const states=country?country.states:[];
  el.innerHTML='<div class="rowbtns"><button class="mini" id="detect-locale" type="button">📍 Detect from my connection</button>'
  +'<span class="muted" id="detectmsg"></span></div><div class="setgrid">'
  +'<label>Name<input id="set-name" value="'+esc(id.name||"")+'" autocomplete="name"></label>'
  +'<label>Pronouns<input id="set-pronouns" value="'+esc(id.pronouns||"")+'" placeholder="she/her, he/him, they/them"></label>'
  +'<label>Country / nation<select id="set-country">'+opt("","Choose country…",id.country||"")
   +cat.countries.map(c=>opt(c.code,c.name,id.country||"")).join("")+'</select></label>'
  +'<label>State / region<select id="set-state">'+opt("","Choose state…",id.state||"")
   +states.map(x=>opt(x,x,id.state||"")).join("")
   +(id.state&&!states.includes(id.state)?opt(id.state,id.state,id.state):"")+'</select></label>'
  +'<label>City<input id="set-city" list="citylist" value="'+esc(id.city||"")+'" placeholder="Your city">'
   +'<datalist id="citylist">'+states.map(x=>'<option value="'+esc(x)+'">').join("")+'</datalist></label>'
  +'<label>Timezone<select id="set-tz">'+opt("","Choose timezone…",id.timezone||"")
   +cat.timezones.map(t=>opt(t,t,id.timezone||"")).join("")+'</select></label>'
  +'<label>Language<select id="set-lang">'+opt("","Choose language…",id.language||"")
   +cat.languages.map(l=>opt(l.code,l.name+" ("+l.code+")",id.language||"")).join("")+'</select></label>'
  +'<label>Currency<select id="set-currency">'+opt("","Choose currency…",id.currency||"")
   +cat.currencies.map(c=>opt(c,c,id.currency||"")).join("")+'</select></label>'
  +'<label>Theme<select id="set-theme">'+["auto","aurora","light","midnight"].map(t=>opt(t,t==="auto"?"aurora light (default)":t==="aurora"?"aurora light":t==="midnight"?"midnight violet":t,set.theme)).join("")+'</select></label>'
  +'<label>Reply style<select id="set-style">'+["concise","balanced","detailed"].map(t=>opt(t,t,set.style)).join("")+'</select></label>'
  +'<label>Units<select id="set-units">'+opt("metric","Metric (km, °C, kg)",set.units)+opt("imperial","Imperial (mi, °F, lb)",set.units)+'</select></label>'
  +'<label>Date format<select id="set-datefmt">'+opt("dmy","31/12/2026",set.date_format)+opt("mdy","12/31/2026",set.date_format)+opt("ymd","2026-12-31",set.date_format)+'</select></label>'
  +'<label>Time format<select id="set-timefmt">'+opt("24h","24-hour (14:30)",set.time_format)+opt("12h","12-hour (2:30 PM)",set.time_format)+'</select></label>'
  +'<label>Week starts<select id="set-week">'+["monday","sunday","saturday"].map(t=>opt(t,t[0].toUpperCase()+t.slice(1),set.week_start)).join("")+'</select></label>'
  +'</div>'
  +'<label class="muted"><input type="checkbox" id="set-voice" '+(set.voice?"checked":"")+'> Spoken replies</label> '
  +'<label class="muted"><input type="checkbox" id="set-sugg" '+(set.suggestions?"checked":"")+'> Next-step suggestions</label> '
  +'<label class="muted"><input type="checkbox" id="set-motion" '+(set.reduced_motion?"checked":"")+'> Reduced motion</label> '
  +'<label class="muted"><input type="checkbox" id="set-notify" '+(set.notifications?"checked":"")+'> Notifications</label>'
  +'<div class="rowbtns"><button class="mini" id="set-save">Save settings</button>'
  +'<button class="mini" id="exportdata">Export my data</button></div>'
  +(account?'<div class="rowbtns"><button class="mini" id="recovery">Get recovery code</button>'
    +'<button class="mini" id="logoutall">Log out everywhere</button>'
    +'<button class="mini" id="delacct">Delete account</button></div><p class="muted" id="setmsg"></p>'
   :'<p class="muted">Create an account on the Account page for recovery code, logout-everywhere and account deletion. '
    +'Forgot password? Use your recovery code: <button class="mini" id="resetpw">Reset with code</button></p><p class="muted" id="setmsg"></p>');
  const msg=t=>{const m=document.getElementById("setmsg");if(m)m.textContent=t};
  const setTouched=new Set();
  el.querySelectorAll("input,select").forEach(x=>{const mark=()=>{el.dataset.dirty="1";if(x.id)setTouched.add(x.id)};x.addEventListener("input",mark);x.addEventListener("change",mark)});
  if(focusR){const n=document.getElementById(focusR);if(n){n.focus();
   if(selR&&n.setSelectionRange)try{n.setSelectionRange(selR[0],selR[1])}catch(e){}}}
  const fillStates=code=>{const c=cat.countries.find(x=>x.code===code);
   const sel=document.getElementById("set-state");
   sel.innerHTML=opt("","Choose state…","")+(c?c.states.map(x=>opt(x,x,"")).join(""):"");
   document.getElementById("citylist").innerHTML=c?c.states.map(x=>'<option value="'+esc(x)+'">').join(""):"";
   return c};
  document.getElementById("set-country").onchange=e=>{const c=fillStates(e.target.value);
   if(c){if(!setTouched.has("set-tz"))document.getElementById("set-tz").value=c.timezone;
    if(!setTouched.has("set-currency"))document.getElementById("set-currency").value=c.currency;
    if(c.languages[0]&&!setTouched.has("set-lang"))document.getElementById("set-lang").value=c.languages[0]}};
  let detectSeq=0;
  document.getElementById("detect-locale").onclick=async e=>{
   const btn=e.target;if(btn.disabled)return;btn.disabled=true;const dseq=++detectSeq;
   const dm=document.getElementById("detectmsg");dm.textContent="Detecting…";
   try{const d=await apiPost("/api/locale",{action:"detect",browser:{
     timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||"",
     language:navigator.language||""}});
    if(dseq!==detectSeq)return;
    const x=d.detected||{};
    const curCountry=document.getElementById("set-country").value;
    const countryClash=!!(x.country&&curCountry&&curCountry!==x.country&&setTouched.has("set-country"));
    const setFree=id=>!setTouched.has(id)&&!countryClash;
    if(x.country&&setFree("set-country")){document.getElementById("set-country").value=x.country;
     const keepState=document.getElementById("set-state").value;fillStates(x.country);
     if(keepState){const sel0=document.getElementById("set-state");
      if(![...sel0.options].some(o=>o.value===keepState))sel0.add(new Option(keepState,keepState));
      sel0.value=keepState}}
    if(x.state&&setFree("set-state")){const sel=document.getElementById("set-state");
     if(![...sel.options].some(o=>o.value===x.state))sel.add(new Option(x.state,x.state));
     sel.value=x.state}
    if(x.city&&setFree("set-city"))document.getElementById("set-city").value=x.city;
    if(x.timezone&&setFree("set-tz"))document.getElementById("set-tz").value=x.timezone;
    if(x.currency&&setFree("set-currency"))document.getElementById("set-currency").value=x.currency;
    if(x.language&&setFree("set-lang")&&cat.languages.some(l=>l.code===x.language))
     document.getElementById("set-lang").value=x.language;
    el.dataset.dirty="1";
    dm.textContent=countryClash?"Detected place differs from the country you picked — kept yours, check then Save ✓"
     :setTouched.size?"Detect kept the fields you already edited — check, then Save ✓"
     :x.source==="ip"?("Detected: "+[x.city,x.state,x.country_name].filter(Boolean).join(", ")+" — check, then Save ✓")
     :x.source==="browser"?"Connection location hidden — filled from your phone timezone/language. Check, then Save ✓"
     :"Could not detect — pick from the lists.";
   }catch(e){if(dseq===detectSeq)dm.textContent=e.message}
   finally{if(dseq===detectSeq)btn.disabled=false}};
  document.getElementById("set-save").onclick=async()=>{try{
    const notify=document.getElementById("set-notify").checked,
     voice=document.getElementById("set-voice").checked;
    const saveBody={action:"update",
     settings:{theme:document.getElementById("set-theme").value,
      style:document.getElementById("set-style").value,
      voice:document.getElementById("set-voice").checked,
      suggestions:document.getElementById("set-sugg").checked,
      notifications:notify&&("Notification" in window)&&Notification.permission==="granted",
      reduced_motion:document.getElementById("set-motion").checked,
      units:document.getElementById("set-units").value,
      date_format:document.getElementById("set-datefmt").value,
      time_format:document.getElementById("set-timefmt").value,
      week_start:document.getElementById("set-week").value},
     profile:{name:document.getElementById("set-name").value,
      pronouns:document.getElementById("set-pronouns").value,
      country:document.getElementById("set-country").value,
      state:document.getElementById("set-state").value,
      city:document.getElementById("set-city").value,
      timezone:document.getElementById("set-tz").value,
      language:document.getElementById("set-lang").value,
      currency:document.getElementById("set-currency").value}};
    saveBody._sid0=sid;
    if(notify&&"Notification" in window&&Notification.permission==="default")
     await Notification.requestPermission();
    saveBody.settings.notifications=notify&&("Notification" in window)&&Notification.permission==="granted";
    await apiPost("/api/settings",saveBody);
    delete el.dataset.dirty;
    ttsOn=voice;window._srvVoice=ttsOn;try{localStorage.setItem("devon-tts",ttsOn?"on":"off")}catch(e){}paintTts();msg("Settings saved ✓");toast("Settings saved ✓");
   }catch(e){el.dataset.dirty="1";msg(e.message);toast(e.message)}};
  document.getElementById("exportdata").onclick=async e=>{const b=e.target;
   if(b.disabled)return;b.disabled=true;
   try{const d=await apiPost("/api/export",{});
    download("devon-export.json",JSON.stringify(d,null,2),"application/json")}
   catch(err){msg(err.message)}finally{b.disabled=false}};
  const rec=document.getElementById("recovery");
  if(rec)rec.onclick=async()=>{const pw=prompt("Confirm your password for a recovery code:");if(!pw)return;
   try{const d=await apiPost("/api/auth",{action:"recovery_code",username:account,password:pw});
    msg("Recovery code (save it now, shown once): "+d.recovery_code)}catch(e){msg(e.message)}};
  const la=document.getElementById("logoutall");if(la)la.onclick=()=>authGo("logout_all");
  const da=document.getElementById("delacct");
  if(da)da.onclick=async()=>{if(!confirm("Delete your account and home permanently? Export first if unsure."))return;
   const pw=prompt("Confirm your password to delete:");if(!pw)return;
   try{await apiPost("/api/auth",{action:"delete_account",username:account,password:pw});
    acctSwitchClear(false);try{localStorage.removeItem("devon-state-cache");localStorage.removeItem("devon-auth");localStorage.removeItem("devon-sid");localStorage.removeItem("devon-chat")}catch(e){}await cacheBkClear();location.reload()}catch(e){msg(e.message)}};
  const rp=document.getElementById("resetpw");
  if(rp)rp.onclick=async()=>{const u=prompt("Username:");if(!u)return;
   const code=prompt("Recovery code:");if(!code)return;
   const pw=prompt("New password (8+):");if(!pw)return;
   try{await apiPost("/api/auth",{action:"reset_password",username:u,password:pw,recovery_code:code});
    msg("Password reset ✓ — log in on the Account page.")}catch(e){msg(e.message)}}
 }).catch(e=>{document.removeEventListener("pointerdown",onSetPtr);
  if(seq!==_setSeq)return;
  el.innerHTML='<p class="muted">Locale lists failed to load: '+esc(e.message)+'</p>'})}
function paintHits(boxId,attr,hits,inputId){const box=document.getElementById(boxId);
 const ae=document.activeElement,hadFocus=!!(ae&&box.contains(ae));
 const keepKey=hadFocus&&ae.dataset?ae.dataset.hkey:null;
 const hkey=h=>h.kind+"|"+(h.id||"")+"|"+h.title;
 box.innerHTML=hits.length?hits.map((h,i)=>'<button type="button" class="hitbtn" data-'+attr+'="'+i+'" data-hkey="'+esc(hkey(h))+'"><b>'
  +esc(h.kind)+'</b> \u00b7 '+esc(h.title)+'<div class="muted">'+esc(h.snippet||"")+'</div></button>').join("")
  :'<div class="item muted">No hits \u2014 try fewer words, or ask Devon in chat.</div>';
 if(hadFocus){const n=keepKey?[...box.querySelectorAll(".hitbtn")].find(b=>b.dataset.hkey===keepKey):null;
  if(n)n.focus();else if(inputId)document.getElementById(inputId).focus()}}
function hitKeys(e,boxId,inputId){if(imeKey(e))return;const box=document.getElementById(boxId);
 const btns=[...box.querySelectorAll(".hitbtn")];if(!btns.length)return;
 const i=btns.indexOf(document.activeElement);
 if(e.key==="ArrowDown"){e.preventDefault();(btns[i+1]||btns[0]).focus()}
 else if(e.key==="ArrowUp"&&i>=0){e.preventDefault();
  if(i===0)document.getElementById(inputId).focus();else btns[i-1].focus()}}
function openPalette(){lastFocus=document.activeElement;paletteSeq++;clearTimeout(paletteTimer);
 document.getElementById("palettehits").innerHTML='<div class="item muted">Type at least 2 characters — tap a hit to open it. Esc closes.</div>';
 document.getElementById("palette").classList.add("open");
 const pq=document.getElementById("paletteq");pq.value="";pq.focus()}
function closePalette(){paletteSeq++;clearTimeout(paletteTimer);document.getElementById("palette").classList.remove("open");
 if(lastFocus&&lastFocus.focus)lastFocus.focus({preventScroll:true})}
document.getElementById("searchbtn").onclick=openPalette;
document.getElementById("paletteclose").onclick=closePalette;
document.getElementById("palette").addEventListener("click",e=>{
 if(e.target.id==="palette")closePalette()});
let paletteTimer=null,paletteSeq=0;
document.getElementById("palette").addEventListener("keydown",e=>hitKeys(e,"palettehits","paletteq"));
document.getElementById("paletteq").addEventListener("input",e=>{
 clearTimeout(paletteTimer);const seq=++paletteSeq;const query=e.target.value.trim();
 if(query.length<2){document.getElementById("palettehits").innerHTML=
  '<div class="item muted">Type at least 2 characters — tap a hit to open it. Esc closes.</div>';return}
 paletteTimer=setTimeout(async()=>{
  let d;try{d=await apiPost("/api/search",{query})}catch(err){if(seq===paletteSeq)document.getElementById("palettehits").innerHTML='<div class="item muted">Search failed: '+esc(err.message)+'</div>';return}
  if(seq!==paletteSeq)return;
  const hits=d.hits||[];
  paintHits("palettehits","phit",hits,"paletteq");
  document.querySelectorAll("[data-phit]").forEach(b=>b.onclick=()=>{const h=hits[+b.dataset.phit];
   closePalette();
   if(h.kind==="chat"&&h.id)selectChat(h.id);
   else if(h.kind==="artifact"){showPage("artifacts");
    const as=document.getElementById("artsearch");as.value=h.title;if(lastState)renderArtifacts(lastState);locateHit(h.title)}
   else{showPage(h.kind==="task"?"tasks":h.kind==="note"?"notes":"memory");locateHit(h.title)}})},250)});
let locateSeq=0,locateEl=null;function locateHit(title){const seq=++locateSeq;if(locateEl){locateEl.style.outline="";locateEl=null}
 const startScene=document.body.dataset.scene,startFocus=document.activeElement;
 setTimeout(()=>{if(seq!==locateSeq||document.body.dataset.scene!==startScene)return;
 const norm=x=>String(x||"").toLowerCase().replace(/\s+/g," ").trim();
 const full=norm(title),needle=full.slice(0,120);
 if(!needle){toast("Found it in search, but it has no title to locate here — ask Devon in chat to recall it.");return}
 const rx=new RegExp("(^|[^a-z0-9])"+needle.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"([^a-z0-9]|$)");
 let best=null,bestScore=0,bestLen=1e9;
 for(const el of document.querySelectorAll(".page.active .item,.page.active .job,.page.active .taskrow")){
  const txt=norm(el.textContent);let sc=0;
  const bnd=i=>i>=txt.length||!/[\p{L}\p{N}]/u.test(txt[i]);
  if(txt===full)sc=100;
  else if(txt.startsWith(full)&&bnd(full.length))sc=95;
  else if(full.length<=120&&rx.test(txt))sc=80;
  if(sc>bestScore||(sc===bestScore&&sc>0&&txt.length<bestLen)){best=el;bestScore=sc;bestLen=txt.length}}
 if(best){best.scrollIntoView({block:"center"});locateEl=best;best.style.outline="2px solid var(--cyan)";
  const foc=best.querySelector("summary")||best;if(foc===best&&!best.hasAttribute("tabindex"))best.setAttribute("tabindex","-1");
  const aeNow=document.activeElement;
  if(aeNow===startFocus||aeNow===document.body)try{foc.focus({preventScroll:true})}catch(e){}
  setTimeout(()=>{if(seq===locateSeq){best.style.outline="";locateEl=null}},2500);return}
 toast("Found it in search, but it is not in the items shown here — ask Devon in chat to recall it.")},60)}
document.addEventListener("keydown",e=>{if(imeKey(e))return;if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){
 e.preventDefault();openPalette()}
 if(e.key==="Escape"){const t=document.getElementById("talk");
  if(document.getElementById("palette").classList.contains("open")){closePalette();return}
  if(t.classList.contains("fullscreen")&&!document.fullscreenElement){
   t.classList.remove("fullscreen");paintFull();return}
  closeDrawer();
  if(document.getElementById("onboard").classList.contains("open")){
   localStorage.setItem("devon-onboard","done");
   document.getElementById("onboard").classList.remove("open")}}}); // Esc never ends a call
let searchTimer=null,searchSeq=0;
document.getElementById("globalsearch").addEventListener("keydown",e=>{if(e.key==="Escape"&&!imeKey(e)&&e.target.value){e.preventDefault();e.stopPropagation();e.target.value="";searchSeq++;clearTimeout(searchTimer);document.getElementById("searchhits").innerHTML="";return}hitKeys(e,"searchhits","globalsearch")});
document.getElementById("searchhits").addEventListener("keydown",e=>hitKeys(e,"searchhits","globalsearch"));
document.getElementById("globalsearch").addEventListener("input",e=>{
 const query=e.target.value.trim(),seq=++searchSeq;
 clearTimeout(searchTimer);
 if(!query){document.getElementById("searchhits").innerHTML="";return}
 searchTimer=setTimeout(async()=>{
  let d;try{d=await apiPost("/api/search",{query})}catch(err){
   if(seq===searchSeq)document.getElementById("searchhits").innerHTML=
    '<div class="item muted">Search failed: '+esc(err.message)+'</div>';return}
  if(seq!==searchSeq)return;
  const hits=d.hits||[];
  paintHits("searchhits","hit",hits,"globalsearch");
  document.querySelectorAll("[data-hit]").forEach(b=>b.onclick=()=>{const h=hits[+b.dataset.hit];
   if(h.kind==="chat"&&h.id)selectChat(h.id);
   else if(h.kind==="artifact"){showPage("artifacts");
    const as=document.getElementById("artsearch");as.value=h.title;if(lastState)renderArtifacts(lastState);locateHit(h.title)}
   else{showPage(h.kind==="task"?"tasks":h.kind==="note"?"notes":"memory");locateHit(h.title)}})},250)});
const obTouched=new Set();
["ob-country","ob-state","ob-city","ob-tz","ob-lang"].forEach(id=>{
 const n=document.getElementById(id);if(!n)return;
 n.addEventListener("input",()=>obTouched.add(id));
 n.addEventListener("change",()=>obTouched.add(id))});
window._obDetect=loadLocale().then(async cat=>{
 const oc=document.getElementById("ob-country"),os=document.getElementById("ob-state");
 /* selects hold only placeholders until catalog lands; city/name are
    never rebuilt, so there is no typed select value to preserve here */
 oc.innerHTML=opt("","Choose country…","")+cat.countries.map(c=>opt(c.code,c.name,"")).join("");
 document.getElementById("ob-tz").innerHTML=opt("","Choose timezone…","")+cat.timezones.map(t=>opt(t,t,"")).join("");
 document.getElementById("ob-lang").innerHTML=opt("","Choose language…","")+cat.languages.map(l=>opt(l.code,l.name+" ("+l.code+")","")).join("");
 oc.onchange=()=>{const c=cat.countries.find(x=>x.code===oc.value);
  os.innerHTML=opt("","Choose state…","")+(c?c.states.map(x=>opt(x,x,"")).join(""):"");
  if(c){if(!obTouched.has("ob-tz"))document.getElementById("ob-tz").value=c.timezone;
   if(c.languages[0]&&!obTouched.has("ob-lang"))document.getElementById("ob-lang").value=c.languages[0]}};
 try{const d=await apiPost("/api/locale",{action:"detect",browser:{
   timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||"",language:navigator.language||""}});
  const x=d.detected||{};
  const obClash=!!(x.country&&oc.value&&oc.value!==x.country&&obTouched.has("ob-country"));
  const obFree=id=>!obClash&&!obTouched.has(id)&&!(document.getElementById(id)||{}).value;
  if(x.country&&obFree("ob-country")){oc.value=x.country;
   const c1=cat.countries.find(y=>y.code===oc.value);
   os.innerHTML=opt("","Choose state…","")+(c1?c1.states.map(y=>opt(y,y,"")).join(""):"");
   if(c1){if(obFree("ob-tz"))document.getElementById("ob-tz").value=c1.timezone;
    if(c1.languages[0]&&obFree("ob-lang"))document.getElementById("ob-lang").value=c1.languages[0]}}
  if(x.state&&obFree("ob-state")){if(![...os.options].some(o=>o.value===x.state))os.add(new Option(x.state,x.state));os.value=x.state}
  if(x.city&&obFree("ob-city"))document.getElementById("ob-city").value=x.city;
  if(x.timezone&&obFree("ob-tz"))document.getElementById("ob-tz").value=x.timezone;
  if(x.language&&obFree("ob-lang")&&cat.languages.some(l=>l.code===x.language))document.getElementById("ob-lang").value=x.language;
  document.getElementById("ob-detectmsg").textContent=x.source==="ip"
   ?"Detected: "+[x.city,x.state,x.country_name].filter(Boolean).join(", ")+" — change anything that is wrong."
   :"Filled from your phone timezone/language — pick your country, state and city.";
 }catch(e){document.getElementById("ob-detectmsg").textContent="Pick your country, state, city, timezone and language."}
}).catch(()=>{});
document.getElementById("ob-skip").onclick=async()=>{if(obBusy){toast("Saving — wait a moment.");return}
 obBusy=true;try{await Promise.race([window._obDetect||Promise.resolve(),
  new Promise(r=>setTimeout(r,3000))])}catch(e){}obBusy=false;
 localStorage.setItem("devon-onboard","done");
 document.getElementById("onboard").classList.remove("open");
 const gv=id=>(document.getElementById(id)||{}).value||"";
 try{await apiPost("/api/settings",{action:"update",profile:{
  country:gv("ob-country"),state:gv("ob-state"),city:gv("ob-city"),
  timezone:gv("ob-tz"),language:gv("ob-lang")}})}catch(e){}
 toast("Skipped — Devon kept your detected place, timezone and language.")};
let obBusy=false;document.getElementById("ob-save").onclick=async()=>{if(obBusy)return;obBusy=true;const obBtn=document.getElementById("ob-save");obBtn.disabled=true;
 const oe0=document.querySelector("#onboard .oberr");if(oe0)oe0.textContent="";
 try{
 await apiPost("/api/settings",{action:"update",profile:{
  name:document.getElementById("ob-name").value,country:document.getElementById("ob-country").value,
  state:document.getElementById("ob-state").value,city:document.getElementById("ob-city").value,
  timezone:document.getElementById("ob-tz").value,language:document.getElementById("ob-lang").value}});
 localStorage.setItem("devon-onboard","done");document.getElementById("onboard").classList.remove("open");
 toast("Locked in — briefs, weather and plans now use your city and timezone.");scrollToChat();
 add("Locked in — briefs, weather and plans now use your city and timezone.","devon");
 }catch(e){toast(e.message);const ob=document.getElementById("onboard");if(ob&&!ob.querySelector(".oberr")){const d=document.createElement("p");d.className="muted oberr";(ob.querySelector(".modalcard")||ob).appendChild(d)}const oe=ob&&ob.querySelector(".oberr");if(oe){oe.setAttribute("role","alert");oe.textContent=e.message}}finally{obBusy=false;obBtn.disabled=false}};
document.getElementById("attachbtn").onclick=()=>document.getElementById("attach").click();
document.getElementById("attach").addEventListener("change",async e=>{
 const f=e.target.files[0];e.target.value="";if(!f)return;
 if(f.size>60000){add("That file is over 60KB — trim it and attach again.","devon","error");return}
 try{const text=await f.text();
  await apiPost("/api/artifacts",{action:"create",title:f.name,content:text,kind:"file"});
  const draft=q.value.trim(),prefix="Use this file ("+f.name+") and finish the job: \n",
   suffix=draft?"\n\nMy draft: "+draft:"",
   budget=Math.max(0,2000-prefix.length-suffix.length);
  q.value=(prefix+text.slice(0,Math.min(1400,budget))+suffix).slice(0,2000);
  if(budget<Math.min(1400,text.length))toast("File excerpt trimmed so your draft fits whole.");
  qPaint();q.focus()}
 catch(err){add("Attach failed: "+err.message,"devon","error")}});
document.getElementById("exportchat").onclick=()=>{
 if(!lastState){toast("Still loading — try export again in a moment.");return}
 if(inflight||authBusy||chatsBusy){toast("Something is still loading — wait, then export.");return}
 if(lastState.active_chat&&activeChat&&lastState.active_chat!==activeChat){toast("Chat switch still loading — wait, then export.");return}
 const rows=lastState.chat||[];
 if(!rows.length){toast("Nothing to export yet — this chat is empty.");return}
 const total=Math.max(rows.length,Number(lastState.chat_total)||rows.length);
 toast("Exporting "+rows.length+" of "+total+" turns"+(total>rows.length?" (only the latest "+rows.length+" are loaded here).":"."));
 download("devon-chat.md",rows.map(c=>"**You:** "+c.you+"\n\n**Devon:** "+c.devon).join("\n\n---\n\n"))};
document.getElementById("clearbtn").onclick=()=>{if(!q.value){toast("Composer already empty.");return}q.value="";localStorage.removeItem("devon-draft");qPaint();q.focus();toast("Draft cleared.")};
// --- Offline agent: deterministic local brain + queued sync ---
function outboxOps(){try{return JSON.parse(localStorage.getItem("devon-outbox")||"[]")}catch(e){return[]}}
function cacheBind(s){s=String(s||"");let h1=0xdeadbeef,h2=0x41c6ce57;for(let i=0;i<s.length;i++){const c=s.charCodeAt(i);h1=Math.imul(h1^c,2654435761);h2=Math.imul(h2^c,1597334677)}h1=Math.imul(h1^(h1>>>16),2246822507)^Math.imul(h2^(h2>>>13),3266489909);h2=Math.imul(h2^(h2>>>16),2246822507)^Math.imul(h1^(h1>>>13),3266489909);return (h2>>>0).toString(16).padStart(8,"0")+(h1>>>0).toString(16).padStart(8,"0")}

function _sha256Bytes(msg){const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 let H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
 const bytes=Array.from(msg);const bitLen=bytes.length*8;
 bytes.push(0x80);while(bytes.length%64!==56)bytes.push(0);
 for(let i=7;i>=0;i--)bytes.push(Math.floor(bitLen/Math.pow(2,i*8))%256);
 const rr=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let off=0;off<bytes.length;off+=64){const w=new Array(64);
  for(let i=0;i<16;i++)w[i]=(bytes[off+i*4]<<24)|(bytes[off+i*4+1]<<16)|(bytes[off+i*4+2]<<8)|bytes[off+i*4+3];
  for(let i=16;i<64;i++){const s0=rr(w[i-15],7)^rr(w[i-15],18)^(w[i-15]>>>3);
   const s1=rr(w[i-2],17)^rr(w[i-2],19)^(w[i-2]>>>10);
   w[i]=(w[i-16]+s0+w[i-7]+s1)|0}
  let[a,b,c,d,e,f,g,h]=H;
  for(let i=0;i<64;i++){const S1=rr(e,6)^rr(e,11)^rr(e,25);
   const ch=(e&f)^(~e&g);const t1=(h+S1+ch+K[i]+w[i])|0;
   const S0=rr(a,2)^rr(a,13)^rr(a,22);const mj=(a&b)^(a&c)^(b&c);
   const t2=(S0+mj)|0;h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0}
  H=[(H[0]+a)|0,(H[1]+b)|0,(H[2]+c)|0,(H[3]+d)|0,(H[4]+e)|0,(H[5]+f)|0,(H[6]+g)|0,(H[7]+h)|0]}
 const out=[];H.forEach(x=>{for(let i=3;i>=0;i--)out.push((x>>>(i*8))&255)});return out}
function _hmacSha256Hex(key,msg){const enc=new TextEncoder();
 let k=Array.from(enc.encode(String(key||"")));
 if(k.length>64)k=_sha256Bytes(k);while(k.length<64)k.push(0);
 const ipad=k.map(x=>x^0x36),opad=k.map(x=>x^0x5c);
 const inner=_sha256Bytes(ipad.concat(Array.from(enc.encode(msg))));
 return _sha256Bytes(opad.concat(inner)).map(x=>x.toString(16).padStart(2,"0")).join("")}
function cacheMac(s,bk,exp,w,t,n,f){const _j=JSON.stringify([w,t,n,f]);
 // bk is a random device secret kept in IndexedDB + memory only,
 // never localStorage and never derived from sid/scope pseudonyms:
 // a localStorage dump (sid + cache record) cannot forge a record.
 return _hmacSha256Hex(bk,String(s||"")+"|"+exp+"|"+_j)}
let _cacheBkMem="";let _cacheBkChain=Promise.resolve();let _cacheBkGen=0;let _cacheBkPersisted=false;let _cacheBkStaleSince=0;let _cacheBkVerifiedAt=0;
const _IDB_ERR="\u0000idb-error";
function _cacheIdb(mode,fn){return new Promise(res=>{
 let _settled=false,_tx=null;
 const _done=v=>{if(_settled)return;_settled=true;clearTimeout(_to);res(v)};
 const _to=setTimeout(()=>{try{if(_tx)_tx.abort()}catch(e){}_done(_IDB_ERR)},3000);
 try{
 const r=indexedDB.open('devon-page',1);
 r.onupgradeneeded=()=>{r.result.createObjectStore('kv')};
 r.onerror=()=>_done(_IDB_ERR);r.onblocked=()=>_done(_IDB_ERR);
 r.onsuccess=()=>{if(_settled){try{r.result.close()}catch(e){}return}
  try{_tx=r.result.transaction('kv',mode);
  const q=fn(_tx.objectStore('kv'));
  q.onsuccess=()=>_done(q.result);q.onerror=()=>_done(_IDB_ERR);
  _tx.onabort=()=>_done(_IDB_ERR)}catch(e){_done(_IDB_ERR)}}}catch(e){_done(_IDB_ERR)}})}
function _cacheBkValid(v){return typeof v==="string"&&/^[0-9a-f]{64}$/.test(v)}
function _cacheBkMint(){const b=new Uint8Array(32);
 (crypto.getRandomValues?crypto:window.crypto).getRandomValues(b);
 return Array.from(b,x=>x.toString(16).padStart(2,"0")).join("")}
function _cacheBkOp(fn){const run=_cacheBkChain.then(fn,fn);
 _cacheBkChain=run.catch(()=>{});return run}
const _storedSidOk=s=>{try{const a=localStorage.getItem("devon-auth");
  const b=localStorage.getItem("devon-sid");
  return !!s&&(!a||a===s)&&(!b||b===s)&&!!(a||b)}catch(e){return false}};
function _bkClearPending(){try{const v=localStorage.getItem("devon-bk-clear");return v==="1"||/^[0-9]{10,}$/.test(v||"")}catch(e){return false}}
function _bkGenLS(){try{return parseInt(localStorage.getItem("devon-bk-gen")||"0",10)||0}catch(e){return 0}}
function cacheBkLoad(){const g=_cacheBkGen;return _cacheBkOp(async()=>{
 const _g0=_bkGenLS();
 const v=await _cacheIdb('readonly',st=>st.get('cachebk'));
 if(_bkGenLS()!==_g0){_cacheBkMem="";_cacheBkPersisted=false;
  cacheBkLoad();return ""} // clear landed mid-read: never adopt
 // A clear during load wins: never resurrect the cleared bk.
 if(g!==_cacheBkGen)return _cacheBkMem;
 if(_bkClearPending()){_cacheBkMem="";_cacheBkPersisted=false;
  if(v!==_IDB_ERR&&!_cacheBkValid(v)){
   // Planted/stale flag with nothing to clear: self-heal now.
   try{localStorage.removeItem("devon-bk-clear")}catch(e){}
   _cacheBkStaleSince=0;return ""}
  cacheBkClear();return ""} // unverified clear: retry, never adopt
 if(v===_IDB_ERR){if(_cacheBkMem&&!_cacheBkStaleSince)
   _cacheBkStaleSince=Date.now();
  return _cacheBkMem} // transient IDB failure != clear (grace-bounded)
 _cacheBkStaleSince=0;_cacheBkVerifiedAt=Date.now();
 if(_cacheBkValid(v)){_cacheBkMem=v;_cacheBkPersisted=true}
 else{_cacheBkMem="";_cacheBkPersisted=false}
 return _cacheBkMem})}
function _cacheBkLock(fn){let _ran=false;const _once=()=>{if(_ran)return _cacheBkMem;_ran=true;return fn()};
 try{if(typeof navigator!=="undefined"&&navigator.locks&&navigator.locks.request)
  return navigator.locks.request("devon-cachebk",_once).catch(()=>_once())}catch(e){}
 // No Web Locks (old Safari): LS lease serializes mint/clear across
 // tabs; fail closed (never run unserialized), renew while running.
 return (async()=>{const _id=Date.now()+"-"+Math.random().toString(36).slice(2);
  const _deadline=Date.now()+20000;let _held=false;
  while(Date.now()<_deadline){
   try{const _cur=JSON.parse(localStorage.getItem("devon-bk-lock")||"null");
    const _exp=_cur&&typeof _cur.exp==="number"&&isFinite(_cur.exp)
     ?_cur.exp:0;
    if(!_cur||_exp<Date.now()||_exp>Date.now()+15000){
     localStorage.setItem("devon-bk-lock",
      JSON.stringify({id:_id,exp:Date.now()+5000}));
     await new Promise(r=>setTimeout(r,60)); // settle vs racing tab
     const _back=JSON.parse(localStorage.getItem("devon-bk-lock")||"null");
     if(_back&&_back.id===_id){_held=true;break}}
   }catch(e){return ""} // LS unavailable: fail closed, no mint/clear
   await new Promise(r=>setTimeout(r,40+Math.random()*60))}
  if(!_held)return ""; // lease timeout: pending flag/load retries
  const _renew=setInterval(()=>{try{const _cur=JSON.parse(
     localStorage.getItem("devon-bk-lock")||"null");
    if(_cur&&_cur.id===_id)localStorage.setItem("devon-bk-lock",
     JSON.stringify({id:_id,exp:Date.now()+5000}))}catch(e){}},2000);
  try{return await _once()}
  finally{clearInterval(_renew);try{const _cur=JSON.parse(
     localStorage.getItem("devon-bk-lock")||"null");
    if(_cur&&_cur.id===_id)localStorage.removeItem("devon-bk-lock")}
   catch(e){}}})()}
function cacheBkEnsure(){const g=_cacheBkGen;return _cacheBkLock(()=>_cacheBkOp(async()=>{
 if(_bkClearPending()){cacheBkClear();return ""}
 if(_cacheBkMem&&_cacheBkPersisted){
  // Revalidate: a cross-tab clear/rotation + load error must not
  // leave this tab writing under a dead bk.
  const rv=await _cacheIdb('readonly',st=>st.get('cachebk'));
  if(rv===_IDB_ERR){if(!_cacheBkStaleSince)
    _cacheBkStaleSince=Date.now();return ""} // unverified: no write
  if(rv===_cacheBkMem){_cacheBkStaleSince=0;
   _cacheBkVerifiedAt=Date.now();return _cacheBkMem}
  if(_cacheBkValid(rv)){_cacheBkMem=rv;return rv} // rotation adopted
  _cacheBkMem="";_cacheBkPersisted=false;return ""} // cleared elsewhere
 if(_cacheBkMem){const put0=await _cacheIdb('readwrite',
   st=>st.put(_cacheBkMem,'cachebk'));
  if(put0!==_IDB_ERR&&put0!==null)_cacheBkPersisted=true;return _cacheBkMem}
 const v=await _cacheIdb('readonly',st=>st.get('cachebk'));
 if(v===_IDB_ERR)return ""; // unknown truth: never mint over it
 if(g!==_cacheBkGen)return _cacheBkMem; // cleared mid-ensure
 if(_cacheBkValid(v)){_cacheBkMem=v;_cacheBkPersisted=true;return v}
 const bk=_cacheBkMint();
 const put=await _cacheIdb('readwrite',st=>st.put(bk,'cachebk'));
 if(g!==_cacheBkGen)return _cacheBkMem;
 if(put===null||put===_IDB_ERR)return ""; // unverified mint
 const back=await _cacheIdb('readonly',st=>st.get('cachebk'));
 if(back===_IDB_ERR)return "";
 if(g!==_cacheBkGen)return _cacheBkMem;
 if(back!==bk){ // peer mint won / clear landed: adopt truth
  if(_cacheBkValid(back)){_cacheBkMem=back;_cacheBkPersisted=true;return back}
  return ""}
 _cacheBkMem=bk;_cacheBkPersisted=true;_cacheBkStaleSince=0;
 _cacheBkVerifiedAt=Date.now();
 return bk}))}
function cacheBkClear(){_cacheBkGen++;_cacheBkMem="";_cacheBkPersisted=false;
 _cacheBkStaleSince=0;_cacheBkVerifiedAt=0;
 try{localStorage.setItem("devon-bk-gen",String(_bkGenLS()+1))}catch(e){}
 try{localStorage.removeItem("devon-cache-bind");
  localStorage.setItem("devon-bk-clear",String(Date.now()))}catch(e){}
 return _cacheBkLock(()=>_cacheBkOp(async()=>{
  // Verified clear only: pending flag (LS) survives reload/other
  // tabs until delete-or-rotate is read back; load/ensure refuse
  // to adopt or write under the old bk while it stands.
  for(let _round=0;_round<3;_round++){
   await _cacheIdb('readwrite',st=>st.delete('cachebk'));
   const v=await _cacheIdb('readonly',st=>st.get('cachebk'));
   if(v===_IDB_ERR)continue;
   if(!_cacheBkValid(v)){try{localStorage.removeItem("devon-bk-clear")}catch(e){}break}
   const _rot=_cacheBkMint();
   await _cacheIdb('readwrite',st=>st.put(_rot,'cachebk'));
   const back=await _cacheIdb('readonly',st=>st.get('cachebk'));
   if(back===_rot){try{localStorage.removeItem("devon-bk-clear")}catch(e){}break}}
  _cacheBkMem="";_cacheBkPersisted=false}))}
async function cacheWrite(cs,exp,w,t,n,f){const gen0=_acctGen;
 try{await cacheBkLoad();
  if(!_storedSidOk(cs))return; // stale tab: newer tab owns cache
  const bk=await cacheBkEnsure();
  if(!bk||gen0!==_acctGen||cs!==sid)return;
  localStorage.setItem("devon-state-cache",JSON.stringify(
   {v:26,exp:exp,bind:cacheBind(cs),
    mac:cacheMac(cs,bk,exp,w,t,n,f),wallet:w,tasks:t,notes:n,facts:f}));
  try{localStorage.removeItem("devon-cache-bind")}catch(e){}
 }catch(e){cacheClearOwn(cs)}}
function cacheDeleteIf(raw){const _del=()=>{try{if(localStorage.getItem("devon-state-cache")===raw)
  localStorage.removeItem("devon-state-cache")}catch(e){}};
 try{if(typeof navigator!=="undefined"&&navigator.locks&&navigator.locks.request){
  navigator.locks.request("devon-cache",_del).catch(_del);return}}catch(e){}
 _del()}
function cacheClearOwn(cs){let _raw=null;try{_raw=localStorage.getItem("devon-state-cache");
  if(!_raw)return;let c=null;try{c=JSON.parse(_raw)}catch(e){}
  // Foreign live cache is never deleted by a stale tab's failed
  // write. Clear only never-live records (unparseable, no string
  // bind, no finite exp) or our own expired/invalid record; our own
  // still-valid cache is kept stale rather than deleted.
  const _neverLive=!c||typeof c.bind!=="string"
   ||!(typeof c.exp==="number"&&isFinite(c.exp));
  const _ownStale=c&&c.bind===cacheBind(cs)
   &&!(c.v===26&&c.exp>Date.now());
  if(_neverLive||_ownStale)cacheDeleteIf(_raw)}catch(e){}}
function cachedState(){let _raw=null;try{_raw=localStorage.getItem("devon-state-cache");const c=JSON.parse(_raw||"null");
 const _bk=_cacheBkMem;
 if(_bk&&_cacheBkStaleSince&&(!_cacheBkVerifiedAt
   ||Date.now()-_cacheBkVerifiedAt>60000
   ||Date.now()<_cacheBkVerifiedAt))
  return null; // grace from last verification, rollback = expired
 if(!c||c.v!==26||!sid||!_bk||typeof c.exp!=="number"||!isFinite(c.exp)
  ||!(c.exp>Date.now())||c.exp>Date.now()+259260000||(_raw&&_raw.length>200000)
  ||c.bind!==cacheBind(sid)
  ||c.mac!==cacheMac(sid,_bk,c.exp,c.wallet,c.tasks,c.notes,c.facts)
  ||!(c.wallet==null||(typeof c.wallet==="number"&&isFinite(c.wallet)&&c.wallet>=0&&c.wallet<=1e9))
  ||!Array.isArray(c.tasks)||!Array.isArray(c.notes)||!Array.isArray(c.facts)
  ||c.tasks.length>50||c.notes.length>20||c.facts.length>50
  ||!c.tasks.every(x=>x&&typeof x==="object"&&typeof x.text==="string"&&x.text.length<=500&&(x.done==null||typeof x.done==="boolean")&&(x.due==null||(typeof x.due==="string"&&x.due.length<=32)))
  ||!c.notes.every(x=>(typeof x==="string"&&x.length<=500)||(x&&typeof x==="object"&&(x.text==null||(typeof x.text==="string"&&x.text.length<=500))))
  ||!c.facts.every(x=>typeof x==="string"&&x.length<=500)){
  // Foreign live cache (other bind, older version, type-confused)
  // is refused but never deleted by a stale tab: only an expired
  // record, or our own bind with a bad MAC, is cleared — and only
  // if unchanged since read (compare-and-delete vs cross-tab write).
  const _mine=c&&sid&&c.bind===cacheBind(sid);
  const _expired=c&&typeof c.exp==="number"&&isFinite(c.exp)
   &&c.exp<Date.now()-604800000; // foreign expired: 7d grace vs skew
  if(c&&(_expired||_mine))cacheDeleteIf(_raw);
  return null}
 return c}catch(e){cacheDeleteIf(_raw);return null}}
cacheBkLoad();
try{window.addEventListener("focus",()=>cacheBkLoad());
 document.addEventListener("visibilitychange",()=>{
  if(!document.hidden)cacheBkLoad()})}catch(e){}
async function queueOp(op){const gen0=_acctGen;op.op_id=op.op_id||("op-"+Date.now()+"-"+Math.random().toString(36).slice(2,8));
 const box=outboxOps();box.push(op);localStorage.setItem("devon-outbox",JSON.stringify(box.slice(-50)));
 paintOffline();
 try{const reg=await swReady();if(gen0!==_acctGen)return op;if(reg){const w=reg.active||reg.waiting||reg.installing;swSwitch(w,sid,box);
  if("sync" in reg)await reg.sync.register("devon-outbox")}}catch(e){}
 return op}
async function flushOutboxPage(){const box=outboxOps();if(!box.length||!navigator.onLine)return;const gen0=_acctGen,sid0=sid;
 try{const d=await fetchJsonTimeout("/api/offline",{method:"POST",headers:{"content-type":"application/json"},
   body:JSON.stringify({session:sid0,ops:box.map(m=>typeof m==="string"?{op_id:"pg-"+m.length,kind:"chat",text:m}:m)})},60000);
  if(gen0!==_acctGen)return;
  const left=box.filter((m,i)=>d.results&&d.results[i]&&d.results[i].status==="failed");
  localStorage.setItem("devon-outbox",JSON.stringify(left));paintOffline();
  const done=(d.results||[]).filter(r=>r.status==="done");
  if(done.length){toast("Back online — "+done.length+" offline item(s) synced ✓",gen0);
   done.forEach(r=>{if(r.reply)add(r.reply,"devon")});
   if(typeof refreshState==="function")refreshState()}}catch(e){}}
async function offlineBrain(msg){const low=msg.toLowerCase().trim();await cacheBkLoad();const st=cachedState()||{};
 const m=low.match(/^(?:calc|calculate)\s+([\d\s+\-*/().%]+)$/);
 if(m){try{const v=Function('"use strict";return('+m[1]+')')();
   return "Offline calc: "+m[1].trim()+" = "+v+" (local brain, no network needed)"}catch(e){return "Offline calc couldn't parse that — try calc 12*8"}}
 if(/^(time|what time|date|today)/.test(low))return "Offline: it's "+new Date().toLocaleString()+" on this device.";
 if(low.includes("wallet")||low.includes("balance"))return "Offline wallet: "+(st.wallet!=null?st.wallet+" coins (last synced)":"unknown — never synced yet")+".";
 if(low.includes("my tasks")||low==="tasks"){const t=(st.tasks||[]).filter(x=>x&&!x.done);
   return t.length?"Offline tasks ("+t.length+" open, last synced):\n"+t.map(x=>"• "+x.text).join("\n"):"No open tasks in last synced state."}
 if(low.includes("my notes")||low==="notes"){const n=st.notes||[];
   return n.length?"Offline notes:\n"+n.slice(-5).map(x=>"• "+(x.text||x)).join("\n"):"No notes in last synced state."}
 if(low.includes("what do you know")||low.includes("remember about me")){const f=st.facts||[];
   return f.length?"Offline memory (last synced):\n"+f.map(x=>"• "+x).join("\n"):"Nothing remembered in last synced state yet."}
 let mm=msg.match(/^remember that\s+(.+)/i);
 if(mm){queueOp({kind:"memory",text:mm[1]});return "Offline — remembered locally, will sync to your Devon home on reconnect ✓"}
 mm=msg.match(/^(?:add task|task:)\s+(.+)/i);
 if(mm){queueOp({kind:"task",text:mm[1]});return "Offline — task queued, syncs on reconnect ✓"}
 mm=msg.match(/^(?:note:|add note)\s+(.+)/i);
 if(mm){queueOp({kind:"note",text:mm[1]});return "Offline — note queued, syncs on reconnect ✓"}
 if(/dice|roll/.test(low))return "🎲 Offline dice: "+(1+Math.floor(Math.random()*6));
 if(/coin ?flip/.test(low))return "🪙 Offline coin: "+(Math.random()<.5?"Heads":"Tails");
 if(/slot|spin/.test(low)){const sym=["🍒","🍋","💎","⭐","🔔"];const r=[0,0,0].map(()=>sym[Math.floor(Math.random()*sym.length)]);
   return "🎰 Offline slots: "+r.join(" ")+(r[0]===r[1]&&r[1]===r[2]?" — JACKPOT (play coins settle on reconnect)":"")}
 if(/^(hi|hello|hey)\b/.test(low))return "Hey — I'm offline right now, but my local brain works: calc, time, wallet, tasks, notes, memory, dice/slots, and anything else queues and runs on reconnect.";
 if(low==="help")return "Offline help: calc 12*8 · my tasks · my notes · wallet · what do you know about me · remember that … · add task … · note: … · dice · coin flip · slots. AI jobs queue and execute on reconnect with a notification.";
 return null}
function paintOffline(){const el=document.getElementById("offline");if(!el)return;
 const n=outboxOps().length;
 if(navigator.onLine){el.style.display=n?"block":"none";
  el.textContent=n?("Back online — syncing "+n+" queued offline item(s)…"):""}
 else{el.style.display="block";
  el.textContent="You are offline — local brain active (calc, memory, tasks, notes, games). "+(n?n+" item(s) queued; ":"")+"AI jobs queue and run on reconnect."}}
window.addEventListener("online",()=>{paintOffline();flushOutboxPage()});
window.addEventListener("offline",paintOffline);paintOffline();
let installPrompt=null;
window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();installPrompt=e;
 document.getElementById("installbtn").hidden=false});
document.getElementById("installbtn").onclick=async()=>{if(installPrompt){installPrompt.prompt();installPrompt=null;
 document.getElementById("installbtn").hidden=true}};
document.getElementById("menubtn").onclick=()=>{
 document.getElementById("sidebar").classList.contains("open")?closeDrawer():openDrawer()};
document.getElementById("scrim").onclick=closeDrawer;
document.getElementById("tab-more").onclick=openDrawer;
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>showPage(b.dataset.tab));
const railBtn=document.getElementById("railbtn");
function paintRail(){const on=document.body.classList.contains("rail");
 railBtn.textContent=on?"⇥":"⇤";
 railBtn.setAttribute("aria-expanded",on?"false":"true");
 railBtn.setAttribute("aria-label",on?"Expand navigation":"Collapse navigation")}
if(localStorage.getItem("devon-rail")==="1")document.body.classList.add("rail");
paintRail();
railBtn.onclick=()=>{const on=document.body.classList.toggle("rail");
 localStorage.setItem("devon-rail",on?"1":"0");paintRail()};
document.querySelectorAll("#sidebar .navbtn").forEach(b=>{
  const label=(b.textContent||"").trim().replace(/\s+/g," ");
  if(label&&!b.getAttribute("aria-label")){b.setAttribute("aria-label",label);b.title=label}});
paintNav(curPage);
document.getElementById("backbtn").onclick=()=>showPage("landing");
document.getElementById("accountbtn").onclick=()=>showPage("account");
document.getElementById("sharedemo").onclick=async()=>{
 const text="Devon — a personal agent on a Fly Sprite. Give her a messy job: "+location.origin+"/?demo=1";
 try{if(navigator.share){await navigator.share({title:"Devon demo",text,url:location.origin+"/?demo=1"});toast("Shared ✓")}
 else{await navigator.clipboard.writeText(text);toast("Demo link copied ✓")}}catch(e){if(e.name!=="AbortError")toast("Share failed — copy the address bar link.")}};
document.getElementById("exportdemo").onclick=()=>{
 const st=lastState||{};const jr=st.judge_run||{};
 const lines=["# Devon demo export","",location.origin+"/?demo=1","",
  "Judge run: "+(jr.progress||"0/5")+" beats earned from real state","",
  "## Finished jobs"];
 (st.jobs||[]).forEach(j=>lines.push("- "+(j.job||"job")+" — receipt "+(j.receipt||"-")+" · artifact "+(j.artifact_id||"-")));
 if(!(st.jobs||[]).length)lines.push("- none yet — tap Finish it on the landing job");
 lines.push("","## Artifacts");
 (st.artifacts||[]).forEach(a=>lines.push("- "+(a.title||a.id||"artifact")));
 const blob=new Blob([lines.join("\n")],{type:"text/markdown"});
 const a=document.createElement("a");a.href=URL.createObjectURL(blob);
 a.download="devon-demo.md";a.click();URL.revokeObjectURL(a.href);toast("Demo exported ✓")};
document.getElementById("heroform").addEventListener("submit",async e=>{e.preventDefault();
 const v=document.getElementById("herojob").value.trim();if(!v)return;if(inflight){toast("Devon is on a job — your hero job is kept, tap Finish it when she is free.");return}
 const fb=document.getElementById("finishit");fb.disabled=true;fb.textContent="Working…";
 const hj0=document.getElementById("herojob"),seq0=window._heroSeq||0;
 try{const r=await send(v);const hj=document.getElementById("herojob");if(r&&hj===hj0&&hj.value.trim()===v&&(window._heroSeq||0)===seq0)delete hj.dataset.touched}finally{fb.disabled=false;fb.textContent="Finish it →"}});
document.addEventListener("input",e=>{if(e.target&&e.target.id==="herojob"){e.target.dataset.touched="1";window._heroSeq=(window._heroSeq||0)+1;e.target.dataset.touchedSeq=String(window._heroSeq)}});
document.addEventListener("keydown",e=>{if(e.target&&e.target.id==="herojob"&&e.key==="Enter"&&!e.shiftKey&&imeKey(e))e.preventDefault()});
window.heroExample=b=>{const hj=document.getElementById("herojob");const hv=hj.value.trim();const ex=[...document.querySelectorAll("[data-hero]")].map(x=>x.dataset.hero);const refused=authBusy||chatsBusy||(inflight&&sendQueue.length>=3);if(!refused&&(!hv||(!hj.dataset.touched&&(ex.includes(hv)||hv===(hj.defaultValue||"").trim()))))hj.value=b.dataset.hero;send(b.dataset.hero)};
document.getElementById("startchat").onclick=()=>{showPage("chat");q.focus()};
document.getElementById("startcall").onclick=startCall;
document.getElementById("startaccount").onclick=()=>showPage("account");
document.getElementById("gamebtn").onclick=()=>send("/game");
document.getElementById("imagebtn").onclick=()=>send("generate image of a purple robot ninja, anime style, portrait");
const addNote=async()=>{const el=document.getElementById("newnote"),v=el.value.trim();
 if(!v||el.dataset.busy)return;el.dataset.busy="1";
 try{await apiPost("/api/notes",{action:"add",text:v});if(el.value.trim()===v)el.value=""}
 catch(err){toast(err.message)}finally{delete el.dataset.busy}};
document.getElementById("addnote").onclick=addNote;
document.getElementById("newnote").addEventListener("keydown",e=>{if(e.key==="Enter"&&!imeKey(e))addNote()});
const addFact=async()=>{const el=document.getElementById("newfact"),v=el.value.trim();
 if(!v||el.dataset.busy)return;el.dataset.busy="1";
 try{await apiPost("/api/memory",{action:"add_fact",text:v});if(el.value.trim()===v)el.value=""}
 catch(err){toast(err.message)}finally{delete el.dataset.busy}};
document.getElementById("addfact").onclick=addFact;
document.getElementById("newfact").addEventListener("keydown",e=>{if(e.key==="Enter"&&!imeKey(e))addFact()});
const addJournal=async()=>{const el=document.getElementById("newjournal"),v=el.value.trim();
 if(!v||el.dataset.busy)return;el.dataset.busy="1";
 try{await apiPost("/api/notes",{action:"journal_add",text:v});if(el.value.trim()===v)el.value=""}
 catch(err){toast(err.message)}finally{delete el.dataset.busy}};
document.getElementById("addjournal").onclick=addJournal;
document.getElementById("newjournal").addEventListener("keydown",e=>{if(e.key==="Enter"&&!imeKey(e))addJournal()});
document.getElementById("nav-new").onclick=async()=>{
 await chatsGo("new","","");scrollToChat();q.focus()};
document.getElementById("nav-search").onclick=()=>showPage("search");
document.getElementById("nav-call").onclick=startCall;
document.querySelectorAll("[data-door]").forEach(b=>b.onclick=()=>send(b.dataset.door));
document.querySelectorAll("[data-page]").forEach(b=>b.onclick=()=>showPage(b.dataset.page));

// --- Phone permissions, background, Devon's browser ---
let swReg=null;
async function swReady(){if(!("serviceWorker" in navigator))return null;
 if(!swReg)swReg=await navigator.serviceWorker.register("/sw.js");
 await navigator.serviceWorker.ready;
 swSwitch(swReg.active,sid,outboxOps());
 return swReg}
swReady().catch(()=>{});
function b64uToBytes(s){const pad="=".repeat((4-s.length%4)%4);
 const raw=atob((s+pad).replace(/-/g,"+").replace(/_/g,"/"));
 return Uint8Array.from(raw,c=>c.charCodeAt(0))}
async function permState(name){try{if(!navigator.permissions)return "unknown";
 return (await navigator.permissions.query({name})).state}catch(e){return "unknown"}}
async function renderPerms(){const el=document.getElementById("perms");if(!el)return;
 const notif=("Notification" in window)?Notification.permission:"unsupported";
 const mic=await permState("microphone"),geo=await permState("geolocation");
 const installed=matchMedia("(display-mode: standalone)").matches;
 let sub=null,periodic="unsupported",bgsync="unsupported",persisted="unknown";
 try{const reg=await swReady();
  if(reg){if(reg.pushManager)sub=await reg.pushManager.getSubscription();
   if("sync" in reg)bgsync="available";
   if("periodicSync" in reg){periodic="available";
    const tags=await reg.periodicSync.getTags();
    if(tags.includes("devon-check"))periodic="registered (browser picks timing)"}}
  if(navigator.storage&&navigator.storage.persisted)
   persisted=await navigator.storage.persisted()?"yes":"no";
 }catch(e){}
 const row=(label,state,btn)=>'<div class="item"><b>'+label+'</b> — '+esc(String(state))
  +(btn?' <button class="mini" id="'+btn[0]+'" type="button">'+btn[1]+'</button>':"")+"</div>";
 el.innerHTML=
  row("📲 Install app",installed?"installed ✓":installPrompt?"ready to install":"use browser menu → Add to Home screen",
      installed?null:["perm-install","Install Devon"])
 +row("🔔 Notifications",notif+(sub?" · push subscribed ✓":" · push not subscribed"),
      ["perm-notify",sub?"Turn off push":"Enable notifications + push"])
 +(sub?row("✉️ Test push","sends a real notification to this phone",["perm-test","Send test"]):"")
 +row("🎙 Microphone",mic,["perm-mic","Test mic permission"])
 +row("📍 Location",geo,["perm-geo","Use my location"])
 +row("🔄 Background sync (offline outbox)",bgsync,["perm-bg","Register background work"])
 +row("⏰ Periodic check-in",periodic,null)
 +row("💾 Persistent storage",persisted,["perm-persist","Keep my data safe"])
 +'<label class="muted"><input type="checkbox" id="perm-proactive"> '
 +'Proactive morning check (tasks + reminders, pushed to this phone)</label>'
 +'<p class="muted">Honest limits: server checks run while Devon\'s Sprite is awake; '
 +'periodic sync timing is chosen by your phone browser; denied notifications = in-app only.</p>'
 +'<p class="muted" id="permmsg"></p>';
 const msg=t=>{const m=document.getElementById("permmsg");if(m)m.textContent=t};
 const pro=document.getElementById("perm-proactive");
 if(lastState&&lastState.settings)pro.checked=!!lastState.settings.proactive;
 pro.onchange=async()=>{try{await apiPost("/api/settings",
   {settings:{proactive:pro.checked}});
  msg(pro.checked?"Proactive morning check on ✓":"Proactive check off")}catch(e){msg(e.message)}};
 const ib=document.getElementById("perm-install");
 if(ib)ib.onclick=async()=>{if(installPrompt){installPrompt.prompt();
   const c=await installPrompt.userChoice;installPrompt=null;
   msg(c.outcome==="accepted"?"Installing ✓":"Install dismissed — menu → Add to Home screen")}
  else msg("No install prompt from this browser yet — menu (⋮) → Add to Home screen / Install app")};
 document.getElementById("perm-notify").onclick=async()=>{
  try{const reg=await swReady();
   if(!reg||!reg.pushManager){msg("Push unsupported in this browser — install Devon or use Chrome");return}
   const existing=await reg.pushManager.getSubscription();
   if(existing){await apiPost("/api/push",{action:"unsubscribe",endpoint:existing.endpoint});
    await existing.unsubscribe();msg("Push off for this phone");renderPerms();return}
   const perm=await Notification.requestPermission();
   if(perm!=="granted"){msg("Notifications "+perm+" — enable them in phone settings for Devon");renderPerms();return}
   const v=await apiPost("/api/push",{action:"vapid"});
   const s=await reg.pushManager.subscribe({userVisibleOnly:true,
     applicationServerKey:b64uToBytes(v.public_key)});
   await apiPost("/api/push",{action:"subscribe",subscription:s.toJSON()});
   swSwitch(reg.active,sid,outboxOps());
   msg("Notifications + push on ✓ — Devon can reach this phone when closed");
   renderPerms();
  }catch(e){msg(e.message)}};
 const tb=document.getElementById("perm-test");
 if(tb)tb.onclick=async()=>{try{await apiPost("/api/push",{action:"test"});
  msg("Test sent — watch your notification shade")}catch(e){msg(e.message)}};
 document.getElementById("perm-mic").onclick=async()=>{
  try{const s=await navigator.mediaDevices.getUserMedia({audio:true});
   s.getTracks().forEach(t=>t.stop());msg("Mic granted ✓ — voice notes and call ready")}
  catch(e){msg("Mic blocked — allow microphone for this site in phone settings")}
  renderPerms()};
 document.getElementById("perm-geo").onclick=()=>{
  if(!navigator.geolocation){msg("Location unsupported here");return}
  navigator.geolocation.getCurrentPosition(async p=>{
   msg("Location ✓ "+p.coords.latitude.toFixed(3)+", "+p.coords.longitude.toFixed(3)
     +" — Devon will use it for weather/local context");
   try{await apiPost("/api/memory",{action:"add_fact",
     text:"phone location approx "+p.coords.latitude.toFixed(2)+","+p.coords.longitude.toFixed(2)})}catch(e){}
   renderPerms()},
   ()=>{msg("Location denied — Devon keeps using your Settings city");renderPerms()},
   {timeout:10000})};
 document.getElementById("perm-bg").onclick=async()=>{
  try{const reg=await swReady();let bits=[];
   if(reg&&"sync" in reg){await reg.sync.register("devon-outbox");bits.push("offline outbox ✓")}
   if(reg&&"periodicSync" in reg){try{
     await reg.periodicSync.register("devon-check",{minInterval:12*60*60*1000});
     bits.push("periodic check-in ✓ (browser picks timing)")}
    catch(e){bits.push("periodic check-in refused by browser (install the app first)")}}
   msg(bits.length?bits.join(" · "):"Background sync unsupported in this browser");
   renderPerms()}catch(e){msg(e.message)}};
 document.getElementById("perm-persist").onclick=async()=>{
  try{const ok=navigator.storage&&navigator.storage.persist
    ?await navigator.storage.persist():false;
   msg(ok?"Persistent storage granted ✓":"Browser declined — installing the app usually grants it");
   renderPerms()}catch(e){msg(e.message)}}}
async function queueOffline(text){const gen0=_acctGen;try{const reg=await swReady();if(gen0!==_acctGen)return false;
 const box=JSON.parse(localStorage.getItem("devon-outbox")||"[]");
 box.push(text);localStorage.setItem("devon-outbox",JSON.stringify(box.slice(-10)));
 if(reg){swSwitch(reg.active,sid,box);
  if("sync" in reg)await reg.sync.register("devon-outbox")}
 return true}catch(e){return false}}
// --- Support page ---
let supportShot="";
document.getElementById("support-screenshot").onchange=e=>{const f=e.target.files[0];if(!f)return;
 if(f.size>650000){toast("Screenshot too big — under 650KB please");return}
 const r=new FileReader();r.onload=()=>{supportShot=r.result;
  document.getElementById("support-shot-name").textContent=f.name+" attached ✓"};r.readAsDataURL(f)};
function supportContext(){return{page:curPage||location.hash,build:document.title,
 ua:navigator.userAgent,viewport:innerWidth+"x"+innerHeight,
 online:String(navigator.onLine),lang:navigator.language}}
function renderTickets(rows,admin){const el=document.getElementById("support-out");
 if(!rows||!rows.length){el.innerHTML='<p class="muted">No tickets yet — report above and it tracks here.</p>';return}
 el.innerHTML=rows.map(t=>'<div class="item"><b>'+esc(t.id)+'</b> · '+esc(t.category)+' · <b>'+esc(t.status)+'</b> · '+esc(t.priority)+
  (admin&&t.username?' · '+esc(t.username):'')+'<br><b>'+esc(t.title)+'</b><br>'+esc(t.body||"")+
  (t.has_screenshot?'<br><span class="muted">📎 screenshot attached</span>':'')+
  '<br><span class="muted">'+esc(t.diagnosis||"")+'</span>'+
  (t.replies||[]).map(r=>'<div class="muted">'+esc(r.from)+': '+esc(r.text)+'</div>').join("")+
  '<div class="rowbtns"><input placeholder="Reply…" data-supreply="'+esc(t.id)+'" style="flex:1;padding:8px" aria-label="Reply to '+esc(t.id)+'">'+
  '<button class="mini" data-supsend="'+esc(t.id)+'" type="button">Reply</button>'+
  (admin?'<button class="mini" data-supresolve="'+esc(t.id)+'" type="button">Resolve</button>'
        :'<button class="mini" data-supclose="'+esc(t.id)+'" type="button">Close</button>')+'</div></div>').join("");
 el.querySelectorAll("[data-supsend]").forEach(b=>b.onclick=async()=>{
  const inp=el.querySelector('[data-supreply="'+b.dataset.supsend+'"]');
  await supportGo(admin?"admin_reply":"reply",{id:b.dataset.supsend,text:inp.value});loadSupport(admin)});
 el.querySelectorAll("[data-supclose]").forEach(b=>b.onclick=async()=>{
  await supportGo("close",{id:b.dataset.supclose});loadSupport(false)});
 el.querySelectorAll("[data-supresolve]").forEach(b=>b.onclick=async()=>{
  await supportGo("admin_status",{id:b.dataset.supresolve,status:"resolved"});loadSupport(true)})}
async function supportGo(action,extra){const headers={"content-type":"application/json"};
 if(k.value)headers["x-devon-owner-key"]=k.value;
 const d=await fetchJsonTimeout("/api/support",{method:"POST",headers,
  body:JSON.stringify(Object.assign({action,session:sid},extra||{}))},30000);
 if(d.error)throw new Error(d.error);return d}
async function loadSupport(admin){try{const d=await supportGo(admin?"admin_list":"list",{});
 renderTickets(d.tickets,admin)}catch(e){toast(e.message)}}
document.getElementById("support-refresh").onclick=()=>loadSupport(false);
document.getElementById("support-admin").onclick=()=>loadSupport(true);
document.getElementById("support-send").onclick=async()=>{
 const title=document.getElementById("support-title").value.trim();
 const body=document.getElementById("support-body").value.trim();
 if(!title&&!body){toast("Describe it first — title or details");return}
 const payload={category:document.getElementById("support-cat").value,title,body,
  context:supportContext(),screenshot:supportShot};
 if(!navigator.onLine){queueOp({kind:"support",title,body,category:payload.category,context:payload.context});
  toast("Offline — report queued, sends on reconnect ✓");return}
 try{const d=await supportGo("create",payload);
  toast("Ticket "+d.ticket.id+" — "+d.ticket.status+(d.merged?" (merged with your open ticket)":""));
  document.getElementById("support-title").value="";document.getElementById("support-body").value="";
  supportShot="";document.getElementById("support-shot-name").textContent="";
  loadSupport(false)}catch(e){toast(e.message)}};
// Devon's own browser page
let browserPage=null;
function renderBrowserPage(page){browserPage=page;
 const el=document.getElementById("browserout");if(!el)return;
 document.getElementById("browser-url").value=page.url;
 el.innerHTML='<h3>'+esc(page.title)+'</h3><p class="muted">'+esc(page.url)
  +' · HTTP '+esc(String(page.status||200))+'</p>'
  +(page.headings&&page.headings.length?'<p><b>'+page.headings.map(esc).join(" · ")+"</b></p>":"")
  +'<p>'+esc(page.text.slice(0,2400))+'</p>'
  +'<div class="rowbtns"><button class="mini" id="browser-snap" type="button">Download snapshot card</button>'
  +'<button class="mini" id="browser-watch" type="button">👀 Watch this page for changes</button></div>'
  +(page.links&&page.links.length?'<h4>Links Devon can follow</h4>'
    +page.links.slice(0,20).map((l,i)=>'<div class="item"><button class="mini" data-blink="'+i
      +'" type="button">'+esc(l.text)+'</button> <span class="muted">'+esc(l.url)+"</span></div>").join(""):"")
  +(page.forms&&page.forms.length?page.forms.map((f,fi)=>'<h4>Form ('+esc(f.method.toUpperCase())
    +' → '+esc(f.action)+")</h4>"
    +(f.has_password?'<p class="muted">Password form — Devon refuses to type credentials.</p>'
      :f.fields.map(x=>'<label class="muted">'+esc(x.name)
        +' <input data-bfield="'+fi+":"+esc(x.name)+'" type="text"></label> ').join("")
       +'<button class="mini" data-bform="'+fi+'" type="button">Submit via Devon</button>')).join(""):"");
 document.getElementById("browser-snap").onclick=()=>
  download("devon-browser-snapshot.svg",page.snapshot_svg||"","image/svg+xml");
 document.getElementById("browser-watch").onclick=async()=>{
  try{await apiPost("/api/watch",{action:"add",url:page.url,label:page.title});
   toast("Watching — Devon will push you if it changes 👀")}catch(e){toast(e.message)}};
 el.querySelectorAll("[data-blink]").forEach(b=>b.onclick=()=>
  browserGo(page.links[+b.dataset.blink].url));
 el.querySelectorAll("[data-bform]").forEach(b=>b.onclick=async()=>{
  const fi=b.dataset.bform,fields={};
  el.querySelectorAll('[data-bfield^="'+fi+':"]').forEach(i=>
   fields[i.dataset.bfield.split(":")[1]]=i.value);
  try{const d=await apiPost("/api/browser",{action:"submit",form:+fi,fields});
   renderBrowserPage(d.page)}catch(e){toast(e.message)}})}
async function browserGo(url){const el=document.getElementById("browserout");
 if(el)el.innerHTML='<p class="muted">Devon is opening '+esc(url)+"…</p>";
 try{const d=await apiPost("/api/browser",{action:"open",url});
  renderBrowserPage(d.page)}catch(e){
  if(el)el.innerHTML='<p class="muted">'+esc(e.message)+"</p>"}}
document.getElementById("browser-go").onclick=()=>{
 let u=document.getElementById("browser-url").value.trim();
 if(u&&!/^https?:\/\//.test(u))u="https://"+u;
 if(u)browserGo(u)};
document.getElementById("browser-url").addEventListener("keydown",e=>{
 if(e.key==="Enter"&&!imeKey(e))document.getElementById("browser-go").click()});
document.getElementById("browser-history").onclick=async()=>{
 try{const d=await apiPost("/api/browser",{action:"history"});
  const el=document.getElementById("browserout");
  el.innerHTML="<h4>Devon's browsing history</h4>"+((d.history||[]).slice().reverse()
   .map(h=>'<div class="item"><button class="mini" data-bhist="'+esc(h.url)
     +'" type="button">'+esc(h.title)+'</button> <span class="muted">'
     +esc(h.t)+"</span></div>").join("")||'<p class="muted">Nothing yet.</p>');
  el.querySelectorAll("[data-bhist]").forEach(b=>b.onclick=()=>browserGo(b.dataset.bhist));
 }catch(e){toast(e.message)}};
document.getElementById("browser-clear").onclick=async()=>{
 try{await apiPost("/api/browser",{action:"clear"});
  document.getElementById("browserout").innerHTML=
   '<p class="muted">Devon\'s browser profile cleared (cookies + history).</p>'}
 catch(e){toast(e.message)}};



// --- DX + DI page: keys/webhooks/docs/traces/insights/design, all live ---
let _devBusy=false;
async function renderDev(){
 const el=document.getElementById("devout");if(!el||_devBusy)return;_devBusy=true;
 try{
  const d=await apiPost("/api/dev",{action:"overview"});
  const ins=d.insights,docs=d.docs,des=d.design;
  const stat=(v,l)=>'<div class="devstat"><b>'+esc(String(v))+'</b><span>'+esc(l)+'</span></div>';
  let h='<div class="devgrid">'+stat(ins.usage.api_calls,"api calls")+stat(ins.usage.messages,"messages")
   +stat(ins.usage.jobs,"jobs finished")+stat(ins.tasks.open,"open tasks")
   +stat(ins.memory.facts,"facts remembered")+stat(ins.errors.total,"errors traced")+'</div>';
  h+='<h3>API keys</h3><div class="bar"><input id="devkeyname" placeholder="Key name (e.g. ci)" aria-label="API key name" style="flex:1">'
   +'<select id="devkeyscope" aria-label="Key scope"><option value="read,write">read + write</option><option value="read">read only</option></select>'
   +'<button id="devkeymake" type="button">Create key</button></div><div id="devkeynew"></div>'
   +(d.keys.map(k=>'<div class="item"><b>'+esc(k.name)+'</b> <span class="muted">'+esc(k.prefix)+'… · '+esc(k.scopes.join("+"))
     +(k.revoked?' · revoked':'')+(k.last_used?' · used '+esc(k.last_used):'')+'</span>'
     +(k.revoked?'':' <button class="mini" data-revoke="'+esc(k.id)+'" type="button">Revoke</button>')+'</div>').join("")
     ||'<p class="muted">No keys yet — create one to call Devon from your code.</p>');
  h+='<h3>Webhooks</h3><div class="bar"><input id="devhookurl" placeholder="https://your-server.example/hook" aria-label="Webhook URL" style="flex:1">'
   +'<select id="devhookevent" aria-label="Webhook event">'+d.events.map(e=>'<option>'+esc(e)+'</option>').join("")+'</select>'
   +'<button id="devhookmake" type="button">Add webhook</button></div><div id="devhooknew"></div>'
   +(d.webhooks.map(w=>'<div class="item"><b>'+esc(w.events.join(", "))+'</b> <span class="muted">'+esc(w.url)+' · '+esc(w.secret_hint)+'</span>'
     +' <button class="mini" data-hooktest="'+esc(w.id)+'" type="button">Send test</button>'
     +' <button class="mini" data-hookdel="'+esc(w.id)+'" type="button">Delete</button></div>').join("")
     ||'<p class="muted">No webhooks — add one and Devon will POST signed events to you.</p>')
   +(d.deliveries.length?'<p class="muted">Deliveries: '+d.deliveries.slice(0,5).map(x=>esc(x.event)+' → '+x.status).join(" · ")+'</p>':"");
  h+='<h3>API docs — live registry</h3><p class="muted">'+esc(docs.auth)+'<br>'+esc(docs.webhook_signing)+'</p>'
   +docs.endpoints.map(e=>'<div class="item"><b>'+esc(e.method)+' '+esc(e.path)+'</b> <span class="muted">'+esc(e.desc)+'</span></div>').join("")
   +'<div class="rowbtns">'+["curl","python","javascript"].map(l=>'<button class="mini" data-snip="'+l+'" type="button">'+l+'</button>').join("")+'</div>'
   +'<pre class="code" id="devsnip">'+esc(docs.snippets.curl)+'</pre>'
   +'<h4>Tools ('+docs.tools.length+')</h4>'+docs.tools.map(t=>'<div class="item"><b>'+esc(t.name)+'</b> <span class="muted">'+esc(t.kind)
     +(t.args.length?' · args '+esc(t.args.join(", ")):'')+' — '+esc(t.desc)+'</span></div>').join("")
   +(docs.born_tools.length?'<h4>Your born tools</h4>'+docs.born_tools.map(b=>'<div class="item"><b>'+esc(b.name)+'</b> <span class="muted">'+esc(b.purpose)+'</span></div>').join(""):"")
   +'<p class="muted">Doors: '+esc(docs.doors.join(" · "))+'</p>';
  h+='<h3>Memory graph</h3><p class="muted">'+ins.memory_graph.nodes.length+' nodes · '
   +ins.memory_graph.edges.length+' edges — '+esc(ins.memory_graph.nodes.slice(0,8).map(n=>n.label).join(" · ")||"teach Devon something first")+'</p>';
  h+='<h3>Traces</h3>'+(d.traces.slice(0,10).map(t=>'<div class="item">'+(t.ok?"✓":"✗")+' <b>'+esc(t.kind)+'</b> <span class="muted">'
     +esc(t.t)+' · '+t.ms+'ms'+(t.detail?' · '+esc(t.detail):"")+'</span></div>').join("")
     ||'<p class="muted">No traces yet — API calls and errors land here.</p>');
  h+='<h3>Design system</h3>'+Object.entries(des.tokens).filter(([k])=>k.startsWith("--")&&String(des.tokens[k]).startsWith("#"))
     .map(([k,v])=>'<div class="item"><span class="swatch" style="background:'+esc(v)+'"></span><b>'+esc(k)+'</b> <span class="muted">'+esc(v)+'</span></div>').join("")
   +'<p class="muted">Components: '+des.components.map(c=>esc(c.name)+(c.present?" ✓":" ✗")).join(" · ")
   +'<br>Accessibility: focus-visible '+(des.a11y.focus_visible?"✓":"✗")+' · reduced-motion '+(des.a11y.reduced_motion?"✓":"✗")
   +' · skip link '+(des.a11y.skip_link?"✓":"✗")+' · tap targets ≥'+des.a11y.tap_targets_min_px+'px'
   +'<br>i18n: RTL for '+esc(des.i18n.rtl_languages.join(", "))+' · dir/lang switch '+(des.i18n.dir_switch&&des.i18n.lang_switch?"✓":"✗")+'</p>'
   +'<label class="item"><input type="checkbox" id="devtelemetry" '+(localStorage.getItem("devon-telemetry")==="on"?"checked":"")
   +'> Share anonymous error traces with my own Devon home (opt-in, off by default)</label>';
  el.innerHTML=h;
  el.querySelectorAll("[data-snip]").forEach(b=>b.onclick=()=>{
   document.getElementById("devsnip").textContent=docs.snippets[b.dataset.snip]});
  const km=document.getElementById("devkeymake");
  if(km)km.onclick=async()=>{try{
   const r=await apiPost("/api/dev",{action:"create_key",
    name:document.getElementById("devkeyname").value||"key",
    scopes:document.getElementById("devkeyscope").value.split(",")});
   document.getElementById("devkeynew").innerHTML=
    '<pre class="code">'+esc(r.api_key)+'</pre><p class="muted">'+esc(r.note)+'</p>';
   toast("Key created — copy it now");setTimeout(renderDev,4000);
  }catch(e){toast(e.message)}};
  el.querySelectorAll("[data-revoke]").forEach(b=>b.onclick=async()=>{
   await apiPost("/api/dev",{action:"revoke_key",key_id:b.dataset.revoke});renderDev()});
  const hm=document.getElementById("devhookmake");
  if(hm)hm.onclick=async()=>{try{
   const r=await apiPost("/api/dev",{action:"create_webhook",
    url:document.getElementById("devhookurl").value,
    events:[document.getElementById("devhookevent").value]});
   document.getElementById("devhooknew").innerHTML=
    '<pre class="code">'+esc(r.secret)+'</pre><p class="muted">'+esc(r.note)+'</p>';
   toast("Webhook added");setTimeout(renderDev,4000);
  }catch(e){toast(e.message)}};
  el.querySelectorAll("[data-hooktest]").forEach(b=>b.onclick=async()=>{
   const r=await apiPost("/api/dev",{action:"test_webhook",webhook_id:b.dataset.hooktest});
   toast("Test delivery → "+((r.deliveries[0]||{}).status??"failed"));renderDev()});
  el.querySelectorAll("[data-hookdel]").forEach(b=>b.onclick=async()=>{
   await apiPost("/api/dev",{action:"delete_webhook",webhook_id:b.dataset.hookdel});renderDev()});
  const tg=document.getElementById("devtelemetry");
  if(tg)tg.onchange=()=>localStorage.setItem("devon-telemetry",tg.checked?"on":"off");
 }catch(e){el.innerHTML='<p class="muted">Developer home failed to load: '+esc(e.message)
   +' <button class="mini" type="button" onclick="renderDev()">Retry</button></p>'}
 finally{_devBusy=false}
}
// Error boundary: honest surface + opt-in telemetry to your own home only.
window.addEventListener("error",e=>{
 try{if(localStorage.getItem("devon-telemetry")==="on")
  apiPost("/api/dev",{action:"telemetry",message:String(e.message||"error").slice(0,160)}).catch(()=>{});
 }catch(_){}});
window.addEventListener("unhandledrejection",e=>{
 try{if(localStorage.getItem("devon-telemetry")==="on")
  apiPost("/api/dev",{action:"telemetry",message:String((e.reason&&e.reason.message)||e.reason||"rejection").slice(0,160)}).catch(()=>{});
 }catch(_){}});

// --- Web constitution: hash page nav + fullscreen chat (Anu UI slice).
// Composes with shell showPage; thinking/call/artifact seams are Merlin's.
const PAGES={landing:1,chat:1,search:1,artifacts:1,tasks:1,memory:1,
 notes:1,settings:1,account:1,browser:1,support:1,developer:1,files:1,schedules:1,goals:1,calendar:1,activity:1,connectors:1,media:1,office:1};
const talkEl=document.getElementById("talk"),fullBtn=document.getElementById("fullbtn");
function paintFull(){const on=talkEl.classList.contains("fullscreen")||
  document.fullscreenElement===talkEl;
 fullBtn.setAttribute("aria-pressed",on?"true":"false");
 fullBtn.textContent=on?"⛶ Exit fullscreen":"⛶ Fullscreen";
 fullBtn.setAttribute("aria-label",on?"Exit fullscreen chat":"Fullscreen chat");
 if(on&&chatPinned)pinChat()}
let fsBusy=false;
async function toggleFull(){if(fsBusy)return;fsBusy=true;
 try{const on=talkEl.classList.contains("fullscreen")||
   document.fullscreenElement===talkEl;
  if(on){talkEl.classList.remove("fullscreen");
   if(document.fullscreenElement)try{await document.exitFullscreen()}catch(_){}}
  else{talkEl.classList.add("fullscreen");
   if(talkEl.requestFullscreen)try{await talkEl.requestFullscreen()}catch(_){}}}
 finally{fsBusy=false;paintFull()}}
fullBtn.onclick=toggleFull;
document.addEventListener("fullscreenchange",()=>{
 if(!document.fullscreenElement)talkEl.classList.remove("fullscreen");paintFull()});
document.addEventListener("keydown",e=>{
 if(e.key==="Escape"&&!imeKey(e)&&talkEl.classList.contains("fullscreen")&&
   !document.fullscreenElement){talkEl.classList.remove("fullscreen");paintFull()}});
const _showPage=showPage;
showPage=function(name,fromHash){
 if(!Object.hasOwn(PAGES,name)){history.replaceState(null,"","#/landing");name="landing"}
 if(name!=="chat"&&talkEl.classList.contains("fullscreen"))toggleFull();
 _showPage(name);document.body.dataset.scene=name;if(name==="account")renderDevices(true);if(name==="settings")renderPerms();if(name==="developer")renderDev();if(name==="media"&&window.renderMedia&&lastState)renderMedia(lastState);if(name==="office"&&window.renderOffice)renderOffice();
 if(!fromHash&&location.hash!=="#/"+name)location.hash="#/"+name};
window.addEventListener("hashchange",()=>{
 const page=(location.hash||"#/landing").replace(/^#\//,"").split("/")[0];
 if(page!==curPage||!Object.hasOwn(PAGES,page))showPage(page,true)});
if(location.hash&&location.hash!=="#/landing")
 showPage(location.hash.replace(/^#\//,"").split("/")[0],true);
else document.body.dataset.scene="landing";


// --- Seamless navigation + Telegram connector (nav-seamless-v1) ---
// ChatGPT-grade: instant scene switches, real back/forward, chat deep
// links (#/chat/<id>), per-page scroll restore, focus lands where work
// starts, shortcuts, edge-swipe drawer. Purple design untouched.
const pageScroll={};let _navFromHash=false;
function hashRoute(){const raw=(location.hash||"#/landing").replace(/^#\//,"");
 const parts=raw.split("/");return{page:parts[0]||"landing",chatId:parts[1]||""}}
const _showPageSeamless=showPage;
showPage=function(name,fromHash){
 if(!Object.hasOwn(PAGES,name))name="landing";
 if(curPage&&curPage!==name){const _op=document.getElementById("page-"+curPage);if(_op)pageScroll[curPage]=_op.scrollTop}
 _navFromHash=!!fromHash;
 _showPageSeamless(name,true);
 const target=name==="chat"&&activeChat?"#/chat/"+activeChat:"#/"+name;
 if(!fromHash&&location.hash!==target)history.pushState(null,"",target);
 requestAnimationFrame(()=>{
  if(name==="chat"){if(chatPinned)pinChat();
   else if(pageScroll.chatChat!==undefined)chatEl.scrollTop=pageScroll.chatChat;
   if(matchMedia("(pointer:fine)").matches)q.focus({preventScroll:true})}
  else{const _np=document.getElementById("page-"+name);if(_np)_np.scrollTo({top:pageScroll[name]||0,behavior:"instant"});
   const h=document.querySelector("#page-"+name+" h2");
   if(h&&document.activeElement&&document.activeElement.closest("#sidebar,#tabbar")){
    h.setAttribute("tabindex","-1");h.focus({preventScroll:true})}}})};
chatEl.addEventListener("scroll",()=>{pageScroll.chatChat=chatEl.scrollTop},{passive:true});
document.querySelectorAll(".page").forEach(pg=>pg.addEventListener("scroll",()=>{if(pg.classList.contains("active"))pageScroll[pg.id.replace("page-","")]=pg.scrollTop},{passive:true}));
window.addEventListener("hashchange",()=>{
 const r=hashRoute();
 if(r.page==="chat"&&r.chatId&&r.chatId!==activeChat){selectChat(r.chatId);return}
 if(r.page!==curPage)showPage(r.page,true)});
const _selectChatSeamless=selectChat;
selectChat=async function(id){await _selectChatSeamless(id);
 if(location.hash!=="#/chat/"+id)history.pushState(null,"","#/chat/"+id)};
document.getElementById("backbtn").textContent="← Back";
document.getElementById("backbtn").onclick=()=>{
 if(history.length>1)history.back();else showPage("landing")};
document.addEventListener("keydown",e=>{
 if(imeKey(e))return;
 const mod=e.ctrlKey||e.metaKey;
 if(mod&&e.shiftKey&&e.key.toLowerCase()==="o"){e.preventDefault();
  document.getElementById("nav-new").click();return}
 if(e.altKey&&/^[1-9]$/.test(e.key)){e.preventDefault();
  const pages=["landing","chat","search","artifacts","tasks","memory","notes","settings","account"];
  showPage(pages[+e.key-1]);return}
 if(e.key==="Escape"&&document.getElementById("sidebar").classList.contains("open"))
  closeDrawer()});
let _touchX=null,_touchY=null;
document.addEventListener("touchstart",e=>{const t=e.touches[0];
 _touchX=t.clientX;_touchY=t.clientY},{passive:true});
document.addEventListener("touchend",e=>{if(_touchX===null)return;
 const t=e.changedTouches[0],dx=t.clientX-_touchX,dy=Math.abs(t.clientY-_touchY);
 const open=document.getElementById("sidebar").classList.contains("open");
 if(dy<60&&_touchX<28&&dx>64&&!open)openDrawer();
 else if(dy<60&&open&&dx<-64)closeDrawer();
 _touchX=null},{passive:true});
// Telegram connector card (Settings)
let _tgSig="";
window.renderTelegram=function(tg){
 const el=document.getElementById("connectors");if(!el)return;
 tg=tg||(lastState&&lastState.telegram)||{connected:false};
 const sig=JSON.stringify(tg);
 const typed=(document.getElementById("tg-token")||{}).value||"";
 if(sig===_tgSig&&el.innerHTML)return;_tgSig=sig;
 if(!account&&!(lastState&&lastState.scope==="owner")){
  el.innerHTML='<p class="muted">✈️ <b>Telegram</b> — talk to your Devon from your own bot. '
  +'Create an account first (Account page) so the bot binds to your home, then connect here.</p>'
  +'<div class="rowbtns"><button class="mini" type="button" onclick="showPage(\'account\')">Create account →</button></div>';return}
 if(tg.connected){
  el.innerHTML='<p>✈️ <b>Telegram connected</b> — <a href="https://t.me/'+esc(tg.bot_username)
  +'" target="_blank" rel="noopener">@'+esc(tg.bot_username)+'</a> · token '+esc(tg.token_masked)
  +' · webhook '+esc(tg.webhook||"")+'</p>'
  +'<p class="muted">'+(tg.linked?"Linked to your Telegram ✓ — same memory, tasks and chats as here."
    :"Not linked yet: tap New link code, open your bot, send <b>/start &lt;code&gt;</b>.")
  +(tg.messages?" · "+tg.messages+" message(s)"+(tg.last_message?", last "+esc(tg.last_message):""):"")+'</p>'
  +'<div class="rowbtns"><button class="mini" id="tg-relink" type="button">New link code</button>'
  +'<button class="mini" id="tg-disconnect" type="button">Disconnect bot</button></div>'
  +'<p class="muted" id="tg-msg"></p>';
 }else{
  el.innerHTML='<p>✈️ <b>Telegram</b> — your own bot, your Devon. '
  +'1) Open <a href="https://t.me/BotFather" target="_blank" rel="noopener">@BotFather</a>, send <b>/newbot</b>, name it. '
  +'2) Paste the token BotFather gives you. 3) Send your bot the link code we show. '
  +'Token is encrypted on the server, never shown again.</p>'
  +'<div class="rowbtns"><input id="tg-token" type="password" autocomplete="off" '
  +'placeholder="123456789:AA… BotFather token" aria-label="Telegram bot token" style="flex:1;padding:10px;min-width:180px">'
  +'<button class="mini" id="tg-connect" type="button">Connect bot</button></div>'
  +'<p class="muted" id="tg-msg"></p>';
  const inp=document.getElementById("tg-token");if(typed)inp.value=typed;
 }
 const msg=t=>{const m=document.getElementById("tg-msg");if(m)m.innerHTML=t};
 const showCode=d=>{const c=d.telegram&&d.telegram.link_code;
  _tgSig="";renderTelegram(d.telegram);
  if(c)msg('Link code (15 min): <b>'+esc(c)+'</b> — open <a href="https://t.me/'
   +esc(d.telegram.bot_username)+'" target="_blank" rel="noopener">@'+esc(d.telegram.bot_username)
   +'</a> and send <b>/start '+esc(c)+'</b>')};
 const cb=document.getElementById("tg-connect");
 if(cb)cb.onclick=async()=>{const inp=document.getElementById("tg-token");
  const tok=inp.value.trim();if(!tok){msg("Paste your BotFather token first.");return}
  cb.disabled=true;msg("Validating with Telegram…");
  try{const d=await apiPost("/api/telegram",{action:"connect",token:tok});
   inp.value="";showCode(d);toast("Telegram bot connected ✈️")}
  catch(e){msg(esc(e.message))}finally{cb.disabled=false}};
 const rb=document.getElementById("tg-relink");
 if(rb)rb.onclick=async()=>{try{showCode(await apiPost("/api/telegram",{action:"relink"}))}
  catch(e){msg(esc(e.message))}};
 const db=document.getElementById("tg-disconnect");
 if(db)db.onclick=async()=>{if(!confirm("Disconnect your Telegram bot? Devon stops answering there; your home stays."))return;
  try{const d=await apiPost("/api/telegram",{action:"disconnect"});
   _tgSig="";renderTelegram(d.telegram);toast("Telegram disconnected")}
  catch(e){msg(esc(e.message))}}};



// --- Media studio UI ---
window.renderMedia=function(st){
 const el=document.getElementById("medialist");if(!el)return;
 const rows=(st&&st.media)||[], imgs=(st&&st.gallery)||[];
 if(!rows.length&&!imgs.length){el.innerHTML='<p class="muted">No media yet — generate your first piece above, or ask in chat: “generate music lofi beat”.</p>';return}
 el.innerHTML=rows.slice().reverse().map(r=>{
  let body="";
  if(r.data_uri&&r.data_uri.startsWith("data:audio/"))body='<audio controls style="width:100%" src="'+r.data_uri+'"></audio>';
  else if(r.data_uri&&r.data_uri.startsWith("data:video/"))body='<video controls style="width:100%" src="'+r.data_uri+'"></video>';
  else if(r.data_uri)body='<img class="genimg" alt="" src="'+r.data_uri+'">';
  else if(r.note)body='<p>'+esc(r.note)+'</p>';
  return '<div class="item"><b>'+esc(r.kind)+'</b> · '+esc(r.prompt)+'<br><span class="muted">'+esc(r.source)+'</span>'+body
   +'<div class="rowbtns">'+(r.data_uri?'<a class="mini" download="devon-'+esc(r.kind)+'" href="'+r.data_uri+'">Download</a>':"")
   +'<button class="mini" type="button" data-media-del="'+esc(r.id)+'">Delete</button></div></div>'}).join("")
  +imgs.slice().reverse().map(g=>'<div class="item"><b>image</b> · '+esc(g.prompt)+'<br><span class="muted">'+esc(g.source)+'</span><img class="genimg" alt="" src="'+g.data_uri+'"></div>').join("");
 el.querySelectorAll("[data-media-del]").forEach(b=>b.onclick=async()=>{
  try{const d=await apiPost("/api/media",{action:"delete",media_id:b.dataset.mediaDel});if(!d._genStale)render(d.state);toast("Deleted")}catch(e){toast(e.message)}})};
(function(){
 const go=document.getElementById("media-go");if(!go)return;
 const msg=t=>{document.getElementById("media-msg").textContent=t};
 go.onclick=async()=>{const prompt=document.getElementById("media-prompt").value.trim();
  const kind=document.getElementById("media-kind").value;
  if(!prompt){msg("Type a prompt first.");return}
  go.disabled=true;msg("Generating… free tiers can take a few seconds.");
  try{const d=await apiPost("/api/media",{action:kind,prompt});if(!d._genStale)render(d.state);msg("Done ✓ saved to gallery below.");toast("Media ready 🎬")}
  catch(e){msg(e.message)}finally{go.disabled=false}};
 const tr=document.getElementById("media-transcribe");
 tr.onclick=async()=>{const sid0=sid;const f=document.getElementById("media-audio").files[0];
  if(!f){msg("Pick an audio file first.");return}
  tr.disabled=true;msg("Transcribing with Whisper…");
  try{const buf=await f.arrayBuffer();let bin="";const bytes=new Uint8Array(buf);
   for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode.apply(null,bytes.subarray(i,i+8192));
   const d=await apiPost("/api/media",{action:"transcribe",audio_b64:btoa(bin),mime:f.type||"audio/webm",_sid0:sid0});
   document.getElementById("media-out").innerHTML='<div class="item"><b>Transcript</b><p>'+esc(d.transcript)+'</p></div>';
   if(!d._genStale)render(d.state);msg("Transcript saved as artifact ✓")}
  catch(e){msg(e.message)}finally{tr.disabled=false}};
})();

// --- Refill organs UI: files/schedules/goals/calendar/activity/connectors
window.renderOrgans=function(st){
 const esc2=esc;
 const fl=document.getElementById("fileslist");
 if(fl){const q=(document.getElementById("filesearch")||{}).value||"";
  const rows=(st.files||[]).filter(f=>!q||(f.name+" "+(f.preview||"")).toLowerCase().includes(q.toLowerCase()));
  fl.innerHTML=rows.length?rows.map(f=>'<div class="item"><b>'+esc2(f.name)+'</b> <span class="muted">'+f.size+' B · '+esc2(f.t)+'</span>'
   +(f.preview?'<div class="muted">'+esc2(f.preview)+'</div>':"")
   +'<div class="rowbtns"><button class="mini" data-fattach="'+f.id+'" type="button">Attach to chat</button>'
   +'<button class="mini" data-fdl="'+f.id+'" type="button">Download</button>'
   +'<button class="mini" data-fdel="'+f.id+'" type="button">Delete</button></div></div>').join("")
   :'<div class="item muted">No files yet — upload one above.</div>';
  fl.querySelectorAll("[data-fattach]").forEach(b=>b.onclick=async()=>{try{renderFresh(await apiPost("/api/files",{action:"attach",file_id:b.dataset.fattach}));toast("Attached — in Artifacts, Devon can read it");showPage("chat")}catch(e){toast(e.message)}});
  fl.querySelectorAll("[data-fdel]").forEach(b=>b.onclick=async()=>{if(!confirm("Delete this file?"))return;try{renderFresh(await apiPost("/api/files",{action:"delete",file_id:b.dataset.fdel}))}catch(e){toast(e.message)}});
  fl.querySelectorAll("[data-fdl]").forEach(b=>b.onclick=async()=>{try{const d=await apiPost("/api/files",{action:"download",file_id:b.dataset.fdl});
   const a=document.createElement("a");a.href="data:"+(d.file.mime||"application/octet-stream")+";base64,"+d.data_b64;a.download=d.file.name;a.click()}catch(e){toast(e.message)}})}
 const sl=document.getElementById("scheduleslist");
 if(sl){sl.innerHTML=(st.schedules||[]).length?st.schedules.map(r=>'<div class="item"><b>'+(r.kind==="job"?"▶ Job":"🔔 Notify")+'</b> '+esc2(r.text)
   +' <span class="muted">'+esc2(r.cadence)+' '+esc2(r.at)+' · next '+esc2(r.next_due||"")+' · fired '+(r.fires||0)
   +(r.last_status?' · last: '+esc2(r.last_status):"")+(r.active?"":" · paused")+'</span>'
   +'<div class="rowbtns"><button class="mini" data-spause="'+r.id+'" type="button">'+(r.active?"Pause":"Resume")+'</button>'
   +'<button class="mini" data-sdel="'+r.id+'" type="button">Delete</button></div></div>').join("")
   :'<div class="item muted">No schedules yet.</div>';
  sl.querySelectorAll("[data-spause]").forEach(b=>b.onclick=async()=>{const r=(lastState.schedules||[]).find(x=>x.id===b.dataset.spause);
   try{renderFresh(await apiPost("/api/schedules",{action:r&&r.active?"pause":"resume",schedule_id:b.dataset.spause}))}catch(e){toast(e.message)}});
  sl.querySelectorAll("[data-sdel]").forEach(b=>b.onclick=async()=>{try{renderFresh(await apiPost("/api/schedules",{action:"delete",schedule_id:b.dataset.sdel}))}catch(e){toast(e.message)}})}
 const gl=document.getElementById("goalslist");
 if(gl){gl.innerHTML=(st.goals||[]).length?st.goals.map(g=>'<div class="item"><b>'+esc2(g.text)+'</b> <span class="muted">'
   +g.progress+"/"+g.target+" "+esc2(g.unit||"")+" · "+(g.pct||0)+"% · streak "+(g.streak||0)+(g.done?" · done ✓":"")+'</span>'
   +'<div style="height:8px;border-radius:99px;background:rgba(255,255,255,.12);margin:8px 0"><div style="height:8px;border-radius:99px;width:'+(g.pct||0)+'%;background:linear-gradient(90deg,var(--vio),var(--pink))"></div></div>'
   +'<div class="rowbtns"><button class="mini" data-gprog="'+g.id+'" type="button">+1 progress</button>'
   +'<button class="mini" data-gcheck="'+g.id+'" type="button">Check in</button>'
   +'<button class="mini" data-gdel="'+g.id+'" type="button">Delete</button></div></div>').join("")
   :'<div class="item muted">No goals yet.</div>';
  const wire=(sel,fn)=>gl.querySelectorAll(sel).forEach(b=>b.onclick=async()=>{try{renderFresh(await fn(b))}catch(e){toast(e.message)}});
  wire("[data-gprog]",b=>apiPost("/api/goals",{action:"progress",goal_id:b.dataset.gprog,amount:1}));
  wire("[data-gcheck]",b=>apiPost("/api/goals",{action:"checkin",goal_id:b.dataset.gcheck,text:"checked in"}));
  wire("[data-gdel]",b=>apiPost("/api/goals",{action:"delete",goal_id:b.dataset.gdel}))}
 const cl=document.getElementById("calendarlist");
 if(cl){cl.innerHTML=(st.events||[]).length?st.events.map(e=>'<div class="item"><b>'+esc2(e.text)+'</b> <span class="muted">'
   +esc2(e.start)+(e.place?" · "+esc2(e.place):"")+'</span><div class="rowbtns"><button class="mini" data-edel="'+e.id+'" type="button">Delete</button></div></div>').join("")
   :'<div class="item muted">No events yet.</div>';
  cl.querySelectorAll("[data-edel]").forEach(b=>b.onclick=async()=>{try{renderFresh(await apiPost("/api/calendar",{action:"delete",event_id:b.dataset.edel}))}catch(e){toast(e.message)}})}
 const al=document.getElementById("activitylist");
 if(al){al.innerHTML=(st.activity||[]).length?[...st.activity].reverse().map(a=>'<div class="item"><span class="muted">'+esc2(a.t)+'</span> <b>'+esc2(a.kind)+'</b> '+esc2(a.text)+'</div>').join("")
   :'<div class="item muted">Nothing yet — Devon activity lands here.</div>'}
 const cn=document.getElementById("connectorslist");
 if(cn){cn.innerHTML=(st.connectors||[]).length?st.connectors.map(c=>'<div class="item"><b>'+esc2(c.name)+'</b> <span class="muted">'
   +esc2(c.base_url)+' · '+esc2(c.auth_header)+' '+esc2(c.auth_masked)+(c.last_status?' · '+esc2(c.last_status):"")+'</span>'
   +'<div class="rowbtns"><button class="mini" data-ctest="'+esc2(c.name)+'" type="button">Test connection</button>'
   +'<button class="mini" data-cdel="'+esc2(c.name)+'" type="button">Delete</button></div><div class="muted" id="ctest-'+esc2(c.name)+'"></div></div>').join("")
   :'<div class="item muted">No connectors yet — add your API above (account required).</div>';
  cn.querySelectorAll("[data-ctest]").forEach(b=>b.onclick=async()=>{const out=document.getElementById("ctest-"+b.dataset.ctest);
   out.textContent="Testing…";try{const d=await apiPost("/api/connectors",{action:"test",name:b.dataset.ctest});
   out.textContent=(d.ok?"✓ ":"✗ ")+"HTTP "+d.status+" — "+d.detail}catch(e){out.textContent="✗ "+e.message}});
  cn.querySelectorAll("[data-cdel]").forEach(b=>b.onclick=async()=>{if(!confirm("Delete connector "+b.dataset.cdel+"? Its key is destroyed."))return;
   try{renderFresh(await apiPost("/api/connectors",{action:"delete",name:b.dataset.cdel}))}catch(e){toast(e.message)}})}
};
(function(){
 const on=(id,fn)=>{const el=document.getElementById(id);if(el)el.onclick=fn};
 on("fileupbtn",async()=>{const sid0=sid;const inp=document.getElementById("fileup");const f=inp.files&&inp.files[0];
  if(!f){toast("Pick a file first");return}
  if(f.size>2000000){toast("File too large — 2 MB max");return}
  const buf=await f.arrayBuffer();let bin="";const bytes=new Uint8Array(buf);
  for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode(...bytes.subarray(i,i+8192));
  try{renderFresh(await apiPost("/api/files",{action:"upload",name:f.name,mime:f.type,data_b64:btoa(bin),_sid0:sid0}));inp.value="";toast("Uploaded 📁")}
  catch(e){toast(e.message)}});
 const fs=document.getElementById("filesearch");
 if(fs)fs.addEventListener("input",()=>{if(lastState)renderOrgans(lastState)});
 on("sched-add",async()=>{try{renderFresh(await apiPost("/api/schedules",{action:"add",
   text:document.getElementById("sched-text").value,cadence:document.getElementById("sched-cadence").value,
   at:document.getElementById("sched-at").value||"09:00",kind:document.getElementById("sched-kind").value}));
   toast("Schedule added 🔁")}catch(e){toast(e.message)}});
 on("goal-add",async()=>{try{renderFresh(await apiPost("/api/goals",{action:"add",
   text:document.getElementById("goal-text").value,target:+document.getElementById("goal-target").value,
   unit:document.getElementById("goal-unit").value}));toast("Goal added 🎯")}catch(e){toast(e.message)}});
 on("cal-add",async()=>{const v=document.getElementById("cal-start").value;
  try{renderFresh(await apiPost("/api/calendar",{action:"add",text:document.getElementById("cal-text").value,
   start:v?v.replace("T"," "):"",place:document.getElementById("cal-place").value}));toast("Event added 📅")}catch(e){toast(e.message)}});
 on("cal-ics",async()=>{try{const d=await apiPost("/api/calendar",{action:"ics"});
  const a=document.createElement("a");a.href="data:text/calendar;charset=utf-8,"+encodeURIComponent(d.ics);
  a.download="devon-calendar.ics";a.click()}catch(e){toast(e.message)}});
 on("conn-add",async()=>{const gen0=_acctGen;const val=document.getElementById("conn-value");
  try{renderFresh(await apiPost("/api/connectors",{action:"add",name:document.getElementById("conn-name").value,
   base_url:document.getElementById("conn-base").value,auth_header:document.getElementById("conn-header").value,
   auth_value:val.value,test_path:document.getElementById("conn-test").value||"/"}));
   val.value="";toast("Connector vaulted 🔌",gen0)}catch(e){toast(e.message,gen0)}});
})();


(async()=>{const gen0=_acctGen;try{const headers={};if(k.value)headers["x-devon-owner-key"]=k.value;
 const r=await fetch("/api/state?session="+encodeURIComponent(sid)+"&chat="+encodeURIComponent(activeChat),{headers});
 const st=await r.json();
 if(gen0!==_acctGen)return;
 render(st);showStateChat(st);
 if(!st.account&&!_devTried&&localStorage.getItem("devon-recognize")!=="off"){_devTried=true;recognizeDevice(false)}
 if(location.hash&&location.hash!=="#/landing")
  showPage(location.hash.replace(/^#\//,"").split("/")[0],true);
}catch(e){add("Waking up on the Sprite… try again in a few seconds.","devon","wake")}})();

// --- 3D agent office (office3d-v1) ---
// Streamer agent-office pattern: glass rooms, desks with live screens,
// first-person walk + orbit. Own WebGL engine (no CDN: CSP/offline safe),
// honest 2D top-down fallback when WebGL unavailable. Daylight aurora.
const OFFICE_DESKS=[
 {id:"devon",name:"Devon",role:"personal agent · brain",x:0,z:-4.6,ry:0,color:[.55,.36,.96],page:"chat",emoji:"🥷🏼"},
 {id:"vrede",name:"Vrede",role:"oldest · ships full parts",x:-3.7,z:-1.2,ry:.5,color:[.15,.55,.95],page:"chat",emoji:"🥷🏼"},
 {id:"anu",name:"Anu",role:"verification · measurement",x:-3.7,z:2.6,ry:.5,color:[.1,.75,.6],page:"developer",emoji:"🥷🏼"},
 {id:"merlin",name:"Merlin",role:"runtime · live path",x:3.7,z:-1.2,ry:-.5,color:[.95,.55,.15],page:"activity",emoji:"🥷🏼"},
 {id:"striker",name:"striker",role:"breaker · live proof",x:3.7,z:2.6,ry:-.5,color:[.92,.3,.55],page:"support",emoji:"🥷🏼"}];
let officeHealth=null,officeMode="orbit",officeRAF=0,officeGL=null,officeKeys={},officeJoy={x:0,y:0};
let officeCam={yaw:0,pitch:.3,dist:12.5,px:0,py:1.7,pz:7.5,wyaw:Math.PI,wpitch:-.05};
function officeLines(d){
 const st=lastState||{},jobs=st.jobs||[],tasks=(st.tasks||[]).filter(t=>!t.done),
  act=st.activity||[],arts=st.artifacts||[];
 const job=jobs[jobs.length-1],a=act[act.length-1];
 if(d.id==="devon")return[brainLiveText(),job?("job: "+(job.goal||job.status||"")):"no job yet — give me one",
  tasks[0]?("task: "+tasks[0].text):"tasks clear"];
 if(d.id==="vrede")return["shipping full parts",a?String(a.text||a.kind||"activity"):"activity quiet",
  arts[0]?("artifact: "+(arts[0].title||arts[0].id)):"no artifacts yet"];
 if(d.id==="anu")return["measuring, not vibing","jobs done: "+jobs.filter(j=>j.status==="complete").length,
  "open tasks: "+tasks.length];
 if(d.id==="merlin")return[officeHealth?("brain live: "+!!officeHealth.brain_live):"checking brain…",
  officeHealth?("build "+String(officeHealth.build||"").slice(0,7)):"",a?String(a.text||a.kind||""):"runtime quiet"];
 return["breaking it before you do","support + live proof","chats: "+((st.counts||{}).chats||0)];
}
function brainLiveText(){const st=lastState||{};return st.brain&&st.brain.live?"brain live · "+(st.brain.model||""):"brain waking…"}
async function officeStatus(){
 try{const r=await fetch("/api/health?lite=1");officeHealth=await r.json()}catch(e){officeHealth=null}
 const el=document.getElementById("office-status");
 if(el)el.textContent=officeHealth?("Live · brain "+(officeHealth.brain_live?"live":"waking")+
  " · build "+String(officeHealth.build||"").slice(0,7)+" · tap a desk to open their page"):"Health unreachable — showing your home state";
 officeScreens();officeDeskList();
}
function officeDeskList(){
 const el=document.getElementById("office-desks");if(!el)return;
 el.innerHTML=OFFICE_DESKS.map(d=>'<button class="mini" type="button" data-office-desk="'+d.id+'">'+
  d.emoji+" "+esc(d.name)+" · "+esc(officeLines(d)[0])+"</button>").join("");
 el.querySelectorAll("[data-office-desk]").forEach(b=>b.onclick=()=>{
  const d=OFFICE_DESKS.find(x=>x.id===b.dataset.officeDesk);if(d)officePick(d)});
}
function officePick(d){toast(d.name+" — "+d.role);showPage(d.page)}
// geometry: boxes with vertex colour, optional Y rotation
function officeBox(V,cx,cy,cz,w,h,d,col,ry){
 ry=ry||0;const c=Math.cos(ry),s=Math.sin(ry),hw=w/2,hh=h/2,hd=d/2;
 const P=[[-hw,-hh,-hd],[hw,-hh,-hd],[hw,hh,-hd],[-hw,hh,-hd],
          [-hw,-hh,hd],[hw,-hh,hd],[hw,hh,hd],[-hw,hh,hd]].map(p=>
  [cx+p[0]*c+p[2]*s,cy+p[1],cz-p[0]*s+p[2]*c]);
 const F=[[0,1,2,3,.82],[5,4,7,6,1],[4,0,3,7,.9],[1,5,6,2,.9],[3,2,6,7,1.08],[4,5,1,0,.7]];
 for(const f of F){const idx=[f[0],f[1],f[2],f[0],f[2],f[3]];
  for(const i of idx)V.push(P[i][0],P[i][1],P[i][2],
   Math.min(1,col[0]*f[4]),Math.min(1,col[1]*f[4]),Math.min(1,col[2]*f[4]),0,0)}
}
function officeQuad(V,cx,cy,cz,w,h,ry){
 const c=Math.cos(ry),s=Math.sin(ry),hw=w/2,hh=h/2;
 const P=[[-hw,-hh],[hw,-hh],[hw,hh],[-hw,hh]].map(p=>[cx+p[0]*c,cy+p[1],cz-p[0]*s]);
 const UV=[[0,0],[1,0],[1,1],[0,1]],idx=[0,1,2,0,2,3];
 for(const i of idx)V.push(P[i][0],P[i][1],P[i][2],1,1,1,UV[i][0],UV[i][1]);
}
function officeScene(t){
 const V=[],Q={}; // Q: deskId -> quad verts for screens
 // floor checker + rug
 for(let i=-4;i<4;i++)for(let j=-4;j<4;j++)
  officeBox(V,i*1.8+.9,-.06,j*1.8+.9,1.8,.12,1.8,(i+j)%2?[.93,.91,.99]:[.86,.83,.97]);
 officeBox(V,0,.02,.4,7,.05,6,[.78,.7,.98]);
 // back glass wall + side walls (daylight aurora, no black)
 officeBox(V,0,2.2,-6.4,14.4,4.4,.18,[.82,.88,1]);
 for(let i=-3;i<=3;i++)officeBox(V,i*2,2.2,-6.28,.12,4.4,.06,[.62,.55,.95]);
 officeBox(V,0,4.35,-6.3,14.4,.18,.2,[.62,.55,.95]);
 officeBox(V,-7.2,2.2,0,.18,4.4,12.8,[.9,.87,1]);
 officeBox(V,7.2,2.2,0,.18,4.4,12.8,[.9,.87,1]);
  for(let i=-2;i<=2;i++)officeBox(V,i*2.6,4.38,0,.5,.06,9,[1,.98,.85]); // light strips
 // plants + sofa + roundtable
 for(const px of[-6.4,6.4]){officeBox(V,px,.35,-5.6,.7,.7,.7,[.85,.6,.45]);
  officeBox(V,px,1.15,-5.6,.55,1,.55,[.25,.72,.45]);officeBox(V,px,1.8,-5.6,.38,.5,.38,[.35,.82,.52])}
 officeBox(V,0,.45,4.9,3.4,.5,1.1,[.65,.5,.98]);officeBox(V,0,.85,5.35,3.4,.7,.25,[.58,.42,.94]);
 officeBox(V,0,.78,.4,2.6,.12,2.6,[.98,.96,1]);officeBox(V,0,.38,.4,.35,.76,.35,[.7,.62,.95]);
 for(let i=0;i<4;i++){const a=i*Math.PI/2+.78;
  officeBox(V,Math.cos(a)*1.9,.45,.4+Math.sin(a)*1.9,.62,.9,.62,[.8,.72,1],-a)}
 for(const d of OFFICE_DESKS){
  const bob=Math.sin(t/600+d.x)*0.03,big=d.id==="devon"?1.25:1;
  // desk + legs + monitor frame
  officeBox(V,d.x,.78*big,d.z,2.2*big,.1,1,[.97,.95,1],d.ry);
  officeBox(V,d.x-.95*Math.cos(d.ry),.39,d.z+.95*Math.sin(d.ry),.1,.78,.9,d.color,d.ry);
  officeBox(V,d.x+.95*Math.cos(d.ry),.39,d.z-.95*Math.sin(d.ry),.1,.78,.9,d.color,d.ry);
  const mx=d.x-Math.sin(d.ry)*.25,mz=d.z-Math.cos(d.ry)*.25;
  officeBox(V,mx,1.35*big,mz,1.5*big,.95*big,.08,[.32,.28,.55],d.ry);
  officeBox(V,mx,.95,mz,.14,.3,.14,[.32,.28,.55],d.ry);
  const q=[];officeQuad(q,mx+Math.sin(d.ry)*.06,1.35*big,mz+Math.cos(d.ry)*.06,1.36*big,.82*big,d.ry);
  Q[d.id]=q;
  // chair + avatar (ninja: body, head, band, status light)
  const ax=d.x+Math.sin(d.ry)*1.05,az=d.z+Math.cos(d.ry)*1.05;
  officeBox(V,ax,.5,az,.66,.1,.66,[.45,.4,.7],d.ry);
  officeBox(V,ax+Math.sin(d.ry)*.32,.95,az+Math.cos(d.ry)*.32,.66,.95,.1,[.45,.4,.7],d.ry);
  officeBox(V,ax,.95+bob,az,.58,.75,.4,d.color,d.ry);
  officeBox(V,ax,1.62+bob,az,.46,.46,.46,[.98,.85,.72],d.ry);
  officeBox(V,ax,1.74+bob,az,.5,.14,.5,[.25,.2,.5],d.ry);
  const live=!officeHealth||officeHealth.brain_live;
  officeBox(V,d.x+Math.cos(d.ry)*1.05,1.02,d.z-Math.sin(d.ry)*1.05,.16,.16,.16,
   live?[.2,.85,.45]:[.98,.7,.2]);
  // name plate
  const nq=[];officeQuad(nq,d.x+Math.sin(d.ry)*.56,.62,d.z+Math.cos(d.ry)*.56,1.3,.3,d.ry);
  Q[d.id+"-name"]=nq;
 }
 return{V,Q};
}
function officeTex(gl,draw){
 const cv=document.createElement("canvas");cv.width=512;cv.height=320;
 draw(cv.getContext("2d"),512,320);
 const tx=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tx);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,cv);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 return tx;
}
let officeTexCache={};
function officeScreens(){
 if(!officeGL)return;const gl=officeGL;
 for(const d of OFFICE_DESKS){
  const lines=officeLines(d);
  if(officeTexCache[d.id])gl.deleteTexture(officeTexCache[d.id]);
  officeTexCache[d.id]=officeTex(gl,(g,w,h)=>{
   g.fillStyle="#f5f3ff";g.fillRect(0,0,w,h);
   g.fillStyle="rgb("+d.color.map(c=>Math.round(c*255)).join(",")+")";g.fillRect(0,0,w,64);
   g.fillStyle="#fff";g.font="bold 34px system-ui";g.fillText(d.emoji+" "+d.name,22,44);
   g.fillStyle="#312e81";g.font="600 25px system-ui";
   lines.forEach((ln,i)=>{let s=String(ln);while(g.measureText(s).width>w-44&&s.length>4)s=s.slice(0,-2);
    g.fillText(s,22,118+i*52)});
   g.fillStyle="#7c6bb8";g.font="21px system-ui";g.fillText(d.role,22,h-24)});
  if(officeTexCache[d.id+"-name"])gl.deleteTexture(officeTexCache[d.id+"-name"]);
  officeTexCache[d.id+"-name"]=officeTex(gl,(g,w,h)=>{
   g.fillStyle="#ede9fe";g.fillRect(0,0,w,h);g.fillStyle="#4c1d95";
   g.font="bold 92px system-ui";g.textAlign="center";g.fillText(d.name,w/2,h/2+34)});
 }
}
function officeMat(){
 const {yaw,pitch,dist,px,py,pz,wyaw,wpitch}=officeCam;
 let eye,cy,cp;
 if(officeMode==="walk"){eye=[px,py,pz];cy=wyaw;cp=wpitch}
 else{eye=[Math.sin(yaw)*Math.cos(pitch)*dist,Math.sin(pitch)*dist+1.2,
   Math.cos(yaw)*Math.cos(pitch)*dist];cy=yaw+Math.PI;cp=-pitch}
 const f=[Math.sin(cy)*Math.cos(cp),Math.sin(cp),Math.cos(cy)*Math.cos(cp)];
 const r=[-Math.cos(cy),0,Math.sin(cy)],u=[r[1]*f[2]-r[2]*f[1],r[2]*f[0]-r[0]*f[2],r[0]*f[1]-r[1]*f[0]];
 const asp=officeGL.canvas.width/Math.max(1,officeGL.canvas.height),t=1/Math.tan(.55),n=.1,fa=60;
 const P=[t/asp,0,0,0, 0,t,0,0, 0,0,(fa+n)/(n-fa),-1, 0,0,2*fa*n/(n-fa),0];
 const Vw=[r[0],u[0],-f[0],0, r[1],u[1],-f[1],0, r[2],u[2],-f[2],0,
  -(r[0]*eye[0]+r[1]*eye[1]+r[2]*eye[2]),-(u[0]*eye[0]+u[1]*eye[1]+u[2]*eye[2]),
  f[0]*eye[0]+f[1]*eye[1]+f[2]*eye[2],1];
 const M=new Float32Array(16);
 for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;
  for(let k=0;k<4;k++)s+=P[k*4+i]*Vw[j*4+k];M[j*4+i]=s}
 return{M,eye,f};
}
function officeDraw(t){
 const gl=officeGL;if(!gl)return;
 const cv=gl.canvas,dpr=Math.min(1.5,devicePixelRatio||1);
 const w=Math.round(cv.clientWidth*dpr),h=Math.round(cv.clientHeight*dpr);
 if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
 gl.viewport(0,0,w,h);gl.clearColor(.93,.91,1,1);
 gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);
 const{M}=officeMat();gl.uniformMatrix4fv(gl._m,false,M);
 const{V,Q}=officeScene(t);
 const draw=(verts,tex)=>{
  const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(verts),gl.DYNAMIC_DRAW);
  const S=32;
  gl.enableVertexAttribArray(gl._p);gl.vertexAttribPointer(gl._p,3,gl.FLOAT,false,S,0);
  gl.enableVertexAttribArray(gl._c);gl.vertexAttribPointer(gl._c,3,gl.FLOAT,false,S,12);
  gl.enableVertexAttribArray(gl._u);gl.vertexAttribPointer(gl._u,2,gl.FLOAT,false,S,24);
  gl.uniform1f(gl._ton,tex?1:0);
  if(tex){gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,tex);
   gl.uniform1i(gl._tex,0)}
  gl.drawArrays(gl.TRIANGLES,0,verts.length/8);gl.deleteBuffer(buf)};
 draw(V,null);
 for(const d of OFFICE_DESKS){draw(Q[d.id],officeTexCache[d.id]);
  draw(Q[d.id+"-name"],officeTexCache[d.id+"-name"])}
}
function officeStep(dt){
 if(officeMode!=="walk")return;
 const sp=dt*.004,f=[Math.sin(officeCam.wyaw),Math.cos(officeCam.wyaw)],
  r=[Math.cos(officeCam.wyaw),-Math.sin(officeCam.wyaw)];
 let mx=officeJoy.x,my=-officeJoy.y;
 if(officeKeys.KeyW||officeKeys.ArrowUp)my+=1;if(officeKeys.KeyS||officeKeys.ArrowDown)my-=1;
 if(officeKeys.KeyA||officeKeys.ArrowLeft)mx-=1;if(officeKeys.KeyD||officeKeys.ArrowRight)mx+=1;
 officeCam.px=Math.max(-6.4,Math.min(6.4,officeCam.px+(f[0]*my+r[0]*mx)*sp));
 officeCam.pz=Math.max(-5.6,Math.min(6.2,officeCam.pz+(f[1]*my+r[1]*mx)*sp));
}
function officeLoop(t){
 if(curPage!=="office"){officeRAF=0;return}
 officeStep(16);officeDraw(t||0);
 officeRAF=requestAnimationFrame(officeLoop);
}
function office2d(){
 const cv=document.getElementById("office-canvas");if(!cv)return;
 const g=cv.getContext("2d");if(!g)return;
 cv.width=cv.clientWidth*1.5;cv.height=cv.clientHeight*1.5;
 g.fillStyle="#f0edff";g.fillRect(0,0,cv.width,cv.height);
 g.fillStyle="#4c1d95";g.font="bold 30px system-ui";
 g.fillText("2D office — WebGL unavailable on this device",30,48);
 for(const d of OFFICE_DESKS){
  const x=(d.x+7.2)/14.4*cv.width,y=(d.z+6.4)/12.8*cv.height;
  g.fillStyle="rgb("+d.color.map(c=>Math.round(c*255)).join(",")+")";
  g.beginPath();g.roundRect(x-110,y-46,220,92,18);g.fill();
  g.fillStyle="#fff";g.font="bold 30px system-ui";g.textAlign="center";
  g.fillText(d.name,x,y+4);g.font="21px system-ui";
  g.fillText(officeLines(d)[0].slice(0,26),x,y+34);g.textAlign="left"}
}
function officeInit(){
 const cv=document.getElementById("office-canvas");if(!cv||cv._office)return;cv._office=1;
 let gl=null;try{gl=cv.getContext("webgl",{antialias:true})}catch(e){}
 if(!gl){document.getElementById("office-note").textContent=
   "WebGL unavailable — honest 2D top-down office below; desks still open their pages.";
  office2d();return}
 officeGL=gl;
 const vs="attribute vec3 p;attribute vec3 c;attribute vec2 u;uniform mat4 m;"+
  "varying vec3 vc;varying vec2 vu;void main(){vc=c;vu=u;gl_Position=m*vec4(p,1.);}";
 const fs="precision mediump float;varying vec3 vc;varying vec2 vu;"+
  "uniform sampler2D tex;uniform float ton;void main(){"+
  "gl_FragColor=ton>.5?texture2D(tex,vec2(vu.x,1.-vu.y)):vec4(vc,1.);}";
 const sh=(ty,src)=>{const s=gl.createShader(ty);gl.shaderSource(s,src);
  gl.compileShader(s);return s};
 const pr=gl.createProgram();
 gl.attachShader(pr,sh(gl.VERTEX_SHADER,vs));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,fs));
 gl.linkProgram(pr);gl.useProgram(pr);
 gl._p=gl.getAttribLocation(pr,"p");gl._c=gl.getAttribLocation(pr,"c");
 gl._u=gl.getAttribLocation(pr,"u");gl._m=gl.getUniformLocation(pr,"m");
 gl._tex=gl.getUniformLocation(pr,"tex");gl._ton=gl.getUniformLocation(pr,"ton");
 officeScreens();
 // drag look / orbit, wheel zoom, tap desk pick
 let drag=null,moved=0;
 cv.addEventListener("pointerdown",e=>{drag={x:e.clientX,y:e.clientY};moved=0;
  cv.setPointerCapture(e.pointerId)});
 cv.addEventListener("pointermove",e=>{if(!drag)return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;moved+=Math.abs(dx)+Math.abs(dy);
  drag={x:e.clientX,y:e.clientY};
  if(officeMode==="walk"){officeCam.wyaw-=dx*.005;
   officeCam.wpitch=Math.max(-.9,Math.min(.9,officeCam.wpitch-dy*.005))}
  else{officeCam.yaw-=dx*.006;
   officeCam.pitch=Math.max(.08,Math.min(1.2,officeCam.pitch+dy*.005))}});
 cv.addEventListener("pointerup",e=>{drag=null;if(moved<8)officeTap(e)});
 cv.addEventListener("wheel",e=>{e.preventDefault();
  officeCam.dist=Math.max(6,Math.min(20,officeCam.dist+e.deltaY*.01))},{passive:false});
 document.addEventListener("keydown",e=>{officeKeys[e.code]=true});
 document.addEventListener("keyup",e=>{officeKeys[e.code]=false});
 // touch joystick
 const joy=document.getElementById("office-joy"),knob=document.getElementById("office-knob");
 if(joy){let jid=null;
  const setJ=e=>{const r=joy.getBoundingClientRect();
   let dx=(e.clientX-r.left-r.width/2)/(r.width/2),
       dy=(e.clientY-r.top-r.height/2)/(r.height/2);
   const m=Math.hypot(dx,dy);if(m>1){dx/=m;dy/=m}
   officeJoy={x:dx,y:dy};
   knob.style.transform="translate("+(dx*34)+"px,"+(dy*34)+"px)"};
  joy.addEventListener("pointerdown",e=>{jid=e.pointerId;
   joy.setPointerCapture(jid);setJ(e);e.preventDefault()});
  joy.addEventListener("pointermove",e=>{if(e.pointerId===jid)setJ(e)});
  const endJ=()=>{jid=null;officeJoy={x:0,y:0};knob.style.transform=""};
  joy.addEventListener("pointerup",endJ);joy.addEventListener("pointercancel",endJ)}
 const modeBtn=document.getElementById("office-mode");
 if(modeBtn)modeBtn.onclick=()=>{
  officeMode=officeMode==="orbit"?"walk":"orbit";
  modeBtn.textContent=officeMode==="walk"?"🛰 Orbit view":"🚶 Walk (WASD / joystick)";
  document.getElementById("office-note").textContent=officeMode==="walk"?
   "Walk: WASD/arrows or joystick, drag to look, tap a desk to open it.":
   "Orbit: drag to look around, scroll to zoom, tap a desk to open it."};
}
function officeTap(e){
 const cv=document.getElementById("office-canvas"),r=cv.getBoundingClientRect();
 const{M}=officeMat();let best=null,bd=1e9;
 for(const d of OFFICE_DESKS){
  const p=[d.x,1.2,d.z,1],o=[0,0,0,0];
  for(let i=0;i<4;i++)o[i]=M[i]*p[0]+M[4+i]*p[1]+M[8+i]*p[2]+M[12+i]*p[3];
  if(o[3]<=0)continue;
  const sx=r.left+(o[0]/o[3]*.5+.5)*r.width,sy=r.top+(.5-o[1]/o[3]*.5)*r.height;
  const dist=Math.hypot(e.clientX-sx,e.clientY-sy);
  if(dist<bd){bd=dist;best=d}}
 if(best&&bd<110)officePick(best);
}
window.renderOffice=function(){
 officeInit();officeStatus();
 if(officeGL&&!officeRAF)officeRAF=requestAnimationFrame(officeLoop);
 if(!officeGL)office2d();
};
setInterval(()=>{if(curPage==="office")officeStatus()},30000);

</script>
</body></html>
"""

_rate = {}
def _rate_ok(key, limit, window):
    now = _time.time()
    hits = [t for t in _rate.get(key, []) if now - t < window]
    if len(hits) >= limit:
        _rate[key] = hits; return False
    hits.append(now); _rate[key] = hits
    if len(_rate) > 5000: _rate.clear()
    return True
_BOOT_AT = _time.time(); _perf_ms = []; _perf_lock = threading.Lock()
def perf_stats():
    with _perf_lock: ms = sorted(_perf_ms)
    p95 = ms[min(len(ms)-1, int(len(ms)*0.95))] if ms else 0
    return {"requests": len(ms), "p95_ms": round(p95,1),
            "uptime_s": round(_time.time()-_BOOT_AT,1),
            "html_bytes": len(HTML.encode()),
            "html_gzip_bytes": len(_HTML_GZ)}
def backup_drill():
    """Restore drill: snapshot home to .drill, re-read+validate, remove.
    Never returns contents/secrets; proves backup path actually restores."""
    with _home_lock:
        home = load_home(); raw = json.dumps(home, ensure_ascii=False)
        path = HOME_FILE + ".drill"
        fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(raw); f.flush(); os.fsync(f.fileno())
        try:
            with open(path, encoding="utf-8") as f: restored = json.load(f)
            ok = isinstance(restored, dict) and isinstance(restored.get("scopes"), dict)
            return {"ok": bool(ok), "restored_scopes": len(restored.get("scopes") or {}),
                    "bytes": len(raw.encode()),
                    "sha256": hashlib.sha256(raw.encode()).hexdigest()[:16]}
        finally:
            try: os.unlink(path)
            except OSError: pass
_HTML_GZ = gzip.compress(HTML.encode(), 6)
_HTML_ETAG = '"' + hashlib.sha256(HTML.encode()).hexdigest()[:16] + '"'
_SW_GZ = gzip.compress(SW_JS.encode(), 6)
_SW_ETAG = '"' + hashlib.sha256(SW_JS.encode()).hexdigest()[:16] + '"'
class DevonServer(ThreadingHTTPServer):
    daemon_threads = True; request_queue_size = 128; allow_reuse_address = True
class H(BaseHTTPRequestHandler):
    timeout = 30
    protocol_version = "HTTP/1.1"
    def _send(self, code, body, ctype="application/json; charset=utf-8", cache="no-store", etag=None, pre_gz=None):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        if etag and self.headers.get("If-None-Match") == etag:
            self.send_response(304); self.send_header("etag", etag)
            self.send_header("cache-control", cache); self.send_header("content-length", "0")
            self.end_headers(); return
        gz = "gzip" in (self.headers.get("Accept-Encoding") or "") and len(b) > 1024
        if gz: b = pre_gz if pre_gz is not None else gzip.compress(b, 6)
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(b)))
        if gz: self.send_header("content-encoding", "gzip"); self.send_header("vary", "Accept-Encoding")
        if etag: self.send_header("etag", etag)
        self.send_header("x-content-type-options", "nosniff")
        self.send_header("x-frame-options", "DENY")
        self.send_header("referrer-policy", "no-referrer")
        self.send_header("permissions-policy", "microphone=(self)")
        self.send_header("cache-control", cache)
        if ctype.startswith("text/html"):
            self.send_header("content-security-policy",
                             "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; img-src data: blob:; media-src blob:; "
                             "connect-src 'self'; worker-src 'self' blob:; manifest-src 'self'")
        self.end_headers()
        self.wfile.write(b)
    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False))
    def do_GET(self):
        _t0 = _time.time()
        try: self._get()
        except Exception: self._json(500, {"error": "something broke — try again"})
        finally:
            with _perf_lock:
                _perf_ms.append((_time.time()-_t0)*1000)
                del _perf_ms[:-500]
    def _get(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/": self._send(200, HTML, "text/html; charset=utf-8", cache="no-cache", etag=_HTML_ETAG, pre_gz=_HTML_GZ)
        elif path == "/manifest.webmanifest":
            self._json(200, manifest())
        elif path == "/sw.js":
            self._send(200, SW_JS, "text/javascript", cache="no-cache", etag=_SW_ETAG, pre_gz=_SW_GZ)
        elif path == "/icon.svg":
            self._send(200, "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'>"
                       "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
                       "<stop offset='0' stop-color='#8b5cf6'/><stop offset='1' stop-color='#ec4899'/>"
                       "</linearGradient></defs><rect width='100' height='100' rx='24' fill='url(#g)'/>"
                       "<text x='50' y='68' font-size='54' text-anchor='middle'>D</text></svg>",
                       "image/svg+xml")
        elif path == "/api/health":
            if "lite=1" in urllib.parse.urlsplit(self.path).query:
                return self._json(200, {"ok": True, "ready": brain_live_cached(),
                    "mock": MOCK, **build_stamp(), "brain_live": brain_live_cached(),
                    "perf": "gzip+etag+keepalive+lite-health-v1"})
            _arch = architecture_status()
            self._json(200, {"ok": True, "ready": brain_live() and all(
                                 c["state"] != "open"
                                 for c in _arch["connectors"].values()),
                             "mock": MOCK, **build_stamp(),
                             "sprite": sprite_name(),
                             "owner_key_configured": bool(OWNER_KEY),
                             "personal": True, "model_key": brain_live(), "brain": brain_status(),
                             "memory": "provenance-v1", "voice": voice_status(), "accounts": True, "multi_chat": True,
                             "artifacts": True, "settings": True, "locale": "catalog+ip-detect-v1", "search": True, "export": True, "shell": "landing-chat-pages-nav-v2", "judge60": "hero-messy-job+result-card+receipt-verify-v1", "judge_demo": "explicit-commands+proof-prominence+share-export-v1", "teamcheck": "door-prefixes+fact-recall-v1", "day": "today-board-v47-doors32", "judge_run": "judge-run-v1", "seed": "seed-honesty-v1", "density": "mobile-density-v1", "chat": "compact-chat-v1+grid-proportions-v1", "web": "fullscreen-chat+hash-nav+autoscroll-pin+thinking-call-artifact+control-races+settings-truth+residual-truth+focus-truth+typed-truth+ime-enter+artifact-truth+ime229+focus-honesty-v9+safari-compend+ambig-reconcile+focus-away-v10+compend-oneshot+reconcile-verify+hero-accept-v11+ime-sig+away-rect+acct-reconcile+hero-seq-v12+ime-spent+away-wheel+save-identity+rename-ws+hero-el-v13+ime229-recreated+away-pagedown+home-id+guest-home+hero-deleg-v14+ime-clearer-text+away-arrows+acctrel-no-samename+home-hmac+artgo-refocus-btn-v15+away-act-ctl+acctrel-scope+home-stablekey+refocus-btn-first-v16+scope-id+partial-render-identity+receipt-warning-truth-v17+identity-key-decoupled+stale-render-gen+cache-identity-strip-v18+legacy-sunset+cache-allowlist+switch-clear+empty-capture-baseline-v19+cache-expiry-bind+tombstone-prune+sw-flush-mutex+toast-switch-clear-v20+sunset-marker+union-cap+pending-lock+cache-staletab+expiry-render+oldsw-clear+toast-gen-v21+sunset-sidecar+save-failclosed+shown-ledger+cache-mac+swlock-toast-v22+sunset-multisidecar+cache-sanity+switch-intent-v23+sunset-dirparent+cache-scopebind+swseq-sessionlock+home-symlink-v24+cache-idbbk+swseq-applied-once+seq-window+sunset-anchor-v25+cache-hmac256+seq-window60+sunset-ancestors+bk-crosstab-v26+bk-mintlock+idb-error-truth+seq-window10+sunset-stateanchor-v27+bk-lease+stale-grace+sunset-defaultanchor-v28",
                             "game": "game-v2-mines-slots-duel-guess-quests-shop", "image_gen": "free-ladder-v1-pollinations-nokey+svg-fallback", "media": media_status(), "office": office_status(), "system_organs": "schedules+goals+calendar+import+activity-v1", "offline": "pwa-shell+local-brain+outbox-sync-v1", "support": "tickets+instant-diagnosis+admin-v1", "telegram":"per-user-botfather-webhook-linkcode-v1","nav":"seamless-v1","grid":"grid-v2-8px-rhythm", "refill_organs": "files+schedule-jobs+organs-ui+generic-connectors-v1", "dx_di": "api-keys+webhooks+docs-registry+traces+insights+design-tokens-v1", "background": background_status(), "automation": automation_status(), "push": "web-push-vapid", "browser": "own-profile-ssrf-guarded", "connector": connector_status(),
                             "perf": "gzip+etag+keepalive+lite-health-v1", "perf_stats": perf_stats(), "architecture": _arch})
        elif path == "/api/judge":
            q = {k: v[0] for k, v in
                 urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
            try: self._json(200, judge_api(q, write=False))
            except ValueError as e: self._json(400, {"error": str(e)})
        elif path == "/api/state":
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            self._json(200, personal_state((qs.get("session") or [""])[0],
                       self.headers.get("x-devon-owner-key", ""),
                       (qs.get("chat") or [""])[0]))
        elif path == "/api/catalog":
            self._json(200, {"catalog": [{k: v for k, v in c.items()
                             if k != "born_from"} for c in CATALOG],
                             "registry": sorted(REGISTRY)})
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
    def _body(self, limit=MAX_BODY):
        try: n = int(self.headers.get("content-length", ""))
        except ValueError: raise ValueError("content-length required")
        if n < 0 or n > limit: raise ValueError("body too large")
        raw = self.rfile.read(n)
        try: d = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("body must be UTF-8 JSON")
        if not isinstance(d, dict): raise ValueError("body must be a JSON object")
        return d
    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        ip = self.headers.get("Fly-Client-IP") or self.client_address[0]
        limits = {"/api/chat": (30, 60), "/api/voice": (10, 60),
                  "/api/auth": (20, 600), "/api/device": (30, 600), "/api/run": (10, 600),
                  "/api/judge": (30, 60), "/api/browser": (30, 60), "/api/push": (60, 60), "/api/automation/wake": (30, 60), "/api/receipt": (30, 60), "/api/support": (20, 600), "/api/offline": (30, 60), "/api/telegram": (20, 600), "/api/files": (30, 600), "/api/connectors": (30, 600), "/api/media": (20, 600)}
        if path in limits and not _rate_ok(ip + path, *limits[path]):
            return self._json(429, {"error": "slow down a moment — rate limit, try again shortly"})
        if "application/json" not in (self.headers.get("content-type") or ""):
            return self._json(400, {"error": "content-type must be application/json"})
        try:
            d = self._body(4_500_000 if path in ("/api/voice", "/api/files", "/api/media") else 1_200_000 if path == "/api/support" else MAX_BODY)
            if path == "/api/voice":
                self._json(200, voice_chat(d.get("audio_b64", ""), d.get("mime", "audio/webm"),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("idempotency_key", ""), d.get("chat_id", "")))
            elif path == "/api/media":
                self._json(200, media_action(d.get("action", "list"), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""), d.get("prompt", ""),
                           d.get("kind", ""), d.get("audio_b64", ""), d.get("mime", "audio/webm"),
                           d.get("media_id", "")))
            elif path == "/api/auth":
                self._json(200, auth_action(d.get("action", ""),
                           d.get("username", ""), d.get("password", ""),
                           d.get("session", ""), d.get("recovery_code", ""),
                           d.get("new_password", ""), d.get("device_pub"),
                           d.get("device_name", "")))
            elif path == "/api/device":
                self._json(200, device_action(d.get("action", ""),
                           d.get("session", ""), d.get("pub"),
                           d.get("name", ""), d.get("nonce", ""),
                           d.get("sig", ""), d.get("device_id", ""),
                           d.get("username", ""), d.get("password", ""),
                           d.get("recovery_code", ""),
                           bool(d.get("revoke_others"))))
            elif path == "/api/artifacts":
                self._json(200, artifacts_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("artifact_id", ""), d.get("title", ""),
                           d.get("content", ""), d.get("kind", "note")))
            elif path == "/api/locale":
                self._json(200, locale_action(d.get("action", "catalog"),
                           self.headers.get("Fly-Client-IP") or self.headers.get("X-Forwarded-For") or ip,
                           d.get("browser")))
            elif path == "/api/settings":
                self._json(200, settings_action(d.get("action", "update"), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("settings"), d.get("profile")))
            elif path == "/api/tasks":
                self._json(200, tasks_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("index", -1), d.get("text", ""), d.get("due", "")))
            elif path == "/api/notes":
                self._json(200, notes_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("index", -1), d.get("text", "")))
            elif path == "/api/memory":
                self._json(200, memory_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""), d.get("text", "")))
            elif path == "/api/search":
                self._json(200, search_all(d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""), d.get("query", "")))
            elif path == "/api/files":
                self._json(200, files_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""), d.get("file_id", ""),
                           d.get("name", ""), d.get("mime", ""), d.get("data_b64", ""),
                           d.get("query", "")))
            elif path == "/api/connectors":
                self._json(200, connectors_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""), d.get("name", ""),
                           d.get("base_url", ""), d.get("auth_header", "Authorization"),
                           d.get("auth_value", ""), d.get("test_path", "/"), d.get("path", "")))
            elif path == "/api/schedules":
                self._json(200, schedules_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("schedule_id", ""), d.get("text", ""),
                           d.get("cadence", "daily"), d.get("at", "09:00"), d.get("kind", "notify")))
            elif path == "/api/goals":
                self._json(200, goals_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("goal_id", ""), d.get("text", ""),
                           d.get("target", 0), d.get("unit", ""), d.get("amount", 0)))
            elif path == "/api/calendar":
                self._json(200, calendar_action(d.get("action", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("event_id", ""), d.get("text", ""),
                           d.get("start", ""), d.get("end", ""), d.get("place", "")))
            elif path == "/api/import":
                self._json(200, import_data(d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("payload"), d.get("mode", "merge")))
            elif path == "/api/export":
                self._json(200, export_data(d.get("session", ""),
                           self.headers.get("x-devon-owner-key", "")))
            elif path == "/api/chats":
                self._json(200, chats_action(d.get("action", ""),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("chat_id", ""), d.get("title", "")))
            elif path == "/api/push":
                self._json(200, push_action(d.get("action", ""),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("subscription"), d.get("endpoint", ""),
                           d.get("ids")))
            elif path == "/api/browser":
                self._json(200, browser_action(d.get("action", ""),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("url", ""), d.get("form", 0),
                           d.get("fields")))
            elif path == "/api/watch":
                self._json(200, watch_action(d.get("action", ""),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("url", ""), d.get("label", ""),
                           d.get("watch_id", ""), d.get("interval_min", 60)))
            elif path == "/api/automation/wake":
                code, out = automation_wake_api(
                    self.headers.get("x-devon-automation-key", ""),
                    d.get("nonce", ""), d.get("session"))
                self._json(code, out)
            elif path == "/api/support":
                self._json(200, support_action(d.get("action", ""),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""), d))
            elif path == "/api/offline":
                self._json(200, offline_sync(d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("ops")))
            elif path == "/api/telegram":
                self._json(200, telegram_action(d.get("action", ""),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("token", "")))
            elif path.startswith("/api/telegram/webhook/"):
                self._json(200, telegram_webhook(
                    path.rsplit("/", 1)[-1],
                    self.headers.get("x-telegram-bot-api-secret-token", ""), d))
            elif path == "/api/dev":
                self._json(200, dev_action(d.get("action", ""),
                           d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("name", ""), d.get("scopes"),
                           d.get("key_id", ""), d.get("url", ""),
                           d.get("events"), d.get("webhook_id", ""),
                           d.get("message", "")))
            elif path == "/api/v1/call":
                auth = self.headers.get("authorization", "")
                key = auth[7:] if auth.lower().startswith("bearer ") else d.get("api_key", "")
                out = dev_api_call(key, d.get("method", ""), d.get("args"))
                self._json(200 if out.get("ok") else 401, out)
            elif path == "/api/chat":
                self._json(200, chat(d.get("message", ""), d.get("session", ""),
                           self.headers.get("x-devon-owner-key", ""),
                           d.get("idempotency_key", ""), d.get("chat_id", "")))
            elif path == "/api/run":
                self._json(200, run(d.get("request", ""),
                                    d.get("audience", "public"),
                                    self.headers.get("x-devon-owner-key", "")))
            elif path == "/api/demo/reset":
                code, out = demo_reset_api(
                    d.get("session", ""),
                    self.headers.get("x-devon-owner-key", ""),
                    d.get("confirm", ""))
                self._json(code, out)
            elif path == "/api/receipt":
                self._json(200, verify_receipt_api(
                    d.get("session", ""),
                    self.headers.get("x-devon-owner-key", ""),
                    d.get("receipt", "")))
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
    start_background()
    print(f"devon-canary on :{port} mock={MOCK}", flush=True)
    DevonServer(("0.0.0.0", port), H).serve_forever()
