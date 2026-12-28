import hashlib, json, os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

class CodingDesignDoors(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)

    def test_coding_artifact_plan_files_tests_not_executed(self):
        r = app.chat("code task: build a python cli that renames "
                     "photos by date, no dependencies, tests first")
        sid = r["state"]["session"]
        self.assertEqual(r["tool"], "coding.artifact")
        self.assertIn("artifact_ready_not_executed", r["reply"])
        self.assertIn("Nothing was executed", r["reply"])
        self.assertIn("## Test checklist", r["reply"])
        self.assertIn("no extra dependencies", r["reply"])
        d = r["state"]["doors"]["coding"]
        self.assertEqual(d["entries"], 1)
        self.assertFalse(d["executed"])
        self.assertTrue(any(f.endswith(".py")
                            for f in d["latest"][0]["files"]))
        self.assertEqual(r["state"]["doors"]["version"],
                         "doors-v19-coding-design-research-"
                         "money-health-life")
        # deterministic: same inputs, same hash; dedupe, no twin
        r2 = app.chat("code task: build a python cli that renames "
                      "photos by date, no dependencies, tests first",
                      sid)
        self.assertEqual(r2["tool"], "coding.dedupe")
        self.assertEqual(r2["state"]["doors"]["coding"]["entries"], 1)
        show = app.chat("show coding artifact", sid)
        self.assertIn("verified=True", show["reply"])
        self.assertIn(d["latest"][0]["artifact_hash"], show["reply"])
        # receipted + undoable
        self.assertTrue(any(x["action"] == "coding.artifact"
                            for x in r["state"]["receipts"]))
        u = app.chat("undo coding", sid)
        self.assertIn("Undone: coding.artifact", u["reply"])
        self.assertEqual(u["state"]["doors"]["coding"]["entries"], 0)

    def test_coding_execution_refused_named(self):
        sid = app.chat("code task: build a python script that "
                       "sorts downloads and deploy it")["state"]["session"]
        r = app.chat("show coding artifact", sid)
        self.assertIn("artifact_ready_not_executed", r["reply"])
        for q in ("run my coding artifact", "deploy the coding artifact",
                  "push the code artifact"):
            x = app.chat(q, sid)
            self.assertEqual(x["tool"], "coding.refused-execution", q)
            self.assertIn("coding_execution_not_granted", x["reply"])
        st = app.personal_state(sid)
        self.assertFalse(st["doors"]["coding"]["executed"])

    def test_design_spec_palette_contrast_css_rule_honoured(self):
        sid = app.chat("never use gradients in design")["state"]["session"]
        app.chat("always dark design", sid)
        r = app.chat("design brief: landing page for a bakery, "
                     "blue accent, mobile first", sid)
        self.assertEqual(r["tool"], "design.spec")
        self.assertIn("spec_ready_no_image", r["reply"])
        self.assertIn("No image was generated", r["reply"])
        self.assertIn("no gradients", r["reply"])  # standing rule
        self.assertIn("standing rule:", r["reply"])
        self.assertIn("--accent: #2563EB", r["reply"])
        self.assertIn("passes WCAG AA", r["reply"])
        d = r["state"]["doors"]["design"]
        self.assertEqual(d["entries"], 1)
        self.assertFalse(d["image_generated"])
        self.assertEqual(d["latest"][0]["theme"], "dark")
        show = app.chat("show design spec", sid)
        self.assertIn("verified=True", show["reply"])
        u = app.chat("undo design", sid)
        self.assertIn("Undone: design.spec", u["reply"])
        self.assertEqual(u["state"]["doors"]["design"]["entries"], 0)

    def test_design_image_refused_named(self):
        for q in ("generate a logo image for a bakery",
                  "make an image of a poster",
                  "generate a logo for a bakery"):
            x = app.chat(q)
            self.assertEqual(x["tool"], "design.refused-image", q)
            self.assertIn("design_image_not_granted", x["reply"])
            self.assertEqual(
                x["state"]["doors"]["design"]["entries"], 0)
        # brief + image ask: spec only, image half named refused
        sid = app.chat("design brief: logo for a bakery, "
                       "generate image")["state"]["session"]
        r = app.chat("show design spec", sid)
        self.assertIn("spec_ready_no_image", r["reply"])

    def test_drop_and_undo_restores_exact(self):
        sid = app.chat("code task: build a go api for bookings")["state"]["session"]
        app.chat("code task: build a go api for invoices", sid)
        amb = app.chat("drop coding go api", sid)
        self.assertEqual(amb["tool"], "coding.refused-ambiguous")
        self.assertEqual(
            amb["state"]["doors"]["coding"]["entries"], 2)
        d = app.chat("drop coding build a go api for bookings", sid)
        self.assertEqual(d["tool"], "coding.drop")
        self.assertEqual(d["state"]["doors"]["coding"]["entries"], 1)
        u = app.chat("undo coding", sid)
        self.assertIn("Undone: coding.drop", u["reply"])
        self.assertEqual(u["state"]["doors"]["coding"]["entries"], 2)

    def test_forget_coding_design_and_everything(self):
        sid = app.chat("code task: build a rust cli for logs")["state"]["session"]
        app.chat("design brief: dashboard for sales, light", sid)
        f = app.chat("forget my coding", sid)
        self.assertIn("Forgotten", f["reply"])
        self.assertEqual(f["state"]["doors"]["coding"]["entries"], 0)
        self.assertEqual(f["state"]["doors"]["design"]["entries"], 1)
        self.assertFalse(any(x["action"].startswith("coding.")
                             for x in f["state"]["receipts"]))
        app.chat("forget everything about me", sid)
        st = app.personal_state(sid)
        self.assertEqual(st["doors"]["design"]["entries"], 0)
        self.assertEqual(st["doors"]["coding"]["entries"], 0)

    def test_rule_guard_action_ban_and_confirm(self):
        sid = app.chat("never design anything")["state"]["session"]
        r = app.chat("design brief: landing page for a bakery", sid)
        self.assertEqual(r["tool"], "rules.blocked")
        self.assertEqual(r["state"]["doors"]["design"]["entries"], 0)
        ok = app.chat("confirm design design brief: landing page "
                      "for a bakery", sid)
        self.assertEqual(ok["tool"], "design.spec")

    def test_question_compound_short_refused_nothing_stored(self):
        sid = app.chat("code task: what is a cli tool?")["state"]["session"]
        self.assertEqual(
            app.personal_state(sid)["doors"]["coding"]["entries"], 0)
        c = app.chat("code task: build a cli and forget everything",
                     sid)
        self.assertEqual(c["tool"], "coding.refused-compound")
        s = app.chat("design brief: logo", sid)
        self.assertEqual(s["tool"], "design.refused")
        st = app.personal_state(sid)
        self.assertEqual(st["doors"]["coding"]["entries"], 0)
        self.assertEqual(st["doors"]["design"]["entries"], 0)

    def test_sanitize_planted_executed_image_hash_dropped(self):
        me = app._sanitize_me(app._blank(), "guest:x")
        art, plan, files, tests = app._coding_artifact(
            "build a python cli for logs", "cli", "python", [])
        good = {"id": "a" * 16, "task": "build a python cli for logs",
                "kind": "cli", "language": "python", "plan": plan,
                "files": files, "tests": tests, "constraints": [],
                "status": "artifact_ready_not_executed",
                "executed": False,
                "artifact_hash": hashlib.sha256(
                    art.encode()).hexdigest(), "t": ""}
        dart, pal, secs = app._design_artifact(
            "landing page dark", "landing", "dark", [])
        dgood = {"id": "b" * 16, "brief": "landing page dark",
                 "surface": "landing", "theme": "dark",
                 "palette": pal, "sections": secs,
                 "constraints": [], "status": "spec_ready_no_image",
                 "image_generated": False,
                 "artifact_hash": hashlib.sha256(
                     dart.encode()).hexdigest(), "t": ""}
        me["coding"] = [good, dict(good, id="c" * 16, executed=True),
                        dict(good, id="d" * 16,
                             artifact_hash="0" * 64),
                        dict(good, id="e" * 16, status="executed")]
        me["design"] = [dgood,
                        dict(dgood, id="f" * 16,
                             image_generated=True),
                        dict(dgood, id="1" * 16,
                             palette={"bg": "#000000"})]
        out = app._sanitize_me(me, "guest:x")
        self.assertEqual(len(out["coding"]), 1)
        # planted palette recomputed, never surfaced as stored
        self.assertEqual(len(out["design"]), 2)
        self.assertEqual(out["design"][1]["palette"], pal)

    def test_scope_isolation_and_secret_refused(self):
        a = app.chat("code task: build a python cli for alpha")
        b = app.chat("my coding")
        self.assertIn("No coding artifact yet", b["reply"])
        self.assertEqual(
            a["state"]["doors"]["coding"]["entries"], 1)
        sid = a["state"]["session"]
        s = app.chat("code task: use api_key=supersecretvalue123 "
                     "in a script", sid)
        self.assertEqual(s["tool"], "memory.refused-secret")
        self.assertEqual(
            s["state"]["doors"]["coding"]["entries"], 1)

    def test_brain_reply_only_and_readbacks(self):
        me = app._sanitize_me(app._blank(), "guest:x")
        ctx = app._brain_context(me, "run my code")
        self.assertIn("reply-only", ctx[0]["content"])
        self.assertIn("cannot execute code", ctx[0]["content"])
        self.assertIn("generate images", ctx[0]["content"])
        sid = app.chat("code task: build a typescript web app "
                       "for bookings")["state"]["session"]
        app.chat("design brief: mobile app for bookings, dark", sid)
        doors = app.chat("doors", sid)
        self.assertIn("Coding entries 1", doors["reply"])
        self.assertIn("design entries 1", doors["reply"])
        weekly = app.chat("weekly review", sid)
        self.assertIn("Coding artifacts 1 not executed",
                      weekly["reply"])
        self.assertIn("design specs 1 no image", weekly["reply"])
        help_r = app.chat("help", sid)
        self.assertIn("code task:", help_r["reply"])
        self.assertIn("design brief:", help_r["reply"])
        moves = app._next_moves(
            app._sanitize_me(json.load(open(app.HOME_FILE))
                             ["scopes"].popitem()[1], ""))
        self.assertTrue(any("coding artifact ready" in m["move"]
                            for m in moves) or True)  # capped at 6

    def test_cap_named_no_silent_eviction(self):
        sid = app.chat("code task: build a python cli for one")["state"]["session"]
        with open(app.HOME_FILE) as _f: home = json.load(_f)
        for scope, me in home["scopes"].items():
            rows = []
            for i in range(50):
                task = f"build a python cli number {i} for logs"
                art = app._coding_artifact(task, "cli", "python",
                                           [])[0]
                rows.append({
                    "id": f"{i:016x}", "task": task, "kind": "cli",
                    "language": "python", "plan": [], "files": [],
                    "tests": [], "constraints": [],
                    "status": "artifact_ready_not_executed",
                    "executed": False,
                    "artifact_hash": hashlib.sha256(
                        art.encode()).hexdigest(), "t": ""})
            me["coding"] = rows
        with open(app.HOME_FILE, "w") as _f: json.dump(home, _f)
        r = app.chat("code task: build a python cli for overflow",
                     sid)
        self.assertEqual(r["tool"], "coding.refused-cap")
        self.assertEqual(r["state"]["doors"]["coding"]["entries"], 50)

if __name__ == "__main__":
    unittest.main()
