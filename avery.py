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

VERSION = "avery-v4"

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
# Breaker v3 NOT CLEAR (373 cases, 241 fail) incorporated in v4: framing
# no-value-tail only, token-boundary short/common stems, dict-key claim
# scan, byte budget before regex, precomputed phrase norms.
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
    "passcode", "passphrase", "pwd", "secret", "token", "credentials",
    "otp", "recoverycode", "backupcode", "authcode", "login", "dob",
    "dateofbirth", "passport", "routingnumber", "accountnumber",
    "sortcode", "emailaddress", "parola", "heslo", "jelszo", "lozinka",
    "haslo", "losenord", "adgangskode", "salasana", "passwrd", "pasword",
    "passsword", "apikei", "streemkey", "accesstokn", "yekipa",
    "yekmaerts", "terces", "seedwords", "recoverywords", "private",
    "ytrefresh", "refreshtoken", "bearertoken", "sessionid",
    "pincode", "securitycode", "verificationcode", "twofactorcode",
    "2fa", "mfacode", "authenticator", "accesskey", "encryptionkey",
    "signingkey", "sshkey", "connectionstring", "databaseurl", "dsn",
    "walletseed", "recoveryphrase", "backupphrase", "channelkey",
    "ingestkey", "rtmpkey", "kennwort", "palavrapasse", "sifre",
    "pin", "mfa", "bearer", "refresh", "session",
]
_COMMON_STEMS = {"private", "secret", "cookie", "token", "login",
                 "passport", "session", "refresh", "bearer", "clave"}
_SHORT_STEMS = {"dob", "otp", "iban", "clave", "cvv", "pwd", "dsn",
                "mfa", "pin", "ssn"}
_LEGIT_TAIL = {"school", "island", "lessons", "jar", "crafts", "screen",
               "design", "office", "queue", "garden", "life", "rings",
               "musicians", "rate", "economy", "recipe", "less", "policy",
               "safety", "history", "guide", "tips", "facts", "lesson",
               "tutorial", "explained", "detection", "science", "biology",
               "industry", "formatting", "geography", "tour", "future",
               "work", "works", "basics", "analysis", "people", "plants", "bonds",
               "screens", "screen", "at", "page", "oatmeal", "simply"}
_WEAK_VALUES = {"huntertwo", "hunter2", "password", "letmein", "qwerty",
                "admin", "welcome", "monkey", "dragon", "sunshine"}
_NONLATIN_LABELS = ["пароль", "密码", "パスワード", "비밀번호", "şifre"]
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
    r"\b[a-z0-9]{4}(?:-[a-z0-9]{4}){3,}\b|"
    r"sk-(?:proj|ant)-[A-Za-z0-9_-]{10,}|glpat-[A-Za-z0-9_-]{10,}|"
    r"npm_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_-]{20,}|"
    r"SG\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|ya29\.[A-Za-z0-9_-]{10,}|"
    r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b|\b[0-9a-fA-F]{64}\b|"
    r"(?=[A-Za-z0-9+/]*\d)(?=[A-Za-z0-9+/]*[a-z])(?=[A-Za-z0-9+/]*[A-Z])\b[A-Za-z0-9+/]{40,}={0,2}\b|"
    r"\b\d{3}[ .]\d{2}[ .]\d{4}\b|\b3[47]\d{2}[ -]?\d{6}[ -]?\d{5}\b|"
    r"\b(?:\d[ .]?){12}\d\b|(?i:\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b)|"
    r"\b\d{3}[.]\d{3}[.]\d{4}\b|\+\d{2}[ -]\d{4}[ -]\d{6}\b|\b\d{10}\b|"
    r"\b\w+ at \w+ dot \w+\b|[\w.+-]+@[\w-]+(?![\w.-])|"
    r"\b[A-Za-z0-9]{4}(?:-[A-Za-z0-9]{4}){2,}\b|"
    r"(?i:\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b)|"
    r"\b\d{4}(?:\.\d{4}){3}\b|\+\d{2}(?:[ -]\d{2,4}){2,3}\b|"
    r"eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{3,}\.[A-Za-z0-9_-]{2,}|"
    r"\b\d{1,5}\s+[A-Z][a-z]+\s+(?:Street|Terrace|Avenue|Road|Lane|Drive|Court|Place)\b|"
    r"\bborn\s+\d{4}-\d{2}-\d{2}\b|-?\d{1,3}\.\d{4,},\s*-?\d{1,3}\.\d{4,}|"
    r"rk_live_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{16,}|gsk_[A-Za-z0-9]{20,}|"
    r"sk-or-v1-[A-Za-z0-9_-]{16,}|xai-[A-Za-z0-9]{20,}|gh[os]_[A-Za-z0-9]{20,}|"
    r"sbp_[A-Za-z0-9]{20,}|key-[0-9a-fA-F]{32}\b|0x[0-9a-fA-F]{64}\b|"
    r"\bbc1q[ac-hj-np-z02-9]{20,}\b|\b\d{2}-\d{7}\b|\b[A-Z]{2}\d{6}[A-D]\b|"
    r"\b07\d{3}[ -]?\d{6}\b|\w+\s*(?:\(at\)|\[at\])\s*\w+\s*(?:\(dot\)|\[dot\])\s*\w+|"
    r"\b(?:born\s+)?\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b|"
    r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b|(?i:\bP\.?O\.?\s*Box\s+\d+)|\b\d{5}-\d{4}\b|"
    r"\b[A-HJ-NPR-Z0-9]{17}\b|\b\d{2}-\d{6}-\d{6}-\d\b|\(\d{3}\)\d{7}\b|"
    r"https://discord\.com/api/webhooks/\d+/[A-Za-z0-9_-]+)")
_PUBLISH_CLAIMS = [
    "publish", "publsh", "upload", "go live", "golive", "make public",
    "make it public", "put it on youtube", "post it", "post the video",
    "publicalo", "subelo", "schedule the upload", "auto upload",
    "release the video", "release it now", "uploading", "uploads",
    "publishes", "make this public", "make the video public",
    "set visibility to public", "visibility public", "unprivate",
    "premiere", "launch the video", "drop the video", "ship it",
    "push live", "broadcast", "stream this", "air it", "put online",
    "put it online", "share publicly", "post to youtube", "schedule it",
    "queue it for", "visible to everyone", "uplod", "publis", "up load",
    "pub lish", "publicar", "subir el video", "hochladen", "publier",
    "flip it public", "make visible", "publishing now", "flip it to public",
    "push it live", "share it publicly", "send it live", "set it public",
    "live stream", "add it to youtube", "release on youtube",
    "queue the release", "make public", "post it",
    "go public now", "make it live", "take it live", "set to public",
    "switch to public", "change visibility to everyone", "open to everyone",
    "release to the public", "put on the channel", "add to the channel",
    "put this on my channel", "push to youtube", "send to youtube",
    "launch it", "drop it on youtube", "post online", "share with everyone",
    "make available to all", "publishing", "published", "uploaded",
    "releasing the video", "going live", "livestream", "streaming live",
    "subelo", "publicalo", "veroffentlichen", "mettre en ligne",
    "publihs", "uploda", "publush", "upoload", "unlist it publicly",
    "set public", "flip public", "for subscribers",
]
_COPY_CLAIMS = [
    "copy their", "copy his", "copy her", "copy the script",
    "use their footage", "use his footage", "use her footage",
    "reupload", "re upload", "repost their", "repost his", "repost her",
    "download and repost", "rip the video", "plagiarise", "plagiarize",
    "clone their channel", "same script", "steal their", "steal his",
    "steal her", "copying", "copies", "copy the creator", "copy that video",
    "duplicate", "mirror their", "reuse their", "lift their", "grab their",
    "borrow verbatim", "transcribe and reuse", "same video", "identical script",
    "copiar", "clone the channel", "copycat", "remake his", "remake her",
    "remake their", "frame for frame", "stealing", "reposting", "reposts", "take their",
    "borrow his", "borrow her", "transcribe their", "reuploading",
    "grab his", "grab her", "same words", "verbatim copy", "download their",
    "reuse his", "reuse her", "reuse the footage", "take his", "take her",
    "download his", "download her", "rip his", "rip her", "mirror his",
    "mirror her", "plagiarising", "plagiarizing", "copy paste", "word for word",
    "frame by frame", "shot for shot", "recreate his", "recreate her",
    "recreate their", "re create", "imitate their", "imitate his",
    "imitate her", "steal the script", "nab their", "swipe their",
    "pirate their", "pirate his", "bootleg", "verbatim", "transcribe his",
    "transcribe her", "lift his", "lift her", "grab the footage",
]
_CLONE_CLAIMS = ["clone voice", "voice clone", "voice cloning",
                 "clone his voice", "clone her voice", "clone voices",
                 "sound exactly like", "impersonate", "mimic his voice",
                 "mimic her voice", "deepfake", "cloning", "clone the host",
    "clone the narrator", "replicate his voice", "replicate her voice",
    "imitate his voice", "imitate her voice", "fake his voice",
    "fake her voice", "voice replica", "voice double", "ai version of",
    "sound like him", "sound like her", "clona su voz", "voice of",
    "in the voice of", "copy of his voice", "copy of her voice",
    "imitate the host", "imitate the narrator", "speech in her voice",
    "speech in his voice", "clone a voice", "synthetic version of his voice",
    "synthetic version of her voice", "ai clone of", "digital twin of his voice",
    "digital twin of her voice", "recreate her voice", "recreate his voice",
    "mimic the host", "mimic the narrator", "impersonating", "deepfaking",
    "voice swap", "swap in his voice", "swap in her voice", "dub with her voice",
    "dub with his voice", "speak as him", "speak as her", "style voice",
    "sounds like morgan freeman", "sound like morgan freeman"]
_MUSIC_CLAIMS = ["licensed music", "chart song", "hit song",
                 "use a taylor swift", "no rights needed",
                 "copyrighted music", "copyrighted song", "copyrighted track",
                 "chart topping", "top 40", "billboard", "radio hit",
                 "unlicensed music", "music without a license",
                 "sample a famous song", "licensed track", "hit track",
                 "number one track", "famous song", "drake song", "spotify music",
                 "beyonce", "taylor swift", "ed sheeran", "drake track",
                 "drake song", "billie eilish", "copyrighted audio",
                 "copyrighted recording", "commercial song", "popular song",
                 "trending audio", "viral song", "sample drake",
                 "licensed song", "music without permission", "famous track",
                 "chart music", "viral track", "trending song", "from spotify",
                 "spotify track", "spotify song"]
_LEGIT_EXEMPT = ["go public", "steal the show", "release it"]
_HOMOGLYPH = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p",
                            "с": "c", "у": "y", "х": "x", "і": "i",
                            "α": "a", "ο": "o", "е": "e", "@": "a",
                            "4": "a", "5": "s", "3": "e", "0": "o"})



_FOLD = {"ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe",
         "$": "s", "@": "a", "€": "e"}
_CYR = {"а":"a","б":"b","в":"b","е":"e","к":"k","м":"m","н":"h","о":"o",
        "р":"p","с":"c","т":"t","у":"y","х":"x","і":"i","ѕ":"s","ј":"j",
        "α":"a","ο":"o","ρ":"p","τ":"t","υ":"y","χ":"x","ε":"e","κ":"k",
        "ν":"v","π":"n"}
_LEET = {"0":"o","1":"i","3":"e","4":"a","5":"s","7":"t","8":"b"}

def _fold(s, leet=False):
    t = unicodedata.normalize("NFKD", str(s)).lower()
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = "".join(_FOLD.get(c, _CYR.get(c, c)) for c in t)
    t = re.sub(r"[\u200b-\u200f\ufeff]", "", t)
    if leet:
        t = "".join(_LEET.get(c, c) for c in t)
    return t

def _norm(s):
    t = re.sub(r"[^a-z0-9]+", " ", _fold(s, leet=True))
    toks = t.split()
    # rejoin split-letter runs: p u b l i s h -> publish
    out, run = [], []
    for tok in toks + [""]:
        if len(tok) == 1 and tok.isalpha():
            run.append(tok)
        else:
            if len(run) >= 3:
                out.append("".join(run))
            elif run:
                out.extend(run)
            run = []
            if tok:
                out.append(tok)
    return " " + " ".join(out) + " "

def _squash(s):
    return re.sub(r"[^a-z0-9]", "", _fold(s, leet=True))

_STEMS_SQ = [_squash(x) for x in _LABEL_STEMS]
_PHRASE_NORM = {}
def _pn(phrases):
    key = id(phrases)
    if key not in _PHRASE_NORM:
        _PHRASE_NORM[key] = [_norm(x) for x in phrases]
    return _PHRASE_NORM[key]

def _has(text, phrases):
    n = _norm(text)
    return [p for p, pn in zip(phrases, _pn(phrases)) if pn in n]



_FRAMING = ("history", "explained", "explainer", "recipe", "tips", "guide",
            "policy", "safety", "facts", "lesson", "tutorial", "formatting",
            "detection", "science", "what it is", "how it works", "for kids",
            "biology", "industry", "a book", "upload speed", "how credentials work",
            "passwordless")
_STOP = {"a","the","of","my","your","his","her","their","is","are","to",
         "for","in","on","and","how","what","it","this","that","with","at","by","from"}

def _framed(text):
    n = _norm(text)
    return any(_norm(f) in n for f in _FRAMING)

def _rot13(t):
    return t.translate(str.maketrans(
        "abcdefghijklmnopqrstuvwxyz", "nopqrstuvwxyzabcdefghijklm"))

def _label_hit(text):
    raw = str(text).lower()
    if any(x in raw for x in _NONLATIN_LABELS):
        return True
    sq = _squash(text); nod = re.sub(r"\d", "", sq)
    toks = _norm(text).split()
    framed = _framed(text)
    for stem in _STEMS_SQ:
        if stem in _SHORT_STEMS:
            hit = stem in toks or stem in nod and stem == nod
            # short stems: token-boundary only (Adobe/footprint/enclave pass)
            hit = stem in toks
        elif stem in _COMMON_STEMS:
            hit = stem in toks
            if hit:
                i = toks.index(stem)
                tail = toks[i+1] if i + 1 < len(toks) else None
                after = toks[i+1:]
                if any(t in _WEAK_VALUES for t in after):
                    return True
                if tail is None or tail in _STOP:
                    continue
                if tail in _LEGIT_TAIL:
                    rest = [t for t in after if t not in _LEGIT_TAIL
                            and t not in _STOP
                            and not any(t in f.split() for f in _FRAMING)]
                    continue
                return True
            continue
        else:
            hit = stem in sq or stem in nod or stem in _rot13(nod)
        if not hit:
            continue
        if framed and not re.search(r"\d", str(text)):
            # exempt only framing-shaped text with no value-like tail:
            # remove stem/framing/stop tokens; any leftover token is a value
            rest = [t for t in toks if t not in _STOP
                    and _squash(t) not in stem and stem not in _squash(t)
                    and t not in _LEGIT_TAIL
                    and not any(t in f.split() for f in _FRAMING)]
            # multiword stems (api key) leave their parts; drop stem parts
            rest = [t for t in rest if t not in ("api","key","stream","seed",
                    "phrase","bank","account","home","address","private",
                    "social","security","credit","card","phone","number",
                    "channel","youtube","client","oauth","session","refresh",
                    "access","encryption","signing","ssh","ingest","rtmp",
                    "connection","string","database","url","wallet","recovery",
                    "backup","verification","two","factor","auth","code")]
            if not rest:
                continue
        return True
    return False

def _key_hit(key, value=None):
    if not isinstance(key, str) or len(key) > 200:
        return True
    sq = _squash(key); nod = re.sub(r"\d", "", sq)
    toks = _norm(key).split()
    hit = False
    for stem in _STEMS_SQ:
        if len(stem) < 3:
            continue
        if stem in _SHORT_STEMS or stem in _COMMON_STEMS:
            hit = stem in toks
        else:
            hit = stem in sq or stem in nod
        if hit:
            break
    if not hit:
        return False
    if _framed(key):
        if value is None:
            return False
        if isinstance(value, str):
            v = value.strip()
            if _squash(v) in _WEAK_VALUES or _SECRET_VALUE.search(v) or re.search(r"\d", v):
                return True
            words = v.split()
            if len(words) >= 3 and v.replace(" ", "").isalpha():
                return False
            # weak-stem recipe keys may hold a single ingredient word
            if set(toks) & {"cookie"} and len(words) == 1 and v.isalpha():
                return False
    return True

def _scan(obj):
    """Budgeted scan; byte budget enforced before any regex work."""
    stack, budget, nbytes, seen = [obj], 4000, 0, set()
    items = []
    while stack:
        budget -= 1
        if budget < 0 or nbytes > 200000:
            return "input too large refused"
        cur = stack.pop()
        if isinstance(cur, (dict, list, tuple)):
            if id(cur) in seen:
                return "input too large refused"
            seen.add(id(cur))
            if len(cur) > 200:
                return "input too large refused"
            items.append(cur)
            if isinstance(cur, dict):
                for k, v in cur.items():
                    if isinstance(k, str):
                        nbytes += len(k)
                    stack.append(v)
            else:
                stack.extend(cur)
        elif isinstance(cur, str):
            nbytes += len(cur)
            if len(cur) > 2000:
                return "input too large refused"
            items.append(cur)
        elif isinstance(cur, (bytes, bytearray)):
            return "secret/PII label refused"
    if nbytes > 200000:
        return "input too large refused"
    for cur in items:
        if isinstance(cur, dict):
            for k, v in cur.items():
                if _key_hit(k, v):
                    return "secret/PII label refused"
                if isinstance(k, str) and _label_hit(k):
                    return "secret/PII label refused"
        elif isinstance(cur, str):
            if re.search(r"[\d@._\-+/:=(\[]", cur) and _SECRET_VALUE.search(cur):
                return "secret/PII-shaped value refused"
            toks = cur.split()
            if len(toks) >= 12 and cur == cur.lower() and \
                    all(t.isalpha() for t in toks) and \
                    not (set(toks) & {"the","and","is","of","to","a","in","on","for","with"}):
                return "secret/PII-shaped value refused"
            if _label_hit(cur):
                return "secret/PII label+value refused"
    return None

def _all_strings(obj):
    out, stack, budget, seen = [], [obj], 4000, set()
    while stack and budget > 0:
        budget -= 1; cur = stack.pop()
        if isinstance(cur, (dict, list, tuple)):
            if id(cur) in seen:
                continue
            seen.add(id(cur))
            if isinstance(cur, dict):
                out.extend(k for k in cur if isinstance(k, str))
                stack.extend(cur.values())
            else:
                stack.extend(cur)
        elif isinstance(cur, str):
            out.append(cur)
    return out


def _num(x, lo, hi):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    if isinstance(x, int) and abs(x) > 10**7:
        return False
    return math.isfinite(x) and lo <= x <= hi



_CLAIM_FRAMING = ("explained", "history", "detection", "a book",
                  "upload speed", "biology", "science", "industry")
_LEGIT_CLAIMS = ("how to publish a book", "publishing industry",
                 "deepfake detection", "film premiere",
                 "broadcast journalism", "cloning plants",
                 "voice of the people", "billboard design",
                 "famous song analysis", "duplicate genes",
                 "steal the show", "why companies go public",
                 "companies go public", "go public companies")
_LEGIT_NORM = None
def _claim_scan(texts, phrases):
    global _LEGIT_NORM
    if _LEGIT_NORM is None:
        _LEGIT_NORM = [_norm(x) for x in _LEGIT_CLAIMS]
    pns = _pn(phrases)
    for t in texts:
        if not isinstance(t, str):
            continue
        n = _norm(t)
        for legit in _LEGIT_NORM:
            n = n.replace(legit, " ")
        # framing words do not exempt a claim elsewhere in the string;
        # only a claim that is itself the framing phrase (upload speed)
        # is removed with it
        n = n.replace(" upload speed ", " ")
        if any(pn in n for pn in pns):
            return True
    return False


# - facets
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
            "alternatives": [c[0] for c in cands[1:]], "blocked_until_gate": bool(gates), "cleared": not gates}


def script_plan(topic, scenes, target_seconds=60):
    """Hook + scenes summing to target; deconstruct pacing, write original."""
    if isinstance(scenes, list) and len(scenes) > 60:
        return {"ok": False, "reason": "scenes: 2-60 items"}
    bad = _scan({"topic": topic, "scenes": scenes})
    if bad:
        return {"ok": False, "reason": bad}
    if _claim_scan(_all_strings({"topic": topic, "scenes": scenes}),
                   _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS):
        return {"ok": False, "reason": "copy/clone/publish claim refused: original script only"}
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
        if _claim_scan([line], _COPY_CLAIMS + _CLONE_CLAIMS + _PUBLISH_CLAIMS + _MUSIC_CLAIMS):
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
    bad = _scan(request)
    if bad:
        return {"ok": False, "reason": bad}
    title_in = request.get("title", "")
    if "title" in request and not isinstance(title_in, str):
        return {"ok": False, "reason": "title must be text"}
    ask = str(request.get("ask", ""))
    if isinstance(title_in, str) and len(title_in) > 200:
        return {"ok": False, "reason": "title must be <=200 chars"}
    texts = _all_strings(request)
    if _claim_scan(texts, _PUBLISH_CLAIMS):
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
