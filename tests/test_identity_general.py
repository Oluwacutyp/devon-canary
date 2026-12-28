import base64, hashlib, json, os, secrets, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_MOCK", "1")
import app

# --- tiny P-256 signer for tests (server must verify, never sign) ---
P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
A = P - 3
B = 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b
GX = 0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296
GY = 0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5
N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
def _add(p, q):
    if p is None: return q
    if q is None: return p
    x1, y1 = p; x2, y2 = q
    if x1 == x2 and (y1 + y2) % P == 0: return None
    lam = ((3*x1*x1 + A) * pow(2*y1, -1, P)) % P if p == q else \
        ((y2 - y1) * pow(x2 - x1, -1, P)) % P
    x3 = (lam*lam - x1 - x2) % P
    return x3, (lam*(x1 - x3) - y1) % P
def _mul(k, p=(GX, GY)):
    r = None
    while k:
        if k & 1: r = _add(r, p)
        p = _add(p, p); k >>= 1
    return r
def _b64u(n):
    return base64.urlsafe_b64encode(n.to_bytes(32, "big")).rstrip(b"=").decode()
class Phone:
    def __init__(self):
        self.d = secrets.randbelow(N - 1) + 1
        x, y = _mul(self.d)
        self.pub = {"kty": "EC", "crv": "P-256", "x": _b64u(x), "y": _b64u(y)}
    def sign(self, msg):
        z = int.from_bytes(hashlib.sha256(msg.encode()).digest(), "big")
        while True:
            k = secrets.randbelow(N - 1) + 1
            r = _mul(k)[0] % N
            if not r: continue
            s = (pow(k, -1, N) * (z + r * self.d)) % N
            if s: break
        return base64.urlsafe_b64encode(
            r.to_bytes(32, "big") + s.to_bytes(32, "big")).rstrip(b"=").decode()

class Identity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        app._auth_fails.clear()
    def reg(self, u, phone=None):
        return app.auth_action("register", u, "password123", "",
                               device_pub=phone.pub if phone else None)
    def bind(self, session, phone, name="Tecno"):
        ch = app.device_action("challenge", pub=phone.pub)
        return app.device_action("bind", session=session, pub=phone.pub,
                                 name=name, nonce=ch["nonce"],
                                 sig=phone.sign(ch["nonce"]))
    def recognize(self, phone):
        ch = app.device_action("challenge", pub=phone.pub)
        return app.device_action("recognize", pub=phone.pub,
                                 nonce=ch["nonce"], sig=phone.sign(ch["nonce"]))
    def test_bind_then_recognize_without_password(self):
        phone = Phone(); s = self.reg("ada_id")["session"]
        out = self.bind(s, phone)
        self.assertTrue(out["bound"])
        rec = self.recognize(phone)
        self.assertEqual(rec["username"], "ada_id")
        self.assertTrue(rec["session"].startswith("auth."))
        st = app.personal_state(rec["session"])
        self.assertEqual(st["account"], "ada_id")
    def test_one_account_per_phone(self):
        phone = Phone(); s = self.reg("first_acct")["session"]
        self.bind(s, phone)
        with self.assertRaises(ValueError):  # register 2nd acct on same phone
            self.reg("second_acct", phone)
        s2 = self.reg("second_acct")["session"]
        with self.assertRaises(ValueError):  # bind same phone to 2nd acct
            self.bind(s2, phone)
    def test_register_auto_binds_and_recognizes(self):
        phone = Phone(); self.reg("auto_bind", phone)
        self.assertEqual(self.recognize(phone)["username"], "auto_bind")
    def test_bad_signature_and_replay_refused(self):
        phone = Phone(); s = self.reg("sig_user")["session"]
        ch = app.device_action("challenge", pub=phone.pub)
        with self.assertRaises(ValueError):
            app.device_action("bind", session=s, pub=phone.pub,
                              nonce=ch["nonce"], sig=Phone().sign(ch["nonce"]))
        self.bind(s, phone)
        ch2 = app.device_action("challenge", pub=phone.pub)
        sig = phone.sign(ch2["nonce"])
        app.device_action("recognize", pub=phone.pub, nonce=ch2["nonce"], sig=sig)
        with self.assertRaises(ValueError):  # nonce single-use
            app.device_action("recognize", pub=phone.pub, nonce=ch2["nonce"], sig=sig)
    def test_revoke_kills_device_and_its_sessions(self):
        phone = Phone(); s = self.reg("revoke_user")["session"]
        dev = self.bind(s, phone)["device"]
        rec = self.recognize(phone)
        out = app.device_action("revoke", session=s, device_id=dev["id"])
        self.assertTrue(out["revoked"])
        self.assertIsNone(app.personal_state(rec["session"])["account"])
        with self.assertRaises(ValueError):
            self.recognize(phone)
    def test_transfer_new_phone_revokes_old(self):
        old, new = Phone(), Phone()
        s = self.reg("transfer_user")["session"]; self.bind(s, old)
        ch = app.device_action("challenge", pub=new.pub)
        out = app.device_action("transfer", username="transfer_user",
                                password="password123", pub=new.pub,
                                name="Samsung", nonce=ch["nonce"],
                                sig=new.sign(ch["nonce"]), revoke_others=True)
        self.assertEqual(out["username"], "transfer_user")
        self.assertEqual(self.recognize(new)["username"], "transfer_user")
        with self.assertRaises(ValueError):
            self.recognize(old)
    def test_list_devices(self):
        phone = Phone(); s = self.reg("list_user")["session"]
        self.bind(s, phone, name="My Tecno")
        rows = app.device_action("list", session=s)["devices"]
        self.assertEqual(rows[0]["name"], "My Tecno")
        self.assertTrue(rows[0]["last_seen"])

class GeneralTask(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(self.tmp, "home.json")
        self._gw, self._groq = app.brain_gateway, app.groq_chat
        app.brain_gateway = lambda: ""
    def tearDown(self):
        app.brain_gateway, app.groq_chat = self._gw, self._groq
    def test_sandbox_runs_code_and_refuses_escape(self):
        self.assertIn("5050", app.sandbox_python("print(sum(range(101)))"))
        for bad in ("import os; print(os.listdir('/'))",
                    "print(open('/etc/passwd').read())",
                    "import subprocess; subprocess.run(['id'])"):
            with self.assertRaises(ValueError):
                app.sandbox_python(bad)
    def test_general_job_unpredicted_task_evidence_receipt(self):
        s = app.auth_action("register", "gen_user", "password123", "")["session"]
        plan = json.dumps({"summary": "Computed it and saved the note.",
            "steps": [
              {"tool": "calc", "args": {"expr": "17*24+9"}, "why": "arithmetic"},
              {"tool": "sandbox", "args": {"code": "print(sum(i*i for i in range(11)))"},
               "why": "sum of squares"},
              {"tool": "notes.add", "args": {"text": "squares sum saved"}, "why": "keep it"}],
            "next_actions": ["check note"]})
        app.groq_chat = lambda *a, **k: plan
        out = app.chat("task: work out 17*24+9 and the sum of squares to 10, save a note", s)
        st = app.personal_state(s)
        home = json.load(open(app.HOME_FILE))
        job = [v for v in home["scopes"].values() if v.get("jobs")][0]["jobs"][-1]
        self.assertEqual(job["door"], "general")
        self.assertTrue(job["receipt"])
        detail = " ".join(d["detail"] for d in job["evidence_detail"])
        self.assertIn("417", detail); self.assertIn("385", detail)
        self.assertIn("squares sum saved", [n["text"] for n in st["notes"]])
    def test_tool_birth_then_reuse(self):
        s = app.auth_action("register", "birth_user", "password123", "")["session"]
        calls = []
        def fake_brain(me, prompt, max_tokens=800):
            calls.append(prompt)
            if "Write ONE Python function" in prompt:
                return "def solve(x):\n    return x * 2.20462\n"
            return json.dumps({"summary": "Born a converter and used it.",
                "steps": [{"tool": "birth", "args": {
                    "name": "kg_to_lb", "purpose": "convert kg to pounds",
                    "sample": 10}, "why": "no tool exists"}],
                "next_actions": ["reuse it"]})
        app.groq_chat = fake_brain
        app.chat("task: convert 10 kg to pounds with a tool you don't have", s)
        st = app.personal_state(s)
        self.assertIn("kg_to_lb", st["born_tools"])
        home = json.load(open(app.HOME_FILE))
        job = [v for v in home["scopes"].values() if v.get("jobs")][0]["jobs"][-1]
        detail = " ".join(d["detail"] for d in job["evidence_detail"])
        self.assertIn("22.0462", detail)
    def test_fetch_url_ssrf_refused(self):
        with self.assertRaises(ValueError):
            app.tool_fetch_url("http://127.0.0.1:8080/admin")
        with self.assertRaises(ValueError):
            app.tool_fetch_url("http://169.254.169.254/latest/meta-data")

if __name__ == "__main__":
    unittest.main()
