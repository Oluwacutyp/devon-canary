import sys, unittest
sys.path.insert(0, ".")
import silenttech as st

CARD = {"name":"Peace Studio, Ltd","org":"Peace","phone":"+234 801 234 5678",
        "email":"Hello@Example.com","url":"https://example.com/book",
        "address":"1 Main St; Lagos","note":"line1\nline2"}

class T(unittest.TestCase):
    def test_build_parse_roundtrip(self):
        r = st.silenttech_action("vcard_build", CARD)
        self.assertIn("BEGIN:VCARD", r["vcard"]); self.assertFalse(r["exported"])
        p = st.silenttech_action("vcard_parse", {"vcard": r["vcard"]})
        self.assertEqual(p["card"]["name"], "Peace Studio, Ltd")
        self.assertEqual(p["card"]["phone"], "+2348012345678")
        self.assertEqual(p["card"]["email"], "hello@example.com")
    def test_validate(self):
        v = st.silenttech_action("vcard_validate",
            {"vcard": st.silenttech_action("vcard_build", CARD)["vcard"]})
        self.assertTrue(v["valid"] and v["has_contact"])
    def test_pills(self):
        r = st.silenttech_action("interaction_pills", CARD)
        hrefs = {p["kind"]: p["href"] for p in r["pills"]}
        self.assertEqual(hrefs["call"], "tel:+2348012345678")
        self.assertEqual(hrefs["whatsapp"], "https://wa.me/2348012345678")
        self.assertTrue(hrefs["save_contact"].startswith("data:text/vcard"))
        self.assertTrue(all(not p["executes"] for p in r["pills"]))
    def test_pill_needs(self):
        r = st.silenttech_action("interaction_pills",
            {"name":"X","pills":["call","email"]})
        self.assertEqual([p["needs"] for p in r["pills"]], ["phone","email"])
        self.assertFalse(any(p["enabled"] for p in r["pills"]))
    def test_fallback(self):
        r = st.silenttech_action("verify_fallback", {"prefer":"whatsapp","channels":[
            {"kind":"whatsapp","status":"unavailable"},
            {"kind":"message","status":"self_asserted"}]})
        self.assertEqual(r["chosen"]["kind"], "message")
        self.assertTrue(r["fallback_used"])
    def test_verified_downgrade(self):
        r = st.silenttech_action("verify_fallback", {"prefer":"call","channels":[
            {"kind":"call","status":"verified"}]})
        self.assertEqual(r["chosen"]["status"], "self_asserted")
        self.assertFalse(r["chosen"]["verified_by_us"])
    def test_verified_with_proof_named(self):
        r = st.silenttech_action("verify_fallback", {"prefer":"call","channels":[
            {"kind":"call","status":"verified","proof":{"method":"carrier_lookup","reference":"carrier-check-123"}}]})
        self.assertEqual(r["chosen"]["status"], "verified")
    def test_refused(self):
        for a in ("send","pay","verify_identity","scrape"):
            with self.assertRaises(ValueError): st.silenttech_action(a, {})
    def test_secret_field(self):
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build", {"name":"X","api_key":"abc"})
    def test_secret_text(self):
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build", {"name":"X","note":"password: hunter2"})
    def test_bad_phone_email_url(self):
        for bad in ({"name":"X","phone":"0801234"},{"name":"X","email":"nope"},
                    {"name":"X","url":"http://example.com"},
                    {"name":"X","url":"https://user:pw@example.com"}):
            with self.assertRaises(ValueError): st.silenttech_action("vcard_build", bad)
    def test_parse_rejects(self):
        for bad in ("hello","BEGIN:VCARD\nFN:X\nKEY:abc\nEND:VCARD",
                    "BEGIN:VCARD\nORG:X\nEND:VCARD"):
            with self.assertRaises(ValueError):
                st.silenttech_action("vcard_parse", {"vcard": bad})
    def test_catalog_status(self):
        self.assertIn("whatsapp", st.silenttech_action("catalog")["pills"])
        self.assertFalse(st.silenttech_status()["verifies"])

if __name__ == "__main__":
    unittest.main()

class Breaker(unittest.TestCase):
    def test_injection_and_secrets(self):
        r = st.silenttech_action("vcard_build",
            {"name":"Alice\rTEL:+19995551234\u2028EMAIL:evil@example.com"})
        p = st.silenttech_action("vcard_parse", {"vcard": r["vcard"]})
        self.assertNotIn("phone", p["card"]); self.assertNotIn("email", p["card"])
        for note in ("password VAL123","api-key: VAL123","PIN: 1234",
                     "bearer VAL12345","pass\u200bword: VAL123","sk-live-12345678"):
            with self.assertRaises(ValueError):
                st.silenttech_action("vcard_build", {"name":"X","note":note})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build", {"name":"X","meta":{"password":"v"}})
    def test_parse_confusion(self):
        for bad in ("BEGIN:VCARD\r\nVERSION:4.0\r\nFN:A\r\nFN:B\r\nEND:VCARD",
                    "BEGIN:VCARD\r\nFN:A\r\nEND:VCARD",
                    "BEGIN:VCARD\r\nVERSION:4.0\r\nFN:A\r\nX-API-KEY:v\r\nEND:VCARD"):
            with self.assertRaises(ValueError):
                st.silenttech_action("vcard_parse", {"vcard": bad})
    def test_href_and_types(self):
        for bad in ({"name":"X","email":"x?bcc=evil@example.com"},
                    {"name":"X","url":"https://example.com:99999/x"},
                    {"name":"X","phone":"+1١٢٣٤٥٦٧"}):
            with self.assertRaises(ValueError):
                st.silenttech_action("interaction_pills", bad)
        self.assertEqual(st.silenttech_action("interaction_pills",
            {"name":"X","pills":[]})["pills"], [])
        with self.assertRaises(ValueError):
            st.silenttech_action("verify_fallback", {"prefer":["call"],"channels":[
                {"kind":"call","status":"unverified"}]})
    def test_verify_honesty(self):
        r = st.silenttech_action("verify_fallback", {"prefer":"call","channels":[
            {"kind":"call","status":"verified","proof":"xxxxxxxx"}]})
        self.assertEqual(r["chosen"]["status"], "self_asserted")
        self.assertFalse(r["chosen"]["proof_named"])
        with self.assertRaises(ValueError):
            st.silenttech_action("verify_fallback", {"prefer":"call","channels":[
                {"kind":"call","status":"unavailable"},
                {"kind":"call","status":"verified"}]})
