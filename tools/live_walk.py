#!/usr/bin/env python3
"""Live-walk measurement harness for Devon on her Sprite.

Gate first: GET /api/health must carry build_sha == the expected full-40
head (build_exact) and mock=false, or the walk is BLOCKED and no chat
beat runs — landed is not live, and a prefix stamp proves nothing.
Then, as a fresh guest (never an owner key): teach -> reload -> supersede
-> why -> execution+undo -> correction+rule -> proactive -> tool-birth -> proof drawer/tamper ->
contradictory guest -> secret refusal -> forget, asserting each
beat against the real URL and emitting a dated, hashed receipt.
Exit 0 pass, 1 fail, 3 blocked-by-build-stamp, 2 bad input.
"""
import argparse, datetime, hashlib, json, re, secrets, sys, time
import urllib.request, urllib.error, urllib.parse


def _is_local(host):
    """Loopback/unspecified/private incl. ::1, 0.0.0.0, and
    non-canonical all-numeric hosts (2130706433, 0177.0.0.1)."""
    import ipaddress
    h=(host or "").strip("[]").lower()
    if h in ("localhost",) or h.endswith(".localhost"): return True
    try:
        ip=ipaddress.ip_address(h)
        return ip.is_loopback or ip.is_unspecified or ip.is_private
    except ValueError: pass
    if re.fullmatch(r"[0-9.]+",h):
        try:
            parts=h.split(".")
            if len(parts)==1:
                n=int(parts[0],0); return ipaddress.ip_address(n).is_loopback
            vals=[int(x,8) if len(x)>1 and x[0]=="0" else int(x)
                  for x in parts]
            if len(vals)==4 and all(0<=v<=255 for v in vals):
                ip=ipaddress.IPv4Address(bytes(vals))
                return ip.is_loopback or ip.is_unspecified or ip.is_private
        except Exception: return True  # numeric junk: never live
    return False

def _call(opener, method, url, payload=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "content-type": "application/json", "user-agent": "devon-live-walk"})
    with opener(req, timeout=timeout) as r:
        _guard_final(url, r.geturl() if hasattr(r,"geturl") else url)
        return json.loads(r.read(1_000_001).decode("utf-8"))

def _origin(u):
    p=urllib.parse.urlsplit(u)
    return (p.scheme,(p.hostname or "").lower(),
            p.port or (443 if p.scheme=="https" else 80))
def _guard_final(url, final):
    if _origin(url)!=_origin(final): raise ValueError("redirect_cross_origin")

def run_walk(base, expected_build, opener=None, nonce=None):
    if not re.fullmatch(r"[0-9a-fA-F]{40}", str(expected_build or "")):
        raise ValueError("bad_input:expected_build (full-40 required)")
    expected = expected_build.lower(); base = base.rstrip("/")
    parts = urllib.parse.urlsplit(base)
    if parts.scheme != "https" and not _is_local(parts.hostname):
        raise ValueError("bad_input:base (https required)")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("bad_input:base (no credentials/query)")
    if parts.path not in ("", "/"):
        raise ValueError("bad_input:base (root path only)")
    opener = opener or urllib.request.urlopen
    nonce = nonce or secrets.token_hex(4)
    name, city1, city2 = f"Walk{nonce}", f"Alpha{nonce}", f"Beta{nonce}"
    fact = f"my walk marker is {nonce}"
    beats = []
    walk_blockers = []
    def beat(label, fn):
        t0 = time.monotonic()
        try: ok, detail = fn()
        except Exception as e: ok, detail = False, type(e).__name__
        beats.append({"beat": label, "pass": bool(ok), "detail": str(detail)[:160],
                      "ms": round((time.monotonic() - t0) * 1000)})
        return ok
    health, unreachable = {}, False
    try:
        health = _call(opener, "GET", base + "/api/health")
        if not isinstance(health, dict):
            health = {"error": "health_not_object"}
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
        # HTTPError is a URLError subclass but means reachable:
        if isinstance(e, urllib.error.HTTPError):
            health = {"error": "http_" + str(e.code)}
        else:
            health, unreachable = {"error": type(e).__name__}, True
    except Exception as e: health = {"error": type(e).__name__}
    gate = (health.get("build_sha") == expected
            and health.get("build_stamp") == "configured"
            and health.get("build_exact") is True
            and health.get("mock") is False and health.get("ok") is True
            and health.get("day") == "today-board-v39-doors24"
            and health.get("proof") == "proof-drawer-v1"
            and health.get("automation") == "automation-wake-v1"
            and health.get("brain_contract") == "brain-seam-contract-v1"
            and health.get("onboarding") == "onboarding_v1"
            and health.get("judge_run") == "judge-run-v1"
            and health.get("seed") == "seed-honesty-v1"
            and health.get("demo_script") == "demo-script-v1"
            and health.get("a11y") == "mobile-a11y-v1"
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
            == "doors-v24-coding-design-research-money-health-life")
    beats.append({"beat": "build_stamp_gate", "pass": bool(gate),
                  "detail": f"live={health.get('build_sha')} exact="
                            f"{health.get('build_exact')} mock={health.get('mock')}",
                  "ms": 0})
    if gate:
        sid = {}
        def chat(msg, session=""):
            d = _call(opener, "POST", base + "/api/chat",
                      {"message": msg, "session": session})
            return d
        def teach():
            d = chat(f"my name is {name}"); sid["a"] = d["state"]["session"]
            d2 = chat(f"i live in {city1}", sid["a"])
            d3 = chat(f"remember that {fact}", sid["a"])
            return (name in d["reply"] and city1 in d2["reply"]
                    and nonce in d3["reply"]), "teach name/city/fact"
        def reload_():
            d = _call(opener, "GET",
                      base + "/api/state?session=" + sid["a"])
            mem = d.get("memory") or {}
            return (d["identity"].get("name") == name
                    and any(nonce in r["text"] and r["since"]
                            for r in mem.get("facts", []))), "state reload + provenance"
        def supersede():
            d = chat(f"i live in {city2}", sid["a"])
            w = chat("who am i", sid["a"])
            return (city2 in d["reply"] and city1 in d["reply"]
                    and f"city: {city2}" in w["reply"]), "supersede, history kept"
        def why():
            d = chat("why do you know my city?", sid["a"])
            return (d["tool"] == "memory.why" and city2 in d["reply"]
                    and "taught me" in d["reply"]), "why + since"

        def execution():
            d = chat(f"add task: walk task {nonce}", sid["a"])
            td = d["state"].get("today") or {}
            strip = d["state"].get("receipts") or []
            u = chat("undo", sid["a"])
            return (td.get("next_move", {}).get("kind") == "task"
                    and nonce in td["next_move"]["text"]
                    and strip and strip[-1]["action"] == "task.add"
                    and strip[-1]["undoable"]
                    and "Undone" in u["reply"]
                    and not u["state"]["tasks"]), "today+receipt+undo"
        def correction():
            chat("remember that rent is the 1st", sid["a"])
            c = chat("no \u2014 rent is the 3rd, and never comment "
                     "without asking", sid["a"])
            b = chat("comment on that issue please", sid["a"])
            facts = c["state"].get("facts") or []
            return (any("rent is 3rd" in f for f in facts)
                    and not any("rent is the 1st" in f for f in facts)
                    and len(c["state"].get("rules") or []) == 1
                    and b["tool"] == "rules.blocked"), "correction+rule"
        def proactive():
            chat(f"add task: morning {nonce}", sid["a"])
            w = chat("run my morning now", sid["a"])
            td = w["state"].get("today") or {}
            conn = td.get("connector") or {}
            # Repeat runs: a prior fresh call legitimately flips
            # fresh_call_proven true — honest iff the timestamp
            # agrees (false+no fresh_at, or true+fresh_at).
            honest = ((conn.get("fresh_call_proven") is False
                       and not conn.get("fresh_at"))
                      or (conn.get("fresh_call_proven") is True
                          and bool(conn.get("fresh_at"))))
            if not health.get("model_key"):
                honest = honest and "fallback" in (td.get("brain") or {}).get("mode", "")
            return (w["tool"] == "proactive.wake"
                    and "Next move" in w["reply"]
                    and (td.get("proactive") or {}).get("wakes", 0) >= 1
                    and honest), "proactive wake honest"

        def toolbirth():
            b = chat("birth a tool that flags stale repos", sid["a"])
            tools = b["state"].get("tools") or []
            slug = tools[0]["slug"] if tools else ""
            dup = chat("birth a tool that flags stale repos", sid["a"])
            r = chat(f"run tool {slug}", sid["a"]) if slug else {}
            sec = chat("birth a tool that flags stale repos "
                       "secret walksecret" + nonce, sid["a"])
            u = chat("undo tool", sid["a"])
            gone = not (u["state"].get("tools") or [])
            b2 = chat("birth a tool that flags stale repos", sid["a"])
            d = chat(f"delete tool {slug}", sid["a"]) if slug else {}
            b3 = chat("birth a tool that flags stale repos", sid["a"])
            checks = {
                "birth": b["tool"] == "tool.birth",
                "slug": slug == "repo_health_30d",
                "test_pass": bool(tools) and tools[0]["test"] == "PASS",
                "fresh": "data: connector_fresh" in b["reply"],
                "no_fixture": "mock_fixture" not in b["reply"]
                and "connector_unavailable_fixture" not in b["reply"],
                "dup": "Already born" in dup["reply"]
                and len(dup["state"].get("tools") or []) == 1,
                "run": r.get("tool") == "tool.run"
                and "data: connector_fresh" in r.get("reply", ""),
                "secret": sec["tool"] == "memory.refused-secret"
                and "walksecret" not in sec["reply"]
                + json.dumps(sec["state"]),
                "undo_gone": gone,
                "reborn": len(b2["state"].get("tools") or []) == 1,
                "delete": "Deleted repo_health_30d" in d.get("reply", ""),
                "reborn2": len(b3["state"].get("tools") or []) == 1}
            return all(checks.values()), \
                "toolbirth " + ",".join(
                    k for k, v in checks.items() if not v) \
                or "tool born fresh, dup, run, secret, undo, delete"
        def proof():
            d = chat("show proof", sid["a"])
            pf = d["state"].get("proof") or {}
            t = chat("tamper test", sid["a"])
            api = _call(opener, "POST", base + "/api/proof",
                        {"session": sid["a"]})
            payload = json.dumps(api)
            nonlocal walk_blockers
            blockers = pf.get("blockers") or []
            walk_blockers = [b for b in blockers if isinstance(b, str)]
            _brain = pf.get("brain") or {}
            _meas = _brain.get("measurement") or {}
            honest = (("brain_not_live" in blockers)
                      == (not _brain.get("live"))
                      and ("brain_fallback_not_proven" in blockers)
                      == bool(_brain.get("live")
                              and not _meas.get("fallback_proven")))
            return (d["tool"] == "proof.drawer"
                    and pf.get("version") == "proof-drawer-v1"
                    and (pf.get("receipts") or {}).get("chain_valid") is True
                    and (pf.get("receipts") or {}).get("pruned_gaps") == 0
                    and (pf.get("receipts") or {}).get("legacy_unscoped") == 0
                    and (pf.get("build") or {}).get("build_sha") == expected
                    and pf.get("mock") is False
                    and pf.get("demo_ready") == (not blockers)
                    and honest
                    and (pf.get("keys") or {}).get("values_shown") is False
                    and "CANARY-OWNER-ONLY" not in payload
                    and "caught=True" in t["reply"]
                    and (api.get("tamper_demo") or {}).get("caught") is True
                    and ((api.get("tamper_demo") or {}).get("own_latest")
                         or {}).get("original_valid") is True
                    and (api.get("proof") or {}).get("version")
                        == "proof-drawer-v1"), \
                   "proof drawer chain+tamper+blockers honest"
        def contradict():
            d = chat("what do you know about me?")
            g = _call(opener, "GET", base + "/api/state?session=judge123")
            return (name not in d["reply"] and nonce not in d["reply"]
                    and city2 not in d["reply"]
                    and name not in json.dumps(g)
                    and not (d["state"].get("tools") or [])
                    and "repo_health_30d" not in json.dumps(g)), \
                   "contradictory + guessable guest isolated"
        def secret():
            d = chat("remember that my api_key = walksecret" + nonce, sid["a"])
            return (d["tool"] == "memory.refused-secret"
                    and "walksecret" not in d["reply"] + json.dumps(d["state"])), \
                   "secret refused, no echo"
        def automation_auth():
            before = _call(opener, "GET",
                           base + "/api/state?session=" + sid["a"])
            wakes = (before.get("today") or {}).get("proactive", {}).get("wakes", 0)
            code, err = None, ""
            try:
                d = _call(opener, "POST", base + "/api/automation/wake",
                          {"nonce": "walk-unauth-" + nonce})
                code, err = 200, d.get("error", "")
            except urllib.error.HTTPError as e:
                code = e.code
                try: err = json.loads(e.read().decode()).get("error", "")
                except Exception: err = ""
            after = _call(opener, "GET",
                          base + "/api/state?session=" + sid["a"])
            wakes2 = (after.get("today") or {}).get("proactive", {}).get("wakes", 0)
            pf = after.get("proof") or {}
            return (code in (401, 503)
                    and err in ("automation_unauthorized",
                                "automation_not_configured")
                    and wakes == wakes2
                    and (pf.get("automation") or {}).get("version")
                        == "automation-wake-v1"
                    and ((pf.get("brain") or {}).get("contract") or {})
                        .get("version") == "brain-seam-contract-v1"
                    and ((pf.get("brain") or {}).get("live") is True)
                    == ("brain_not_live" not in (pf.get("blockers")
                                                 or []))), \
                   f"automation unauth refused code={code} err={err}"
        def forget():
            d = chat(f"forget {nonce}", sid["a"])
            r = chat("what do you know about me?", sid["a"])
            d2 = chat("forget my city", sid["a"])
            w = chat("who am i", sid["a"])
            st = _call(opener, "GET", base + "/api/state?session=" + sid["a"])
            payload = json.dumps(st)
            e = chat("forget everything about me", sid["a"])
            st2 = _call(opener, "GET",
                        base + "/api/state?session=" + sid["a"])
            payload2 = json.dumps(st2)
            return ("Forgotten" in d["reply"] and "walk marker" not in r["reply"]
                    and "Forgotten" in e["reply"]
                    and nonce not in payload2 and name not in payload2
                    and not (st2.get("rules") or [])
                    and "repo_health_30d" not in payload2
                    and not (st2.get("tools") or [])
                    and "Forgotten" in d2["reply"] and city2 not in w["reply"]
                    and "walk marker" not in payload and city1 not in payload
                    and city2 not in payload), \
                   "forget fact+city absent from state/chat/history"
        def judge_reset():
            d = chat("judge run")
            sid["j"] = d["state"]["session"]
            jr = d["state"].get("judge_run") or {}
            seed = d["state"].get("seed") or {}
            chat(f"my name is Judge{nonce}", sid["j"])
            chat(f"add task: judge {nonce}", sid["j"])
            single = chat("reset my demo confirm", sid["j"])
            ask = chat("reset my demo", sid["j"])
            still = _call(opener, "GET",
                          base + "/api/state?session=" + sid["j"])
            done = chat("reset my demo confirm", sid["j"])
            st = _call(opener, "GET",
                       base + "/api/state?session=" + sid["j"])
            payload = json.dumps(st)
            return (d["tool"] == "judge.run"
                    and jr.get("version") == "judge-run-v1"
                    and jr.get("progress") == "0/5"
                    and seed.get("data_seeded") is False
                    and seed.get("wallet_untouched_seed") is True
                    and single["tool"] == "demo.reset.confirm-required"
                    and ask["tool"] == "demo.reset.confirm-required"
                    and nonce in json.dumps(still)
                    and done["tool"] == "demo.reset"
                    and nonce not in payload
                    and not (st.get("tasks") or [])
                    and (st.get("judge_run") or {}).get("progress")
                        == "0/5"
                    and st.get("wallet") == 2500), \
                   "judge first-run 0/5 seed honest, reset confirm-gated guest purge"
        for label, fn in [("teach", teach), ("reload", reload_),
                          ("supersede", supersede), ("why", why),
                          ("execution", execution),
                          ("correction", correction),
                          ("proactive", proactive),
                          ("toolbirth", toolbirth), ("proof", proof),
                          ("contradict", contradict), ("secret", secret),
                          ("automation_auth", automation_auth),
                          ("forget", forget),
                          ("judge_reset", judge_reset)]:
            beat(label, fn)
    verdict = ("unreachable" if unreachable else
               "blocked_build_stamp" if not gate else
               "pass" if all(b["pass"] for b in beats) else "fail")
    receipt = {"schema": "devon-live-walk/1",
               "at": datetime.datetime.now(datetime.timezone.utc)
                     .strftime("%Y-%m-%dT%H:%M:%SZ"),
               "base": base, "expected_build": expected,
               "health": {k: health.get(k) for k in
                          ("ok", "mock", "build_sha", "build_exact",
                           "connector", "model_key", "memory", "day", "proof", "brain",
                           "automation", "automation_configured", "brain_contract")},
               "beats": beats, "verdict": verdict,
               "demo_blockers": walk_blockers,
               "demo_ready": verdict == "pass" and not walk_blockers,
               "local_proven": verdict == "pass"
               and _is_local(parts.hostname),
               "live_proven": verdict == "pass"
               and parts.hostname == "devon-canary-camdj.sprites.app"}
    receipt["receipt_sha256"] = hashlib.sha256(json.dumps(
        receipt, sort_keys=True).encode()).hexdigest()
    return receipt

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="https://devon-canary-camdj.sprites.app")
    ap.add_argument("--expected-build", required=True,
                    help="full-40 main head the Sprite must be running")
    ap.add_argument("--receipt", help="write receipt JSON here")
    a = ap.parse_args(argv)
    try: receipt = run_walk(a.base, a.expected_build)
    except ValueError as e:
        print(str(e), file=sys.stderr); return 2
    text = json.dumps(receipt, indent=2)
    if a.receipt:
        with open(a.receipt, "w", encoding="utf-8") as f: f.write(text + "\n")
    print(text)
    return {"pass": 0, "fail": 1, "unreachable": 1, "blocked_build_stamp": 3}[receipt["verdict"]]

if __name__ == "__main__":
    raise SystemExit(main())
