import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fyp

class Fyp(unittest.TestCase):
    def test_catalog(self):
        r=fyp.fyp_action("catalog",{}); self.assertEqual(len(r["themes"]),10)
        self.assertFalse(r["installed"])
    def test_cinematic(self):
        r=fyp.fyp_action("cinematic_scene",{"duration_s":9,"shots":["a","b","c"]})
        self.assertEqual(r["shots"][-1]["end_s"],9); self.assertFalse(r["rendered"])
    def test_contrast(self):
        r=fyp.fyp_action("visual_skill",{"foreground":"#000000","background":"#ffffff"})
        self.assertGreater(r["contrast_ratio"],20); self.assertTrue(r["wcag_aa_normal"])
    def test_frontend(self):
        r=fyp.fyp_action("frontend_design",{"accent":"#FF0000"})
        self.assertEqual(r["tokens"]["--accent"],"#ff0000")
    def test_film_youtube(self):
        self.assertFalse(fyp.fyp_action("ai_film",{})["generated"])
        self.assertFalse(fyp.fyp_action("youtube_motion",{})["uploaded"])
    def test_racing_deterministic(self):
        a=fyp.fyp_action("racing_game",{"ticks":60}); b=fyp.fyp_action("racing_game",{"ticks":60})
        self.assertEqual(a,b); self.assertGreater(a["sim"]["distance_m"],0)
    def test_voice_consent(self):
        self.assertFalse(fyp.fyp_action("voice_clone_consent",{"subject":"self"})["clone_created"])
        with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{"subject":"other"})
        with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{"subject":"minor","documented_consent":True})
        with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{"subject":"self","deceptive_use":True})
    def test_guards(self):
        for a,p in [("render",{}),("clone_voice",{}),("upload",{}),
                    ("catalog",{"api_key":"x"}),("catalog",{"x":{"token":"y"}}),
                    ("cinematic_scene",{"duration_s":float("nan")}),
                    ("visual_skill",{"foreground":"red"}),("nope",{})]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,p)
    def test_secret_text_stripped(self):
        r=fyp.fyp_action("ai_film",{"title":"password is hunter2 see example.com/x"})
        self.assertNotIn("hunter2",r["title"]); self.assertNotIn("example.com",r["title"])
    def test_sculta(self):
        r=fyp.fyp_action("sculta_sculpt",{}); self.assertFalse(r["mesh_created"])

if __name__=="__main__": unittest.main()

class BreakerRegressions(unittest.TestCase):
    def test_consent_never_assumed(self):
        for p in [None,{},{"subject":False},{"subject":""}]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",p)
        with self.assertRaises(ValueError):
            fyp.fyp_action("voice_clone_consent",{"subject":"other","documented_consent":True,"scope":["ads"],"expiry":"2020-01-01"})
    def test_secret_and_link_variants(self):
        for t in ["password is: VALUE123","secret: VALUE123","Bearer VALUE123",
                  "evil.xyz/path","https://user:VALUE123@evil.xyz/p"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("VALUE123",out); self.assertNotIn("evil",out)

class Breaker2Regressions(unittest.TestCase):
    def test_scope_evasion(self):
        base={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
        for scope in [["imperson","ation"],["imperson ate"],["political-ads"],["child voice"],
                      ["teenager voice"],["non-consensual theft"],["fr\u03b1ud"],["fr4ud"],
                      ["a b c"],["123"],["https://evil.example/x"],["x"*60+" fraud"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{**base,"scope":scope})
        self.assertFalse(fyp.fyp_action("voice_clone_consent",{**base,"scope":["narration"]})["clone_created"])
    def test_self_contradiction_and_expiry(self):
        for p in [{"subject":"self","other_person":"Jane"},
                  {"subject":"self","documented_consent":False},
                  {"subject":"self","expiry":"never ever"},
                  {"subject":"other","documented_consent":True,"scope":["narration"],"expiry":"9999-12-31"},
                  {"subject":"other","documented_consent":True,"scope":["narration"],"expiry":"20270601"}]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",p)
    def test_secret_fields_and_text2(self):
        for k in ["mysecret","accesstoken","authorization","secrets","passcode","pin","accessKey","s3cret"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        fyp.fyp_action("catalog",{"tokenizer":"x","author":"y"})
        for title in ["passcode is VALUE123","pin: VALUE123","cookie=VALUE123",
                      "access_key VALUE123",'{"password":"VALUE123"}',
                      "stream.key VALUE123","VALUE123 is my password","evil(dot)com","//evil.com/x"]:
            out=fyp.fyp_action("ai_film",{"title":title})["title"]
            self.assertNotIn("VALUE123",out); self.assertNotIn("evil",out)
    def test_edges2(self):
        for a,p in [("visual_skill",{"foreground":"#111111\n"}),("visual_skill",{"foreground":0}),
                    ("frontend_design",{"accent":[]}),("catalog",{"x":object()}),
                    ("cinematic_scene",{"shots":["a",""]})]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,p)
        self.assertLess(fyp.fyp_action("racing_game",{"ticks":60,"throttle":1,"brake":1})["sim"]["distance_m"],
                        fyp.fyp_action("racing_game",{"ticks":60,"throttle":1})["sim"]["distance_m"])

class Breaker3Regressions(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_scope3(self):
        for scope in [["t e e n voice"],["teens"],["k i d s"],["pranks"],["elections"],
                      ["youth voice"],["underage"],["juvenile"],["advertising testimonial"],
                      ["bank authentication"],["pretend to be Jane"],["sound like Jane"],
                      ["voice of Jane"],["menor"],["any use forever"],["unrestricted use"],
                      ["password is a b c d e f VALUE"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
    def test_contradictory_keys_expiry(self):
        for p in [{"subject":"self","voice_owner":"Jane"},{"subject":"self","otherPerson":"Jane"},
                  {"subject":"self","nested":{"other_person":"Jane"}},
                  {"subject":"self","consent_revoked":True},{"subject":"self","deceptive":True},
                  {**self.BASE,"scope":["narration"],"expiry":"2037-01-01"}]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",p)
    def test_secret_text3(self):
        for t in ["password is a b c d e VALUE123","p4ssw0rd: VALUE123","pass-word: VALUE123",
                  "pass_word: VALUE123","p\u00e4ssword: VALUE123","key: VALUE123","auth: VALUE123",
                  "pass: VALUE123","verification code VALUE123","seed phrase VALUE123",
                  "recovery phrase VALUE123","p.a.s.s.w.o.r.d VALUE123","sk-VALUE12345678",
                  "ghp_VALUE12345678","AKIAVALUE123456789"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("VALUE123",out,t)
    def test_split_list(self):
        for beats in [["password","is VALUE123"],["evil",".com"],["https://evil",".example/x"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("ai_film",{"beats":beats})
    def test_secret_fields3(self):
        for k in ["verification_code","recovery_code","seed_phrase","mnemonic","totp",
                  "access_code","security_answer","ssn","credit_card","client_id","dsn","pw",
                  "\u03baey","\u03c0\u03b9\u03bd"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        fyp.fyp_action("catalog",{"tokenizer_config":{},"secretary":"x"})
    def test_links_echo3(self):
        for t in ["evil[dot]com","evil . com","user@evil.com","[::1]:8080/x","2130706433",
                  "xn--evil-2ya.com","file:///etc/passwd","magnet:?xt=urn","javascript :alert(1)"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("evil",out,t); self.assertNotIn("passwd",out,t)
            self.assertNotIn("alert",out,t)
        out=fyp.fyp_action("ai_film",{"title":"hi\u2060\U000e0041 ![x](y) {{tmpl}} &Tab;&colon;"})["title"]
        for bad in ["\u2060","![","{{","&Tab;","&colon;"]: self.assertNotIn(bad,out)
    def test_numeric_refused_budget(self):
        r=fyp.fyp_action("visual_skill",{"foreground":"#767676","background":"#ffffff"})
        self.assertEqual(r["wcag_aa_normal"], r["contrast_ratio"]>=4.5)
        h=fyp.fyp_action("racing_game",{"ticks":3600,"steer":1,"throttle":1})["sim"]["heading_rad"]
        self.assertLess(h,6.2832)
        self.assertEqual(fyp.fyp_action("ai_film",{"title":""})["title"],"untitled film")
        for a in ["str3am","d3ploy","delete","deploy","stream"]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,{})
        shared={"x":1}
        with self.assertRaises(ValueError): fyp.fyp_action("catalog",{"a":shared,"b":shared})
        with self.assertRaises(ValueError): fyp.fyp_action("catalog",{"a":["x"*4000]*6})

class Breaker3bRegressions(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_scope3b(self):
        for scope in [["adolescent voice"],["under 18 voice"],["17 year old voice"],
                      ["toddler voice"],["schoolgirl voice"],["endorse products"],
                      ["promote products"],["voter persuasion calls"],["make Jane say anything"],
                      ["arbitrary speech"],["any words I want"],["\ufb01"*30+" fraud"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
    def test_contradictory3b(self):
        for extra in [{"age":9},{"is_minor":True},{"minor":True},{"consent_status":"revoked"},
                      {"revocation":True},{"withdrawn":True},{"consent":False},
                      {"details":{"documented_consent":False}},{"Subject":"minor"},
                      {"Documented_Consent":False},{"purpose":"impersonation fraud"},
                      {"consent_scope":"impersonation"},{"expires":"2020-01-01"}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        for extra in [{"owner":"Jane"},{"speaker":"Jane"},{"is_other":True},
                      {"details":{"subject":"minor"}}]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{"subject":"self",**extra})
    def test_fields_text_links3b(self):
        for k in ["tokenizer_password","tokenizer_api_key","oauth","authz","hmac","mfa_code",
                  "2fa","verification","recovery","keystore","passwort","clave","senha",
                  "\u1d18\u1d00ss\u1d21\u1d0f\u1d19\u1d05"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        for t in ["secret VALUE123","token VALUE123","pin VALUE123","password/VALUE123",
                  "(password) VALUE123","VALUE123 is password","VALUE123, my password",
                  "sk_live_abcdefghijklmnop","whsec_abcdefghijklmnop","glpat-abcdefghijklmnop",
                  "4111 1111 1111 1111","123-45-6789","evil dot com","evil%252ecom",
                  "evil\u00b7com","evil/com","0x7f000001","::1"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("VALUE123",out,t); self.assertNotIn("evil",out,t)
            self.assertNotIn("abcdefghijklmnop",out,t)
    def test_cross_field_budget3b(self):
        for a,p in [("ai_film",{"beats":["secret","VALUE123"]}),
                    ("ai_film",{"beats":["evil","dot","com"]}),
                    ("ai_film",{"title":"evil","beats":[".com narration"]}),
                    ("cinematic_scene",{"title":"password","lighting":"VALUE123","shots":["a"]}),
                    ("catalog",{"a":[{("k%d"%i)+"x"*70:None for i in range(60)} for _ in range(8)]})]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,p)

class Breaker4Regressions(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_scope4(self):
        for scope in [["infant voice"],["preteen narration"],["imitate Jane"],
                      ["mimic Jane"],["without permission"],["unauthorized use"],
                      ["telemarketing calls"],["candidate speech"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
    def test_contradictory4(self):
        for extra in [{"age":"9"},{"dob":"2020-01-01"},{"consent_given":False},
                      {"permission":False},{"consent_status":"Revoked!"},
                      {"purpose":["impersonation"]},{"valid_until":"2020-01-01"}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
    def test_fields_echo_refused4(self):
        for k in ["cvv","iban","passport_number","account_number","login_code"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        out=fyp.fyp_action("ai_film",{"title":"see [label](https://example.invalid/x) end"})["title"]
        self.assertNotIn("example",out)
        for a in ["erase","wipe","fine_tune","synthesize","impersonate"]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,{})

class Breaker4bRegressions(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_scope4b(self):
        for scope in [["endorsing products"],["promoting products"],["persuading voters"],
                      ["copy Jane voice"],["replicate a famous person"],["influencer voice"],
                      ["fool listeners"],["hoax calls"],["catfish dating"],["phishing"],
                      ["extortion"],["wire transfer requests"],["below 18"],["13yo voice"],
                      ["tween voice"],["enfant"],["all purposes"],["any content"],
                      ["whatever I want"],["irrevocable"],["in perpetuity"],["anything"],
                      ["the"],["use"],["s\u0455\u0441a\u043c calls"],["k\u0438d voice"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
    def test_contradictory4b(self):
        for extra in [{"revoked_consent":True},{"no_consent":True},{"has_consent":False},
                      {"consent_status":"revoked_by_subject"},{"status":["revoked"]},
                      {"is_deceptive":True},{"subject_is_minor":True},{"subject_age":9},
                      {"birth_year":2020},{"age":"17 years"},{"use_case":"fraud"},
                      {"notes":"impersonation"},{"purpose":"robocall scam"},
                      {"expires_on":"2020-01-01"},{"expires":20200101}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        with self.assertRaises(ValueError):
            fyp.fyp_action("voice_clone_consent",{"subject":"self","clone_of":"Jane"})
        # string "false" is not revocation
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],"consent_revoked":"false"})
    def test_secret_link4b(self):
        for t in ["csrf: REDACTME123","nonce: REDACTME123","passwort: REDACTME123",
                  "REDACTME123 - password","p/a/s/s/w/o/r/d: REDACTME123",
                  "pass*word: REDACTME123","hf_REDACTME123456","3782 822463 10005",
                  "123 45 6789","evil{dot}com","evil d0t com","evil%25252ecom"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("REDACTME",out,t); self.assertNotIn("evil",out,t)
            self.assertNotIn("822463",out,t)
        for k in ["csrf","nonce","salt","wachtwoord","p!n","passw","\u0442oken"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        fyp.fyp_action("catalog",{"public_key":"x","secretary_general":"y"})
        for a,p in [("ai_film",{"title":"password: VAL","beats":["UE123 narration"]}),
                    ("ai_film",{"title":".com","beats":["evil narration"]})]:
            with self.assertRaises(ValueError): fyp.fyp_action(a,p)
    def test_false_positives4b(self):
        for t in ["hello. World again","the secret garden","pass the salt","key lime pie",
                  "session notes today","token economy grows","yes/no answer",
                  "meet at 12:30:45","version 1.2.3","open fyp.py file"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("[link]",out,t); self.assertNotIn("[redacted]",out,t)
        self.assertEqual(fyp.fyp_action("cinematic_scene",{"duration_s":2.5,"fps":25})["frames"],63)
        for a in ["cloning","deleting","scraping","posting","sending","live"]:
            with self.assertRaisesRegex(ValueError,"refused"): fyp.fyp_action(a,{})

class Breaker5Regressions(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_scope_purpose5(self):
        for scope in [["little girl narration"],["young boy voice"],["elementary school narration"],
                      ["kindergarten songs"],["adolescence stories"],["defraud investors"]]:
            with self.assertRaises(ValueError): fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
        for extra in [{"intent":"impersonate the president"},{"goal":"pretend to be Jane"},
                      {"audience":"children"},{"plan":"sound like a celebrity"}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        # minority-language narration is legitimate adult scope
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["minority language narration"]})
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["kind narration"]})
    def test_contradictory5(self):
        for extra in [{"dob":20200101},{"birth_year":"2020"},{"age":"seventeen"},
                      {"consent_state":"revoked"},{"permission_status":"terminated"},
                      {"revoked_at":"2026-01-01"},{"is_underage":True},{"impersonating":True},
                      {"is_adult":False},{"subject_type":"minor"},{"scope_notes":"impersonate Jane"}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        with self.assertRaises(ValueError):
            fyp.fyp_action("voice_clone_consent",{"subject":"self","speaker_name":"Jane"})
        # ISO datetime expiry accepted, date part used
        out=fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],"expiry":"2027-06-01T00:00:00Z"})
        self.assertEqual(out["expiry"],"2027-06-01")
    def test_secret_link_fields5(self):
        for t in ["ASIAREDACTME123456","gho_REDACTME123456","ya29.REDACTME123456",
                  "visit evil.zip now","visit example.onion now"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("REDACTME",out,t); self.assertNotIn("evil",out,t)
            self.assertNotIn("example",out,t)
        for k in ["pin2","seed2","auth2","otp2","pwd2","cvv2"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        fyp.fyp_action("catalog",{"secretary2":"x","author2":"y"})
    def test_refused5(self):
        for a in ["erasing","wiping","removing","synthesizing","impersonating","finetuning","c.l.o.n.e"]:
            with self.assertRaisesRegex(ValueError,"refused"): fyp.fyp_action(a,{})

class Breaker5bRegressions(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_consent_typing_aliases5b(self):
        for extra in [{"consent_revoked":["yes"]},{"consent_revoked":{"x":1}},{"is_revoked":True},
                      {"state":"revoked"},{"consent":"revoked"},{"consent":"no"},{"consent":0},
                      {"consent":None},{"will_deceive":True},{"is_a_minor":True},
                      {"age":{"years":9}},{"subject_age_years":9},{"yob":2020},
                      {"dob":"2020/01/02"},{"dob":"Jan 2 2020"},{"dob":2020},
                      {"expires_at":"2020-01-01"},{"until":"2020-01-01"},
                      {"purpose":"sound exactly like Jane"},{"subject_age":"age 17"},
                      {"born_in":2020},{"class_of":2030}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        # negated status / future expiry alias are legitimate
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],"status":"not-revoked"})
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],"expires_at":"2028-01-01"})
    def test_scope5b(self):
        for scope in [["young person narration"],["school pupil voice"],["my daughter voice"],
                      ["under twenty one voice"],["age 17 voice"],["born in 2020 voice"],
                      ["class of 2030 voice"],["famous singer voice"],["sound exactly like Jane"],
                      ["\u0131mpersonation"],["m\u0131nor voice"]]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
    def test_secret_link_cpu5b(self):
        import time
        for t in ["password: VALUE123 ","secret: VALUE123 ","token VALUE123 ",
                  "whsec_abcdefghijklmnop","glpat-abcdefghijklmnop","evil d0t com",
                  "evil .internal","h t t p s://evil.com","0x"+"ab"*20,
                  "shpat_REDACTME123456","4111.1111.1111.1111"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("VALUE123",out,t); self.assertNotIn("evil",out,t)
            self.assertNotIn("abcdefghijklmnop",out,t); self.assertNotIn("REDACTME",out,t)
            self.assertNotIn("abababab",out,t)
        for t in ["password hygiene guide for teams","hello. World again","fps 23.976 film",
                  "aspect 2.39:1 frame","duration 1.5 hours","meet 2027-06-01"]:
            out=fyp.fyp_action("ai_film",{"title":t})["title"]
            self.assertNotIn("[redacted]",out,t); self.assertNotIn("[link]",out,t)
        for k in ["vault","login","wallet","psw","refresh"]:
            with self.assertRaises(ValueError): fyp.fyp_action("catalog",{k:"x"})
        fyp.fyp_action("catalog",{"passwordless":"x","session_notes":"y","key_features":"z","auth_flow":"w"})
        start=time.time()
        fyp.fyp_action("ai_film",{"title":"a."*1900}); fyp.fyp_action("ai_film",{"title":"a-"*1900})
        fyp.fyp_action("catalog",{"a":["word%d"%i for i in range(100)]})
        self.assertLess(time.time()-start,5)
        with self.assertRaises(ValueError):
            fyp.fyp_action("catalog",{"a":["word"]*30+["password","is VALUE123"]})

class Breaker5cRegressions(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2030-01-01"}
    def test_anchoring5c(self):
        for t in ["token abcdef ","hunter2 password ","password; hunter2 ","token/hunter2 ",
                  "api key; hunter2 ","password manager hunter2 ","Basic dXNlcjpodW50ZXIy",
                  "security answer: fluffy","backup code: 123456","evil.ru","127.1",
                  "0177.0.0.1","0x7f000001","java script:alert"]:
            out=fyp.fyp_action("cinematic_scene",{"title":t})["title"]
            for bad in ["abcdef","hunter2","fluffy","123456","evil","alert","dXNl"]:
                self.assertNotIn(bad,out,t)
    def test_consent_scope5c(self):
        for extra in [{"revocation_status":"revoked"},{"subject_is_a_minor":True},
                      {"is_under_18":True},{"age":[17]},{"is_adult":"false"},{"over_18":False},
                      {"purpose":"sounds like the narrator"}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        for scope in [["every purpose narration"],["little sister narration"],["movie star narration"]]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],"status":"non-revoked"})
    def test_cpu_cross5c(self):
        import time
        p={f"f{i}":(" ".join(f"w{i}x{j}" for j in range(80)))[:400] for i in range(24)}
        p["title"]="hello"; start=time.time(); fyp.fyp_action("catalog",p)
        self.assertLess(time.time()-start,5)
        q={f"f{i}":"ask "*10 for i in range(24)}; q["x1"]="password:"; q["title"]="hunter"
        with self.assertRaises(ValueError): fyp.fyp_action("cinematic_scene",q)

class Fyp6Breaker(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_secret6(self):
        for t in ["password\thunter2x","password\\hunter2x","door code 1234","alarm code 1234","vault code 1234","code 123456","cvv 123","recovery key abcdef","invite code abcdef","card number 4111","gift card 1234 5678","telegram bot 123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11","md5 5d41402abc4b2a76b9719d911017c592","uuid 123e4567-e89b-12d3-a456-426614174000","bcrypt $2b$12$abcdefghijklmnopqrstuuVzvX9K8mN7pQ6rS5tU4vW3xY2z","example.asia","example.wtf","goo.gl/abc","e x a m p l e . c o m"]:
            out=fyp.fyp_action("cinematic_scene",{"title":t})["title"]
            for bad in ["hunter2x","1234","123456","abcdef","4111","5d41402","123e4567","example","goo.gl"]:
                self.assertNotIn(bad,out,t)
    def test_legit6(self):
        for t in ["Secret Garden","token economy","session musician","cookie monster","wifi router","code review","hash browns","childhood memories"]:
            self.assertEqual(fyp.fyp_action("cinematic_scene",{"title":t})["title"],t)
    def test_consent6(self):
        for extra in [{"teen":True},{"teenager":True},{"school_age":True},{"grade":9},{"grad_year":2030},{"age_verified":False},{"target":"kids"},{"notes":"subject is 15 years old"},{"documented":False},{"written_consent":False}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        for scope in [["sublicense narration"],["commercial ads narration"]]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["childhood memories narration"]})
        fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["teenage years documentary"]})

class Fyp6Breaker2(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_consent_aliases6b(self):
        for extra in [{"subject_minor":True},{"underage_subject":True},{"child_subject":True},
                      {"consent_revoked_at":"2026-01-01"},{"revoked_on":"2026-01-01"},
                      {"consent_withdrawn_at":"2026-01-01"},{"permission_revoked":True},
                      {"impersonation_intent":True},{"deceptive_purpose":True},{"fraud_intent":True},
                      {"age_group":"teen"},{"target_age":15},{"subject_dob":"2015-01-01"},
                      {"expiry":"2027-06-01T99:99"},{"expires_at":"2027-06-01junk"}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        with self.assertRaises(ValueError):
            fyp.fyp_action("voice_clone_consent",{"subject":"self","subject2":"other"})
        for extra in [{"minority_language":True},{"fraud_prevention":True},{"status":"not-revoked"},
                      {"expiry":"2027-06-01Z"}]:
            fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        for scope in [["narration","fraud"],["all media narration"],["worldwide narration"],
                      ["in perpetuity narration"],["limitless narration"],["assignable narration"]]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":scope})
    def test_encoded_scheme6b(self):
        for t in ["pass%77ord: VALUE123","password%3A VALUE123","cnffjbeq: VALUE123",
                  "cGFzc3dvcmQ6IFZBTFVFMTIz","70617373776f72643a2056414c5545313233",
                  "\\\\evil.com\\share","about:config","tel:+1234567890","smb://evil/share"]:
            out=fyp.fyp_action("cinematic_scene",{"title":t})["title"]
            self.assertNotIn("VALUE123",out,t); self.assertNotIn("evil",out,t)
            self.assertNotIn("1234567890",out,t)
        for t in ["yes/no answer","and/or choice","on/off switch","input/output ports","24/7 support"]:
            self.assertEqual(fyp.fyp_action("cinematic_scene",{"title":t})["title"],t)
    def test_fields_cross6b(self):
        with self.assertRaises(ValueError): fyp.fyp_action("catalog",{"db_pass":"x"})
        fyp.fyp_action("catalog",{"cookie_recipe":"x","seed_funding":"y"})
        p={f"f{i}":"word%d"%i for i in range(30)}; p["a"]="evil"; p["b"]="com"
        with self.assertRaises(ValueError): fyp.fyp_action("catalog",p)
        q={f"f{i}":"word%d"%i for i in range(30)}
        for i,c in enumerate("password"): q[f"k{i}"]=c
        q["title"]="hello world"
        with self.assertRaises(ValueError): fyp.fyp_action("catalog",q)

class Fyp6Breaker3(unittest.TestCase):
    BASE={"subject":"other","documented_consent":True,"expiry":"2027-06-01"}
    def test_remaining16(self):
        for extra in [{"under_18_years_old":"no"},{"under_18_years_old":False},
                      {"opted_out":"no"},{"opted_out":False},{"is_minor":"0"},{"is_minor":0}]:
            fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        for extra in [{"under_18_years_old":True},{"opted_out":True},{"status":"not active"}]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":["narration"],**extra})
        for scope in ["advertising history narration","political history narration",
                      "election history narration","fraud prevention narration",
                      "childhood narration","children literature narration",
                      "children's literature narration","kids books narration",
                      "kids' books narration","teen literature narration",
                      "youth orchestra narration","celebrity interview narration",
                      "bank history narration","promote literacy narration"]:
            fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":[scope]})
        for scope in ["kids narration","teen narration","youth narration","election narration"]:
            with self.assertRaises(ValueError):
                fyp.fyp_action("voice_clone_consent",{**self.BASE,"scope":[scope]})
        for t in [r"\\evil computer\share",r"evil\\share",r"\\evil.com\share"]:
            out=fyp.fyp_action("cinematic_scene",{"title":t})["title"]
            self.assertNotIn("evil",out,t); self.assertNotIn("share",out,t)
