#!/usr/bin/env python3
"""One-command operator gate: live_walk + demo_evidence + rehearse.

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
stages passing; localhost is local_proven; any other https host is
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
DAY = "today-board-v12-entry"
OPERATOR_VERSION = "operator-runbook-v1"
STAGES = ("live_walk", "demo_evidence", "rehearse")

CHECKLIST = [
    "1. Fetch GitHub main head (full-40) at run time; never reuse a "
    "stale head from a packet or receipt.",
    "2. Redeploy the Sprite to that exact head (operator hand step; "
    "this tool never deploys).",
    "3. Set env on the Sprite, DEVON_MOCK unset (names only, values never in "
    "chat/receipts): DEVON_BUILD_SHA=<full-40 main head>, "
    "DEVON_OWNER_KEY, DEVON_RECEIPT_KEY, DEVON_CANARY.",
    "4. Brain grants (death/Merlin hand): Gemini primary + "
    "Groq fallback Custom API connectors + GitHub, scoped to "
    "this Sprite, spend caps, keys off-Sprite "
    "(docs/BRAIN-FALLBACK.md); then tools/brain_measure.py.",
    "5. Automation: DEVON_AUTOMATION=1 + strong "
    "DEVON_AUTOMATION_KEY (>=32 mixed) + Sprites cron POSTing "
    "/api/automation/wake with header + fresh nonce.",
    "6. Restart the Sprite; confirm /api/health + /api/preflight (connector_ready/record_live_claim) and build_sha == main "
    "full-40, build_exact true, mock false, day " + DAY + ".",
    "7. Run the one command: python3 tools/operator.py --base "
    "https://" + PINNED_LIVE_HOST + " --expected-build <full-40> "
    "--receipt operator.json  (exit 3 = stamp blocked, zero "
    "stages ran; do not record/post/submit).",
    "8. demo_ready is currently unreachable until Merlin brain "
    "is live + guest automation blocker can clear + demo beat "
    "stops requiring brain_not_live — aggregate pass with "
    "blockers named is the ceiling today, named not dressed. "
    "Only on aggregate pass with demo_ready true: record the "
    "60s demo in ?demo=1 fresh guest (owner key off camera), "
    "post publicly tagging @flydotio, dry-run "
    "tools/submission_rehearsal.py, then submit before the "
    "deadline and save both URLs. Pass with blockers named is "
    "not demo_ready.",
]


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
               "submission": "submission-rehearsal-v1",
               "entry": "entry-readiness-v1",
               "brain_fallback": "brain-fallback-measurement-v1",
               "brain_chain": ["gemini", "groq"]}
STAGE_SCHEMAS = {"live_walk": "devon-live-walk/1",
                 "demo_evidence": "devon-demo-evidence/1",
                 "rehearse": "devon-rehearsal/1"}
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


def _validate_stage(name, receipt, base, expected):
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
    beats = receipt.get("beats")
    if (not isinstance(beats, list) or not beats
            or not all(isinstance(b, dict)
                       and isinstance(b.get("pass"), bool)
                       for b in beats)):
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
            "judge_progress": progress, "receipt_sha256": digest}


def run_operator(base, expected_build, opener=None, stage_fns=None):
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
    opener = opener or urllib.request.urlopen
    wall0 = time.monotonic()
    health, unreachable = {}, False
    try:
        health = _call(opener, "GET", base + "/api/health")
        if not isinstance(health, dict):
            health = {"error": "health_not_object"}
    except urllib.error.HTTPError as e:
        health = {"error": "http_" + str(e.code)}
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
        }
        for name in STAGES:
            try:
                receipt = fns[name]() if name in fns else runners[name]()
                summary = _validate_stage(name, receipt, base, expected)
                if summary is None:
                    summary = {"stage": name, "verdict": "fail",
                               "beats_pass": 0, "beats_total": 0,
                               "demo_blockers": None,
                               "demo_ready": False,
                               "judge_progress": None,
                               "receipt_sha256": None,
                               "error": "stage_receipt_invalid"}
                stages.append(summary)
            except Exception as e:
                stages.append({"stage": name, "verdict": "fail",
                               "beats_pass": 0, "beats_total": 0,
                               "demo_blockers": None,
                               "demo_ready": False,
                               "judge_progress": None,
                               "receipt_sha256": None,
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
                   "judge_progress": None, "receipt_sha256": None}
                  for name in STAGES]
    all_pass = gate and stamp_stable and all(
        s["verdict"] == "pass" for s in stages)
    blockers = sorted({b for s in stages
                       for b in (s.get("demo_blockers") or [])})
    demo_ready = bool(all_pass and not blockers and all(
        s["demo_ready"] is True for s in stages))
    verdict = ("unreachable" if unreachable else
               "blocked_build_stamp" if not gate or any(
                   s["verdict"] == "blocked_build_stamp"
                   for s in stages) else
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
                                    "operator", "submission", "entry", "brain",
                                    "brain_live", "connector_fresh",
                                    "connector_fresh_at",
                                    "automation_configured",
                                    "brain_fallback", "brain_chain")},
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
    try:
        receipt = run_operator(a.base, a.expected_build)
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
            "blocked_build_stamp": 3}[receipt["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
