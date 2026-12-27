#!/usr/bin/env python3
"""Devon composition-with-proof on a Fly Sprite.

Messy request -> Devon composes registry tools -> Sprites GitHub connector
executes (gateway attaches credential; sprite never sees it) -> receipt-hash
chain + verification panel + audience-scoped memory canary.
Stdlib only. Mock mode only when DEVON_MOCK=1, labelled in every output.

Security notes (audit 2026-12-26):
- "owner" audience is NOT client-asserted: it requires the DEVON_OWNER_KEY
  env secret sent as X-Devon-Owner-Key. Without it an owner request runs as
  public (owner_locked=true), the canary stays absent and private repos are
  filtered out. The canary value itself comes from DEVON_CANARY or is
  generated per boot; it is never in source or client code.
- Receipts bind the actual results (output_hash recomputed on verify),
  include ms, link prev->hash sequentially, and the bundle is HMAC-signed
  (DEVON_RECEIPT_KEY or per-boot ephemeral key). POST /api/verify re-checks
  a bundle: flipping any result/receipt fails. Unkeyed hashes alone would
  be reforgeable, so authenticity rests on the HMAC, not the chain alone.
- All output is UTF-8 with explicit charset; lone surrogates/control chars
  in input are rejected cleanly instead of 502 mojibake.
"""
import hashlib, hmac, json, os, re, secrets, subprocess, threading, time
import urllib.request, urllib.error, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MOCK = os.environ.get("DEVON_MOCK") == "1"
def _owner_key():
    if os.environ.get("DEVON_OWNER_KEY"): return os.environ["DEVON_OWNER_KEY"]
    try:
        with open(os.path.expanduser("~/.devon_owner_key")) as f: return f.read().strip()
    except OSError: return ""
OWNER_KEY = _owner_key()
CANARY = os.environ.get("DEVON_CANARY") or "CANARY-OWNER-ONLY-" + secrets.token_hex(8)
_RECEIPT_KEY = (os.environ.get("DEVON_RECEIPT_KEY") or secrets.token_hex(32)).encode()
MEMORY = {"owner": [CANARY, "owner prefers proof over claims"],
          "public": ["public: Devon composes tools with receipts"]}
MAX_BODY = 16384
MAX_REQUEST = 2000

REGISTRY = {
    "github.user":   {"path": "/user", "desc": "authenticated GitHub user"},
    "github.repos":  {"path": "/user/repos?sort=updated&per_page=5", "desc": "recent repos"},
    "github.issues": {"path": "/repos/{owner}/{repo}/issues?per_page=5&state=open", "desc": "open issues"},
    "memory.recall": {"path": None, "desc": "audience-scoped memory recall"},
    "proof.verify":  {"path": None, "desc": "verify receipt hash chain"},
}

def canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), default=str)

def h(obj):
    return hashlib.sha256(canon(obj).encode("utf-8")).hexdigest()

def sign(core):
    return hmac.new(_RECEIPT_KEY, canon(core).encode("utf-8"),
                    hashlib.sha256).hexdigest()

_gateway = None
_gateway_lock = threading.Lock()
def gateway():
    global _gateway
    if _gateway: return _gateway
    with _gateway_lock:
        if _gateway: return _gateway
        url = os.environ.get("GITHUB_GATEWAY", "")
        if not url:
            out = subprocess.run(["sprite-env", "connectors", "find", "github"],
                                 capture_output=True, text=True, timeout=15)
            d = json.loads(out.stdout)
            if d.get("match") != "connected":
                raise RuntimeError("connector not connected")
            url = d["connector"]["gateway_base_url"]
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise RuntimeError("connector gateway invalid")
        _gateway = url.rstrip("/")
        return _gateway

def gh(path):
    if MOCK:
        return {"mock": True, "path": path,
                "login": "Oluwacutyp", "public_repos": 13} if path == "/user" else \
               [{"full_name": "Oluwacutyp/nomorals-2.0", "mock": True,
                 "private": False, "updated_at": "2026-12-26T00:00:00Z"},
                {"full_name": "Oluwacutyp/mock-private", "mock": True,
                 "private": True, "updated_at": "2026-12-26T00:00:00Z"}] \
               if "repos" in path and "/issues" not in path else \
               [{"title": "mock issue", "number": 1, "mock": True}]
    req = urllib.request.Request(gateway() + path,
                                 headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": "devon-canary"})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read(1_000_001)
    if len(raw) > 1_000_000:
        raise RuntimeError("connector response too large")
    return json.loads(raw.decode("utf-8"))

_INTENTS = [
    ("github.user", r"\b(who|user|account|me|my)\b"),
    ("github.repos", r"\b(repos?|projects?|code|building)\b"),
    ("github.issues", r"\b(issues?|bugs?|broken|todo)\b"),
    ("memory.recall", r"\b(remember|memory|know about me)\b"),
]
def compose(request):
    """Messy NL -> ordered registry plan. Sequence, not simultaneity."""
    q = request.lower()
    plan = [tool for tool, pat in _INTENTS if re.search(pat, q)]
    if not plan: plan = ["github.user", "github.repos"]
    if "github.issues" in plan and "github.repos" not in plan:
        plan.insert(plan.index("github.issues"), "github.repos")
    plan.append("proof.verify")
    return plan

def clean_request(request):
    if not isinstance(request, str):
        raise ValueError("request must be a string")
    request = request.strip()
    if not request or len(request) > MAX_REQUEST:
        raise ValueError(f"request must be 1-{MAX_REQUEST} characters")
    if any(0xD800 <= ord(c) <= 0xDFFF or (ord(c) < 32 and c not in "\n\t")
           for c in request):
        raise ValueError("request contains invalid characters")
    return request

def _receipt_core(rec):
    return {k: rec[k] for k in
            ("step", "tool", "input_hash", "output_hash", "prev", "ms")}

def verify_receipts(receipts, results, request):
    """Recompute every binding: inputs, actual outputs, linkage, hashes."""
    if not isinstance(receipts, list) or not isinstance(results, dict):
        return False
    prev = "GENESIS"
    for i, rec in enumerate(receipts):
        try:
            if rec["step"] != i or rec["prev"] != prev: return False
            if rec["input_hash"] != h({"request": request, "tool": rec["tool"]}):
                return False
            if rec["tool"] not in results: return False
            if rec["output_hash"] != h(results[rec["tool"]]): return False
            if rec["hash"] != h(_receipt_core(rec)): return False
        except (KeyError, TypeError):
            return False
        prev = rec["hash"]
    return True

def verify_bundle(bundle):
    """Full bundle check incl. HMAC signature. Returns (ok, reason)."""
    if not isinstance(bundle, dict):
        return False, "bundle must be an object"
    core = {k: bundle.get(k) for k in
            ("request", "audience", "effective_audience", "mock", "plan",
             "results", "receipts", "chain_head")}
    if not isinstance(core["plan"], list) or \
       [r.get("tool") for r in core["receipts"] or []] != core["plan"]:
        return False, "plan/receipt mismatch"
    if not verify_receipts(core["receipts"], core["results"], core["request"]):
        return False, "receipt chain does not bind results"
    if core["receipts"] and core["chain_head"] != core["receipts"][-1]["hash"]:
        return False, "chain_head mismatch"
    sig = bundle.get("signature", "")
    if not isinstance(sig, str) or not hmac.compare_digest(sig, sign(core)):
        return False, "signature invalid (tampered or foreign bundle)"
    return True, "chain binds results and signature valid"

def run(request, audience="public", owner_key=""):
    request = clean_request(request)
    if audience not in ("public", "owner"):
        raise ValueError("audience must be 'public' or 'owner'")
    authorized = bool(OWNER_KEY) and isinstance(owner_key, str) and \
        hmac.compare_digest(owner_key, OWNER_KEY)
    effective = "owner" if (audience == "owner" and authorized) else "public"
    plan = compose(request); receipts = []; prev = "GENESIS"; results = {}
    ctx = {}
    for i, tool in enumerate(plan):
        t0 = time.time()
        if tool == "proof.verify":
            ok = verify_receipts(receipts, results, request)
            out = {"chain_valid": ok, "receipts": len(receipts)}
        elif tool == "memory.recall":
            out = {"audience": effective, "memories": MEMORY[effective]}
        elif tool == "github.issues":
            full = ctx.get("top_repo", "Oluwacutyp/nomorals-2.0")
            owner, repo = full.split("/", 1)
            path = REGISTRY[tool]["path"].format(
                owner=urllib.parse.quote(owner, safe=""),
                repo=urllib.parse.quote(repo, safe=""))
            data = gh(path)
            if not isinstance(data, list): raise RuntimeError("bad connector data")
            out = [{"number": x.get("number"), "title": x.get("title")}
                   for x in data if isinstance(x, dict) and "pull_request" not in x]
        elif tool == "github.repos":
            data = gh(REGISTRY[tool]["path"])
            if not isinstance(data, list): raise RuntimeError("bad connector data")
            out = [{"full_name": x.get("full_name"),
                    "updated_at": x.get("updated_at"),
                    "private": bool(x.get("private"))}
                   for x in data if isinstance(x, dict)
                   and (authorized or not x.get("private"))]
            if out: ctx["top_repo"] = out[0]["full_name"]
        else:
            data = gh(REGISTRY[tool]["path"])
            if not isinstance(data, dict): raise RuntimeError("bad connector data")
            out = {"login": data.get("login"),
                   "public_repos": data.get("public_repos")}
        results[tool] = out
        rec = {"step": i, "tool": tool,
               "input_hash": h({"request": request, "tool": tool}),
               "output_hash": h(out), "prev": prev,
               "ms": round((time.time() - t0) * 1000)}
        rec["hash"] = h(_receipt_core(rec))
        prev = rec["hash"]; receipts.append(rec)
    memories = (results.get("memory.recall") or {}).get("memories", [])
    present = CANARY in memories
    expected = effective == "owner" and "memory.recall" in plan
    bundle = {"request": request, "audience": audience,
              "effective_audience": effective,
              "owner_locked": audience == "owner" and not authorized,
              "mock": MOCK, "plan": plan, "results": results,
              "receipts": receipts, "chain_head": prev,
              "canary": {"audience": effective, "canary_present": present,
                         "expected": expected, "pass": present == expected},
              "verification": {
                  "chain_valid": results["proof.verify"]["chain_valid"],
                  "tools_executed": len(plan),
                  "connector": "sprites-github-gateway" if not MOCK else "MOCK"}}
    core = {k: bundle[k] for k in
            ("request", "audience", "effective_audience", "mock", "plan",
             "results", "receipts", "chain_head")}
    bundle["signature"] = sign(core)
    return bundle

HTML = '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>Devon — composition with proof</title>\n<style>\n*{box-sizing:border-box}\n:root{--vio:#8b5cf6;--pink:#ec4899;--cyan:#22d3ee;--lime:#a3e635;--amber:#fbbf24}\nbody{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#f5f3ff;background:#0a0618;overflow-x:hidden}\n.aurora{position:fixed;inset:-20%;z-index:-2;background:\n radial-gradient(600px 400px at 15% 10%,rgba(139,92,246,.55),transparent 60%),\n radial-gradient(700px 500px at 85% 15%,rgba(236,72,153,.45),transparent 60%),\n radial-gradient(800px 600px at 50% 90%,rgba(34,211,238,.35),transparent 60%),\n radial-gradient(500px 400px at 90% 80%,rgba(163,230,53,.25),transparent 60%),#0a0618;\n animation:drift 18s ease-in-out infinite alternate}\n@keyframes drift{to{transform:translate(3%,-2%) scale(1.06) rotate(2deg)}}\n.gridbg{position:fixed;inset:0;z-index:-1;background-image:radial-gradient(rgba(255,255,255,.14) 1px,transparent 1px);background-size:26px 26px;mask-image:radial-gradient(ellipse 80% 60% at 50% 0%,#000 40%,transparent 100%)}\n.wrap{max-width:1080px;margin:0 auto;padding:28px 20px 70px}\nnav{display:flex;justify-content:space-between;align-items:center;padding:10px 18px;border:1px solid rgba(255,255,255,.16);border-radius:99px;background:rgba(255,255,255,.06);backdrop-filter:blur(14px)}\n.logo{font-weight:900;letter-spacing:-.02em}.logo i{display:inline-block;width:12px;height:12px;border-radius:4px;background:linear-gradient(135deg,var(--vio),var(--pink),var(--amber));margin-right:8px;animation:spin 6s linear infinite}\n@keyframes spin{to{transform:rotate(360deg)}}\n.live{font-size:13px;color:#bef264}.live:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#a3e635;margin-right:7px;animation:pulse 1.6s infinite}\n@keyframes pulse{50%{opacity:.25;transform:scale(1.5)}}\n.hero{text-align:center;padding:64px 0 34px}\n.eyebrow{display:inline-block;padding:6px 14px;border-radius:99px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);font-size:13px;color:#ddd6fe}\nh1{font-size:clamp(42px,8vw,84px);line-height:.98;letter-spacing:-.04em;margin:22px 0 16px;font-weight:900}\n.grad{background:linear-gradient(90deg,var(--cyan),var(--vio),var(--pink),var(--amber),var(--lime));background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shine 7s linear infinite}\n@keyframes shine{to{background-position:300% 0}}\n.sub{max-width:720px;margin:0 auto;color:#c4b5fd;font-size:18px;line-height:1.6}\n.bar{position:relative;display:flex;gap:10px;flex-wrap:wrap;margin:34px auto 0;max-width:900px;padding:12px;border-radius:22px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(16px)}\n.bar:before{content:"";position:absolute;inset:-1px;border-radius:22px;padding:1px;background:linear-gradient(90deg,transparent,var(--pink),var(--cyan),transparent);background-size:200% 100%;-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;animation:shine 4s linear infinite;pointer-events:none}\ninput{flex:1 1 320px}input,select,button{font:inherit;font-size:16px;padding:14px 16px;border-radius:14px;border:1px solid rgba(255,255,255,.18);background:rgba(10,6,24,.55);color:#fff}\nbutton{background:linear-gradient(135deg,var(--vio),var(--pink));border:0;font-weight:800;cursor:pointer;transition:.25s;box-shadow:0 10px 34px rgba(236,72,153,.45)}\nbutton:hover{transform:translateY(-2px) scale(1.02);box-shadow:0 16px 42px rgba(139,92,246,.6)}\n#status{text-align:center;color:#ddd6fe;margin:18px}\n.bento{display:grid;grid-template-columns:repeat(6,1fr);gap:16px}\n.card{position:relative;overflow:hidden;border-radius:24px;padding:24px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(14px);transition:transform .3s,border-color .3s;animation:rise .7s both}\n.card:hover{transform:translateY(-4px);border-color:rgba(255,255,255,.35)}\n.card:before{content:"";position:absolute;inset:0;background:radial-gradient(420px circle at var(--mx,50%) var(--my,50%),rgba(255,255,255,.14),transparent 45%);opacity:0;transition:.3s;pointer-events:none}\n.card:hover:before{opacity:1}\n@keyframes rise{from{opacity:0;transform:translateY(24px)}}\n.span4{grid-column:span 4}.span2{grid-column:span 2}.span3{grid-column:span 3}.span6{grid-column:span 6}\n@media(max-width:820px){.span4,.span2,.span3{grid-column:span 6}}\n.card h2{font-size:12px;text-transform:uppercase;letter-spacing:.16em;margin:0 0 18px;color:#c4b5fd}\n.step{display:flex;gap:14px;align-items:center;padding:13px 0;border-bottom:1px solid rgba(255,255,255,.1)}\n.step:last-child{border:0}.num{width:36px;height:36px;border-radius:12px;display:grid;place-items:center;font-weight:900;color:#0a0618;flex:none}\n.n0{background:var(--cyan)}.n1{background:var(--vio);color:#fff}.n2{background:var(--pink);color:#fff}.n3{background:var(--amber)}.n4{background:var(--lime)}\n.mono{font-family:ui-monospace,Menlo,monospace}.muted{color:#b8aede;font-size:14px}\n.repo{display:flex;justify-content:space-between;gap:12px;padding:14px 0;border-bottom:1px solid rgba(255,255,255,.1)}\n.repo:last-child{border:0}.repo b{font-size:17px}\n.pill{display:inline-block;padding:3px 10px;border-radius:99px;font-size:12px;font-weight:800}\n.ok{background:rgba(163,230,53,.18);color:#bef264}.priv{background:rgba(251,191,36,.18);color:#fcd34d}.pub{background:rgba(34,211,238,.18);color:#67e8f9}.pink{background:rgba(236,72,153,.2);color:#f9a8d4}\n.big{font-size:38px;font-weight:900;letter-spacing:-.03em;margin:4px 0}.pass{color:#a3e635}.fail{color:#fb7185}\n.hash{font-family:ui-monospace,monospace;font-size:12px;color:#a5b4fc;word-break:break-all}\n.tl{border-left:2px solid rgba(255,255,255,.18);margin-left:8px;padding-left:22px}\n.rec{position:relative;padding:11px 0}.rec:before{content:"";position:absolute;left:-30px;top:17px;width:14px;height:14px;border-radius:50%;background:linear-gradient(135deg,var(--cyan),var(--pink));box-shadow:0 0 18px rgba(236,72,153,.8)}\n.marquee{overflow:hidden;white-space:nowrap;margin:44px 0 0;mask-image:linear-gradient(90deg,transparent,#000 15%,#000 85%,transparent)}\n.marquee div{display:inline-block;animation:mq 26s linear infinite;color:#a78bfa;font-weight:700}\n@keyframes mq{to{transform:translateX(-50%)}}\ndetails{margin-top:16px;border-radius:20px;padding:18px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.14)}\npre{overflow:auto;font-size:12px;color:#ddd6fe}\n</style></head><body>\n<div class="aurora"></div><div class="gridbg"></div>\n<div class="wrap">\n<nav><span class="logo"><i></i>DEVON</span><span class="live">live on a Fly Sprite · GitHub connector</span></nav>\n<header class="hero">\n<span class="eyebrow">Fly Hack-mas · composition with proof</span>\n<h1>She doesn&rsquo;t need<br>the tool to exist. <span class="grad">She composes.</span></h1>\n<p class="sub">One messy request becomes an ordered tool plan, executed live through the Sprites GitHub connector — credential never on the Sprite — sealed in a receipt-hash chain.</p>\n<div class="bar">\n<input id="q" value="yo what repos am I building, any open issues? prove it, what do you remember about me">\n<select id="a"><option value="public">public audience</option><option value="owner">owner audience</option></select>\n<input id="k" type="password" placeholder="owner key (owner only)" autocomplete="off" style="flex:0 1 200px">\n<button id="runbtn" onclick="go()">Run it →</button></div>\n</header>\n<div id="status">Composing live…</div>\n<div id="out"></div>\n<div class="marquee"><div>compose · execute · receipt · verify · canary · compose · execute · receipt · verify · canary ·&nbsp;</div></div>\n<details><summary>Raw JSON receipt</summary><pre id="raw"></pre></details>\n</div>\n<script>\nconst esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",\'"\':"&quot;"}[c]));\ndocument.addEventListener(\'pointermove\',e=>{document.querySelectorAll(\'.card\').forEach(c=>{const r=c.getBoundingClientRect();c.style.setProperty(\'--mx\',((e.clientX-r.left)/r.width*100)+\'%\');c.style.setProperty(\'--my\',((e.clientY-r.top)/r.height*100)+\'%\')})});\nasync function verify(bundle,label){\n const r=await fetch(\'/api/verify\',{method:\'POST\',headers:{\'content-type\':\'application/json\'},body:JSON.stringify(bundle)});\n const d=await r.json();\n status.textContent=label+\': \'+(d.valid?\'VALID \\u2713 \\u2014 \':\'INVALID \\u2717 \\u2014 \')+d.reason;\n}\nasync function go(){\n status.textContent=\'Composing and executing live…\';\n try{\n  const headers={\'content-type\':\'application/json\'}; if(k.value) headers[\'x-devon-owner-key\']=k.value;\n  const r=await fetch(\'/api/run\',{method:\'POST\',headers,body:JSON.stringify({request:q.value,audience:a.value})}); const d=await r.json(); window.last=d; if(d.error) throw new Error(d.error);\n  const res=d.results||{},repos=res[\'github.repos\']||[],issues=res[\'github.issues\']||[],user=res[\'github.user\']||{},mem=res[\'memory.recall\']||{},can=d.canary||{},ver=d.verification||{};\n  const steps=d.plan.map((t,i)=>`<div class="step"><div class="num n${i%5}">${i+1}</div><div><b class="mono">${esc(t)}</b><div class="muted">${d.receipts[i]?d.receipts[i].ms+\' ms · receipt sealed\':\'\'}</div></div></div>`).join(\'\');\n  const cards=repos.map(x=>`<div class="repo"><div><b>${esc(x.full_name)}</b><div class="muted">updated ${esc((x.updated_at||\'\').slice(0,10))}</div></div><span class="pill ${x.private?\'priv\':\'pub\'}">${x.private?\'private\':\'public\'}</span></div>`).join(\'\');\n  const chain=d.receipts.map(x=>`<div class="rec"><b class="mono">${esc(x.tool)}</b> <span class="muted">${x.ms} ms</span><div class="hash">${esc(x.hash.slice(0,40))}…</div></div>`).join(\'\');\n  out.innerHTML=`<div class="bento">\n   <section class="card span3"><h2>Composed plan — in sequence</h2>${steps}</section>\n   <section class="card span3"><h2>GitHub · ${esc(user.login||\'\')}</h2><p class="muted">${user.public_repos??\'\'} public repos · ${issues.length} open issues on top repo</p>${cards}</section>\n   <section class="card span2"><h2>Verification</h2><p class="big ${ver.chain_valid?\'pass\':\'fail\'}">${ver.chain_valid?\'Valid ✓\':\'Invalid ✗\'}</p><p><span class="pill ok">${ver.tools_executed} tools</span> <span class="pill pink">${esc(ver.connector)}</span></p><p class="pill ${d.mock?\'priv\':\'ok\'}">${d.mock?\'MOCK\':\'live · mock=false\'}</p>\n     <p><button onclick="verify(window.last,\'Re-verify signed bundle\')">Re-verify</button>\n     <button onclick="const t=JSON.parse(JSON.stringify(window.last));const r=(t.results[\'github.repos\']||[])[0];if(r)r.full_name=\'evil/forged\';verify(t,\'Tamper test\')">Tamper test</button></p></section>\n   <section class="card span2"><h2>Audience canary</h2><p class="big ${can.pass?\'pass\':\'fail\'}">${can.pass?\'Pass ✓\':\'Fail ✗\'}</p><p class="muted">${esc(d.effective_audience||can.audience)}${d.owner_locked?\' · owner locked (no/invalid key)\':\'\'} · private memory ${can.canary_present?\'present\':\'absent\'}, expected ${can.expected?\'present\':\'absent\'}</p>${(mem.memories||[]).map(m=>`<p>• ${esc(m)}</p>`).join(\'\')}</section>\n   <section class="card span2"><h2>Chain head</h2><p class="hash" style="font-size:14px">${esc(d.chain_head)}</p><p class="muted">Tamper with any result and verification fails.</p></section>\n   <section class="card span6"><h2>Receipt chain timeline</h2><div class="tl">${chain}</div></section>\n  </div>`;\n  raw.textContent=JSON.stringify(d,null,2);\n  status.textContent=\'Done — executed live through the Sprites GitHub connector.\';\n }catch(e){status.textContent=\'Failed: \'+e.message}\n}\ngo();\n</script></body></html>\n'

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(b)))
        self.send_header("x-content-type-options", "nosniff")
        self.send_header("referrer-policy", "no-referrer")
        self.send_header("cache-control", "no-store")
        if ctype.startswith("text/html"):
            self.send_header("content-security-policy",
                             "default-src 'self'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; img-src data:")
        self.end_headers()
        self.wfile.write(b)
    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False))
    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/": self._send(200, HTML, "text/html; charset=utf-8")
        elif path == "/api/health":
            self._json(200, {"ok": True, "mock": MOCK,
                             "sprite": os.environ.get("SPRITE_NAME", "local"),
                             "owner_key_configured": bool(OWNER_KEY),
                             "connector": "mock" if MOCK else
                             ("gateway-cached" if _gateway else "not-yet-discovered")})
        elif path == "/api/rehearse":
            try: self._json(200, run(
                "yo what repos am I building, any open issues? prove it, "
                "what do you remember about me", "public"))
            except ValueError as e: self._json(400, {"error": str(e)})
            except Exception: self._json(502, {"error": "connector unavailable"})
        else: self._json(404, {"error": "not found"})
    def _body(self):
        try: n = int(self.headers.get("content-length", ""))
        except ValueError: raise ValueError("content-length required")
        if n < 0 or n > MAX_BODY: raise ValueError("body too large")
        raw = self.rfile.read(n)
        try: d = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("body must be UTF-8 JSON")
        if not isinstance(d, dict): raise ValueError("body must be a JSON object")
        return d
    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        try:
            d = self._body()
            if path == "/api/run":
                self._json(200, run(d.get("request", ""),
                                    d.get("audience", "public"),
                                    self.headers.get("x-devon-owner-key", "")))
            elif path == "/api/verify":
                ok, reason = verify_bundle(d)
                self._json(200, {"valid": ok, "reason": reason})
            else: self._json(404, {"error": "not found"})
        except ValueError as e:
            self._json(400, {"error": str(e)})
        except Exception:
            self._json(502, {"error": "connector unavailable"})
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"devon-canary on :{port} mock={MOCK}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
