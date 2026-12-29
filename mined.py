"""Mined organs (Lane E, 2026-12-28) — patterns adapted, nothing vendored.

Each section names its source repo + licence fact (owner law: licence is
recorded, never a port blocker). Implementations are original stdlib code
shaped by what those repos proved, sized for Devon's single-file Sprite:

- firecrawl/firecrawl (AGPL-3.0): scrape->clean markdown+metadata,
  map (link + sitemap discovery), crawl (BFS, depth/limit, robots),
  extract (JSON-LD/meta/headings). Their service/queue/browser fleet is
  NOT ported; Devon's SSRF-guarded fetch + CDP browser lane feeds this.
- browser-use/browser-harness (MIT): fetch-first, escalate to a real
  browser only for shell/interactive pages; accessibility-tree-first
  element finding (role+name -> backendDOMNodeId -> box centre);
  tab ownership (yours / the person's / another agent's = off limits).
- headroomlabs-ai/headroom (Apache-2.0): context compression that keeps
  FATAL/ERROR lines byte-for-byte, crushes repeated log/JSON lines, and
  is reversible (CCR: original cached, retrieved by id). User messages
  are never compressed by default.
- thedotmack/claude-mem (Apache-2.0): observations with <private>
  stripped before storage, progressive disclosure search
  (index -> timeline -> full details only for chosen ids).
- upstash/context7 (MIT): resolve library -> version-specific docs;
  "use library /org/repo" and version mentions parsed from the ask.
- Graphify-Labs/graphify (Apache-2.0 + MIT): knowledge graph where every
  edge is tagged EXTRACTED (explicit in source) or INFERRED
  (co-occurrence), with path/explain/report queries. No embeddings.
- n8n-io/n8n (Sustainable Use License; .ee files enterprise): workflow
  nodes + connections, if-branch routing, {{ $json.field }} expressions,
  per-node execution log, continue-on-fail. No arbitrary code node.
- obra/superpowers (MIT), garrytan/gstack (MIT), github/spec-kit (MIT),
  affaan-m/ECC (MIT), anthropics/skills (per-skill licences in repo;
  spec is the Agent Skills format): spec/clarify/plan/tasks/analyze gate,
  verification-before-completion (evidence + neighbours required),
  QA ship/no-ship gate, SKILL.md frontmatter parsing/validation and a
  skill router over a small catalog of the patterns Devon actually uses.
"""
import hashlib, html as _html, json, re
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, quote

# ---------------------------------------------------------------- scrape
_SKIP = {"script", "style", "noscript", "svg", "iframe", "nav", "footer",
         "header", "aside", "form", "button"}
_BLOCK = {"p", "div", "section", "article", "main", "blockquote", "figure",
          "figcaption", "address", "details", "summary"}

class _MD(HTMLParser):
    """HTML -> markdown, main-content only when <main>/<article> exists."""
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.out, self.links = base, [], []
        self.skip = 0; self.in_main = 0; self.saw_main = False
        self.href = None; self.li_depth = 0; self.pre = 0
        self.table = None; self.row = None; self.cell = None
        self.buf = []  # buffered (in_main, text) so nav can be dropped late
    def _emit(self, s):
        if s: self.buf.append((self.in_main > 0, s))
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("main", "article"):
            self.in_main += 1; self.saw_main = True
        if tag in _SKIP and not (tag in ("header",) and self.in_main):
            self.skip += 1; return
        if self.skip: return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._emit("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in _BLOCK: self._emit("\n\n")
        elif tag == "br": self._emit("\n")
        elif tag == "li":
            self._emit("\n" + "  " * max(0, self.li_depth - 1) + "- ")
        elif tag in ("ul", "ol"): self.li_depth += 1
        elif tag in ("strong", "b"): self._emit("**")
        elif tag in ("em", "i"): self._emit("*")
        elif tag == "code" and not self.pre: self._emit("`")
        elif tag == "pre": self.pre += 1; self._emit("\n\n```\n")
        elif tag == "a":
            self.href = urljoin(self.base, a.get("href") or "")
            self._emit("[")
        elif tag == "img" and a.get("src"):
            self._emit("![%s](%s)" % (a.get("alt", ""),
                                      urljoin(self.base, a["src"])))
        elif tag == "table": self.table = []
        elif tag == "tr" and self.table is not None: self.row = []
        elif tag in ("td", "th") and self.row is not None: self.cell = []
        elif tag == "hr": self._emit("\n\n---\n\n")
    def handle_endtag(self, tag):
        if tag in ("main", "article") and self.in_main: self.in_main -= 1
        if tag in _SKIP and self.skip:
            self.skip -= 1; return
        if self.skip: return
        if tag in ("strong", "b"): self._emit("**")
        elif tag in ("em", "i"): self._emit("*")
        elif tag == "code" and not self.pre: self._emit("`")
        elif tag == "pre": self.pre = max(0, self.pre - 1); self._emit("\n```\n\n")
        elif tag in ("ul", "ol"): self.li_depth = max(0, self.li_depth - 1)
        elif tag == "a" and self.href is not None:
            self._emit("](%s)" % self.href)
            if self.href.startswith(("http://", "https://")):
                self.links.append(self.href)
            self.href = None
        elif tag in ("td", "th") and self.cell is not None:
            self.row.append("".join(self.cell).strip()); self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row: self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table:
            rows, self.table = self.table, None
            w = max(len(r) for r in rows)
            rows = [r + [""] * (w - len(r)) for r in rows]
            md = ["| " + " | ".join(rows[0]) + " |",
                  "| " + " | ".join(["---"] * w) + " |"]
            md += ["| " + " | ".join(r) + " |" for r in rows[1:]]
            self._emit("\n\n" + "\n".join(md) + "\n\n")
    def handle_data(self, data):
        if self.skip: return
        if self.cell is not None: self.cell.append(data); return
        self._emit(data if self.pre else re.sub(r"\s+", " ", data))
    def markdown(self):
        parts = [s for in_main, s in self.buf
                 if in_main or not self.saw_main]
        md = "".join(parts)
        md = re.sub(r"[ \t]+\n", "\n", md)
        md = re.sub(r"\n{3,}", "\n\n", md)
        return md.strip()

def _meta(raw):
    out = {}
    for attrs in re.findall(r"(?is)<meta\s+([^>]+)>", raw or ""):
        a = dict(re.findall(r'([\w:-]+)\s*=\s*"([^"]*)"', attrs))
        key = a.get("name") or a.get("property")
        if key and a.get("content"):
            out[key.lower()] = _html.unescape(a["content"])[:500]
    return out

def extract_structured(raw, url=""):
    """Firecrawl-style extract: JSON-LD, meta, headings, canonical."""
    ld = []
    for blob in re.findall(
            r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>',
            raw or ""):
        try: ld.append(json.loads(blob.strip()))
        except ValueError: pass
    heads = [{"level": int(l), "text": re.sub(
        r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()}
        for l, t in re.findall(r"(?is)<h([1-6])[^>]*>(.*?)</h\1>", raw or "")]
    canon = re.search(r'(?is)<link[^>]+rel="canonical"[^>]+href="([^"]+)"',
                      raw or "")
    return {"json_ld": ld[:10], "meta": _meta(raw),
            "headings": [h for h in heads if h["text"]][:30],
            "canonical": urljoin(url, canon.group(1)) if canon else url}

def scrape_page(raw, url, formats=("markdown",)):
    """One page -> clean markdown + metadata + links + extract.
    escalate_to_browser: harness law — a JS shell with no readable text
    is the signal to spend a real browser, not a guess."""
    p = _MD(url); p.feed(raw or "")
    md = p.markdown()
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw or "")
    meta = _meta(raw)
    text_len = len(re.sub(r"[^A-Za-z0-9 ]", "", md).strip())
    links, seen = [], set()
    for l in p.links:
        if l not in seen: seen.add(l); links.append(l)
    return {
        "url": url, "markdown": md if "markdown" in formats else "",
        "metadata": {"title": re.sub(r"\s+", " ", _html.unescape(
            m.group(1))).strip()[:200] if m else "",
            "description": meta.get("description", ""),
            "og_title": meta.get("og:title", ""),
            "language": (re.search(r'(?is)<html[^>]+lang="([^"]+)"',
                                   raw or "") or [None, ""])[1]},
        "links": links[:200], "extract": extract_structured(raw, url),
        "escalate_to_browser": text_len < 40 and
            bool(re.search(r"(?is)<script[^>]+src=", raw or "")),
        "word_count": len(md.split())}

def map_urls(raw, base, limit=200, same_domain=True):
    """Firecrawl map: discover URLs from a sitemap or a page's links."""
    host = urlsplit(base).hostname
    found = re.findall(r"(?is)<loc>\s*([^<\s]+)\s*</loc>", raw or "")
    if not found:
        found = [urljoin(base, _html.unescape(h)) for h in
                 re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\']', raw or "")]
    out, seen = [], set()
    for u in found:
        u = u.split("#")[0]
        if not u.startswith(("http://", "https://")) or u in seen: continue
        if same_domain and urlsplit(u).hostname != host: continue
        seen.add(u); out.append(u)
        if len(out) >= limit: break
    return out

def _robots_disallow(robots):
    rules, active = [], False
    for line in (robots or "").splitlines():
        line = line.split("#")[0].strip()
        if line.lower().startswith("user-agent:"):
            active = line.split(":", 1)[1].strip() in ("*", "devonbrowser")
        elif active and line.lower().startswith("disallow:"):
            p = line.split(":", 1)[1].strip()
            if p: rules.append(p)
    return rules

def crawl(start, fetch, limit=20, max_depth=2, robots="",
          include=None, exclude=None):
    """BFS crawl over an injected fetcher (app passes its SSRF-guarded
    browser fetch). Same-domain, robots honoured, hard limit/depth."""
    limit = max(1, min(int(limit), 100)); max_depth = max(0, min(int(max_depth), 5))
    host = urlsplit(start).hostname
    disallow = _robots_disallow(robots)
    inc = [re.compile(p) for p in (include or [])]
    exc = [re.compile(p) for p in (exclude or [])]
    queue, seen, pages, skipped = deque([(start, 0)]), {start}, [], 0
    while queue and len(pages) < limit:
        url, depth = queue.popleft()
        try: raw = fetch(url)
        except Exception as e:
            pages.append({"url": url, "depth": depth, "error": str(e)[:160]})
            continue
        page = scrape_page(raw, url)
        pages.append({"url": url, "depth": depth,
                      "title": page["metadata"]["title"],
                      "markdown": page["markdown"][:8000],
                      "links": page["links"][:50]})
        if depth >= max_depth: continue
        for link in page["links"]:
            link = link.split("#")[0]
            if link in seen or urlsplit(link).hostname != host: continue
            seen.add(link)
            path = urlsplit(link).path or "/"
            if any(path.startswith(d) for d in disallow):
                skipped += 1; continue
            if inc and not any(r.search(link) for r in inc): continue
            if any(r.search(link) for r in exc): continue
            queue.append((link, depth + 1))
    return {"pages": pages, "count": len(pages),
            "skipped_robots": skipped, "limit": limit,
            "max_depth": max_depth}

# ------------------------------------------------------- browser-harness
def ax_find(nodes, role="", name=""):
    """Accessibility-tree-first: filter role/name before printing —
    the tree is thousands of nodes, the answer is a handful."""
    out = []
    for n in nodes or []:
        r = (n.get("role") or {}).get("value", "") \
            if isinstance(n.get("role"), dict) else str(n.get("role", ""))
        nm = (n.get("name") or {}).get("value", "") \
            if isinstance(n.get("name"), dict) else str(n.get("name", ""))
        if role and r != role: continue
        if name and name.lower() not in nm.lower(): continue
        if not nm and not role: continue
        out.append({"role": r, "name": nm,
                    "backendDOMNodeId": n.get("backendDOMNodeId")})
    return out

def box_center(quad):
    """DOM.getBoxModel content quad -> viewport click point."""
    q = [float(x) for x in quad]
    return (sum(q[0::2]) / 4.0, sum(q[1::2]) / 4.0)

def tab_decision(tab):
    owner = (tab or {}).get("owner")
    if owner == "taken": return "off-limits"      # another agent's tab
    if owner == "you": return "drive"             # your own tab
    return "take-over-explicitly"                 # the person's tab

def browser_plan(scrape):
    """Fetch-first law: only escalate when the fetch proved a shell."""
    if scrape.get("escalate_to_browser"):
        return {"mode": "browser", "why": "fetch returned a JS shell; "
                "interaction/rendering is what a real browser is for"}
    return {"mode": "fetch", "why": "plain fetch read the page; "
            "leave the browser alone"}

# -------------------------------------------------------------- headroom
_KEEP = re.compile(r"(?i)\b(FATAL|ERROR|CRITICAL|Traceback|Exception|"
                   r"panic|denied|refused)\b")

def _crush_lines(lines):
    out, i = [], 0
    while i < len(lines):
        line, j = lines[i], i + 1
        while j < len(lines) and lines[j] == line: j += 1
        if j - i > 2 and not _KEEP.search(line):
            out.append("%s  [×%d identical lines]" % (line, j - i))
        else:
            out.extend(lines[i:j])
        i = j
    # JSON-array crush: runs of same-shape objects keep head/tail + count
    res, run = [], []
    def flush(run):
        if len(run) > 6:
            res.extend(run[:3])
            res.append("[%d similar JSON records omitted — CCR retrieve "
                       "for originals]" % (len(run) - 4))
            res.append(run[-1])
        else: res.extend(run)
    for line in out:
        if line.strip().startswith("{") and not _KEEP.search(line):
            run.append(line)
        else:
            flush(run); run = []; res.append(line)
    flush(run)
    return res

def compress_text(text, budget_chars=4000):
    """Reversible compression: crushed text + CCR cache of the original.
    Error-bearing lines survive byte-for-byte, wherever they sit."""
    text = str(text or "")
    ccr_id = "ccr_" + hashlib.sha256(text.encode()).hexdigest()[:16]
    lines = _crush_lines(text.splitlines())
    kept = [l for l in lines if _KEEP.search(l)]
    body = "\n".join(lines)
    if len(body) > budget_chars:
        head = body[:max(0, budget_chars - 400)]
        tail_keep = "\n".join(k for k in kept if k not in head)
        body = head + "\n[…compressed…]\n" + tail_keep
        body = body[:budget_chars + len(tail_keep)]
    return {"text": body, "ccr_id": ccr_id, "ccr": {ccr_id: text},
            "stats": {"before_chars": len(text), "after_chars": len(body),
                      "saved_chars": max(0, len(text) - len(body)),
                      "approx_tokens_before": len(text) // 4,
                      "approx_tokens_after": len(body) // 4}}

def ccr_retrieve(ccr, ccr_id):
    if ccr_id not in (ccr or {}):
        raise ValueError("no CCR original under that id")
    return ccr[ccr_id]

def compress_messages(messages, budget_chars=4000,
                      compress_user_messages=False):
    out, ccr, before, after = [], {}, 0, 0
    for m in messages or []:
        m = dict(m); content = str(m.get("content") or "")
        before += len(content)
        if m.get("role") == "user" and not compress_user_messages:
            out.append(m); after += len(content); continue
        r = compress_text(content, budget_chars)
        ccr.update(r["ccr"]); m["content"] = r["text"]
        m["ccr_id"] = r["ccr_id"]; out.append(m); after += len(r["text"])
    return {"messages": out, "ccr": ccr,
            "stats": {"before_chars": before, "after_chars": after,
                      "saved_chars": max(0, before - after)}}

# ------------------------------------------------------------ claude-mem
def _strip_private(text):
    return re.sub(r"(?is)<private>.*?</private>", "", str(text or "")).strip()

def observe(obs, kind, text, t="", source=""):
    """Append an observation; private blocks never reach storage,
    near-duplicates fold into the existing row (counted, not copied)."""
    clean = _strip_private(text)
    if not clean: raise ValueError("empty observation after private strip")
    norm = re.sub(r"\s+", " ", clean.lower())
    for o in obs:
        if re.sub(r"\s+", " ", o["text"].lower()) == norm:
            o["seen"] = o.get("seen", 1) + 1; o["last_t"] = t or o.get("t", "")
            return o
    row = {"id": "obs_" + hashlib.sha256(
        (kind + norm + t).encode()).hexdigest()[:12],
        "kind": str(kind)[:40], "text": clean[:2000], "t": t,
        "source": str(source)[:80], "seen": 1}
    obs.append(row)
    return row

def obs_search(obs, query, limit=10):
    """Step 1 of progressive disclosure: compact index, no full text."""
    terms = [w for w in re.findall(r"[a-z0-9]+", (query or "").lower())
             if len(w) > 2]
    scored = []
    for o in obs:
        hay = (o["kind"] + " " + o["text"]).lower()
        score = sum(hay.count(t) for t in terms)
        if score: scored.append((score, o))
    scored.sort(key=lambda x: -x[0])
    return [{"id": o["id"], "kind": o["kind"], "t": o.get("t", ""),
             "summary": o["text"][:110], "score": s}
            for s, o in scored[:limit]]

def obs_timeline(obs, obs_id, radius=2):
    """Step 2: chronological context around one observation."""
    idx = next((i for i, o in enumerate(obs) if o["id"] == obs_id), None)
    if idx is None: raise ValueError("unknown observation id")
    lo, hi = max(0, idx - radius), min(len(obs), idx + radius + 1)
    return [{"id": o["id"], "kind": o["kind"], "t": o.get("t", ""),
             "summary": o["text"][:110]} for o in obs[lo:hi]]

def obs_get(obs, ids):
    """Step 3: full details, only for ids the index earned."""
    want = set(ids or [])
    return [dict(o) for o in obs if o["id"] in want]

# -------------------------------------------------------------- context7
def docs_request(ask):
    ask = str(ask or "")
    lib = re.search(r"use library\s+(/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", ask)
    ver = re.search(r"\b(?:version\s+|v)?(\d+(?:\.\d+)?)\b(?=[?.\s]|$)",
                    ask.split("use library")[0])
    topic = re.sub(r"(?i)use (library\s+\S+|context7)", "", ask).strip(" ?")
    return {"library_id": lib.group(1) if lib else "",
            "version": ver.group(1) if ver else "", "topic": topic}

def resolve_library(name, candidates):
    """Rank Context7 search results: exact title/id beats trust alone."""
    n = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    def score(c):
        title = re.sub(r"[^a-z0-9]", "", str(c.get("title", "")).lower())
        cid = re.sub(r"[^a-z0-9]", "", str(c.get("id", "")).lower())
        s = float(c.get("trustScore") or 0)
        if title == n: s += 100
        elif n and n in cid: s += 50
        elif n and n in title: s += 25
        return s
    if not candidates: raise ValueError("no library candidates")
    return max(candidates, key=score)

def fetch_docs(topic, library_id, fetch, api_key="", tokens=3000):
    """Context7 v2 context API through an injected fetcher; the key is
    the caller's (env/BYOK), never stored here."""
    if not library_id.startswith("/"):
        raise ValueError("library id must look like /org/repo")
    url = ("https://context7.com/api/v2/context?libraryId=" +
           quote(library_id, safe="") + "&query=" +
           quote(topic or "", safe="") + "&tokens=%d" % int(tokens))
    headers = {"Accept": "application/json"}
    if api_key: headers["Authorization"] = "Bearer " + api_key
    raw = fetch(url, headers)
    try: data = json.loads(raw)
    except (ValueError, TypeError): data = {"infoSnippets": [{"content": str(raw)[:6000]}]}
    parts = []
    for sn in data.get("codeSnippets") or []:
        for code in sn.get("codeList") or []:
            parts.append("### %s\n```\n%s\n```" % (
                sn.get("codeTitle", "example"), code.get("code", "")[:2000]))
    for sn in data.get("infoSnippets") or []:
        if sn.get("content"): parts.append(str(sn["content"])[:2000])
    return {"library_id": library_id, "topic": topic,
            "text": "\n\n".join(parts)[:12000],
            "snippets": len(parts)}

# -------------------------------------------------------------- graphify
_ENTITY = re.compile(r"\[\[([^\]]+)\]\]|#([A-Za-z][\w-]*)|"
                     r"\b([A-Z][A-Za-z0-9]+(?:\s[A-Z][A-Za-z0-9]+)*)\b")
_STOP = {"The", "This", "That", "It", "In", "On", "For", "And", "But",
         "When", "What", "How", "I", "A", "An", "To", "Of"}

def knowledge_graph(docs):
    """Nodes from explicit [[links]]/#tags (EXTRACTED) and capitalised
    concepts; co-occurrence edges are INFERRED, never dressed as read."""
    nodes, edges = {}, {}
    def node(name, kind):
        nodes.setdefault(name, {"id": name, "kind": kind, "docs": []})
        return nodes[name]
    for d in docs or []:
        text = str(d.get("text") or "")
        explicit, concepts = [], []
        for link, tag, cap in _ENTITY.findall(text):
            if link: explicit.append(link.strip())
            elif tag: explicit.append("#" + tag)
            elif cap and cap not in _STOP and len(cap) > 2:
                concepts.append(cap.strip())
        here = []
        for name in explicit:
            node(name, "explicit")["docs"].append(d.get("id", ""))
            here.append((name, "EXTRACTED"))
        for name in dict.fromkeys(concepts):
            node(name, "concept")["docs"].append(d.get("id", ""))
            here.append((name, "INFERRED"))
        names = [n for n, _ in here]
        for i, (a, ka) in enumerate(here):
            for b, kb in here[i + 1:]:
                if a == b: continue
                kind = "EXTRACTED" if "EXTRACTED" in (ka, kb) else "INFERRED"
                key = tuple(sorted((a, b)))
                old = edges.get(key)
                if not old or (old["kind"] == "INFERRED" and kind == "EXTRACTED"):
                    edges[key] = {"source": key[0], "target": key[1],
                                  "kind": kind, "weight": 1}
                else:
                    old["weight"] += 1
    return {"nodes": list(nodes.values()), "edges": list(edges.values()),
            "schema_version": 1}

def _adj(graph):
    adj = {}
    for e in graph.get("edges") or []:
        adj.setdefault(e["source"], []).append(e["target"])
        adj.setdefault(e["target"], []).append(e["source"])
    return adj

def graph_path(graph, a, b):
    adj, queue, prev = _adj(graph), deque([a]), {a: None}
    while queue:
        cur = queue.popleft()
        if cur == b: break
        for nxt in adj.get(cur, []):
            if nxt not in prev:
                prev[nxt] = cur; queue.append(nxt)
    if b not in prev: return []
    path, cur = [], b
    while cur is not None:
        path.append(cur); cur = prev[cur]
    return list(reversed(path))

def graph_explain(graph, name):
    conns = []
    for e in graph.get("edges") or []:
        if e["source"] == name:
            conns.append({"to": e["target"], "kind": e["kind"]})
        elif e["target"] == name:
            conns.append({"to": e["source"], "kind": e["kind"]})
    if not conns and name not in {n["id"] for n in graph.get("nodes") or []}:
        raise ValueError("unknown node %r" % name)
    return {"node": name, "degree": len(conns), "connections": conns}

def graph_report(graph):
    deg = {}
    for e in graph.get("edges") or []:
        deg[e["source"]] = deg.get(e["source"], 0) + 1
        deg[e["target"]] = deg.get(e["target"], 0) + 1
    top = sorted(deg.items(), key=lambda x: -x[1])[:8]
    lines = ["# Knowledge graph report",
             "%d nodes · %d edges (%d extracted, %d inferred)" % (
                 len(graph.get("nodes") or []), len(graph.get("edges") or []),
                 sum(1 for e in graph["edges"] if e["kind"] == "EXTRACTED"),
                 sum(1 for e in graph["edges"] if e["kind"] == "INFERRED")),
             "", "## Key concepts"]
    lines += ["- %s (degree %d)" % t for t in top]
    return "\n".join(lines)

# ------------------------------------------------------------------- n8n
_NODE_TYPES = {"manual", "set", "if", "filter", "limit", "aggregate",
               "merge", "http", "noop"}

def _targets(connections, name):
    c = (connections or {}).get(name) or []
    if isinstance(c, dict):
        return [t for v in c.values() for t in (v or [])]
    return list(c)

def validate_workflow(wf):
    errors, nodes = [], (wf or {}).get("nodes") or []
    names = [n.get("name") for n in nodes if isinstance(n, dict)]
    if not nodes: errors.append("workflow has no nodes")
    if len(names) != len(set(names)): errors.append("duplicate node names")
    for n in nodes:
        if n.get("type") not in _NODE_TYPES:
            errors.append("node %r: unknown type %r" %
                          (n.get("name"), n.get("type")))
    for src in (wf or {}).get("connections") or {}:
        if src not in names: errors.append("connection from unknown %r" % src)
        for t in _targets(wf["connections"], src):
            if t not in names:
                errors.append("connection to unknown %r" % t)
    # cycle check (Kahn)
    indeg = {n: 0 for n in names}
    for src in names:
        for t in _targets((wf or {}).get("connections"), src):
            if t in indeg: indeg[t] += 1
    q = deque([n for n, d in indeg.items() if d == 0]); seen = 0
    while q:
        cur = q.popleft(); seen += 1
        for t in _targets((wf or {}).get("connections"), cur):
            if t in indeg:
                indeg[t] -= 1
                if indeg[t] == 0: q.append(t)
    if names and seen < len(names): errors.append("workflow has a cycle")
    return {"ok": not errors, "errors": errors}

def _expr(value, item):
    if not isinstance(value, str): return value
    whole = re.fullmatch(r"\{\{\s*\$json\.([\w.]+)\s*\}\}", value)
    def get(path):
        cur = item
        for part in path.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        return cur
    if whole: return get(whole.group(1))
    return re.sub(r"\{\{\s*\$json\.([\w.]+)\s*\}\}",
                  lambda m: str(get(m.group(1)) or ""), value)

def _compare(a, op, b):
    try:
        return {">": a > b, ">=": a >= b, "<": a < b, "<=": a <= b,
                "==": a == b, "!=": a != b,
                "contains": str(b) in str(a)}[op]
    except (TypeError, KeyError):
        raise ValueError("bad comparison %r %s %r" % (a, op, b))

def run_workflow(wf, items=None, http_fetch=None):
    """n8n-shaped execution: items flow node to node, if splits into
    true/false branches, every node leaves an execution record, a
    failing node halts unless continue_on_fail routes items onward
    with the error attached (never silently swallowed)."""
    v = validate_workflow(wf)
    if not v["ok"]: raise ValueError("; ".join(v["errors"]))
    nodes = {n["name"]: n for n in wf["nodes"]}
    conns = wf.get("connections") or {}
    order, indeg = [], {n: 0 for n in nodes}
    for src in nodes:
        for t in _targets(conns, src): indeg[t] += 1
    q = deque([n["name"] for n in wf["nodes"] if indeg[n["name"]] == 0])
    while q:
        cur = q.popleft(); order.append(cur)
        for t in _targets(conns, cur):
            indeg[t] -= 1
            if indeg[t] == 0: q.append(t)
    inbox = {n: [] for n in nodes}
    for n in order:
        if indeg[n] == 0 and not any(n in _targets(conns, s) for s in nodes):
            inbox[n] = [dict(i) for i in (items or [{}])]
    executions, outputs = [], {}
    for name in order:
        node, params = nodes[name], nodes[name].get("params") or {}
        incoming = inbox[name]
        branches = {"main": []}
        try:
            typ = node["type"]
            if typ in ("manual", "noop", "merge"):
                branches["main"] = [dict(i) for i in incoming]
            elif typ == "set":
                branches["main"] = [
                    {**i, **{k: _expr(val, i) for k, val in
                             (params.get("fields") or {}).items()}}
                    for i in incoming]
            elif typ == "if":
                branches = {"true": [], "false": []}
                for i in incoming:
                    ok = _compare(i.get(params.get("field")),
                                  params.get("op", "=="),
                                  params.get("value"))
                    branches["true" if ok else "false"].append(dict(i))
            elif typ == "filter":
                branches["main"] = [dict(i) for i in incoming if _compare(
                    i.get(params.get("field")), params.get("op", "=="),
                    params.get("value"))]
            elif typ == "limit":
                branches["main"] = [dict(i) for i in
                                    incoming[:int(params.get("count", 10))]]
            elif typ == "aggregate":
                field = params.get("field", "")
                vals = [i.get(field) for i in incoming
                        if isinstance(i.get(field), (int, float))]
                branches["main"] = [{"count": len(incoming),
                                     "sum_" + field: sum(vals),
                                     "items": incoming}]
            elif typ == "http":
                if http_fetch is None:
                    raise ValueError("http node needs a fetcher (SSRF guard "
                                     "belongs to the caller)")
                branches["main"] = []
                for i in incoming:
                    url = _expr(params.get("url", ""), i)
                    branches["main"].append(
                        {**i, "http": str(http_fetch(url))[:4000]})
            status = "ok"
        except Exception as e:
            if not node.get("continue_on_fail"):
                executions.append({"node": name, "status": "error",
                                   "error": str(e)[:200],
                                   "items_in": len(incoming)})
                return {"ok": False, "output": [], "executions": executions,
                        "error": "%s: %s" % (name, e)}
            branches = {"main": [{**i, "_error": str(e)[:200]}
                                 for i in incoming]}
            status = "error-continued"
        outputs[name] = branches
        executions.append({"node": name, "status": status,
                           "items_in": len(incoming),
                           "items_out": sum(len(v) for v in branches.values())})
        conn = conns.get(name) or []
        if isinstance(conn, dict):
            for branch, targets in conn.items():
                for t in targets or []:
                    inbox[t].extend(dict(i) for i in
                                    branches.get(branch, []))
        else:
            for t in conn:
                inbox[t].extend(dict(i) for i in
                                branches.get("main", []))
    sinks = [n for n in order if not _targets(conns, n)]
    output = [i for n in sinks
              for v in outputs.get(n, {}).values() for i in v]
    return {"ok": True, "output": output, "executions": executions}

# ------------------------------------------- spec / QA / skills gates
def spec_gate(spec):
    """spec-kit stages + superpowers verification-before-completion +
    gstack review: a spec ships only with acceptance, plan, tasks,
    evidence and neighbours named. Missing pieces are listed, not vibes."""
    spec = spec or {}
    checks = {
        "title": bool(str(spec.get("title") or "").strip()),
        "problem": bool(str(spec.get("problem") or "").strip()),
        "users": bool(spec.get("users")),
        "acceptance criteria": bool(spec.get("acceptance")),
        "non-goals": bool(spec.get("non_goals")),
        "constitution/principles": bool(spec.get("constitution")),
        "plan": bool(spec.get("plan")),
        "tasks": bool(spec.get("tasks")),
        "evidence (tests/screenshots)": bool(spec.get("evidence")),
        "neighbours run": bool(spec.get("neighbours")),
    }
    missing = [k for k, ok in checks.items() if not ok]
    stage = ("ready-to-ship" if not missing else
             "specify" if not checks["acceptance criteria"] else
             "plan" if not checks["plan"] else
             "tasks" if not checks["tasks"] else "verify")
    return {"ok": not missing, "missing": missing, "checks": checks,
            "stage": stage,
            "next": ("ship it" if not missing else
                     "clarify/specify: " + missing[0] if stage == "specify"
                     else "finish " + stage + ": " + ", ".join(missing))}

def qa_gate(findings, evidence=None):
    """gstack /qa + /review shape: blockers stop the ship, evidence is
    required to call anything verified."""
    rows = findings or []
    blockers = sum(1 for f in rows
                   if str(f.get("severity", "")).lower() in
                   ("blocker", "critical", "high"))
    verdict = "no-ship" if blockers else \
        "ship" if evidence else "unverified"
    return {"verdict": verdict, "blockers": blockers,
            "findings": len(rows),
            "why": ("%d blocker finding(s)" % blockers if blockers else
                    "no blockers, evidence attached" if evidence else
                    "no blockers but no evidence — verification before "
                    "completion is not optional")}

def parse_skill(text):
    """Agent Skills SKILL.md: YAML frontmatter name+description, where
    the description must say what it does AND when to use it."""
    m = re.match(r"(?s)^---\n(.*?)\n---\n?(.*)$", str(text or ""))
    if not m:
        return {"ok": False, "errors": ["missing YAML frontmatter"]}
    fields = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip().strip('"\'')
    errors = []
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", fields.get("name", "")):
        errors.append("name must be lowercase-hyphen slug")
    desc = fields.get("description", "")
    if len(desc) < 20: errors.append("description too thin to route on")
    if not re.search(r"(?i)\b(use when|when|for)\b", desc):
        errors.append("description must say when to use it")
    return {"ok": not errors, "errors": errors, "name": fields.get("name", ""),
            "description": desc, "body_chars": len(m.group(2))}

# Catalog of mined skill patterns Devon routes to (names/descriptions are
# the routing surface; bodies are Devon's own organs, not copied text).
SKILL_CATALOG = [
    {"name": "systematic-debugging", "source": "obra/superpowers",
     "description": "Debug failing tests and bugs systematically: reproduce, isolate, root-cause. Use when something is broken."},
    {"name": "test-driven-development", "source": "obra/superpowers",
     "description": "Write the failing test first, then implement. Use when building or fixing behaviour."},
    {"name": "verification-before-completion", "source": "obra/superpowers",
     "description": "Prove it with evidence before claiming done. Use when finishing any task."},
    {"name": "brainstorming", "source": "obra/superpowers",
     "description": "Explore approaches before building. Use when the shape of a feature is open."},
    {"name": "qa", "source": "garrytan/gstack",
     "description": "QA a running app, find bugs, ship/no-ship verdict. Use when verifying a release."},
    {"name": "review", "source": "garrytan/gstack",
     "description": "Review a diff for blockers before merge. Use when code is ready to land."},
    {"name": "office-hours", "source": "garrytan/gstack",
     "description": "Question the idea before building it. Use when starting something new."},
    {"name": "specify", "source": "github/spec-kit",
     "description": "Write a spec with acceptance criteria before code. Use when a feature needs defining."},
    {"name": "webapp-testing", "source": "anthropics/skills",
     "description": "Test web apps in a real browser with screenshots. Use when verifying UI."},
    {"name": "browser-qa", "source": "affaan-m/ECC",
     "description": "Browser QA: click paths, forms, screenshots. Use when a web surface changed."},
    {"name": "context-budget", "source": "affaan-m/ECC",
     "description": "Budget and compress context before it bloats. Use when prompts grow large."},
    {"name": "continuous-learning", "source": "affaan-m/ECC",
     "description": "Turn sessions into reusable observations. Use when capturing what was learned."},
]

def route_skill(ask, limit=3):
    terms = {w for w in re.findall(r"[a-z]+", (ask or "").lower())
             if len(w) > 3}
    scored = []
    for s in SKILL_CATALOG:
        hay = (s["name"].replace("-", " ") + " " + s["description"]).lower()
        score = sum(2 if t in s["name"] else 1 for t in terms if t in hay)
        if score: scored.append((score, s))
    scored.sort(key=lambda x: -x[0])
    return [dict(s, score=sc) for sc, s in scored[:limit]]

MINED_SOURCES = [
    {"repo": "obra/superpowers", "license": "MIT", "used": "TDD/verification/debugging gates"},
    {"repo": "affaan-m/ECC", "license": "MIT", "used": "skill catalog shape, context-budget, browser-qa routing"},
    {"repo": "firecrawl/firecrawl", "license": "AGPL-3.0", "used": "scrape/map/crawl/extract shapes (original code)"},
    {"repo": "n8n-io/n8n", "license": "Sustainable Use License (ee = enterprise)", "used": "workflow nodes/connections/if/expressions/execution log"},
    {"repo": "anthropics/skills", "license": "per-skill (see repo)", "used": "SKILL.md frontmatter spec + validation"},
    {"repo": "Graphify-Labs/graphify", "license": "Apache-2.0 + MIT", "used": "EXTRACTED/INFERRED knowledge graph, path/explain/report"},
    {"repo": "github/spec-kit", "license": "MIT", "used": "specify/plan/tasks/analyze gate stages"},
    {"repo": "garrytan/gstack", "license": "MIT", "used": "QA/review ship-no-ship gate, office-hours routing"},
    {"repo": "thedotmack/claude-mem", "license": "Apache-2.0", "used": "observations, private strip, progressive disclosure"},
    {"repo": "headroomlabs-ai/headroom", "license": "Apache-2.0", "used": "reversible context compression, error lines preserved"},
    {"repo": "upstash/context7", "license": "MIT", "used": "library resolve + version docs fetch"},
    {"repo": "browser-use/browser-harness", "license": "MIT", "used": "fetch-first escalation, AX-tree find, tab ownership"},
]
