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
OWNER_KEY = os.environ.get("DEVON_OWNER_KEY", "")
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
button:disabled{opacity:.55;cursor:wait}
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
<p class="sub">Messy request &rarr; Devon composes registry tools live &rarr; Sprites GitHub connector executes (the Sprite never sees the credential) &rarr; signed receipt-hash chain + audience canary. Owner audience needs the owner key — picking “owner” alone unlocks nothing.</p>
<div class="bar">
<input id="q" value="yo what repos am I building, any open issues? prove it, what do you remember about me">
<select id="a"><option value="public">public audience</option><option value="owner">owner audience</option></select>
<input id="k" type="password" placeholder="owner key (owner only)" autocomplete="off" style="flex:0 1 220px">
<button id="runbtn" onclick="go()">Run</button></div>
<div id="status">Running live…</div>
<div id="out"></div>
<details><summary>Raw JSON receipt (signed bundle)</summary><pre id="raw"></pre></details>
</div>
<script>
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let last=null;
async function verify(bundle,label){
 const r=await fetch('/api/verify',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(bundle)});
 const d=await r.json();
 document.getElementById('status').textContent=label+': '+(d.valid?'VALID ✓ — ':'INVALID ✗ — ')+d.reason;
}
async function go(){
 const btn=document.getElementById('runbtn'); btn.disabled=true;
 const status=document.getElementById('status');
 status.textContent='Composing and executing live…';
 const cold=setTimeout(()=>{status.textContent='Still working — cold Sprite / connector discovery can take a few seconds…'},5000);
 const ctl=new AbortController(); const abort=setTimeout(()=>ctl.abort(),45000);
 try{
  const headers={'content-type':'application/json'};
  if(k.value) headers['x-devon-owner-key']=k.value;
  const r=await fetch('/api/run',{method:'POST',headers,signal:ctl.signal,
   body:JSON.stringify({request:q.value,audience:a.value})});
  const d=await r.json().catch(()=>({error:'server returned non-JSON'}));
  if(!r.ok||d.error) throw new Error(d.error||('HTTP '+r.status));
  last=d;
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
     <p class="muted">Chain head</p><p class="hash">${esc(d.chain_head)}</p>
     <p><button onclick="verify(last,'Re-verify signed bundle')">Re-verify</button>
     <button onclick="const t=JSON.parse(JSON.stringify(last));const r=(t.results['github.repos']||[])[0];if(r)r.full_name='evil/forged';verify(t,'Tamper test (forged repo name)')">Tamper test</button></p></section>
   <section class="card"><h2>Audience canary</h2>
     <p class="big ${can.pass?'pass':'fail'}">${can.pass?'Pass ✓':'Fail ✗'}</p>
     <p class="muted">Effective audience: <b>${esc(d.effective_audience)}</b>${d.owner_locked?' · owner locked (no/invalid key)':''} · private canary ${can.canary_present?'present':'absent'} (expected ${can.expected?'present':'absent'})</p>
     ${(mem.memories||[]).map(m=>`<p>• ${esc(m)}</p>`).join('')}</section>
  </div>
  <section class="card" style="margin-top:16px"><h2>Receipt chain timeline</h2><div class="tl">${chain}</div></section>`;
  raw.textContent=JSON.stringify(d,null,2);
  status.textContent='Done — executed '+(d.mock?'in MOCK mode.':'live through the Sprites GitHub connector.');
 }catch(e){
  status.textContent=e.name==='AbortError'
   ?'Timed out after 45s — the Sprite may be cold. Hit Run again.'
   :'Failed: '+e.message+' — hit Run to retry.';
 }finally{clearTimeout(cold);clearTimeout(abort);btn.disabled=false}
}
go();
</script></body></html>"""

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
