#!/usr/bin/env python3
"""Final evidence bundle compiler + grants hand-step verifier.

Compiles operator + submission-rehearsal + entry-readiness +
brain_measure (guest AND owner scope) receipts into one dated,
hashed bundle. Gate first: live health stamp re-fetched and must
equal expected full-40 at today-board-v47-doors32 with
evidence-bundle-v1, or blocked_build_stamp and ZERO checks
(exit 3). Unreachable distinct (exit 1). --offline checks
receipts only and can never pass (blocked_health_unverified).

bundle_ready only when every receipt is valid (exact keys,
recomputed hash, verdict/blocker consistency via the same
validators the earlier gates use), fresh (<=3600s, future <=300s),
bound to the same full-40 head and the exact pinned live host,
brain Groq primary, live only on a validated Groq receipt,
never fallback, in BOTH guest and owner scope, receipt timestamps inside one 3600s window in
operator <= submission <= entry order, live health honesty
(brain_live, fresh connector, automation configured) rechecked
after checks, and every hand step attested/present. Hand steps
(grants caps, automation cron, entrant/billing/keep-alive, post
URL, submit confirmation) are operator-attested or shape-checked
only, named missing when absent, never claimed done; redeploy
stamp is verified from the live health gate, not attested.
Receipts/bundle are SELF-REPORTED LOGS (unkeyed hash; anyone can
mint one). submit_allowed/post_allowed/live always False: a
human posts tagging @flydotio, then submits. Never
deploys/posts/submits, never handles keys.
Exit 0 bundle_ready, 1 fail/unreachable, 3 blocked, 2 bad input.
"""
import argparse, datetime, hashlib, importlib.util, json, os, pathlib
import re, secrets, sys, time
import urllib.request, urllib.error, urllib.parse

PINNED_LIVE_HOST = "devon-canary-camdj.sprites.app"
LIVE_URL = "https://" + PINNED_LIVE_HOST
DAY = "today-board-v47-doors32"
EVIDENCE_VERSION = "evidence-bundle-v1"
MAX_AGE_S = 3600
ATTESTATIONS = ("grants_caps_confirmed",
                "automation_cron_confirmed",
                "entrant_confirmed", "billing_confirmed",
                "keep_alive_through_jan7")
HAND_STEPS = ("grants_caps", "redeploy_stamp", "automation_cron",
              "entrant_billing_keep_alive", "post_url",
              "submit_confirmation")
CHECKLIST = [
    "1. Death hand: Groq primary, live only on a validated Groq "
    "receipt, never fallback — Groq Custom API connector scoped "
    "to this Sprite, spend/rate caps through Jan 7, keys "
    "off-Sprite. Attest --grants-caps-confirmed; the validated "
    "receipt proves the call, not caps.",
    "2. Redeploy Sprite to GitHub main full-40 fetched at run "
    "time; health build_sha==head, build_exact true, mock false, "
    "day " + DAY + ". Verified from live gate, never attested.",
    "3. Operator hand: DEVON_AUTOMATION=1 + strong "
    "DEVON_AUTOMATION_KEY + Sprites cron wake recorded; attest "
    "--automation-cron-confirmed.",
    "4. Run operator (validated Groq receipt guest), brain_measure "
    "owner scope (--owner-key-env NAME), submission rehearsal, "
    "entry readiness at the same head inside one hour.",
    "5. Death/Anu hand: entrant/billing/keep-alive through "
    "Jan 7 attested; post publicly tagging @flydotio and pass "
    "--post-url <strict platform URL> (shape only, existence "
    "unverified); human submits and passes "
    "--submit-confirmation <id> (attested only, bundle never "
    "claims submitted).",
    "6. Compile: python3 tools/evidence_bundle.py "
    "--expected-build <full-40> --operator-receipt operator.json "
    "--submission-receipt submission-rehearsal.json "
    "--entry-receipt entry-readiness.json "
    "--brain-guest-receipt brain-guest.json "
    "--brain-owner-receipt brain-owner.json "
    "--grants-caps-confirmed --automation-cron-confirmed "
    "--entrant-confirmed --billing-confirmed "
    "--keep-alive-through-jan7 --post-url <url> "
    "--receipt evidence-bundle.json (exit 3 = blocked; missing "
    "hand steps named, never claimed done).",
]
_ENTRY_KEYS = {"schema", "at", "base", "expected_build", "health",
               "checks", "checks_run", "demo_blockers",
               "demo_ready", "entry_ready",
               "attestations_operator_attested",
               "missing_attestations", "deadline",
               "seconds_to_deadline", "offline_checks_only",
               "verdict", "submit_allowed", "post_allowed",
               "live", "host_class", "local_proven",
               "live_proven", "wall_ms", "run_nonce", "honest",
               "receipt_sha256"}
_ENTRY_HEALTH_KEYS = {"ok", "mock", "build_sha", "build_exact",
                      "day", "operator", "submission", "entry",
                      "connector", "model_key", "brain",
                      "brain_live", "connector_fresh",
                      "connector_fresh_at",
                      "automation_configured", "brain_fallback",
                      "brain_chain", "brain_operator",
                      "evidence_bundle", "doors"}
_BRAIN_KEYS = {"schema", "at", "base", "expected_build", "health",
               "scope", "checks", "legs_present", "legs",
               "brain_live", "demo_blockers", "demo_ready",
               "verdict", "host_class", "local_proven",
               "live_proven", "run_nonce", "honest",
               "receipt_sha256"}
# Exact ordered check names tools/entry_readiness.py emits.
_ENTRY_CHECKS = ['operator_receipt_valid', 'submission_receipt_valid', 'no_unfilled_fill', 'packet_head_exact', 'packet_tests_filled', 'canonical_beats', 'deadline_and_hand_steps', 'post_draft_x', 'post_draft_bluesky', 'post_draft_linkedin', 'post_draft_reddit', 'form_title', 'form_description', 'form_code_live', 'form_post_url', 'form_video_url', 'no_secrets', 'tests_count_sane', 'no_overclaim', 'post_url_strict_platform', 'attestations_present', 'live_honesty_fields', 'before_deadline', 'health_recheck_stable']


def _load(name):
    path = pathlib.Path(__file__).resolve().parent / (name + ".py")
    spec = importlib.util.spec_from_file_location(
        "devon_evidence_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_at(value):
    try:
        return datetime.datetime.strptime(
            value, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return None


def _digest(receipt):
    body = {k: v for k, v in receipt.items()
            if k != "receipt_sha256"}
    return hashlib.sha256(json.dumps(
        body, sort_keys=True).encode()).hexdigest()


def _fresh(receipt, now, label, problems):
    at = _parse_at(receipt.get("at"))
    if at is None:
        problems.append(label + "_at")
        return None
    age = (now - at).total_seconds()
    if age < -300 or age > MAX_AGE_S:
        problems.append(label + "_stale")
    return at


def _validate_entry(receipt, expected, now):
    entry = _load("entry_readiness")
    sub = _load("submission_rehearsal")
    if not isinstance(receipt, dict):
        return ["entry_not_object"]
    problems = []
    if set(receipt) != _ENTRY_KEYS:
        problems.append("entry_keys")
    if receipt.get("schema") != "devon-entry-readiness/1":
        problems.append("entry_schema")
    if receipt.get("receipt_sha256") != _digest(receipt):
        problems.append("entry_hash")
    _fresh(receipt, now, "entry", problems)
    if receipt.get("expected_build") != expected:
        problems.append("entry_build")
    if receipt.get("base") != LIVE_URL:
        problems.append("entry_base")
    if receipt.get("host_class") != "pinned_live":
        problems.append("entry_host_class")
    if receipt.get("verdict") != "entry_ready":
        problems.append("entry_verdict")
    if receipt.get("demo_blockers") != []:
        problems.append("entry_blockers")
    for k in ("demo_ready", "entry_ready", "live_proven"):
        if receipt.get(k) is not True:
            problems.append("entry_" + k)
    for k in ("submit_allowed", "post_allowed", "live",
              "local_proven", "offline_checks_only"):
        if receipt.get(k) is not False:
            problems.append("entry_" + k)
    if receipt.get("attestations_operator_attested") != list(
            entry.ATTESTATIONS):
        problems.append("entry_attestations")
    if receipt.get("missing_attestations") != []:
        problems.append("entry_missing_attestations")
    if receipt.get("deadline") != entry.DEADLINE:
        problems.append("entry_deadline")
    secs = receipt.get("seconds_to_deadline")
    at = _parse_at(receipt.get("at"))
    if not isinstance(secs, int) or isinstance(secs, bool) \
            or secs <= 0 or at is None or abs(
                (entry.DEADLINE_UTC - at).total_seconds()
                - secs) > 300:
        problems.append("entry_seconds_to_deadline")
    health = receipt.get("health")
    if not isinstance(health, dict) \
            or set(health) != _ENTRY_HEALTH_KEYS:
        problems.append("entry_health_keys")
    elif not (health.get("ok") is True
              and health.get("mock") is False
              and health.get("build_exact") is True
              and health.get("build_sha") == expected
              and health.get("day") == DAY
              and health.get("operator")
              == "operator-runbook-v2-brain-stage"
              and health.get("submission")
              == "submission-rehearsal-v2-brain-stage"
              and health.get("entry") == "entry-readiness-v1"
              and health.get("brain_fallback")
              == "brain-fallback-measurement-v1"
              and health.get("brain_chain") == ["gemini", "groq"]
              and health.get("brain_operator")
              == "brain-operator-stage-v1"
              and health.get("evidence_bundle")
              == EVIDENCE_VERSION
              and health.get("doors")
              == "doors-v32-coding-design-research-money-health-life"
              and entry._honesty_ok(health, now)):
        problems.append("entry_health")
    checks = receipt.get("checks")
    if not isinstance(checks, list) \
            or len(checks) != len(_ENTRY_CHECKS):
        problems.append("entry_checks")
    else:
        names = []
        for c in checks:
            if not isinstance(c, dict) or set(c) != {
                    "check", "pass", "detail"} \
                    or c.get("pass") is not True \
                    or not isinstance(c.get("check"), str) \
                    or not isinstance(c.get("detail"), str):
                problems.append("entry_check_shape")
                break
            names.append(c["check"])
        if names != _ENTRY_CHECKS:
            problems.append("entry_check_names")
        if receipt.get("checks_run") != len(checks):
            problems.append("entry_checks_run")
    if not isinstance(receipt.get("run_nonce"), str) \
            or not re.fullmatch(r"[0-9a-f]{16}",
                                receipt.get("run_nonce") or ""):
        problems.append("entry_nonce")
    if not isinstance(receipt.get("wall_ms"), int) \
            or isinstance(receipt.get("wall_ms"), bool) \
            or not 0 <= receipt.get("wall_ms", -1) <= 3600000:
        problems.append("entry_wall_ms")
    if "SELF-REPORTED" not in str(receipt.get("honest") or ""):
        problems.append("entry_honest")
    if sub._SECRET_RE.search(json.dumps(receipt, sort_keys=True)):
        problems.append("entry_secret_shaped")
    return problems


def _validate_brain(receipt, expected, now, scope):
    label = "brain_" + scope
    sub = _load("submission_rehearsal")
    if not isinstance(receipt, dict):
        return [label + "_not_object"]
    problems = []
    if set(receipt) != _BRAIN_KEYS:
        problems.append(label + "_keys")
    _fresh(receipt, now, label, problems)
    if receipt.get("base") != LIVE_URL:
        problems.append(label + "_base")
    if receipt.get("expected_build") != expected:
        problems.append(label + "_build")
    if receipt.get("scope") != scope:
        problems.append(label + "_scope")
    if receipt.get("verdict") != "pass":
        problems.append(label + "_verdict")
    if receipt.get("legs_present") != ["gemini", "groq"]:
        problems.append(label + "_legs")
    if receipt.get("demo_blockers") != [] \
            or receipt.get("demo_ready") is not True \
            or receipt.get("brain_live") is not True \
            or receipt.get("live_proven") is not True \
            or receipt.get("local_proven") is not False \
            or receipt.get("host_class") != "pinned_live":
        problems.append(label + "_dressing")
    # Same stage validator the operator gate uses: schema, hash,
    # leg structure/freshness/usage/latency/seq, scope binding,
    # health gate fields, verdict/blocker consistency.
    summary = _load("operator")._validate_stage(
        "brain_measure", receipt, LIVE_URL, expected,
        expected_scope=scope)
    if summary is None or summary.get("verdict") != "pass" \
            or summary.get("brain_legs") != ["gemini", "groq"] \
            or summary.get("brain_scope") != scope:
        problems.append(label + "_stage_validation")
    elif not isinstance(summary.get("brain_leg_max_age_s"), int) \
            or summary["brain_leg_max_age_s"] > MAX_AGE_S:
        problems.append(label + "_legs_stale")
    else:
        # Leg age_s is measured at receipt time; receipt age +
        # leg age is the leg's true age at bundle time. Stacking
        # a fresh receipt over hour-old legs must not pass.
        at = _parse_at(receipt.get("at"))
        if at is not None and max(
                0, (now - at).total_seconds()) \
                + summary["brain_leg_max_age_s"] > MAX_AGE_S:
            problems.append(label + "_legs_stale_stacked")
    bhealth = receipt.get("health")
    if not isinstance(bhealth, dict) or set(bhealth) != {
            "ok", "mock", "build_sha", "build_exact",
            "build_stamp", "day", "brain_contract",
            "brain_fallback", "brain_chain", "brain_operator",
            "evidence_bundle", "doors", "model_key", "connector"} \
            or bhealth.get("build_stamp") != "configured" \
            or bhealth.get("brain_contract") \
            != "brain-seam-contract-v1" \
            or bhealth.get("brain_fallback") \
            != "brain-fallback-measurement-v1" \
            or bhealth.get("doors") != "doors-v32-coding-design-research-money-health-life" \
            or bhealth.get("model_key") is not True \
            or not isinstance(bhealth.get("connector"), str) \
            or not re.fullmatch(r"[A-Za-z0-9._/-]{0,80}",
                                bhealth.get("connector") or ""):
        problems.append(label + "_health_shape")
    if not isinstance(receipt.get("run_nonce"), str) \
            or not re.fullmatch(r"[0-9a-f]{16}",
                                receipt.get("run_nonce") or ""):
        problems.append(label + "_nonce")
    if "self-reported" not in str(
            receipt.get("honest") or "").lower():
        problems.append(label + "_honest")
    if sub._SECRET_RE.search(json.dumps(receipt, sort_keys=True)):
        problems.append(label + "_secret_shaped")
    return problems


def run_bundle(expected_build, receipts, attestations=(),
               post_url="", submit_confirmation="",
               base=LIVE_URL, opener=None, offline=False,
               now=None):
    if not re.fullmatch(r"[0-9a-fA-F]{40}",
                        str(expected_build or "")):
        raise ValueError("bad_input:expected_build (full-40 required)")
    expected = expected_build.lower()
    base = (base or "").rstrip("/")
    parts = urllib.parse.urlsplit(base)
    sub = _load("submission_rehearsal")
    entry = _load("entry_readiness")
    if not offline:
        if parts.scheme != "https" and not sub._is_local(
                parts.hostname):
            raise ValueError("bad_input:base (https required)")
        if (parts.username or parts.password or parts.query
                or parts.fragment or parts.path not in ("", "/")):
            raise ValueError("bad_input:base (root, no credentials)")
    now = now or datetime.datetime.now(datetime.timezone.utc)
    wall0 = time.monotonic()
    health, unreachable, redirect = {}, False, False
    if not offline:
        opener = opener or urllib.request.urlopen
        try:
            health = sub._call(opener, base + "/api/health")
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
        and sub._gate_ok(health, expected)
    attested = [a for a in ATTESTATIONS if a in set(attestations)]
    checks, blockers = [], []
    hand = {}
    if gate or offline:
        op = receipts.get("operator")
        problems, blockers, _ready = sub._validate_operator(
            op, expected, now=now,
            health_now=health if gate else None)
        if isinstance(op, dict):
            if op.get("base") != LIVE_URL:
                problems = problems + ["operator_base_not_pinned"]
            if op.get("verdict") != "pass" \
                    or op.get("demo_ready") is not True \
                    or op.get("demo_blockers") != []:
                problems = problems + ["operator_not_demo_ready"]
        checks.append({
            "check": "operator_receipt_valid",
            "pass": not problems,
            "detail": "pass/demo_ready/groq-primary validated-receipt guest/fresh ok, never fallback"
            if not problems else ",".join(problems)})
        sproblems = entry._validate_submission(
            receipts.get("submission"), expected, now)
        checks.append({
            "check": "submission_receipt_valid",
            "pass": not sproblems,
            "detail": "rehearsal_pass/fresh/hash/host ok"
            if not sproblems else ",".join(sproblems)})
        eproblems = _validate_entry(
            receipts.get("entry"), expected, now)
        checks.append({
            "check": "entry_receipt_valid",
            "pass": not eproblems,
            "detail": "entry_ready/fresh/hash/host/attestations ok"
            if not eproblems else ",".join(eproblems)})
        for scope in ("guest", "owner"):
            bproblems = _validate_brain(
                receipts.get("brain_" + scope), expected, now,
                scope)
            checks.append({
                "check": "brain_" + scope + "_both_legs",
                "pass": not bproblems,
                "detail": "gemini+groq legs, " + scope
                + " scope, fresh ok"
                if not bproblems else ",".join(bproblems)})
        ats = {}
        for name in ("operator", "submission", "entry",
                     "brain_guest", "brain_owner"):
            r = receipts.get(name)
            ats[name] = _parse_at(r.get("at")) \
                if isinstance(r, dict) else None
        window_ok = all(ats.values()) and (
            max(ats.values()) - min(ats.values())
        ).total_seconds() <= MAX_AGE_S and \
            ats["operator"] <= ats["submission"] <= ats["entry"]
        checks.append({
            "check": "receipts_same_window_ordered",
            "pass": bool(window_ok),
            "detail": "all receipts inside 3600s, "
                      "operator<=submission<=entry"
            if window_ok else
            "receipt timestamps mixed/stale/unordered"})
        hashes = [receipts[n].get("receipt_sha256")
                  for n in ats if isinstance(receipts.get(n),
                                              dict)]
        nonces = [receipts[n].get("run_nonce")
                  for n in ats if isinstance(receipts.get(n),
                                              dict)]
        distinct = len(hashes) == 5 \
            and len(set(hashes)) == 5 and all(
                isinstance(h, str)
                and re.fullmatch(r"[0-9a-f]{64}", h)
                for h in hashes) \
            and len(nonces) == 5 \
            and len(set(nonces)) == 5 and all(
                isinstance(n, str)
                and re.fullmatch(r"[0-9a-f]{16}", n)
                for n in nonces)
        checks.append({
            "check": "receipt_hashes_distinct",
            "pass": bool(distinct),
            "detail": "five distinct receipt hashes and nonces"
            if distinct else "duplicate/malformed receipt hash/nonce"})
        hand = {
            "grants_caps": (
                "operator_attested"
                if "grants_caps_confirmed" in attested
                else "missing"),
            "redeploy_stamp": (
                "verified_live_health_gate"
                if gate and base == LIVE_URL else "missing"),
            "automation_cron": (
                "operator_attested"
                if "automation_cron_confirmed" in attested
                and gate and base == LIVE_URL
                and health.get("automation_configured") is True
                else "missing"),
            "entrant_billing_keep_alive": (
                "operator_attested"
                if all(a in attested for a in (
                    "entrant_confirmed", "billing_confirmed",
                    "keep_alive_through_jan7"))
                else "missing"),
            "post_url": (
                "shape_checked_existence_unverified"
                if post_url and sub._https_ok(
                    post_url, platform=True)
                else "missing"),
            "submit_confirmation": (
                "operator_attested_unverified"
                if submit_confirmation and re.fullmatch(
                    r"[A-Za-z0-9][A-Za-z0-9._/-]{2,127}",
                    submit_confirmation)
                and not sub._SECRET_RE.search(
                    submit_confirmation)
                else "missing"),
        }
        checks.append({
            "check": "hand_steps_attested",
            "pass": all(v != "missing" for v in hand.values()),
            "detail": "all hand steps attested/present "
                      "(attestation, not proof)"
            if all(v != "missing" for v in hand.values())
            else "missing:" + ",".join(
                k for k, v in hand.items() if v == "missing")})
        checks.append({
            "check": "before_deadline",
            "pass": now < entry.DEADLINE_UTC,
            "detail": "deadline " + entry.DEADLINE
            if now < entry.DEADLINE_UTC
            else "deadline crossed; bundle cannot be ready"})
        checks.append({
            "check": "live_honesty_fields",
            "pass": offline or entry._honesty_ok(health, now),
            "detail": "brain_live+fresh connector+automation"
            if offline or entry._honesty_ok(health, now)
            else "brain/connector/automation not proven live"})
    if gate:
        try:
            after = sub._call(opener, base + "/api/health")
            stable = sub._gate_ok(after, expected) \
                and entry._honesty_ok(after, now) \
                and after.get("brain_live") \
                == health.get("brain_live") \
                and after.get("connector_fresh") \
                == health.get("connector_fresh") \
                and after.get("automation_configured") \
                == health.get("automation_configured") \
                and after.get("model_key") \
                == health.get("model_key")
        except Exception:
            stable = False
        checks.append({"check": "health_recheck_stable",
                       "pass": bool(stable),
                       "detail": "stamp re-fetched after checks"
                       if stable else "stamp moved during checks"})
    # Deadline re-evaluated after the health recheck: crossing
    # it during compilation flips the check, never ready after.
    if checks and now + datetime.timedelta(
            seconds=time.monotonic() - wall0) \
            >= entry.DEADLINE_UTC:
        for c in checks:
            if c["check"] == "before_deadline":
                c["pass"] = False
                c["detail"] = "deadline crossed during compile"
    all_checks = bool(checks) and all(c["pass"] for c in checks)
    missing_hand = [k for k in HAND_STEPS
                    if hand.get(k) == "missing"] if checks else None
    host_bound = base == LIVE_URL and all(
        isinstance(receipts.get(n), dict)
        and receipts[n].get("base") == LIVE_URL
        for n in ("operator", "submission", "entry",
                  "brain_guest", "brain_owner"))
    if unreachable:
        verdict = "unreachable"
    elif redirect:
        verdict = "fail"
    elif not gate and not offline:
        verdict = "blocked_build_stamp"
    elif checks and not all(
            c["pass"] for c in checks
            if c["check"] not in ("hand_steps_attested",
                                  "before_deadline")):
        verdict = "fail"
    elif checks and any(
            c["check"] == "before_deadline" and not c["pass"]
            for c in checks):
        verdict = "blocked_deadline"
    elif offline:
        verdict = "blocked_health_unverified"
    elif checks and missing_hand:
        verdict = "blocked_hand_steps"
    elif not all_checks:
        verdict = "fail"
    elif blockers:
        verdict = "blocked_demo_ready"
    elif not host_bound:
        verdict = "blocked_host"
    else:
        verdict = "bundle_ready"
    bundle = {
        "schema": "devon-evidence-bundle/1",
        "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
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
        "checks": checks, "checks_run": len(checks),
        "demo_blockers": blockers if checks else None,
        "hand_steps": hand if checks else None,
        "missing_hand_steps": missing_hand,
        "attestations_operator_attested": attested if checks
        else [],
        "post_url": post_url if checks and hand.get(
            "post_url") != "missing" else None,
        "submit_confirmation_attested": bool(
            checks and hand.get("submit_confirmation")
            != "missing"),
        "receipts": ({n: receipts.get(n) for n in (
            "operator", "submission", "entry", "brain_guest",
            "brain_owner")} if checks else None),
        "receipt_sha256s": ({n: (receipts[n].get(
            "receipt_sha256") if isinstance(receipts.get(n),
                                             dict) else None)
            for n in ("operator", "submission", "entry",
                      "brain_guest", "brain_owner")}
            if checks else None),
        "offline_checks_only": bool(offline),
        "verdict": verdict,
        "bundle_ready": verdict == "bundle_ready",
        "demo_ready": verdict == "bundle_ready",
        "submit_allowed": False, "post_allowed": False,
        "live": False,
        "host_class": ("offline" if offline
                       else sub._base_class(base)),
        "local_proven": False,
        "live_proven": verdict == "bundle_ready",
        "wall_ms": round((time.monotonic() - wall0) * 1000),
        "run_nonce": secrets.token_hex(8),
        "honest": ("PREP ONLY: never deploys/posts/submits; "
                   "submit_allowed/post_allowed/live always "
                   "false; bundle SELF-REPORTED LOG (unkeyed "
                   "hash, anyone can mint one); hand steps "
                   "operator-attested or shape-checked, missing "
                   "named never claimed done; post existence "
                   "and submit confirmation unverified; "
                   "redeploy stamp verified from live health "
                   "gate only; blocked stamp = zero checks; "
                   "offline can never pass")}
    bundle["receipt_sha256"] = hashlib.sha256(json.dumps(
        bundle, sort_keys=True).encode()).hexdigest()
    return bundle


def main(argv=None):
    root = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default=LIVE_URL)
    ap.add_argument("--expected-build")
    ap.add_argument("--operator-receipt")
    ap.add_argument("--submission-receipt")
    ap.add_argument("--entry-receipt")
    ap.add_argument("--brain-guest-receipt")
    ap.add_argument("--brain-owner-receipt")
    ap.add_argument("--post-url", default="")
    ap.add_argument("--submit-confirmation", default="")
    ap.add_argument("--receipt")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--checklist", action="store_true")
    for a in ATTESTATIONS:
        ap.add_argument("--" + a.replace("_", "-"),
                        action="store_true")
    args = ap.parse_args(argv)
    if args.checklist:
        if args.expected_build and not re.fullmatch(
                r"[0-9a-fA-F]{40}", args.expected_build):
            print("bad_input:expected_build (full-40 required)",
                  file=sys.stderr)
            return 2
        print("\n".join(CHECKLIST))
        return 0
    files = {"operator": args.operator_receipt,
             "submission": args.submission_receipt,
             "entry": args.entry_receipt,
             "brain_guest": args.brain_guest_receipt,
             "brain_owner": args.brain_owner_receipt}
    if not args.expected_build or not all(files.values()):
        print("bad_input:expected_build+all five receipts "
              "required", file=sys.stderr)
        return 2
    try:
        receipts = {n: json.loads(pathlib.Path(p).read_text(
            encoding="utf-8")) for n, p in files.items()}
    except (OSError, UnicodeDecodeError,
            json.JSONDecodeError) as e:
        print("bad_input:file " + type(e).__name__,
              file=sys.stderr)
        return 2
    attestations = [a for a in ATTESTATIONS if getattr(args, a)]
    try:
        bundle = run_bundle(
            args.expected_build, receipts,
            attestations=attestations, post_url=args.post_url,
            submit_confirmation=args.submit_confirmation,
            base=args.base, offline=args.offline)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    text = json.dumps(bundle, indent=2)
    if args.receipt:
        rp = pathlib.Path(args.receipt).resolve()
        inputs = {pathlib.Path(p).resolve()
                  for p in files.values()}

        def _same_file(a, b):
            try:
                sa, sb = os.stat(a), os.stat(b)
                return (sa.st_dev, sa.st_ino) == (sb.st_dev,
                                                  sb.st_ino)
            except OSError:
                return False
        if rp in inputs or root.resolve() in rp.parents \
                or any(_same_file(rp, x) for x in inputs):
            print("bad_input:receipt would overwrite input/repo",
                  file=sys.stderr)
            return 2
        try:
            pathlib.Path(args.receipt).write_text(
                text + "\n", encoding="utf-8")
        except OSError as e:
            print("bad_input:receipt " + type(e).__name__,
                  file=sys.stderr)
            return 2
    print(text)
    return {"bundle_ready": 0, "fail": 1, "unreachable": 1,
            "blocked_build_stamp": 3,
            "blocked_health_unverified": 3,
            "blocked_host": 3, "blocked_demo_ready": 3,
            "blocked_hand_steps": 3,
            "blocked_deadline": 3}[bundle["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
