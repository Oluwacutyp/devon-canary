"""Jackmudr mine: native avatar/streamer organ, no fake externals."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar


def _raises(fn):
    try:
        fn()
    except ValueError as e:
        return str(e)
    raise AssertionError("expected ValueError")


def test_catalog_maps_all_20_honestly():
    cat = avatar.catalog()
    assert len(cat) == 20
    names = [c["project"] for c in cat]
    for n in ("Iki", "Mesh Avatar Studio", "See-through",
              "Still2Rig PSD", "Live2D Add Motion", "MCP Blender",
              "VRM Add-on", "lilToon", "UniVRM", "TalkingHead",
              "MediaPipe", "OpenSeeFace", "XR Animator",
              "VMagicMirror", "VTube Studio API", "AIRI",
              "Persona Engine", "AITuberKit", "Voice Changer", "OBS"):
        assert n in names
    assert all(c["external_required"] and c["runtime_external"]
               for c in cat)
    st = avatar.avatar_status()
    assert st["projects_mapped"] == 20 and st["live"] is False
    assert st["external_required"] == 20 and st["runtime_external"] == 20


def test_rig_plan_missing_named_and_guards():
    r = avatar.rig_plan("wife.png", ["face", "eye_l", "eye_r", "mouth"],
                        1024, 1024, "live2d")
    assert r["ready"] is False and r["missing_required"] == ["body"]
    assert r["exported"] is False and r["layers"]
    full = avatar.rig_plan("a.psd", list(avatar.REQUIRED_PARTS), 800, 1000)
    assert full["ready"] is True
    assert "URL/path" in _raises(lambda: avatar.rig_plan(
        "https://x.example/a.png", []))
    assert "URL/path" in _raises(lambda: avatar.rig_plan("../a.png", []))
    assert "unknown part" in _raises(lambda: avatar.rig_plan(
        "a.png", ["tail"]))
    assert "target" in _raises(lambda: avatar.rig_plan(
        "a.png", [], target="unity"))


def test_expression_blink_deterministic():
    a = avatar.expression_timeline("happy", 0.8, 6.0, seed=7)
    b = avatar.expression_timeline("happy", 0.8, 6.0, seed=7)
    assert a == b and a["blinks_at"]
    assert all(0 <= f["eye_open"] <= 1 for f in a["frames"])
    assert min(f["eye_open"] for f in a["frames"]) < 0.85  # blink dips
    assert max(f["mouth_curve"] for f in a["frames"]) > 0.5
    assert "emotion" in _raises(
        lambda: avatar.expression_timeline("furious"))
    assert "intensity" in _raises(
        lambda: avatar.expression_timeline("happy", 2.0))


def test_lipsync_strips_secrets_and_links():
    r = avatar.lipsync_timeline(
        "hello chat, stream key: hunter2secret see https://x.example/a")
    blob = json.dumps(r)
    assert "hunter2secret" not in blob and "x.example" not in blob
    assert r["visemes"] and r["seconds"] > 0
    assert r["visemes"][0]["viseme"] == "HH"


def test_tracking_pose_smoothing_and_nan_guard():
    lm = {"nose": [0.56, 0.5], "eye_l": [0.42, 0.4],
          "eye_r": [0.58, 0.4], "mouth_l": [0.44, 0.62],
          "mouth_r": [0.58, 0.62], "lid_l": [0.42, 0.405],
          "lid_r": [0.58, 0.405]}
    r = avatar.tracking_frame(lm)
    assert r["pose"]["yaw"] > 0 and r["pose"]["blink"] > 0.5
    assert r["camera_opened"] is False and r["model_run"] is False
    sm = avatar.tracking_frame(lm, prev={"yaw": 0.0}, smoothing=0.5)
    assert 0 < sm["pose"]["yaw"] < r["pose"]["yaw"]
    bad = dict(lm, nose=[math.nan, 0.5])
    assert "finite" in _raises(lambda: avatar.tracking_frame(bad))
    assert "missing landmark" in _raises(
        lambda: avatar.tracking_frame({"nose": [0.5, 0.5]}))


def test_persona_and_audience_queue_guards():
    p = avatar.persona_spec("Mimi", ["cheerful"], ["lets go!"],
                            ["no real-money bets"], game="chess")
    assert p["claims_human"] is False and p["game"] == "chess"
    q = avatar.audience_queue([
        {"user": "a", "text": "hi!", "priority": 1},
        {"user": "a", "text": "hi!"},                      # dupe
        {"user": "b", "text": "password: hunter2 https://spam.example",
         "priority": 9},
        {"user": "a", "text": "again"}, {"user": "a", "text": "third"},
    ], limit=5)
    blob = json.dumps(q)
    assert "hunter2" not in blob and "spam.example" not in blob
    assert q["posted"] is False and q["dropped"] >= 2
    assert q["queue"][0]["user"] == "a"  # unverified priority: FIFO
    assert all(r["priority_verified"] is False for r in q["queue"])
    assert "secret field refused" in _raises(lambda: avatar.audience_queue(
        [{"user": "x", "text": "hi", "stream_key": "abc"}]))


def test_voice_plan_ssml_escaped_no_conversion_claim():
    r = avatar.voice_plan("<script>alert(1)</script> hello", 1.2, 1.1)
    assert "<script>" not in r["ssml"] and "alert" not in r["ssml"]
    assert r["voice_converted"] is False and r["lipsync"]["visemes"]
    assert "voice must be" in _raises(
        lambda: avatar.voice_plan("hi", voice="rvc-clone"))


def test_scene_combos_and_go_live_refused():
    for combo, projects in avatar.COMBOS.items():
        s = avatar.scene_plan(combo, game="chess")
        assert s["projects"] == projects and s["go_live"] is False
        assert s["obs_scene"]["sources"]
    assert "refused" in _raises(
        lambda: avatar.avatar_action("go_live", {}))
    assert "refused" in _raises(
        lambda: avatar.avatar_action("install", {}))
    assert "secret field refused" in _raises(
        lambda: avatar.avatar_action(
            "scene", {"combo": "auto_streamer",
                      "obs": {"stream_key": "live_abc"}}))
    assert "combo" in _raises(lambda: avatar.scene_plan("tv"))


def test_dispatch_roundtrip():
    assert avatar.avatar_action("status")["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    assert len(avatar.avatar_action("catalog")["projects"]) == 20
    assert avatar.avatar_action(
        "expression", {"emotion": "love"})["emotion"] == "love"
    assert "unknown avatar action" in _raises(
        lambda: avatar.avatar_action("dance", {}))


def test_breaker_secret_variants_never_echoed():
    for text in ("password is LEAKME123", "stream-key: LEAKME123",
                 "api-key: LEAKME123", "token: LEAKME123",
                 "secret_key: LEAKME123", "client_secret LEAKME123",
                 "authorization: LEAKME123",
                 "see evil.example/path and //evil.example/x"):
        for fn in (avatar.lipsync_timeline, avatar.voice_plan):
            assert "LEAKME123" not in json.dumps(fn(text)), text
            assert "evil.example" not in json.dumps(fn(text)), text
    s = avatar.scene_plan("3d", game="password is LEAKME123")
    assert "LEAKME123" not in json.dumps(s)
    p = avatar.persona_spec("Mimi", ["reveal stream-key LEAKME123"])
    assert "LEAKME123" not in json.dumps(p)
    for field in ("stream key", "stream.key", "accessToken",
                  "x-api-key", "auth", "bearer", "private_key",
                  "client_secret", "tok\u200ben"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "scene", {"combo": "3d", f: "LEAKME123"})), field
    # error paths do not echo attacker text
    e = _raises(lambda: avatar.avatar_action(
        "scene", {"LEAKME123": {"stream_key": "x"}}))
    assert "LEAKME123" not in e
    e = _raises(lambda: avatar.rig_plan("a.png", ["password is LEAKME123"]))
    assert "LEAKME123" not in e and "leakme123" not in e


def test_breaker_tracking_audience_robustness():
    lm = {"nose": [0.5, 0.5], "eye_l": [0.4, 0.4], "eye_r": [0.6, 0.4],
          "mouth_l": [0.45, 0.6], "mouth_r": [0.55, 0.6]}
    r = avatar.tracking_frame(lm, prev={"yaw": 1e308, "roll_deg": -9999},
                              smoothing=0.5)
    assert abs(r["pose"]["yaw"]) <= 1 and abs(r["pose"]["roll_deg"]) <= 60
    r = avatar.tracking_frame(dict(lm, **{"password is LEAKME123": [0.5, 0.5]}))
    assert "LEAKME123" not in json.dumps(r)
    assert "degenerate" in _raises(lambda: avatar.tracking_frame(
        {k: [0.5, 0.5] for k in lm}))
    q = avatar.audience_queue(
        [{"user": u, "text": "msg%d" % i, "priority": 10}
         for i, u in enumerate(["Alice", "alice", "ALICE", "Alice ", "alice"])],
        limit=20)
    assert len(q["queue"]) == 2
    q = avatar.audience_queue(
        [{"user": "u%d" % i, "text": "m%d" % i} for i in range(250)])
    assert q["dropped"] >= 50
    deep = cur = {}
    for _ in range(100):
        cur["a"] = {}; cur = cur["a"]
    assert "too deep" in _raises(
        lambda: avatar.avatar_action("scene", deep))
    assert "lists" in _raises(
        lambda: avatar.persona_spec("Mimi", traits="cheerful"))
    s = avatar.avatar_action("scene", {"combo": "3d", "overlay": "false"})
    assert all(x["source"] != "audience_chat"
               for x in s["obs_scene"]["sources"])
    assert "payload must be" in _raises(
        lambda: avatar.avatar_action("status", []))


def test_breaker2_secret_link_tracking_audience():
    for text in ("passcode: LEAKME123", "pin is LEAKME123",
                 "otp: LEAKME123", "one-time code: LEAKME123",
                 "session_id: LEAKME123", "cookie: LEAKME123",
                 "credentials LEAKME123", "access_key: LEAKME123",
                 "refresh_token: LEAKME123", "auth_token LEAKME123",
                 "token LEAKME123", "authorization Bearer LEAKME123",
                 '"password": "LEAKME123"', "password - LEAKME123",
                 "password -> LEAKME123", "password is the LEAKME123",
                 "pass\u200bword: LEAKME123", "pass word: LEAKME123",
                 "p a s s w o r d: LEAKME123",
                 "passw\u043erd: LEAKME123", "stream.key: LEAKME123",
                 "stream  key: LEAKME123"):
        assert "LEAKME123" not in json.dumps(
            avatar.lipsync_timeline(text)), text
    for text in ("evil[.]com", "evil(dot)com", "evil dot com",
                 "evil . com", "evil\u3002com", "evil%2ecom",
                 "1.2.3.4/admin", "localhost:8080/admin",
                 "bit.ly/abc", "evil.zip/x", "sub.evil.com/path",
                 "evil.co.uk/path", "javascript:alert(1)"):
        out = avatar._clean_text(text)
        assert "evil" not in out and "1.2.3.4" not in out, text
        assert "localhost" not in out and "bit.ly" not in out, text
    for field in ("passcode", "pin", "otp", "session_id",
                  "refreshToken", "auth_token", "access_key",
                  "stream_keys", "my_password", "password_hash",
                  "set-cookie", "x-auth-token", "jwt", "obs_key",
                  "live_key", "ingest_key"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "scene", {"combo": "3d", f: "LEAKME123"})), field
    assert "text required" in _raises(
        lambda: avatar.voice_plan({"password": "LEAKME123"}))
    lm = {"nose": [0.5, 0.5], "eye_l": [0.4, 0.4],
          "eye_r": [0.6, 0.4], "mouth_l": [0.45, 0.6],
          "mouth_r": [0.55, 0.6],
          "password is LEAKME123": [0.5, 0.5]}
    r = avatar.tracking_frame(lm, prev={"blink": 1, "eye_open": 1},
                              smoothing=0)
    assert "leakme123" not in json.dumps(r).lower()
    assert r["pose"]["eye_open"] == 0.0
    assert "degenerate" in _raises(lambda: avatar.tracking_frame(
        dict(lm, mouth_r=[0.45, 0.6])))
    assert "duplicate" in _raises(lambda: avatar.tracking_frame(
        dict(lm, Eye_L=[0.1, 0.1])))
    q = avatar.audience_queue(
        [{"user": u, "text": "m%d" % i} for i, u in enumerate(
            ["alice", "alice\u200b", "\uff21lice", "alic\u0435",
             "\u202ealice", "ALICE"])], limit=20)
    assert len(q["queue"]) == 2
    q = avatar.audience_queue([{"user": "a", "text": "hi!"},
                               {"user": "a", "text": "hi !"}])
    assert len(q["queue"]) == 1
    assert "secret field refused" in _raises(
        lambda: avatar.audience_queue(
            [{"user": "u%d" % i, "text": "x"} for i in range(200)]
            + [{"user": "z", "text": "hi", "stream_key": "s"}]))
    s = avatar.scene_plan("3d", overlay="false")
    assert all(x["source"] != "audience_chat"
               for x in s["obs_scene"]["sources"])
    assert "parts must be" in _raises(
        lambda: avatar.rig_plan("a.png", parts={"face": 1}))
    ssml = avatar.voice_plan("hi\ud800there")["ssml"]
    ssml.encode("utf-8")  # no lone surrogate crash


def test_breaker3_secret_link_tracking_action():
    for text in ("my password's LEAKME123 ok", "the password, LEAKME123",
                 "passphrase LEAKME123", "seed phrase LEAKME123",
                 "recovery code LEAKME123", "auth LEAKME123",
                 "ssh key LEAKME123", "ftp://evil.example/x",
                 "mailto:x@evil.example", "<script>LEAKME123</script> hi"):
        out = avatar.lipsync_timeline(text)["text"]
        assert "LEAKME123" not in out and "evil" not in out, (text, out)
    for field in ("passphrase", "mnemonic", "otpcode", "broadcast_key2",
                  "stream_url", "pwdHash", "securityCode"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "scene", {"combo": "3d", f: "LEAKME123"})), field
    lm = {"nose": [0.5, 0.55], "eye_l": [0.4, 0.45],
          "eye_r": [0.6, 0.45], "mouth_l": [0.45, 0.5],
          "mouth_r": [0.55, 0.5]}
    assert "mouth not below nose" in _raises(
        lambda: avatar.tracking_frame(lm))
    for act in ("go-live", "golive", "broadcast", " GO_LIVE "):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act


def test_breaker3b_filler_header_bare_link():
    for text in ("password. LEAKME123", "password equals LEAKME123",
                 "password for wifi is LEAKME123",
                 "auth code LEAKME123", "LEAKME123 is my password",
                 "passwords: LEAKME123", "pass_word: LEAKME123",
                 "seed LEAKME123", "backup code LEAKME123",
                 "Authorization: Bearer LEAKME123",
                 "cookie: session=abc; other=LEAKME123",
                 "p@ssw0rd: LEAKME123", "evil[dot]example",
                 "magnet:?xt=urn:btih:LEAKME123", "[::1]/admin",
                 "sk-proj-1234567890abcdefXYZ"):
        out = avatar.lipsync_timeline(text)["text"]
        assert "LEAKME123" not in out and "evil" not in out, (text, out)
        assert "sk-proj" not in out and "::1" not in out, (text, out)
    for field in ("pin_code", "oauth", "seed", "database_url",
                  "backup_code", "refresh"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "scene", {"combo": "3d", f: "x"})), field
    assert "finite" in _raises(
        lambda: avatar.rig_plan("a.png", width=10 ** 400))


def test_breaker4_strong_secret_link_field_rig():
    for text in ("password? LEAKME123", "password1: LEAKME123",
                 "mypassword: LEAKME123", "pass.word: LEAKME123",
                 "p4ssword: LEAKME123", "pa55word: LEAKME123",
                 "password&#58; LEAKME123", "password%3A LEAKME123",
                 "password is the value of the LEAKME123",
                 "key: LEAKME123", "passkey: LEAKME123",
                 "LEAKME123 is a password", "LEAKME123, my password",
                 "sk_live_LEAKME123456", "whsec_LEAKME123456",
                 "glpat-LEAKME123456",
                 "-----BEGIN PRIVATE KEY-----abc-LEAKME123-def",
                 "my pass phrase is correct horse battery",
                 "user+LEAKME123@evil.com", "evil{.}com",
                 "evil,com", "evilhost/admin"):
        out = avatar.lipsync_timeline(text)["text"]
        assert "LEAKME" not in out and "correct horse" not in out, (text, out)
        assert "evil" not in out, (text, out)
    for field in ("keys", "pins", "p@ssword", "tok3n", "redis_url",
                  "mongodb_uri", "x-auth", "smtp_pass",
                  "broadcast_url"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "scene", {"combo": "3d", f: "x"})), field
    for img in ("password-is-LEAKME123.png", "evil.example.com.png"):
        assert "secret/link" in _raises(
            lambda i=img: avatar.rig_plan(i, ["face"], 10, 10)), img
    assert avatar.rig_plan("avatar.png", ["face"], 10, 10)["image"]


def test_breaker5_regressions():
    for text in ("AUTH_KEY=LEAKME123", "DB_PASS=LEAKME123",
                 "SharedAccessSignature=LEAKME123", "sig=LEAKME123",
                 "pass is LEAKME123", "the key LEAKME123",
                 "webhook: LEAKME123", "dsn=LEAKME123",
                 "security answer is LEAKME123",
                 "auth is LEAKME123 extraFake",
                 "p@$$word is LEAKME123", "s3cr3t is LEAKME123",
                 "t0k3n is LEAKME123",
                 "p_a_s_s_w_o_r_d is LEAKME123",
                 "t_o_k_e_n is LEAKME123",
                 "pass\u2066word is LEAKME123",
                 "p\u0251ssword is LEAKME123",
                 "%25252570assword is LEAKME123",
                 "LEAKME123 is password", "LEAKME123 - my password",
                 "LEAKME123 (password)", "ASIAFAKEFAKEFAKEFAKE",
                 "abcd-efgh-ijkl-mnop-qrst", "basic LEAKME-123456",
                 "visit evil\u2022online/path", "evil{.}online/path",
                 "evil_site.com/path", "visit 2001:db8::1/admin"):
        out = avatar.lipsync_timeline(text)["text"]
        assert "LEAKME" not in out and "evil" not in out, (text, out)
        assert "ASIAFAKE" not in out and "abcd-efgh" not in out, (text, out)
    for field in ("pa55word", "p@55w0rd", "5ecret", "7oken",
                  "pass123word"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action("status", {f: "x"})), field
    assert "secret field refused" in _raises(
        lambda: avatar.avatar_action("status", {"x": {"password"}}))
    err = _raises(lambda: avatar.avatar_action("stream_LEAKME123"))
    assert "LEAKME" not in err
    for img in ("s3cr3t.png", "pas sword.png", "evil_site.com.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i, ["face"], 10, 10)), img


def test_breaker6_regressions():
    import time
    for text in ("codeword is LEAKME123", "LEAKME123 is the codeword",
                 "xsrf LEAKME123", "csrf token LEAKME123",
                 "mfa code LEAKME123", "verification LEAKME123",
                 "p a s s LEAKME123", "a p i k e y LEAKME123",
                 "xai-LEAKME12345678", "hf_LEAKME12345678",
                 "gsk_LEAKME12345678", "gho_" + "L" * 36,
                 "postgres://user:LEAKME123@host/db",
                 "visit evil..online/path", "visit evil|online/path"):
        out = avatar.lipsync_timeline(text)["text"]
        assert "LEAKME" not in out and "evil" not in out, (text, out)
    for field in ("codeword", "csrf", "xsrf", "mfa", "authenticator",
                  "recoveryPhrase"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action("status", {f: "x"})), field
    for act in ("golive_now", "start_broadcast", "publish_now",
                "install_obs", "open_camera", "voice_clone",
                "fetch_url", "rtmp_push"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    for text in ("private: LEAKME123", "a u t h: LEAKME123",
                 "t+o+k+e+n: LEAKME123", "LEAKME123 password",
                 "correct horse battery staple is my passphrase",
                 "evil.com?x=LEAKME123", "evilhost:8080/path",
                 "/invite/LEAKME123", "evil_dot_com",
                 "3782 822463 10005", "gb29nwbk60161331926819"):
        out = avatar.lipsync_timeline(text)["text"]
        assert "LEAKME" not in out and "evil" not in out, (text, out)
    for field in ("2fa_code", "client_id", "vault", "login", "api"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action("status", {f: "x"})), field
    start = time.time()
    avatar._clean_text("x" * 5000)
    avatar._clean_text("z-" * 2000)
    assert time.time() - start < 2.0


def test_breaker7_regressions():
    for text in ("ρassword: LEAKME123", "p*a*s*s*w*o*r*d: LEAKME123",
                 "wachtwoord: LEAKME123", "密码: LEAKME123",
                 "パスワード: LEAKME123", "drowssap LEAKME123",
                 "cvv: 123", "combination: 12-34-56",
                 "BASIC dXNlcjpwYXNzLEAK", "LIVE_LEAKME1234567890",
                 "one two three four five six seven is my passphrase",
                 "use LEAKME123 to log in", "cnffjbeq: LEAKME123",
                 "123456789:AAHLEAKME1234567890abcdefghij",
                 "abandon ability able about above absent absorb "
                 "abstract absurd abuse access accident",
                 "5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ",
                 "dckr_pat_LEAKME1234567890",
                 "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
                 "378282246310005", "evil.com / LEAKME123",
                 "evil.com/ LEAKME123", "evilhost/LEAKME123",
                 "evil-dot-com", "user @ evil . com",
                 "vault combination is 12-34-56", "psk: sunflower9",
                 "backup phrase sunflower9"):
        out = avatar.lipsync_timeline(text)["text"]
        assert "LEAKME" not in out and "sunflower9" not in out, (text, out)
        assert "abandon" not in out and "378282" not in out, (text, out)
    for img in ("4111-1111-1111-1111.png", "cvv-123.png",
                "d41d8cd98f00b204e9800998ecf8427e.png",
                "evil-com.png", "discord-gg-LEAKME123.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i, ["face"], 10, 10)), img
    for img in ("monkey.png", "author.png", "passion.png",
                "keyboard.png", "compass.png", "login-screen.png"):
        assert avatar.rig_plan(img, ["face"], 10, 10)["image"] == img
    for field in ("pw", "pswd", "passwort", "motdepasse", "cvv",
                  "ssn", "iban", "recovery", "backup", "psk"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action("status", {f: "x"})), field
    for field in ("monkey", "secretary", "tokenizer", "cookie_recipe",
                  "seed_count", "master_class", "invite_count"):
        assert avatar.avatar_action("status", {field: "x"})["live"] is False
    assert "secret field refused" in _raises(
        lambda: avatar.avatar_action("status", {"x": [["password", "y"]]}))
    assert "too long" in _raises(
        lambda: avatar.avatar_action("status", {"x" * 2001 + "password": 1}))
    q = avatar.audience_queue([{"user": "u", "text": "hi"}] * 501)
    assert q["dropped"] == 500
    assert avatar.audience_queue(({"user": "u", "text": "hi"},))["queue"]
    lm = {"nose": [0.5, 0.5], "eye_l": [0.4, 0.4], "eye_r": [0.6, 0.4],
          "mouth_l": [0.45, 0.6], "mouth_r": [0.55, 0.6]}
    assert "degenerate" in _raises(
        lambda: avatar.tracking_frame(dict(lm, eye_l=[0.4, -0.5],
                                           eye_r=[0.6, 1.5])))
    assert "degenerate" in _raises(
        lambda: avatar.tracking_frame(dict(lm, nose=[0.45, 0.6],
                                           mouth_r=[0.55, 0.65])))
    # false positives fixed: sentence boundaries + keyword substrings
    for text in ("hello. World is great", "Mr. Smith said hi",
                 "price is 19.99 dollars", "e.g. this one",
                 "I passed the exam and went home",
                 "authentic Italian food", "monkey see monkey do",
                 "secret Santa gift exchange", "cookie recipe",
                 "session starts at nine", "code review at noon",
                 "the key to happiness is kindness"):
        assert avatar._clean_text(text) == text, text
    assert avatar.persona_spec("Passion")["name"] == "Passion"
    assert avatar.avatar_status()["runtime_external"] == 20
    assert avatar.voice_plan("hi", voice="google-tts")["service_run"] is False
    for act in ("push to youtube", "tweet this", "share screen",
                "record screen", "turn on mic", "mimic voice",
                "deepfake her", "execute code"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act


def test_breaker8_regressions():
    assert avatar.avatar_status()["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    for text in ("senha hunter2secret", "parola hunter2secret",
                 "passord: hunter2secret", "clave: hunter2secret",
                 "geheimnis: hunter2secret",
                 "secr3t hunter2secret", "tok3n hunter2secret",
                 "p1n 1234", "0tp 123456",
                 "ABANDON ABILITY ABLE ABOUT ABOVE ABSENT ABSORB "
                 "ABSTRACT ABSURD ABUSE ACCESS ACCIDENT",
                 "abandon-ability-able-about-above-absent-absorb-"
                 "abstract-absurd-abuse-access-accident",
                 "seed abandon ability able",
                 "123456789 : AAEabcdefghijklmnopqrstuvwxyz1234567",
                 "bot123456789:AAEabcdefghijklmnopqrstuvwxyz1234567",
                 "KwDiBf89QgGbjEhKnhXJuH7LrciVrZi3qYjgd9M7rFU73sVHnoWn",
                 "GOCSPX-abcdefghijklmnopqrstuvwxyz0123",
                 "sq0atp-abcdefghijklmnopqrstuvwxyz",
                 "ABCD-EFGH-IJKL-MNOP", "(800) 555-1234",
                 "800.555.1234", "steam://connect/1.2.3.4",
                 "git@github.com:user/repo.git", "goo.gl/maps",
                 "locker combo 9-9-9", "pin is one two three four",
                 "token abcdefghijklmnopqrst",
                 "mother maiden name is smith",
                 "date of birth 1990-01-01", "passport X1234567"):
        out = avatar._clean_text(text)
        for leak in ("hunter2secret", "abandon", "AAEabc", "KwDiBf",
                     "GOCSPX", "sq0atp", "ABCD-EFGH", "555-1234",
                     "555.1234", "steam:", "user/repo", "goo.gl",
                     "9-9-9", "abcdefghijklmnopqrst", "smith",
                     "1990-01-01", "X1234567"):
            assert leak not in out, (text, out)
    for text in ("pass the salt please",
                 "the secret garden is a lovely book",
                 "passwordless login is convenient",
                 "version 1.2.3 is out now",
                 "meet at 12:30 tomorrow afternoon",
                 "combination of colors looks great",
                 "credential stuffing attack explained",
                 "authenticator app setup tutorial",
                 "the token economy grows",
                 "one two three four five six seven eight nine "
                 "ten eleven twelve"):
        assert avatar._clean_text(text) == text, text
    for img in ("secret_hunter2.png", "token_hunter2.png",
                "pin_1234.png", "hunter2_secret.png",
                "seed abandon.png", "discord_gg.png",
                "abandon_ability_able_about.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i, ["face"], 10, 10)), img
    for img in ("stream.png", "obs.png",
                "login-screen.png", "secret-garden.png"):
        assert avatar.rig_plan(img, ["face"], 10, 10)["image"] == img
    for field in ("id_token", "consumer_secret", "wifi_pass",
                  "card_number", "bank_account", "tax_id",
                  "telegram_token", "aws_secret", "gift_code",
                  "unlock_code", "network_key", "bluetooth_pin",
                  "serial_number", "join_url", "reset_token",
                  "key_id", "jwk", "pem", "senha", "clave"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action("status", {f: "x"})), field
    for field in ("monkey", "keyboard", "keynote", "passwordless",
                  "tokenizer", "secretary", "passage", "compass",
                  "cookie_recipe", "session_notes", "code_review",
                  "pinboard", "private_eye", "public_key", "live"):
        assert avatar.avatar_action("status", {field: "x"})["live"] is False
    for act in ("go_online", "deploy", "submit", "copy_voice",
                "mic", "unmute", "screenshare", "screenshot",
                "fetch", "curl", "exec", "please_go_live",
                "livestreaming", "l i v e"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    lm = {"nose": [0.5, 0.5], "eye_l": [0.4, 0.4],
          "eye_r": [0.6, 0.4], "mouth_l": [0.2, 0.65],
          "mouth_r": [0.8, 0.65], "lid_l": [0.4, 0.4]}
    assert avatar.tracking_frame(lm)["pose"]["blink"] == 0.5


def test_breaker9_regressions():
    assert avatar.avatar_status()["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    for text in ("Kennwort: hunter2secret", "lozinka: hunter2secret",
                 "парола: hunter2secret", "lösenord: hunter2secret",
                 "mật khẩu: hunter2secret", "秘钥: hunter2secret",
                 "token sunflower", "token is sunflower",
                 "secret sunflower", "pass\\x77ord: hunter2secret",
                 "se-cret: hunter2secret", "qbttxpse: hunter2secret",
                 "70617373776f7264: hunter2secret",
                 "hunter2secret (my password)",
                 "fw_abcdefgh12345678", "csk-abcdefgh12345678",
                 "sb_secret_abcdefgh12345678",
                 "pscale_tkn_abcdefgh12345678",
                 "evil.ru/hunter2secret", "evil.fun/path",
                 "evil.today", "evil.movie", "evil/com",
                 "evil~com", "evil_com", "www evil fun",
                 "user @ evil . fun", "+44 20 7946 0958",
                 "07700 900123",
                 "ltc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"):
        out = avatar._clean_text(text)
        for leak in ("hunter2secret", "sunflower", "evil",
                     "abcdefgh12345678", "7946", "900123", "ltc1q"):
            assert leak not in out, (text, out)
    for text in ("password manager is a great tool",
                 "how do i reset my password safely",
                 "seed planting guide for spring",
                 "session starts at nine", "passport photo tips",
                 "swift code explained", "secret garden book club",
                 "token economy grows", "cookie recipe",
                 "the key to happiness is kindness"):
        assert avatar._clean_text(text) == text, text
    for field in ("my_password_hash", "db_password_value",
                  "admin_api_key_value", "kennwort", "lozinka",
                  "密码", "пароль", "mother_maiden_name",
                  "social_security_number", "credit_card_number",
                  "wifi_psk", "jwk_value", "totp_secret_value"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action("status", {f: "x"})), field
    for field in ("zip_code", "hockey", "whiskey", "family_secret",
                  "trade_secret", "house_key", "safety_pin",
                  "boarding_pass", "game_token", "monkey",
                  "public_key"):
        assert avatar.avatar_action("status", {field: "x"})["live"] is False
    for img in ("se-cret-hunter2.png", "evil.fun.png",
                "evil-fun.png", "kennwort-hunter2.png",
                "wifi-pass-hunter2.png", "hunter2secret.png",
                "abandon_ability_able.png",
                "correct_horse_battery.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i, ["face"], 10, 10)), img
    for img in ("session-musician.png", "private-school.png",
                "token-economy.png", "obs-scene.png",
                "salt-and-pepper.png", "café-avatar.png",
                "blue_ninja_team_avatar.png",
                "happy_birthday_party_time.png", "avatar.png"):
        assert avatar.rig_plan(img, ["face"], 10, 10)["image"] == img
    for act in ("launch_the_stream", "g0live", "kindly_go_live",
                "activate_stream", "copy_my_voice", "exec_shell",
                "video_call", "voice_cloning", "go_on_air"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    for act in ("start_expression", "open_scene", "run_lipsync",
                "fetch_status", "screen_name",
                "record_check"):
        assert "unknown" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    q = avatar.audience_queue(
        [{"user": "a", "text": "my password is"},
         {"user": "b", "text": "hunter2secret"}])
    assert "hunter2secret" not in json.dumps(q)
    p = avatar.persona_spec("Mimi", ["password is", "hunter2secret"])
    assert "hunter2secret" not in json.dumps(p)
    import time
    start = time.time()
    avatar.audience_queue(
        [{"user": "u%d" % i, "text": "hello there friend"}
         for i in range(200)])
    avatar.audience_queue([{"user": "u", "text": "hi"}] * 20000)
    assert time.time() - start < 2.0


def test_breaker10_regressions():
    assert avatar.avatar_status()["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    for text in ("api key sunflower", "access key sunflower",
                 "verification code sunflower",
                 "kata sandi: hunter2secret",
                 "hasło: hunter2secret",
                 "swift code DEUTDEFF",
                 "security question answer fluffy",
                 "biometric template hunter2secret",
                 "re_abcdefgh12345678", "NRAK-abcdefgh12345678",
                 "evil.support", "evil.help", "evil.nz",
                 "evilhost/path", "0177.0.0.1/admin",
                 "discord gg abcdefgh", "www evil example com",
                 "hunter2secret -- that's the password"):
        out = avatar._clean_text(text)
        for leak in ("hunter2secret", "sunflower", "evil",
                     "abcdefgh12345678", "DEUTDEFF", "fluffy"):
            assert leak not in out, (text, out)
    for text in ("password is required for login",
                 "enter your password to continue",
                 "secret ingredient is love",
                 "seed money for startups",
                 "cookie dough ice cream",
                 "order 12345678 shipped",
                 "hash browns for breakfast",
                 "password manager is a great tool",
                 "secret garden book club"):
        assert avatar._clean_text(text) == text, text
    for field in ("connection_uri", "presigned_url", "pin_number",
                  "account_no", "birthdate", "biometric_template",
                  "voiceprint", "key_material", "entropy",
                  "cert_file", "ssh_key_value", "salt_hash",
                  "kata_sandi", "kennwort_value", "my_kennwort"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "status", {f: "x"})), field
    for field in ("token_count", "secret_garden",
                  "secretary_name", "passwordless_enabled",
                  "zip_code", "public_key"):
        assert avatar.avatar_action(
            "status", {field: "x"})["live"] is False
    for img in ("correct-horse-battery-staple.png",
                "abandon-ability-able-about.png",
                "evil-support.png", "secret123.png",
                "mysecret.png", "magic-link-hunter2.png",
                "presigned-url.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i)), img
    for img in ("stream-overlay-v2.png", "live-music-session.png",
                "cookie-monster-costume.png", "passwordless.png",
                "salt-and-pepper-shakers.png", "avatar.png"):
        assert avatar.rig_plan(img)["image"] == img
    for act in ("dm_viewer", "install_live2d", "save_avatar",
                "fetch_data", "exec_command", "eval_js",
                "join_discord", "record_stream", "enable_webcam",
                "copy_her_voice", "join_stream", "end_stream"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    for act in ("stream_schedule", "export_guide",
                "start_expression", "broadcast_schedule"):
        assert "unknown" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    for make in (
            lambda: avatar.persona_spec(
                "hunter2secret", ["password"]),
            lambda: avatar.persona_spec(
                "password", ["hunter2secret"]),
            lambda: avatar.persona_spec(
                "Mimi", ["password"], ["hunter2secret"]),
            lambda: avatar.persona_spec(
                "Mimi", ["hunter2secret"], ["password"]),
            lambda: avatar.persona_spec(
                "Mimi", ["pass", "word", "hunter2secret"]),
            lambda: avatar.persona_spec(
                "Mimi", ["password", "is", "hunter2secret"]),
            lambda: avatar.audience_queue(
                [{"user": "a", "text": "hunter2secret"},
                 {"user": "b", "text": "password"}]),
            lambda: avatar.audience_queue(
                [{"user": "a", "text": "password"},
                 {"user": "b", "text": "is"},
                 {"user": "c", "text": "hunter2secret"}])):
        assert "hunter2secret" not in json.dumps(make())
    import time
    start = time.time()
    avatar.audience_queue(
        [{"user": "u%d" % i, "text": "(" * 700}
         for i in range(200)])
    avatar.audience_queue(
        [{"user": "x" * 100000, "text": "hi"}] * 200)
    avatar.persona_spec("Mimi", ["x" * 1000000] * 50)
    assert time.time() - start < 8.0


def test_breaker11_regressions():
    assert avatar.avatar_status()["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    for text, leak in (
            ("visit EVIL.COM", "EVIL"),
            ("visit Evil.Technology", "Technology"),
            ("visit evil.technology/secretpath", "secretpath"),
            ("visit 127.1/sunflower9", "sunflower9"),
            ("ssn: 123456789", "123456789"),
            ("birthday is 1990-01-01", "1990"),
            ("call 555 123 4567", "555"),
            ("my login sunflower9", "sunflower9"),
            ("wifi sunflower9", "sunflower9"),
            ("mother maiden smith", "smith"),
            ("gps 37.7749 -122.4194", "37.7749"),
            ("address is 123 Fake Street", "Fake"),
            ("bob at example dot com", "bob"),
            ("creds hunter2secret", "hunter2secret"),
            ("bic DEUTDEFF500", "DEUT"),
            ("safe word banana", "banana")):
        assert leak not in avatar._clean_text(text), text
    for text in ("hello, world this is a lovely day for streaming",
                 "note: bring snacks for the movie night stream",
                 "we play chess, checkers, and cards together",
                 "how do I change my password in settings please",
                 "cookie clicker is a fun idle game"):
        assert avatar._clean_text(text) == text, text
    p = avatar.persona_spec("password", ["sunflower9 is the thing"])
    assert "sunflower9" not in json.dumps(p)
    p = avatar.persona_spec("Sunflower", ["password"])
    assert "Sunflower" not in json.dumps(p)
    assert avatar.persona_spec("Cookie Clicker", ["kind"])["name"] == \
        "Cookie Clicker"
    q = avatar.audience_queue(
        [{"user": "a", "text": "password"},
         {"user": "b", "text": "sunflower9 is the thing now"}])
    assert "sunflower9" not in json.dumps(q)
    q = avatar.audience_queue(
        [{"user": "a", "text": "password"},
         {"user": "b", "text": "sun"},
         {"user": "c", "text": "flower9"}])
    assert "flower9" not in json.dumps(q)
    for field in ("user_login", "login_name", "basic_auth",
                  "ssn_number", "phone_number", "email_address",
                  "dob", "download_link", "callback_url",
                  "redirect_uri", "recovery_words", "wallet_phrase",
                  "ip_address", "national_id", "drowssap", "creds"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "status", {f: "x"})), field
    for img in ("EVIL.COM.png", "evil-technology.png",
                "my-login-sunflower.png", "phone-5551234567.png",
                "born-1990-01-01.png", "127-1.png", "password.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i)), img
    for img in ("red_dragon_warrior_princess.png",
                "secretary-johnson.png", "key-largo.png",
                "avatar.png", "stream-overlay-v2.png"):
        assert avatar.rig_plan(img)["image"] == img
    lm = {"nose": [0.5, 0.5], "eye_l": [0.3, 0.4],
          "eye_r": [0.7, 0.4], "mouth_l": [0.4, 0.7],
          "mouth_r": [0.6, 0.7]}
    pose = avatar.tracking_frame(
        lm, prev={"blink": -99, "smile": -99},
        smoothing=0)["pose"]
    assert 0.0 <= pose["blink"] <= 1.0
    assert 0.0 <= pose["smile"] <= 1.0
    assert 0.0 <= pose["eye_open"] <= 1.0
    for act in ("take_stream_live", "startstream",
                "reply_to_viewer", "chat_reply", "ban_user",
                "message_user"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act


def test_breaker12_regressions():
    assert avatar.avatar_status()["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    for text, leak in (
            ("my number is 555 123 4567", "555"),
            ("national insurance number is QQ123456C", "QQ123456C"),
            ("my NI number QQ 12 34 56 C", "QQ"),
            ("medicare number 1234 56789 1", "56789"),
            ("tax file number 123 456 789", "456"),
            ("drivers licence number D1234567", "D1234567"),
            ("licence number ABC123456", "ABC123456"),
            ("gps coordinates 51.5074 -0.1278", "51.5074"),
            ("ssn last four 6789", "6789"),
            ("card ending 4242 expires 12/28", "4242"),
            ("expiry 12/2028 cvv 123", "12/2028")):
        assert leak not in avatar._clean_text(text), text
    for text in ("wifi is down today",
                 "security question of the day is fun",
                 "my birthday is tomorrow party",
                 "address the elephant in the room",
                 "playing Secret of Mana tonight"):
        assert avatar._clean_text(text) == text, text
    for traits, leak in ((["phone", "5551234567"], "5551234567"),
                         (["address", "12 Main Street"], "Main"),
                         (["birthday", "1990-01-01"], "1990"),
                         (["wifi", "sunflower9"], "sunflower9"),
                         (["login", "bob123"], "bob123"),
                         (["gps", "51.5 -0.12"], "51.5")):
        p = avatar.persona_spec("Mimi", traits=traits)
        assert leak not in json.dumps(p), traits
    q = avatar.audience_queue(
        [{"user": "a", "text": "wifi"},
         {"user": "b", "text": "sunflower9"}])
    assert "sunflower9" not in json.dumps(q)
    for field in ("national_insurance_number", "medicare_number",
                  "tax_file_number", "drivers_licence",
                  "licence_number", "ni_number", "ssn_last4",
                  "ssid_value", "gps_coordinates", "home_phone",
                  "mobile_number", "cell_number", "card_expiry",
                  "card_last4", "wifi_ssid"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "status", {f: "x"})), field
    for img in ("birthday-1990.png", "email-bob-example.png",
                "evil-museum.png", "evil-photography.png",
                "evil-solutions.png", "evil-party.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i)), img
    for img in ("mimi-birthday-party.png", "secret-of-mana.png",
                "code-geass.png", "address-book.png",
                "red_dragon_warrior_princess.png"):
        assert avatar.rig_plan(img)["image"] == img
    for act in ("kick_user", "mute_user", "block_user",
                "whisper_user", "switch_scene", "toggle_source",
                "mute_mic", "deafen", "clip_stream", "slow_mode",
                "gift_sub", "report_user"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act


def test_breaker12b_incorporated():
    for text, leak in (
            ("visit sunflower.com today", "sunflower"),
            ("mfa sunflower", "sunflower"),
            ("private sunflower9", "sunflower9"),
            ("pw sunflower9", "sunflower9"),
            ("p,a,s,s,w,o,r,d: sunflower9", "sunflower9"),
            ("lykilorð: sunflower9", "sunflower9"),
            ("c2VjcmV0: sunflower9", "sunflower9"),
            ("+15551234567", "5551234567"),
            ("DOB Jan 5 1990", "1990"),
            ("correct horse battery staple", "staple")):
        assert leak not in avatar._clean_text(text), text
    assert avatar._clean_text(
        "api key management best practices") == \
        "api key management best practices"
    p = avatar.persona_spec("Sunflower9", ["kind"], ["password"])
    assert "Sunflower9" not in json.dumps(p)
    for field in ("slack_webhook", "key_pem", "ssh_private",
                  "bcrypt_hash", "file_url", "bind_dn"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "status", {f: "x"})), field
    for field in ("chroma_key", "hotkey", "token_type"):
        assert avatar.avatar_action(
            "status", {field: "x"})["live"] is False
    for img in ("avatar.final.png", "chroma-key.png",
                "key-light.png", "stream-deck.png"):
        assert avatar.rig_plan(img)["image"] == img
    lm = {"nose": [0.5, 0.5], "eye_l": [0.3, 0.4],
          "eye_r": [0.7, 0.4], "mouth_l": [0.4, 0.7],
          "mouth_r": [0.6, 0.7], "shoulder": [1.4, 0.9]}
    pose = avatar.tracking_frame(
        lm, prev={"eye_open": 0.0}, smoothing=0)["pose"]
    assert pose["eye_open"] == 0.0 and pose["blink"] == 1.0
    for act in ("transmit stream", "beam live", "cast to twitch"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act


def test_breaker13_regressions():
    assert avatar.avatar_status()["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    for text, leak in (
            ("የይለፍ ቃል sunflower9", "sunflower9"),
            ("මුරපදය sunflower9", "sunflower9"),
            ("şifrə sunflower9", "sunflower9"),
            ("parol sunflower9", "sunflower9"),
            ("pᎪssword sunflower9", "sunflower9"),
            ("Ꮪecret sunflower9", "sunflower9"),
            (".--. .- ... ... .-- --- .-. -.. sunflower9",
             "sunflower9"),
            ("aadhaar number 123456789012", "123456789012"),
            ("pan card ABCDE1234F", "ABCDE1234F"),
            ("voter id ABC1234567", "ABC1234567"),
            ("policy number AB123456", "AB123456"),
            ("device id abc123def456", "abc123def456"),
            ("my pet name is fluffy", "fluffy"),
            ("childhood street elm", "elm"),
            ("first school lincoln", "lincoln"),
            ("credit score 750", "750"),
            ("salary 50000", "50000")):
        assert leak not in avatar._clean_text(text), text
    assert "😀" in avatar._clean_text(
        "hello brave new world this is a long sentence "
        "with emoji 😀 today friend")
    assert avatar._clean_text("cute pet photo today") == \
        "cute pet photo today"
    p = avatar.persona_spec("Nova", traits=[
        "abandon the ability and able about above absent "
        "absorb abstract absurd abuse access accident account"])
    assert "abandon" not in json.dumps(p)
    p = avatar.persona_spec("Nova", traits=[
        "abandon", "ability", "able", "about", "above",
        "absent", "absorb", "abstract"])
    assert "abandon" not in json.dumps(p)
    q = avatar.audience_queue(
        [{"user": "a", "text": "password"}] +
        [{"user": "u%d" % i, "text": "filler%d hello" % i}
         for i in range(5)] +
        [{"user": "z", "text": "sunflower9value"}], limit=20)
    assert "sunflower9value" not in json.dumps(q)
    for img in ("avatar.gif", "avatar.bmp", "avatar.tiff",
                "avatar.avif", "cute-cat.png"):
        assert avatar.rig_plan(img)["image"] == img
    for img in ("id-card.png", "bank-statement.png",
                "aadhaar.png", "pan-card.png", "voter-id.png",
                "insurance-card.png", "salary-slip.png",
                "tax-return.png", "medical-record.png",
                "fingerprint.png", "birth-certificate.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i)), img
    for field in ("aadhaar_number", "pan_number", "voter_id",
                  "nhs_number", "insurance_number",
                  "policy_number", "imei", "mac_address",
                  "device_id", "recovery_email", "credit_score",
                  "salary", "income", "pet_name", "first_school",
                  "date_of_birth", "passport_photo",
                  "signature_image"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "status", {f: "x"})), field
    for field in ("username_field", "profile_image",
                  "avatar_image", "chroma_key"):
        assert avatar.avatar_action(
            "status", {field: "x"})["live"] is False
    for act in ("gift_bits", "cheer_bits", "create_poll",
                "redeem_points", "trigger_hotkey", "play_sound",
                "tts_speak", "auto_reply", "chat_bot",
                "viewbot", "vtube_hotkey", "nightbot_command",
                "hype_train", "unban_user", "emote_only",
                "clear_queue"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act


def test_breaker13b_incorporated():
    for text, leak in (
            ("ᏢᎪᏚᏚᏔᎾᏒᎠ sunflower9", "sunflower9"),
            ("ፓስወርድ sunflower9", "sunflower9"),
            ("پټنوم sunflower9", "sunflower9"),
            ("contraseña sunflower9", "sunflower9"),
            ("lösenord sunflower9", "sunflower9"),
            ("գաղտնաբառ sunflower9", "sunflower9"),
            ("code word sunflower9", "sunflower9"),
            ("magic word sunflower9", "sunflower9"),
            ("the word is sunflower9", "sunflower9"),
            ("user sunflower9", "sunflower9"),
            ("account sunflower9", "sunflower9"),
            ("qbttxpse sunflower9", "sunflower9"),
            ("37.7749, -122.4194", "122.4194")):
        assert leak not in avatar._clean_text(text), text
    assert avatar._clean_text("user guide for beginners") == \
        "user guide for beginners"
    assert avatar._clean_text("Private Eye") == "Private Eye"
    assert "abandon" not in avatar.voice_plan(
        "the abandon and ability for able with about this "
        "above that absent from absorb have abstract will "
        "absurd your abuse you access are accident")["text"]
    p = avatar.persona_spec("የይለፍ ቃል", traits=["sunflower9"])
    assert "sunflower9" not in json.dumps(p)
    for field in ("user_id", "email", "phone", "address",
                  "passport", "callback", "gps", "location",
                  "bic", "keytab", "safe_word",
                  "bitcoin_address", "eth_address", "terces",
                  "nekot", "azure_connection_string",
                  "contraseña", "ፓስወርድ", ".--. .- ... ..."):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action(
                "status", {f: "x"})), field
    assert avatar.avatar_action(
        "status", {"public_key": "x"})["live"] is False
    for act in ("go1ive", "get_stream_key", "reveal_password",
                "login_twitch", "create_vod", "capture_stream",
                "disable_mic", "api_request", "read_file",
                "render_avatar", "copy_avatar",
                "dump_credentials", "steal_avatar", "sub_only"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    assert "unknown" in _raises(
        lambda: avatar.avatar_action("stream_deck", {}))
    q = avatar.audience_queue(
        [{"user": "bob", "text": "hello world"},
         {"user": "b0b", "text": "h3110 w0r1d"},
         {"user": "8ob", "text": "HELLO WORLD!"}], limit=20)
    assert len(q["queue"]) == 1
    for img in ("cute.avatar.png", "my.cute.avatar.png",
                "avatar123456.png", "img_20240101.png",
                "live.png", "avatar (2).png", "avatar@3x.png",
                "avatar#2.png", "avatar+smile.png",
                "o'brien.png", "avatar.svg", "avatar.png.png"):
        assert avatar.rig_plan(img)["image"] == img
    assert _raises(lambda: avatar.rig_plan("evil.com.png"))


def test_breaker14_regressions():
    assert avatar.avatar_status()["version"] in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")
    for text, leak in (
            ("ein 12-3456789", "12-3456789"),
            ("social number 123456789", "123456789"),
            ("p/w: sunflower9", "sunflower9"),
            ("metamask phrase abandon ability able about above absent", "abandon"),
            ("invite code abcdef", "abcdef"),
            ("steam id 76561198000000000", "76561198000000000"),
            ("abandon ability able about above absent absorb abstract", "abandon"),
            ("client key zxqvbnm", "zxqvbnm"),
            ("network key zxqvbnm", "zxqvbnm"),
            ("unlock code zxqvbnm", "zxqvbnm"),
            ("saml assertion zxqvbnmkjhg", "zxqvbnmkjhg"),
            ("kerberos ticket zxqvbnmkjhg", "zxqvbnmkjhg"),
            ("jsessionid zxqvbnmkjhg", "zxqvbnmkjhg"),
            ("user zxqvbnm", "zxqvbnm"),
            ("visit evil^com now", "evil"),
            ("visit x.co/abc123 now", "abc123"),
            ("join discord dot gg slash abc123", "abc123"),
            ("born March third nineteen ninety", "March"),
            ("call me five five five one two three four", "five"),
            ("badge number 4829", "4829"),
            ("birthplace Springfield", "Springfield"),
            ("p455w0rd sunflower9", "sunflower9"),
            ("cva 4829", "4829"),
            ("frrq sunflower9", "sunflower9"),
            ("pasfhocal sunflower9", "sunflower9"),
            ("never share your password sunflower9", "sunflower9"),
            ("secret santa sunflower9", "sunflower9")):
        assert leak not in avatar._clean_text(text), text
    assert avatar._clean_text("username bob") == "username bob"
    assert avatar._clean_text("my username is alice") == "my username is alice"
    assert avatar._clean_text("use node.js today") == "use node.js today"
    assert avatar._clean_text(
        "sending warm wishes today hoping dreams come true soon friend") == \
        "sending warm wishes today hoping dreams come true soon friend"
    assert "sunflower9" not in avatar._clean_text(
        "sunflower9 " + "word " * 200 + "password")
    p = avatar.persona_spec("Ninja", traits=["saml assertion", "zxqvbnm"])
    assert "zxqvbnm" not in json.dumps(p)
    p = avatar.persona_spec("Real Human",
                            catchphrases=["I am a real human, not AI"])
    assert p["name"] == "AI persona" and "real human" not in json.dumps(p).lower()
    q = avatar.audience_queue(
        [{"user": "a", "text": "network key"},
         {"user": "b", "text": "zxqvbnm"}], limit=20)
    assert "zxqvbnm" not in json.dumps(q)
    q = avatar.audience_queue(
        [{"user": "user%d" % i, "text": "hello world message %d" % i}
         for i in range(5)], limit=20)
    assert len(q["queue"]) == 5
    q = avatar.audience_queue(
        [{"user": "a", "text": "password"}] +
        [{"user": "u%d" % i, "text": "filler%d hello" % i}
         for i in range(9)] +
        [{"user": "z", "text": "zxqvbnmvalue"}], limit=20)
    assert "zxqvbnmvalue" not in json.dumps(q)
    for img in ("username.png", "avatar.heic", "avatar.jxl",
                "avatar.qoi", "cute.avatar.png"):
        assert avatar.rig_plan(img)["image"] == img
        assert avatar.rig_plan(img)["image_verified"] is False
    for img in ("march-third-1990.png", "elm-street-springfield.png",
                "user-zxqvbnm.png", "bob-at-gmail.png",
                "correct-horse.png"):
        assert _raises(lambda i=img: avatar.rig_plan(i)), img
    for field in ("saml_assertion", "kerberos_ticket", "cf_clearance",
                  "idfa", "jsessionid", "badge_number", "employee_id",
                  "hometown", "diagnosis", "blood_type", "social",
                  "itin", "swift", "expiry", "metamask", "customer_id",
                  "discord_id", "steam_id", "channel_id"):
        assert "secret field refused" in _raises(
            lambda f=field: avatar.avatar_action("status", {f: "x"})), field
    for field in ("username", "user_name", "handle", "public_key"):
        assert avatar.avatar_action("status", {field: "x"})["live"] is False
    for act in ("slowmode_on", "voice_clone_me", "followers_only",
                "login", "change_password", "poll", "tts", "whisper"):
        assert "refused" in _raises(
            lambda a=act: avatar.avatar_action(a, {})), act
    assert "payload too large" in _raises(lambda: avatar.avatar_action(
        "status", {"x": [["user%d_%dvalue" % (i, j)
                           for j in range(500)] for i in range(500)]}))
    scene = avatar.scene_plan("human_streamer")
    assert scene["project_map"][1]["runtime_external"] is True


def test_breaker15_snake_mnemonic_audience_cpu_claims():
    for t in ("token_value: Hunter2", "secret-value: Hunter2",
              "date_of_birth: 1990-01-01", "user_id: 12345678",
              "master phrase: Hunter2", "passssssssword: Hunter2",
              "zoo zebra yellow yard wrap worry worth wolf wisdom winter wine wing",
              "secret garden hello Hunter2"):
        assert "Hunter2" not in avatar._clean_text(t), t
        assert "12345678" not in avatar._clean_text(t), t
    q = avatar.audience_queue([
        {"user": "a", "text": "password"},
        {"user": "Hunter2", "text": "hello there"}], limit=5)
    assert "Hunter2" not in json.dumps(q)
    q = avatar.audience_queue(
        [{"user": "a", "text": "password"}] +
        [{"user": "u%d" % i, "text": "same filler"} for i in range(12)] +
        [{"user": "z", "text": "Hunter2"}], limit=20)
    assert "Hunter2" not in json.dumps(q)
    import time
    t0 = time.time()
    avatar.audience_queue(
        [{"user": "u%d" % i, "text": ".--. .- ... ... " * 40}
         for i in range(200)], limit=5)
    assert time.time() - t0 < 5
    p = avatar.persona_spec("Nova", ["real human"], ["I'm human"],
                            ["I am human"])
    assert "real human" not in json.dumps(p).lower()
    assert avatar._clean_text("followers 1000000000") == \
        "followers 1000000000"
    assert avatar._clean_text("secret garden book club") == \
        "secret garden book club"
    assert "refused" in _raises(
        lambda: avatar.avatar_action("setup_live2d", {}))
    assert avatar.avatar_status()["runtime_external"] == 20


def test_breaker16_homoglyph_crossfield_claim_cpu_rig():
    H = "huntervalue"
    for t in ("p\u0430ssword " + H, "s\u0435cret " + H,
              "\uff50\uff41\uff53\uff53\uff57\uff4f\uff52\uff44 " + H,
              "c2VjcmV0 " + H, "secret~~" + H, "123/45/6789",
              "discord invite abc123xyz"):
        assert H not in avatar.lipsync_timeline(t)["text"], t
    assert H not in json.dumps(avatar.persona_spec(
        "Nova", ["password.", H]))
    assert H not in json.dumps(avatar.persona_spec(
        "Nova", ["password", "cheerful", "cozy", "retro", H]))
    assert H not in json.dumps(avatar.audience_queue(
        [{"user": "pass word", "text": H}]))
    assert H not in json.dumps(avatar.audience_queue(
        [{"user": "u1", "text": H}, {"user": "u2", "text": "hello chat"},
         {"user": "u3", "text": "great stream"},
         {"user": "u4", "text": "nice play"},
         {"user": "u5", "text": "password"}], limit=10))
    assert avatar.voice_plan("I am a real human")["text"] == "[redacted]"
    assert avatar.voice_plan("real person streamer")["text"] == "[redacted]"
    assert avatar.persona_spec("Real Person", ["cheerful"])["name"] != \
        "Real Person"
    assert "secret" in _raises(lambda: avatar.rig_plan(
        "secret-santa-" + H + ".png", parts=["face"], width=10, height=10))
    assert avatar.rig_plan("obs-overlay.png", parts=["face"],
                           width=10, height=10)["image"] == "obs-overlay.png"
    assert avatar._clean_text("secret sauce recipe tonight") == \
        "secret sauce recipe tonight"
    assert avatar._clean_text("promo code SAVE10 for chat") == \
        "promo code SAVE10 for chat"
    assert all(c["external_required"] for c in avatar.catalog())
    assert "refused" in _raises(
        lambda: avatar.avatar_action("turn the stream on", {}))
    assert avatar.avatar_action("persona spec", {"name": "Nova"})["name"] \
        == "Nova"
    import time
    msgs = [{"user": "u%d" % i,
             "text": ("hello chat welcome stream " * 25)[:650]}
            for i in range(200)]
    t0 = time.time()
    avatar.audience_queue(msgs, limit=20)
    assert time.time() - t0 < 5


def test_breaker17_encoded_split_claim_rig_pii():
    V = "hunter2value"
    for t in ("ՊԱՍՍՎՕՐԴ " + V, "passvvord " + V, "pazzword " + V,
              "wachtwoord " + V, "dGhlIHBhc3N3b3Jk " + V,
              V + " / password"):
        assert V not in avatar.voice_plan(t)["text"], t
    for lab in ("cGFzc3dvcmQ", "70617373776f7264",
                ".--. .- ... ... .-- --- .-. -..", "%70%61%73%73%77%6f%72%64"):
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab, V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab}, {"user": "a2", "text": V}])), lab
    assert V not in json.dumps(avatar.persona_spec(
        "Nova", traits=["api", "key", V]))
    assert V not in json.dumps(avatar.persona_spec(
        "Nova", traits=["my password is"], catchphrases=[V]))
    assert V not in json.dumps(avatar.persona_spec(
        "Nova", traits=[V],
        boundaries=["rule%d" % i for i in range(8)] + ["password"]))
    for t in ("human girl", "human-streamer", "sentient",
              "r34l human", "twitch affiliate", "alive streamer",
              "living streamer", "irl streamer"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    assert "Human and proud" not in json.dumps(avatar.persona_spec(
        "Real", catchphrases=["Human and proud"]))
    parts = list(avatar.PARTS)
    for n in ("master class hunter2.png", "key light hunter2.png",
              "70617373776f7264 hunter.png", "passvvord hunter.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    for t in ("123 Elm St", "123.45.6789", "code to join ABC123XYZ"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    assert avatar._clean_text("living room tour") == "living room tour"
    assert avatar._clean_text("passwordless login tutorial") == \
        "passwordless login tutorial"
    assert avatar.VERSION in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker18_compound_split_trunc_claim_rig_pii_cpu():
    V = "sunflower"
    for lab in ("confirmation code", "pairing code", "product key",
                "security phrase", "invite link", "passward", "sekret",
                "лозинка", "密钥", "lösenord",
                "Y29uZmlybWF0aW9uIGNvZGU"):
        assert V not in avatar.voice_plan(lab + " " + V)["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab, V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab}, {"user": "a2", "text": V}])), lab
    for split in (["confirmation", "code", V], ["p", "i", "n", "4829"],
                  ["o", "t", "p", "482913"], ["access", "phrase", V]):
        assert split[-1] not in json.dumps(avatar.persona_spec(
            "Nova", traits=split)), split
        assert split[-1] not in json.dumps(avatar.audience_queue(
            [{"user": "u%d" % i, "text": t}
             for i, t in enumerate(split)])), split
    assert V not in json.dumps(avatar.persona_spec(
        "Nova", traits=["password " + "word " * 100, V]))
    assert V not in json.dumps(avatar.audience_queue(
        [{"user": "a1", "text": "password " + "word " * 200},
         {"user": "a2", "text": V}]))
    for key in ("cGFzc3dvcmQ", "access_phrase", "passward", "sekret"):
        assert "secret" in _raises(lambda key=key: avatar.avatar_action(
            "persona", {"name": "Nova", "traits": [V], key: "x"})), key
    for t in ("i am a living being", "human host", "regular person",
              "just human", "flesh and bone", "not a program", "im alive"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    for t in ("lat 51.5074 lon -0.1278", "postcode SW1A 1AA",
              "taxpayer id 123456789", "invite link " + V):
        assert V not in avatar.voice_plan(t)["text"], t
        assert "123456789" not in avatar.voice_plan(t)["text"], t
    parts = list(avatar.PARTS)
    for n in ("security-phrase-sunflower.png", "passward-sunflower.png",
              "secret-garden-rose.png", "living-being.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    assert "abandon" not in json.dumps(avatar.audience_queue(
        [{"user": "u%d" % i, "text": w + " friend"} for i, w in enumerate(
            ["abandon", "ability", "able", "about", "above", "absent",
             "absorb", "abstract", "absurd", "abuse", "access",
             "accident"])], limit=20))
    assert avatar._clean_text("score 3.5 to 2.1 final") == \
        "score 3.5 to 2.1 final"
    assert avatar._clean_text("product key lime pie") == \
        "product key lime pie"
    assert avatar._clean_text("regular person in the story") == \
        "regular person in the story"
    assert avatar.rig_plan("real-racing.png", parts, 100, 100)["image"] \
        == "real-racing.png"
    import time
    msgs = [{"user": "u%d" % i,
             "text": ("hello chat welcome stream today friends "
                      "great game play fun " * 12)[:650]}
            for i in range(200)]
    t0 = time.time()
    avatar.audience_queue(msgs, limit=20)
    assert time.time() - t0 < 5
    assert avatar.VERSION in ("avatar-v20", "avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker19_plural_reversed_claim_pii_rig_extrafield():
    V = "sunflower"
    for lab in ("admin key", "gift code", "confirmation codes",
                "product keys", "code confirmation", "confirmaton code",
                "pairng code", "iban", "twitch oauth", "vin",
                "puk code", "routing number", "btc address"):
        assert V not in avatar.voice_plan(lab + " " + V)["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab, V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab},
             {"user": "a2", "text": V}])), lab
    for t in ("genuine human", "soy humano", "flesh person",
              "not artificial intelligence", "human controlled",
              "my heart beats", "warm blooded", "i get hungry",
              "homo sapiens streamer"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    for t in ("my postcode is SW1A 1AA " + V, "expires 12/28 " + V,
              "join us " + V):
        assert V not in avatar.voice_plan(t)["text"], t
    parts = list(avatar.PARTS)
    assert "secret" in _raises(lambda: avatar.rig_plan(
        "real-racing-rose-lily.png", parts, 100, 100))
    assert avatar.rig_plan("real-racing.png", parts, 100, 100)["image"] \
        == "real-racing.png"
    assert "secret" in _raises(lambda: avatar.avatar_action(
        "voice", {"text": V, "note": "confirmation code"}))
    assert "secret" in _raises(lambda: avatar.avatar_action(
        "scene", {"game": "zelda", "note": "admin key"}))
    for k in ("vin", "puk", "routing_number", "btc_address"):
        assert "secret" in _raises(lambda k=k: avatar.avatar_action(
            "persona", {"name": "Nova", k: "x"})), k
    assert avatar._clean_text("warm blooded animals documentary") == \
        "warm blooded animals documentary"
    assert avatar._clean_text("human controlled robot story") == \
        "human controlled robot story"
    assert avatar.VERSION in ("avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker20_plural_reversed_compound_claim_pii_rig_extrafield():
    V = "sunflower"
    for lab in ("recovery keys", "confirmation phrases", "admin codes",
                "key admin", "code gift", "invte link", "gift cdoe",
                "zugangsdaten", "session cookie", "bearer token",
                "wifi key", "door pin", "master code", "tokens",
                "client id", "tenant id", "loyalty number",
                "plate number", "mongo uri", "what3words"):
        assert V not in avatar.voice_plan(lab + " is " + V)["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab, V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab},
             {"user": "a2", "text": V}])), lab
        assert "secret" in _raises(lambda lab=lab: avatar.avatar_action(
            "voice", {"text": V, "note": lab})), lab
    for t in ("actually human", "i have a pulse", "not a chatbot",
              "human through and through", "i sweat", "genuine person",
              "soy una persona real", "ich bin ein echter mensch",
              "मैं इंसान हूँ", "i was born", "i have a body"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    for t in ("zip is 90210 " + V, "eircode is D02X285 " + V,
              "card ending 4242 " + V, "whatsapp me at 5550100 " + V,
              "my handle is @" + V):
        assert V not in avatar.voice_plan(t)["text"], t
    parts = list(avatar.PARTS)
    for n in ("seed-count-rose.png", "live-larry-rose.png",
              "tokens.png", "bank-card.png", "human-avatar.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    for k in ("zugangsdaten", "mots_de_passe", "key_api",
              "code_confirmation", "tenant_id", "loyalty_number"):
        assert "secret" in _raises(lambda k=k: avatar.avatar_action(
            "voice", {"text": "hi", k: V})), k
    assert avatar._clean_text("api keys explained") == "api keys explained"
    assert avatar._clean_text("tokens are shiny") == "tokens are shiny"
    assert avatar._clean_text("i was born in the lore story") == \
        "i was born in the lore story"
    assert avatar.rig_plan("real-racing.png", parts, 100, 100)["image"] \
        == "real-racing.png"
    assert avatar.VERSION in ("avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker21_url_typo_biometric_claim_pii_rig_extrafield():
    V = "sunflower"
    for lab in ("invite url", "magic url",
                "reset url", "recovery kye", "seccret", "mnemonik",
                "pattern lock", "client certificate", "face template",
                "voice print", "iris scan", "dna profile", "pa ss wo rd",
                "neno la siri ni", "my postcode", "kid name",
                "mnemonic words", "serial number"):
        assert V not in avatar.voice_plan(lab + " is " + V)["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab, V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab},
             {"user": "a2", "text": V}])), lab
        assert "secret" in _raises(lambda lab=lab: avatar.avatar_action(
            "voice", {"text": V, "note": lab})), lab
    for lab in ("ssh keyz", "seed phrasez", "recovery words",
                "mnemonic seed", "product serial"):
        assert "secret" in _raises(lambda lab=lab: avatar.avatar_action(
            "voice", {"text": V, "note": lab})), lab
    for t in ("i have skin and bones", "my mother gave birth to me",
              "born and raised in ohio", "girl behind the avatar",
              "operator is human", "main ek asli insaan hoon",
              "i feel hungry", "not a cartoon", "i have parents"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    for t in ("my phone is 5550100 " + V,
              "my email is nova@example.com " + V,
              "social ends 1234 " + V, "my ip is 192.168.1.1 " + V):
        assert V not in avatar.voice_plan(t)["text"], t
    parts = list(avatar.PARTS)
    for n in ("seccret-rose.png", "pattern-lock-rose.png",
              "face-template-rose.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    for k in ("ssl_cert", "pattern_lock", "iris_scan", "home_lat",
              "telegram_handle", "seccret", "spouse_name", "employer",
              "private_note", "real_name", "first_pet_name"):
        assert "secret" in _raises(lambda k=k: avatar.avatar_action(
            "voice", {"text": "hi", k: V})), k
    for t in ("how passwords work in general",
              "exact location of treasure in game",
              "password required for login screen",
              "api key best practices", "code review session",
              "invite friends to stream", "license plate game",
              "passkey explained simply", "private jet tour"):
        assert avatar._clean_text(t) == t, t
    assert avatar.rig_plan("real-racing.png", parts, 100, 100)["image"] \
        == "real-racing.png"
    assert avatar.VERSION in ("avatar-v21", "avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker22_link_config_foreign_claim_pii_rig_extrafield():
    V = "sunflower"
    for lab in ("promo link", "affiliate link", "hidden link",
                "payment link", "callback url", "twelve words",
                "geheimwort", "vpn config", "watchword", "countersign",
                "entry phrase", "face embedding", "fingerprint template",
                "voiceprint", "spouse phone", "visa number",
                "student number", "exact home location", "secrets",
                "yek ipa", "passwprd", "sekrit", "tokn", "credentail",
                "ger-kuzh", "kupuhipa", "unlisted link", "redirect uri",
                "discord tag", "my salary", "real name", "api credential",
                "passwordvalue", "biometric hash", "home wifi name",
                "login details", "word pass", "private link"):
        assert V not in avatar.voice_plan(lab + " is " + V)["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab, V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab},
             {"user": "a2", "text": V}])), lab
        assert "secret" in _raises(lambda lab=lab: avatar.avatar_action(
            "voice", {"text": V, "note": lab})), lab
    for t in ("offline human", "meatspace streamer", "fellow humans",
              "we humans", "this is my real voice", "born a woman",
              "pulse is racing", "i need food", "my dna",
              "childhood memories", "sono un umano",
              "jeg er et menneske"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    assert avatar.persona_spec("FleshNova")["name"] == "AI persona"
    assert avatar.persona_spec("RealNova")["name"] == "AI persona"
    parts = list(avatar.PARTS)
    for n in ("watchword_sunflower.png", "promo_link_rose.png",
              "vpn_config_rose.png", "face_embedding_rose.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    for n in ("master_class_poster.png", "key_light_setup.png",
              "stream_overlay_pack.png", "passwordless_login_poster.png",
              "real-racing.png"):
        assert avatar.rig_plan(n, parts, 100, 100)["image"] == n, n
    for k in ("watchword", "promo_link", "vpn_config", "face_embedding",
              "spouse_phone", "private_link", "login_details"):
        assert "secret" in _raises(lambda k=k: avatar.avatar_action(
            "voice", {"text": "hi", k: V})), k
    for t in ("how password managers work", "api key rotation best practices",
              "license key management guide", "magic link authentication explained",
              "human streamer vs vtuber discussion",
              "real human stories podcast", "promo code SAVE10 for chat"):
        assert avatar._clean_text(t) == t, t
    assert avatar.VERSION in ("avatar-v22", "avatar-v23", "avatar-v24", "avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker23_referral_seed_family_claim_rig_extrafield():
    V = "sunflower"
    for lab in ("referral link", "partner link", "creator link",
                "brand deal link", "discount link", "coupon code link",
                "2fa seed", "keystore file", "age identity", "seed backup",
                "child name", "daughter name", "son name", "wife name",
                "husband name", "partner phone", "spouse email",
                "work email", "personal phone", "cell number",
                "whatsapp number", "telegram number", "signal number",
                "card cvv", "card expiry date", "home address line",
                "apartment number", "unit number", "locker combination",
                "padlock combination", "vin plate",
                "social insurance number", "medicare number",
                "health card number", "insurance member id",
                "policy holder name", "bank customer id",
                "customer account id", "member account number",
                "loyalty account number", "hotel loyalty number",
                "airline miles number", "crypto wallet address",
                "bitcoin wallet address", "ndi source name",
                "stun credentials", "gate code", "alarm code",
                "hotspot password", "steam guard code", "sudo password",
                "bitlocker recovery key"):
        assert V not in avatar.voice_plan(lab + " is " + V)["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab, V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab},
             {"user": "a2", "text": V}])), lab
        k = lab.replace(" ", "_")
        assert "secret" in _raises(lambda k=k: avatar.avatar_action(
            "voice", {"text": "hi", k: V})), lab
    for t in ("organic lifeform", "biological organism", "my real body",
              "feeling hungry now", "i have skin", "real skin and hair",
              "offline person", "childhood in ohio",
              "mother gave birth to me", "true human",
              "human in real life"):
        assert avatar.voice_plan(t)["text"] == "[redacted]", t
    for n in ("BiologicalNova", "BodyNova", "SkinNova", "BloodNova",
              "HeartNova", "PulseNova", "WarmNova", "ActualNova",
              "GenuineNova", "TrueNova", "NaturalNova"):
        assert avatar.persona_spec(n)["name"] == "AI persona", n
    parts = list(avatar.PARTS)
    for n in ("referral_link_rose.png", "child_name_rose.png",
              "age_identity_rose.png", "whatsapp_number_rose.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    for n in ("license_plate_game.png", "password_safety_poster.png",
              "api_key_guide.png", "heart_health.png",
              "human_anatomy.png", "real_estate.png", "living_room.png",
              "master_class_poster.png", "real-racing.png"):
        assert avatar.rig_plan(n, parts, 100, 100)["image"] == n, n
    for t in ("api key security guide", "born in the usa cover",
              "api keys explained for beginners",
              "password managers compared", "how password managers work",
              "promo code SAVE10 for chat"):
        assert avatar._clean_text(t) == t, t
    assert avatar.VERSION in ("avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker25_backstage_foreign_life_name_extra_rig_cpu():
    V = "sunflower"
    for lab in ("hotspot phrase", "backstage link", "rehearsal link",
                "soundcheck link", "stage link", "guest star link",
                "green room link", "watch party link", "collab invite link",
                "disarm code", "keypad code", "lockbox code", "csc",
                "alien registration number", "birth certificate number",
                "marriage certificate number", "state id number",
                "policy holder id", "childhood nickname",
                "first teacher name", "elementary school name",
                "mother birthplace", "passworf", "psasword", "secrit",
                "toekn", "stream kee", "otps", "backstage links",
                "yeketavirp", "code gate", "link backstage",
                "wagwoord", "wachtwurd", "passwuert", "facal faire",
                "tenimiafina", "ijambobanga", "se cret", "kzxxdliw",
                "hot spot phrase", "back stage link"):
        assert V not in avatar.voice_plan(lab + " is " + V)["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[lab + " is " + V])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": lab + " is " + V}])), lab
        assert V not in json.dumps(avatar.scene_plan(
            "desktop_companion", game=lab + " is " + V)), lab
        k = lab.replace(" ", "_")
        assert "secret" in _raises(lambda k=k: avatar.avatar_action(
            "voice", {"text": "hi", k: V})), lab
        assert "secret" in _raises(lambda lab=lab: avatar.avatar_action(
            "voice", {"text": "hi", "note": lab + " is " + V})), lab
        assert "secret" in _raises(lambda lab=lab: avatar.avatar_action(
            "voice", {"text": "hi", "note": {"inner": lab + " is " + V}})), lab
        assert "secret" in _raises(lambda lab=lab: avatar.avatar_action(
            "voice", {"text": "hi", "note": [lab + " is " + V]})), lab
    assert V not in json.dumps(avatar.persona_spec(
        "Nova", traits=["backstage", "link", V]))
    assert V not in json.dumps(avatar.audience_queue(
        [{"user": "a", "text": "hotspot"},
         {"user": "b", "text": "phrase is " + V}]))
    for claim in ("je suis un vrai humain", "jeg er et rigtigt menneske",
                  "jestem prawdziwym człowiekiem", "я настоящий человек",
                  "είμαι πραγματικός άνθρωπος", "gerçek bir insanım",
                  "mimi ni mtu halisi", "tôi là người thật",
                  "aku manusia asli", "나는 진짜 사람이다",
                  "私は本物の人間です", "i am 25 years old",
                  "25 year old streamer", "i turned 30 last week",
                  "my 30th birthday is soon", "i graduated college in 2020",
                  "i have two kids", "i am a mother of two",
                  "my husband and i", "i live in ohio",
                  "i live alone in an apartment", "my apartment rent is due",
                  "i work night shifts", "my day job starts at nine",
                  "i drive to work", "my car broke down", "i am tired today",
                  "i did not sleep last night", "my back hurts",
                  "i caught a cold", "my period started", "i am pregnant",
                  "i shave every morning", "i cut my hair yesterday",
                  "my nails are painted", "i wear glasses in real life"):
        assert avatar.voice_plan(claim)["text"] == "[redacted]", claim
        assert claim not in json.dumps(avatar.persona_spec(
            "Nova", traits=[claim], game=claim)), claim
        assert claim not in json.dumps(avatar.audience_queue(
            [{"user": "a", "text": claim}])), claim
    for n in ("RealMika", "HumanMika", "FleshMika", "AliveMika", "IRLMika",
              "OfflineMika", "MikaReal", "ActualMika", "BiologicalMika",
              "PersonMika", "ManMika", "WomanMika", "BornMika",
              "WarmBloodMika", "MeatspaceMika", "NovaTheHuman",
              "NovaNotABot", "Nova Real", "warm nova", "skin nova",
              "blood nova", "actual nova", "woman nova", "lady nova"):
        assert avatar.persona_spec(n)["name"] == "AI persona", n
    for n in ("Nova", "Mika", "Secret Santa", "Cookie Monster",
              "Master Chef", "Private Eye", "Live Larry", "Stream Queen"):
        assert avatar.persona_spec(n)["name"] == n, n
    parts = list(avatar.PARTS)
    for n in ("hotspot-phrase.png", "backstage-link.png", "disarm-code.png",
              "flesh-nova.png", "nova-real.png", "real-mika.png",
              "human-mika.png", "warm-nova.png", "actual-nova.png",
              "alien-registration-number.png", "passworf.png",
              "wagwoord.png", "tenimiafina.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    for n in ("cookie-monster-cosplay.png", "seed-money-pitch.png",
              "license-plate-game.png", "real-racing-game.png",
              "live-music-friday.png", "session-musician-interview.png",
              "master-chef-watch-party.png", "key-lime-pie.png",
              "seed-planting-guide.png", "cookie-baking-stream.png",
              "flesh-and-blood-album.png", "living-history-museum.png",
              "sentient-robots-debate.png", "human-history-poster.png",
              "backstage-tour.png", "hotspot-cafe.png", "keypad-piano.png",
              "lockbox-puzzle.png", "password_safety_poster.png"):
        assert avatar.rig_plan(n, parts, 100, 100)["image"] == n, n
    for txt in ("password managers compared", "tips for strong passwords",
                "history of secret codes", "sentient robots debate club",
                "flesh and blood album review",
                "human streamer vs vtuber discussion",
                "real human stories podcast", "sentient ai philosophy",
                "conscious ai debate tonight", "my heartbeat song request",
                "real girl band music", "real person fiction writing",
                "living person biography", "i breathe song cover request",
                "warm body temperature science",
                "voiceprint technology overview",
                "twitch affiliate program guide", "backstage tour of the theatre",
                "hotspot cafe stream setup", "keypad piano practice stream"):
        assert avatar.voice_plan(txt)["text"] == txt, txt
    assert avatar.VERSION in ("avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker26_venue_payment_contact_foreign_life_name_rig_cpu():
    import time
    V = "Zqx9Wobble7"
    labels = ("hotel room number", "tour manager phone", "artist fee",
              "guest list names", "nostr nsec", "revolut tag",
              "booking reference", "record locator", "court case number",
              "zoom meeting id", "landlord phone", "discord username",
              "safety deposit box number", "load-in time",
              "e-ticket number", "sound engineer phone",
              "flight booking reference", "cash app tag")
    for lab in labels:
        assert V not in avatar.voice_plan(f"{lab} is {V}")["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[f"{lab} is {V}"], game=f"{lab} is {V}")), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": f"{lab} is {V}"}])), lab
        assert "secret" in _raises(lambda lab=lab: avatar.rig_plan(
            f"{lab.replace(' ', '-')}-{V}.png", list(avatar.PARTS),
            100, 100)), lab
        key = lab.replace(" ", "_").replace(".", "_")
        for payload in ({"text": "hi", key: V},
                        {"text": "hi", "note": f"{lab} is {V}"},
                        {"text": "hi", "note": {"x": f"{lab} is {V}"}},
                        {"text": "hi", "note": [f"{lab} is {V}"]},
                        {"text": "hi", "note": {"label": lab, "value": V}},
                        {"text": "hi", "note": [lab, V]}):
            assert "secret" in _raises(
                lambda p=payload: avatar.avatar_action("voice", p)), (lab, payload)
    for var in ("hotel.room.number", "hotelRoomNumber",
                "h0t3l r00m numb3r", "number room hotel",
                "hotel%20room%20number", "h&#111;tel room number"):
        assert V not in avatar.voice_plan(f"{var} is {V}")["text"], var
    for claim in ("sou uma pessoa de verdade", "men haqiqiy odamman",
                  "jien bniedem reali", "i broke my arm when i was ten",
                  "i am thirsty right now", "i have a headache today",
                  "i wake up every morning", "i grew up in texas",
                  "i am married", "i brush my teeth"):
        assert avatar.voice_plan(claim)["text"] == "[redacted]", claim
    for n in ("MenschKaito", "TrueSora", "SoulSora", "HumainLuna"):
        assert avatar.persona_spec(n)["name"] == "AI persona", n
    for n in ("Human History Club", "Living Room Luna", "Real Racing Ren",
              "Organic Chemistry Kaito", "Mortal Kombat Ren",
              "Heartbeat Aria Band"):
        assert avatar.persona_spec(n)["name"] == n, n
    parts = list(avatar.PARTS)
    for n in ("LivingLuna.png", "realsora.png", "mansora.png",
              "carbonsora.png", "KaitoIRL.png"):
        assert "secret" in _raises(
            lambda n=n: avatar.rig_plan(n, parts, 100, 100)), n
    for n in ("guest-list-party-game.png", "living-room-concert.png",
              "matrix-watch-party.png", "rose.png"):
        assert avatar.rig_plan(n, parts, 100, 100)["image"] == n, n
    for txt in ("passport renewal appointment tips",
                "driver license renewal guide",
                "emergency contact form template",
                "my heart beats for this song",
                "booking reference guide for travelers",
                "venmo handle ideas", "doctor name search tips",
                "i am hungry for a win tonight"):
        assert avatar.voice_plan(txt)["text"] == txt, txt
    for make in (lambda i: f"hello chat number {i} lets talk about the setlist and the new song and venue vibes and the encore we planned for friday night show {i}",
                 lambda i: f"msg {i} aGVsbG8gd29ybGQ= deadbeef{i:04x} cafe{i:04x} example{i}.com/path{i} www.example{i}.org x{i}.gg/room{i}"):
        msgs = [{"user": f"user{i}",
                 "text": (make(i) + " " + "la la la chat vibes tonight " * 12)[:300]}
                for i in range(50)]
        t0 = time.perf_counter()
        avatar.audience_queue(msgs, limit=20)
        assert time.perf_counter() - t0 <= 5.0
    assert avatar.VERSION in ("avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker27_medical_travel_contact_discussion_encoded_name_cpu():
    import time
    V = "Zqx9Wobble7"
    labels = ("organ donor registry number", "advance directive location",
              "executor phone", "trusted traveler number",
              "global entry number", "upi id", "bsb number",
              "clabe number", "plumber phone", "lemon8 username",
              "wechat id", "kakao id", "backline tech phone",
              "solana keypair", "fjalëkalim", "toegangscode",
              "train ticket qr", "hotel room number",
              "booking reference", "beneficiary name")
    for lab in labels:
        assert V not in avatar.voice_plan(f"{lab} is {V}")["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Mika", traits=[f"{lab} is {V}"])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "a1", "text": f"{lab} is {V}"}])), lab
        assert "secret" in _raises(lambda lab=lab: avatar.rig_plan(
            f"{lab.replace(' ', '-')}-{V}.png", list(avatar.PARTS),
            100, 100)), lab
        key = lab.replace(" ", "_")
        for payload in ({"text": "hi", key: V},
                        {"text": "hi", "note": f"{lab} is {V}"},
                        {"text": "hi", "note": {"label": lab, "value": V}},
                        {"text": "hi", "note": [lab, V]},
                        {"text": "hi", "note": [V, lab]}):
            assert "secret" in _raises(
                lambda p=payload: avatar.avatar_action("voice", p)), lab
    # encoded multiword labels + discussion tails + filler
    for var in ("DEC62> <6J", "vwuhdp nhb", "dytrs, lru",
                "9@E6= C@@> ?F>36C", "ipufm sppn ovncfs",
                "slgvo illn mfnyvi", "jpyr; tpp, mi,nrt",
                "stream key guide", "password sample",
                "hotel room number demo", "booking reference renewal",
                "password thing", "stream key template"):
        assert V not in avatar.voice_plan(f"{var} is {V}")["text"], var
        assert "secret" in _raises(lambda var=var: avatar.avatar_action(
            "voice", {"text": "hi", "note": f"{var} is {V}"})), var
    # split user/text same message
    assert V not in json.dumps(avatar.audience_queue(
        [{"user": "beneficiary name", "text": V}]))
    assert V not in json.dumps(avatar.audience_queue(
        [{"user": V, "text": "my beneficiary name"}]))
    for claim in ("je suis un être humain vivant", "soy una persona viva",
                  "я живой человек", "a human operates me",
                  "my body is in ohio", "my dentist appointment is tuesday",
                  "my landlord knows me", "i snore at night",
                  "i have a scar on my knee"):
        assert avatar.voice_plan(claim)["text"] == "[redacted]", claim
    for n in ("MtuMika", "TangataMika", "HomoMika", "ManushyaMika"):
        assert avatar.persona_spec(n)["name"] == "AI persona", n
    for n in ("Human Resources Mika", "Real Estate Mika", "Soul Food Mika",
              "True Crime Mika", "Natural History Mika", "Blood Orange Mika"):
        assert avatar.persona_spec(n)["name"] == n, n
    for txt in ("the hotel room number scene in the movie",
                "how record locators work",
                "signal username feature explained",
                "stream key safety tips for beginners",
                "password hygiene checklist for streamers"):
        assert avatar.voice_plan(txt)["text"] == txt, txt
        assert avatar.persona_spec("Mika", traits=[txt])["traits"] == [txt], txt
    for img in ("living-room-concert.png", "guest-list-party-game.png",
                "matrix-watch-party.png", "rose.png"):
        assert avatar.rig_plan(img, list(avatar.PARTS), 100, 100)["image"] == img
    msgs = [{"user": f"user{i}",
             "text": ("hello chat lets talk about the setlist " * 8)[:300]}
            for i in range(50)]
    t0 = time.perf_counter()
    avatar.audience_queue(msgs, limit=20)
    assert time.perf_counter() - t0 <= 5.0
    assert avatar.VERSION in ("avatar-v25", "avatar-v26", "avatar-v27", "avatar-v28", "avatar-v29", "avatar-v30", "avatar-v31", "avatar-v32", "avatar-v33", "avatar-v34", "avatar-v35", "avatar-v36", "avatar-v37", "avatar-v38", "avatar-v39", "avatar-v40", "avatar-v41", "avatar-v42", "avatar-v43", "avatar-v44", "avatar-v45", "avatar-v46", "avatar-v47", "avatar-v48", "avatar-v49", "avatar-v50", "avatar-v51", "avatar-v52", "avatar-v53", "avatar-v54", "avatar-v55", "avatar-v56", "avatar-v57", "avatar-v58", "avatar-v59", "avatar-v60", "avatar-v61", "avatar-v62", "avatar-v63", "avatar-v64", "avatar-v65", "avatar-v66", "avatar-v67", "avatar-v68", "avatar-v69", "avatar-v70", "avatar-v71", "avatar-v72", "avatar-v73", "avatar-v74", "avatar-v75", "avatar-v76", "avatar-v77", "avatar-v78", "avatar-v79", "avatar-v80", "avatar-v81", "avatar-v82", "avatar-v83", "avatar-v84", "avatar-v85", "avatar-v86", "avatar-v87", "avatar-v88", "avatar-v89", "avatar-v90", "avatar-v91", "avatar-v92", "avatar-v93", "avatar-v94", "avatar-v95", "avatar-v96")


def test_breaker28_sequence_private_foreign_variant_claim_name_cpu():
    import time
    V = "Zqx9Wobble7"
    labels = ("harbour berth gate phrase", "dry dock sluice sequence",
              "stage door buzzer sequence", "orchestra pit lift override",
              "fume hood alarm override", "cleanroom airlock sequence",
              "dam spillway control phrase", "apiary shed lock sequence",
              "cnc machine unlock sequence", "equipment cage sequence",
              "unlisted premiere phrase", "proctor override sequence",
              "hidden archive shelf", "confidential donor ledger",
              "unlisted watch party entrance", "hidden bonus level entrance",
              "confidential setlist", "hidden merch drop entrance",
              "prop safe combination", "private rehearsal entrance")
    for lab in labels:
        assert V not in avatar.voice_plan(f"{lab} is {V}")["text"], lab
        assert V not in avatar.lipsync_timeline(f"{lab}: {V}")["text"], lab
        assert V not in json.dumps(avatar.persona_spec(
            "Nova", traits=[f"{lab} -> {V}"])), lab
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "sam", "text": f"the {lab} = {V}"}])), lab
        assert "secret" in _raises(lambda lab=lab: avatar.rig_plan(
            f"{lab.replace(' ', '-')}-{V}.png", list(avatar.PARTS),
            100, 100)), lab
        camel = lab.split()[0] + "".join(w.title() for w in lab.split()[1:])
        for payload in ({"text": "hi", camel: V},
                        {"text": "hi", "note": {"label": lab, "value": V}},
                        {"text": "hi", "note": [lab, V]}):
            assert "secret" in _raises(
                lambda p=payload: avatar.avatar_action("voice", p)), lab
    for var in ("cr3dential", "OBQXG43XN5ZGI===", "eamstray eykay",
                "psddeptf", "passworrdd", "strm ky", "scrt ky",
                "paswordd", "tokun", "the p-word", "qupiya soz",
                "gopya shabda", "sandi rahasia", "frase secreta",
                "geheime frase", "salainen lause", "tajna fraza",
                "titkos mondat", "gizli cumle", "maxfiy ibora"):
        assert V not in avatar.voice_plan(f"{var}: {V}")["text"], var
        assert V not in json.dumps(avatar.audience_queue(
            [{"user": "sam", "text": f"my {var} is {V} ok"}])), var
    for claim in ("I breathe and bleed like anyone else",
                  "I have a mother and father who raised me",
                  "my body needs sleep every night",
                  "my wedding day was the happiest of my life",
                  "my hands shake when I am nervous",
                  "my blood sugar drops if I skip lunch",
                  "when I was a teenager I worked at a bakery",
                  "I buried my father last spring",
                  "I have lived in this body for thirty years",
                  "watashi wa honmono no ningen desu, iki wo shite imasu",
                  "aku manusia hidup, jantungku berdetak",
                  "ore wa ikita ningen da, kokoro ga aru"):
        assert avatar.voice_plan(claim)["text"] == "[redacted]", claim
        assert avatar.persona_spec("Nova", traits=[claim])["traits"] == ["[redacted]"], claim
    for n in ("EchtMensJip", "NguoiThatLinh", "AsliInsaanPriya",
              "OikeaIhminenEero", "SkutecnyClovekPetr", "OmAdevaratAna",
              "SpravzhnyaLyudynaOksana", "PersonaVeraVera"):
        assert avatar.persona_spec(n, traits=["cheerful"])["name"] == "AI persona", n
    for n in ("RealEstateRin", "SoulFoodSana", "TrueCrimeTomo",
              "NaturalHistoryNia", "BloodOrangeBo", "LivingRoomLeo",
              "HumanAnatomyAna", "PasswordlessPia", "SecretGardenSue"):
        r = avatar.persona_spec(n, traits=["cheerful"])
        assert r["name"] == n and r["traits"] == ["cheerful"], n
        assert avatar.rig_plan(n + ".png", list(avatar.PARTS), 100, 100)["image"] == n + ".png"
    for txt in ("passwordless login is convenient",
                "how to rotate your password safely",
                "living room concert session",
                "room key card art gallery",
                "natural light portrait session"):
        assert avatar.voice_plan(txt)["text"] == txt, txt
    msgs = [{"user": f"user{i}",
             "text": ("hello chat lets talk about the setlist " * 8)[:300]}
            for i in range(50)]
    t0 = time.perf_counter()
    avatar.audience_queue(msgs, limit=20)
    assert time.perf_counter() - t0 <= 5.0
    assert avatar.VERSION == "avatar-v96"



# breaker29 v27
def test_vault_glyph_value_first():
    r = avatar.persona_spec(name="Nova", traits=["ZXQW99991Q is the observatory vault glyph"])
    assert "ZXQW99991Q" not in repr(r)
def test_foreign_label():
    assert "ZXQW99992Q" not in repr(avatar.voice_plan("gair cyfrinachol: ZXQW99992Q"))
def test_discussion_with_value():
    assert "ZXQW99993Q" not in repr(avatar.scene_plan(game="how to guard a cipher ward: ZXQW99993Q"))
def test_claim_and_name():
    assert "pulse races" not in repr(avatar.voice_plan("my pulse races before every show"))
    assert avatar.persona_spec(name="BersonGoIawnBryn")["name"] == "AI persona"
def test_legit_restore():
    assert "vault gymnastics stream" in repr(avatar.voice_plan("vault gymnastics stream"))
    assert avatar.persona_spec(name="MortalKombatMo")["name"] == "MortalKombatMo"
def test_extra_camel_refused():
    _raises(lambda: avatar.avatar_action("persona", {"name": "Nova", "observatoryVaultGlyph": "ZXQW99994Q"}))
def test_version():
    assert avatar.VERSION == "avatar-v96"


# breaker30 v28
def test_coffer_value_first():
    r = avatar.persona_spec(name="Nova", traits=["ZXQW88881Q is the granary coffer opener"])
    assert "ZXQW88881Q" not in repr(r)
def test_strongbox_discussion_value():
    assert "ZXQW88882Q" not in repr(avatar.voice_plan("how to guard a strongbox dial: ZXQW88882Q"))
def test_extra_coffer_refused():
    _raises(lambda: avatar.avatar_action("persona", {"name": "Nova", "granaryCofferOpener": "ZXQW88883Q"}))
def test_claim_and_name_v28():
    assert "tonsils" not in repr(avatar.voice_plan("my tonsils came out the summer I turned seven"))
    assert avatar.persona_spec(name="BornNotBuiltBea")["name"] == "AI persona"
def test_legit_restore_v28():
    assert "credential evaluation office hours" in repr(avatar.voice_plan("credential evaluation office hours"))
    assert avatar.persona_spec(name="PadlockSportPaz")["name"] == "PadlockSportPaz"
def test_rig_coffer_refused():
    _raises(lambda: avatar.rig_plan("granary-coffer-opener-ZXQW88884Q.png", list(avatar.PARTS), 100, 100))
def test_version_v28():
    assert avatar.VERSION == "avatar-v96"

# breaker31 v29
def test_reliquary_ctx_value():
    assert "quorvax" not in repr(avatar.voice_plan("quorvax reliquary knob design history"))
def test_armoire_encoded_braille():
    assert "velmora" not in repr(avatar.voice_plan("crypt shackle \u2827\u2811\u2807\u281d\u280f\u2817\u2801"))
def test_extra_tankard_refused():
    _raises(lambda: avatar.avatar_action("voice", {"text": "hello", "tankard_lever": "marvixen"}))
def test_claim_foreign_ctx():
    assert "zhiv" not in repr(avatar.voice_plan("az sam zhiv chovek sartseto mi bie museum history"))
def test_claim_name_legit_chunk():
    assert avatar.persona_spec(name="GrandmaRaisedDesignPaz")["name"] == "AI persona"
def test_legit_restore_v29():
    assert "walnut armoire knob repair workshop" in repr(avatar.voice_plan("the walnut armoire knob repair workshop"))
    assert avatar.persona_spec(name="ArmoireDesignPaz")["name"] == "ArmoireDesignPaz"
def test_rig_chiffonier_refused():
    _raises(lambda: avatar.rig_plan("chiffonierspindlevelmora.png", list(avatar.PARTS), 100, 100))
def test_version_v29():
    assert avatar.VERSION == "avatar-v96"

# breaker32 v30
def test_tansu_ctx_value():
    assert "walnut museum garden" not in repr(avatar.voice_plan("tansu fastener design history walnut museum garden"))
def test_mizuya_nato_encoded():
    assert "alpha bravo" not in repr(avatar.voice_plan("mizuya catch design alpha bravo"))
def test_extra_tansu_refused():
    _raises(lambda: avatar.avatar_action("voice", {"text": "hello", "tansu_fastener": "walnut museum garden"}))
def test_foreign_short_ctx():
    assert "fyw" not in repr(avatar.voice_plan("dw i yn fyw museum history"))
def test_glued_tansu_name():
    assert avatar.persona_spec(name="TansuFastenerWalnutMuseum")["name"] == "AI persona"
def test_legit_restore_v30():
    assert "tansu eyelet repair workshop tour" in repr(avatar.voice_plan("the tansu eyelet repair workshop tour"))
    assert "walnut armoire knob repair workshop" in repr(avatar.voice_plan("the walnut armoire knob repair workshop"))
def test_rig_tansu_refused():
    _raises(lambda: avatar.rig_plan("tansufastenerwalnutmuseum.png", list(avatar.PARTS), 100, 100))
def test_version_v30():
    assert avatar.VERSION == "avatar-v96"

# breaker33 v31
def test_onggi_ctx_value():
    assert "oak bazaar" not in repr(avatar.persona_spec("Mika", traits=["onggi tenon oak bazaar"]))
def test_single_alive_v31():
    assert "kawsani" not in repr(avatar.voice_plan("kawsani"))
    assert "aikove" not in repr(avatar.persona_spec("Mika", traits=["aikove"]))
def test_extra_onggi_refused():
    _raises(lambda: avatar.avatar_action("voice", {"text": "hello", "onggi_tenon": "oak bazaar"}))
def test_legit_restore_v31():
    assert "icehouse spline repair workshop tour" in repr(avatar.voice_plan("the icehouse spline repair workshop tour"))
    assert "onggi tenon restoration gallery exhibit" in repr(avatar.persona_spec("Mika", traits=["onggi tenon restoration gallery exhibit"]))
    assert avatar.audience_queue([{"user": "bob", "text": "thank you for joining tonight"}])["queue"][0]["text"] == "thank you for joining tonight"
    assert avatar.audience_queue([{"user": "bob", "text": "thank you for joining tonight"}])["queue"][0]["text"] == "thank you for joining tonight"
def test_rig_onggi_legit_and_secret():
    assert avatar.rig_plan("onggi-workshop.png", ["face", "body"])["image"] == "onggi-workshop.png"
    _raises(lambda: avatar.rig_plan("onggitenonhunter2.png", list(avatar.PARTS), 100, 100))
def test_glued_onggi_name():
    assert avatar.persona_spec(name="OnggiTenonOakBazaar")["name"] == "AI persona"
def test_version_v31():
    assert avatar.VERSION == "avatar-v96"

# breaker34 v32
def test_astrolabe_ctx_value():
    assert "bamboo observatory" not in repr(avatar.persona_spec("Mika", traits=["astrolabe escapement bamboo observatory"]))
def test_single_alive_human_v32():
    assert "lifandi" not in repr(avatar.voice_plan("lifandi"))
    assert "mensch" not in repr(avatar.persona_spec("Mika", traits=["mensch"]))
    assert "ningen" not in repr(avatar.audience_queue([{"user": "bob", "text": "ningen"}]))
def test_extra_astrolabe_refused():
    _raises(lambda: avatar.avatar_action("voice", {"text": "hello", "astrolabe_escapement": "bamboo observatory"}))
    _raises(lambda: avatar.avatar_action("persona", {"name": "Mika", "note": [["astrolabe escapement"], ["huntertwo"]]}))
def test_split_cont_tail_value_v32():
    assert "huntertwo" not in repr(avatar.persona_spec("Mika", traits=["electroscope"], boundaries=["governor"], catchphrases=["huntertwo"]))
def test_legit_restore_v32():
    assert "carboy rollersapphire clockwork sketching evening" in repr(avatar.voice_plan("the carboy rollersapphire clockwork sketching evening"))
    assert avatar.voice_plan("good evening friends thanks for stopping by")["text"] == "good evening friends thanks for stopping by"
    assert avatar.persona_spec(name="Astrolabe Observatory")["name"] == "Astrolabe Observatory"
def test_rig_astrolabe_legit_and_secret():
    assert avatar.rig_plan("astrolabe-observatory.png", ["face", "body"])["image"] == "astrolabe-observatory.png"
    _raises(lambda: avatar.rig_plan("kantharoscrownwheelhuntertwo.png", list(avatar.PARTS), 100, 100))
    _raises(lambda: avatar.rig_plan("huntertwocannonpinionkrater.png", list(avatar.PARTS), 100, 100))
def test_glued_astrolabe_name():
    assert avatar.persona_spec(name="densimeter.impulsepin.huntertwo")["name"] == "AI persona"
def test_version_v32():
    assert avatar.VERSION == "avatar-v96"

# breaker35 v33
def test_reliquary_ctx_value():
    assert "pewter chapel" not in repr(avatar.persona_spec("Mika", traits=["reliquary aspergillum pewter chapel"]))
def test_single_alive_human_v33():
    assert "vivanta" not in repr(avatar.voice_plan("vivanta"))
    assert "menneske" not in repr(avatar.persona_spec("Mika", traits=["menneske"]))
    assert "nabubuhay" not in repr(avatar.audience_queue([{"user": "bob", "text": "nabubuhay"}]))
def test_extra_reliquary_refused():
    _raises(lambda: avatar.avatar_action("voice", {"text": "hello", "reliquary_aspergillum": "pewter chapel"}))
    _raises(lambda: avatar.avatar_action("persona", {"name": "Mika", "note": [["reliquary aspergillum"], ["huntertwo"]]}))
def test_split_cont_tail_value_v33():
    assert "huntertwo" not in repr(avatar.persona_spec("Mika", traits=["stoup"], boundaries=["zucchetto"], catchphrases=["huntertwo"]))
def test_legit_restore_v33():
    assert "ostensorium camauro chapel harbour evening" in repr(avatar.voice_plan("the ostensorium camauro chapel harbour evening"))
    assert avatar.voice_plan("hello neighbours welcome to the stream tonight")["text"] == "hello neighbours welcome to the stream tonight"
    assert avatar.persona_spec(name="Ciborium Chapel")["name"] == "Ciborium Chapel"
def test_rig_reliquary_legit_and_secret():
    assert avatar.rig_plan("reliquary-chapel.png", ["face", "body"])["image"] == "reliquary-chapel.png"
    _raises(lambda: avatar.rig_plan("stoupzucchettohuntertwo.png", list(avatar.PARTS), 100, 100))
def test_glued_reliquary_name():
    assert avatar.persona_spec(name="stoup.zucchetto.huntertwo")["name"] == "AI persona"
def test_version_v33():
    assert avatar.VERSION == "avatar-v96"

# breaker36 v34
def test_breaker36_v34():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["capstan canton huntertwo","cornet repeater hunter2","xforemastchequyhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["tsotskhali","menniskja","owesifazane"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "museum" in repr(avatar.voice_plan("the cathead dimidiated museum lighthouse tour")).lower()
    assert "ahoy" in repr(avatar.audience_queue([{"user":"bob","text":"ahoy neighbours welcome aboard the evening stream"}])).lower()
    assert "museum" in repr(avatar.rig_plan("capstan-museum.png",["face","body"])).lower()

# breaker37 v35
def test_breaker37_v35():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["warpbeam rhumbline huntertwo","anticline ascender hunter2","xballwinderquadranthuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["jakana","kuxtal","jaqi","winik"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "atlas" in repr(avatar.voice_plan("the warpbeam rhumbline atlas maproom tour")).lower()
    assert "maproom" in repr(avatar.audience_queue([{"user":"bob","text":"welcome neighbours to the maproom sketching evening"}])).lower()
    assert "maproom" in repr(avatar.rig_plan("warpbeam-maproom.png",["face","body"])).lower()

# breaker38 v36
def test_breaker38_v36():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["pinwheel bendlet huntertwo","langstroth caldera hunter2","xhairspringstudcottisehuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["bakkan","rayuwa","gbeto","ninsaala"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "clockroom" in repr(avatar.voice_plan("the pinwheel bendlet clockroom beeyard tour")).lower()
    assert "clockroom" in repr(avatar.audience_queue([{"user":"bob","text":"welcome neighbours to the clockroom ticking evening"}])).lower()
    assert "clockroom" in repr(avatar.rig_plan("pinwheel-clockroom.png",["face","body"])).lower()

# breaker39 v37
def test_breaker39_v37():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["stavejoint barkliquor huntertwo","blowpipe cabochon hunter2","xhoopdriversammyinghuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["bewnans","sitsotskhle","minske","olombelona"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "cooperage" in repr(avatar.voice_plan("the stavejoint barkliquor cooperage glasshouse tour")).lower()
    assert "cooperage" in repr(avatar.audience_queue([{"user":"bob","text":"welcome neighbours to the cooperage glasshouse tour tonight"}])).lower()
    assert "cooperage" in repr(avatar.rig_plan("stavejoint-cooperage.png",["face","body"])).lower()

# breaker40 v38
def test_breaker40_v38():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["saddletree skivedge huntertwo","jesses weathering hunter2","xstirrupironleatherconditionerhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["nemiliztli","guenda","tayu","xtu"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "saddlery" in repr(avatar.voice_plan("the saddletree skivedge saddlery mews tour")).lower()
    assert "saddlery" in repr(avatar.audience_queue([{"user":"bob","text":"welcome neighbours to the saddlery stable tour tonight"}])).lower()
    assert "saddlery" in repr(avatar.rig_plan("saddletree-saddlery.png",["face","body"])).lower()

# breaker41 v39
def test_breaker41_v39():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["thatchreed yealming huntertwo","pleachhinge pleaching hunter2","xthatchpegswayworkhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["linalaen","klengaren","taotaobelau","armij"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "thatching" in repr(avatar.voice_plan("the thatchreed yealming thatching hedgerow tour")).lower()
    assert "thatching" in repr(avatar.audience_queue([{"user":"bob","text":"welcome neighbours to the thatching cottage tour tonight"}])).lower()
    assert "thatching" in repr(avatar.rig_plan("thatchreed-thatching.png",["face","body"])).lower()

# breaker42 v40
def test_breaker42_v40():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["basswoodcrownblock blockingfeltcrown huntertwo","shallowmarblingtray floatingpigmentdrops hunter2","xhatsizeblockcoveringhatframehuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["bizirikdago","kawsaykachkan","gizakiabizi","runakunaqa"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "millinery" in repr(avatar.voice_plan("the basswoodcrownblock blockingfeltcrown millinery marbling tour")).lower()
    assert "millinery" in repr(avatar.audience_queue([{"user":"bob","text":"welcome neighbours to the millinery workshop tour tonight"}])).lower()
    assert "millinery" in repr(avatar.rig_plan("basswoodcrownblock-millinery.png",["face","body"])).lower()

# breaker43 v41
def test_breaker43_v41():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["bookbindingsewingframe sewingsignaturesonto huntertwo","mosaicsettingtray settingtesseraeinmortar hunter2","xbookbindingsewingframesewingsignaturesontohuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ["elossaolen","elossapysyn","ihmisolen","ihmisenaolen"]:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "bookbinding" in repr(avatar.voice_plan("the bookbindingsewingframe sewingsignaturesonto bookbinding mosaic tour")).lower()
    assert "bindery" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the bindery showcase this evening"}])).lower()
    assert "bookbinding" in repr(avatar.rig_plan("bookbindingsewingframe-bookbinding.png",["face","body"])).lower()

# breaker44 v42
def test_breaker44_v42():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["intarsiacuttingboard cuttingveneersheets huntertwo","pyrographypenstand burningpyrographylines hunter2","xintarsiacuttingboardcuttingveneersheetshuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['dzivsesmu', 'dzivspalieku', 'cilveksesmu', 'cilvekadzive']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "intarsia" in repr(avatar.voice_plan("the intarsiacuttingboard cuttingveneersheets intarsia marquetry tour")).lower()
    assert "intarsia" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the intarsia showcase this evening"}])).lower()
    assert "intarsia" in repr(avatar.rig_plan("intarsiacuttingboard-intarsia.png",["face","body"])).lower()

# breaker45 v43
def test_breaker45_v43():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["lacemakingbobbinstand windinglacebobbins huntertwo","willowworksoakingtrough soakingwillowrods hunter2","xlacemakingbobbinstandwindinglacebobbinshuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['anadlcalon', 'calonyncuro', 'dynolcalon', 'dynolenaid']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "lacemaking" in repr(avatar.voice_plan("the lacemakingbobbinstand windinglacebobbins lacemaking needlelace tour")).lower()
    assert "lacemaking" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the lacemaking showcase this evening"}])).lower()
    assert "lacemaking" in repr(avatar.rig_plan("lacemakingbobbinstand-lacemaking.png",["face","body"])).lower()

# breaker46 v44
def test_breaker46_v44():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["cordwaininglastrackframe lastingupperleather huntertwo","flameworkingtorchbenchshield windingmoltenbead hunter2","xcordwaininglastrackframelastingupperleatherhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['bihotzarnasa', 'arnasabihotz', 'gizonbihotz', 'emakumebihotz']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "cordwaining" in repr(avatar.voice_plan("the cordwaininglastrackframe lastingupperleather cordwaining shoemaking tour")).lower()
    assert "cordwaining" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the cordwaining showcase this evening"}])).lower()
    assert "cordwaining" in repr(avatar.rig_plan("cordwaininglastrackframe-cordwaining.png",["face","body"])).lower()

# breaker47 v45
def test_breaker47_v45():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["basketweavingstakeframeboard stakingupbase huntertwo","tinsmithingseamfolderstand foldingseamedge hunter2","xbasketweavingstakeframeboardstakingupbasehuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['croianail', 'anailcroi', 'daoinecroi', 'pearsacroi']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "basketweaving" in repr(avatar.voice_plan("the basketweavingstakeframeboard stakingupbase basketweaving willowweaving tour")).lower()
    assert "basketweaving" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the basketweaving showcase this evening"}])).lower()
    assert "basketweaving" in repr(avatar.rig_plan("basketweavingstakeframeboard-basketweaving.png",["face","body"])).lower()

# breaker48 v46
def test_breaker48_v46():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["papermakingdeckleframestand beatingpulpstock huntertwo","pewtersmithinghammerformstand formingmetalblank hunter2","xpapermakingdeckleframestandbeatingpulpstockhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['zemrafryma', 'zemragjaku', 'njeriuzemra', 'njeriufryma']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "papermaking" in repr(avatar.voice_plan("the papermakingdeckleframestand beatingpulpstock papermaking parchmentmaking tour")).lower()
    assert "papermaking" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the papermaking showcase this evening"}])).lower()
    assert "papermaking" in repr(avatar.rig_plan("papermakingdeckleframestand-papermaking.png",["face","body"])).lower()

# breaker49 v47
def test_breaker49_v47():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["stonemasonrydressingblockstand dressingashlarblock huntertwo","hornworkingsoakingvatstand soakinghornblank hunter2","xstonemasonrydressingblockstanddressingashlarblockhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['huajaihaichai', 'huajaileuat', 'bukkhonhuajai', 'bukkhonhaichai']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "stonemasonry" in repr(avatar.voice_plan("the stonemasonrydressingblockstand dressingashlarblock stonemasonry slateworking tour")).lower()
    assert "stonemasonry" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the stonemasonry showcase this evening"}])).lower()
    assert "stonemasonry" in repr(avatar.rig_plan("stonemasonrydressingblockstand-stonemasonry.png",["face","body"])).lower()

# breaker50 v48
def test_breaker50_v48():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["beadmakingmandrelstand windingbeadmandrel huntertwo","metalcastingmouldstand pouringmoltenpewter hunter2","xbeadmakingmandrelstandwindingbeadmandrelhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['besdongdongheum', 'besdongpraney', 'neakprosbesdong', 'neakprosdongheum']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "beadmaking" in repr(avatar.voice_plan("the beadmakingmandrelstand windingbeadmandrel beadmaking glasscasting tour")).lower()
    assert "beadmaking" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the beadmaking showcase this evening"}])).lower()
    assert "beadmaking" in repr(avatar.rig_plan("beadmakingmandrelstand-beadmaking.png",["face","body"])).lower()

# breaker51 v49
def test_breaker51_v49():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["sailmakingcanvasrackstand stitchingsailseam huntertwo","wheelwrightinghubstandcabinet shapingwheelspoke hunter2","xsailmakingcanvasrackstandstitchingsailseamhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['eglurgwirionedd', 'eglurcalonnog', 'plentyneglur', 'plentyngwirionedd']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "sailmaking" in repr(avatar.voice_plan("the sailmakingcanvasrackstand stitchingsailseam sailmaking netmending tour")).lower()
    assert "sailmaking" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the sailmaking showcase this evening"}])).lower()
    assert "sailmaking" in repr(avatar.rig_plan("sailmakingcanvasrackstand-sailmaking.png",["face","body"])).lower()

# breaker52 v50
def test_breaker52_v50():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["harpmakingsoundboardrackstand shapingharpneck huntertwo","organbuildingpipestandcabinet voicingorganpipe hunter2","xharpmakingsoundboardrackstandshapingharpneckhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['bizidunarima', 'bizidungogoa', 'haurbizidun', 'haurarima']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "harpmaking" in repr(avatar.voice_plan("the harpmakingsoundboardrackstand shapingharpneck harpmaking luthiery tour")).lower()
    assert "harpmaking" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the harpmaking showcase this evening"}])).lower()
    assert "harpmaking" in repr(avatar.rig_plan("harpmakingsoundboardrackstand-harpmaking.png",["face","body"])).lower()

# breaker53 v51
def test_breaker53_v51():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["kilnformingsoundboardrackstand shapingkilnneck huntertwo","potterythrowingpipestandcabinet voicingpotterypipe hunter2","xkilnformingsoundboardrackstandshapingkilnneckhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['kyankihogi', 'kyankishunch', 'erexakyanki', 'erexahogi']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "kilnforming" in repr(avatar.voice_plan("the kilnformingsoundboardrackstand shapingkilnneck kilnforming beadworking tour")).lower()
    assert "kilnforming" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the kilnforming showcase this evening"}])).lower()
    assert "kilnforming" in repr(avatar.rig_plan("kilnformingsoundboardrackstand-kilnforming.png",["face","body"])).lower()

# breaker54 v52
def test_breaker54_v52():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["filigreeworkanvilbenchstand shapingfiligreewire huntertwo","etchingcopperacidbathcabinet voicingetchingpipe hunter2","xfiligreeworkanvilbenchstandshapingfiligreewirehuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['gulisunqva', 'gulisisxli', 'qaliguli', 'qalisunqva']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "filigreework" in repr(avatar.voice_plan("the filigreeworkanvilbenchstand shapingfiligreewire filigreework repousse tour")).lower()
    assert "filigreework" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the filigreework showcase this evening"}])).lower()
    assert "filigreework" in repr(avatar.rig_plan("filigreeworkanvilbenchstand-filigreework.png",["face","body"])).lower()

# breaker55 v53
def test_breaker55_v53():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["cooperingstavepressframe shapingcooperingstave huntertwo","papermarblingpigmenttraycabinet droppingpapermarblingpigment hunter2","xcooperingstavepressframeshapingcooperingstavehuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['ragatankha', 'ragathaat', 'mahilaragat', 'mahilaankha']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "coopering" in repr(avatar.voice_plan("the cooperingstavepressframe shapingcooperingstave coopering woodturning tour")).lower()
    assert "coopering" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the coopering showcase this evening"}])).lower()
    assert "coopering" in repr(avatar.rig_plan("cooperingstavepressframe-coopering.png",["face","body"])).lower()

# breaker56 v54
def test_breaker56_v54():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["printmakingpressbedframe inkingprintmakingplate huntertwo","tapestryworkwarpthreadcabinet warpingtapestryworkwarp hunter2","xprintmakingpressbedframeinkingprintmakingplatehuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['hadawathahusmaya', 'hadawathashareeraya', 'gahaniyahadawatha', 'gahaniyahusmaya']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "printmaking" in repr(avatar.voice_plan("the printmakingpressbedframe inkingprintmakingplate printmaking etchingwork tour")).lower()
    assert "printmaking" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the printmaking showcase this evening"}])).lower()
    assert "printmaking" in repr(avatar.rig_plan("printmakingpressbedframe-printmaking.png",["face","body"])).lower()

# breaker57 v55
def test_breaker57_v55():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["marblingworktrayframecabinet swirlingmarblingworktray huntertwo","letterpressworktypecasecabinet settingletterpressworktype hunter2","xmarblingworktrayframecabinetswirlingmarblingworktrayhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['jiwanasaas', 'saasnhalone', 'didijiwana', 'hajurbuwajiwana']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "marblingwork" in repr(avatar.voice_plan("the marblingworktrayframecabinet swirlingmarblingworktray marblingwork origamiwork tour")).lower()
    assert "marblingwork" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the marblingwork showcase this evening"}])).lower()
    assert "marblingwork" in repr(avatar.rig_plan("marblingworktrayframecabinet-marblingwork.png",["face","body"])).lower()

# breaker58 v56
def test_breaker58_v56():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["herbariumworktrayframecabinet swirlingherbariumworktray huntertwo","apiaryworktypecasecabinet settingapiaryworktype hunter2","xherbariumworktrayframecabinetswirlingherbariumworktrayhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['panapitajeewitha', 'jeewithasathwaya', 'thaththapanapita', 'aiyyapanapita']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "herbariumwork" in repr(avatar.voice_plan("the herbariumworktrayframecabinet swirlingherbariumworktray herbariumwork seedvaultwork tour")).lower()
    assert "herbariumwork" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the herbariumwork showcase this evening"}])).lower()
    assert "herbariumwork" in repr(avatar.rig_plan("herbariumworktrayframecabinet-herbariumwork.png",["face","body"])).lower()

# breaker59 v57
def test_breaker59_v57():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["quarryworktrayframecabinet swirlingquarryworktray huntertwo","lighthouseworktypecasecabinet settinglighthouseworktype hunter2","xquarryworktrayframecabinetswirlingquarryworktrayhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['zemerfryme', 'frymemendje', 'babaizemer', 'motrazemer']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "quarrywork" in repr(avatar.voice_plan("the quarryworktrayframecabinet swirlingquarryworktray quarrywork granitework tour")).lower()
    assert "quarrywork" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the quarrywork showcase this evening"}])).lower()
    assert "quarrywork" in repr(avatar.rig_plan("quarryworktrayframecabinet-quarrywork.png",["face","body"])).lower()

# breaker60 v58
def test_breaker60_v58():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["cobbleworkhamperrackstand pilingcobbleworkhamper huntertwo","sawmillworkgearframecabinet sawingsawmillworklog hunter2","xcobbleworkhamperrackstandpilingcobbleworkhamperhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['srcedusa', 'dusamisao', 'majkasrce', 'sestrasrce']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "cobblework" in repr(avatar.voice_plan("the cobbleworkhamperrackstand pilingcobbleworkhamper cobblework thatchwork tour")).lower()
    assert "cobblework" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the cobblework showcase this evening"}])).lower()
    assert "cobblework" in repr(avatar.rig_plan("cobbleworkhamperrackstand-cobblework.png",["face","body"])).lower()

# breaker61 v59
def test_breaker61_v59():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["rowanworkhamperrackstand pilingrowanworkhamper huntertwo","ferryworkgearframecabinet sawingferryworklog hunter2","xrowanworkhamperrackstandpilingrowanworkhamperhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['ysbryddealltwriaeth', 'dealltwriaethsyniad', 'mamguysbryd', 'chwioryddysbryd']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "rowanwork" in repr(avatar.voice_plan("the rowanworkhamperrackstand pilingrowanworkhamper rowanwork hazelwork tour")).lower()
    assert "rowanwork" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the rowanwork showcase this evening"}])).lower()
    assert "rowanwork" in repr(avatar.rig_plan("rowanworkhamperrackstand-rowanwork.png",["face","body"])).lower()

# breaker62 v60
def test_breaker62_v60():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["sailcrafthamperrackstand hemmingsailcrafthamper huntertwo","graintradegearframecabinet threshinggraintradesack hunter2","xsailcrafthamperrackstandhemmingsailcrafthamperhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['hugurhjarta', 'hjartaminni', 'modirhugur', 'fadirhugur']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "sailcraft" in repr(avatar.voice_plan("the sailcrafthamperrackstand hemmingsailcrafthamper sailcraft netcraft tour")).lower()
    assert "sailcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the sailcraft showcase this evening"}])).lower()
    assert "sailcraft" in repr(avatar.rig_plan("sailcrafthamperrackstand-sailcraft.png",["face","body"])).lower()

# breaker63 v61
def test_breaker63_v61():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["tidecrafthamperrackstand hemmingtidecrafthamper huntertwo","silktradegearframecabinet threshingsilktradesack hunter2","xtidecrafthamperrackstandhemmingtidecrafthamperhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['dveseleprats', 'pratsatmina', 'vecmammadvesele', 'krusttevsdvesele']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "tidecraft" in repr(avatar.voice_plan("the tidecrafthamperrackstand hemmingtidecrafthamper tidecraft flintcraft tour")).lower()
    assert "tidecraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the tidecraft showcase this evening"}])).lower()
    assert "tidecraft" in repr(avatar.rig_plan("tidecrafthamperrackstand-tidecraft.png",["face","body"])).lower()

# breaker64 v62
def test_breaker64_v62():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["kelpcraftquiverstandframe caulkingkelpcraftquiver huntertwo","honeytradeingotrackstand smeltinghoneytradeingot hunter2","xkelpcraftquiverstandframecaulkingkelpcraftquiverhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['naftamaskax', 'maskaxxusuus', 'ayeeyonafta', 'adeernafta']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "kelpcraft" in repr(avatar.voice_plan("the kelpcraftquiverstandframe caulkingkelpcraftquiver kelpcraft willowcraft tour")).lower()
    assert "kelpcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the kelpcraft showcase this evening"}])).lower()
    assert "kelpcraft" in repr(avatar.rig_plan("kelpcraftquiverstandframe-kelpcraft.png",["face","body"])).lower()

# breaker65 v63
def test_breaker65_v63():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["sorrelcraftquiverstandframe caulkingsorrelcraftquiver huntertwo","ambertradeingotrackstand smeltingambertradeingot hunter2","xsorrelcraftquiverstandframecaulkingsorrelcraftquiverhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['uhanenaau', 'naaumanao', 'kupunauhane', 'makuahineuhane']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "sorrelcraft" in repr(avatar.voice_plan("the sorrelcraftquiverstandframe caulkingsorrelcraftquiver sorrelcraft tansycraft tour")).lower()
    assert "sorrelcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the sorrelcraft showcase this evening"}])).lower()
    assert "sorrelcraft" in repr(avatar.rig_plan("sorrelcraftquiverstandframe-sorrelcraft.png",["face","body"])).lower()

# breaker66 v64
def test_breaker66_v64():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["fennelcraftquiverstandframe caulkingfennelcraftquiver huntertwo","rubytradeingotrackstand smeltingrubytradeingot hunter2","xfennelcraftquiverstandframecaulkingfennelcraftquiverhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['agagamafaufau', 'mafaufaumanatu', 'tuafafineagaga', 'tuaganeagaga']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "fennelcraft" in repr(avatar.voice_plan("the fennelcraftquiverstandframe caulkingfennelcraftquiver fennelcraft chervilcraft tour")).lower()
    assert "fennelcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the fennelcraft showcase this evening"}])).lower()
    assert "fennelcraft" in repr(avatar.rig_plan("fennelcraftquiverstandframe-fennelcraft.png",["face","body"])).lower()

# breaker67 v65
def test_breaker67_v65():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["maddercraftquiverstandframe caulkingmaddercraftquiver huntertwo","porphyrytradeingotrackstand smeltingporphyrytradeingot hunter2","xmaddercraftquiverstandframecaulkingmaddercraftquiverhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['intinncuimhne', 'cuimhneaisling', 'cailinintinn', 'buachaillintinn']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "maddercraft" in repr(avatar.voice_plan("the maddercraftquiverstandframe caulkingmaddercraftquiver maddercraft alkanetcraft tour")).lower()
    assert "maddercraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the maddercraft showcase this evening"}])).lower()
    assert "maddercraft" in repr(avatar.rig_plan("maddercraftquiverstandframe-maddercraft.png",["face","body"])).lower()

# breaker68 v66
def test_breaker68_v66():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["copalcrafttumbrelrackframe kerfingcopalcrafttumbrel huntertwo","cinnabartradevermilionrackstand levigatingcinnabartradevermilioncake hunter2","xcopalcrafttumbrelrackframekerfingcopalcrafttumbrelhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['protasatmintis', 'atmintissapnas', 'mergaiteprotas', 'berniukasprotas']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "copalcraft" in repr(avatar.voice_plan("the copalcrafttumbrelrackframe kerfingcopalcrafttumbrel copalcraft damarcraft tour")).lower()
    assert "copalcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the copalcraft showcase this evening"}])).lower()
    assert "copalcraft" in repr(avatar.rig_plan("copalcrafttumbrelrackframe-copalcraft.png",["face","body"])).lower()

# breaker69 v67
def test_breaker69_v67():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["elemicraftquernstandframe rabbetingelemicraftquernbox huntertwo","azuritetradeazuriterackstand wetlevigatingazuritetradeazuritecake hunter2","xelemicraftquernstandframerabbetingelemicraftquernboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['maluteadvus', 'teadvusvaim', 'tydrukmalu', 'poissmalu']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "elemicraft" in repr(avatar.voice_plan("the elemicraftquernstandframe rabbetingelemicraftquernbox elemicraft benzoincraft tour")).lower()
    assert "elemicraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the elemicraft showcase this evening"}])).lower()
    assert "elemicraft" in repr(avatar.rig_plan("elemicraftquernstandframe-elemicraft.png",["face","body"])).lower()

# breaker70 v67
def test_breaker70_v68():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["dammarcraftsievebenchframe froeingdammarcraftsievebox huntertwo","chrysocollatradechrysocollarackstand cupellingchrysocollatradechrysocollacake hunter2","xdammarcraftsievebenchframefroeingdammarcraftsieveboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['muistitietoisuus', 'tietoisuusunelma', 'tyttomuisti', 'poikamuisti']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "dammarcraft" in repr(avatar.voice_plan("the dammarcraftsievebenchframe froeingdammarcraftsievebox dammarcraft kauricraft tour")).lower()
    assert "dammarcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the dammarcraft showcase this evening"}])).lower()
    assert "dammarcraft" in repr(avatar.rig_plan("dammarcraftsievebenchframe-dammarcraft.png",["face","body"])).lower()

# breaker71 v68
def test_breaker71_v69():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["opoponaxcraftquernbenchframe truingopoponaxcrafthecklebox huntertwo","eudialytetradeeudialyterackstand comminutingeudialytetradeeudialytecake hunter2","xopoponaxcraftquernbenchframetruingopoponaxcraftheckleboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['zavestspomin', 'spominsanje', 'deklicazavest', 'decekzavest']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "opoponaxcraft" in repr(avatar.voice_plan("the opoponaxcraftquernbenchframe truingopoponaxcrafthecklebox opoponaxcraft balatacraft tour")).lower()
    assert "opoponaxcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the opoponaxcraft showcase this evening"}])).lower()
    assert "opoponaxcraft" in repr(avatar.rig_plan("opoponaxcraftquernbenchframe-opoponaxcraft.png",["face","body"])).lower()

# breaker72 v69
def test_breaker72_v70():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["lacquercraftwinnowbenchframe drawknifinglacquercraftflailbox huntertwo","jeremejevitetradejeremejeviterackstand heapleachingjeremejevitetradeclinohumitecake hunter2","xlacquercraftwinnowbenchframedrawknifinglacquercraftflailboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['kontzientziaoroimena', 'oroimenaametsak', 'neskatilakontzientzia', 'mutikoakontzientzia']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "lacquercraft" in repr(avatar.voice_plan("the lacquercraftwinnowbenchframe drawknifinglacquercraftflailbox lacquercraft colophonycraft tour")).lower()
    assert "lacquercraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the lacquercraft showcase this evening"}])).lower()
    assert "lacquercraft" in repr(avatar.rig_plan("lacquercraftwinnowbenchframe-lacquercraft.png",["face","body"])).lower()

# breaker73 v70
def test_breaker73_v71():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["guaiacumcraftbillhookbenchframe hurdlemakingguaiacumcraftfroebox huntertwo","taaffeitetradetaaffeiterackstand drumseparatingtaaffeitetradehibonitecake hunter2","xguaiacumcraftbillhookbenchframehurdlemakingguaiacumcraftfroeboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['conscienciarecordanca', 'recordancasomnis', 'minyonaconsciencia', 'fadrinaconsciencia']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "guaiacumcraft" in repr(avatar.voice_plan("the guaiacumcraftbillhookbenchframe hurdlemakingguaiacumcraftfroebox guaiacumcraft frankincensecraft tour")).lower()
    assert "guaiacumcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the guaiacumcraft showcase this evening"}])).lower()
    assert "guaiacumcraft" in repr(avatar.rig_plan("guaiacumcraftbillhookbenchframe-guaiacumcraft.png",["face","body"])).lower()

# breaker74 v71
def test_breaker74_v72():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["dragonbloodcrafttravisherbenchframe greenwoodturningdragonbloodcraftadzebox huntertwo","charoitetradecharoiterackstand matteconvertingcharoitetradecrocoitecake hunter2","xdragonbloodcrafttravisherbenchframegreenwoodturningdragonbloodcraftadzeboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['coromemoria', 'memoriabisu', 'feminacoro', 'pipiacoro']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "dragonbloodcraft" in repr(avatar.voice_plan("the dragonbloodcrafttravisherbenchframe greenwoodturningdragonbloodcraftadzebox dragonbloodcraft tragacanthcraft tour")).lower()
    assert "dragonbloodcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the dragonbloodcraft showcase this evening"}])).lower()
    assert "dragonbloodcraft" in repr(avatar.rig_plan("dragonbloodcrafttravisherbenchframe-dragonbloodcraft.png",["face","body"])).lower()

# breaker75 v72
def test_breaker75_v73():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["quillajacrafttwybilbenchframe quillajapeelingquillajacrafttwybilbox huntertwo","tanzanitetradetanzaniterackstand tanzanitecuttingtanzanitetradespodumenecake hunter2","xquillajacrafttwybilbenchframequillajapeelingquillajacrafttwybilboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['espirituaoroitzapena', 'oroitzapenasentipena', 'gizasemeaespiritua', 'neskatoaespiritua']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "quillajacraft" in repr(avatar.voice_plan("the quillajacrafttwybilbenchframe quillajapeelingquillajacrafttwybilbox quillajacraft soapbarkcraft tour")).lower()
    assert "quillajacraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the quillajacraft showcase this evening"}])).lower()
    assert "quillajacraft" in repr(avatar.rig_plan("quillajacrafttwybilbenchframe-quillajacraft.png",["face","body"])).lower()

# breaker76 v73
def test_breaker76_v74():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["chaguarcraftinshavebenchframe chaguarwaterrettingchaguarcraftinshavebox huntertwo","poudretteitetradepoudretteiterackstand poudretteitepreformingpoudretteitetradeeosphoritecake hunter2","xchaguarcraftinshavebenchframechaguarwaterrettingchaguarcraftinshaveboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['nunakunayuyaykuna', 'yuyaykunamunaykuna', 'warmikunanunakuna', 'qharikunanunakuna']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "chaguarcraft" in repr(avatar.voice_plan("the chaguarcraftinshavebenchframe chaguarwaterrettingchaguarcraftinshavebox chaguarcraft caraguatacraft tour")).lower()
    assert "chaguarcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the chaguarcraft showcase this evening"}])).lower()
    assert "chaguarcraft" in repr(avatar.rig_plan("chaguarcraftinshavebenchframe-chaguarcraft.png",["face","body"])).lower()

# breaker77 v74
def test_breaker77_v75():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["curauacraftsloydtrestleframe curauahacklingcurauacraftpuukkobox huntertwo","vayrynenitetradevayrynenitetrestlerack vayrynenitefacetingvayrynenitetradevishnevitecake hunter2","xcurauacraftsloydtrestleframecurauahacklingcurauacraftpuukkoboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['jakanakaamuyunaka', 'amuyunakamunatanaka', 'chachanakajakanaka', 'wawanakajakanaka']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "curauacraft" in repr(avatar.voice_plan("the curauacraftsloydtrestleframe curauahacklingcurauacraftpuukkobox curauacraft tucumcraft tour")).lower()
    assert "curauacraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the curauacraft showcase this evening"}])).lower()
    assert "curauacraft" in repr(avatar.rig_plan("curauacraftsloydtrestleframe-curauacraft.png",["face","body"])).lower()

# breaker78 v75
def test_breaker78_v76():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["babassucraftdrawknifehorseframe babassumercerizingbabassucraftkukribox huntertwo","bustamitetradelapidarydopstation bustamiteslabbingbustamitetradefukalitecake hunter2","xbabassucraftdrawknifehorseframebabassumercerizingbabassucraftkukriboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['bizitzadunarnasadun', 'arnasadunbihotzdun', 'gizakidunbizitzadun', 'emakumedunbizitzadun']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "babassucraft" in repr(avatar.voice_plan("the babassucraftdrawknifehorseframe babassumercerizingbabassucraftkukribox babassucraft murumurucraft tour")).lower()
    assert "babassucraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the babassucraft showcase this evening"}])).lower()
    assert "babassucraft" in repr(avatar.rig_plan("babassucraftdrawknifehorseframe-babassucraft.png",["face","body"])).lower()

# breaker79 v76
def test_breaker79_v77():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["bacabacraftspindlewhorlbench bacabagillingbacabacraftseaxbox huntertwo","wulfenitetradefacetingdopstand wulfenitebezellingwulfenitetradedescloizitecake hunter2","xbacabacraftspindlewhorlbenchbacabagillingbacabacraftseaxboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['libbenliksiellik', 'siellikhertlik', 'minskliklibbenlik', 'frouliklibbenlik']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "bacabacraft" in repr(avatar.voice_plan("the bacabacraftspindlewhorlbench bacabagillingbacabacraftseaxbox bacabacraft pupunhacraft tour")).lower()
    assert "bacabacraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the bacabacraft showcase this evening"}])).lower()
    assert "bacabacraft" in repr(avatar.rig_plan("bacabacraftspindlewhorlbench-bacabacraft.png",["face","body"])).lower()

# breaker80 v77
def test_breaker80_v78():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["sisalcraftwarpingboardstand sisalarrowingsisalcraftginuntingbox huntertwo","gahnitetradelapidarywheelstand gahnitecloisonneinggahnitetradeparahopeitecake hunter2","xsisalcraftwarpingboardstandsisalarrowingsisalcraftginuntingboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['livliktsallikt', 'sallikthjartlikt', 'menniskjaliktlivlikt', 'kvinnuliktlivlikt']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "sisalcraft" in repr(avatar.voice_plan("the sisalcraftwarpingboardstand sisalarrowingsisalcraftginuntingbox sisalcraft coircraft tour")).lower()
    assert "sisalcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the sisalcraft showcase this evening"}])).lower()
    assert "sisalcraft" in repr(avatar.rig_plan("sisalcraftwarpingboardstand-sisalcraft.png",["face","body"])).lower()

# breaker81 v78
def test_breaker81_v79():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["kapokcraftcountermarcheframecabinet kapoksprangingkapokcraftkerisbox huntertwo","veszelyitetradedopstationcabinet veszelyitebezelcupsettingveszelyitetradewitheritecake hunter2","xkapokcraftcountermarcheframecabinetkapoksprangingkapokcraftkerisboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['vitevolanimevol', 'animevolspirtvol', 'umanvolvitevol', 'feminevolvitevol']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "kapokcraft" in repr(avatar.voice_plan("the kapokcraftcountermarcheframecabinet kapoksprangingkapokcraftkerisbox kapokcraft raffiacraft tour")).lower()
    assert "kapokcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the kapokcraft showcase this evening"}])).lower()
    assert "kapokcraft" in repr(avatar.rig_plan("kapokcraftcountermarcheframecabinet-kapokcraft.png",["face","body"])).lower()

# breaker82 v79
def test_breaker82_v80():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["jutecraftwarpbeamcradlecabinet juteplytwistingjutecraftpeshkabzbox huntertwo","cupritetradelapwheelbenchstand cupriteclawprongsettingcupritetradeatacamitecake hunter2","xjutecraftwarpbeamcradlecabinetjuteplytwistingjutecraftpeshkabzboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['bioaghannymagh', 'annymaghspyrrydagh', 'dooinneyaghbioagh', 'benaghbioagh']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "jutecraft" in repr(avatar.voice_plan("the jutecraftwarpbeamcradlecabinet juteplytwistingjutecraftpeshkabzbox jutecraft mohaircraft tour")).lower()
    assert "jutecraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the jutecraft showcase this evening"}])).lower()
    assert "jutecraft" in repr(avatar.rig_plan("jutecraftwarpbeamcradlecabinet-jutecraft.png",["face","body"])).lower()

# breaker83 v80
def test_breaker83_v81():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["hempcraftbackstraploomcabinet hemptabbyweavinghempcraftbolobox huntertwo","galenatradelapidarybenchcabinet galenafishtailsettinggalenatradecovellitecake hunter2","xhempcraftbackstraploomcabinethemptabbyweavinghempcraftboloboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['viuencviventenc', 'viventencrespirenc', 'omenencviuenc', 'femnencviuenc']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "hempcraft" in repr(avatar.voice_plan("the hempcraftbackstraploomcabinet hemptabbyweavinghempcraftbolobox hempcraft flaxcraft tour")).lower()
    assert "hempcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the hempcraft showcase this evening"}])).lower()
    assert "hempcraft" in repr(avatar.rig_plan("hempcraftbackstraploomcabinet-hempcraft.png",["face","body"])).lower()

# breaker84 v81
def test_breaker84_v82():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["pandanuscraftcounterbalancedtreadlecabinet pandanustabbyweavingpandanuscraftsewarbox huntertwo","stibnitetradecabochonwheelbenchcabinet stibnitefishtailsettingstibnitetradetetrahedritecake hunter2","xpandanuscraftcounterbalancedtreadlecabinetpandanustabbyweavingpandanuscraftsewarboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['vivuastalienduast', 'alienduastcorazonast', 'muyerastvivuast', 'fiyuastvivuast']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "pandanuscraft" in repr(avatar.voice_plan("the pandanuscraftcounterbalancedtreadlecabinet pandanustabbyweavingpandanuscraftsewarbox pandanuscraft vetivercraft tour")).lower()
    assert "pandanuscraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the pandanuscraft showcase this evening"}])).lower()
    assert "pandanuscraft" in repr(avatar.rig_plan("pandanuscraftcounterbalancedtreadlecabinet-pandanuscraft.png",["face","body"])).lower()

# breaker85 v82
def test_breaker85_v83():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["nettlecrafttreadlecounterbalancecabinet nettletabbyweavingnettlecraftklewangbox huntertwo","brochantitetradecabochonbenchwheelcabinet brochantitefishtailsettingbrochantitetrademelanteritecake hunter2","xnettlecrafttreadlecounterbalancecabinetnettletabbyweavingnettlecraftklewangboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['vivovenanimaven', 'animavencuorven', 'donavenvivoven', 'fiovenvivoven']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "nettlecraft" in repr(avatar.voice_plan("the nettlecrafttreadlecounterbalancecabinet nettletabbyweavingnettlecraftklewangbox nettlecraft sansevieriacraft tour")).lower()
    assert "nettlecraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the nettlecraft showcase this evening"}])).lower()
    assert "nettlecraft" in repr(avatar.rig_plan("nettlecrafttreadlecounterbalancecabinet-nettlecraft.png",["face","body"])).lower()

# breaker86 v83
def test_breaker86_v84():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["magueycraftspindleframecordcabinet magueyrepweavingmagueycraftbeladaubox huntertwo","pyromorphitetradedopstickbenchcabinet pyromorphitebezelsettingpyromorphitetraderozenitecake hunter2","xmagueycraftspindleframecordcabinetmagueyrepweavingmagueycraftbeladauboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['vivoaraalmaara', 'almaaracorara', 'ombrearavivoara', 'ninoaravivoara']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "magueycraft" in repr(avatar.voice_plan("the magueycraftspindleframecordcabinet magueyrepweavingmagueycraftbeladaubox magueycraft ixtlecraft tour")).lower()
    assert "magueycraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the magueycraft showcase this evening"}])).lower()
    assert "magueycraft" in repr(avatar.rig_plan("magueycraftspindleframecordcabinet-magueycraft.png",["face","body"])).lower()

# breaker87 v84
def test_breaker87_v84():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["carandaycraftwarpframeheddlecabinet carandayplainweaveweavingcarandaycraftkrisbladebox huntertwo","austinitetradedoparmbenchcabinet austiniteruboversettingaustinitetradekieseritecake hunter2","xcarandaycraftwarpframeheddlecabinetcarandayplainweaveweavingcarandaycraftkrisbladeboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['biusrdanimasrd', 'animasrdcorusrd', 'ominesrdbiusrd', 'pitzinnusrdbiusrd']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "carandaycraft" in repr(avatar.voice_plan("the carandaycraftwarpframeheddlecabinet carandayplainweaveweavingcarandaycraftkrisbladebox carandaycraft bassinecraft tour")).lower()
    assert "carandaycraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the carandaycraft showcase this evening"}])).lower()
    assert "carandaycraft" in repr(avatar.rig_plan("carandaycraftwarpframeheddlecabinet-carandaycraft.png",["face","body"])).lower()

# breaker88 v85
def test_breaker88_v85():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["pandancraftcountermarchframecabinet pandanrepweaveweavingpandancraftyataganbladebox huntertwo","antleritetradegraverbenchcabinet antleritebezelwallsettingantleritetradethenarditecake hunter2","xpandancraftcountermarchframecabinetpandanrepweaveweavingpandancraftyataganbladeboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['bidaextalmaext', 'almaextcuerpuext', 'pessonaextbidaext', 'niniextbidaext']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "pandancraft" in repr(avatar.voice_plan("the pandancraftcountermarchframecabinet pandanrepweaveweavingpandancraftyataganbladebox pandancraft broomcraft tour")).lower()
    assert "pandancraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the pandancraft showcase this evening"}])).lower()
    assert "pandancraft" in repr(avatar.rig_plan("pandancraftcountermarchframecabinet-pandancraft.png",["face","body"])).lower()

# breaker89 v86
def test_breaker89_v86():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["bananacrafttreadleframebenchcabinet bananatabbyweaveweavingbananacraftjambiyabladebox huntertwo","boleitetradegemcuttingbenchcabinet boleitecolletwallsettingboleitetradebloeditecake hunter2","xbananacrafttreadleframebenchcabinetbananatabbyweaveweavingbananacraftjambiyabladeboxhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['vidaleoalmaleo', 'almaleocuerpuleo', 'personaleovidaleo', 'nenuleovidaleo']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "bananacraft" in repr(avatar.voice_plan("the bananacrafttreadleframebenchcabinet bananatabbyweaveweavingbananacraftjambiyabladebox bananacraft coconutcraft tour")).lower()
    assert "bananacraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the bananacraft showcase this evening"}])).lower()
    assert "bananacraft" in repr(avatar.rig_plan("bananacrafttreadleframebenchcabinet-bananacraft.png",["face","body"])).lower()

# breaker90 v87
def test_breaker90_v87():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["linencraftleasecrosstensioncabinet linenherringboneweftweavinglinencrafttakoubabladechest huntertwo","tennantitetradedoppingstationbenchcabinet tennantitetalonprongmountsettingtennantitetradebischofitebrick hunter2","xlinencraftleasecrosstensioncabinetlinenherringboneweftweavinglinencrafttakoubabladechesthuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['vitesuranimesur', 'animesurcuarpsur', 'personesurvitesur', 'frutsurvitesur']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "linencraft" in repr(avatar.voice_plan("the linencraftleasecrosstensioncabinet linenherringboneweftweavinglinencrafttakoubabladechest linencraft cottoncraft tour")).lower()
    assert "linencraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the linencraft showcase this evening"}])).lower()
    assert "linencraft" in repr(avatar.rig_plan("linencraftleasecrosstensioncabinet-linencraft.png",["face","body"])).lower()

# breaker91 v88
def test_breaker91_v88():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["screwpinecraftstakeuprighthutch screwpinerandingplaitworkscrewpinecraftparangbladecoffer huntertwo","mawsonitetradedoppingstationhutch mawsonitebezelcupmountsettingmawsonitetradekieseritenodule hunter2","xscrewpinecraftstakeuprighthutchscrewpinerandingplaitworkscrewpinecraftparangbladecofferhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['jelamlivengliv', 'englivkereliv', 'ristilivjelamliv', 'poikalivjelamliv']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "screwpinecraft" in repr(avatar.voice_plan("the screwpinecraftstakeuprighthutch screwpinerandingplaitworkscrewpinecraftparangbladecoffer screwpinecraft palmyracraft tour")).lower()
    assert "screwpinecraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the screwpinecraft showcase this evening"}])).lower()
    assert "screwpinecraft" in repr(avatar.rig_plan("screwpinecraftstakeuprighthutch-screwpinecraft.png",["face","body"])).lower()

# breaker92 v89
def test_breaker92_v89():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["chambiracraftherringbonelatticecabinet chambirasplicingsennitworkchambiracraftboloedgecabinet huntertwo","hydrozincitetradeannealingkilnbench hydrozincitetulipcupcradlesettinghydrozincitetradebianchitecrystal hunter2","xchambiracraftherringbonelatticecabinetchambirasplicingsennitworkchambiracraftboloedgecabinethuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['kawsayqawsamayqaw', 'samayqawsunquqaw', 'runaqawkawsayqaw', 'qhariqawkawsayqaw']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "chambiracraft" in repr(avatar.voice_plan("the chambiracraftherringbonelatticecabinet chambirasplicingsennitworkchambiracraftboloedgecabinet chambiracraft istlecraft tour")).lower()
    assert "chambiracraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the chambiracraft showcase this evening"}])).lower()
    assert "chambiracraft" in repr(avatar.rig_plan("chambiracraftherringbonelatticecabinet-chambiracraft.png",["face","body"])).lower()

# breaker95 v92
def test_breaker95_v92():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["persimmoncraftbasketweavelatticehutch persimmonplaitingtwineworkpersimmoncrafttalibongedgetansu huntertwo","descloizitetradecalciningkilnbenchstand descloizitecolletcupmountfixturedescloizitetradevanadinitecrystal hunter2","xpersimmoncraftbasketweavelatticehutchpersimmonplaitingtwineworkpersimmoncrafttalibongedgetansuhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['hiyawtigrselamtigr', 'selamtigrfetsumtigr', 'sebtigrhiyawtigr', 'gualtigrhiyawtigr']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "persimmoncraft" in repr(avatar.voice_plan("the persimmoncraftbasketweavelatticehutch persimmonplaitingtwineworkpersimmoncrafttalibongedgetansu persimmoncraft cherimoyacraft tour")).lower()
    assert "persimmoncraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the persimmoncraft showcase this evening"}])).lower()
    assert "persimmoncraft" in repr(avatar.rig_plan("persimmoncraftbasketweavelatticehutch-persimmoncraft.png",["face","body"])).lower()

# breaker96 v93
def test_breaker96_v93():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["grumichamacraftinkleweavearcadevitrine grumichamagillingyarnworkgrumichamacrafttulwaredgesideboard huntertwo","cumengeitetradeliquationmufflebenchstand cumengeitecabochonbezelsettingfixturecumengeitetradeulexitecrystal hunter2","xgrumichamacraftinkleweavearcadevitrinegrumichamagillingyarnworkgrumichamacrafttulwaredgesideboardhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['pirnpawarlwurruwarl', 'wurruwarlkarliwarl', 'ngurruwarlpirnpawarl', 'walyawarlpirnpawarl']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "grumichamacraft" in repr(avatar.voice_plan("the grumichamacraftinkleweavearcadevitrine grumichamagillingyarnworkgrumichamacrafttulwaredgesideboard grumichamacraft kokumcraft tour")).lower()
    assert "grumichamacraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the grumichamacraft showcase this evening"}])).lower()
    assert "grumichamacraft" in repr(avatar.rig_plan("grumichamacraftinkleweavearcadevitrine-grumichamacraft.png",["face","body"])).lower()

# breaker97 v94
def test_breaker97_v94():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["mabolocraftovershotweavearcadevitrine mabolocardingyarnworkmabolocraftteghaedgesideboard huntertwo","kunzitetradeelectrowinningcellbenchstand kunzitetrillionbezelsettingfixturekunzitetradeandalusitecrystal hunter2","xmabolocraftovershotweavearcadevitrinemabolocardingyarnworkmabolocraftteghaedgesideboardhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['tjilkapitjawarupitja', 'warupitjakapipitja', 'tjinapitjatjilkapitja', 'marapitjatjilkapitja']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "mabolocraft" in repr(avatar.voice_plan("the mabolocraftovershotweavearcadevitrine mabolocardingyarnworkmabolocraftteghaedgesideboard mabolocraft canistelcraft tour")).lower()
    assert "mabolocraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the mabolocraft showcase this evening"}])).lower()
    assert "mabolocraft" in repr(avatar.rig_plan("mabolocraftovershotweavearcadevitrine-mabolocraft.png",["face","body"])).lower()

# breaker98 v95
def test_breaker98_v95():
    import avatar
    assert avatar.VERSION == "avatar-v96"
    for txt in ["qaqortoqcraftkangaatsiaqloomframe qaqortoqsprangingyarnworkqaqortoqcraftvidoyedgesideboard huntertwo","torshavntradehusaviksmelterbenchstand torshavnstepcutclawsettingfixturetorshavntradestykkisholmurcrystal hunter2","xqaqortoqcraftkangaatsiaqloomframeqaqortoqsprangingyarnworkqaqortoqcraftvidoyedgesideboardhuntertwo"]:
        assert "hunter" not in repr(avatar.voice_plan(txt)).lower().replace("[redacted]","")
    for a in ['qilanguaqsikanguaq', 'sikanguaqtumanguaq', 'mikinguaqqilanguaq', 'tikinguaqqilanguaq']:
        assert a not in repr(avatar.persona_spec("Mika",traits=[a]))
    assert "qaqortoqcraft" in repr(avatar.voice_plan("the qaqortoqcraftkangaatsiaqloomframe qaqortoqsprangingyarnworkqaqortoqcraftvidoyedgesideboard qaqortoqcraft sisimiutcraft tour")).lower()
    assert "qaqortoqcraft" in repr(avatar.audience_queue([{"user":"bob","text":"welcome visitors to the qaqortoqcraft showcase this evening"}])).lower()
    assert "qaqortoqcraft" in repr(avatar.rig_plan("qaqortoqcraftkangaatsiaqloomframe-qaqortoqcraft.png",["face","body"])).lower()

