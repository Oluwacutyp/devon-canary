"""Lane F: Gemini toolkit mining — DESIGN.md/A2UI/DevTools-snapshot/
LangExtract/plan-verify/skills/A2A/ADK-workflow/discovery/edge-offline.
Adapted patterns, stdlib only, per-user scoped, no decorative surfaces."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app


_ORIG_GW = app.brain_gateway


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app.brain_gateway = lambda: ""   # deterministic, no live brain
        self.sess = app.personal_state("")["session"]

    def tearDown(self):
        app.brain_gateway = _ORIG_GW


class DesignMd(Base):
    def test_default_design_lints_clean_and_css_resolves_refs(self):
        out = app.toolkit_action("design", self.sess)
        self.assertTrue(out["ok"])
        self.assertEqual(out["lint"]["summary"]["errors"], 0)
        self.assertIn("--color-primary:#7c3aed", out["css"].replace(" ", ""))
        self.assertIn("name: Devon Aurora", out["design_md"])
        # owner law: no black background token
        self.assertNotIn("#000000", out["design_md"].lower())

    def test_parse_lint_catches_broken_ref_contrast_and_black_bg(self):
        md = """---
name: Broken
colors:
  primary: "#777777"
  neutral: "#000000"
  ink: "#888888"
components:
  button-primary:
    backgroundColor: "{colors.missing}"
    textColor: "#ffffff"
---
## Overview
Broken on purpose.
"""
        out = app.toolkit_action("design_lint", self.sess, text=md)
        msgs = " ".join(f["message"] for f in out["lint"]["findings"])
        self.assertGreaterEqual(out["lint"]["summary"]["errors"], 2)
        self.assertIn("missing", msgs)
        self.assertIn("contrast", msgs.lower())

    def test_design_set_persists_per_user_and_diff(self):
        md = app.toolkit_action("design", self.sess)["design_md"].replace(
            "#7c3aed", "#6d28d9")
        out = app.toolkit_action("design_set", self.sess, text=md)
        self.assertTrue(out["saved"])
        self.assertIn("primary", json.dumps(out["diff"]))
        again = app.toolkit_action("design", self.sess)
        self.assertIn("#6d28d9", again["design_md"])
        other = app.personal_state("guest:other-toolkit")["session"]
        self.assertIn("#7c3aed",
                      app.toolkit_action("design", other)["design_md"])


class A2UI(Base):
    def test_build_ui_from_real_tasks_renders_safe_html(self):
        app.tasks_action("add", self.sess, text="ship the toolkit")
        out = app.toolkit_action("build_ui", self.sess, kind="tasks")
        self.assertTrue(out["ok"])
        surf = out["surface"]
        self.assertEqual(surf["messages"][0]["createSurface"]["catalogId"],
                         app.A2UI_CATALOG_ID)
        comps = surf["messages"][1]["updateComponents"]["components"]
        self.assertTrue(any(c["component"] == "Card" for c in comps))
        self.assertIn("ship the toolkit", out["html"])
        self.assertNotIn("<script", out["html"].lower())

    def test_a2ui_validation_rejects_code_unknown_and_dangling(self):
        bad = [{"id": "root", "component": "Card", "child": "x"},
               {"id": "x", "component": "Script", "code": "alert(1)"}]
        out = app.toolkit_action("a2ui_validate", self.sess,
                                 payload={"components": bad})
        self.assertFalse(out["valid"])
        joined = " ".join(out["errors"])
        self.assertIn("Script", joined)
        bad2 = [{"id": "root", "component": "Column", "children": ["ghost"]}]
        out2 = app.toolkit_action("a2ui_validate", self.sess,
                                  payload={"components": bad2})
        self.assertFalse(out2["valid"])
        self.assertIn("ghost", " ".join(out2["errors"]))

    def test_a2ui_data_binding_and_event_allowlist(self):
        comps = [{"id": "root", "component": "Column",
                  "children": ["t", "b"]},
                 {"id": "t", "component": "Text",
                  "text": {"path": "/name"}, "variant": "h2"},
                 {"id": "b", "component": "Button", "label": "Go",
                  "action": {"event": {"name": "open_tasks"}}}]
        out = app.toolkit_action(
            "a2ui_render", self.sess,
            payload={"components": comps, "data": {"name": "<b>Ada</b>"}})
        self.assertTrue(out["valid"])
        self.assertIn("&lt;b&gt;Ada", out["html"])
        self.assertIn('data-a2ui-action="open_tasks"', out["html"])


class DevToolsBrowser(Base):
    HTML_PAGE = ("<html lang='en'><head><title>Shop</title></head><body>"
                 "<h1>Welcome</h1><a href='/buy'>Buy now</a>"
                 "<form action='/search'><input name='q' type='text'>"
                 "<button>Search</button></form>"
                 "<img src='/x.png'></body></html>")

    def _open(self):
        orig_g, orig_f = app._browser_guard, app._browser_fetch
        app._browser_guard = lambda u: u
        app._browser_fetch = lambda url, cookies=None, data=None: (
            url, self.HTML_PAGE, {}, 200)
        try:
            return app.browser_action("open", self.sess,
                                      url="https://example.com/")
        finally:
            app._browser_guard, app._browser_fetch = orig_g, orig_f

    def test_snapshot_uids_network_audit_wait_for(self):
        out = self._open()
        page = out["page"]
        snap = page["snapshot"]
        self.assertTrue(any(e["role"] == "link" and e["name"] == "Buy now"
                            and e["uid"].startswith("e")
                            for e in snap["elements"]))
        self.assertIn("link \"Buy now\"", snap["text"])
        self.assertIn("network", page)
        self.assertIn("performance", page)
        audit = app.browser_action("audit", self.sess)
        issues = " ".join(i["issue"] for i in audit["audit"]["issues"])
        self.assertIn("alt", issues)          # img without alt
        self.assertIn("viewport", issues)     # no viewport meta
        ok = app.browser_action("wait_for", self.sess, text="Welcome")
        self.assertTrue(ok["found"])
        miss = app.browser_action("wait_for", self.sess, text="Checkout done")
        self.assertFalse(miss["found"])
        self.assertIn("fix", miss)            # self-healing error shape

    def test_fill_form_by_uid_and_unknown_action_fix(self):
        self._open()
        snap = app.browser_action("snapshot", self.sess)
        uid = next(e["uid"] for e in snap["snapshot"]["elements"]
                   if e["role"] == "textbox")
        orig_g, orig_f = app._browser_guard, app._browser_fetch
        seen = {}
        app._browser_guard = lambda u: u
        def fake(url, cookies=None, data=None):
            seen["url"] = url
            return url, "<title>Results</title>done", {}, 200
        app._browser_fetch = fake
        try:
            out = app.browser_action("fill_form", self.sess,
                                     fields={uid: "purple shoes"})
        finally:
            app._browser_guard, app._browser_fetch = orig_g, orig_f
        self.assertIn("q=purple+shoes", seen["url"])
        self.assertEqual(out["page"]["title"], "Results")
        with self.assertRaises(ValueError) as cm:
            app.browser_action("teleport", self.sess)
        self.assertIn("Fix:", str(cm.exception))


class LangExtract(Base):
    def test_grounded_spans_exact_and_chunked(self):
        text = ("Ada paid ₦50,000 on 2026-12-30 at 09:30, email "
                 "ada@example.com, see https://example.com/x — 25% off. "
                 + "filler words here. " * 400
                 + "Then Bob paid $20 on 31 Dec 2026.")
        out = app.toolkit_action("extract", self.sess, text=text)
        xs = out["extractions"]
        self.assertTrue(xs)
        for x in xs:
            self.assertEqual(text[x["start"]:x["end"]], x["text"])
        classes = {x["class"] for x in xs}
        self.assertTrue({"email", "url", "money", "date", "percent"}
                        <= classes)
        money = [x for x in xs if x["class"] == "money"]
        self.assertEqual(len(money), 2)       # chunk overlap deduped
        self.assertIn("<mark", out["visual_html"])

    def test_custom_schema_class_and_bad_regex_refused(self):
        out = app.toolkit_action(
            "extract", self.sess, text="order ZX-1234 and ZX-9999 shipped",
            payload={"classes": {"order_id": r"ZX-\d{4}"}})
        self.assertEqual([x["text"] for x in out["extractions"]
                          if x["class"] == "order_id"],
                         ["ZX-1234", "ZX-9999"])
        with self.assertRaises(ValueError):
            app.toolkit_action("extract", self.sess, text="x",
                               payload={"classes": {"bad": "([unclosed"}})


class PlanVerify(Base):
    def test_goldfish_blocks_unverified_destructive_plan(self):
        plan = "1. Delete the old database\n2. Ship it to production"
        out = app.toolkit_action("plan_review", self.sess, text=plan)
        self.assertEqual(out["verdict"], "blocked")
        msgs = " ".join(f["message"] for f in out["findings"]).lower()
        self.assertIn("verif", msgs)
        self.assertIn("rollback", msgs)
        with self.assertRaises(ValueError):
            app.toolkit_action("plan_approve", self.sess,
                               payload={"review_id": out["review_id"]})

    def test_good_plan_passes_and_approves(self):
        plan = ("Define: spec the export. Plan: small slices. "
                "Build the exporter. Verify with tests and a live check. "
                "Review the diff. Ship behind a flag with rollback ready.")
        out = app.toolkit_action("plan_review", self.sess, text=plan)
        self.assertEqual(out["verdict"], "pass")
        ok = app.toolkit_action("plan_approve", self.sess,
                                payload={"review_id": out["review_id"]})
        self.assertTrue(ok["approved"])


class Skills(Base):
    SKILL = """---
name: invoice-chaser
description: Chase unpaid invoices politely
triggers: invoice, unpaid
---
Always quote the invoice number and due date. Never threaten.
"""
    def test_skill_install_progressive_disclosure_and_match(self):
        out = app.toolkit_action("skill_add", self.sess, text=self.SKILL)
        self.assertTrue(out["ok"])
        idx = app.toolkit_action("skills", self.sess)["skills"]
        mine = next(s for s in idx if s["name"] == "invoice-chaser")
        self.assertNotIn("Never threaten", json.dumps(mine))  # body on demand
        hit = app.toolkit_action("skill_match", self.sess,
                                 text="chase this unpaid invoice")
        self.assertEqual(hit["matched"][0]["name"], "invoice-chaser")
        self.assertIn("Never threaten", hit["matched"][0]["body"])
        # built-ins present (adapted patterns)
        names = {s["name"] for s in idx}
        self.assertTrue({"deep-research", "frontend-design", "modern-web",
                         "plan-verify", "browser-debug"} <= names)

    def test_skill_secret_and_bad_frontmatter_refused(self):
        with self.assertRaises(ValueError):
            app.toolkit_action("skill_add", self.sess,
                               text=self.SKILL + "\napi_key = sk-" + "1234567890abcdefghij")
        with self.assertRaises(ValueError):
            app.toolkit_action("skill_add", self.sess, text="no frontmatter")

    def test_modern_web_scan(self):
        html = ("<script>document.write('x'); var x=new XMLHttpRequest();"
                "</script><marquee>hi</marquee><div onclick='go()'>x</div>")
        out = app.toolkit_action("modern_scan", self.sess, text=html)
        found = {f["pattern"] for f in out["findings"]}
        self.assertTrue({"document.write", "XMLHttpRequest", "marquee",
                         "inline-handler"} <= found)
        self.assertTrue(all(f["modern"] for f in out["findings"]))


class A2AAdkDiscovery(Base):
    def test_agent_card_and_jsonrpc_task_lifecycle(self):
        card = app.agent_card("https://devon.example")
        self.assertEqual(card["name"], "Devon")
        self.assertTrue(any(s["id"] == "research" for s in card["skills"]))
        self.assertIn("protocolVersion", card)
        out = app.toolkit_action("a2a", self.sess, payload={
            "jsonrpc": "2.0", "id": 1, "method": "message/send",
            "params": {"message": {"role": "user", "parts": [
                {"kind": "text", "text": "design system"}]}}})
        task = out["result"]
        self.assertEqual(task["status"]["state"], "completed")
        self.assertIn("Devon Aurora", json.dumps(task))
        got = app.toolkit_action("a2a", self.sess, payload={
            "jsonrpc": "2.0", "id": 2, "method": "tasks/get",
            "params": {"id": task["id"]}})
        self.assertEqual(got["result"]["id"], task["id"])
        bad = app.toolkit_action("a2a", self.sess, payload={
            "jsonrpc": "2.0", "id": 3, "method": "nope", "params": {}})
        self.assertIn("error", bad)

    def test_adk_workflow_sequential_state_and_loop_cap(self):
        wf = {"name": "extract-then-check", "kind": "sequential", "nodes": [
            {"name": "pull", "tool": "extract",
             "args": {"text": "pay $5 to a@b.com"}, "output_key": "found"},
            {"name": "gate", "tool": "plan_review",
             "args": {"text": "Build it. Verify with tests. Ship with rollback."},
             "output_key": "verdict"}]}
        out = app.toolkit_action("workflow_run", self.sess, payload=wf)
        self.assertTrue(out["ok"])
        self.assertIn("found", out["state"])
        self.assertEqual(out["state"]["verdict"]["verdict"], "pass")
        self.assertTrue(out["events"])
        with self.assertRaises(ValueError):
            app.toolkit_action("workflow_run", self.sess, payload={
                "kind": "loop", "max_iterations": 99, "nodes": [
                    {"name": "x", "tool": "calc", "args": {"expr": "1+1"}}]})
        with self.assertRaises(ValueError):
            app.toolkit_action("workflow_run", self.sess, payload={
                "kind": "sequential", "nodes": [
                    {"name": "x", "tool": "shell", "args": {}}]})

    def test_discovery_parse_openapi_and_google(self):
        doc = {"openapi": "3.0.0", "info": {"title": "Demo"},
               "servers": [{"url": "https://api.example.com"}],
               "paths": {"/items/{id}": {"get": {"operationId": "getItem",
                          "summary": "one item"}},
                         "/items": {"post": {"operationId": "makeItem"}}}}
        out = app.toolkit_action("discovery_parse", self.sess, payload=doc)
        ops = {o["id"] for o in out["operations"]}
        self.assertEqual(ops, {"getItem", "makeItem"})
        gdoc = {"name": "gmail", "rootUrl": "https://gmail.googleapis.com/",
                "resources": {"users": {"resources": {"messages": {
                    "methods": {"list": {"id": "gmail.users.messages.list",
                    "path": "gmail/v1/users/{userId}/messages",
                    "httpMethod": "GET"}}}}}}}
        out2 = app.toolkit_action("discovery_parse", self.sess, payload=gdoc)
        self.assertEqual(out2["operations"][0]["method"], "GET")
        self.assertIn("messages", out2["operations"][0]["path"])


class EdgeAndContext(Base):
    def test_offline_capabilities_and_device_plan_honest(self):
        out = app.toolkit_action("overview", self.sess)
        self.assertIn("offline", out)
        self.assertTrue(out["offline"]["local_tasks"])
        self.assertIn("vision", out["offline"])
        plan = app.toolkit_action("device_plan", self.sess,
                                  text="open maps and route home")
        self.assertEqual(plan["status"], "queued-no-device")
        steps = " ".join(s["step"] for s in plan["steps"]).lower()
        self.assertIn("observe", steps)
        self.assertIn("verify", steps)

    def test_context_file_checkpoint_restore_and_confirm_policy(self):
        app.toolkit_action("context_set", self.sess,
                           text="Always answer in Nigerian Pidgin for greetings.")
        got = app.toolkit_action("context", self.sess)
        self.assertIn("Pidgin", got["context"])
        cp = app.toolkit_action("checkpoint", self.sess)
        app.tasks_action("add", self.sess, text="after checkpoint")
        app.toolkit_action("checkpoint_restore", self.sess,
                           payload={"checkpoint_id": cp["checkpoint_id"]})
        tasks = [t["text"] for t in app.personal_state(self.sess)["tasks"]]
        self.assertNotIn("after checkpoint", tasks)
        pol = app.toolkit_action("confirm_policy", self.sess,
                                 payload={"mode": "confirm-all"})
        self.assertEqual(pol["mode"], "confirm-all")
        with self.assertRaises(ValueError):
            app.toolkit_action("confirm_policy", self.sess,
                               payload={"mode": "yolo-forever"})

    def test_harness_eval_scores_deterministic_cases(self):
        out = app.toolkit_action("harness_eval", self.sess, payload={
            "cases": [{"input": "calc 2+3", "expect": "5"},
                      {"input": "design system", "expect": "Devon Aurora"}]})
        self.assertEqual(out["passed"], 2)
        self.assertTrue({"system_prompt", "guardrails", "memory",
                         "tools", "skills", "subagents"}
                        <= set(out["harness"]))


class ChatAndSurface(Base):
    def test_chat_commands(self):
        r = app.chat("design system", self.sess)
        self.assertIn("Devon Aurora", r["reply"])
        self.assertEqual(r["tool"], "toolkit.design")
        r = app.chat("extract: pay $9 to ada@example.com on 2026-12-30",
                     self.sess)
        self.assertIn("ada@example.com", r["reply"])
        r = app.chat("plan check: delete prod then ship", self.sess)
        self.assertIn("blocked", r["reply"].lower())
        r = app.chat("build ui: tasks", self.sess)
        self.assertIn("agent ui", r["reply"].lower())
        r = app.chat("skills", self.sess)
        self.assertIn("deep-research", r["reply"])

    def test_state_health_and_page_markers(self):
        st = app.personal_state(self.sess)
        self.assertIn("toolkit", st)
        self.assertIn("design", st["toolkit"])
        self.assertIn("designmd", app.toolkit_status())
        self.assertIn('data-page="toolkit"', app.HTML)
        self.assertIn('id="page-toolkit"', app.HTML)
        self.assertIn("/api/toolkit", app.HTML)
        self.assertIn("/.well-known/agent-card.json", app.HTML + str(
            app.agent_card()))

    def test_scope_isolation(self):
        app.toolkit_action("skill_add", self.sess, text=Skills.SKILL)
        other = app.personal_state("guest:iso-toolkit")["session"]
        names = {s["name"] for s in
                 app.toolkit_action("skills", other)["skills"]}
        self.assertNotIn("invoice-chaser", names)


if __name__ == "__main__":
    unittest.main()
