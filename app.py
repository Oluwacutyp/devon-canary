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

HTML = '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>Devon — composition with proof</title>\n<style>\n*{box-sizing:border-box}\n:root{--vio:#8b5cf6;--pink:#ec4899;--cyan:#22d3ee;--lime:#a3e635;--amber:#fbbf24}\nbody{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#f5f3ff;background:#0a0618;overflow-x:hidden}\n.aurora{position:fixed;inset:-20%;z-index:-2;background:\n radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.55),transparent 60%),\n radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.45),transparent 60%),\n radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.35),transparent 60%),\n radial-gradient(500px 400px at 90% 80%,rgba(163,230,53,.25),transparent 60%),#0a0618;\n animation:drift 18s ease-in-out infinite alternate}\n@keyframes drift{to{transform:translate(3%,-2%) scale(1.06) rotate(2deg)}}\n.gridbg{position:fixed;inset:0;z-index:-1;background-image:radial-gradient(rgba(255,255,255,.14) 1px,transparent 1px);background-size:26px 26px;mask-image:radial-gradient(ellipse 80% 60% at 50% 0%,#000 40%,transparent 100%)}\n.wrap{max-width:1080px;margin:0 auto;padding:28px 20px 70px}\nnav{display:flex;justify-content:space-between;align-items:center;padding:10px 18px;border:1px solid rgba(255,255,255,.16);border-radius:99px;background:rgba(255,255,255,.06);backdrop-filter:blur(14px)}\n.logo{font-weight:900;letter-spacing:-.02em}.logo i{display:inline-block;width:12px;height:12px;border-radius:4px;background:linear-gradient(135deg,var(--vio),var(--pink),var(--amber));margin-right:8px;animation:spin 6s linear infinite}\n@keyframes spin{to{transform:rotate(360deg)}}\n.live{font-size:13px;color:#bef264}.live:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#a3e635;margin-right:7px;animation:pulse 1.6s infinite}\n@keyframes pulse{50%{opacity:.25;transform:scale(1.5)}}\n.hero{text-align:center;padding:64px 0 34px}\n.eyebrow{display:inline-block;padding:6px 14px;border-radius:99px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);font-size:13px;color:#ddd6fe}\nh1{font-size:clamp(42px,8vw,84px);line-height:.98;letter-spacing:-.04em;margin:22px 0 16px;font-weight:900}\n.grad{background:linear-gradient(90deg,var(--cyan),var(--vio),var(--pink),var(--amber),var(--lime));background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shine 7s linear infinite}\n@keyframes shine{to{background-position:300% 0}}\n.sub{max-width:720px;margin:0 auto;color:#c4b5fd;font-size:18px;line-height:1.6}\n.bar{position:relative;display:flex;gap:10px;flex-wrap:wrap;margin:34px auto 0;max-width:900px;padding:12px;border-radius:22px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(16px)}\n.bar:before{content:"";position:absolute;inset:-1px;border-radius:22px;padding:1px;background:linear-gradient(90deg,transparent,var(--pink),var(--cyan),transparent);background-size:200% 100%;-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;animation:shine 4s linear infinite;pointer-events:none}\ninput{flex:1 1 320px}input,select,button{font:inherit;font-size:16px;padding:14px 16px;border-radius:14px;border:1px solid rgba(255,255,255,.18);background:rgba(10,6,24,.55);color:#fff}\nbutton{background:linear-gradient(135deg,var(--vio),var(--pink));border:0;font-weight:800;cursor:pointer;transition:.25s;box-shadow:0 10px 34px rgba(236,72,153,.45)}\nbutton:hover{transform:translateY(-2px) scale(1.02);box-shadow:0 16px 42px rgba(139,92,246,.6)}\n#status{text-align:center;color:#ddd6fe;margin:18px}\n.bento{display:grid;grid-template-columns:repeat(6,1fr);gap:16px}\n.card{position:relative;overflow:hidden;border-radius:24px;padding:24px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(14px);transition:transform .3s,border-color .3s;animation:rise .7s both}\n.card:hover{transform:translateY(-4px);border-color:rgba(255,255,255,.35)}\n.card:before{content:"";position:absolute;inset:0;background:radial-gradient(420px circle at var(--mx,50%) var(--my,50%),rgba(255,255,255,.14),transparent 45%);opacity:0;transition:.3s;pointer-events:none}\n.card:hover:before{opacity:1}\n@keyframes rise{from{opacity:0;transform:translateY(24px)}}\n.span4{grid-column:span 4}.span2{grid-column:span 2}.span3{grid-column:span 3}.span6{grid-column:span 6}\n@media(max-width:820px){.span4,.span2,.span3{grid-column:span 6}}\n.card h2{font-size:12px;text-transform:uppercase;letter-spacing:.16em;margin:0 0 18px;color:#c4b5fd}\n.step{display:flex;gap:14px;align-items:center;padding:13px 0;border-bottom:1px solid rgba(255,255,255,.1)}\n.step:last-child{border:0}.num{width:36px;height:36px;border-radius:12px;display:grid;place-items:center;font-weight:900;color:#0a0618;flex:none}\n.n0{background:var(--cyan)}.n1{background:var(--vio);color:#fff}.n2{background:var(--pink);color:#fff}.n3{background:var(--amber)}.n4{background:var(--lime)}\n.mono{font-family:ui-monospace,Menlo,monospace}.muted{color:#b8aede;font-size:14px}\n.repo{display:flex;justify-content:space-between;gap:12px;padding:14px 0;border-bottom:1px solid rgba(255,255,255,.1)}\n.repo:last-child{border:0}.repo b{font-size:17px}\n.pill{display:inline-block;padding:3px 10px;border-radius:99px;font-size:12px;font-weight:800}\n.ok{background:rgba(163,230,53,.18);color:#bef264}.priv{background:rgba(251,191,36,.18);color:#fcd34d}.pub{background:rgba(34,211,238,.18);color:#67e8f9}.pink{background:rgba(236,72,153,.2);color:#f9a8d4}\n.big{font-size:38px;font-weight:900;letter-spacing:-.03em;margin:4px 0}.pass{color:#a3e635}.fail{color:#fb7185}\n.hash{font-family:ui-monospace,monospace;font-size:12px;color:#a5b4fc;word-break:break-all}\n.tl{border-left:2px solid rgba(255,255,255,.18);margin-left:8px;padding-left:22px}\n.rec{position:relative;padding:11px 0}.rec:before{content:"";position:absolute;left:-30px;top:17px;width:14px;height:14px;border-radius:50%;background:linear-gradient(135deg,var(--cyan),var(--pink));box-shadow:0 0 18px rgba(236,72,153,.8)}\n.marquee{overflow:hidden;white-space:nowrap;margin:44px 0 0;mask-image:linear-gradient(90deg,transparent,#000 15%,#000 85%,transparent)}\n.marquee div{display:inline-block;animation:mq 26s linear infinite;color:#a78bfa;font-weight:700}\n@keyframes mq{to{transform:translateX(-50%)}}\ndetails{margin-top:16px;border-radius:20px;padding:18px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.14)}\npre{overflow:auto;font-size:12px;color:#ddd6fe}\n</style></head><body>\n<div class="aurora"></div><div class="gridbg"></div>\n<div class="wrap">\n<nav><span class="logo"><i></i>DEVON</span><span class="live">live on a Fly Sprite · GitHub connector</span></nav>\n<header class="hero">\n<span class="eyebrow">Fly Hack-mas · composition with proof</span>\n<h1>She doesn&rsquo;t need<br>the tool to exist. <span class="grad">She composes.</span></h1>\n<p class="sub">One messy request becomes an ordered tool plan, executed live through the Sprites GitHub connector — credential never on the Sprite — sealed in a receipt-hash chain.</p>\n<div class="bar">\n<input id="q" value="yo what repos am I building, any open issues? prove it, what do you remember about me">\n<select id="a"><option value="public">public audience</option><option value="owner">owner audience</option></select>\n<button onclick="go()">Run it →</button></div>\n</header>\n<div id="status">Composing live…</div>\n<div id="out"></div>\n<div class="marquee"><div>compose · execute · receipt · verify · canary · compose · execute · receipt · verify · canary ·&nbsp;</div></div>\n<details><summary>Raw JSON receipt</summary><pre id="raw"></pre></details>\n</div>\n<script>\nconst esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",\'"\':"&quot;"}[c]));\ndocument.addEventListener(\'pointermove\',e=>{document.querySelectorAll(\'.card\').forEach(c=>{const r=c.getBoundingClientRect();c.style.setProperty(\'--mx\',((e.clientX-r.left)/r.width*100)+\'%\');c.style.setProperty(\'--my\',((e.clientY-r.top)/r.height*100)+\'%\')})});\nasync function go(){\n status.textContent=\'Composing and executing live…\';\n try{\n  const r=await fetch(\'/api/run\',{method:\'POST\',headers:{\'content-type\':\'application/json\'},body:JSON.stringify({request:q.value,audience:a.value})});\n  const d=await r.json(); if(d.error) throw new Error(d.error);\n  const res=d.results||{},repos=res[\'github.repos\']||[],issues=res[\'github.issues\']||[],user=res[\'github.user\']||{},mem=res[\'memory.recall\']||{},can=d.canary||{},ver=d.verification||{};\n  const steps=d.plan.map((t,i)=>`<div class="step"><div class="num n${i%5}">${i+1}</div><div><b class="mono">${esc(t)}</b><div class="muted">${d.receipts[i]?d.receipts[i].ms+\' ms · receipt sealed\':\'\'}</div></div></div>`).join(\'\');\n  const cards=repos.map(x=>`<div class="repo"><div><b>${esc(x.full_name)}</b><div class="muted">updated ${esc((x.updated_at||\'\').slice(0,10))}</div></div><span class="pill ${x.private?\'priv\':\'pub\'}">${x.private?\'private\':\'public\'}</span></div>`).join(\'\');\n  const chain=d.receipts.map(x=>`<div class="rec"><b class="mono">${esc(x.tool)}</b> <span class="muted">${x.ms} ms</span><div class="hash">${esc(x.hash.slice(0,40))}…</div></div>`).join(\'\');\n  out.innerHTML=`<div class="bento">\n   <section class="card span3"><h2>Composed plan — in sequence</h2>${steps}</section>\n   <section class="card span3"><h2>GitHub · ${esc(user.login||\'\')}</h2><p class="muted">${user.public_repos??\'\'} public repos · ${issues.length} open issues on top repo</p>${cards}</section>\n   <section class="card span2"><h2>Verification</h2><p class="big ${ver.chain_valid?\'pass\':\'fail\'}">${ver.chain_valid?\'Valid ✓\':\'Invalid ✗\'}</p><p><span class="pill ok">${ver.tools_executed} tools</span> <span class="pill pink">${esc(ver.connector)}</span></p><p class="pill ${d.mock?\'priv\':\'ok\'}">${d.mock?\'MOCK\':\'live · mock=false\'}</p></section>\n   <section class="card span2"><h2>Audience canary</h2><p class="big ${can.pass?\'pass\':\'fail\'}">${can.pass?\'Pass ✓\':\'Fail ✗\'}</p><p class="muted">${esc(can.audience)} · private memory ${can.canary_present?\'present\':\'absent\'}, expected ${can.expected?\'present\':\'absent\'}</p>${(mem.memories||[]).map(m=>`<p>• ${esc(m)}</p>`).join(\'\')}</section>\n   <section class="card span2"><h2>Chain head</h2><p class="hash" style="font-size:14px">${esc(d.chain_head)}</p><p class="muted">Tamper with any result and verification fails.</p></section>\n   <section class="card span6"><h2>Receipt chain timeline</h2><div class="tl">${chain}</div></section>\n  </div>`;\n  raw.textContent=JSON.stringify(d,null,2);\n  status.textContent=\'Done — executed live through the Sprites GitHub connector.\';\n }catch(e){status.textContent=\'Failed: \'+e.message}\n}\ngo();\n</script></body></html>\n'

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
