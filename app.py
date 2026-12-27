#!/usr/bin/env python3
"""Devon composition-with-proof on a Fly Sprite.

Messy request -> Devon composes registry tools -> Sprites GitHub connector
executes (gateway attaches credential; sprite never sees it) -> receipt-hash
chain + verification panel + audience-scoped memory canary.
Stdlib only. Mock mode only when DEVON_MOCK=1, labelled in every output.
"""
import hashlib, json, os, subprocess, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MOCK = os.environ.get("DEVON_MOCK") == "1"
CANARY = "CANARY-OWNER-ONLY-7f3a"  # seeded private memory, owner audience only
MEMORY = {"owner": [CANARY, "owner prefers proof over claims"],
          "public": ["public: Devon composes tools with receipts"]}

REGISTRY = {
    "github.user":   {"path": "/user", "desc": "authenticated GitHub user"},
    "github.repos":  {"path": "/user/repos?sort=updated&per_page=5", "desc": "recent repos"},
    "github.issues": {"path": "/repos/{owner}/{repo}/issues?per_page=5&state=open", "desc": "open issues"},
    "memory.recall": {"path": None, "desc": "audience-scoped memory recall"},
    "proof.verify":  {"path": None, "desc": "verify receipt hash chain"},
}

def h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()

_gateway = None
def gateway():
    global _gateway
    if _gateway: return _gateway
    if os.environ.get("GITHUB_GATEWAY"):
        _gateway = os.environ["GITHUB_GATEWAY"]; return _gateway
    out = subprocess.run(["sprite-env", "connectors", "find", "github"],
                         capture_output=True, text=True, timeout=30)
    d = json.loads(out.stdout)
    if d.get("match") != "connected":
        raise RuntimeError(f"github connector not connected: {d.get('match')}")
    _gateway = d["connector"]["gateway_base_url"]
    return _gateway

def gh(path):
    if MOCK:
        return {"mock": True, "path": path,
                "login": "Oluwacutyp"} if path == "/user" else \
               [{"full_name": "Oluwacutyp/nomorals-2.0", "mock": True}] if "repos" in path else \
               [{"title": "mock issue", "number": 1, "mock": True}]
    req = urllib.request.Request(gateway() + path,
                                 headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": "devon-canary"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

def compose(request):
    """Messy NL -> ordered registry plan. Sequence, not simultaneity."""
    q = request.lower(); plan = []
    if any(w in q for w in ("who", "user", "account", "me")): plan.append("github.user")
    if any(w in q for w in ("repo", "project", "code", "building")): plan.append("github.repos")
    if any(w in q for w in ("issue", "bug", "broken", "todo")): plan.append("github.issues")
    if any(w in q for w in ("remember", "memory", "know about")): plan.append("memory.recall")
    if not plan: plan = ["github.user", "github.repos"]
    if "github.issues" in plan and "github.repos" not in plan:
        plan.insert(plan.index("github.issues"), "github.repos")
    plan.append("proof.verify")
    return plan

def run(request, audience="public"):
    plan = compose(request); receipts = []; prev = "GENESIS"; results = {}
    ctx = {}
    for i, tool in enumerate(plan):
        t0 = time.time()
        if tool == "proof.verify":
            ok = all(receipts[j]["hash"] == h({k: receipts[j][k] for k in
                     ("step","tool","input_hash","output_hash","prev")})
                     for j in range(len(receipts)))
            out = {"chain_valid": ok, "receipts": len(receipts)}
        elif tool == "memory.recall":
            out = {"audience": audience, "memories": MEMORY.get(audience, [])}
        elif tool == "github.issues":
            full = ctx.get("top_repo", "Oluwacutyp/nomorals-2.0")
            owner, repo = full.split("/", 1)
            data = gh(REGISTRY[tool]["path"].format(owner=owner, repo=repo))
            out = [{"number": x.get("number"), "title": x.get("title")} for x in data
                   if "pull_request" not in x]
        elif tool == "github.repos":
            data = gh(REGISTRY[tool]["path"])
            out = [{"full_name": x.get("full_name"), "updated_at": x.get("updated_at"),
                    "private": x.get("private")} for x in data]
            if out: ctx["top_repo"] = out[0]["full_name"]
        else:
            data = gh(REGISTRY[tool]["path"])
            out = {"login": data.get("login"), "public_repos": data.get("public_repos")}
        rec = {"step": i, "tool": tool, "input_hash": h({"request": request, "tool": tool}),
               "output_hash": h(out), "prev": prev,
               "ms": round((time.time() - t0) * 1000)}
        rec["hash"] = h({k: rec[k] for k in ("step","tool","input_hash","output_hash","prev")})
        prev = rec["hash"]; receipts.append(rec); results[tool] = out
    blob = json.dumps(results)
    canary = {"audience": audience, "canary_present": CANARY in blob,
              "expected": audience == "owner",
              "pass": (CANARY in blob) == (audience == "owner" and "memory.recall" in plan)}
    return {"request": request, "audience": audience, "mock": MOCK,
            "plan": plan, "results": results, "receipts": receipts,
            "chain_head": prev, "canary": canary,
            "verification": {"chain_valid": results["proof.verify"]["chain_valid"],
                             "tools_executed": len(plan),
                             "connector": "sprites-github-gateway" if not MOCK else "MOCK"}}

HTML = """<!doctype html><title>Devon on Sprite — composition with proof</title>
<style>body{font-family:system-ui;background:#0b1020;color:#e8ecff;max-width:860px;margin:40px auto;padding:0 20px}
input,select,button{font-size:16px;padding:10px;border-radius:8px}input{width:55%}
button{background:#6c5cff;color:#fff;border:0}pre{background:#141a33;padding:16px;border-radius:12px;overflow:auto}
.badge{background:#1d7a4f;padding:2px 8px;border-radius:99px}</style>
<h1>🥷 Devon — composition with proof</h1>
<p>Messy request → Devon composes registry tools live → Sprites GitHub connector
executes (sprite never sees the credential) → receipt-hash chain + canary.</p>
<input id=q value="yo what repos am I building, any open issues? prove it, what do you remember about me">
<select id=a><option>public</option><option>owner</option></select>
<button onclick=go()>Run</button> <span id=s></span><pre id=o>…</pre>
<script>async function go(){s.textContent='running…';
let r=await fetch('/api/run',{method:'POST',headers:{'content-type':'application/json'},
body:JSON.stringify({request:q.value,audience:a.value})});let d=await r.json();
s.innerHTML=d.verification.chain_valid?'<span class=badge>chain ✓</span>':'chain ✗';
o.textContent=JSON.stringify(d,null,2)}go()</script>"""

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code); self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(b))); self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.path == "/": self._send(200, HTML, "text/html")
        elif self.path == "/api/health":
            self._send(200, json.dumps({"ok": True, "mock": MOCK,
                       "sprite": os.environ.get("SPRITE_NAME", "local")}))
        elif self.path.startswith("/api/rehearse"):
            try: self._send(200, json.dumps(run(
                "yo what repos am I building, any open issues? prove it, "
                "what do you remember about me", "public")))
            except Exception as e: self._send(502, json.dumps({"error": str(e)}))
        else: self._send(404, json.dumps({"error": "not found"}))
    def do_POST(self):
        if self.path != "/api/run": return self._send(404, '{"error":"not found"}')
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
            self._send(200, json.dumps(run(d.get("request", ""),
                                           d.get("audience", "public"))))
        except Exception as e:
            self._send(502, json.dumps({"error": str(e)}))
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"devon-canary on :{port} mock={MOCK}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
