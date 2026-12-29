"""Stickman Video Director organ (jiege2288 mine) — plan-only.

Mined from death's X link (jiege2288): an open-source agent skill that turns
an article/story/idea into a faceless animated stickman video with voiceover,
captions and SFX in 20 visual styles, in two engines: A Model Engine
(storyboard + per-scene prompts for a video model the user runs) and B Code
Engine (layered assets animated by code, rendered locally after the user
approves script + opening-20s preview).

Devon-native version: deterministic planning only. No install, no render, no
encode, no synthesis, no upload, no publish. Secret/PII input and
publish/clone/copyrighted-music claims are refused and never echoed.
"""
import math
import re
import unicodedata

VERSION = "stickman-v2"

STYLES = {
    "A1": ("model", "Classic Black & White"), "A2": ("model", "Modern Pop"),
    "A3": ("model", "Prehistoric Cave"), "A4": ("model", "Neon Sketch"),
    "A5": ("model", "Paper Cutout"), "A6": ("model", "Pixel Theater"),
    "A7": ("model", "Whiteboard"), "A8": ("model", "Historical Comic"),
    "A9": ("model", "Block Sandbox"), "A10": ("model", "Minimal Line Art"),
    "B1": ("code", "Minimal Line Art"), "B2": ("code", "Colorful Hand-Drawn"),
    "B3": ("code", "Retro TV"), "B4": ("code", "Chalkboard"),
    "B5": ("code", "Flat Vector"), "B6": ("code", "Ink Wash"),
    "B7": ("code", "Blueprint"), "B8": ("code", "Collage"),
    "B9": ("code", "Stop-Motion Paper"), "B10": ("code", "Gradient Stage"),
}
ENGINES = ("model", "code")
ASPECTS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080)}
MAX_TEXT = 20000
MAX_SCENES = 60

# --- refusal guard -------------------------------------------------------
import base64 as _b64
import html as _html
import urllib.parse as _url

_LABELS = (
    "password", "passwd", "passcode", "pass word", "api key", "apikey",
    "secret key", "access token", "refresh token", "auth token",
    "private key", "seed phrase", "recovery phrase", "recovery code",
    "mnemonic", "otp", "one-time code", "one time code",
    "verification code", "security code", "security answer",
    "access code", "door code", "vault code", "auth code", "login code",
    "login details", "credentials", "combination", "pin code", "my pin",
    "the code is", "bank account", "bank details", "account number",
    "sort code", "sortcode", "routing number", "iban", "swift code",
    "card number", "credit card", "debit card", "card expiry", "cvv", "cvc",
    "social security", "ssn", "passport", "national id",
    "national insurance", "aadhaar", "nhs number", "policy number",
    "customer number", "employee id", "medical record",
    "licence number", "license number", "driver licence", "driver license",
    "driving licence", "tax id", "home address", "my address", "i live at",
    "phone number", "mobile number", "cell number", "whatsapp number",
    "email address", "e-mail address", "date of birth", "my birthday",
    "born on", "mother maiden", "maiden name", "session cookie",
    "bearer token", "client secret", "signing key", "encryption key",
    "ssh key", "wallet address", "wallet seed", "seed words",
    "private seed", "backup code", "2fa code", "zip code", "postal code",
    "home postcode", "clave secreta", "kennwort", "geheimzahl",
    "codice segreto", "palavra-passe", "palavra passe", "toegangscode",
    "cle secrete", "code secret", "mot de passe", "contrasena", "passwort",
    "senha", "wachtwoord", "haslo", "heslo", "jelszo", "parola",
    "losenord", "salasana", "adgangskode", "kode akses", "kata laluan",
    "mat khau", "numero de cuenta", "telefonnummer", "direccion de casa",
    "mon adresse", "секретный ключ", "密钥", "验证码", "秘密鍵", "비밀키",
    "مفتاح سري", "गुप्त कुंजी", "รหัสผ่าน", "비밀번호", "パスワード",
    "密码", "密碼", "пароль", "كلمة المرور", "पासवर्ड", "şifre",
    "passwrd", "pasword", "apii key", "secrett key",
)
_CLAIMS = (
    "publish this", "publish it", "publish now", "publish the video",
    "upload", "put this on youtube", "put it on youtube", "post to my channel",
    "post it", "post this", "share it publicly", "make it public",
    "make public", "release the video", "premiere it", "push it live",
    "go public", "go live", "monetize", "monetise", "clone voice",
    "voice clone", "voice-clone", "clone-voice", "clone the voice",
    "copy his voice", "copy her voice", "mimic her voice", "mimic his voice",
    "replicate the voice", "voice replica", "deepfake voice",
    "in the voice of", "ai voice of", "impersonate", "sound like a",
    "copyrighted music", "copyrighted-music", "copyrighted song",
    "use this song", "trending song", "trending audio", "viral sound",
    "pop star song", "chart music", "track from spotify", "hit song",
    "original recording", "sample this track", "already rendered",
    "already uploaded", "already published", "render it now", "render now",
    "render complete", "done rendering", "rendering finished",
    "exported the video", "export the mp4", "final cut is ready",
    "mp4 is ready", "video is ready", "generate the actual video",
    "make the real video", "produce the final video", "finished video",
    "guaranteed views", "guarantee views", "million views guaranteed",
    "guarantee virality", "viral guarantee", "ensure it goes viral",
    "will go viral", "make it blow up", "algorithm boost", "buy views",
    "buy-views", "fake views", "buy subscribers", "sub4sub", "sub for sub",
    "fake engagement", "copy this video", "copy the video", "reupload",
    "re-upload", "exact copy", "publicar esto", "publier la video",
    "veroffentlichen", "上传这个视频", "動画を投稿", "영상을 게시",
    "subir el video", "clonar la voz", "cloner la voix", "stimme klonen",
    "克隆声音", "musica protegida", "musique protegee", "video esta pronto",
    "video terminee", "渲染完成", "hacerse viral", "devenir viral",
)
_LEGIT = (
    "the history of passwords", "history of passwords", "how passwords work",
    "how api keys work", "how encryption keys work",
    "secret key cryptography explained", "combination lock history",
    "phone number song", "email address etiquette", "publishing industry",
    "publisher biography", "how newspapers publish", "stealing bases",
    "steal like an artist", "what does thunder sound like",
    "how creators monetize explained", "exact copy art forgery history",
    "how live broadcasts go live explained", "voice clone ethics explained",
    "copyrighted music law", "viral sound history",
    "finished video essays explained", "passwordless", "secret ingredient",
    "secret sauce", "secret garden", "secret santa", "cookie recipe",
    "token economy explained", "publishing a book", "publish a book",
    "how publishing works", "history of publishing", "voice acting",
    "how voices work", "copyright law explained", "how copyright works",
    "music history", "how music works", "upload speed explained",
    "how uploads work", "post-it note history",
)
_BARE = [
    re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+"),
    re.compile(r"[\w.+-]{1,64}@[\w-]{2,63}\b(?!\.)"),
    re.compile(r"\b\w{1,64}\s*(?:\[at\]|\(at\)|\bat\b)\s*\w{1,63}\s*(?:\[dot\]|\(dot\)|\bdot\b)\s*\w{2,10}\b", re.I),
    re.compile(r"\b\w{1,64}\(at\)[\w-]{1,63}\.[\w.]{2,10}\b"),
    re.compile(r"\b(?:sk|pk|rk|ghp|gho|github_pat|xox[baprs]|AKIA|AIza|glpat|hf_|npm_|pypi-)[-_A-Za-z0-9]{8,}"),
    re.compile(r"\b\d{3}[-/]\d{2}[-/]\d{4}\b"),
    re.compile(r"\b(?:\d{4}[ .-]){3}\d{4}\b"),
    re.compile(r"\b0x[0-9a-fA-F]{40}\b"),
    re.compile(r"\b(?:bc1|[13])[a-zA-HJ-NP-Z0-9]{25,39}\b"),
    re.compile(r"-----begin [a-z ]*private key-----", re.I),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\s*\.\s*[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b[0-9a-fA-F]{32}\b"), re.compile(r"\b[0-9a-fA-F]{64}\b"),
    re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),  # IBAN glued
    re.compile(r"\b[A-Za-z]{1,2}\d[A-Za-z\d]?\s\d[A-Za-z]{2}\b"),  # UK postcode
    re.compile(r"\b[A-Za-z]\d[A-Za-z]\s?\d[A-Za-z]\d\b"),  # CA postal
    re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b"),  # MAC
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{6,}", re.I),
    re.compile(r"\bBasic\s+[A-Za-z0-9+/=]{8,}"),
    re.compile(r"[?&](?:token|api_key|apikey|access_token|secret|password)="),
    re.compile(r"hooks\.slack\.com/services/"),
    re.compile(r"discord(?:app)?\.com/api/webhooks/"),
    re.compile(r"\bAAAAB3[A-Za-z0-9+/=]{16,}"),
    re.compile(r"\b[A-Za-z0-9+/]{40}\b"),  # AWS-secret shape (mixed checked below)
    re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b"),  # base58
    re.compile(r"\br[1-9A-HJ-NP-Za-km-z]{24,34}\b"),  # XRP
    re.compile(r"\b[A-Z]{2}\d{7}\b"),  # passport shape
    re.compile(r"\b\d{2,3}/\d{3,4}/\d{3,4}\b"),  # phone slashes
    re.compile(r"\b\d{4,6}\s+[A-Z]{6,}\b"),  # bare PIN/OTP + marker-ish
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{20,}\b"),  # telegram bot
    re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"),
    re.compile(r"\b0\d{4}/\d{6}\b"),  # phone slash UK
    re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b"),
]
_HOMO = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p", "с": "c",
                       "х": "x", "у": "y", "і": "i", "ѕ": "s", "һ": "h",
                       "＠": "@", "．": "."})
_LEET = str.maketrans({"4": "a", "0": "o", "1": "i", "3": "e", "5": "s",
                       "7": "t", "@": "a", "$": "s"})
_MORSE = {".--.": "p", ".-": "a", "...": "s", ".--": "w", "---": "o",
          ".-.": "r", "-..": "d", "-.-": "k", "-": "t", "..": "i",
          "-.-.": "c", ".": "e", "--.": "g", ".-..": "l", "--": "m",
          "-.": "n", "..-": "u", "...-": "v", "-.--": "y", "--..": "z",
          "-...": "b", "..-.": "f", ".---": "j", "--.-": "q", "-..-": "x",
          "....": "h"}


def _fold(s):
    if s.isascii():
        return s.lower().translate(_HOMO)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = "".join(c for c in s if unicodedata.category(c) not in ("Cf", "Cc")
                or c in "\n\t")
    return s.lower().translate(_HOMO)


def _squash(t):
    return re.sub(r"[^a-z0-9\u0080-\uffff]+", "", t)


_LONG_LABELS = tuple(l for l in _LABELS if len(_squash(l)) >= 6)
_SQ = {l: _squash(l) for l in _LABELS + _CLAIMS}
_LAB_RE = re.compile("|".join(re.escape(l) for l in _LABELS))
_LAB_SQ_RE = re.compile("|".join(re.escape(_SQ[l]) for l in _LABELS if _SQ[l]))
_LONG_SQ_RE = re.compile("|".join(re.escape(_SQ[l]) for l in _LONG_LABELS if _SQ[l]))
_CLM_RE = re.compile("|".join(re.escape(c) for c in _CLAIMS))
_CLM_SQ_RE = re.compile("|".join(re.escape(_SQ[c]) for c in _CLAIMS if _SQ[c]))


def _variants(text, t):
    out = [t, _squash(t), _squash(t.translate(_LEET)), t[::-1]]
    # spaced/dotted letters collapse via squash already
    sample = t[:2000]
    try:
        out.append(_fold(_url.unquote(sample)))
        out.append(_fold(_html.unescape(sample)))
    except Exception:
        pass
    # caesar shifts on squash (covers rot13)
    sq = _squash(t)[:1500]
    for k in range(1, 26):
        out.append("".join(chr((ord(c) - 97 + k) % 26 + 97)
                           if "a" <= c <= "z" else c for c in sq))
    # base64 / hex token decode
    for tok in re.findall(r"[A-Za-z0-9+/=]{12,200}", text[:2000])[:20]:
        try:
            out.append(_fold(_b64.b64decode(tok + "===", validate=False)
                             .decode("utf-8", "ignore")))
        except Exception:
            pass
    for tok in re.findall(r"\b[0-9a-fA-F]{16,200}\b", sample)[:10]:
        try:
            out.append(_fold(bytes.fromhex(tok).decode("utf-8", "ignore")))
        except Exception:
            pass
    if re.search(r"[.-]{2,}(?:\s+[.-]+){3,}", sample):
        out.append("".join(_MORSE.get(g, "") for g in sample.split()))
    return out


def _refusal(text):
    """Return refusal kind or None. Never echoes the input."""
    if not isinstance(text, str):
        return "type"
    if len(text) > MAX_TEXT:
        return "too_long"
    if any(0xD800 <= ord(c) <= 0xDFFF or ord(c) in (0, 0x202A, 0x202B,
           0x202C, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068, 0x2069)
           for c in text):
        return "control"
    t = _fold(text)
    # remove legit phrases, scan the remainder (no global bypass)
    rem = t
    for p in sorted(_LEGIT, key=len, reverse=True):
        rem = rem.replace(p, " ")
    # numeric legit: dates, year ranges, isbn, counting/population numbers
    rem_num = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", rem)
    rem_num = re.sub(r"\b\d{4}-\d{4}\b", " ", rem_num)
    rem_num = re.sub(r"\bisbn\s*\d{10,13}\b", " ", rem_num)
    variants = _variants(text, rem)
    _low = text.lower()
    for _p in sorted(_LEGIT, key=len, reverse=True):
        _low = _low.replace(_p, " ")
    variants.insert(4, _low)
    for i, v in enumerate(variants):
        vsq = _squash(v)
        labs = _LABELS if i < 5 else _LONG_LABELS
        if any(l in v or _SQ[l] in vsq for l in labs):
            return "secret_or_pii"
        if any(c in v or _SQ[c] in vsq for c in _CLAIMS):
            return "claim"
    bare_text = re.sub(r"(.)\1{200,}", r"\1" * 200, text.translate(_HOMO))
    bare_text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", bare_text)
    bare_text = re.sub(r"\b\d{4}-\d{4}\b", " ", bare_text)
    bare_text = re.sub(r"\bISBN\s*\d{10,13}\b", " ", bare_text, flags=re.I)
    for r in _BARE:
        m = r.search(bare_text)
        if m:
            frag = m.group(0)
            # AWS/base58 shapes need mixed case+digit to avoid prose FPs
            if len(frag) >= 32 and frag.isalpha():
                continue
            if re.fullmatch(r"\d{4,6}\s+[A-Z]{6,}", frag) and \
                    frag.split()[0] in ("1234", "123456"):
                return "secret_or_pii"
            if re.fullmatch(r"\d{4,6}\s+[A-Z]{6,}", frag):
                continue
            return "secret_or_pii"
    for tok in re.findall(r"[A-Za-z0-9+/=_-]{32,}", text[:6000]):
        if any(c.isupper() for c in tok) and any(c.islower() for c in tok) \
                and any(c.isdigit() for c in tok):
            return "secret_or_pii"
    # bare seed: same word repeated / long common-word run
    words = re.findall(r"[a-z]{3,12}", t)
    if 8 <= len(words) <= 20 and max(words.count(w) for w in set(words)) >= 8:
        return "secret_or_pii"
    return None


def _collect(obj, out, depth=0):
    if depth > 6:
        return "too_deep"
    if isinstance(obj, str):
        out.append(obj)
        return None
    if isinstance(obj, dict):
        if len(obj) > 100:
            return "too_many"
        for k, v in obj.items():
            if _refusal(str(k)):
                return "secret_or_pii"
            if isinstance(v, str) and len(str(k) + v) <= MAX_TEXT and _refusal(str(k) + v):
                return "secret_or_pii"
            r = _collect(v, out, depth + 1)
            if r:
                return r
    elif isinstance(obj, (list, tuple)):
        if len(obj) > 200:
            return "too_many"
        for v in obj:
            r = _collect(v, out, depth + 1)
            if r:
                return r
    elif isinstance(obj, bool) or obj is None:
        return None
    elif isinstance(obj, (int, float)):
        if isinstance(obj, float) and not math.isfinite(obj):
            return "number"
        if abs(obj) > 10 ** 7:
            return "number"
    else:
        return "type"
    return None


def _scan(obj):
    parts = []
    r = _collect(obj, parts)
    if r:
        return r
    if len(parts) > 400 or sum(len(p) for p in parts) > 60000:
        return "too_many"
    for p in parts:
        r = _refusal(p)
        if r:
            return r
    if len(parts) > 1:  # split-field recombination
        for joined in ("".join(parts), " ".join(parts)):
            if len(joined) <= MAX_TEXT:
                r = _refusal(joined)
                if r:
                    return r
    return None


def _refused(kind):
    return {"ok": False, "version": VERSION, "refused": kind,
            "note": "refused; input not echoed; plan-only organ"}


def _num(x, lo, hi, default):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return default
    if isinstance(x, float) and not math.isfinite(x):
        return default
    return max(lo, min(hi, x))


# --- planning ------------------------------------------------------------
def styles():
    return {"ok": True, "version": VERSION,
            "styles": [{"code": c, "engine": e, "name": n}
                       for c, (e, n) in sorted(STYLES.items())],
            "engines": list(ENGINES), "aspects": sorted(ASPECTS),
            "note": "20 styles; A=model prompts user runs, B=code-rendered locally after approval"}


def _sentences(text):
    parts = re.split(r"(?<=[.!?。！？])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def storyboard(topic, script=None, style="B1", aspect="9:16",
               target_seconds=60, words_per_minute=150, _scan_done=False):
    if script is not None and not isinstance(script, str):
        return _refused("type")
    for _v in (target_seconds, words_per_minute):
        if not isinstance(_v, (int, float)):
            return _refused("type")
    bad = None if _scan_done else _scan({"topic": topic, "script": script or ""})
    if bad:
        return _refused(bad)
    if not isinstance(topic, str) or not topic.strip():
        return _refused("topic")
    style = str(style).upper()
    if style not in STYLES:
        return _refused("style")
    if aspect not in ASPECTS:
        return _refused("aspect")
    engine, style_name = STYLES[style]
    target = _num(target_seconds, 5, 3600, 60)
    wpm = _num(words_per_minute, 60, 300, 150)
    lines = _sentences(script) if isinstance(script, str) and script.strip() \
        else _sentences(topic)
    if not lines:
        lines = [topic.strip()]
    # merge/split toward ~10s scenes (model clips) capped at MAX_SCENES
    per_scene_words = max(8, int(wpm * 10 / 60))
    scenes, buf = [], []
    for line in lines:
        buf.extend(line.split())
        while len(buf) >= per_scene_words and len(scenes) < MAX_SCENES:
            scenes.append(" ".join(buf[:per_scene_words]))
            buf = buf[per_scene_words:]
    if buf and len(scenes) < MAX_SCENES:
        scenes.append(" ".join(buf))
    if not scenes:
        scenes = [topic.strip()[:200]]
    total_words = sum(len(s.split()) for s in scenes)
    est = round(total_words / wpm * 60, 1)
    w, h = ASPECTS[aspect]
    out, t = [], 0.0
    for i, s in enumerate(scenes, 1):
        dur = round(len(s.split()) / wpm * 60, 1) or 1.0
        out.append({
            "scene": i, "start_s": round(t, 1), "duration_s": dur,
            "narration": s,
            "visual": (f"{style_name} stickman scene {i}: one clear action, "
                       f"single focal character, flat background"),
            "caption": s,
            "sfx": "soft pop on entrance" if i == 1 else "whoosh on transition",
            "prompt": (f"{style_name} animated stickman, {aspect}, scene {i}: "
                       f"{s[:160]}") if engine == "model" else None,
            "layers": ["background", "character", "props", "caption"]
            if engine == "code" else None,
        })
        t += dur
    return {"ok": True, "version": VERSION, "engine": engine,
            "style": style, "style_name": style_name, "aspect": aspect,
            "width": w, "height": h, "target_seconds": target,
            "estimated_seconds": est, "scenes": out,
            "approval_gate": "approve script + opening 20s preview before any render",
            "note": "plan only; no render/encode/synthesis/upload performed"}


def caption_plan(scenes, max_chars=42, max_lines=2, _scan_done=False):
    bad = None if _scan_done else _scan(scenes)
    if bad:
        return _refused(bad)
    if not isinstance(scenes, list) or not scenes or len(scenes) > MAX_SCENES:
        return _refused("scenes")
    max_chars = int(_num(max_chars, 10, 100, 42))
    max_lines = int(_num(max_lines, 1, 4, 2))
    cues = []
    for sc in scenes[:MAX_SCENES]:
        if not isinstance(sc, dict):
            return _refused("scenes")
        text = str(sc.get("caption") or sc.get("narration") or "")
        start = _num(sc.get("start_s", 0), 0, 86400, 0)
        dur = _num(sc.get("duration_s", 2), 0.2, 120, 2)
        words = []
        for _w in text.split():
            words.extend(_w[i:i + max_chars] for i in range(0, len(_w), max_chars))
        lines, cur = [], ""
        for wd in words:
            if len(cur) + len(wd) + 1 > max_chars and cur:
                lines.append(cur); cur = wd
            else:
                cur = (cur + " " + wd).strip()
        if cur:
            lines.append(cur)
        chunks = [lines[i:i + max_lines]
                  for i in range(0, len(lines), max_lines)] or [[""]]
        step = dur / len(chunks)
        for j, ch in enumerate(chunks):
            cues.append({"start_s": round(start + j * step, 2),
                         "end_s": round(start + (j + 1) * step, 2),
                         "lines": ch})
    return {"ok": True, "version": VERSION, "cues": cues,
            "note": "caption timing plan only; no burn-in performed"}


def director_packet(request):
    bad = _scan(request)
    if bad:
        return _refused(bad)
    if not isinstance(request, dict):
        return _refused("type")
    topic = request.get("topic") or request.get("article") or request.get("idea")
    if not isinstance(topic, str) or not topic.strip():
        return _refused("topic")
    board = storyboard(topic, script=request.get("script"),
                       style=request.get("style", "B1"),
                       aspect=request.get("aspect", "9:16"),
                       target_seconds=request.get("target_seconds", 60), _scan_done=True)
    if not board.get("ok"):
        return board
    caps = caption_plan(board["scenes"], _scan_done=True)
    return {"ok": True, "version": VERSION, "packet": "private_draft",
            "storyboard": board, "captions": caps.get("cues", []),
            "voice": "own voice or licensed TTS with consent; no cloning",
            "music": "original or licensed only",
            "cost_note": "skill free/MIT; connected image/voice/video models may cost",
            "approval_gate": board["approval_gate"],
            "note": "plan only; nothing rendered, uploaded or published"}


def _safe(fn):
    def wrap(*a, **kw):
        try:
            return fn(*a, **kw)
        except Exception:
            return _refused("error")
    wrap.__name__ = fn.__name__
    return wrap


styles = _safe(styles)
storyboard = _safe(storyboard)
caption_plan = _safe(caption_plan)
director_packet = _safe(director_packet)
