#!/usr/bin/env python3
"""Automation readiness: cron spec, env checklist, wake verification.

Deterministic prep only. This tool never installs cron, redeploys,
grants connectors, or wakes the live Sprite, and it never prints a
secret value. Env configured is NOT cron recorded: only a fresh
signed automation wake receipt (HMAC verified server-side in app.py)
earns that, and verify-wake here checks payload shape/freshness of a
saved wake response — a self-reported payload, never live proof.

Subcommands:
  spec --base https://host [--daily HH:MM | --every-minutes N]
       [--nonce-seed S]   deterministic cron spec JSON (key as env
                          placeholder, example nonce from seed hash)
  check-env               names-only env checklist (exit 3 blocked)
  verify-wake --receipt wake.json [--now EPOCH] [--previous-seq N]
                          fake-leg shape/freshness verification
  checklist               ordered operator hand steps
Exit 0 ok, 3 blocked/not-recorded, 2 bad input.
"""
import argparse, hashlib, json, os, re, sys, time
import urllib.parse

VERSION = "automation-readiness-v1"
FRESH_S = 36 * 3600
HAND_STEPS = [
    "1. Redeploy Sprite to exact GitHub main head; set "
    "DEVON_BUILD_SHA=<full-40> (operator hand; never claimed here).",
    "2. Set DEVON_AUTOMATION=1 and strong DEVON_AUTOMATION_KEY "
    "(>=32 mixed letters+digits) in Sprite env; value never in "
    "chat, receipts, or this tool's output.",
    "3. Generate the cron spec: python3 "
    "tools/automation_readiness.py spec --base https://<sprite-host> "
    "--daily 07:00",
    "4. Install that spec in Sprites cron/automation (operator "
    "hand): POST /api/automation/wake, header from env, fresh "
    "unique nonce per run, at most 1 wake/minute.",
    "5. Save the first wake response and verify it: python3 "
    "tools/automation_readiness.py verify-wake --receipt wake.json "
    "(shape/freshness only; HMAC is server-side).",
    "6. Confirm proof drawer: automation recorded_signed_receipt "
    "and fresh_within_36h true, no proactive_automation_* blocker. "
    "Grants/brain/redeploy blockers are separate and stay named.",
]


def _key_ok(k):
    return (isinstance(k, str) and len(k) >= 32
            and len(set(k)) >= 8 and k.strip() == k
            and any(c.isdigit() for c in k)
            and any(c.isalpha() for c in k))


def cron_spec(base, daily=None, every_minutes=None, nonce_seed="devon"):
    p = urllib.parse.urlsplit(base or "")
    if p.scheme not in ("https", "http") or not p.hostname \
            or p.username or p.password or p.query or p.fragment:
        raise ValueError("base_must_be_plain_origin_no_credentials")
    if p.scheme == "http" and p.hostname not in (
            "localhost", "127.0.0.1", "::1"):
        raise ValueError("base_must_be_https_off_localhost")
    if daily and every_minutes:
        raise ValueError("choose_daily_or_every_minutes")
    if daily:
        m = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", daily)
        if not m:
            raise ValueError("daily_must_be_HH_MM_24h")
        expr = f"{int(m.group(2))} {int(m.group(1))} * * *"
        cadence = f"daily {daily} (cron host timezone; confirm it)"
    else:
        n = int(every_minutes or 1440)
        if n < 60 or n > 1440 or 1440 % n and n % 60:
            raise ValueError("every_minutes_60_to_1440")
        expr = ("0 7 * * *" if n == 1440 else
                f"0 */{n // 60} * * *" if n % 60 == 0 else
                f"*/{n} * * * *")
        cadence = f"every {n} minutes"
    origin = f"{p.scheme}://{p.hostname}" + (
        f":{p.port}" if p.port else "")
    nonce = "cron-" + hashlib.sha256(
        f"{nonce_seed}|{origin}|{expr}".encode()).hexdigest()[:24]
    return {"version": VERSION, "kind": "cron_spec",
            "live": False, "installed": False,
            "honest": "spec only — cron installation, grants and "
                      "redeploy are operator hand steps, not done",
            "schedule": {"cron": expr, "cadence": cadence,
                         "freshness_window_s": FRESH_S,
                         "rate_limit": "1 wake/minute; replay "
                                       "same nonce to retry"},
            "request": {"method": "POST",
                        "url": origin + "/api/automation/wake",
                        "headers": {
                            "X-Devon-Automation-Key":
                                "${DEVON_AUTOMATION_KEY}",
                            "content-type": "application/json"},
                        "body": {"nonce": "<unique-per-run "
                                          "8-128 safe chars>"},
                        "example_nonce_from_seed": nonce},
            "expect": {"status": 200, "ok": True,
                       "replayed": False,
                       "wake_receipt.action": "proactive.wake",
                       "wake_receipt.source": "automation",
                       "automation.recorded_signed_receipt": True,
                       "automation.fresh_within_36h": True,
                       "no_blocker_prefix": "proactive_automation_"},
            "verify": "python3 tools/automation_readiness.py "
                      "verify-wake --receipt wake.json",
            "checklist": HAND_STEPS}


def check_env(env=None):
    env = os.environ if env is None else env
    sha = (env.get("DEVON_BUILD_SHA") or "").strip()
    items = [
        {"id": "mock_unset", "done": env.get("DEVON_MOCK") != "1",
         "hand": "unset DEVON_MOCK on the Sprite"},
        {"id": "build_sha_full40",
         "done": bool(re.fullmatch(r"[0-9a-f]{40}", sha)),
         "hand": "DEVON_BUILD_SHA=<full-40 main head>"},
        {"id": "automation_flag",
         "done": env.get("DEVON_AUTOMATION") == "1",
         "hand": "DEVON_AUTOMATION=1"},
        {"id": "automation_key_strong",
         "done": _key_ok(env.get("DEVON_AUTOMATION_KEY", "")
                         .rstrip("\r\n")),
         "hand": "strong DEVON_AUTOMATION_KEY (>=32 mixed); "
                 "value never printed"},
        {"id": "owner_key_present",
         "done": bool(env.get("DEVON_OWNER_KEY")),
         "hand": "DEVON_OWNER_KEY present (names only)"},
        {"id": "receipt_key_present",
         "done": bool(env.get("DEVON_RECEIPT_KEY")),
         "hand": "DEVON_RECEIPT_KEY present so signed receipts "
                 "survive restarts"},
        {"id": "canary_present",
         "done": bool(env.get("DEVON_CANARY")),
         "hand": "DEVON_CANARY present"},
    ]
    ready = all(i["done"] for i in items)
    return {"version": VERSION, "kind": "env_checklist",
            "ready_to_configure_cron": ready,
            "cron_recorded": False, "live": False,
            "items": items,
            "honest": "env presence/strength only — cron recorded "
                      "needs a fresh signed wake receipt; grants/"
                      "redeploy/cron install stay hand steps"}


def verify_wake(payload, now=None, previous_seq=None):
    """Fake-leg verification of a saved wake response payload."""
    now = int(time.time()) if now is None else int(now)
    problems = []
    if not isinstance(payload, dict):
        return {"version": VERSION, "kind": "wake_verification",
                "ok": False, "problems": ["payload_not_object"],
                "live": False}
    if payload.get("ok") is not True:
        problems.append("ok_not_true")
    replayed = payload.get("replayed") is True
    rec = payload.get("wake_receipt") \
        if isinstance(payload.get("wake_receipt"), dict) else {}
    seq = rec.get("seq", payload.get("wake_receipt_seq"))
    if not isinstance(seq, int) or isinstance(seq, bool) or seq <= 0:
        problems.append("wake_receipt_seq_missing")
    if previous_seq is not None and isinstance(seq, int) \
            and not replayed and seq <= int(previous_seq):
        problems.append("seq_not_after_previous")
    if not replayed:
        if rec.get("action") != "proactive.wake":
            problems.append("action_not_proactive_wake")
        if rec.get("source") != "automation":
            problems.append("source_not_automation")
        at = rec.get("wake_at")
        if not isinstance(at, int) or isinstance(at, bool):
            problems.append("wake_at_missing")
        elif at > now + 300:
            problems.append("wake_at_future")
        elif now - at > FRESH_S:
            problems.append("wake_stale_over_36h")
    au = payload.get("automation") \
        if isinstance(payload.get("automation"), dict) else {}
    if au.get("version") != "automation-wake-v1":
        problems.append("automation_version_mismatch")
    if au.get("recorded_signed_receipt") is not True:
        problems.append("signed_receipt_not_recorded")
    if au.get("fresh_within_36h") is not True:
        problems.append("not_fresh_within_36h")
    if isinstance(seq, int) and au.get("last_seq") not in (seq, None) \
            and not replayed:
        problems.append("last_seq_mismatch")
    blockers = payload.get("blockers")
    if isinstance(blockers, list) and any(
            isinstance(b, str)
            and b.startswith("proactive_automation_")
            for b in blockers):
        problems.append("automation_blocker_present")
    return {"version": VERSION, "kind": "wake_verification",
            "ok": not problems, "problems": problems,
            "replayed": replayed,
            "new_wake": bool(not replayed and not problems),
            "seq": seq if isinstance(seq, int) else None,
            "live": False,
            "honest": "payload shape/freshness only — HMAC "
                      "verified server-side; self-reported "
                      "payload is not live proof"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("spec"); s.add_argument("--base", required=True)
    s.add_argument("--daily"); s.add_argument("--every-minutes",
                                             type=int)
    s.add_argument("--nonce-seed", default="devon")
    sub.add_parser("check-env"); sub.add_parser("checklist")
    v = sub.add_parser("verify-wake")
    v.add_argument("--receipt", required=True)
    v.add_argument("--now", type=int)
    v.add_argument("--previous-seq", type=int)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "spec":
            out, code = cron_spec(a.base, a.daily, a.every_minutes,
                                  a.nonce_seed), 0
        elif a.cmd == "check-env":
            out = check_env()
            code = 0 if out["ready_to_configure_cron"] else 3
        elif a.cmd == "checklist":
            out, code = {"version": VERSION, "kind": "checklist",
                         "live": False, "checklist": HAND_STEPS}, 0
        else:
            with open(a.receipt, encoding="utf-8") as f:
                payload = json.load(f)
            out = verify_wake(payload, a.now, a.previous_seq)
            code = 0 if out["ok"] else 3
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"ok": False, "error": str(e)[:200],
                          "live": False}))
        return 2
    print(json.dumps(out, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
