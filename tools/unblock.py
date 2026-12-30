#!/usr/bin/env python3
"""402 unblock package: read-only hosting-gate check + exact plan.

Probes GET /, /health, /api/health (status only, health stamp
parsed) and reports whether the hosting gate is clear, the
previously deployed full-40 (rollback target), and the exact
redeploy/health/rollback sequence. Read-only: never deploys,
spends, posts, or submits; gate-clear is never live proof.
Exit 0 gate clear (+stamp match if expected given), 3 gate
blocked, 1 unreachable/stamp mismatch, 2 bad input.
"""
import argparse, datetime, hashlib, json, pathlib, re, secrets, sys
import time, urllib.request, urllib.error, urllib.parse

PINNED_LIVE_HOST = "devon-canary-camdj.sprites.app"
ENV_NAMES = ["DEVON_BUILD_SHA", "DEVON_OWNER_KEY", "DEVON_RECEIPT_KEY",
             "DEVON_CANARY", "DEVON_AUTOMATION",
             "DEVON_AUTOMATION_KEY"]
STEPS = [
    "0. Hosting gate: run this check read-only; still HTTP 402 = "
    "stop, only the hosting account admin clears it, no "
    "code/redeploy fixes it, no spend/deploy/post/submit.",
    "1. Fetch GitHub main full-40 at run time; record "
    "previous_build from this receipt as the rollback target "
    "(unknown previous = live unproven until a full gate pass).",
    "2. Redeploy that exact head (operator hand step).",
    "3. Set env names only, values never in chat/receipts/logs: "
    + ", ".join(ENV_NAMES) + "; DEVON_MOCK unset; "
    "DEVON_BUILD_SHA=<full-40>.",
    "4. Health: GET /api/health build_sha == full-40, "
    "build_exact true, mock false; GET /health lite alias 200. "
    "Mismatch = stop, run no stages.",
    "5. Operator gate: python3 tools/operator.py --base https://"
    + PINNED_LIVE_HOST + " --expected-build <full-40> "
    "--receipt operator.json (exit 3 = stop).",
    "6. Rollback on any failure after redeploy: redeploy "
    "rollback_target with its matching DEVON_BUILD_SHA, "
    "re-check /api/health stamp exact, re-run this check and "
    "the operator gate against that head.",
    "7. Only aggregate pass + demo_ready true + owner mobile "
    "tap = live; gate-clear alone is never live.",
]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect_refused")


def _is_local(host):
    return host in ("localhost", "127.0.0.1", "::1")


def _probe(opener, url):
    req = urllib.request.Request(url, method="GET", headers={
        "user-agent": "devon-unblock-check"})
    try:
        with opener(req, timeout=30) as r:
            body = r.read(100_001)
            return getattr(r, "status", 200), body
    except urllib.error.HTTPError as e:
        return e.code, b""


def run_unblock(base, expected_build=None, opener=None):
    if expected_build is not None and not re.fullmatch(
            r"[0-9a-fA-F]{40}", str(expected_build)):
        raise ValueError("bad_input:expected_build (full-40 required)")
    expected = expected_build.lower() if expected_build else None
    base = str(base or "").rstrip("/")
    parts = urllib.parse.urlsplit(base)
    if parts.scheme != "https" and not _is_local(parts.hostname):
        raise ValueError("bad_input:base (https required)")
    if parts.username or parts.password or parts.query \
            or parts.fragment or parts.path not in ("", "/"):
        raise ValueError("bad_input:base (root, no credentials/query)")
    opener = opener or urllib.request.build_opener(_NoRedirect).open
    wall0 = time.monotonic()
    probes, health, unreachable = {}, {}, False
    for name, path in (("root", "/"), ("health_alias", "/health"),
                       ("api_health", "/api/health")):
        try:
            code, body = _probe(opener, base + path)
            probes[name] = code
            if name == "api_health" and code == 200:
                try:
                    parsed = json.loads(body.decode("utf-8"))
                    if isinstance(parsed, dict):
                        health = parsed
                except Exception:
                    health = {}
        except (urllib.error.URLError, TimeoutError,
                ConnectionError, OSError):
            probes[name] = None
            unreachable = True
        except Exception:
            probes[name] = None
            unreachable = True
    blocked = any(c == 402 for c in probes.values())
    gate_clear = not blocked and not unreachable \
        and all(c is not None for c in probes.values())
    previous = health.get("build_sha")
    if not (isinstance(previous, str)
            and re.fullmatch(r"[0-9a-f]{40}", previous)):
        previous = None
    stamp_match = bool(expected and previous == expected
                       and health.get("build_exact") is True
                       and health.get("mock") is False)
    verdict = ("blocked_hosting_gate" if blocked else
               "unreachable" if unreachable or not gate_clear else
               "gate_clear_stamp_match" if stamp_match else
               "gate_clear_stamp_mismatch" if expected else
               "gate_clear_stamp_unknown")
    receipt = {"schema": "devon-unblock/1",
               "at": datetime.datetime.now(datetime.timezone.utc)
                     .strftime("%Y-%m-%dT%H:%M:%SZ"),
               "base": base, "expected_build": expected,
               "probes": probes, "gate_clear": gate_clear,
               "previous_build": previous,
               "rollback_target": previous,
               "stamp_match": stamp_match,
               "health_ok": health.get("ok") is True,
               "env_names": list(ENV_NAMES), "steps": list(STEPS),
               "verdict": verdict, "live_proven": False,
               "wall_ms": round((time.monotonic() - wall0) * 1000),
               "run_nonce": secrets.token_hex(8),
               "honest": ("READ-ONLY gate check: deploys/spends/"
                          "posts/submits nothing; gate-clear is "
                          "never live proof; previous_build is "
                          "the rollback target only when exposed "
                          "as a full-40 stamp; env names only")}
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="https://" + PINNED_LIVE_HOST)
    ap.add_argument("--expected-build",
                    help="full-40 main head to compare stamp against")
    ap.add_argument("--receipt", help="write receipt JSON here")
    ap.add_argument("--plan", action="store_true",
                    help="print exact steps and exit (runs nothing)")
    a = ap.parse_args(argv)
    if a.plan:
        if a.expected_build and not re.fullmatch(
                r"[0-9a-fA-F]{40}", a.expected_build):
            print("bad_input:expected_build (full-40 required)",
                  file=sys.stderr)
            return 2
        print("\n".join(STEPS))
        return 0
    try:
        receipt = run_unblock(a.base, a.expected_build)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    text = json.dumps(receipt, indent=2)
    if a.receipt:
        rp = pathlib.Path(a.receipt).resolve()
        root = pathlib.Path(__file__).resolve().parent.parent
        if root in rp.parents or rp == root:
            print("bad_input:receipt inside repo refused",
                  file=sys.stderr)
            return 2
        try:
            rp.write_text(text + "\n", encoding="utf-8")
        except OSError as e:
            print("bad_input:receipt " + type(e).__name__,
                  file=sys.stderr)
            return 2
    print(text)
    return {"gate_clear_stamp_match": 0,
            "gate_clear_stamp_unknown": 0,
            "gate_clear_stamp_mismatch": 1,
            "unreachable": 1,
            "blocked_hosting_gate": 3}[receipt["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
