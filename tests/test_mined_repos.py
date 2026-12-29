"""Lane E mined repos: firecrawl/harness, headroom, claude-mem, context7,
graphify, n8n, superpowers/gstack/spec-kit/ECC/skills — composed, not vendored."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mined
import app

HTML = """<html><head><title>Docs &amp; Guide</title>
<meta name="description" content="A guide"><meta property="og:title" content="OG">
<script type="application/ld+json">{"@type":"Article","headline":"Hi"}</script>
<script>evil()</script><style>.x{}</style></head><body>
<nav><a href="/nav">Navlink</a></nav><main><h1>Guide</h1>
<p>Hello <strong>world</strong> see <a href="/next">next page</a>.</p>
<ul><li>one</li><li>two</li></ul>
<pre><code>print(1)</code></pre>
<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>
</main><footer>foot</footer></body></html>"""

def test_scrape_markdown_main_content_metadata_links():
    r = mined.scrape_page(HTML, "https://example.com/docs/")
    assert r["metadata"]["title"] == "Docs & Guide"
    assert r["metadata"]["description"] == "A guide"
    assert "# Guide" in r["markdown"] and "**world**" in r["markdown"]
    assert "[next page](https://example.com/next)" in r["markdown"]
    assert "Navlink" not in r["markdown"] and "evil" not in r["markdown"]
    assert "| A | B |" in r["markdown"] and "```" in r["markdown"]
    assert r["extract"]["json_ld"][0]["headline"] == "Hi"
    assert r["escalate_to_browser"] is False

def test_shell_page_escalates_and_ax_filter_and_tab_ownership():
    shell = "<html><body><div id=root></div><script src=/a.js></script></body></html>"
    assert mined.scrape_page(shell, "https://x.example/")["escalate_to_browser"] is True
    nodes = [{"role": {"value": "button"}, "name": {"value": "Save"},
              "backendDOMNodeId": 7},
             {"role": {"value": "generic"}, "name": {"value": ""},
              "backendDOMNodeId": 8}]
    got = mined.ax_find(nodes, role="button", name="sav")
    assert got == [{"role": "button", "name": "Save", "backendDOMNodeId": 7}]
    assert mined.box_center([0, 0, 10, 0, 10, 20, 0, 20]) == (5.0, 10.0)
    assert mined.tab_decision({"owner": "taken"}) == "off-limits"
    assert mined.tab_decision({"owner": "you"}) == "drive"
    assert mined.tab_decision({"owner": None}) == "take-over-explicitly"

def test_map_and_crawl_bfs_robots_same_domain():
    pages = {
        "https://ex.com/": '<a href="/a">a</a><a href="/b">b</a><a href="https://other.com/x">o</a>',
        "https://ex.com/a": '<a href="/c">c</a><a href="/">home</a>',
        "https://ex.com/b": '<a href="/private/secret">s</a>',
        "https://ex.com/c": "leaf",
    }
    fetch = lambda u: pages[u]
    m = mined.map_urls(pages["https://ex.com/"], "https://ex.com/")
    assert m == ["https://ex.com/a", "https://ex.com/b"]
    sm = mined.map_urls("<urlset><url><loc>https://ex.com/a</loc></url></urlset>",
                        "https://ex.com/sitemap.xml")
    assert sm == ["https://ex.com/a"]
    c = mined.crawl("https://ex.com/", fetch, limit=10, max_depth=2,
                    robots="User-agent: *\nDisallow: /private/")
    urls = [p["url"] for p in c["pages"]]
    assert urls == ["https://ex.com/", "https://ex.com/a",
                    "https://ex.com/b", "https://ex.com/c"]
    assert c["skipped_robots"] == 1
    assert "https://ex.com/private/secret" not in urls

def test_headroom_compress_keeps_fatal_reversible():
    lines = ["INFO ok"] * 50 + ["FATAL disk gone at item 67"] + \
            [json.dumps({"id": i, "v": "same"}) for i in range(30)]
    r = mined.compress_text("\n".join(lines), budget_chars=400)
    assert "FATAL disk gone at item 67" in r["text"]
    assert r["stats"]["saved_chars"] > 0
    assert mined.ccr_retrieve(r["ccr"], r["ccr_id"]).count("INFO ok") == 50
    msgs = [{"role": "user", "content": "keep me exactly"},
            {"role": "tool", "content": "\n".join(lines)}]
    out = mined.compress_messages(msgs, budget_chars=400)
    assert out["messages"][0]["content"] == "keep me exactly"
    assert "FATAL" in out["messages"][1]["content"]

def test_claude_mem_progressive_disclosure_private_stripped():
    obs = []
    mined.observe(obs, "decision", "Chose SQLite WAL <private>hunter2</private> mode", t="2026-01-01")
    mined.observe(obs, "bugfix", "Fixed WAL checkpoint stall", t="2026-01-02")
    mined.observe(obs, "decision", "Chose SQLite WAL  mode", t="2026-01-03")  # dup-ish
    assert "hunter2" not in json.dumps(obs)
    idx = mined.obs_search(obs, "sqlite wal")
    assert idx and idx[0]["id"] == obs[0]["id"] and "text" not in idx[0]
    tl = mined.obs_timeline(obs, obs[0]["id"], radius=1)
    assert [x["id"] for x in tl] == [obs[0]["id"], obs[1]["id"]]
    full = mined.obs_get(obs, [obs[1]["id"]])
    assert full[0]["text"] == "Fixed WAL checkpoint stall"

def test_context7_parse_resolve_fetch():
    p = mined.docs_request("How do I auth in Next.js 16? use library /vercel/next.js")
    assert p["library_id"] == "/vercel/next.js" and p["version"] == "16"
    cands = [{"id": "/vercel/next.js", "title": "Next.js", "trustScore": 9},
             {"id": "/other/next", "title": "Next", "trustScore": 1}]
    assert mined.resolve_library("next.js", cands)["id"] == "/vercel/next.js"
    seen = {}
    def fetch(url, headers):
        seen["url"] = url; seen["h"] = headers
        return json.dumps({"codeSnippets": [{"codeTitle": "Auth",
            "codeList": [{"code": "await auth()"}]}],
            "infoSnippets": [{"content": "Use cookies."}]})
    r = mined.fetch_docs("auth", "/vercel/next.js", fetch, api_key="k123")
    assert "await auth()" in r["text"] and "Use cookies" in r["text"]
    assert "libraryId=%2Fvercel%2Fnext.js" in seen["url"]
    assert seen["h"]["Authorization"] == "Bearer k123"

def test_graphify_extracted_inferred_path_explain():
    docs = [{"id": "a", "text": "Devon uses [[GoldenSwing]] and #trading with Redis"},
            {"id": "b", "text": "GoldenSwing reads Redis for ticks"}]
    g = mined.knowledge_graph(docs)
    kinds = {(e["source"], e["target"]): e["kind"] for e in g["edges"]}
    assert any(k == "EXTRACTED" for k in kinds.values())
    path = mined.graph_path(g, "Devon", "Redis")
    assert path[0] == "Devon" and path[-1] == "Redis"
    ex = mined.graph_explain(g, "Redis")
    assert ex["degree"] >= 2 and ex["connections"]
    assert "Redis" in mined.graph_report(g)

def test_n8n_workflow_nodes_if_filter_error_branch():
    wf = {"name": "t", "nodes": [
        {"name": "Start", "type": "manual"},
        {"name": "Set", "type": "set", "params": {"fields": {"n": "{{$json.n}}"}}},
        {"name": "Big", "type": "if", "params": {"field": "n", "op": ">", "value": 2}},
        {"name": "Label", "type": "set", "params": {"fields": {"label": "big"}}},
        {"name": "Small", "type": "set", "params": {"fields": {"label": "small"}}}],
        "connections": {"Start": ["Set"], "Set": ["Big"],
                        "Big": {"true": ["Label"], "false": ["Small"]}}}
    assert mined.validate_workflow(wf)["ok"]
    r = mined.run_workflow(wf, [{"n": 5}, {"n": 1}])
    labels = sorted(x["label"] for x in r["output"])
    assert labels == ["big", "small"]
    assert [e["node"] for e in r["executions"]] == \
        ["Start", "Set", "Big", "Label", "Small"]
    bad = {"nodes": [{"name": "A", "type": "nope"}], "connections": {}}
    assert not mined.validate_workflow(bad)["ok"]
    cyc = {"nodes": [{"name": "A", "type": "set"}, {"name": "B", "type": "set"}],
           "connections": {"A": ["B"], "B": ["A"]}}
    assert not mined.validate_workflow(cyc)["ok"]

def test_spec_qa_skill_gates():
    weak = mined.spec_gate({"title": "X"})
    assert not weak["ok"] and "acceptance" in " ".join(weak["missing"])
    strong = mined.spec_gate({
        "title": "Scrape", "problem": "pages are shells", "users": ["owner"],
        "acceptance": ["markdown returned"], "non_goals": ["no vendoring"],
        "plan": ["module", "wire"], "tasks": ["test first"],
        "constitution": ["never stub"], "evidence": ["pytest green"],
        "neighbours": ["browser tests"]})
    assert strong["ok"] and strong["stage"] == "ready-to-ship"
    qa = mined.qa_gate([{"severity": "blocker", "title": "crash"},
                        {"severity": "minor", "title": "typo"}],
                       evidence=["screenshot"])
    assert qa["verdict"] == "no-ship" and qa["blockers"] == 1
    sk = mined.parse_skill("---\nname: webapp-testing\ndescription: Test web apps with Playwright. Use when verifying UI.\n---\nBody")
    assert sk["ok"] and sk["name"] == "webapp-testing"
    assert not mined.parse_skill("no frontmatter")["ok"]
    route = mined.route_skill("debug this failing test systematically")
    assert route and route[0]["name"] in ("systematic-debugging",
                                          "test-driven-development")

def test_app_wiring_browser_scrape_map_chat_and_api(monkeypatch):
    monkeypatch.setattr(app, "_browser_guard", lambda u: u)
    monkeypatch.setattr(app, "_browser_fetch",
                        lambda u, cookies=None, data=None:
                        (u, HTML, {}, 200))
    r = app.browser_action("scrape", url="https://example.com/docs/")
    assert r["ok"] and "# Guide" in r["scrape"]["markdown"]
    r2 = app.browser_action("map", url="https://example.com/docs/")
    assert "https://example.com/next" in r2["urls"]
    out = app.mined_action("spec_gate", payload={"title": "X"})
    assert out["ok"] and not out["result"]["ok"]
    out = app.mined_action("workflow_run", payload={
        "workflow": {"nodes": [{"name": "S", "type": "set",
                                "params": {"fields": {"a": 1}}}],
                     "connections": {}}, "items": [{}]})
    assert out["result"]["output"] == [{"a": 1}]
    assert "mined" in app.HTML and "browser-scrape" in app.HTML
    reg = app._tool_registry(app._blank(), False)
    for t in ("scrape", "map", "docs", "graph", "spec_gate"):
        assert t in reg, t

def test_chat_scrape_command(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "_browser_guard", lambda u: u)
    monkeypatch.setattr(app, "_browser_fetch",
                        lambda u, cookies=None, data=None: (u, HTML, {}, 200))
    r = app.chat("scrape https://example.com/docs/")
    assert "Guide" in r["reply"] and r["tool"] == "browser.scrape"
