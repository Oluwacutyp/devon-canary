#!/usr/bin/env python3
"""Rehearsal recorder for the canonical 60s Devon demo script.

Gate first: health build_sha must equal the expected full-40 head,
build_exact, mock=false, day/rehearsal versions, or verdict is
blocked_build_stamp and NO beat runs (exit 3). Then, as a fresh
guest, execute the exact canonical say-lines, timing each beat's
execution ms against its second budget, asserting judge progress
advances to 5/5 and proof blockers stay named. Emits a dated,
hash-sealed receipt with NO session id.

Honesty: this receipt is a SELF-REPORTED LOG. The unkeyed hash
detects accidental edits only — anyone can mint a passing receipt,
so it is never proof by itself. live_proven only for the pinned
Sprite host; any other https host is unverified_host. Expected
build must be sourced from GitHub main at run time (operator
attestation, named). Execution ms vs ceiling is not video
duration. DNS-rebinding residual: locality is hostname-based.
Exit 0 pass, 1 fail/unreachable, 3 blocked-by-build-stamp, 2 bad.
"""
import argparse, datetime, hashlib, json, re, secrets, sys, time
import urllib.request, urllib.parse

PINNED_LIVE_HOST = "devon-canary-camdj.sprites.app"
SAY_LINES = [
    ("teach", 12, "my name is Ada, remember that rent is the 1st"),
    ("task", 12, "add task: ship the fix"),
    ("correction_rule", 14,
     "no \u2014 rent is the 3rd, and never comment without asking"),
    ("morning", 12, "run my morning now"),
    ("proof", 10, "show proof"),
]


def _is_local(host):
    import ipaddress
    h = (host or "").strip("[]").lower()
    if h in ("localhost",) or h.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_loopback or ip.is_unspecified or ip.is_private
    except ValueError:
        pass
    if re.fullmatch(r"[0-9.]+", h):
        try:
            parts = h.split(".")
            if len(parts) == 1:
                n = int(parts[0], 0)
                return ipaddress.ip_address(n).is_loopback
            vals = [int(x, 8) if len(x) > 1 and x[0] == "0" else int(x)
                    for x in parts]
            if len(vals) == 4 and all(0 <= v <= 255 for v in vals):
                ip = ipaddress.IPv4Address(bytes(vals))
                return (ip.is_loopback or ip.is_unspecified
                        or ip.is_private)
        except Exception:
            return True  # numeric junk: never live
    return False


def _call(opener, method, url, payload=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "content-type": "application/json",
        "user-agent": "devon-rehearsal-recorder"})
    with opener(req, timeout=timeout) as r:
        final = r.geturl() if hasattr(r, "geturl") else url
        def origin(u):
            p = urllib.parse.urlsplit(u)
            return (p.scheme, (p.hostname or "").lower(),
                    p.port or (443 if p.scheme == "https" else 80))
        if origin(url) != origin(final):
            raise ValueError("redirect_cross_origin")
        return json.loads(r.read(1_000_001).decode("utf-8"))


def run_rehearsal(base, expected_build, opener=None):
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
    beats = []
    wall0 = time.monotonic()
    health, unreachable = {}, False
    try:
        health = _call(opener, "GET", base + "/api/health")
    except Exception as e:
        health = {"error": type(e).__name__}
        unreachable = True
    gate = (health.get("build_sha") == expected
            and health.get("build_stamp") == "configured"
            and health.get("build_exact") is True
            and health.get("mock") is False and health.get("ok") is True
            and health.get("day") == "today-board-v34-doors19"
            and health.get("demo_script") == "demo-script-v1"
            and health.get("rehearsal") == "rehearsal-recorder-v1"
            and health.get("operator") == "operator-runbook-v2-brain-stage"
            and health.get("submission") == "submission-rehearsal-v2-brain-stage"
            and health.get("entry") == "entry-readiness-v1"
            and health.get("brain_fallback") == "brain-fallback-measurement-v1"
            and health.get("brain_chain") == ["gemini", "groq"]
            and health.get("brain_operator")
            == "brain-operator-stage-v1"
            and health.get("evidence_bundle")
            == "evidence-bundle-v1"
            and health.get("doors")
            == "doors-v19-coding-design-research-money-health-life"
            and health.get("judge_run") == "judge-run-v1"
            and health.get("automation") == "automation-wake-v1"
            and health.get("brain_contract")
            == "brain-seam-contract-v1"
            and health.get("onboarding") == "onboarding_v1"
            and health.get("seed") == "seed-honesty-v1"
            and health.get("a11y") == "mobile-a11y-v1"
            and health.get("proof") == "proof-drawer-v1")
    beats.append({"beat": "build_stamp_gate", "pass": bool(gate),
                  "detail": f"live={health.get('build_sha')} exact="
                            f"{health.get('build_exact')} "
                            f"mock={health.get('mock')}", "ms": 0})
    blockers, progress, chain_head = [], "", ""
    if gate:
        sid, last = "", {}
        def semantic(beat_id, d):
            st = d.get("state") or {}
            facts = st.get("facts") or []
            if beat_id == "teach":
                name = str((st.get("identity") or {}).get("name")
                           or "")
                return (name.startswith("Ada")
                        and (any("rent is the 1st" in f for f in facts)
                             or "rent is the 1st" in name))
            if beat_id == "task":
                strip = st.get("receipts") or []
                return (any("ship the fix" in str(t.get("text", ""))
                            for t in st.get("tasks") or [])
                        and strip and strip[-1].get("action")
                        == "task.add")
            if beat_id == "correction_rule":
                return (any("rent is 3rd" in f for f in facts)
                        and not any("rent is the 1st" in f
                                    for f in facts)
                        and bool(st.get("rules")))
            if beat_id == "morning":
                td = st.get("today") or {}
                return (d.get("tool") == "proactive.wake"
                        and bool((td.get("next_move") or {})
                                 .get("text")))
            if beat_id == "proof":
                pf = st.get("proof") or {}
                return (d.get("tool") == "proof.drawer"
                        and (pf.get("receipts") or {}).get(
                            "chain_valid") is True)
            return False
        for beat_id, ceiling_s, say in SAY_LINES:
            t0 = time.monotonic()
            try:
                last = _call(opener, "POST", base + "/api/chat",
                             {"message": say, "session": sid},
                             timeout=min(30, ceiling_s))
                st = last.get("state") or {}
                new_sid = st.get("session") or ""
                stable = bool(new_sid) and (not sid
                                            or new_sid == sid)
                sid = new_sid or sid
                jr = st.get("judge_run") or {}
                progress = jr.get("progress") or progress
                ok = bool(stable and st.get("scope") == "guest"
                          and semantic(beat_id, last))
                detail = (f"tool={last.get('tool')} judge={progress} "
                          f"session_stable={stable} "
                          f"scope={st.get('scope')}")
            except Exception as e:
                ok, detail = False, type(e).__name__
            ms = round((time.monotonic() - t0) * 1000)
            beats.append({"beat": beat_id, "say": say,
                          "execution_ceiling_s": ceiling_s, "ms": ms,
                          "within_execution_ceiling":
                              ms <= ceiling_s * 1000,
                          "pass": bool(ok
                                       and ms <= ceiling_s * 1000),
                          "detail": detail[:200]})
        # Rule-block probe: the standing rule must block a comment ask.
        try:
            probe = _call(opener, "POST", base + "/api/chat",
                          {"message": "comment on that issue please",
                           "session": sid})
            probe_ok = probe.get("tool") == "rules.blocked"
        except Exception:
            probe_ok = False
        beats.append({"beat": "rule_block_probe", "pass": bool(probe_ok),
                      "detail": "never-comment rule blocks comment ask",
                      "ms": 0})
        pf = (last.get("state") or {}).get("proof") or {}
        blockers = pf.get("blockers") or []
        chain_head = str((pf.get("receipts") or {}).get("head")
                         or (pf.get("receipts") or {}).get("latest")
                         or "")[:64]
        try:
            api = _call(opener, "POST", base + "/api/proof",
                        {"session": sid})
            tamper_ok = ((api.get("tamper_demo") or {}).get("caught")
                         is True)
        except Exception:
            tamper_ok = False
        beats.append({
            "beat": "judge_complete_blockers_named",
            "pass": bool(progress == "5/5" and tamper_ok
                         and pf.get("demo_ready") == (not blockers)
                         and (pf.get("receipts") or {}).get(
                             "chain_valid") is True),
            "detail": (f"judge={progress} tamper_caught={tamper_ok} "
                       f"blockers={blockers} (server self-report "
                       f"consistency, not independent evidence)"),
            "ms": 0})
        # Cleanup via chat body (no session in URL); verify full
        # surface from the forget reply state.
        try:
            d = _call(opener, "POST", base + "/api/chat",
                      {"message": "forget everything about me",
                       "session": sid})
            st = d.get("state") or {}
            clean = (not (st.get("tasks") or [])
                     and not (st.get("facts") or [])
                     and not (st.get("rules") or [])
                     and not (st.get("tools") or [])
                     and not (st.get("identity") or {}).get("name"))
        except Exception:
            clean = False
        beats.append({"beat": "cleanup_verified", "pass": bool(clean),
                      "detail": ("guest home purged, full surface "
                                 "empty" if clean else
                                 "cleanup FAILED or unverified"),
                      "ms": 0})
        # TOCTOU: stamp must be identical after beats.
        try:
            h2 = _call(opener, "GET", base + "/api/health")
            same = (h2.get("build_sha") == expected
                    and h2.get("build_stamp") == "configured"
                    and h2.get("build_exact") is True
                    and h2.get("mock") is False
                    and h2.get("ok") is True
                    and h2.get("day") == health.get("day")
                    and h2.get("entry") == "entry-readiness-v1"
                    and h2.get("submission")
                    == "submission-rehearsal-v2-brain-stage")
        except Exception:
            same = False
        beats.append({"beat": "stamp_stable_after_beats",
                      "pass": bool(same),
                      "detail": "health re-fetched, stamp unchanged",
                      "ms": 0})
    verdict = ("unreachable" if unreachable else
               "blocked_build_stamp" if not gate else
               "pass" if all(b["pass"] for b in beats) else "fail")
    local = _is_local(parts.hostname)
    pinned = parts.hostname == PINNED_LIVE_HOST
    receipt = {"schema": "devon-rehearsal/1",
               "at": datetime.datetime.now(datetime.timezone.utc)
                     .strftime("%Y-%m-%dT%H:%M:%SZ"),
               "base": base, "expected_build": expected,
               "health": {k: health.get(k) for k in
                          ("ok", "mock", "build_sha", "build_exact",
                           "connector", "model_key", "day", "proof",
                           "brain", "rehearsal")},
               "beats": beats, "verdict": verdict,
               "judge_progress": progress,
               "total_execution_ms": sum(b["ms"] for b in beats),
               "total_execution_ceiling_s": sum(b for _, b, _ in SAY_LINES),
               "wall_ms": round((time.monotonic() - wall0) * 1000),
               "run_nonce": secrets.token_hex(8),
               "chain_head_pre_cleanup": chain_head,
               "host_class": ("local" if local else "pinned_live"
                              if pinned else "unverified_host"),
               "demo_blockers": blockers,
               "demo_ready": verdict == "pass" and not blockers,
               "local_proven": verdict == "pass" and local,
               "live_proven": verdict == "pass" and pinned and not local,
               "honest": ("SELF-REPORTED LOG: unkeyed hash detects "
                          "accidental edits only, anyone can mint "
                          "a passing receipt — never proof alone; "
                          "expected_build is operator-attested "
                          "(source from GitHub main at run time); "
                          "execution ms vs ceiling is not video "
                          "duration; pass with blockers is not "
                          "demo_ready; locality hostname-based "
                          "(DNS-rebinding residual)")}
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base",
                    default="https://devon-canary-camdj.sprites.app")
    ap.add_argument("--expected-build", required=True,
                    help="full-40 main head the Sprite must be running")
    ap.add_argument("--receipt", help="write receipt JSON here")
    a = ap.parse_args(argv)
    try:
        receipt = run_rehearsal(a.base, a.expected_build)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    text = json.dumps(receipt, indent=2)
    if a.receipt:
        with open(a.receipt, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    return {"pass": 0, "fail": 1, "unreachable": 1,
            "blocked_build_stamp": 3}[receipt["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
