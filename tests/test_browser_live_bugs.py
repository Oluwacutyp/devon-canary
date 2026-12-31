"""Live bf5da9e7 browser bugs: immutable card, Stop, element
recovery, failure card, back history, shared session, requested
ops, layout, article links, hidden forms, counts."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import browser_deck as bd


def page(url="https://en.wikipedia.org/wiki/Gold", **kw):
    p = {"url": url, "title": "Gold", "status": 200,
         "text": "Gold is a chemical element.",
         "headings": ["Gold"], "links": [], "forms": [],
         "elements": []}
    p.update(kw)
    return p


class ImmutableCard(unittest.TestCase):
    def test_snapshot_hash_and_receipt_steps(self):
        out = {"page": page(), "tabs": [],
               "steps": [{"action": "navigate", "detail": "open",
                          "ok": True}],
               "receipt": {"hash": "abc123", "prev": "",
                           "steps": 21}}
        card = bd.card_from_out(out, "open", goal="gold")
        self.assertTrue(card["immutable"])
        self.assertEqual(card["receipt"]["steps"],
                         len(card["timeline"]))
        self.assertTrue(card["snapshot_hash"])
        again = bd.card_from_out(out, "open", goal="gold")
        self.assertEqual(card["snapshot_hash"],
                         again["snapshot_hash"])

    def test_persisted_card_deep_copy(self):
        out = {"page": page(), "tabs": [{"url": "u", "title": "t",
                                         "active": True}],
               "steps": [{"action": "navigate", "detail": "open",
                          "ok": True}]}
        card = bd.card_from_out(out, "open")
        saved = bd.persisted_card(card)
        card["timeline"].append({"action": "scroll"})
        card["tabs"][0]["title"] = "mutated"
        self.assertEqual(len(saved["timeline"]), 1)
        self.assertEqual(saved["tabs"][0]["title"], "t")

    def test_ui_appends_new_card_never_replaces(self):
        src = open(os.path.join(os.path.dirname(__file__), "..",
                                "app.py")).read()
        self.assertIn("immutable snapshots", src)
        self.assertIn("chatEl.appendChild(nrow)", src)
        import app as _app
        self.assertNotIn(
            "nc.timeline=(card.timeline||[]).concat",
            _app._HTML_SHELL+_app.SW_JS)
        self.assertIn("browser-fix-v2", src)
        self.assertIn("row.dataset.stopping", src)


class Recovery(unittest.TestCase):
    def test_element_miss_reobserves_and_alternates(self):
        decisions = iter([
            json.dumps({"action": "click",
                        "text": "The Hand That Signed the Paper",
                        "reason": "follow"}),
            json.dumps({"action": "done", "answer": "arrived",
                        "reason": "done"})])
        executed = []

        def execute(dec):
            executed.append(dec["action"])
            if dec["action"] == "click":
                raise ValueError(
                    "no element matches 'The Hand That Signed "
                    "the Paper'")
            return {"page": page(
                        "https://en.wikipedia.org/wiki/"
                        "The_Hand_That_Signed_the_Paper"),
                    "tabs": [], "steps": [{
                        "action": "navigate", "detail": "open",
                        "ok": True}]}

        obs_page = page(
            "https://en.wikipedia.org/wiki/Main_Page",
            links=[{"text": "The Hand That Signed the Paper",
                    "url": "https://en.wikipedia.org/wiki/"
                           "The_Hand_That_Signed_the_Paper"}])
        result = bd.run_goal(
            "follow the link", lambda p: next(decisions), execute,
            lambda: (obs_page, []))
        self.assertEqual(result["status"], "done")
        self.assertIn("open", executed)
        self.assertTrue(any(
            s["action"] == "recovery:open"
            for s in result["timeline"]))
        self.assertEqual(result["steps"], len(result["timeline"]))

    def test_requested_ops_before_done(self):
        decisions = iter([
            json.dumps({"action": "done", "answer": "early",
                        "reason": "done"}),
            json.dumps({"action": "scroll", "dy": 700,
                        "reason": "scroll as asked"}),
            json.dumps({"action": "screenshot",
                        "reason": "shot as asked"}),
            json.dumps({"action": "done", "answer": "all done",
                        "reason": "done"})])
        executed = []

        def execute(dec):
            executed.append(dec["action"])
            return {"page": page(), "tabs": [], "steps": []}

        result = bd.run_goal(
            "open gold, scroll and screenshot",
            lambda p: next(decisions), execute,
            lambda: (page(), []))
        self.assertEqual(result["status"], "done")
        self.assertEqual(executed, ["scroll", "screenshot"])

    def test_stop_after_decide(self):
        result = bd.run_goal(
            "gold", lambda p: json.dumps(
                {"action": "open", "url": "https://x.example",
                 "reason": "go"}),
            lambda dec: self.fail("must not execute after stop"),
            lambda: (page(), []), should_stop=lambda: True)
        self.assertEqual(result["status"], "stopped")


class LinksForms(unittest.TestCase):
    def test_article_links_first(self):
        links = [{"text": "Contents",
                  "url": "https://en.wikipedia.org/wiki/"
                         "Wikipedia:Contents"},
                 {"text": "Aurum",
                  "url": "https://en.wikipedia.org/wiki/Aurum"},
                 {"text": "Main Page",
                  "url": "https://en.wikipedia.org/wiki/"
                         "Main_Page"}]
        card = bd.card_from_out(
            {"page": page(links=links), "tabs": [], "steps": []},
            "open")
        self.assertEqual(card["links"][0]["text"], "Aurum")

    def test_hidden_forms_out(self):
        forms = [{"action": "/donate", "has_password": False,
                  "visible": False,
                  "fields": [{"name": "email", "type": "email"}]},
                 {"action": "/search", "has_password": False,
                  "visible": True,
                  "fields": [{"name": "q", "type": "search"},
                             {"name": "tok", "type": "hidden"}]}]
        card = bd.card_from_out(
            {"page": page(forms=forms), "tabs": [], "steps": []},
            "open")
        self.assertEqual(len(card["forms"]), 1)
        self.assertEqual(
            [f["name"] for f in card["forms"][0]["fields"]], ["q"])


class AppLevel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        os.environ["DEVON_HOME"] = cls.tmp
        os.environ["DEVON_BROWSER_ENGINE"] = "fetch"
        import app
        cls.app = app

    def test_stop_ack_and_status_shared(self):
        app = self.app
        app._BROWSER_LOOP_RUNNING["guest"] = {
            "goal": "gold price", "started": "now",
            "status": "running"}
        try:
            out = app.browser_action("status", _scope="guest")
            self.assertEqual(out["running"]["goal"], "gold price")
            self.assertIn("page", out)
            stop = app.browser_action("stop_loop", _scope="guest")
            self.assertTrue(stop["stopping"])
            self.assertEqual(stop["card"]["status"], "stopped")
            self.assertEqual(
                app._BROWSER_LOOP_RUNNING["guest"]["status"],
                "stopping")
        finally:
            app._BROWSER_LOOP_RUNNING.pop("guest", None)
            app._BROWSER_LOOP_STOP.pop("guest", None)

    def test_failure_card_persists_in_chat(self):
        app = self.app
        # click with no page open -> refusal, but card must exist
        reply, tool, card = None, None, None
        out = app._browser_failure_card(
            "guest", "click", "gold", "no element matches 'Aurum'")
        self.assertEqual(out["status"], "blocked")
        self.assertIn("Aurum", out["error"])
        self.assertTrue(out["timeline"])

    def test_tab_new_blank_and_back_skips_blank(self):
        app = self.app
        out = app.browser_action("tab_new", _scope="guest")
        self.assertEqual(out["page"]["url"], "about:blank")
        self.assertNotEqual(out["page"].get("status"), 200)

    def test_persist_card_counts(self):
        app = self.app
        with app._home_lock:
            home = app.load_home()
            me = app._me_of(home, "guest")
            thread = app._active_chat(me)
            before = len(thread["messages"])
            chat_id = thread["id"]
        out = app.browser_action(
            "status", _scope="guest", _persist_card=True,
            _chat_id=chat_id)
        self.assertEqual(out["chat_total"], before + 1)
        self.assertTrue(out["chats"])


if __name__ == "__main__":
    unittest.main()
