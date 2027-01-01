#!/usr/bin/env python3
"""One-command operator gate: walk + demo + rehearse + brain.

Gate first, once: health build_sha must equal the expected full-40
head, build_exact, mock=false, day/operator versions, or verdict is
blocked_build_stamp and NO stage runs (exit 3). Unreachable is
distinct (exit 1, zero stages). Only then each stage runs in order
against the same base+expected build; a stage that blocks/fails
does not stop later stages, but the aggregate never passes unless
every stage passes, and demo_ready additionally requires the demo
and rehearsal stages to report demo_ready with no blockers.

Honesty: aggregate receipt is a SELF-REPORTED LOG (unkeyed hash,
accidental-edit detection only; anyone can mint one — never proof
alone). live_proven only for the pinned Sprite host with all
stages passing (brain Groq primary, live only on a validated
Groq receipt, never fallback; none =
blocked_brain_not_live, exit 3, never demo_ready); localhost is
local_proven; any other https host is
unverified_host and proves neither. Expected build is
operator-attested: source it from GitHub main at run time. This
tool never deploys, posts, or submits; redeploy/grants/cron are
operator hand steps (see --checklist / docs/OPERATOR-RUNBOOK.md).
Exit 0 pass, 1 fail/unreachable, 3 blocked-by-build-stamp, 2 bad.
"""
import argparse, datetime, hashlib, importlib.util, json, pathlib
import re, secrets, sys, time
import urllib.request, urllib.error, urllib.parse

PINNED_LIVE_HOST = "devon-canary-camdj.sprites.app"
DAY = "today-board-v47-doors32"
OPERATOR_VERSION = "operator-runbook-v2-brain-stage"
STAGES = ("live_walk", "demo_evidence", "rehearse")
STAGES = ("live_walk", "demo_evidence", "rehearse",
          "brain_measure")

CHECKLIST = [
    "0. Hosting gate first: if the pinned host answers HTTP 402, "
    "only the hosting account admin resolves it — no "
    "code/redeploy fixes 402; operator verdict blocked_billing, "
    "zero stages. Read-only check + exact plan: "
    "python3 tools/unblock.py --plan",
    "1. Fetch GitHub main head (full-40) at run time; never reuse a "
    "stale head from a packet or receipt.",
    "2. Redeploy the Sprite to that exact head (operator hand step; "
    "this tool never deploys).",
    "3. Set env on the Sprite, DEVON_MOCK unset (names only, values never in "
    "chat/receipts): DEVON_BUILD_SHA=<full-40 main head>, "
    "DEVON_OWNER_KEY, DEVON_RECEIPT_KEY, DEVON_CANARY.",
    "4. Brain grant (death/Merlin hand): Groq primary, live "
    "only on a validated Groq receipt, never fallback — Groq "
    "Custom API connector + GitHub, scoped to this Sprite, "
    "spend caps, keys off-Sprite. brain_measure is stage 4 of "
    "this gate: validated Groq receipt required; owner scope "
    "via --owner-key-env NAME.",
    "5. Automation: DEVON_AUTOMATION=1 + strong "
    "DEVON_AUTOMATION_KEY (>=32 mixed) + Sprites cron POSTing "
    "/api/automation/wake with header + fresh nonce "
    "(spec/verify: tools/automation_readiness.py, "
    "docs/AUTOMATION.md).",
    "6. Restart the Sprite; confirm /api/health + /api/preflight (connector_ready/record_live_claim) and build_sha == main "
    "full-40, build_exact true, mock false, day " + DAY + ".",
    "7. Run the one command: python3 tools/operator.py --base "
    "https://" + PINNED_LIVE_HOST + " --expected-build <full-40> "
    "--receipt operator.json  (exit 3 = stamp blocked, zero "
    "stages ran; do not record/post/submit).",
    "8. demo_ready needs every stage pass incl. brain Groq "
    "primary, live only on a validated Groq receipt, never "
    "fallback, + no blockers (automation/connector included). "
    "Brain blocked = exit 3, named not dressed. "
    "Only on aggregate pass with demo_ready true: record the "
    "60s demo in ?demo=1 fresh guest (owner key off camera), "
    "post publicly tagging @flydotio, dry-run "
    "tools/submission_rehearsal.py, then submit before the "
    "deadline and save both URLs. Pass with blockers named is "
    "not demo_ready.",
]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect_refused")


def _load_stage(name):
    path = pathlib.Path(__file__).resolve().parent / (name + ".py")
    spec = importlib.util.spec_from_file_location(
        "devon_stage_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _is_local(host):
    return _load_stage("rehearse")._is_local(host)


def _call(opener, method, url, payload=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "content-type": "application/json",
        "user-agent": "devon-operator-gate"})
    with opener(req, timeout=timeout) as r:
        final = r.geturl() if hasattr(r, "geturl") else url
        def origin(u):
            p = urllib.parse.urlsplit(u)
            return (p.scheme, (p.hostname or "").lower(),
                    p.port or (443 if p.scheme == "https" else 80))
        if origin(url) != origin(final):
            raise ValueError("redirect_cross_origin")
        return json.loads(r.read(1_000_001).decode("utf-8"))


def _stage_summary(name, receipt):
    beats = receipt.get("beats") or []
    return {"stage": name,
            "verdict": receipt.get("verdict"),
            "beats_pass": sum(1 for b in beats if b.get("pass")),
            "beats_total": len(beats),
            "demo_blockers": receipt.get("demo_blockers"),
            "demo_ready": receipt.get("demo_ready"),
            "judge_progress": receipt.get("judge_progress"),
            "receipt_sha256": receipt.get("receipt_sha256")}


GATE_FIELDS = {"build_stamp": "configured", "day": DAY,
               "proof": "proof-drawer-v1",
               "automation": "automation-wake-v1",
               "brain_contract": "brain-seam-contract-v1",
               "onboarding": "onboarding_v1",
               "judge_run": "judge-run-v1", "seed": "seed-honesty-v1",
               "demo_script": "demo-script-v1", "a11y": "mobile-a11y-v1",
               "rehearsal": "rehearsal-recorder-v1",
               "operator": OPERATOR_VERSION,
               "submission": "submission-rehearsal-v2-brain-stage",
               "entry": "entry-readiness-v1",
               "brain_fallback": "brain-fallback-measurement-v1",
               "brain_chain": ["gemini", "groq"],
               "brain_operator": "brain-operator-stage-v1",
               "evidence_bundle": "evidence-bundle-v1",
               "doors": "doors-v32-coding-design-research-money-health-life"}
STAGE_SCHEMAS = {"live_walk": "devon-live-walk/1",
                 "demo_evidence": "devon-demo-evidence/1",
                 "rehearse": "devon-rehearsal/1",
                 "brain_measure": "devon-brain-measure/1"}
BRAIN_VERDICTS = ("pass", "fail", "blocked_build_stamp",
                  "blocked_brain_not_live",
                  "blocked_fallback_not_proven", "unreachable")
_BLOCKER = re.compile(r"[a-z][a-z0-9_]{0,63}")


def _gate_ok(health, expected):
    return (isinstance(health, dict)
            and health.get("ok") is True
            and health.get("mock") is False
            and health.get("build_exact") is True
            and health.get("build_sha") == expected
            and all(health.get(k) == v
                    for k, v in GATE_FIELDS.items()))


def _clean_blockers(value):
    if not isinstance(value, list):
        return None
    out = [b for b in value
           if isinstance(b, str) and _BLOCKER.fullmatch(b)]
    return out if len(out) == len(value) else None


def _validate_stage(name, receipt, base, expected,
                    expected_scope="guest"):
    """Return cleaned summary or None: a lying/inconsistent stage
    receipt (beats, hash, schema, health, demo_ready) never counts."""
    if not isinstance(receipt, dict):
        return None
    if receipt.get("schema") != STAGE_SCHEMAS[name]:
        return None
    if (receipt.get("expected_build") != expected
            or str(receipt.get("base") or "").rstrip("/") != base):
        return None
    body = {k: v for k, v in receipt.items()
            if k != "receipt_sha256"}
    digest = hashlib.sha256(json.dumps(
        body, sort_keys=True).encode()).hexdigest()
    if receipt.get("receipt_sha256") != digest:
        return None
    if name == "brain_measure":
        return _validate_brain(receipt, base, expected, digest,
                               expected_scope=expected_scope)
    beats = receipt.get("beats")
    totals = {"live_walk": 15, "demo_evidence": 10, "rehearse": 10}
    if (not isinstance(beats, list)
            or len(beats) != totals[name]
            or not all(isinstance(b, dict)
                       and isinstance(b.get("pass"), bool)
                       and isinstance(b.get("beat"), str)
                       for b in beats)
            or len({b["beat"] for b in beats}) != len(beats)):
        return None
    verdict = receipt.get("verdict")
    if verdict not in ("pass", "fail", "blocked_build_stamp",
                       "unreachable"):
        return None
    if verdict == "pass" and not all(b["pass"] for b in beats):
        return None
    blockers = _clean_blockers(receipt.get("demo_blockers"))
    if blockers is None:
        return None
    if receipt.get("demo_ready") is not (verdict == "pass"
                                         and not blockers):
        return None
    health = receipt.get("health")
    if (not isinstance(health, dict)
            or health.get("build_sha") != expected
            or health.get("build_exact") is not True
            or health.get("mock") is not False
            or health.get("ok") is not True
            or health.get("day") != DAY):
        return None
    progress = receipt.get("judge_progress")
    if name == "rehearse":
        if verdict == "pass" and progress != "5/5":
            return None
        if progress is not None and not re.fullmatch(
                r"[0-9]/[0-9]", str(progress)):
            return None
    else:
        progress = None
    return {"stage": name, "verdict": verdict,
            "beats_pass": sum(1 for b in beats if b["pass"]),
            "beats_total": len(beats), "demo_blockers": blockers,
            "demo_ready": receipt["demo_ready"],
            "judge_progress": progress, "receipt_sha256": digest,
            "brain_legs": None, "brain_scope": None,
            "brain_leg_max_age_s": None}


def _validate_brain(receipt, base, expected, digest,
                    expected_scope="guest"):
    """Brain stage: validated Groq receipt or blocked, never dressed. Checks
    (not beats) all pass, legs structure rechecked via
    brain_measure._leg_ok, verdict/legs/blockers consistent."""
    verdict = receipt.get("verdict")
    if verdict not in BRAIN_VERDICTS:
        return None
    checks = receipt.get("checks")
    bm = _load_stage("brain_measure")
    if verdict in ("blocked_build_stamp", "unreachable"):
        # Real gate-blocked receipts: zero checks, no legs.
        if checks != [] or receipt.get("legs") not in ({}, None) \
                or receipt.get("legs_present") not in ([], None) \
                or receipt.get("brain_live") not in (False, None):
            return None
        blockers = _clean_blockers(
            receipt.get("demo_blockers") or [])
        if blockers is None or receipt.get("demo_ready") is not False:
            return None
        return {"stage": "brain_measure", "verdict": verdict,
                "beats_pass": 0, "beats_total": 0,
                "demo_blockers": blockers, "demo_ready": False,
                "judge_progress": None,
                "receipt_sha256": digest, "brain_legs": [],
                "brain_scope": receipt.get("scope"),
                "brain_leg_max_age_s": None}
    if (not isinstance(checks, list)
            or [c.get("check") if isinstance(c, dict) else None
                for c in checks] != bm.CHECK_NAMES
            or not all(isinstance(c.get("pass"), bool)
                       for c in checks)):
        return None
    blockers = _clean_blockers(receipt.get("demo_blockers"))
    if blockers is None:
        return None
    legs = receipt.get("legs")
    legs_present = receipt.get("legs_present")
    if (not isinstance(legs, dict)
            or not set(legs) <= {"gemini", "groq"}
            or legs_present != sorted(legs)):
        return None
    if not all(bm._leg_ok(k, v) for k, v in legs.items()):
        return None
    if len({v["seq"] for v in legs.values()}) != len(legs):
        return None
    if set(legs) == {"gemini", "groq"} and \
            legs["gemini"]["seq"] >= legs["groq"]["seq"]:
        return None
    if receipt.get("brain_live") is not bool(legs):
        return None
    scope = receipt.get("scope")
    if verdict == "pass":
        if (set(legs) != {"gemini", "groq"}
                or not all(c["pass"] for c in checks)
                or scope != expected_scope
                or "brain_not_live" in blockers
                or "brain_fallback_not_proven" in blockers):
            return None
    elif verdict == "blocked_brain_not_live":
        if legs or not all(c["pass"] for c in checks):
            return None
        if "brain_not_live" not in blockers:
            blockers = sorted(blockers + ["brain_not_live"])
    elif verdict == "blocked_fallback_not_proven":
        if set(legs) not in ({"gemini"}, {"groq"}) \
                or not all(c["pass"] for c in checks):
            return None
        if "brain_fallback_not_proven" not in blockers:
            blockers = sorted(
                blockers + ["brain_fallback_not_proven"])
    health = receipt.get("health")
    if (not isinstance(health, dict)
            or health.get("build_sha") != expected
            or health.get("build_exact") is not True
            or health.get("mock") is not False
            or health.get("ok") is not True
            or health.get("day") != DAY
            or health.get("brain_chain") != ["gemini", "groq"]
            or health.get("brain_operator")
            != "brain-operator-stage-v1"
            or health.get("evidence_bundle")
            != "evidence-bundle-v1"
            or health.get("doors")
            != "doors-v32-coding-design-research-money-health-life"):
        return None
    if receipt.get("demo_ready") is not (
            verdict == "pass" and not blockers):
        return None
    host = urllib.parse.urlsplit(base).hostname
    want_class = ("local" if _is_local(host) else "pinned_live"
                  if host == PINNED_LIVE_HOST else "unverified_host")
    if receipt.get("host_class") != want_class:
        return None
    if receipt.get("live_proven") is not (
            verdict == "pass" and want_class == "pinned_live"):
        return None
    if receipt.get("local_proven") is not (
            verdict == "pass" and want_class == "local"):
        return None
    if verdict == "pass" and want_class == "unverified_host":
        return None
    return {"stage": "brain_measure", "verdict": verdict,
            "beats_pass": sum(1 for c in checks if c["pass"]),
            "beats_total": len(checks), "demo_blockers": blockers,
            "demo_ready": receipt["demo_ready"],
            "judge_progress": None, "receipt_sha256": digest,
            "brain_legs": legs_present, "brain_scope": scope,
            "brain_leg_max_age_s": max(
                (v["age_s"] for v in legs.values()), default=None)}


def run_operator(base, expected_build, opener=None, stage_fns=None,
                 owner_key=""):
    if not re.fullmatch(r"[0-9a-fA-F]{40}", str(expected_build or "")):
        raise ValueError("bad_input:expected_build (full-40 required)")
    expected = expected_build.lower()
    base = base.rstrip("/")
    parts = urllib.parse.urlsplit(base)
    if parts.scheme != "https" and not _is_local(parts.hostname):
        raise ValueError("bad_input:base (https required)")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("bad_input:base (no credentials/query)")
    if parts.path not in ("", "/"):
        raise ValueError("bad_input:base (root path only)")
    # Default opener never follows redirects: the brain stage
    # carries the owner key and it must never forward.
    opener = opener or urllib.request.build_opener(
        _NoRedirect).open
    wall0 = time.monotonic()
    health, unreachable, billing = {}, False, False
    try:
        health = _call(opener, "GET", base + "/api/health")
        if not isinstance(health, dict):
            health = {"error": "health_not_object"}
    except urllib.error.HTTPError as e:
        # 402 from the hosting edge: named gate, zero
        # stages, never dressed as a build-stamp mismatch.
        billing = e.code == 402
        health = {"error": "billing_blocked" if billing
                  else "http_" + str(e.code)}
    except (urllib.error.URLError, TimeoutError, ConnectionError,
            OSError) as e:
        health, unreachable = {"error": type(e).__name__}, True
    except Exception as e:
        health = {"error": type(e).__name__}
    gate = not unreachable and _gate_ok(health, expected)
    stages = []
    if gate:
        fns = stage_fns or {}
        runners = {
            "live_walk": lambda: _load_stage("live_walk").run_walk(
                base, expected, opener=opener),
            "demo_evidence": lambda: _load_stage(
                "demo_evidence").run_demo(base, expected, opener=opener),
            "rehearse": lambda: _load_stage("rehearse").run_rehearsal(
                base, expected, opener=opener),
            "brain_measure": lambda: _load_stage(
                "brain_measure").measure(
                    base, expected, owner_key=owner_key,
                    opener=opener),
        }
        for name in STAGES:
            try:
                receipt = fns[name]() if name in fns else runners[name]()
                summary = _validate_stage(
                    name, receipt, base, expected,
                    expected_scope="owner" if owner_key
                    else "guest")
                if summary is None:
                    summary = {"stage": name, "verdict": "fail",
                               "beats_pass": 0, "beats_total": 0,
                               "demo_blockers": None,
                               "demo_ready": False,
                               "judge_progress": None,
                               "receipt_sha256": None,
                               "brain_legs": None,
                               "brain_scope": None,
                               "brain_leg_max_age_s": None,
                               "error": "stage_receipt_invalid"}
                stages.append(summary)
            except Exception as e:
                stages.append({"stage": name, "verdict": "fail",
                               "beats_pass": 0, "beats_total": 0,
                               "demo_blockers": None,
                               "demo_ready": False,
                               "judge_progress": None,
                               "receipt_sha256": None,
                               "brain_legs": None,
                               "brain_scope": None,
                               "brain_leg_max_age_s": None,
                               "error": type(e).__name__})
        # Stamp re-fetch: a redeploy mid-run invalidates the pass.
        try:
            after = _call(opener, "GET", base + "/api/health")
            stamp_stable = _gate_ok(after, expected)
        except Exception:
            stamp_stable = False
    else:
        stamp_stable = False
        stages = [{"stage": name, "verdict": "not_run",
                   "beats_pass": 0, "beats_total": 0,
                   "demo_blockers": None, "demo_ready": False,
                   "judge_progress": None, "receipt_sha256": None,
                   "brain_legs": None, "brain_scope": None,
            "brain_leg_max_age_s": None}
                  for name in STAGES]
    all_pass = gate and stamp_stable and all(
        s["verdict"] == "pass" for s in stages)
    blockers = sorted({b for s in stages
                       for b in (s.get("demo_blockers") or [])}
                      | ({"billing_blocked"} if billing else set()))
    demo_ready = bool(all_pass and not blockers and all(
        s["demo_ready"] is True for s in stages))
    brain_verdict = next(
        (s["verdict"] for s in stages
         if s["stage"] == "brain_measure"), None)
    verdict = ("blocked_billing" if billing else
               "unreachable" if unreachable else
               "blocked_build_stamp" if not gate or any(
                   s["verdict"] == "blocked_build_stamp"
                   for s in stages) else
               brain_verdict if brain_verdict in (
                   "blocked_brain_not_live",
                   "blocked_fallback_not_proven",
                   "unreachable") else
               "pass" if all_pass else "fail")
    local = _is_local(parts.hostname)
    pinned = parts.hostname == PINNED_LIVE_HOST
    receipt = {"schema": "devon-operator/1",
               "at": datetime.datetime.now(datetime.timezone.utc)
                     .strftime("%Y-%m-%dT%H:%M:%SZ"),
               "base": base, "expected_build": expected,
               "health": {k: (health.get(k) if isinstance(
                              health.get(k), (bool, type(None)))
                              or health.get(k) == ["gemini", "groq"]
                              or (isinstance(health.get(k), str)
                                  and re.fullmatch(
                                      r"[A-Za-z0-9._/-]{0,80}",
                                      health.get(k)))
                              else "invalid")
                          for k in ("ok", "mock", "build_sha",
                                    "build_exact", "build_stamp",
                                    "connector", "connector_fresh",
                                    "model_key", "day", "proof",
                                    "automation", "brain_contract",
                                    "onboarding", "judge_run",
                                    "seed", "demo_script", "a11y",
                                    "brain", "rehearsal",
                                    "operator", "submission", "entry",
                                    "brain_live",
                                    "connector_fresh_at",
                                    "automation_configured",
                                    "brain_fallback", "brain_chain",
                                    "brain_operator",
                                    "evidence_bundle", "doors")},
               "stages": stages, "verdict": verdict,
               "stamp_stable_after_stages": stamp_stable,
               "demo_blockers": blockers,
               "demo_ready": demo_ready,
               "wall_ms": round((time.monotonic() - wall0) * 1000),
               "run_nonce": secrets.token_hex(8),
               "host_class": ("local" if local else "pinned_live"
                              if pinned else "unverified_host"),
               "local_proven": verdict == "pass" and local,
               "live_proven": verdict == "pass" and pinned and not local,
               "honest": ("SELF-REPORTED LOG: unkeyed hash detects "
                          "accidental edits only, anyone can mint "
                          "a passing receipt — never proof alone; "
                          "expected_build is operator-attested "
                          "(source from GitHub main at run time); "
                          "gate blocked/unreachable = zero stages "
                          "ran; pass with blockers is not "
                          "demo_ready; this tool never deploys, "
                          "posts, or submits; locality "
                          "hostname-based (DNS-rebinding residual)")}
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base",
                    default="https://" + PINNED_LIVE_HOST)
    ap.add_argument("--expected-build",
                    help="full-40 main head the Sprite must be running")
    ap.add_argument("--receipt", help="write receipt JSON here")
    ap.add_argument("--owner-key-env", default="",
                    help="env var NAME holding owner key for the "
                         "brain stage scope (value never printed); "
                         "default fresh guest")
    ap.add_argument("--checklist", action="store_true",
                    help="print the redeploy checklist and exit "
                         "(runs nothing, deploys nothing)")
    a = ap.parse_args(argv)
    if a.checklist:
        if a.expected_build and not re.fullmatch(
                r"[0-9a-fA-F]{40}", a.expected_build):
            print("bad_input:expected_build (full-40 required)",
                  file=sys.stderr)
            return 2
        print("\n".join(CHECKLIST))
        return 0
    if not a.expected_build:
        print("bad_input:expected_build (full-40 required)",
              file=sys.stderr)
        return 2
    import os as _os
    owner_key = _os.environ.get(a.owner_key_env, "") \
        if a.owner_key_env else ""
    if a.owner_key_env and not owner_key:
        print("bad_input:owner-key-env var empty/unset; refusing "
              "silent guest downgrade", file=sys.stderr)
        return 2
    try:
        receipt = run_operator(a.base, a.expected_build,
                               owner_key=owner_key)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    text = json.dumps(receipt, indent=2)
    if a.receipt:
        import pathlib as _pl
        _rp = _pl.Path(a.receipt).resolve()
        _root = _pl.Path(__file__).resolve().parent.parent
        if _root in _rp.parents or _rp == _root:
            print("bad_input:receipt inside repo refused",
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
    return {"pass": 0, "fail": 1, "unreachable": 1,
            "blocked_build_stamp": 3,
            "blocked_brain_not_live": 3,
            "blocked_fallback_not_proven": 3,
            "blocked_billing": 3}[receipt["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
