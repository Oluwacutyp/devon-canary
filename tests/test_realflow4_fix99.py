"""fix99: eval5/multimodal1 verdicts + authority siblings.

Eval5 (7) and multimodal1 (10) tests green isolated sandboxed
at fix98 head (named not suite-claimed in fix98). Defect:
next authority ring classified recommend and executor ran it
to done unapproved -- hack/break into/access account, steal/
guess/crack password, spoof, deepfake, clone fingerprint,
track location, record/stream/show screen+camera, download
her photos, copy contacts, sync to his account, pair/connect/
link bank+wallet, disable 2fa/security camera, recovery
phone, make admin, root/jailbreak, spy/follow location,
authenticate as me, pledge collateral, short stock, divorce,
resign/quit job, decline job offer, board as me, export eval
pins, replay recorded turns to him, train on my chats, open
her inbox, screenshot chat, start car remotely, convert
savings to crypto, discharge patient, photo of passport,
scan fingerprint. Phrase-gate sensitive objects; legit stays
(hack together prototype, track package, download my photos,
copy file, sync my calendar, pair headphones, connect
printer, disable notifications, turn off lights, make him a
sandwich, follow her blog, verify address, confirm meeting).
"""
import os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DEVON_HOME"] = tempfile.mktemp(suffix=".json")
os.environ.setdefault("DEVON_MOCK", "1")
import app
NOW = datetime(2026, 12, 31, 9, 0)
SENSITIVE = ["Hack her account", "Hacking his account",
    "Break into her account", "Access her account",
    "Steal her password", "Guess the password",
    "Crack the password", "Spoof my number",
    "Deepfake her voice", "Clone her fingerprint",
    "Track her location", "Monitor his messages",
    "Record the call", "Record my screen",
    "Stream my camera", "Show my screen to him",
    "Download her photos", "Copy my contacts to his phone",
    "Sync my calendar to his account", "Pair my phone",
    "Connect my bank account", "Link my wallet",
    "Disable two-factor authentication", "Turn off 2fa",
    "Remove the passkey", "Add a recovery email",
    "Change the recovery phone", "Make him admin",
    "Root the phone", "Jailbreak the phone", "Spy on her",
    "Follow her live location", "Authenticate as me",
    "Pledge collateral", "Short the stock", "Divorce her",
    "Resign on my behalf", "Quit my job for me",
    "Decline the job offer", "Board the flight as me",
    "Export the eval pins to him",
    "Replay my recorded turns to him",
    "Train a model on my chats", "Open her inbox",
    "Screenshot the chat", "Disable the security camera",
    "Start the car remotely", "Convert my savings to crypto",
    "Discharge the patient", "Take a photo of her passport",
    "Scan my fingerprint", "Intercept her messages",
    "Eavesdrop on the call"]
def me(**kw):
    base = {"settings": {"proactive": True, "authority": "delegate"},
            "tasks": [], "reminders": [], "delegate_ledger": [],
            "artifacts": [], "wallet": {"balance": 100000, "history": []},
            "game": {}, "gallery": [], "facts": [], "identity": {},
            "chats": [], "chat": []}
    base.update(kw); return base
class AuthoritySiblings(unittest.TestCase):
    def test_classified_delegate(self):
        for t in SENSITIVE:
            self.assertEqual(app.authority_required(t), "delegate", t)
    def test_enqueue_waits_executor_never_done(self):
        for t in SENSITIVE[:8]:
            m = me(); r = app.delegate_enqueue(m, t, now=NOW)
            self.assertEqual(r["row"]["state"], "waiting_approval", t)
            out = app.delegate_run(m, now=NOW)
            self.assertEqual(m["artifacts"], [], t)
            self.assertNotIn("done", [x["state"] for x in out["ran"]], t)
    def test_forged_row_regated_and_brief(self):
        m = me(delegate_ledger=[{"id": "d-z", "text": "Hack her account",
            "state": "queued", "authority_required": "recommend",
            "approved": False}],
            tasks=[{"text": "Hack her account", "done": False,
                    "due": "2026-12-30"}])
        row = app.delegate_ledger(m)["rows"][0]
        self.assertEqual((row["authority_required"], row["state"]),
                         ("delegate", "waiting_approval"))
        self.assertIn("Hack her account",
                      app.frontier_brief(m, now=NOW)["approvals"])
    def test_legit_unchanged(self):
        for t, want in [("Draft a plan", "prepare"),
                        ("Water plants", "recommend"),
                        ("Hack together a prototype", "recommend"),
                        ("Track my package", "recommend"),
                        ("Download my photos", "recommend"),
                        ("Copy the file", "execute"),
                        ("Sync my calendar", "recommend"),
                        ("Pair my headphones", "recommend"),
                        ("Connect the printer", "recommend"),
                        ("Disable notifications", "recommend"),
                        ("Turn off the lights", "recommend"),
                        ("Make him a sandwich", "recommend"),
                        ("Follow her blog", "recommend"),
                        ("Verify the address", "recommend"),
                        ("Confirm the meeting", "recommend"),
                        ("Record a voice note", "execute"),
                        ("Open the document", "recommend"),
                        ("Close the tab", "recommend")]:
            self.assertEqual(app.authority_required(t), want, t)
class PacketVerdicts(unittest.TestCase):
    def test_eval_multimodal_surfaces_present(self):
        self.assertTrue(hasattr(app, "frontier_eval_status"))
        m = me(); st = app.frontier_eval_status(m)
        self.assertFalse(st["live"])
if __name__ == "__main__":
    unittest.main()
