#!/usr/bin/env python3
"""Entry readiness: final Hack-mas composition gate, prep only.

Composes the operator receipt + submission-rehearsal receipt +
packet/post/form docs + explicit operator attestations (entrant,
billing, keep-alive) + deadline. Gate first: live health stamp
re-fetched and must equal expected full-40 at today-board-v37-doors22
with entry-readiness-v1, or blocked_build_stamp and ZERO checks
(exit 3). Unreachable distinct (exit 1). --offline checks packet
only and can never pass (blocked_health_unverified, exit 3).

entry_ready only on exact pinned host binding for base + both
receipts, operator demo_ready true no blockers, submission
rehearsal_pass valid/fresh/hash-recomputed, packet checks pass,
post URL strict platform, all attestations present, and before
the deadline. Attestations are operator-attested, never proof.
Receipt is a SELF-REPORTED LOG (unkeyed hash; anyone can mint
one). submit_allowed/post_allowed/live always False: a human
posts tagging @flydotio, then submits. Never deploys/posts/submits.
Exit 0 entry_ready, 1 fail/unreachable, 3 blocked, 2 bad input.
"""
import argparse, datetime, hashlib, importlib.util, json, os, pathlib
import re, secrets, sys, time
import urllib.request, urllib.error, urllib.parse

PINNED_LIVE_HOST = "devon-canary-camdj.sprites.app"
LIVE_URL = "https://" + PINNED_LIVE_HOST
DAY = "today-board-v37-doors22"
ENTRY_VERSION = "entry-readiness-v1"
DEADLINE = "11:59 PM Pacific, Friday 2027-01-01"
DEADLINE_UTC = datetime.datetime(2027, 1, 2, 7, 59,
                                 tzinfo=datetime.timezone.utc)
MAX_AGE_S = 3600
ATTESTATIONS = ("entrant_confirmed", "billing_confirmed",
                "keep_alive_through_jan7")
CHECKLIST = [
    "1. Fetch GitHub main head (full-40) at run time; redeploy + "
    "operator aggregate pass demo_ready true; submission rehearsal "
    "rehearsal_pass. Blocked stamp/blockers = stop.",
    "2. Fill packet + rehearsal doc at exact head (head, tests, "
    "post URL after posting tagging @flydotio, video or none).",
    "3. Death/Anu hand: confirm entrant identity/eligibility, "
    "billing through Jan 7, keep Sprite+connector alive Jan 7. "
    "Attest explicitly; attestation is not proof.",
    "4. Dry-run: python3 tools/entry_readiness.py --expected-build "
    "<full-40> --operator-receipt operator.json "
    "--submission-receipt submission-rehearsal.json "
    "--entrant-confirmed --billing-confirmed "
    "--keep-alive-through-jan7 --receipt entry-readiness.json "
    "(exit 3 = blocked; do not post/submit).",
    "5. Only entry_ready: human submits at https://fly.io/hackmas/ "
    "before " + DEADLINE + " (target Dec 31), saves confirmation, "
    "watches entrant email Jan 4-7. This tool never submits.",
]
_SUB_KEYS = {"schema", "at", "base", "expected_build", "health",
             "checks", "checks_run", "operator_verdict",
             "demo_blockers", "demo_ready", "verdict",
             "rehearsal_ready", "submit_allowed", "post_allowed",
             "live", "host_class", "local_proven", "live_proven",
             "wall_ms", "run_nonce", "honest", "receipt_sha256"}
_HEALTH_KEYS = {"ok", "mock", "build_sha", "build_exact", "day",
                "operator", "submission", "entry", "connector",
                "model_key", "brain", "brain_live",
                "connector_fresh", "connector_fresh_at",
                "automation_configured", "brain_fallback",
                "brain_chain", "brain_operator",
                "evidence_bundle", "doors"}
_CONNECTOR_OK = {"gateway-cached", "gateway-env-configured"}
# Exact ordered check names tools/submission_rehearsal.py emits;
# invented/dressed check lists are a minted shape, refused.
_SUBMISSION_CHECKS = ['operator_receipt_valid', 'no_unfilled_fill', 'packet_head_exact', 'packet_tests_filled', 'canonical_beats', 'deadline_and_hand_steps', 'post_draft_x', 'post_draft_bluesky', 'post_draft_linkedin', 'post_draft_reddit', 'form_title', 'form_description', 'form_code_live', 'form_post_url', 'form_video_url', 'no_secrets', 'tests_count_sane', 'no_overclaim', 'health_recheck_stable']


def _fresh_at_ok(value, now):
    for fmt in ("%Y-%m-%d %H:%M UTC", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            at = datetime.datetime.strptime(value, fmt).replace(
                tzinfo=datetime.timezone.utc)
            return 0 <= (now - at).total_seconds() <= 3600
        except (TypeError, ValueError):
            continue
    return False


def _honesty_ok(health, now):
    return (isinstance(health, dict)
            and health.get("brain_live") is True
            and health.get("model_key") is True
            and "fallback" not in str(health.get("brain") or "")
            and health.get("connector") in _CONNECTOR_OK
            and health.get("connector_fresh") is True
            and _fresh_at_ok(health.get("connector_fresh_at"), now)
            and health.get("automation_configured") is True)


def _load(name):
    path = pathlib.Path(__file__).resolve().parent / (name + ".py")
    spec = importlib.util.spec_from_file_location(
        "devon_entry_" + name, path)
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


def _validate_submission(receipt, expected, now):
    """Return problems list; lying/stale/mint-dressed refuses."""
    sub = _load("submission_rehearsal")
    if not isinstance(receipt, dict):
        return ["submission_not_object"]
    problems = []
    if set(receipt) != _SUB_KEYS:
        problems.append("submission_keys")
    if receipt.get("schema") != "devon-submission-rehearsal/1":
        problems.append("submission_schema")
    body = {k: v for k, v in receipt.items()
            if k != "receipt_sha256"}
    digest = hashlib.sha256(json.dumps(
        body, sort_keys=True).encode()).hexdigest()
    if receipt.get("receipt_sha256") != digest:
        problems.append("submission_hash")
    at = _parse_at(receipt.get("at"))
    if at is None:
        problems.append("submission_at")
    else:
        age = (now - at).total_seconds()
        if age < -300 or age > MAX_AGE_S:
            problems.append("submission_stale")
    if receipt.get("expected_build") != expected:
        problems.append("submission_build")
    if receipt.get("base") != LIVE_URL:
        problems.append("submission_base")
    if receipt.get("host_class") != "pinned_live":
        problems.append("submission_host_class")
    if receipt.get("verdict") != "rehearsal_pass":
        problems.append("submission_verdict")
    if receipt.get("operator_verdict") != "pass":
        problems.append("submission_operator_verdict")
    if receipt.get("demo_blockers") != []:
        problems.append("submission_blockers")
    for k in ("demo_ready", "rehearsal_ready", "live_proven"):
        if receipt.get(k) is not True:
            problems.append("submission_" + k)
    for k in ("submit_allowed", "post_allowed", "live",
              "local_proven"):
        if receipt.get(k) is not False:
            problems.append("submission_" + k)
    health = receipt.get("health")
    if not isinstance(health, dict) or set(health) != _HEALTH_KEYS:
        problems.append("submission_health_keys")
    elif not (health.get("ok") is True
              and health.get("mock") is False
              and health.get("build_exact") is True
              and health.get("build_sha") == expected
              and health.get("day") == DAY
              and health.get("operator") == "operator-runbook-v2-brain-stage"
              and health.get("submission")
              == "submission-rehearsal-v2-brain-stage"
              and health.get("entry") == ENTRY_VERSION
              and health.get("brain_fallback")
              == "brain-fallback-measurement-v1"
              and health.get("brain_chain") == ["gemini", "groq"]
              and health.get("brain_operator")
              == "brain-operator-stage-v1"
              and health.get("evidence_bundle")
              == "evidence-bundle-v1"
              and health.get("doors")
              == "doors-v22-coding-design-research-money-health-life"
              and _honesty_ok(health, now)):
        problems.append("submission_health")
    checks = receipt.get("checks")
    if not isinstance(checks, list) \
            or len(checks) != len(_SUBMISSION_CHECKS):
        problems.append("submission_checks")
    else:
        names = []
        for c in checks:
            if not isinstance(c, dict) or set(c) != {
                    "check", "pass", "detail"} \
                    or c.get("pass") is not True \
                    or not isinstance(c.get("check"), str) \
                    or not isinstance(c.get("detail"), str):
                problems.append("submission_check_shape")
                break
            names.append(c["check"])
        if names != _SUBMISSION_CHECKS:
            problems.append("submission_check_names")
        if receipt.get("checks_run") != len(checks):
            problems.append("submission_checks_run")
    if not isinstance(receipt.get("run_nonce"), str) \
            or not re.fullmatch(r"[0-9a-f]{16}",
                                receipt.get("run_nonce") or ""):
        problems.append("submission_nonce")
    if sub._SECRET_RE.search(json.dumps(receipt, sort_keys=True)):
        problems.append("submission_secret_shaped")
    if not isinstance(receipt.get("wall_ms"), int) \
            or isinstance(receipt.get("wall_ms"), bool) \
            or receipt.get("wall_ms", -1) < 0:
        problems.append("submission_wall_ms")
    if "SELF-REPORTED" not in str(receipt.get("honest") or ""):
        problems.append("submission_honest")
    return problems


def run_entry(expected_build, operator_receipt, submission_receipt,
              packet_text, rehearsal_text, attestations=(),
              base=LIVE_URL, opener=None, offline=False, now=None):
    if not re.fullmatch(r"[0-9a-fA-F]{40}",
                        str(expected_build or "")):
        raise ValueError("bad_input:expected_build (full-40 required)")
    expected = expected_build.lower()
    base = (base or "").rstrip("/")
    parts = urllib.parse.urlsplit(base)
    sub = _load("submission_rehearsal")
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
    checks, blockers, demo_ready = [], [], False
    attested = [a for a in ATTESTATIONS if a in set(attestations)]
    missing_att = [a for a in ATTESTATIONS if a not in attested]
    if gate or offline:
        problems, blockers, demo_ready = sub._validate_operator(
            operator_receipt, expected, now=now,
            health_now=health if gate else None)
        checks.append({
            "check": "operator_receipt_valid",
            "pass": not problems,
            "detail": "schema/hash/stages/blockers/freshness ok"
            if not problems else ",".join(problems)})
        sproblems = _validate_submission(
            submission_receipt, expected, now)
        checks.append({
            "check": "submission_receipt_valid",
            "pass": not sproblems,
            "detail": "rehearsal_pass/fresh/hash/host ok"
            if not sproblems else ",".join(sproblems)})
        op_text = json.dumps(operator_receipt, sort_keys=True) \
            if isinstance(operator_receipt, dict) else ""
        checks += sub._packet_checks(
            packet_text or "", rehearsal_text or "", op_text,
            expected, blockers)
        post = sub._section(rehearsal_text or "", "form", "post_url")
        checks.append({
            "check": "post_url_strict_platform",
            "pass": bool(post) and sub._https_ok(post, platform=True),
            "detail": "post before submit, strict platform URL"
            if post and sub._https_ok(post, platform=True)
            else "post_url missing/not strict platform"})
        checks.append({
            "check": "attestations_present",
            "pass": not missing_att,
            "detail": "operator-attested entrant/billing/keep-alive"
            if not missing_att else "missing:" + ",".join(missing_att)})
        checks.append({
            "check": "live_honesty_fields",
            "pass": offline or _honesty_ok(health, now),
            "detail": "brain_live+fresh connector+automation"
            if offline or _honesty_ok(health, now)
            else "brain/connector/automation not proven live"})
        checks.append({
            "check": "before_deadline",
            "pass": now < DEADLINE_UTC,
            "detail": "deadline " + DEADLINE})
    if gate:
        try:
            after = sub._call(opener, base + "/api/health")
            stable = sub._gate_ok(after, expected) \
                and _honesty_ok(after, now) \
                and after.get("brain_live") == health.get("brain_live") \
                and after.get("connector_fresh") \
                == health.get("connector_fresh") \
                and after.get("automation_configured") \
                == health.get("automation_configured") \
                and after.get("model_key") == health.get("model_key")
        except Exception:
            stable = False
        checks.append({"check": "health_recheck_stable",
                       "pass": bool(stable),
                       "detail": "stamp re-fetched after checks"
                       if stable else "stamp moved during checks"})
    effective_now = now + datetime.timedelta(
        seconds=time.monotonic() - wall0)
    if checks and effective_now >= DEADLINE_UTC:
        for c in checks:
            if c["check"] == "before_deadline":
                c["pass"] = False
                c["detail"] = "deadline crossed during run"
    all_checks = bool(checks) and all(c["pass"] for c in checks)
    host_bound = (base == LIVE_URL
                  and isinstance(operator_receipt, dict)
                  and operator_receipt.get("base") == LIVE_URL
                  and isinstance(submission_receipt, dict)
                  and submission_receipt.get("base") == LIVE_URL)
    if unreachable:
        verdict = "unreachable"
    elif redirect:
        verdict = "fail"
    elif not gate and not offline:
        verdict = "blocked_build_stamp"
    elif effective_now >= DEADLINE_UTC and checks:
        verdict = "blocked_deadline"
    elif missing_att and checks and all(
            c["pass"] for c in checks
            if c["check"] != "attestations_present"):
        verdict = "blocked_attestation"
    elif not all_checks:
        verdict = "fail"
    elif offline:
        verdict = "blocked_health_unverified"
    elif not demo_ready or blockers:
        verdict = "blocked_demo_ready"
    elif not host_bound:
        verdict = "blocked_host"
    else:
        verdict = "entry_ready"
    receipt = {
        "schema": "devon-entry-readiness/1",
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
        "demo_ready": verdict == "entry_ready",
        "entry_ready": verdict == "entry_ready",
        "attestations_operator_attested": attested if checks else [],
        "missing_attestations": missing_att if checks else None,
        "deadline": DEADLINE,
        "seconds_to_deadline": int(
            (DEADLINE_UTC - effective_now).total_seconds()),
        "offline_checks_only": bool(offline),
        "verdict": verdict,
        "submit_allowed": False, "post_allowed": False,
        "live": False,
        "host_class": ("offline" if offline
                       else sub._base_class(base)),
        "local_proven": False,
        "live_proven": verdict == "entry_ready",
        "wall_ms": round((time.monotonic() - wall0) * 1000),
        "run_nonce": secrets.token_hex(8),
        "honest": ("PREP ONLY: never deploys/posts/submits; "
                   "submit_allowed/post_allowed/live always false; "
                   "receipt SELF-REPORTED LOG (unkeyed hash, "
                   "anyone can mint one); attestations "
                   "operator-attested, not proof; expected_build "
                   "operator-attested from GitHub main; blocked "
                   "stamp = zero checks; offline can never pass; "
                   "entry_ready still needs human submit before "
                   + DEADLINE)}
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt


def main(argv=None):
    root = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default=LIVE_URL)
    ap.add_argument("--expected-build")
    ap.add_argument("--operator-receipt")
    ap.add_argument("--submission-receipt")
    ap.add_argument("--packet",
                    default=str(root / "docs/SUBMISSION-PACKET.md"))
    ap.add_argument("--rehearsal-doc",
                    default=str(root / "docs/SUBMISSION-REHEARSAL.md"))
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
    if not args.expected_build or not args.operator_receipt \
            or not args.submission_receipt:
        print("bad_input:expected_build+operator_receipt+"
              "submission_receipt required", file=sys.stderr)
        return 2
    try:
        operator_receipt = json.loads(pathlib.Path(
            args.operator_receipt).read_text(encoding="utf-8"))
        submission_receipt = json.loads(pathlib.Path(
            args.submission_receipt).read_text(encoding="utf-8"))
        packet = pathlib.Path(args.packet).read_text(
            encoding="utf-8")
        rehearsal = pathlib.Path(args.rehearsal_doc).read_text(
            encoding="utf-8")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print("bad_input:file " + type(e).__name__, file=sys.stderr)
        return 2
    attestations = [a for a in ATTESTATIONS if getattr(args, a)]
    try:
        receipt = run_entry(
            args.expected_build, operator_receipt,
            submission_receipt, packet, rehearsal,
            attestations=attestations, base=args.base,
            offline=args.offline)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    text = json.dumps(receipt, indent=2)
    if args.receipt:
        rp = pathlib.Path(args.receipt).resolve()
        inputs = {pathlib.Path(x).resolve() for x in (
            args.operator_receipt, args.submission_receipt,
            args.packet, args.rehearsal_doc)}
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
            pathlib.Path(args.receipt).write_text(
                text + "\n", encoding="utf-8")
        except OSError as e:
            print("bad_input:receipt " + type(e).__name__,
                  file=sys.stderr)
            return 2
    print(text)
    return {"entry_ready": 0, "fail": 1, "unreachable": 1,
            "blocked_build_stamp": 3,
            "blocked_health_unverified": 3,
            "blocked_host": 3, "blocked_demo_ready": 3,
            "blocked_attestation": 3,
            "blocked_deadline": 3}[receipt["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
