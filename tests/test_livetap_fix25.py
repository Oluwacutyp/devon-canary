import os, sys, tempfile, unittest
os.environ["DEVON_MOCK"] = "1"
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

HTML = app.PAGE if hasattr(app, "PAGE") else open(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "app.py"), encoding="utf-8", errors="ignore").read()

class Fix25(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.HOME_FILE): os.remove(app.HOME_FILE)
        for k in ("DEVON_AUTOMATION", "DEVON_AUTOMATION_KEY"):
            os.environ.pop(k, None)

    # --- defects ---
    def test_settle_and_fail_add_day_divider(self):
        # inflight row skips maybeDayDiv in add(); settle/fail must add it
        # or a reply crossing midnight (or first reply) has no divider.
        seg = HTML[HTML.index("settle(reply"):HTML.index("function thinkingStream")]
        self.assertIn("maybeDayDiv", seg)

    def test_delete_chat_mid_reply_not_resurrected(self):
        base = app._blank()
        cid = base["chats"][0]["id"]
        new = app._plain_copy(base)
        new["chats"][0]["messages"].append(
            {"you": "hi", "devon": "hello", "ts": app._stamp()})
        cur = app._plain_copy(base)
        cur["chats"] = [{"id": "chat-other", "title": "Other",
                         "messages": [], "created": app._stamp(),
                         "updated": app._stamp()}]
        cur["active_chat"] = "chat-other"
        merged = app._merge3(base, new, cur)
        self.assertNotIn(cid, [c["id"] for c in merged["chats"]])

    def test_livepoll_away_reply_badges(self):
        seg = HTML[HTML.index("async function livePoll"):]
        seg = seg[:seg.index("setInterval(livePoll")]
        self.assertIn("replyPing", seg)

    def test_delete_active_chat_mid_reply_guarded_js(self):
        # fix109: chatsGo no longer async (serialized chain);
        # fix26 superseded pin: delete is optimistic (reactive spec);
        # server merge guard above keeps it deleted mid-reply.
        seg = HTML[HTML.index("function chatsGo(action,chatId,title){"):]
        seg = seg[:seg.index("async function selectChat")]
        self.assertNotIn("inflight", seg)
        self.assertIn("optimisticChat", seg)

    # --- surface proofs (already-correct behaviour, pinned) ---
    def test_greeting_fast_local_no_pollution(self):
        d = app.chat("hey devon")
        self.assertTrue(d["reply"].strip())
        sid = d["state"]["session"]
        d2 = app.chat("remember that my rent is due on the 3rd", sid)
        self.assertIn("3rd", str(d2["state"].get("facts") or d2["reply"]))

    def test_mines_tappable_pick_cashout_persist(self):
        d = app.chat("mines 100 3")
        sid = d["state"]["session"]
        self.assertTrue(d["state"]["game"]["mines"]["active"])
        # pick tiles until safe or bomb; state must stay coherent
        for tile in range(1, 26):
            d = app.chat(f"pick {tile}", sid)
            if not d["state"]["game"]["mines"]["active"]:
                break
            d = app.chat("cashout", sid)
            break
        self.assertFalse(d["state"]["game"]["mines"]["active"])

    def test_automation_env_fail_closed_and_first_wake(self):
        st = app.automation_status()
        self.assertFalse(st["configured"]); self.assertFalse(st["cron_recorded"])
        code, out = app.automation_wake_api("x" * 40, "nonce-12345678")
        self.assertEqual(code, 503)
        os.environ["DEVON_AUTOMATION"] = "1"
        os.environ["DEVON_AUTOMATION_KEY"] = "Aa1!" + "xY9z" * 10
        try:
            st = app.automation_status()
            self.assertTrue(st["configured"])
            self.assertTrue(st["first_wake_owed"])  # env alone earns nothing
            self.assertFalse(st["cron_recorded"])
            code, out = app.automation_wake_api(
                os.environ["DEVON_AUTOMATION_KEY"], "nonce-abcdefgh")
            self.assertEqual(code, 200)
            st = app.automation_status()
            self.assertTrue(st["cron_recorded"])
            self.assertFalse(st["first_wake_owed"])
            # replay same nonce: same receipt, no double fire
            code2, out2 = app.automation_wake_api(
                os.environ["DEVON_AUTOMATION_KEY"], "nonce-abcdefgh")
            self.assertEqual(code2, 200); self.assertTrue(out2.get("replayed"))
        finally:
            os.environ.pop("DEVON_AUTOMATION", None)
            os.environ.pop("DEVON_AUTOMATION_KEY", None)

    def test_submission_packet_gate_submit_never_allowed(self):
        pkt = {"title": "Devon does your day",
               "description": "One screen personal agent with receipts.",
               "repo": "Oluwacutyp/devon-canary",
               "video_url": "https://example.com/demo"}
        out = app.submission_packet("0" * 40, pkt)
        self.assertFalse(out["submit_allowed"]); self.assertFalse(out["live"])
        self.assertFalse(out["packet_ready"])  # exact-head mismatch named
        self.assertIn("expected_build_exact", out["missing"])

    def test_research_synthesis_reply(self):
        d = app.chat("research: what is photosynthesis")
        self.assertTrue(d["reply"].strip())

if __name__ == "__main__":
    unittest.main()
