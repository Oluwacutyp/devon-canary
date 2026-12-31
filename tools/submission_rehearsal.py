#!/usr/bin/env python3
"""Submission rehearsal: final dry-run, never posts or submits.

Composes the operator receipt (tools/operator.py) with the packet
(docs/SUBMISSION-PACKET.md) and the post/form drafts
(docs/SUBMISSION-REHEARSAL.md). Gate first: the live health stamp is
re-fetched and must equal the expected full-40 head at
today-board-v47-doors32, or verdict is blocked_build_stamp and
ZERO packet checks run (exit 3). Unreachable is distinct (exit 1,
zero checks). --offline runs packet checks but can never pass:
verdict is capped at blocked_health_unverified (exit 3).

Checks refuse: lying/stale operator receipts (schema, recomputed
hash, stages, blockers union, demo_ready consistency, freshness),
unfilled <FILL:...> placeholders, stale full-40 heads, missing
@flydotio / live / repo links in post drafts, X draft over 280
chars, form fields out of bounds or credential-bearing, secret-
shaped text anywhere, and overclaims (brain-live dressing while
brain_not_live blocks, claimed posted/submitted). Aggregate pass
additionally requires operator demo_ready true with no blockers;
pass-with-blockers is blocked_demo_ready (exit 3), named.

Honesty: receipt is a SELF-REPORTED LOG (unkeyed hash, accidental-
edit detection only; anyone can mint one — never proof alone).
Expected build is operator-attested: source it from GitHub main at
run time. submit_allowed/post_allowed/live are always False: a
human posts first (tagging @flydotio), saves the post URL, then
submits. This tool never deploys, posts, or submits.
Exit 0 rehearsal_pass, 1 fail/unreachable, 3 blocked, 2 bad input.
"""
import argparse, datetime, hashlib, importlib.util, json, os, pathlib
import re, secrets, sys, time
import urllib.request, urllib.error, urllib.parse

PINNED_LIVE_HOST = "devon-canary-camdj.sprites.app"
LIVE_URL = "https://" + PINNED_LIVE_HOST
REPO_URL = "https://github.com/Oluwacutyp/devon-canary"
DAY = "today-board-v47-doors32"
SUBMISSION_VERSION = "submission-rehearsal-v2-brain-stage"
OPERATOR_VERSION = "operator-runbook-v2-brain-stage"
DEADLINE = "11:59 PM Pacific, Friday 2027-01-01"
BEATS = ["teach", "task", "correction_rule", "morning", "proof"]
OPERATOR_MAX_AGE_S = 3600

CHECKLIST = [
    "1. Fetch GitHub main head (full-40) at run time; never reuse a "
    "stale head from a packet or receipt.",
    "2. Redeploy + run tools/operator.py until aggregate pass with "
    "demo_ready true (see docs/OPERATOR-RUNBOOK.md). Blocked stamp "
    "or blockers named = do not record/post/submit.",
    "3. Fill every <FILL:...> in docs/SUBMISSION-PACKET.md and "
    "docs/SUBMISSION-REHEARSAL.md at the exact landed head (head, "
    "test count, post URL after posting, video URL if recorded).",
    "4. Record the 60s demo in ?demo=1 fresh guest (owner key off "
    "camera); verify @flydotio handle on the chosen platform.",
    "5. Dry-run: python3 tools/submission_rehearsal.py "
    "--expected-build <full-40> --operator-receipt operator.json "
    "--receipt submission-rehearsal.json (exit 3 = blocked, zero "
    "or capped checks; do not post/submit).",
    "6. Only on rehearsal_pass: post publicly tagging @flydotio, "
    "save the post URL into the form field, re-run the rehearsal, "
    "then submit at https://fly.io/hackmas/ before " + DEADLINE +
    " (target Dec 31), save confirmation, keep Sprite + connector "
    "alive through Jan 7. Entrant/billing are death/Anu hand steps.",
]

_SECRET_RE = re.compile(
    r"(?i)(ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}"
    r"|sk-[A-Za-z0-9]{8,}|sk_live_[A-Za-z0-9]{8,}"
    r"|xox[baprs]-[A-Za-z0-9-]{8,}|gsk_[A-Za-z0-9_-]{8,}"
    r"|AIza[A-Za-z0-9_-]{8,}|CANARY-OWNER-ONLY-[A-Za-z0-9]+"
    r"|AKIA[0-9A-Z]{16}|FlyV1\s+\S+|Bearer\s+[A-Za-z0-9._-]{8,}"
    r"|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|(api[_-]?key|secret|password|passwd|token|private[_-]?key)"
    r"\s*[:=]\s*\S+"
    r"|(password|passwd|api[_-]?key|secret|token)\s+is\s+\S+"
    r"|api[_-]?key\s+[A-Za-z0-9._-]{8,}"
    r"|[?&](auth|access_token|api_key|password|secret|signature|session|sig|token)="
    r"[^\s&]+)")
_BLOCKER = re.compile(r"[a-z][a-z0-9_]{0,63}")
_FILL = re.compile(r"(?i)(<\s*fill\b|\{\{|\bTODO\b|\bTBD\b)")
_HEX_RUN = re.compile(r"[0-9a-fA-F]{7,}")


def _load(name):
    path = pathlib.Path(__file__).resolve().parent / (name + ".py")
    spec = importlib.util.spec_from_file_location(
        "devon_stage_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _is_local(host):
    return _load("rehearse")._is_local(host)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect_refused")


def _call(opener, url, timeout=30):
    req = urllib.request.Request(url, method="GET", headers={
        "user-agent": "devon-submission-rehearsal"})
    with opener(req, timeout=timeout) as r:
        final = r.geturl() if hasattr(r, "geturl") else url

        def origin(u):
            p = urllib.parse.urlsplit(u)
            return (p.scheme, (p.hostname or "").lower(),
                    p.port or (443 if p.scheme == "https" else 80))
        if final != url:
            raise ValueError("redirect_refused")
        return json.loads(r.read(1_000_001).decode("utf-8"))


def _gate_ok(health, expected):
    # Same union gate as tools/operator.py, never a subset.
    return _load("operator")._gate_ok(health, expected)


def _clean_blockers(value):
    if not isinstance(value, list):
        return None
    out = [b for b in value
           if isinstance(b, str) and _BLOCKER.fullmatch(b)]
    return out if len(out) == len(value) else None


_OPERATOR_KEYS = {"schema", "at", "base", "expected_build",
                  "health", "stages", "verdict",
                  "stamp_stable_after_stages", "demo_blockers",
                  "demo_ready", "wall_ms", "run_nonce",
                  "host_class", "local_proven", "live_proven",
                  "honest", "receipt_sha256"}
_STAGE_KEYS = {"stage", "verdict", "beats_pass", "beats_total",
               "demo_blockers", "demo_ready", "judge_progress",
               "receipt_sha256", "brain_legs", "brain_scope",
               "brain_leg_max_age_s"}
_HEALTH_KEYS = {"ok", "mock", "build_sha", "build_exact",
                "build_stamp", "connector", "connector_fresh",
                "model_key", "day", "proof", "automation",
                "brain_contract", "onboarding", "judge_run",
                "seed", "demo_script", "a11y", "brain",
                "rehearsal", "operator", "submission", "entry",
                "brain_live",
                "connector_fresh_at", "automation_configured",
                "brain_fallback", "brain_chain",
                "brain_operator", "evidence_bundle", "doors"}
_BEAT_TOTALS = {"live_walk": 15, "demo_evidence": 10,
                "rehearse": 10, "brain_measure": 6}
_STAGE_ORDER = ["live_walk", "demo_evidence", "rehearse",
                "brain_measure"]


def _base_class(base):
    """Exact base binding: pinned https no port, or local http(s)
    loopback with optional port; no userinfo/path/query/fragment.
    Anything else is unverified and can never earn readiness."""
    if not isinstance(base, str) or base != base.strip():
        return "unverified_host"
    parts = urllib.parse.urlsplit(base)
    if (parts.username or parts.password or parts.query
            or parts.fragment or parts.path not in ("", "/")
            or "@" in parts.netloc):
        return "unverified_host"
    try:
        port = parts.port
    except ValueError:
        return "unverified_host"
    host = (parts.hostname or "").lower()
    if (parts.scheme == "https" and host == PINNED_LIVE_HOST
            and port is None):
        return "pinned_live"
    if parts.scheme in ("http", "https") and _is_local(host):
        return "local"
    return "unverified_host"


def _validate_operator(receipt, expected, now=None,
                       health_now=None):
    """Return (problems, blockers, demo_ready). A lying, stale, or
    inconsistent operator receipt never counts; problems are named,
    receipt content is never echoed."""
    problems = []
    if not isinstance(receipt, dict):
        return ["operator_receipt_not_object"], None, False
    if set(receipt) != _OPERATOR_KEYS:
        problems.append("operator_keys")
    if receipt.get("schema") != "devon-operator/1":
        problems.append("operator_schema")
    if receipt.get("expected_build") != expected:
        problems.append("operator_expected_build_mismatch")
    body = {k: v for k, v in receipt.items()
            if k != "receipt_sha256"}
    digest = hashlib.sha256(json.dumps(
        body, sort_keys=True).encode()).hexdigest()
    if receipt.get("receipt_sha256") != digest:
        problems.append("operator_receipt_hash")
    verdict = receipt.get("verdict")
    if verdict not in ("pass", "fail", "blocked_build_stamp",
                       "blocked_brain_not_live",
                       "blocked_fallback_not_proven",
                       "unreachable"):
        problems.append("operator_verdict")
    blockers = _clean_blockers(receipt.get("demo_blockers"))
    if blockers is None:
        problems.append("operator_blockers_malformed")
        blockers = []
    demo_ready = receipt.get("demo_ready")
    if demo_ready is not (verdict == "pass" and not blockers):
        problems.append("operator_demo_ready_inconsistent")
    if verdict == "pass" and receipt.get(
            "stamp_stable_after_stages") is not True:
        problems.append("operator_stamp_not_stable")
    stages = receipt.get("stages")
    if not isinstance(stages, list) or [
            s.get("stage") if isinstance(s, dict) else None
            for s in stages] != _STAGE_ORDER:
        problems.append("operator_stages")
        stages = []
    for s in stages:
        if not isinstance(s, dict) or set(s) != _STAGE_KEYS:
            problems.append("operator_stage_keys")
            break
        if not re.fullmatch(r"[0-9a-f]{64}",
                            str(s.get("receipt_sha256") or "")):
            problems.append("operator_stage_hash_format")
            break
        if _clean_blockers(s.get("demo_blockers")) is None:
            problems.append("operator_stage_blockers")
            break
    union = sorted({b for s in stages if isinstance(s, dict)
                    for b in (s.get("demo_blockers") or [])
                    if isinstance(b, str)})
    if union != sorted(blockers):
        problems.append("operator_blockers_union")
    if verdict == "pass":
        for s in stages:
            if (s.get("verdict") != "pass"
                    or s.get("beats_total")
                    != _BEAT_TOTALS.get(s.get("stage"))
                    or s.get("beats_pass") != s.get("beats_total")
                    or s.get("demo_ready") is not (
                        not s.get("demo_blockers"))):
                problems.append("operator_stage_inconsistent")
                break
        rehearse = stages[2] if len(stages) == 4 else {}
        if rehearse.get("judge_progress") != "5/5":
            problems.append("operator_judge_progress")
        brain = stages[3] if len(stages) == 4 else {}
        if (brain.get("brain_legs") != ["gemini", "groq"]
                or brain.get("brain_scope") != "guest"):
            problems.append("operator_brain_legs_or_scope")
        for s in stages[:3]:
            if (s.get("brain_legs") is not None
                    or s.get("brain_scope") is not None
                    or s.get("brain_leg_max_age_s") is not None):
                problems.append("operator_stage_junk_fields")
                break
        if brain.get("judge_progress") is not None:
            problems.append("operator_stage_junk_fields")
    health = receipt.get("health")
    gate_fields = _load("operator").GATE_FIELDS
    if (not isinstance(health, dict)
            or set(health) != _HEALTH_KEYS
            or health.get("build_sha") != expected
            or health.get("build_exact") is not True
            or health.get("mock") is not False
            or health.get("ok") is not True
            or any(health.get(k) != v
                   for k, v in gate_fields.items())):
        problems.append("operator_health")
    # Brain honesty: both legs via the brain_measure stage, or
    # the named blocker must block. Env model_key earns nothing.
    brain_stage = next((s for s in stages if isinstance(s, dict)
                        and s.get("stage") == "brain_measure"), {})
    brain_pass = (brain_stage.get("verdict") == "pass"
                  and brain_stage.get("brain_legs")
                  == ["gemini", "groq"])
    if not brain_pass:
        want = ("brain_fallback_not_proven"
                if brain_stage.get("brain_legs")
                in (["gemini"], ["groq"])
                or verdict == "blocked_fallback_not_proven"
                else "brain_not_live")
        if want not in blockers:
            problems.append("brain_blocker_missing")
        if demo_ready:
            problems.append("brain_demo_ready_dressed")
    live_health = health_now if isinstance(health_now, dict) \
        and health_now else health if isinstance(health, dict) \
        else {}
    if live_health.get("automation_configured") is not True \
            and not any(b.startswith("proactive_automation")
                        for b in blockers):
        problems.append("automation_blocker_missing")
    if not isinstance(receipt.get("wall_ms"), int) \
            or isinstance(receipt.get("wall_ms"), bool) \
            or receipt.get("wall_ms", -1) < 0:
        problems.append("operator_wall_ms")
    if "SELF-REPORTED" not in str(receipt.get("honest") or ""):
        problems.append("operator_honest")
    if isinstance(health_now, dict) and health_now \
            and live_health.get("connector_fresh") is not True \
            and "connector_fresh_call_not_proven" not in blockers:
        problems.append("connector_blocker_missing")
    if (not isinstance(receipt.get("honest"), str)
            or "SELF-REPORTED" not in receipt["honest"]
            or not isinstance(receipt.get("wall_ms"), int)
            or isinstance(receipt.get("wall_ms"), bool)
            or not 0 <= receipt["wall_ms"] <= 3600000
            or not re.fullmatch(r"[0-9a-f]{16}",
                                str(receipt.get("run_nonce")
                                    or ""))):
        problems.append("operator_honest_or_timing")
    if isinstance(health, dict) and (
            not isinstance(health.get("model_key"), bool)
            or not isinstance(health.get("connector"), str)
            or not re.fullmatch(r"[A-Za-z0-9._/-]{0,80}",
                                health.get("connector") or "")):
        problems.append("operator_health_types")
    host_class = _base_class(receipt.get("base"))
    if receipt.get("host_class") != host_class \
            or host_class == "unverified_host":
        problems.append("operator_host_class")
    if receipt.get("live_proven") is not (
            verdict == "pass" and host_class == "pinned_live"):
        problems.append("operator_live_proven_inconsistent")
    if receipt.get("local_proven") is not (
            verdict == "pass" and host_class == "local"):
        problems.append("operator_local_proven_inconsistent")
    try:
        at = datetime.datetime.strptime(
            str(receipt.get("at")), "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc)
        age = ((now or datetime.datetime.now(
            datetime.timezone.utc)) - at).total_seconds()
        if age < -60 or age > OPERATOR_MAX_AGE_S:
            problems.append("operator_receipt_stale")
        brain_age = brain_stage.get("brain_leg_max_age_s")
        if verdict == "pass" and (
                not isinstance(brain_age, int)
                or isinstance(brain_age, bool)
                or not 0 <= brain_age <= 3600
                or age + brain_age > OPERATOR_MAX_AGE_S):
            problems.append("operator_brain_legs_stale")
    except (ValueError, TypeError):
        problems.append("operator_receipt_time")
    return problems, blockers, bool(demo_ready) and not problems


def _section(text, kind, name):
    hits = re.findall(r"<!--\s*" + kind + ":" + name + r"\s*-->"
                      r"(.*?)<!--\s*/" + kind + ":" + name
                      + r"\s*-->", text, re.S)
    return hits[0].strip() if len(hits) == 1 else None


def _https_ok(url, platform=False):
    if not isinstance(url, str) or url != url.strip() \
            or any(ord(c) <= 32 for c in url):
        return False
    parts = urllib.parse.urlsplit(url)
    try:
        port = parts.port
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if (parts.scheme != "https" or not host
            or parts.username or parts.password or parts.fragment
            or "@" in parts.netloc
            or (port is not None and not 1 <= port <= 65535)
            or _SECRET_RE.search(url)):
        return False
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?"
                        r"(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", host):
        return False
    if host in ("localhost",) or host.endswith(".local"):
        return False
    try:
        import ipaddress
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            return False
    except ValueError:
        pass
    query_keys = {k.lower() for k, _ in
                  urllib.parse.parse_qsl(parts.query)}
    if query_keys & {"auth", "key", "token", "access_token",
                     "api_key", "password", "secret", "signature"}:
        return False
    if platform:
        hosts = {"x.com", "www.x.com", "twitter.com",
                 "www.twitter.com", "bsky.app", "linkedin.com",
                 "www.linkedin.com", "reddit.com",
                 "www.reddit.com", "old.reddit.com"}
        # Canonical post URLs need no query or explicit port;
        # either can smuggle session/signature material that
        # would be echoed into receipts.
        if host not in hosts or parts.path in ("", "/") \
                or parts.query or port is not None:
            return False
    return True


def _packet_checks(packet, rehearsal, operator_text, expected,
                   blockers, brain_pass=False):
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "pass": bool(ok),
                       "detail": detail})

    both = packet + "\n" + rehearsal
    add("no_unfilled_fill", not _FILL.search(both),
        "every fill placeholder filled at packaged head"
        if not _FILL.search(both) else "unfilled placeholder remains")
    anchored = all(
        re.search(r"(?m)^- Head at packaging: `?" + expected + r"`?",
                  doc) for doc in (packet, rehearsal))
    # Refresh-audit sections are historical records that
    # explicitly must not be reused as the packaging head;
    # their audit/snapshot hex is not a stale-head claim.
    _non_audit = re.sub(
        r"(?ms)^## Refresh audit.*?nothing posted or submitted\.",
        "", both)
    stale = {h.lower() for h in _HEX_RUN.findall(_non_audit)
             if not expected.startswith(h.lower())}
    add("packet_head_exact", anchored and not stale,
        "labelled head lines carry expected full-40, no stale hex"
        if anchored and not stale
        else "labelled head missing or stale hex present")
    m = re.search(r"(?m)^- Tests: ([0-9][0-9,]*)", packet)
    add("packet_tests_filled", bool(m) and 0 < int(
        m.group(1).replace(",", "")) < 10000,
        "test count filled from packaged head" if m
        else "test count unfilled or implausible")
    add("canonical_beats",
        "teach/task/correction_rule/morning/proof" in packet,
        "teach/task/correction_rule/morning/proof in order")
    add("deadline_and_hand_steps",
        "2027-01-01" in both and "Pacific" in both
        and "entrant" in both.lower()
        and "billing" in both.lower(),
        "deadline + entrant/billing hand steps named")
    limits = {"x": 280, "bluesky": 300, "linkedin": 3000,
              "reddit": 10000}
    for platform, limit in limits.items():
        draft = _section(rehearsal, "post", platform)
        urls = {u.rstrip(".,;:!?") for u in
                re.findall(r"https://[^\s<>\)\]]+", draft or "")}
        ok = (draft is not None
              and re.search(r"(?<![\w.])@flydotio(?![\w]|\.[\w])", draft)
              and LIVE_URL in urls and REPO_URL in urls
              and len(draft) <= limit
              and not _FILL.search(draft))
        add("post_draft_" + platform, ok,
            "@flydotio + exact live/repo URLs, <=" + str(limit)
            + " chars, exactly one section"
            if ok else "draft missing/duplicate/over-length")
    title = _section(rehearsal, "form", "title")
    desc = _section(rehearsal, "form", "description")
    code = _section(rehearsal, "form", "code")
    live = _section(rehearsal, "form", "live")
    post_url = _section(rehearsal, "form", "post_url")
    video = _section(rehearsal, "form", "video_url")
    add("form_title", title is not None and 0 < len(title) <= 120
        and not _FILL.search(title),
        "title present, <=120 chars, no placeholder")
    add("form_description",
        desc is not None and 50 <= len(desc) <= 2000
        and not _FILL.search(desc),
        "description present, 50..2000 chars, no placeholder")
    add("form_code_live", code == REPO_URL and live == LIVE_URL,
        "code/live fields are this repo + pinned Sprite")
    add("form_post_url", _https_ok(post_url or "", platform=True),
        "post URL on known platform, credential-free https")
    add("form_video_url",
        video is not None and (video == "none"
                               or _https_ok(video)),
        "video URL strict https or exactly none")
    add("no_secrets", not _SECRET_RE.search(
        both + "\n" + operator_text),
        "no secret-shaped text in packet/drafts/receipt")
    scrubbed = both
    for phrase in (r"no\s+model key wired yet",
                   r"fresh-call proof owed",
                   r"never called fresh",
                   r"fixture[^.]*never[^.]*fresh",
                   r"until the automation cron is recorded",
                   r"automation cron not recorded",
                   r"nothing here has been posted[^.]*",
                   r"nothing posted",
                   r"post before submitting",
                   r"post publicly tagging",
                   r"then submits?",
                   r"before submitting",
                   r"(live brain|brain live|live model)"
                   r"[^.]*\bunproven\b",
                   r"brain is unproven"):
        scrubbed = re.sub(r"(?i)" + phrase, "", scrubbed)
    overclaim = []
    if not brain_pass and re.search(
            r"(?i)(model key wired|llm[- ]powered|"
            r"gpt[- ]powered|ai[- ]powered|brain is live|"
            r"live brain|brain live|live model|"
            r"(gemini|groq) is live|live (gemini|groq)|"
            r"powered by (gemini|groq)|real model repl|"
            r"fresh provider receipts prove|"
            r"both legs (are )?(proven|live|fresh)|"
            r"live llm|powered by a|llm brain|ai brain is)",
            scrubbed):
        overclaim.append("brain_live_dressed")
    flat = re.sub(r"\s+", " ", both.lower())
    honest_brain = ("no model key" in flat
                    or ("gemini primary" in flat
                        and "groq fallback" in flat
                        and "both legs" in flat))
    if not honest_brain:
        overclaim.append("honest_brain_line_missing")
    if re.search(r"(?i)(connector fresh\b|fresh connector call|"
                 r"cron running|automation recorded|"
                 r"proactive wake (is )?live|connector is fresh|"
                 r"automation is running|automation running)", scrubbed):
        overclaim.append("connector_or_cron_dressed")
    if re.search(r"(?i)(\b(we|i) (have )?(submitted|posted)\b|"
                 r"submission complete|posted publicly|"
                 r"entry submitted|we'?ve submitted|"
                 r"we'?ve posted|already submitted)", scrubbed):
        overclaim.append("claimed_posted_or_submitted")
    m = re.search(r"(?m)^- Tests: (\d+)", packet)
    add("tests_count_sane", bool(m) and int(m.group(1)) >= 100,
        "tests count >=100 at packaged head"
        if m and int(m.group(1)) >= 100
        else "tests count missing/implausible")
    add("no_overclaim", not overclaim,
        "no brain/connector/cron dressing, no claimed post/submit"
        if not overclaim else ",".join(overclaim))
    return checks


def run_rehearsal(expected_build, operator_receipt, packet_text,
                  rehearsal_text, base="https://" + PINNED_LIVE_HOST,
                  opener=None, offline=False, now=None):
    if not re.fullmatch(r"[0-9a-fA-F]{40}",
                        str(expected_build or "")):
        raise ValueError("bad_input:expected_build (full-40 required)")
    expected = expected_build.lower()
    base = (base or "").rstrip("/")
    parts = urllib.parse.urlsplit(base)
    if not offline:
        if parts.scheme != "https" and not _is_local(parts.hostname):
            raise ValueError("bad_input:base (https required)")
        if (parts.username or parts.password or parts.query
                or parts.fragment or parts.path not in ("", "/")):
            raise ValueError("bad_input:base (root, no credentials)")
    wall0 = time.monotonic()
    health, unreachable, redirect = {}, False, False
    if not offline:
        opener = opener or urllib.request.build_opener(
            _NoRedirect).open
        try:
            health = _call(opener, base + "/api/health")
            if not isinstance(health, dict):
                health = {"error": "health_not_object"}
        except urllib.error.HTTPError as e:
            health = {"error": "http_" + str(e.code)}
        except (urllib.error.URLError, TimeoutError,
                ConnectionError, OSError) as e:
            health, unreachable = {"error": type(e).__name__}, True
        except ValueError:
            health, redirect = {"error": "redirect_refused"}, True
        except Exception as e:
            health = {"error": type(e).__name__}
    gate = not offline and not unreachable and not redirect \
        and _gate_ok(
        health, expected)
    checks, problems, blockers, demo_ready = [], [], [], False
    if gate or offline:
        problems, blockers, demo_ready = _validate_operator(
            operator_receipt, expected, now=now,
            health_now=health if gate else None)
        operator_text = json.dumps(operator_receipt, sort_keys=True) \
            if isinstance(operator_receipt, dict) else ""
        _brain_stage = next(
            (s for s in (operator_receipt.get("stages") or [])
             if isinstance(s, dict)
             and s.get("stage") == "brain_measure"), {})
        checks = _packet_checks(
            packet_text or "", rehearsal_text or "",
            operator_text, expected, blockers,
            brain_pass=not problems
            and _brain_stage.get("verdict") == "pass"
            and _brain_stage.get("brain_legs")
            == ["gemini", "groq"]
            and _brain_stage.get("brain_scope") == "guest")
        checks.insert(0, {
            "check": "operator_receipt_valid",
            "pass": not problems,
            "detail": "schema/hash/stages/blockers/freshness ok"
            if not problems else ",".join(problems)})
    if gate:
        try:
            after = _call(opener, base + "/api/health")
            stable = _gate_ok(after, expected)
        except Exception:
            stable = False
        checks.append({"check": "health_recheck_stable",
                       "pass": bool(stable),
                       "detail": "stamp re-fetched after checks"
                       if stable else "stamp moved during checks"})
    all_checks = bool(checks) and all(c["pass"] for c in checks)
    operator_verdict = operator_receipt.get("verdict") \
        if checks and isinstance(operator_receipt, dict) else None
    operator_base = operator_receipt.get("base") \
        if isinstance(operator_receipt, dict) else None
    host_bound = (base == LIVE_URL
                  and operator_base == LIVE_URL)
    if unreachable:
        verdict = "unreachable"
    elif redirect:
        verdict = "fail"
    elif not gate and not offline:
        verdict = "blocked_build_stamp"
    elif operator_verdict == "blocked_build_stamp" and not problems:
        verdict = "blocked_build_stamp"
    elif operator_verdict in ("blocked_brain_not_live",
                              "blocked_fallback_not_proven") \
            and not problems:
        verdict = operator_verdict
    elif operator_verdict in ("fail", "unreachable") \
            and not problems:
        verdict = operator_verdict
    elif not all_checks:
        verdict = "fail"
    elif offline:
        verdict = "blocked_health_unverified"
    elif not demo_ready or blockers:
        verdict = "blocked_demo_ready"
    elif not host_bound:
        verdict = "blocked_host"
    else:
        verdict = "rehearsal_pass"
    local = _is_local(parts.hostname) if base else False
    pinned = base == LIVE_URL
    receipt = {
        "schema": "devon-submission-rehearsal/1",
        "at": datetime.datetime.now(datetime.timezone.utc)
              .strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base": base if not offline else None,
        "expected_build": expected,
        "health": {k: (health.get(k) if isinstance(
                        health.get(k), (bool, type(None)))
                        or health.get(k) == ["gemini", "groq"]
                        or (isinstance(health.get(k), str)
                            and re.fullmatch(
                                r"[A-Za-z0-9._/-]{0,80}",
                                health.get(k)))
                        else "invalid")
                    for k in ("ok", "mock", "build_sha",
                              "build_exact", "day", "operator",
                              "submission", "entry", "connector",
                              "model_key", "brain", "brain_live",
                              "connector_fresh",
                              "connector_fresh_at",
                              "automation_configured",
                              "brain_fallback", "brain_chain",
                              "brain_operator",
                              "evidence_bundle", "doors")},
        "checks": checks,
        "checks_run": len(checks),
        "operator_verdict": operator_verdict,
        "demo_blockers": blockers if checks else None,
        "demo_ready": verdict == "rehearsal_pass",
        "verdict": verdict,
        "rehearsal_ready": verdict == "rehearsal_pass",
        "submit_allowed": False, "post_allowed": False,
        "live": False,
        "host_class": ("offline" if offline
                       else _base_class(base)),
        "local_proven": False,
        "live_proven": verdict == "rehearsal_pass",
        "wall_ms": round((time.monotonic() - wall0) * 1000),
        "run_nonce": secrets.token_hex(8),
        "honest": ("DRY-RUN ONLY: never posts or submits; "
                   "submit_allowed/post_allowed/live always false; "
                   "receipt is a SELF-REPORTED LOG (unkeyed hash, "
                   "anyone can mint one — never proof alone); "
                   "expected_build operator-attested (source from "
                   "GitHub main at run time); blocked stamp = zero "
                   "checks; offline can never pass; pass with "
                   "blockers is blocked_demo_ready, not ready; "
                   "human posts tagging @flydotio first, saves "
                   "post URL, then submits before " + DEADLINE)}
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt


def main(argv=None):
    root = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="https://" + PINNED_LIVE_HOST)
    ap.add_argument("--expected-build",
                    help="full-40 main head the Sprite must run")
    ap.add_argument("--operator-receipt",
                    help="operator.json from tools/operator.py")
    ap.add_argument("--packet",
                    default=str(root / "docs/SUBMISSION-PACKET.md"))
    ap.add_argument("--rehearsal-doc",
                    default=str(root / "docs/SUBMISSION-REHEARSAL.md"))
    ap.add_argument("--receipt", help="write receipt JSON here")
    ap.add_argument("--offline", action="store_true",
                    help="packet checks only; can never pass")
    ap.add_argument("--checklist", action="store_true",
                    help="print checklist and exit (runs nothing)")
    a = ap.parse_args(argv)
    if a.checklist:
        if a.expected_build and not re.fullmatch(
                r"[0-9a-fA-F]{40}", a.expected_build):
            print("bad_input:expected_build (full-40 required)",
                  file=sys.stderr)
            return 2
        print("\n".join(CHECKLIST))
        return 0
    if not a.expected_build or not a.operator_receipt:
        print("bad_input:expected_build+operator_receipt required",
              file=sys.stderr)
        return 2
    try:
        operator_receipt = json.loads(pathlib.Path(
            a.operator_receipt).read_text(encoding="utf-8"))
        packet = pathlib.Path(a.packet).read_text(encoding="utf-8")
        rehearsal = pathlib.Path(a.rehearsal_doc).read_text(
            encoding="utf-8")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print("bad_input:file " + type(e).__name__, file=sys.stderr)
        return 2
    try:
        receipt = run_rehearsal(a.expected_build, operator_receipt,
                                packet, rehearsal, base=a.base,
                                offline=a.offline)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    text = json.dumps(receipt, indent=2)
    if a.receipt:
        rp = pathlib.Path(a.receipt).resolve()
        inputs = {pathlib.Path(x).resolve() for x in
                  (a.operator_receipt, a.packet, a.rehearsal_doc)}
        def _same_file(a, b):
            try:
                sa, sb = os.stat(a), os.stat(b)
                return (sa.st_dev, sa.st_ino) == (sb.st_dev, sb.st_ino)
            except OSError:
                return False
        if rp in inputs or root.resolve() in rp.parents \
                or any(_same_file(rp, x) for x in inputs):
            print("bad_input:receipt would overwrite input/repo",
                  file=sys.stderr)
            return 2
        try:
            with open(a.receipt, "w", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError as e:
            print("bad_input:receipt " + type(e).__name__,
                  file=sys.stderr)
            return 2
    print(text)
    return {"rehearsal_pass": 0, "fail": 1, "unreachable": 1,
            "blocked_build_stamp": 3,
            "blocked_health_unverified": 3,
            "blocked_host": 3,
            "blocked_brain_not_live": 3,
            "blocked_fallback_not_proven": 3,
            "blocked_demo_ready": 3}[receipt["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
