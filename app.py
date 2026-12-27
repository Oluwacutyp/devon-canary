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

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Devon on Sprite — composition with proof</title>
<style>
*{box-sizing:border-box}body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#070b18;color:#eef1ff;margin:0}
.wrap{max-width:980px;margin:0 auto;padding:36px 20px 60px}
h1{font-size:clamp(28px,5vw,44px);margin:0 0 8px;letter-spacing:-.02em}
.sub{color:#aab3d6;font-size:17px;line-height:1.5;margin:0 0 24px}
.bar{display:flex;gap:10px;flex-wrap:wrap;background:#101736;border:1px solid #26306b;padding:14px;border-radius:16px}
input{flex:1 1 340px}input,select,button{font-size:16px;padding:12px 14px;border-radius:10px;border:1px solid #33408a;background:#0b1130;color:#fff}
button{background:#6c5cff;border:0;font-weight:700;cursor:pointer;padding:12px 26px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px;margin-top:18px}
.card{background:#101736;border:1px solid #26306b;border-radius:16px;padding:18px}
.card h2{font-size:14px;text-transform:uppercase;letter-spacing:.12em;color:#8fa0ff;margin:0 0 14px}
.step{display:flex;gap:12px;align-items:flex-start;padding:10px 0;border-bottom:1px solid #1d2760}
.step:last-child{border:0}.num{background:#6c5cff;color:#fff;width:28px;height:28px;border-radius:50%;display:grid;place-items:center;font-weight:700;flex:none}
.mono{font-family:ui-monospace,Menlo,monospace}.muted{color:#9aa6d8;font-size:14px}
.repo{padding:12px 0;border-bottom:1px solid #1d2760}.repo:last-child{border:0}
.repo b{font-size:17px}.pill{display:inline-block;padding:2px 9px;border-radius:99px;font-size:12px;font-weight:700}
.ok{background:#123f2a;color:#4ade80}.priv{background:#3f2a12;color:#fbbf24}.pub{background:#12314f;color:#7dd3fc}
.tl{border-left:2px solid #33408a;margin-left:8px;padding-left:20px}
.rec{position:relative;padding:10px 0}.rec:before{content:"";position:absolute;left:-27px;top:16px;width:12px;height:12px;border-radius:50%;background:#4ade80}
.hash{font-family:ui-monospace,monospace;font-size:12px;color:#8fa0ff;word-break:break-all}
.big{font-size:26px;font-weight:800}.pass{color:#4ade80}.fail{color:#f87171}
details{margin-top:18px;background:#0b1130;border:1px solid #26306b;border-radius:16px;padding:16px}
pre{overflow:auto;font-size:12px;color:#c7cdf5}
#status{margin:14px 2px;color:#aab3d6}
</style></head><body><div class="wrap">
<h1>Devon — composition with proof</h1>
<p class="sub">Messy request &rarr; Devon composes registry tools live &rarr; Sprites GitHub connector executes (the Sprite never sees the credential) &rarr; receipt-hash chain + audience canary.</p>
<div class="bar">
<input id="q" value="yo what repos am I building, any open issues? prove it, what do you remember about me">
<select id="a"><option value="public">public audience</option><option value="owner">owner audience</option></select>
<button onclick="go()">Run</button></div>
<div id="status">Running live…</div>
<div id="out"></div>
<details><summary>Raw JSON receipt</summary><pre id="raw"></pre></details>
</div>
<script>
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
async function go(){
 document.getElementById('status').textContent='Composing and executing live…';
 try{
  const r=await fetch('/api/run',{method:'POST',headers:{'content-type':'application/json'},
   body:JSON.stringify({request:q.value,audience:a.value})});
  const d=await r.json(); if(d.error) throw new Error(d.error);
  const res=d.results||{}, repos=res['github.repos']||[], issues=res['github.issues']||[];
  const user=res['github.user']||{}, mem=res['memory.recall']||{};
  const steps=d.plan.map((t,i)=>`<div class="step"><div class="num">${i+1}</div><div><b class="mono">${esc(t)}</b><div class="muted">${d.receipts[i]?d.receipts[i].ms+' ms · receipt sealed':'queued'}</div></div></div>`).join('');
  const cards=repos.map(x=>`<div class="repo"><b>${esc(x.full_name)}</b> <span class="pill ${x.private?'priv':'pub'}">${x.private?'private':'public'}</span><div class="muted">updated ${esc((x.updated_at||'').slice(0,10))}</div></div>`).join('')||'<p class="muted">No repos returned.</p>';
  const chain=d.receipts.map(x=>`<div class="rec"><b class="mono">${esc(x.tool)}</b> <span class="muted">${x.ms} ms</span><div class="hash">${esc(x.hash.slice(0,32))}…</div><div class="muted">prev ${esc(String(x.prev).slice(0,16))}…</div></div>`).join('');
  const can=d.canary||{}, ver=d.verification||{};
  out.innerHTML=`<div class="grid">
   <section class="card"><h2>Composed plan</h2>${steps}</section>
   <section class="card"><h2>GitHub — ${esc(user.login||'')}</h2><p class="muted">${user.public_repos??''} public repos · ${issues.length} open issues on top repo</p>${cards}</section>
   <section class="card"><h2>Verification</h2>
     <p class="big ${ver.chain_valid?'pass':'fail'}">${ver.chain_valid?'Chain valid ✓':'Chain invalid ✗'}</p>
     <p><span class="pill ok">${ver.tools_executed} tools executed</span> <span class="pill pub">${esc(ver.connector)}</span> <span class="pill ${d.mock?'priv':'ok'}">${d.mock?'MOCK':'live · mock=false'}</span></p>
     <p class="muted">Chain head</p><p class="hash">${esc(d.chain_head)}</p></section>
   <section class="card"><h2>Audience canary</h2>
     <p class="big ${can.pass?'pass':'fail'}">${can.pass?'Pass ✓':'Fail ✗'}</p>
     <p class="muted">Audience: <b>${esc(can.audience)}</b> · private canary ${can.canary_present?'present':'absent'} (expected ${can.expected?'present':'absent'})</p>
     ${(mem.memories||[]).map(m=>`<p>• ${esc(m)}</p>`).join('')}</section>
  </div>
  <section class="card" style="margin-top:16px"><h2>Receipt chain timeline</h2><div class="tl">${chain}</div></section>`;
  raw.textContent=JSON.stringify(d,null,2);
  status.textContent='Done — executed live through the Sprites GitHub connector.';
 }catch(e){status.textContent='Failed: '+e.message}
}
go();
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code); self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(b))); self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.path == "/": self._send(200, HTML, "text/html; charset=utf-8")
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
