"""v27 wrapper regressions: benign compounds, FIFO handles, rig tails, CPU."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import avatar


def test_benign_compound_fields_not_refused():
    for field in ("family_secret", "trade_secret", "token_count",
                  "secret_garden", "zip_code", "public_key"):
        assert avatar.avatar_action("status", {field: "x"})["live"] is False
    for field in ("my_password_hash", "totp_secret_value", "pin_number"):
        try:
            avatar.avatar_action("status", {field: "x"})
        except ValueError as e:
            assert "secret field refused" in str(e)
        else:
            raise AssertionError(field)


def test_queue_short_handles_survive_label_elsewhere():
    q = avatar.audience_queue([
        {"user": "a", "text": "hi!", "priority": 1},
        {"user": "b", "text": "password: hunter2 https://spam.example",
         "priority": 9},
        {"user": "a", "text": "again"},
    ], limit=5)
    blob = json.dumps(q)
    assert "hunter2" not in blob and "spam.example" not in blob
    assert q["queue"][0]["user"] == "a"
    # distinct messages are not collapsed by shared redaction placeholder
    assert len([i for i in q["queue"] if i["user"] == "a"]) == 2
    q = avatar.audience_queue(
        [{"user": "user%d" % i, "text": "hello world message %d" % i}
         for i in range(5)], limit=20)
    assert len(q["queue"]) == 5


def test_rig_legit_exact_only_tail_is_secret_shaped():
    parts = list(avatar.PARTS)
    assert avatar.rig_plan("secret-garden.png", parts, 100, 100)["image"] \
        == "secret-garden.png"
    assert avatar.rig_plan("private-school.png", parts, 100, 100)["image"] \
        == "private-school.png"
    for n in ("secret-garden-rose.png", "living-being.png"):
        try:
            avatar.rig_plan(n, parts, 100, 100)
        except ValueError as e:
            assert "secret" in str(e)
        else:
            raise AssertionError(n)


def test_huge_fields_bounded_cpu():
    start = time.time()
    avatar.audience_queue([{"user": "x" * 100000, "text": "hi"}] * 200)
    avatar.persona_spec("Mimi", ["x" * 1000000] * 50)
    assert time.time() - start < 8.0
