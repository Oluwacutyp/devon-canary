#!/usr/bin/env python3
"""Brain fallback measurement gate (Gemini primary, Groq fallback).

Gate-first: health stamp must equal expected full-40 build with the
v15 doors+evidence-bundle union fields, else blocked_build_stamp exit 3 and
zero checks. Then reads own-scope state (fresh guest, or owner via
--owner-key-env NAME; value never printed/receipted) and validates
the brain measurement surface: chain order, fresh signed provider
receipt legs (structure/freshness/usage/latency rechecked here; HMAC
itself is verified server-side in _brain_receipt_ok), live/blocker
consistency. Pass needs BOTH legs: gemini primary and groq fallback
after gemini. One leg = blocked_fallback_not_proven exit 3; no legs
= blocked_brain_not_live exit 3. Receipt is a self-reported log
(hash = tamper-evidence, not proof alone); live_proven only on the
pinned Sprite host. Never deploys/posts/submits; no keys handled.
"""
import argparse, datetime, hashlib, json, os, pathlib, re, secrets, sys, time
import urllib.error, urllib.parse, urllib.request

PINNED_LIVE_HOST = "devon-canary-camdj.sprites.app"
DAY = "today-board-v40-doors25"
CHECK_NAMES = ["chain_order_gemini_groq", "legs_structure_fresh",
               "live_consistency", "blocker_consistency",
               "state_surface", "stamp_stable_after_checks"]
_SECRET_RE = re.compile(
    r"(?i)(ghp_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}"
    r"|sk-[A-Za-z0-9]{8,}|gsk_[A-Za-z0-9]{8,}"
    r"|AIza[A-Za-z0-9_\-]{8,}"
    r"|(api[_-]?key|access[_-]?token|secret|password|passwd|token"
    r"|private[_-]?key)\s*[:=]\s*\S+"
    r"|bearer\s+\S+|://[^/@\s]+:[^/@\s]+@)")


def _secret_shaped(value):
    return isinstance(value, str) and bool(_SECRET_RE.search(value))


def _safe_base(base):
    if not isinstance(base, str) or _secret_shaped(base):
        return "invalid"
    parts = urllib.parse.urlsplit(base)
    if parts.username or parts.password or parts.query \
            or parts.fragment or "@" in parts.netloc:
        return "invalid"
    return base


def _safe_expected(expected):
    return expected if isinstance(expected, str) \
        and re.fullmatch(r"[0-9a-f]{40}", expected) else "invalid"


def _is_local(host):
    return host in ("localhost", "127.0.0.1", "::1")


def _base_class(base):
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
    if parts.scheme == "https" and host == PINNED_LIVE_HOST \
            and port is None:
        return "pinned_live"
    if parts.scheme in ("http", "https") and _is_local(host):
        return "local"
    return "unverified_host"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect_refused")


def _call(opener, url, headers=None, timeout=30):
    # No-redirect opener: a 3xx is refused BEFORE following, so the
    # owner key can never be forwarded cross-origin/downgraded.
    req = urllib.request.Request(
        url, headers={"user-agent": "devon-brain-measure",
                      **(headers or {})})
    with opener(req, timeout=timeout) as r:
        final = r.geturl() if hasattr(r, "geturl") else url
        if final != url:
            raise ValueError("redirect_refused")
        return json.loads(r.read(1_000_001).decode("utf-8"))


def _gate_ok(health, expected):
    return (isinstance(health, dict)
            and health.get("build_sha") == expected
            and health.get("build_stamp") == "configured"
            and health.get("build_exact") is True
            and health.get("mock") is False
            and health.get("ok") is True
            and health.get("day") == DAY
            and health.get("brain_contract") == "brain-seam-contract-v1"
            and health.get("entry") == "entry-readiness-v1"
            and health.get("brain_fallback")
            == "brain-fallback-measurement-v1"
            and health.get("brain_chain") == ["gemini", "groq"]
            and health.get("brain_operator")
            == "brain-operator-stage-v1"
            and health.get("doors")
            == "doors-v25-coding-design-research-money-health-life"
            and health.get("submission") == "submission-rehearsal-v2-brain-stage"
            and health.get("operator") == "operator-runbook-v2-brain-stage"
            and health.get("automation") == "automation-wake-v1"
            and health.get("onboarding") == "onboarding_v1"
            and health.get("judge_run") == "judge-run-v1"
            and health.get("seed") == "seed-honesty-v1"
            and health.get("demo_script") == "demo-script-v1"
            and health.get("a11y") == "mobile-a11y-v1"
            and health.get("rehearsal") == "rehearsal-recorder-v1"
            and health.get("proof") == "proof-drawer-v1"
            and health.get("evidence_bundle")
            == "evidence-bundle-v1")


def _leg_ok(prov, leg):
    if not isinstance(leg, dict) or set(leg) != {
            "model", "chain_attempted", "latency_ms", "usage",
            "age_s", "seq"}:
        return False
    want = {"gemini": ["gemini"], "groq": ["gemini", "groq"]}.get(prov)
    model = leg.get("model")
    if want is None or leg.get("chain_attempted") != want \
            or not isinstance(model, str) \
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{2,79}",
                                model) \
            or (prov == "gemini" and not re.fullmatch(
                    r"gemini-[0-9][A-Za-z0-9._-]*", model)) \
            or (prov == "groq" and ("/" not in model
                    or model.startswith("gemini-"))):
        return False
    lat, age, seq = leg.get("latency_ms"), leg.get("age_s"), leg.get("seq")
    if any(not isinstance(x, int) or isinstance(x, bool)
           for x in (lat, age, seq)) \
            or not 1 <= lat <= 30000 or not 0 <= age <= 3600 or seq < 1:
        return False
    usage = leg.get("usage")
    return (isinstance(usage, dict)
            and set(usage) == {"prompt_tokens", "completion_tokens"}
            and all(isinstance(v, int) and not isinstance(v, bool)
                    and 1 <= v <= 200000 for v in usage.values()))


def measure(base, expected, owner_key="", timeout=30, opener=None):
    base = base.rstrip("/") if isinstance(base, str) else ""
    host_class = _base_class(base)
    # Operator stage passes its opener; standalone keeps the
    # no-redirect opener so the owner key never forwards.
    opener = opener or urllib.request.build_opener(_NoRedirect).open
    health, unreachable = {}, False
    try:
        health = _call(opener, base + "/api/health", timeout=timeout)
    except urllib.error.HTTPError as e:
        health = {"error": "http_" + str(e.code)}
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        health, unreachable = {"error": type(e).__name__}, True
    except Exception as e:
        health = {"error": type(e).__name__}
    gate = _gate_ok(health, expected) and host_class != "unverified_host"
    checks = []
    legs, live, blockers, scope = {}, False, [], "not_measured"
    if gate:
        session = "brainmeasure" + secrets.token_hex(8)
        headers = ({"x-devon-owner-key": owner_key} if owner_key else {})
        try:
            state = _call(opener, base + "/api/state?session=" + session,
                          headers=headers, timeout=timeout)
        except Exception as e:
            state = {"error": type(e).__name__}
        state = state if isinstance(state, dict) else {}
        brain = state.get("brain")
        brain = brain if isinstance(brain, dict) else {}
        raw_chain = brain.get("chain")
        chain_rows = raw_chain if isinstance(raw_chain, list) else []
        chain = [c.get("provider") if isinstance(c, dict) else None
                 for c in chain_rows]
        meas = brain.get("measurement")
        meas = meas if isinstance(meas, dict) else {}
        legs = meas.get("legs")
        legs = legs if isinstance(legs, dict) else {}
        live = brain.get("live") is True
        proof = state.get("proof")
        proof = proof if isinstance(proof, dict) else {}
        blockers = proof.get("blockers")
        blockers = [b for b in blockers if isinstance(b, str)
                    and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", b)] \
            if isinstance(blockers, list) else ["blockers_malformed"]
        scope = state.get("scope") if state.get("scope") in (
            "owner", "guest") else "unknown"
        checks.append({"check": "chain_order_gemini_groq",
                       "pass": chain == ["gemini", "groq"]})
        checks.append({"check": "legs_structure_fresh",
                       "pass": all(_leg_ok(k, v)
                                   for k, v in legs.items())
                       and set(legs) <= {"gemini", "groq"}
                       and meas.get("legs_present") == sorted(legs)})
        checks.append({"check": "live_consistency",
                       "pass": live == bool(legs)
                       and meas.get("fallback_proven")
                       == (set(legs) == {"gemini", "groq"})})
        checks.append({"check": "blocker_consistency",
                       "pass": ("brain_not_live" in blockers)
                       == (not live)
                       and ("brain_fallback_not_proven" in blockers)
                       == bool(live and set(legs)
                               != {"gemini", "groq"})
                       and "receipt_chain_broken" not in blockers
                       and "mock_mode" not in blockers
                       and "blockers_malformed" not in blockers})
        checks.append({"check": "state_surface",
                       "pass": state.get("mock") is False
                       and scope == ("owner" if owner_key
                                     else "guest")
                       and state.get("key_rejected") is not True
                       and proof.get("version") == "proof-drawer-v1"
                       and meas.get("version")
                       == "brain-fallback-measurement-v1"
                       and ((brain.get("contract") or {}).get("version")
                            == "brain-seam-contract-v1"
                            if isinstance(brain.get("contract"), dict)
                            else False)
                       and [c.get("connector") if isinstance(c, dict)
                            else None for c in chain_rows]
                       == ["gemini", "groq"]
                       and len({v.get("seq") for v in legs.values()
                                if isinstance(v, dict)}) == len(legs)
                       and (set(legs) != {"gemini", "groq"}
                            or legs["gemini"]["seq"]
                            < legs["groq"]["seq"])})
        # Stamp rechecked after checks (TOCTOU).
        try:
            health2 = _call(opener, base + "/api/health",
                            timeout=timeout)
        except Exception:
            health2 = {}
        checks.append({"check": "stamp_stable_after_checks",
                       "pass": _gate_ok(health2, expected)})
    if unreachable:
        verdict = "unreachable"
    elif not gate:
        verdict = "blocked_build_stamp"
    elif not all(c["pass"] for c in checks):
        verdict = "fail"
    elif not legs:
        verdict = "blocked_brain_not_live"
    elif set(legs) != {"gemini", "groq"}:
        verdict = "blocked_fallback_not_proven"
    else:
        verdict = "pass"
    receipt = {"schema": "devon-brain-measure/1",
               "at": datetime.datetime.now(datetime.timezone.utc)
                     .strftime("%Y-%m-%dT%H:%M:%SZ"),
               "base": _safe_base(base),
               "expected_build": _safe_expected(expected),
               "health": {k: (health.get(k) if isinstance(
                              health.get(k), (bool, type(None)))
                              or health.get(k) == ["gemini", "groq"]
                              or (isinstance(health.get(k), str)
                                  and not _secret_shaped(health.get(k))
                                  and re.fullmatch(
                                      r"[A-Za-z0-9._/-]{0,80}",
                                      health.get(k)))
                              else "invalid")
                          for k in ("ok", "mock", "build_sha",
                                    "build_exact", "build_stamp",
                                    "day", "brain_contract",
                                    "brain_fallback", "brain_chain",
                                    "brain_operator", "evidence_bundle", "doors",
                                    "model_key", "connector")},
               "scope": scope,
               "checks": checks, "legs_present": sorted(
                   k for k in legs if k in ("gemini", "groq")),
               "legs": {k: v for k, v in legs.items()
                        if k in ("gemini", "groq")
                        and _leg_ok(k, v)},
               "brain_live": live,
               "demo_blockers": blockers,
               "demo_ready": verdict == "pass" and not blockers,
               "verdict": verdict,
               "host_class": host_class,
               "local_proven": verdict == "pass"
               and host_class == "local",
               "live_proven": verdict == "pass"
               and host_class == "pinned_live",
               "run_nonce": secrets.token_hex(8),
               "honest": "self-reported log; brain live only on "
                         "fresh signed provider receipts (both "
                         "legs); key/contract/fallback earns "
                         "nothing; no deploy/post/submit"}
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base",
                    default="https://devon-canary-camdj.sprites.app")
    ap.add_argument("--expected-build", required=True)
    ap.add_argument("--receipt", default="")
    ap.add_argument("--owner-key-env", default="",
                    help="env var NAME holding owner key (value "
                         "never printed); default fresh guest")
    args = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", args.expected_build or ""):
        print("expected-build must be full-40 hex", file=sys.stderr)
        return 2
    owner_key = os.environ.get(args.owner_key_env, "") \
        if args.owner_key_env else ""
    if args.owner_key_env and not owner_key:
        print("owner-key-env var is empty/unset; refusing silent "
              "guest downgrade", file=sys.stderr)
        return 2
    if args.receipt:
        root = pathlib.Path(__file__).resolve().parent.parent
        rp = pathlib.Path(args.receipt).resolve()
        if root.resolve() in rp.parents or rp == root.resolve():
            print("bad_input:receipt would overwrite repo",
                  file=sys.stderr)
            return 2
    receipt = measure(args.base, args.expected_build, owner_key)
    if args.receipt:
        try:
            with open(args.receipt, "w") as f:
                json.dump(receipt, f, indent=1)
        except OSError as e:
            print("bad_input:receipt " + type(e).__name__,
                  file=sys.stderr)
            return 2
    print(json.dumps({k: receipt[k] for k in
                      ("verdict", "legs_present", "brain_live",
                       "live_proven", "local_proven")}))
    return {"pass": 0, "unreachable": 1}.get(
        receipt["verdict"],
        3 if receipt["verdict"].startswith("blocked") else 1)


if __name__ == "__main__":
    sys.exit(main())
