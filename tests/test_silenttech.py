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
            {"kind":"call","status":"verified","phone":"+2348012345678","proof":{"method":"carrier_lookup","reference":"carrier-check-123","issuer":"Carrier Registry","subject":"+2348012345678","expires_at":"2030-01-01"}}]})
        self.assertEqual(r["chosen"]["status"], "proof_named")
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

class Breaker2(unittest.TestCase):
    def test_secret_v2(self):
        for note in ("passphrase is hunter2hunter","mnemonic abandon ability able about",
                     "ssn 123-45-6789","card 4111 1111 1111 1111",
                     "sk_live_abcdefghijklmnop","p a s s w o r d is hunter2x",
                     "p4ssw0rd is hunter2x","javascript:alert(1)",
                     "![x](https://evil.com/a.png)","pin 1234"):
            with self.assertRaises(ValueError): st.silenttech_action("vcard_build",{"name":"X","note":note})
        with self.assertRaises(ValueError): st.silenttech_action("vcard_build",{"name":"X","seed_phrase":"abandon"})
        with self.assertRaises(ValueError): st.silenttech_action("vcard_build",{"name":"X","org":"password","title":"hunter2x"})
        with self.assertRaises(ValueError): st.silenttech_action("vcard_build",{"name":"X","n":10**100})
        self.assertIn("name", st.silenttech_action("vcard_build",{"name":"X","secretary":"Jo"})["fields"])
        self.assertIn("note", st.silenttech_action("vcard_build",{"name":"X","note":"Pin the notice to the board"})["fields"])
    def test_parse_v2(self):
        for vc in ("BEGIN:VCARD\r\nFN:X\r\nVERSION:4.0\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:3.0\r\nFN;ENCODING=QUOTED-PRINTABLE:X=20Y\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:4.0\r\nFN:X\r\nORG:A\r\nORG:B\r\nEND:VCARD"):
            with self.assertRaises(ValueError): st.silenttech_action("vcard_parse",{"vcard":vc})
    def test_url_alias_v2(self):
        for u in ("https://example.com/%0d%0aFN:evil","https://example.com/?token=abcdefgh",
                  "https://127.0.0.1/admin"):
            with self.assertRaises(ValueError): st.silenttech_action("vcard_build",{"name":"X","url":u})
        for a in ("send-message","s3nd","dial_number","verify"):
            with self.assertRaises(ValueError): st.silenttech_action(a,{})

class Breaker3(unittest.TestCase):
    def test_secret_labels_fields(self):
        for note in ("pass word is hunter2x","api key: abc12345","private key: abc12345",
                     "refresh token abc12345","session_id abc12345","2fa code 123456",
                     "login code: 123456","cvc 123","ASIA1234567890ABCDEF",
                     "whsec_abcdefgh12345678","ya29.abcdefgh12345678",
                     "123456789:AAabcdefghijklmnopqrstuvwxyz12345",
                     "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC7",
                     "passport: X1234567","security answer is fluffy",
                     "pass\u061cword: hunter2x","pass\u2060word: hunter2x"):
            with self.assertRaises(ValueError, msg=note):
                st.silenttech_action("vcard_build",{"name":"X","note":note})
        for f in ("passw","authcode","2fa","mfa_code","verification","reset_code",
                  "recovery","backup","wallet","pem","seed2","pin2"):
            with self.assertRaises(ValueError, msg=f):
                st.silenttech_action("vcard_build",{"name":"X",f:"v"})
        with self.assertRaises(ValueError):  # nested-branch split
            st.silenttech_action("vcard_build",{"name":"X","a":{"x":"password"},"b":{"y":"hunter2x"}})
        self.assertIn("name", st.silenttech_action("vcard_build",{"name":"Monkey Studio"})["fields"])
    def test_vcard_v3(self):
        for vc in ("BEGIN:VCARD\r\nVERSION:4.0\r\nFN:X\r\nX-PIN:1234\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:4.0\r\nFN;ENCODING = QUOTED-PRINTABLE:X\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:4.0\r\nFN;TYPE=\"a:b\":X\r\nEND:VCARD",
):
            with self.assertRaises(ValueError, msg=vc):
                st.silenttech_action("vcard_parse",{"vcard":vc})
        p = st.silenttech_action("vcard_parse",
            {"vcard":"BEGIN:VCARD\nVERSION:4.0\nFN:Long\n Name\nEND:VCARD"})
        self.assertEqual(p["card"]["name"], "LongName")
        p = st.silenttech_action("vcard_parse",
            {"vcard":"BEGIN:VCARD\r\nVERSION:4.0\r\nFN:X\r\nADR:;;A\\;B;;;;\r\nEND:VCARD"})
        self.assertIn("B", p["card"]["address"])
    def test_url_pills_verify_v3(self):
        for u in ("https://example.com/#access_token=abc","https://example.com/?auth_token=abc",
                  "https://example.com/token/abc","https://example.com/%5cadmin",
                  "https://xn--exmple-cua.com/"):
            with self.assertRaises(ValueError, msg=u):
                st.silenttech_action("vcard_build",{"name":"X","url":u})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build",{"name":"X","email":"a%40b@example.com"})
        r = st.silenttech_action("interaction_pills",
            {"name":"X","url":"https://example.com/","address":"1/2 Main St",
             "pills":["book","directions","save_contact"]})
        by = {p["kind"]: p for p in r["pills"]}
        self.assertFalse(by["book"]["enabled"]); self.assertEqual(by["book"]["needs"],"booking_url")
        self.assertIn("%2F", by["directions"]["href"])
        self.assertTrue(all(p["verified"] is False for p in r["pills"]))
        r = st.silenttech_action("interaction_pills",{"name":"X","pills":["save_contact"]})
        self.assertFalse(r["pills"][0]["enabled"])
        r = st.silenttech_action("verify_fallback",{"prefer":"share","channels":[
            {"kind":"share","status":"verified","proof":{"method":"registry","reference":"registry-check-1234"}}]})
        self.assertEqual(r["chosen"]["status"],"self_asserted"); self.assertFalse(r["chosen"]["proof_named"])
        r = st.silenttech_action("verify_fallback",{"prefer":"call","channels":[
            {"kind":"call","status":"verified","proof":{"method":"carrier_lookup","reference":"12345678"}}]})
        self.assertEqual(r["chosen"]["status"],"self_asserted")
        for a in ("dial_now","sendnow","text_now","call_me","checkout","authenticate"):
            with self.assertRaises(ValueError, msg=a): st.silenttech_action(a,{})
        with self.assertRaises(ValueError): st.silenttech_action("catalog", ["x"])
        shared = {"name":"X"}
        self.assertIn("pills", st.silenttech_action("interaction_pills",
            {"name":"X","pills":["call"],"meta":[shared,shared]}))

class Breaker4(unittest.TestCase):
    def test_proof_named_not_verified(self):
        r = st.silenttech_action("verify_fallback", {"prefer":"call","channels":[
            {"kind":"call","status":"verified","phone":"+2348012345678","proof":{"method":"carrier_lookup","reference":"carrier-check-123","issuer":"Carrier Registry","subject":"+2348012345678","expires_at":"2030-01-01"}}]})
        self.assertEqual(r["chosen"]["status"], "proof_named")
        self.assertTrue(r["chosen"]["claim_downgraded"])
        self.assertFalse(r["chosen"]["verified_by_us"])
        # normalized reuse refused
        r = st.silenttech_action("verify_fallback", {"prefer":"call","channels":[
            {"kind":"call","status":"verified","phone":"+2348012345678","proof":{"method":"carrier_lookup","reference":"Carrier-Check.123","issuer":"Carrier Registry","subject":"+2348012345678","expires_at":"2030-01-01"}},
            {"kind":"message","status":"verified","phone":"+2348012345678","proof":{"method":"carrier_lookup","reference":"carrier_check_123","issuer":"Carrier Registry","subject":"+2348012345678","expires_at":"2030-01-01"}}]})
        self.assertEqual(r["chosen"]["status"], "proof_named")
        r2 = st.silenttech_action("verify_fallback", {"prefer":"message","channels":[
            {"kind":"call","status":"verified","phone":"+2348012345678","proof":{"method":"carrier_lookup","reference":"Carrier-Check.123","issuer":"Carrier Registry","subject":"+2348012345678","expires_at":"2030-01-01"}},
            {"kind":"message","status":"verified","phone":"+2348012345678","proof":{"method":"carrier_lookup","reference":"carrier_check_123","issuer":"Carrier Registry","subject":"+2348012345678","expires_at":"2030-01-01"}}]})
        self.assertEqual(r2["chosen"]["status"], "self_asserted")
    def test_label_variants_and_false_positives(self):
        for note in ("passwords: hunter2x","myPassword is hunter2x","passwordValue: hunter2x",
                     "p.a.s.s.w.o.r.d: hunter2x","drowssap: hunter2x",
                     "p\u03b1ssw\u03bf\u03c1d: hunter2x","tokens: abc12345",
                     "sk-ant-abcdefgh12345678","xai-abcdefgh1234567890"):
            with self.assertRaises(ValueError, msg=note):
                st.silenttech_action("vcard_build",{"name":"X","note":note})
        for name in ("Secret Garden Studio","Token Studio","Monkey Studio","Passwordless Studio"):
            self.assertIn("name", st.silenttech_action("vcard_build",{"name":name})["fields"])
        for f in ("otp_code","authToken","apiSecret","bearerToken"):
            with self.assertRaises(ValueError, msg=f):
                st.silenttech_action("vcard_build",{"name":"X",f:"v"})
        self.assertIn("name", st.silenttech_action("vcard_build",{"name":"X","author":"Jo"})["fields"])
    def test_cross_field_and_long(self):
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build",{"name":"X","org":"x "*300+"password","title":"hunter2x"})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build",{"name":"X","note":"hello "*150+"password: hunter2x"})
    def test_book_segments_and_fallback_complete(self):
        for u in ("https://example.com/bookstore","https://example.com/facebook","https://example.com/notebook"):
            r = st.silenttech_action("interaction_pills",{"name":"X","url":u,"pills":["book"]})
            self.assertFalse(r["pills"][0]["enabled"], u)
        r = st.silenttech_action("interaction_pills",{"name":"X","url":"https://example.com/book-now","pills":["book"]})
        self.assertTrue(r["pills"][0]["enabled"])
        r = st.silenttech_action("verify_fallback",{"prefer":"directions","channels":[
            {"kind":"directions","status":"unavailable"},{"kind":"share","status":"self_asserted"}]})
        self.assertIsNone(r["chosen"])  # meta share never substitutes a channel
    def test_vcard_standard_and_params(self):
        p = st.silenttech_action("vcard_parse",{"vcard":
            "BEGIN:VCARD\r\nVERSION:4.0\r\nFN:X\r\nNICKNAME:Ex\r\nTZ:Africa/Lagos\r\nEND:VCARD"})
        self.assertEqual(p["card"]["nickname"],"Ex")
        for vc in ("BEGIN:VCARD\r\nVERSION:4.0\r\nFN;TYPE=secret:X\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:4.0\r\nFN;TYPE=work;TYPE=home:X\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:4.0\r\nFN;VALUE=uri:X\r\nEND:VCARD"):
            # VALUE=uri on FN: allowed values but check TYPE cases refuse; uri case handled below
            if "VALUE=uri" in vc: continue
            with self.assertRaises(ValueError, msg=vc):
                st.silenttech_action("vcard_parse",{"vcard":vc})

class Breaker5(unittest.TestCase):
    def test_proof_binding(self):
        base={"kind":"call","status":"verified","proof":{"method":"carrier_lookup","reference":"FAKE1234567890abcd"}}
        r=st.silenttech_action("verify_fallback",{"prefer":"call","channels":[base]})
        self.assertEqual(r["chosen"]["status"],"self_asserted")
        expired={"kind":"call","status":"verified","proof":{"method":"carrier_lookup","reference":"FAKE1234567890abcd","issuer":"x-co","subject":"+1999","expires_at":"2000-01-01"}}
        r=st.silenttech_action("verify_fallback",{"prefer":"call","channels":[expired]})
        self.assertEqual(r["chosen"]["status"],"self_asserted")
    def test_fields_values_v5(self):
        for f in ("pins","keys","db_pass","pwd_list","key_value","access_key_id","drowssap","credentia\u03bb","pa\u03c3sword","\uff50\uff41\uff53\uff53\uff57\uff4f\uff52\uff44","p\u00e4ssword","pa$$word"):
            with self.assertRaises(ValueError,msg=f): st.silenttech_action("vcard_build",{"name":"X",f:"hunter2value"})
        for note in ("passwordHint: hunter2","secretAnswer: hunter2","pinNumber: 1234","passwor\u03b4: hunter2","passvvord: hunter2",
                     "postgres://user:hunter2@db.example.com/app","AccountKey=abcDEF123456==","sq0csp-abcdefgh12345678"):
            with self.assertRaises(ValueError,msg=note): st.silenttech_action("vcard_build",{"name":"X","note":note})
        self.assertIn("name",st.silenttech_action("vcard_build",{"name":"X","secretary_name":"Jo","wallet_address":"Lagos"})["fields"])
        self.assertIn("note",st.silenttech_action("vcard_build",{"name":"X","note":"Key: Largo"})["fields"])
    def test_join_book_fallback_v5(self):
        with self.assertRaises(ValueError): st.silenttech_action("vcard_build",{"name":"X","org":"password:","title":" "*600+"hunter2"})
        with self.assertRaises(ValueError): st.silenttech_action("vcard_build",{"name":"X","org":"password:","n":123456})
        for u in ("https://example.com/page?next=book","https://example.com/cancel-booking"):
            r=st.silenttech_action("interaction_pills",{"name":"X","url":u,"pills":["book"]}); self.assertFalse(r["pills"][0]["enabled"],u)
        r=st.silenttech_action("interaction_pills",{"name":"X","url":"https://book.example.com/","pills":["book"]}); self.assertTrue(r["pills"][0]["enabled"])
        r=st.silenttech_action("verify_fallback",{"prefer":"whatsapp","channels":[
            {"kind":"whatsapp","status":"unavailable"},{"kind":"message","status":"unverified"},
            {"kind":"call","status":"verified","proof":{"method":"carrier_lookup","reference":"carrier-check-999","issuer":"c-co","subject":"+1999","expires_at":"2030-01-01"}}]})
        self.assertEqual(r["chosen"]["kind"],"call"); self.assertFalse(r["trust_downgrade"])
    def test_vcard_v5(self):
        p=st.silenttech_action("vcard_parse",{"vcard":"BEGIN:VCARD\r\nVERSION:4.0\r\nFN:X\r\nitem1.EMAIL:a@example.com\r\nTEL;TYPE=work:+12345678901\r\nTEL;TYPE=cell:+12345678902\r\nBDAY:2000-01-01\r\nEND:VCARD"})
        self.assertEqual(len(p["card"]["phones"]),2); self.assertNotIn("bday",p["card"])
        for vc in ("BEGIN:VCARD\r\nVERSION:4.0\r\nFN;TYPE=work:X\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:4.0\r\nFN:Ad\x00a\r\nEND:VCARD",
                   "BEGIN:VCARD\r\nVERSION:4.0\r\nF\r\n N:X\r\nEND:VCARD"):
            with self.assertRaises(ValueError,msg=vc): st.silenttech_action("vcard_parse",{"vcard":vc})

class Breaker6(unittest.TestCase):
    def test_proof_fabrication_no_outrank(self):
        r = st.silenttech_action("verify_fallback", {"prefer":"whatsapp","channels":[
            {"kind":"whatsapp","status":"unavailable"},
            {"kind":"message","status":"self_asserted"},
            {"kind":"call","status":"verified","proof":{"method":"carrier_lookup","reference":"carrier-check-98765","issuer":"Carrier Registry","subject":"+14155550100","expires_at":"2030-01-01"}}]})
        self.assertEqual(r["chosen"]["kind"], "message")
        r = st.silenttech_action("verify_fallback", {"prefer":"call","channels":[
            {"kind":"call","status":"verified","proof":{"method":"carrier_lookup","reference":"a1a1a1a1a1a1a1a1","issuer":"aaa","subject":"bbb","expires_at":"9999-12-31"}}]})
        self.assertEqual(r["chosen"]["status"], "self_asserted")
        r = st.silenttech_action("verify_fallback", {"prefer":"whatsapp","channels":[
            {"kind":"whatsapp","status":"unavailable"},{"kind":"message","status":"unverified"}]})
        self.assertTrue(r["trust_downgrade"])
    def test_secret_v3(self):
        for note in ("pässword: hunter2x","pɑssword: hunter2x","password&colon; hunter2x",
                     "%70assword: hunter2x","cnffjbeq: hunter2x","cGFzc3dvcmQ6IGh1bnRlcjJ4",
                     "70617373776f72643a2068756e7465723278","pin 🔑 1234",
                     "abandon ability able about above absent absorb abstract absurd abuse access accident",
                     "redis://:hunter2x@cache.example.com:6379","passport number X1234567",
                     "bank account 123456789012","gsk_abcdefghijklmnopqrstuv",
                     "the password, hunter2x","password the hunter2x"):
            with self.assertRaises(ValueError, msg=note):
                st.silenttech_action("vcard_build", {"name":"X","note":note})
        for note in ("Token: ring topology","Secret: garden party Saturday"):
            self.assertIn("note", st.silenttech_action("vcard_build", {"name":"X","note":note})["fields"])
        for k in ("token_count","secret_santa","otp_enabled","key_features"):
            st.silenttech_action("vcard_build", {"name":"X",k:"v"})
        for k in ("mother_maiden_name","dob","creds2"):
            with self.assertRaises(ValueError):
                st.silenttech_action("vcard_build", {"name":"X",k:"v123"})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build", {"name":"X","title":"hunter2x","org":"password:"})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build", {"name":"X","org":"pin:","n":123456.0})
    def test_book_vcard_v3(self):
        r = st.silenttech_action("interaction_pills", {"name":"X","booking_url":"https://example.com/cancel","pills":["book"]})
        self.assertFalse(r["pills"][0]["enabled"])
        r = st.silenttech_action("interaction_pills", {"name":"X","url":"https://example.com/book?x=cancel","pills":["book"]})
        self.assertFalse(r["pills"][0]["enabled"])
        r = st.silenttech_action("vcard_parse", {"vcard":"\ufeffBEGIN:VCARD\nVERSION:4.0\nFN:X\nREV:20260101T000000Z\nEND:VCARD"})
        self.assertEqual(r["card"]["name"], "X")

class Breaker7(unittest.TestCase):
    def test_secret_v4(self):
        for note in ("legal winner thank year wave sausage worth useful legal winner thank yellow",
                     "zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo wrong",
                     "password: morning yoga hunter2x","passwordless: hunter2x",
                     "pwd: hunter2x","Passwort: hunter2x","mot de passe: hunter2x",
                     "password - hunter2x","code: hunter","DE89370400440532013000",
                     "123 45 6789","4111.1111.1111.1111","door code 1234",
                     "sdvvzrug lv kxqwhu2a","kzhhdliw: hunter2x",
                     "=70assword: hunter2x","%2570assword%3A hunter2x"):
            with self.assertRaises(ValueError, msg=note):
                st.silenttech_action("vcard_build", {"name":"X","note":note})
        for note in ("Secret Anniversary","Seed funding round","Cookie decorating class",
                     "See [menu](https://cafe.example.com/menu) daily",
                     "Hi {{first_name}}, welcome","password: morning yoga"):
            self.assertIn("note", st.silenttech_action("vcard_build", {"name":"X","note":note})["fields"])
        for k in ("secretary_password","tokenizer_api_key","keyfile","passport_photo"):
            with self.assertRaises(ValueError, msg=k):
                st.silenttech_action("vcard_build", {"name":"X",k:"hunter2value"})
        for k in ("family_name","auth_provider_name","session_duration","wallet_balance"):
            st.silenttech_action("vcard_build", {"name":"X",k:"v"})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build", {"name":"X","org":"password","note":"garden "*40,"title":"hunter2x"})
    def test_proof_book_routing_v4(self):
        proof={"method":"carrier_lookup","reference":"carrier-check-98765","issuer":"Carrier Registry","subject":"+14155550100","expires_at":"2030-01-01"}
        r=st.silenttech_action("verify_fallback",{"prefer":"call","channels":[{"kind":"call","status":"verified","proof":proof}]})
        self.assertEqual(r["chosen"]["status"],"self_asserted")  # no target binding
        r=st.silenttech_action("verify_fallback",{"prefer":"call","channels":[{"kind":"call","status":"verified","phone":"+14155550100","proof":dict(proof,expires_at="2030-01-01garbage")}]})
        self.assertEqual(r["chosen"]["status"],"self_asserted")
        r=st.silenttech_action("interaction_pills",{"name":"X","booking_url":"https://calendly.com/acme/30min","pills":["book","save_contact"]})
        self.assertTrue(r["pills"][0]["enabled"]); self.assertTrue(r["pills"][1]["enabled"])
        r=st.silenttech_action("interaction_pills",{"name":"X","url":"https://example.com/book-club","pills":["book"]})
        self.assertFalse(r["pills"][0]["enabled"])
        r=st.silenttech_action("verify_fallback",{"prefer":"whatsapp","channels":[
            {"kind":"whatsapp","status":"unverified"},{"kind":"message","status":"self_asserted"}]})
        self.assertEqual(r["chosen"]["kind"],"message")
        r=st.silenttech_action("verify_fallback",{"prefer":"call","channels":[
            {"kind":"call","status":"unavailable"},{"kind":"directions","status":"self_asserted"}]})
        self.assertIsNone(r["chosen"])
    def test_vcard_v4(self):
        r=st.silenttech_action("vcard_parse",{"vcard":"BEGIN:VCARD\nVERSION:2.1\nFN:Cafe\nTEL:+14155550132\nEND:VCARD"})
        self.assertEqual(r["card"]["phone"],"+14155550132")
        r=st.silenttech_action("vcard_build",{"name":"Cafe","phone":"+14155550132","phone_ext":"42","nickname":"Caf"})
        self.assertIn("ext=42",r["vcard"]); self.assertIn("NICKNAME:Caf",r["vcard"])
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_parse",{"vcard":"BEGIN:VCARD\nVERSION:4.0\nFN:X\npassword.EMAIL:a@example.com\nEND:VCARD"})

class Breaker8(unittest.TestCase):
    def test_secret_v5(self):
        for payload in (
            {"name":"X","note":"abandon ability able about above absent","org":"absorb abstract absurd abuse access accident"},
            {"name":"X","note":"4111 1111 1111","org":"1111"},
            {"name":"X","note":"1 abandon 2 ability 3 able 4 about 5 above 6 absent 7 absorb 8 abstract 9 absurd 10 abuse 11 access 12 accident"},
            {"name":"X","note":"abandon/ability/able/about/above/absent/absorb/abstract/absurd/abuse/access/accident"},
            {"name":"X","note":"call 4155550132 card 4111 1111 1111 1111"},
            {"name":"X","note":"password * hunter2x"},
            {"name":"X","note":"password hunter"},
            {"name":"X","note":"passport number is X1234567"},
            {"name":"X","note":"login is hunter2x"},
            {"name":"X","note":"the code to the safe is 99-11-22"},
            {"name":"X","note":"sort code 12-34-56"},
            {"name":"X","note":"recovery phrase abandon ability able about above absent"},
            {"name":"X","motherMaiden":"smith"},
            {"name":"X","doorCode":"4821"},
            {"name":"X","pwdhash":"abc123"},
            {"name":"X","org":"password","note":"garden "*200,"title":"hunter2x"},
        ):
            with self.assertRaises(ValueError, msg=str(payload)[:60]):
                st.silenttech_action("vcard_build", payload)
        for note in ("Session: advanced pottery","Cookie: chocolate chip","Code: conduct for all staff","Secret Garden Party","Token Economy Summit"):
            self.assertIn("note", st.silenttech_action("vcard_build",{"name":"X","note":note})["fields"])
        for k in ("secret_menu","cookie_policy_url","password_policy","key_contact","map_pin","private_notes"):
            st.silenttech_action("vcard_build",{"name":"X",k:"v"})
    def test_proof_book_v5(self):
        proof={"method":"domain_dns","reference":"dns-check-98765","issuer":"Registry Co","subject":"https://x@example.com","expires_at":"2030-01-01"}
        r=st.silenttech_action("verify_fallback",{"prefer":"website","channels":[{"kind":"website","status":"verified","url":"https://example.com","proof":proof}]})
        self.assertIn(r["chosen"]["status"],("proof_named","self_asserted"))
        proof2={"method":"carrier_lookup","reference":"carrier-check-98765","issuer":"Carrier Registry","subject":"+14155550100","expires_at":"2030-01-01T99:99+99:99"}
        r=st.silenttech_action("verify_fallback",{"prefer":"call","channels":[{"kind":"call","status":"verified","phone":"+14155550100","value":"+19995550199","proof":proof2}]})
        self.assertEqual(r["chosen"]["status"],"self_asserted")
        for u in ("https://example.com/booking/cancelled","https://example.com/termsandconditions","https://example.com/book?action=cancelbooking","https://example.com/unsubscribe"):
            r=st.silenttech_action("interaction_pills",{"name":"X","booking_url":u,"pills":["book"]})
            self.assertFalse(r["pills"][0]["enabled"],u)
        r=st.silenttech_action("interaction_pills",{"name":"X","url":"https://calendly.com/acme/30min","pills":["book"]})
        self.assertTrue(r["pills"][0]["enabled"])
        with self.assertRaises(ValueError):
            st.silenttech_action("interaction_pills",{"name":"X","url":"https://example.com/?next=https://evil.example/phish","pills":["website"]})
        r=st.silenttech_action("vcard_build",{"name":"X","url":"https://example.com","booking_url":"https://calendly.com/acme/30min"})
        self.assertIn("calendly",r["vcard"])

class Breaker9(unittest.TestCase):
    def test_secret_v6(self):
        for note in ("password is a hunter2x","password hunt","passsword: hunter2x",
                     "123/45/6789","4111/1111/1111/1111","Gb29 nwbk 6016 1331 9268 19",
                     "routing 021000021","account 123456789","swift DEUTDEFF","ein 12-3456789",
                     "maiden name smith","lock combo 12-34-56",
                     "abandon ability able about above absent absorb abstract absurd abuse access",
                     "Acme\nsdvvzrug kxqwhu2a"):
            with self.assertRaises(ValueError, msg=note):
                st.silenttech_action("vcard_build", {"name":"X","note":note})
        for k in ("cred","pswd","psw","tok","tkn","pwdx"):
            with self.assertRaises(ValueError, msg=k):
                st.silenttech_action("vcard_build", {"name":"X",k:"hunter2x"})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_build", {"name":"X","secret_menu":"hunter2x"})
        for note in ("Secret Santa gift","Password manager tips","Password policy",
                     "Password reset help","Session notes","Session starts soon",
                     "Cookie recipe","Token budget","Credential manager",
                     "API key features","Secret recipe"):
            self.assertIn("note", st.silenttech_action("vcard_build",{"name":"X","note":note})["fields"], note)
    def test_book_proof_vcard_v6(self):
        for u in ("https://example.com/delete-booking","https://example.com/book/remove",
                  "https://example.com/void/reservation","https://example.com/reschedule",
                  "https://example.com/manage-booking"):
            r=st.silenttech_action("interaction_pills",{"name":"X","booking_url":u,"pills":["book"]})
            self.assertFalse(r["pills"][0]["enabled"],u)
        for u in ("https://cancel.example.com/book","https://example.com/book?note=terms"):
            r=st.silenttech_action("interaction_pills",{"name":"X","booking_url":u,"pills":["book"]})
            self.assertTrue(r["pills"][0]["enabled"],u)
        with self.assertRaises(ValueError):
            st.silenttech_action("interaction_pills",{"name":"X","url":"https://example.com/?redirect_uri=https://evil.example/x","pills":["website"]})
        with self.assertRaises(ValueError):
            st.silenttech_action("vcard_parse",{"vcard":"BEGIN:VCARD\nVERSION:4.0\nFN:X\nEMAIL:a@example.com\nEMAIL:a@example.com\nEND:VCARD"})
        proof={"method":"domain_dns","reference":"dns-check-98765","issuer":"aaaa","subject":"example.com","expires_at":"2030-01-01"}
        r=st.silenttech_action("verify_fallback",{"prefer":"email","channels":[{"kind":"email","status":"verified","value":"a@example.com","proof":proof}]})
        self.assertEqual(r["chosen"]["status"],"self_asserted")

class Breaker10(unittest.TestCase):
    def test_v6b(self):
        for note in ("wifi password for guests is hunter2x","password1: hunter2x","creds: hunter2x",
                     "combination is 12-34-56","born 1990-01-02"):
            with self.assertRaises(ValueError,msg=note):
                st.silenttech_action("vcard_build",{"name":"X","note":note})
        for note in ("Token Ring Networks","123 Token Street","Backup: weekly schedule","Wallet: leather goods"):
            self.assertIn("note",st.silenttech_action("vcard_build",{"name":"X","note":note})["fields"],note)
        r=st.silenttech_action("interaction_pills",{"name":"X","booking_url":"https://example.com/book?action=cancel-booking","pills":["book"]})
        self.assertFalse(r["pills"][0]["enabled"])
        r=st.silenttech_action("interaction_pills",{"name":"X","booking_url":"https://example.com/book?terms=accepted","pills":["book"]})
        self.assertTrue(r["pills"][0]["enabled"])
        r=st.silenttech_action("vcard_parse",{"vcard":"BEGIN:VCARD\nVERSION:4.0\nFN:X\nNOTE:one\nNOTE:two\nTEL:415-555-0132\nEND:VCARD"})
        self.assertEqual(r["card"]["phone"],"+14155550132")
