#!/usr/bin/env python3
"""Live-walk measurement harness for Devon on her Sprite.

Gate first: GET /api/health must carry build_sha == the expected full-40
head (build_exact) and mock=false, or the walk is BLOCKED and no chat
beat runs — landed is not live, and a prefix stamp proves nothing.
Then, as a fresh guest (never an owner key): teach -> reload -> supersede
-> why -> execution+undo -> correction+rule -> proactive -> tool-birth ->
contradictory guest -> secret refusal -> forget, asserting each
beat against the real URL and emitting a dated, hashed receipt.
Exit 0 pass, 1 fail, 3 blocked-by-build-stamp, 2 bad input.
"""
import argparse, datetime, hashlib, json, re, secrets, sys, time
import urllib.request, urllib.error, urllib.parse

def _call(opener, method, url, payload=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "content-type": "application/json", "user-agent": "devon-live-walk"})
    with opener(req, timeout=timeout) as r:
        return json.loads(r.read(1_000_001).decode("utf-8"))

def run_walk(base, expected_build, opener=None, nonce=None):
    if not re.fullmatch(r"[0-9a-fA-F]{40}", str(expected_build or "")):
        raise ValueError("bad_input:expected_build (full-40 required)")
    expected = expected_build.lower(); base = base.rstrip("/")
    parts = urllib.parse.urlsplit(base)
    if parts.scheme != "https" and parts.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("bad_input:base (https required)")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("bad_input:base (no credentials/query)")
    opener = opener or urllib.request.urlopen
    nonce = nonce or secrets.token_hex(4)
    name, city1, city2 = f"Walk{nonce}", f"Alpha{nonce}", f"Beta{nonce}"
    fact = f"my walk marker is {nonce}"
    beats = []
    def beat(label, fn):
        t0 = time.monotonic()
        try: ok, detail = fn()
        except Exception as e: ok, detail = False, type(e).__name__
        beats.append({"beat": label, "pass": bool(ok), "detail": str(detail)[:160],
                      "ms": round((time.monotonic() - t0) * 1000)})
        return ok
    health = {}
    try: health = _call(opener, "GET", base + "/api/health")
    except Exception as e: health = {"error": type(e).__name__}
    gate = (health.get("build_sha") == expected
            and health.get("build_stamp") == "configured"
            and health.get("build_exact") is True
            and health.get("mock") is False and health.get("ok") is True
            and health.get("day") == "today-board-v2-toolbirth")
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
            honest = ((td.get("connector") or {}).get(
                        "fresh_call_proven") is False)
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
            return (b["tool"] == "tool.birth" and slug == "repo_health_30d"
                    and tools[0]["test"] == "PASS"
                    and "data: connector_fresh" in b["reply"]
                    and "mock_fixture" not in b["reply"]
                    and "connector_unavailable_fixture" not in b["reply"]
                    and "Already born" in dup["reply"]
                    and len(dup["state"].get("tools") or []) == 1
                    and r.get("tool") == "tool.run"
                    and "Ran repo_health_30d" in r.get("reply", "")
                    and "data: connector_fresh" in r.get("reply", "")
                    and sec["tool"] == "memory.refused-secret"
                    and "walksecret" not in sec["reply"] + json.dumps(sec["state"])
                    and gone
                    and len(b2["state"].get("tools") or []) == 1
                    and "Deleted repo_health_30d" in d.get("reply", "")
                    and len(b3["state"].get("tools") or []) == 1), \
                   "tool born fresh, dup, run fresh, secret refused, undo, delete, reborn"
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
                    and "never comment" not in payload2
                    and "repo_health_30d" not in payload2
                    and not (st2.get("tools") or [])
                    and "Forgotten" in d2["reply"] and city2 not in w["reply"]
                    and "walk marker" not in payload and city1 not in payload
                    and city2 not in payload), \
                   "forget fact+city absent from state/chat/history"
        for label, fn in [("teach", teach), ("reload", reload_),
                          ("supersede", supersede), ("why", why),
                          ("execution", execution),
                          ("correction", correction),
                          ("proactive", proactive),
                          ("toolbirth", toolbirth),
                          ("contradict", contradict), ("secret", secret),
                          ("forget", forget)]:
            beat(label, fn)
    verdict = ("blocked_build_stamp" if not gate else
               "pass" if all(b["pass"] for b in beats) else "fail")
    receipt = {"schema": "devon-live-walk/1",
               "at": datetime.datetime.now(datetime.timezone.utc)
                     .strftime("%Y-%m-%dT%H:%M:%SZ"),
               "base": base, "expected_build": expected,
               "health": {k: health.get(k) for k in
                          ("ok", "mock", "build_sha", "build_exact",
                           "connector", "model_key", "memory", "day", "brain")},
               "beats": beats, "verdict": verdict,
               "live_proven": verdict == "pass"}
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
    return {"pass": 0, "fail": 1, "blocked_build_stamp": 3}[receipt["verdict"]]

if __name__ == "__main__":
    raise SystemExit(main())
