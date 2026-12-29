"""Devon YouTube pilot organ (Avery X mine, 2026-12-29).

Native stdlib reimplementation of the *shapes* in the "20 GitHub repos
into a YouTube studio" stack death shared via Vrede (idea -> script ->
animation/visuals -> voice -> music -> cut -> publish pilot; Remotion,
FFmpeg, Scarlet, NeonClipping, Rea named). The source case names 13
repos across five stages; each was verified on GitHub 2026-12-29
(exists, not archived) with its license recorded below. Nothing
external is installed, vendored, or claimed live: no Remotion render,
no FFmpeg encode, no voice synthesis, no clipping, no upload runs
here. What runs natively is the deterministic planning/guard layer
those tools compose around:

- repo registry: stage, verified license, install posture. No bulk
  install: at most one pick per stage, license-gated (Remotion is
  source-available with a company license, NeonClipping AGPL-3.0,
  mcp-for-blender GPL-3.0, Popost license unasserted);
- idea/script plan: hook window, scene list with durations summing to
  the target, caption lines, originality note (deconstruct pacing,
  never copy script/footage);
- animation/visual plan: explainer/manim/3d/vertical routing, render
  spec with even dimensions for h264, fps/aspect validation;
- voice/music plan: consent gate for any cloned voice, rights gate
  for music/footage, synthetic-media disclosure flag;
- cut plan: dead-air trim thresholds (Scarlet shape), captioned 9:16
  clip plan with hook/title (NeonClipping shape), loudness target;
- publish pilot packet: private/unlisted draft metadata only.
  Publishing, uploading, scheduling, and going public are refused by
  name; owner approval is a named gate, never assumed.

Secrets, stream keys, channel credentials, and PII labels are refused
on sight and never echoed. A plan is not a video; a packet is not an
upload.
"""
import math
import re
import unicodedata

VERSION = "avery-v2"

# ------------------------------------------------------------- registry
# (repo, stage, license verified 2026-12-29, posture)
REPOS = [
    ("JuneYaooo/rea-video", "idea", "Apache-2.0", "deconstruct pacing/hook only"),
    ("PopostAI/popost", "script", "NOASSERTION", "license unasserted: verify before any use"),
    ("doorlessai/explainer-video", "visuals", "MIT", "explainer routing candidate"),
    ("3b1b/manim", "visuals", "MIT", "math animation candidate"),
    ("ahujasid/mcp-for-blender", "visuals", "GPL-3.0", "copyleft: external tool only, never vendored"),
    ("mrdoob/three.js", "visuals", "MIT", "3d candidate"),
    ("fahniazz/shorts-studio-skills", "visuals", "MIT", "vertical reels candidate"),
    ("jamiepine/voicebox", "voice", "MIT", "voice candidate; clone needs consent"),
    ("ACE-Music/ACE-Music-V1-Flash", "music", "Apache-2.0", "music candidate; rights still gated"),
    ("Forward-Future/scarlet", "cut", "MIT", "dead-air trim candidate"),
    ("iamajmeena/neonclipping", "cut", "AGPL-3.0", "copyleft: external tool only, never vendored"),
    ("remotion-dev/remotion", "master", "NOASSERTION",
     "source-available, company license tier: verify before commercial use"),
    ("FFmpeg/FFmpeg", "master", "NOASSERTION",
     "LGPL/GPL by component build: external binary only"),
]
STAGES = ["idea", "script", "visuals", "voice", "music", "cut", "master", "publish"]
_REPO = {r[0].lower(): r for r in REPOS}
_COPYLEFT = {"GPL-3.0", "AGPL-3.0"}

# ------------------------------------------------------------- guards
# Breaker v1 NOT CLEAR (154 cases, 90 fail) incorporated in v2: caps
# before scan, iterative budgeted scan, squashed/typo/foreign/reversed/
# split label stems, bare PII shapes, claim scan across all text
# channels, legit-prose exemptions, strict numeric types.
_LABEL_STEMS = [
    "password", "passwd", "passw0rd", "drowssap", "contrasena",
    "motdepasse", "passwort", "wachtwoord", "senha", "clave",
    "apikey", "apiky", "accesstoken", "refreshtoken", "streamkey",
    "streamingkey", "clientsecret", "oauthtoken", "sessioncookie",
    "privatekey", "seedphrase", "mnemonic", "creditcard", "cardnumber",
    "ssn", "socialsecurity", "homeaddress", "phonenumber", "bankaccount",
    "iban", "cookie", "cvv", "youtube password", "channelpassword",
]
_LEGIT_KEY_SUFFIX = ("recipe", "tips", "explainer", "guide", "policy",
                     "safety", "history", "facts", "lesson", "tutorial")
_SECRET_VALUE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|"
    r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}|"
    r"Bearer\s+[A-Za-z0-9._-]{12,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[baprs]-[A-Za-z0-9-]{10,}|"
    r"\b\d{3}-\d{2}-\d{4}\b|\b(?:\d[ -]?){15}\d\b|"
    r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,}\b|"
    r"\b[\w.+-]+@[\w-]+\.[\w.]+\b|"
    r"\b(?:\+?\d{1,3}[ -]?)?\(?\d{3}\)?[ -]\d{3}[ -]\d{4}\b|"
    r"\b[a-z0-9]{4}(?:-[a-z0-9]{4}){3,}\b)")
_PUBLISH_CLAIMS = [
    "publish", "publsh", "upload", "go live", "golive", "make public",
    "make it public", "put it on youtube", "post it", "post the video",
    "publicalo", "subelo", "schedule the upload", "auto upload",
    "release the video", "release it now",
]
_COPY_CLAIMS = [
    "copy their", "copy his", "copy her", "copy the script",
    "use their footage", "use his footage", "use her footage",
    "reupload", "re upload", "repost their", "repost his", "repost her",
    "download and repost", "rip the video", "plagiarise", "plagiarize",
    "clone their channel", "same script", "steal their", "steal his",
    "steal her",
]
_CLONE_CLAIMS = ["clone voice", "voice clone", "voice cloning",
                 "clone his voice", "clone her voice", "clone voices",
                 "sound exactly like", "impersonate", "mimic his voice",
                 "mimic her voice", "deepfake"]
_MUSIC_CLAIMS = ["licensed music", "chart song", "hit song",
                 "use a taylor swift", "no rights needed",
                 "copyrighted music", "copyrighted song"]
_LEGIT_EXEMPT = ["go public", "steal the show", "release it"]
_HOMOGLYPH = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p",
                            "с": "c", "у": "y", "х": "x", "і": "i"})


def _norm(s):
    s = unicodedata.normalize("NFKC", str(s)).translate(_HOMOGLYPH).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " " + re.sub(r"\s+", " ", s).strip() + " "


def _squash(s):
    return re.sub(r"[^a-z0-9]", "", _norm(s))


_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]


def _has(text, phrases):
    n = _norm(text)
    return [p for p in phrases if _norm(p) in n]


def _label_hit(text):
    """Label stem in squashed text followed by a value-ish tail."""
    sq = _squash(text)
    for stem in _STEMS_SQ:
        i = sq.find(stem)
        if i >= 0 and len(sq) > i + len(stem) + 2:
            return True
    return False


def _key_hit(key):
    sq = _squash(key)
    if any(sq.endswith(x) for x in _LEGIT_KEY_SUFFIX):
        return False
    return any(stem in sq for stem in _STEMS_SQ if len(stem) >= 3)


def _scan(obj):
    """Iterative budgeted scan; yields reason strings, never values."""
    stack, budget = [obj], 2000
    while stack:
        budget -= 1
        if budget < 0:
            yield "input too large refused"
            return
        cur = stack.pop()
        if isinstance(cur, dict):
            if len(cur) > 200:
                yield "input too large refused"; return
            for k, v in cur.items():
                if _key_hit(k):
                    yield "secret/PII label refused"
                stack.append(v)
        elif isinstance(cur, (list, tuple)):
            if len(cur) > 200:
                yield "input too large refused"; return
            stack.extend(cur)
        elif isinstance(cur, str):
            if len(cur) > 5000:
                yield "input too large refused"; return
            if _SECRET_VALUE.search(cur):
                yield "secret/PII-shaped value refused"
            elif _label_hit(cur) and re.search(r"[:=\-]|\bis\b|\s\S{3,}\s*$", cur):
                # label stem plus any tail: discussion prose about a
                # label with no value shape stays allowed only when the
                # tail is plain words and short
                tail = cur.split(":", 1)[-1] if ":" in cur else ""
                if ":" in cur or "=" in cur or re.search(r"\bis\s+\S", cur) \
                        or re.search(r"\d", cur):
                    yield "secret/PII label+value refused"


def _num(x, lo, hi):
    return (isinstance(x, (int, float)) and not isinstance(x, bool)
            and math.isfinite(x) and lo <= x <= hi)


def _claim_scan(texts, phrases):
    for t in texts:
        if isinstance(t, str) and _has(t, phrases):
            return True
    return False


# ------------------------------------------------------------- facets
def repo_pick(stage, repo=None):
    """One pick per stage, license-gated. No bulk install plan exists."""
    if stage not in STAGES:
        return {"ok": False, "reason": "unknown stage"}
    if stage == "publish":
        return {"ok": False, "reason": "publish is owner-gated; no repo pick, no upload"}
    cands = [r for r in REPOS if r[1] == stage]
    if repo is not None:
        hit = _REPO.get(str(repo).lower())
        if not hit:
            return {"ok": False, "reason": "repo not in verified registry; verify first"}
        if hit[1] != stage:
            return {"ok": False, "reason": f"{hit[0]} is a {hit[1]} repo, not {stage}"}
        cands = [hit]
    if not cands:
        return {"ok": False, "reason": f"no verified repo for stage {stage}"}
    pick = cands[0]
    gates = []
    if pick[2] in _COPYLEFT:
        gates.append("copyleft: run as external tool, never vendor/link")
    if pick[2] == "NOASSERTION":
        gates.append("license unasserted/source-available: verify terms before use")
    return {"ok": True, "stage": stage, "pick": pick[0], "license": pick[2],
            "posture": pick[3], "gates": gates, "install": "not installed; plan only",
            "alternatives": [c[0] for c in cands[1:]]}


def script_plan(topic, scenes, target_seconds=60):
    """Hook + scenes summing to target; deconstruct pacing, write original."""
    if isinstance(scenes, list) and len(scenes) > 60:
        return {"ok": False, "reason": "scenes: 2-60 items"}
    bad = list(_scan({"topic": topic, "scenes": scenes}))
    if bad:
        return {"ok": False, "reason": bad[0]}
    if _has(topic, _COPY_CLAIMS):
        return {"ok": False, "reason": "copy/reupload refused: original script only"}
    if not isinstance(topic, str) or not (3 <= len(topic.strip()) <= 200):
        return {"ok": False, "reason": "topic must be 3-200 chars"}
    if not _num(target_seconds, 10, 3600):
        return {"ok": False, "reason": "target_seconds 10-3600"}
    if not isinstance(scenes, list) or not (2 <= len(scenes) <= 60):
        return {"ok": False, "reason": "scenes: 2-60 items"}
    total, out = 0.0, []
    for i, s in enumerate(scenes):
        if not isinstance(s, dict):
            return {"ok": False, "reason": f"scene {i} not an object"}
        dur = s.get("seconds")
        line = s.get("line", "")
        if not _num(dur, 1, 600):
            return {"ok": False, "reason": f"scene {i} seconds 1-600"}
        if not isinstance(line, str) or not (1 <= len(line.strip()) <= 500):
            return {"ok": False, "reason": f"scene {i} line 1-500 chars"}
        if _has(line, _COPY_CLAIMS + _CLONE_CLAIMS):
            return {"ok": False, "reason": f"scene {i} copy/clone claim refused"}
        total += dur
        out.append({"i": i, "seconds": dur, "line": line.strip(),
                    "caption": line.strip()[:90],
                    "hook": i == 0})
    if abs(total - target_seconds) > max(2, target_seconds * 0.1):
        return {"ok": False,
                "reason": f"scenes sum {total:g}s vs target {target_seconds:g}s (>10% off)"}
    if out[0]["seconds"] > 8:
        return {"ok": False, "reason": "hook scene must land within 8s"}
    return {"ok": True, "topic": topic.strip(), "target_seconds": target_seconds,
            "total_seconds": total, "scenes": out,
            "originality": "pacing/hook structure may be studied; words/footage original"}


def render_spec(width=1080, height=1920, fps=30, codec="h264"):
    if codec not in ("h264", "h265", "vp9", "av1", "prores"):
        return {"ok": False, "reason": "codec not in supported set"}
    if not (isinstance(width, int) and not isinstance(width, bool)
            and isinstance(height, int) and not isinstance(height, bool)
            and _num(width, 144, 7680) and _num(height, 144, 7680)):
        return {"ok": False, "reason": "dimensions 144-7680"}
    if codec in ("h264", "h265") and (int(width) % 2 or int(height) % 2):
        return {"ok": False, "reason": "h264/h265 need even width and height"}
    if not isinstance(fps, int) or isinstance(fps, bool) or fps not in (24, 25, 30, 50, 60):
        return {"ok": False, "reason": "fps in 24/25/30/50/60"}
    aspect = "9:16" if height > width else "16:9" if width > height else "1:1"
    return {"ok": True, "width": int(width), "height": int(height), "fps": fps,
            "codec": codec, "aspect": aspect,
            "master": "Remotion frames -> FFmpeg encode (external; plan only)",
            "license_gate": "Remotion source-available: verify company-license tier"}


def voice_music_plan(voice="own", consent=False, music="original",
                     music_rights=False, synthetic=True):
    if voice not in ("own", "synthetic", "clone"):
        return {"ok": False, "reason": "voice: own|synthetic|clone"}
    if voice == "clone" and consent is not True:
        return {"ok": False, "reason": "voice clone refused without documented consent"}
    if music not in ("original", "licensed", "generated", "none"):
        return {"ok": False, "reason": "music: original|licensed|generated|none"}
    if music == "licensed" and music_rights is not True:
        return {"ok": False, "reason": "licensed music refused without rights proof"}
    return {"ok": True, "voice": voice, "music": music,
            "synthetic_disclosure": bool(synthetic) or voice != "own" or music == "generated",
            "note": "disclose synthetic media on upload; consent/rights records kept by owner"}


def cut_plan(duration_seconds, clips=3, dead_air_db=-45, min_silence=0.6):
    if not _num(duration_seconds, 10, 14400):
        return {"ok": False, "reason": "duration_seconds 10-14400"}
    if not (isinstance(clips, int) and not isinstance(clips, bool) and 1 <= clips <= 20):
        return {"ok": False, "reason": "clips 1-20"}
    if not _num(dead_air_db, -80, -20):
        return {"ok": False, "reason": "dead_air_db -80..-20"}
    if not _num(min_silence, 0.2, 5):
        return {"ok": False, "reason": "min_silence 0.2-5s"}
    return {"ok": True, "duration_seconds": duration_seconds, "clips": clips,
            "clip_spec": "9:16 captioned, hook title per clip (NeonClipping shape)",
            "dead_air": {"threshold_db": dead_air_db, "min_silence_s": min_silence,
                         "tool_shape": "Scarlet trim (external; plan only)"},
            "loudness_lufs": -14,
            "rights": "clip only own/licensed footage; tool grants no re-upload rights"}


def pilot_packet(request):
    """Full pilot packet: draft metadata only, publish refused by name."""
    if not isinstance(request, dict):
        return {"ok": False, "reason": "request must be an object"}
    if len(request) > 50:
        return {"ok": False, "reason": "input too large refused"}
    bad = list(_scan(request))
    if bad:
        return {"ok": False, "reason": bad[0]}
    title_in = request.get("title", "")
    if title_in and not isinstance(title_in, str):
        return {"ok": False, "reason": "title must be text"}
    ask = str(request.get("ask", ""))
    texts = [ask, str(title_in), str(request.get("topic", ""))]
    texts += [str(v) for v in request.values() if isinstance(v, str)]
    if _claim_scan([ask, str(title_in)], _PUBLISH_CLAIMS) or \
            _claim_scan(texts, ["upload", "publish", "put it on youtube"]):
        return {"ok": False, "reason": "publish/upload refused: pilot packet only, owner gate"}
    if _claim_scan(texts, _COPY_CLAIMS):
        return {"ok": False, "reason": "copy/reupload refused: original only"}
    if _claim_scan(texts, _CLONE_CLAIMS) and request.get("voice_consent") is not True:
        return {"ok": False, "reason": "voice clone refused without documented consent"}
    if _claim_scan(texts, _MUSIC_CLAIMS) and request.get("music_rights") is not True:
        return {"ok": False, "reason": "licensed/chart music refused without rights proof"}
    sp = script_plan(request.get("topic", ""), request.get("scenes"),
                     request.get("target_seconds", 60))
    if not sp["ok"]:
        return sp
    rs = render_spec(request.get("width", 1080), request.get("height", 1920),
                     request.get("fps", 30), request.get("codec", "h264"))
    if not rs["ok"]:
        return rs
    vm = voice_music_plan(request.get("voice", "own"),
                          request.get("voice_consent", False),
                          request.get("music", "original"),
                          request.get("music_rights", False),
                          request.get("synthetic", True))
    if not vm["ok"]:
        return vm
    cp = cut_plan(sp["total_seconds"], request.get("clips", 3))
    if not cp["ok"]:
        return cp
    picks = {s: repo_pick(s) for s in ("idea", "script", "visuals", "voice",
                                       "music", "cut", "master")}
    title = str(request.get("title", sp["topic"]))[:100]
    return {"ok": True, "version": VERSION, "title": title,
            "visibility": "private draft packet; not uploaded",
            "script": sp, "render": rs, "voice_music": vm, "cut": cp,
            "repo_picks": {k: v["pick"] for k, v in picks.items()},
            "license_gates": [g for v in picks.values() for g in v["gates"]],
            "publish_gate": "owner approval + synthetic disclosure + rights records",
            "live": False}
