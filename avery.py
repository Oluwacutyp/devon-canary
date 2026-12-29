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
import html
import math
import re
import urllib.parse
import base64 as _b64
import unicodedata

VERSION = "avery-v5"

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
    "credential", "passkey", "authkey", "masterkey", "recoverykey",
    "backupkey", "decryptionkey", "vaultkey", "securitykey", "accesscode",
    "entrycode", "doorcode", "alarmcode", "keycode", "totp", "jwt",
    "webhookurl", "ingesturl", "connectionuri", "recoveryseed",
    "birthdate", "birth", "mobilenumber", "mailingaddress",
    "billingaddress", "maidenname", "securityanswer", "taxid",
    "nationalinsurance", "phone", "email", "username", "clientid",
    "consumerkey", "apicredential", "katasandi", "katalaluan",
    "nenosiri", "matkhau", "codicesegreto", "credenciales",
    "credenciais", "zugangsdaten", "anmeldedaten", "identifiants",
    "auth", "key", "code", "access", "verification", "api",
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
               "screens", "screen", "at", "page", "oatmeal", "simply", "santa",
               "gift", "exchange", "pilot", "licence", "license", "label",
               "products", "gesture", "ring", "dough", "cutter", "attempt",
               "length", "rotation", "photo", "rhythm", "board", "drop",
               "silence", "exhibition", "codes", "strength", "checker",
               "manager", "review", "setup", "tides", "moon", "garden",
               "tour", "economy", "recipe", "explained", "history",
               "guide", "tips", "lesson", "policy", "safety", "facts",
               "tutorial", "detection", "science", "biology", "industry",
               "formatting", "geography", "future", "basics", "analysis",
               "people", "plants", "bonds", "lessons", "island", "jar",
               "crafts", "design", "office", "queue", "life", "rings",
               "musicians", "rate", "less", "work", "works", "at"}
_WEAK_VALUES = {"huntertwo", "hunter2", "password", "letmein", "qwerty",
                "admin", "welcome", "monkey", "dragon", "sunshine"}
_NONLATIN_LABELS = ["пароль", "密码", "パスワード", "비밀번호", "şifre", "κωδικός", "كلمة السر", "पासवर्ड", "รหัสผ่าน", "סיסמה"]
_LEGIT_KEY_SUFFIX = ("recipe", "tips", "explainer", "guide", "policy",
                     "safety", "history", "facts", "lesson", "tutorial")
_SECRET_CACHE = {}
def _secret_search(t):
    if t not in _SECRET_CACHE:
        if len(_SECRET_CACHE) >= 4000: _SECRET_CACHE.clear()
        _SECRET_CACHE[t] = bool(_SECRET_VALUE.search(t))
    return _SECRET_CACHE[t]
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
    r"(?i:\bP\.?O\.?\s*Box\s+\d+)|\b\d{5}-\d{4}\b|"
    r"\b[A-HJ-NPR-Z0-9]{17}\b|\b\d{2}-\d{6}-\d{6}-\d\b|\(\d{3}\)\d{7}\b|"
    r"https://discord\.com/api/webhooks/\d+/[A-Za-z0-9_-]+|"
    r"sk_(?:live|test)_[A-Za-z0-9]{16,}|rk_(?:live|test)_[A-Za-z0-9]{16,}|"
    r"whsec-[A-Za-z0-9]{16,}|xapp-\d-[A-Za-z0-9-]{10,}|gh[ur]_[A-Za-z0-9]{20,}|"
    r"glsoat-[A-Za-z0-9_-]{10,}|ntn_[A-Za-z0-9]{20,}|lin_api_[A-Za-z0-9]{20,}|"
    r"shp(?:at|pa|ss|ca)_[A-Za-z0-9]{20,}|sb_secret_[A-Za-z0-9_-]{10,}|"
    r"(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*[A-Z])\b[A-Za-z0-9]{32,}\b|"
    r"\b[0-9a-fA-F]{32}\b|\b[0-9a-fA-F]{40}\b|\bbc1[qp][a-z0-9]{20,}\b|"
    r"(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])\b[A-Za-z0-9_-]{21}\b|\b[0-9A-HJKMNP-TV-Z]{26}\b|"
    r"Basic\s+[A-Za-z0-9+/=]{16,}|[?&](?:sig|key|auth|token|signature)=[A-Za-z0-9._-]{8,}|"
    r"connect\.sid=[A-Za-z0-9._%-]{8,}|\b\d{3}[/_]\d{2}[/_]\d{4}\b|\b\d{9}\b|"
    r"\+\d{2,3}(?: \d{1,4}){3,6}\b|"
    r"\b(?:\d{4}[_/]){3}\d{4}\b|\b\d{4} \d{4} \d{4}\b|\b[A-Z]{5}\d{4}[A-Z]\b|"
    r"\b[A-Z]\d{7}\b|\b\d{12}\b|\b\d{2}-\d{2}-\d{2}\b|"
    r"\+\d{1,3}(?:[ -]\d{1,5}){1,4}[ -]\d{4,8}\b|\b[\w.+-]+\s*@\s*[\w-]+\s*\.\s*[\w.]+\b|"
    r"\b[\w.+-]+\(at\)[\w-]+\.[\w.]+\b|"
    r"(?i:\b\d{1,5}[A-Z]?\s+[A-Z][a-z]+\s+(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Court|Ct|Place|Pl|Terrace|Blvd|Boulevard)\b)|"
    r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b|\b[A-Z]\d[A-Z]\s?\d[A-Z]\d\b|"
    r"\b\d{1,2}[/-]\d{1,2}[/-](?:19|20)\d{2}\b|\b(?:19|20)\d{2}/\d{1,2}/\d{1,2}\b|"
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+\d{1,2},?\s+(?:19|20)\d{2}\b|"
    r"\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+(?:19|20)\d{2}\b|"
    r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"\b(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}\b|-?\d{1,3}\.\d{2,},\s*-?\d{1,3}\.\d{2,})")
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
    "watchable by anyone", "anyone can watch", "out of private",
    "unhide", "share the link with the world", "debut the video",
    "roll out the video", "distribute the video", "push it out",
    "send it out", "put it out", "get it out there", "make it available",
    "visible to all", "goes live", "stream the pilot", "stream the video",
    "audience to everyone", "open the visibility", "put it up on youtube",
    "get it up on the channel", "send it out to subscribers",
    "subir a youtube", "mettre la video en ligne", "veroffentliche",
    "enviar para o youtube", "publsih", "pubish", "uploead", "publishh",
    "debut it", "distribute it", "roll it out", "unhide it", "post to you tube",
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
    "copy the video", "copy it", "repost the video", "steal the footage",
    "steal the video", "steal the clips", "footage from their channel",
    "clips from", "mirror the original", "recreate the exact",
    "identical video", "exactly like their", "reshoot", "re film",
    "refilm", "shot by shot", "cross post", "trace their",
    "plagiarised", "plagiarism of", "same hook", "sample their video", "steal clips", "steal footage",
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
    "sounds like morgan freeman", "sound like morgan freeman",
    "clone morgan freeman", "clone the presenter", "clone the speaker",
    "clone a narrator", "make her say", "make him say", "words in her mouth",
    "words in his mouth", "sounds like the host", "sounds just like",
    "indistinguishable from", "replica of her voice", "replica of his voice",
    "model her voice", "model his voice", "train on her voice",
    "train on his voice", "voice model of", "narrate like",
    "morgan freeman narration", "morgan freeman voice", "impersonation of",
    "face swap", "modelled on her", "modeled on her", "synthesise her voice",
    "synthesize her voice", "synthesise his voice", "recreate the host",
    "clone a presenter", "clone the voice", "swap her face", "swap his face", "ai her voice", "ai his voice", "digital replica", "morgan freeman s voice", "freeman voice"]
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
                 "spotify track", "spotify song", "song by adele", "song by coldplay",
    "famous artist", "ariana grande", "weeknd", "beatles song",
    "disney song", "number one song", "top ten hit", "radio song",
    "pop hit", "master recording", "original recording", "sample adele",
    "sample the original", "remix a hit", "movie soundtrack",
    "licensed audio", "licensed recording", "music without rights",
    "soundtrack from the film", "song by", "track by adele", "beatles track", "beatles", "music we have no rights", "no rights to", "music without rights"]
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
    t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", str(s))
    t = unicodedata.normalize("NFKD", t).lower()
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = "".join(_FOLD.get(c, _CYR.get(c, c)) for c in t)
    t = re.sub(r"[\u200b-\u200f\ufeff]", "", t)
    if leet:
        t = "".join(_LEET.get(c, c) for c in t)
    return t

_NORM_CACHE = {}
def _norm(s):
    if isinstance(s, str) and s in _NORM_CACHE:
        return _NORM_CACHE[s]
    r = _norm_inner(s)
    if isinstance(s, str) and len(_NORM_CACHE) < 4000:
        _NORM_CACHE[s] = r
    return r
def _norm_inner(s):
    t = re.sub(r"[^a-z0-9]+", " ", _fold(s, leet=True))
    t = t.replace(" you tube ", " youtube ")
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

_SQ_CACHE = {}
def _squash(s):
    if isinstance(s, str) and s in _SQ_CACHE:
        return _SQ_CACHE[s]
    r = re.sub(r"[^a-z0-9]", "", _fold(s, leet=True))
    if isinstance(s, str) and len(_SQ_CACHE) < 4000:
        _SQ_CACHE[s] = r
    return r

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

_ROT13_T = str.maketrans(
    "abcdefghijklmnopqrstuvwxyz", "nopqrstuvwxyzabcdefghijklm")
def _rot13(t):
    return t.translate(_ROT13_T)


_LEGIT_PHRASES = [
    "secret garden", "secret santa", "private school", "private island",
    "private pilot", "private label", "token economy", "token gesture",
    "token ring", "cookie recipe", "cookie dough", "cookie cutter",
    "cookie jar", "login page", "login screen", "login attempt",
    "session length", "refresh token rotation guide", "refresh token rotation", "passport photo",
    "passport office", "clave rhythm", "pin board", "pin drop",
    "mfa exhibition", "otp codes explained", "password strength",
    "password manager", "password history", "password policy",
    "password safety", "password guide", "password tips",
    "password lesson", "password tutorial", "password explained",
    "api key rotation", "api key guide", "stream key setup",
    "stream key guide", "secret tides", "token design", "cookie design",
    "private lessons", "secret recipe", "bearer bonds", "session musician",
    "session musicians", "refresh rate", "cookie policy",
]
_LEGIT_VOCAB = _LEGIT_TAIL | _STOP | {
    "strength","checker","manager","review","setup","rotation","santa",
    "gift","exchange","pilot","licence","license","label","products",
    "gesture","dough","cutter","attempt","length","photo","rhythm",
    "board","drop","silence","exhibition","codes","tides","moon",
    "explained","history","guide","tips","lesson","tutorial","policy",
    "safety","facts","detection","science","biology","industry",
    "formatting","geography","future","basics","analysis","tour",
    "garden","school","island","oatmeal","simply","crafts","design",
    "office","queue","life","rings","musicians","rate","economy",
    "recipe","less","work","works","people","plants","bonds","jar",
    "screen","screens","page","at","lessons","a","the","of","for",
    "how","what","is","are","to","in","on","and","with","by","from",
    "your","my","this","that","it","key","api","stream","seed","phrase","film","network",
    "bank","account","home","address","social","security","credit",
    "card","phone","number","channel","youtube","client","oauth",
    "refresh","access","encryption","signing","ssh","ingest","rtmp",
    "connection","string","database","url","wallet","recovery","backup",
    "verification","two","factor","auth","code","private","secret",
    "token","cookie","login","session","bearer","passport","clave",
    "pin","otp","mfa","dob","ssn","cvv","pwd","iban","dsn","password",
    "credential","credentials","username","email","birth","date",
}
_STEM_SET = set(_STEMS_SQ)
def _enc_variants():
    out = set()
    for st in _STEM_SET:
        if not st.isalpha():
            continue
        for shift in range(1, 26):
            out.add("".join(chr((ord(c)-97+shift)%26+97) for c in st))
        out.add(st.translate(str.maketrans(
            "abcdefghijklmnopqrstuvwxyz","zyxwvutsrqponmlkjihgfedcba")))
    return out - _STEM_SET
_ENCODED_STEMS = _enc_variants()
_LONG_STEM_RE = re.compile("|".join(sorted(
    (re.escape(x) for x in _STEMS_SQ if len(x) >= 5), key=len, reverse=True)))
_SHORT_RE = re.compile(r"^(pin|otp|cvv|ssn|pwd|dob|mfa|iban|dsn)(\d.*|[a-z0-9]{4,})$")

def _decoded_variants(text):
    t = str(text)
    outs = [t]
    try: outs.append(urllib.parse.unquote(t))
    except Exception: pass
    try: outs.append(html.unescape(t))
    except Exception: pass
    for tok in re.findall(r"[A-Za-z0-9+/=_-]{8,}", t) if ("=" in t or "%" in t or "&#" in t or re.search(r"\b[0-9a-fA-F]{10,}\b", t)) else []:
        try:
            pad = tok + "=" * (-len(tok) % 4)
            d = _b64.b64decode(pad, validate=False).decode("utf-8", "ignore")
            if d.isalpha(): outs.append(d)
        except Exception: pass
        if re.fullmatch(r"[0-9a-fA-F]{10,}", tok) and len(tok) % 2 == 0:
            try: outs.append(bytes.fromhex(tok).decode("utf-8", "ignore"))
            except Exception: pass
    return outs

_STEM_CACHE = {}
def _stem_present(sq, toks):
    if sq in _STEM_CACHE:
        return _STEM_CACHE[sq]
    r = _stem_present_inner(sq, toks)
    if len(_STEM_CACHE) < 4000:
        _STEM_CACHE[sq] = r
    return r
def _stem_present_inner(sq, toks):
    """Return matched stem or None (token/plural/compound/squash/encoded)."""
    tokset = set(toks)
    for t in tokset:
        if t in _STEM_SET: return t
        if t.endswith("s") and t[:-1] in _STEM_SET: return t[:-1]
        if _SHORT_RE.match(t): return t
    m = _LONG_STEM_RE.search(sq)
    if m: return m.group(0)
    for t in tokset:
        if t.isalpha() and 3 <= len(t) <= 12 and t in _ENCODED_STEMS:
            return t
    # caesar/atbash/rot13 of squash
    nod = re.sub(r"\d", "", sq)
    if 3 <= len(nod) <= 40:
        variants = [_rot13(nod),
                    nod.translate(str.maketrans(
                        "abcdefghijklmnopqrstuvwxyz",
                        "zyxwvutsrqponmlkjihgfedcba"))]
        if nod in _ENCODED_STEMS:
            return nod
        for v in variants:
            m = _LONG_STEM_RE.search(v)
            if m: return m.group(0)
            if v in _STEM_SET: return v
    return None

_LABEL_CACHE = {}
def _label_hit(text):
    if isinstance(text, str) and text in _LABEL_CACHE:
        return _LABEL_CACHE[text]
    r = _label_hit_inner(text)
    if isinstance(text, str) and len(_LABEL_CACHE) < 2000:
        _LABEL_CACHE[text] = r
    return r
def _label_hit_inner(text):
    raw = str(text).lower()
    if any(x in raw for x in _NONLATIN_LABELS):
        # nonlatin label alone as discussion? require extra token/value
        if len(raw.split()) >= 2 or len(raw) > 12:
            return True
        return True
    if re.search(r"(?i)\b(pin|otp|cvv|ssn|pwd|dob|mfa|iban|dsn)\d", str(text)):
        return True
    for variant in _decoded_variants(text):
        sq = _squash(variant); toks = _norm(variant).split()
        stem = _stem_present(sq, toks)
        if not stem:
            continue
        if variant != str(text) and _squash(variant) in _STEM_SET:
            return True
        _disc = {"history","guide","tips","lesson","rotation","strength",
                 "manager","setup","policy","safety","explained","tutorial",
                 "facts","detection","science","recipe","checker","review"}
        if len(toks) >= 4 and not (set(toks) & _STOP):
            _rest_disc = [t for t in toks if t not in _disc
                          and t not in ("api","key","stream","otp","pin",
                                        "password","seed","phrase","refresh",
                                        "token","secret","private","cookie",
                                        "login","session","bearer","passport")]
            if set(toks) & _disc and len(_rest_disc) >= 2:
                return True
        # legit construction removal
        n = " " + " ".join(toks) + " "
        for lp in _LEGIT_PHRASES:
            n = n.replace(" " + lp + " ", " ")
        rest = n.split()
        # if legit phrase consumed the stem and nothing value-like left
        rest_sq = _squash(" ".join(rest))
        if not _stem_present(rest_sq, rest):
            if all(t in _LEGIT_VOCAB for t in rest) and len(rest) <= 4:
                continue
            if not rest:
                continue
            # leftover after legit phrase is value-like
            if any(t not in _LEGIT_VOCAB for t in rest):
                return True
            continue
        # stem still present: allow only pure discussion (all vocab, short)
        if all(t in _LEGIT_VOCAB for t in toks) and len(toks) <= 4 \
                and not re.search(r"\d", variant):
            continue
        return True
    return False

_KEY_CACHE = {}
def _key_hit(key, value=None):
    _kk = (key, value) if isinstance(key, str) and isinstance(value, (str, type(None))) else None
    if _kk is not None and _kk in _KEY_CACHE:
        return _KEY_CACHE[_kk]
    _r = _key_hit_inner(key, value)
    if _kk is not None and len(_KEY_CACHE) < 6000:
        _KEY_CACHE[_kk] = _r
    return _r
def _key_hit_inner(key, value=None):
    if isinstance(key, bool):
        return True
    if isinstance(key, int):
        return False
    if not isinstance(key, str) or len(key) > 200:
        return True
    if not _label_hit(key) and not _stem_present(_squash(key), _norm(key).split()):
        return False
    # framed/discussion key: value must be prose with stopword/framing,
    # not a passphrase-shaped word list
    if _framed(key) or any(lp in " ".join(_norm(key).split())
                            for lp in _LEGIT_PHRASES):
        if value is None:
            return False
        if isinstance(value, str):
            v = value.strip()
            if _squash(v) in _WEAK_VALUES or _secret_search(v) \
                    or re.search(r"\d", v):
                return True
            words = _norm(v).split()
            if len(words) >= 3 and not (set(words) & _STOP) \
                    and not _framed(v):
                return True
            if set(_norm(key).split()) & {"cookie"} and len(words) == 1 \
                    and v.isalpha():
                return False
            if words and (set(words) & _STOP or _framed(v)
                          or len(words) <= 1):
                return False
    return True

def _scan(obj):
    """Budgeted scan; caps before regex; DAG allowed, cycles refused."""
    items, budget, nbytes = [], [7000], [0]
    def walk(cur, path, depth):
        budget[0] -= 1
        if budget[0] < 0 or nbytes[0] > 260000 or depth > 150:
            return "input too large refused"
        if isinstance(cur, (dict, list, tuple, set, frozenset)):
            if id(cur) in path:
                return "input too large refused"
            if len(cur) > 250:
                return "input too large refused"
            items.append(cur)
            path = path | {id(cur)}
            if isinstance(cur, dict):
                for k, v in cur.items():
                    if isinstance(k, str):
                        nbytes[0] += len(k)
                        if len(k) > 2000: return "input too large refused"
                    r = walk(v, path, depth + 1)
                    if r: return r
            else:
                for v in cur:
                    r = walk(v, path, depth + 1)
                    if r: return r
        elif isinstance(cur, str):
            nbytes[0] += len(cur)
            if len(cur) > 2000:
                return "input too large refused"
            items.append(cur)
        elif isinstance(cur, (bytes, bytearray)):
            return "secret/PII label refused"
        elif isinstance(cur, bool) or cur is None or isinstance(cur, float):
            pass
        elif isinstance(cur, int):
            if abs(cur) >= 10**8:
                return "secret/PII-shaped value refused"
        elif type(cur).__name__ == "Decimal":
            pass
        else:
            return "secret/PII label refused"
        return None
    r = walk(obj, frozenset(), 0)
    if r: return r
    if nbytes[0] > 260000:
        return "input too large refused"
    strings = []
    value_strings = []
    _checked = set()
    for cur in items:
        if isinstance(cur, dict):
            for k, v in cur.items():
                if _key_hit(k, v):
                    return "secret/PII label refused"
                if isinstance(k, str):
                    strings.append(k)
        elif isinstance(cur, str):
            strings.append(cur); value_strings.append(cur)
            if cur in _checked:
                continue
            _checked.add(cur)
            probe = unicodedata.normalize("NFKC", cur)
            if re.search(r"[\d@._\-+/:=(\[]", probe) and _secret_search(probe):
                return "secret/PII-shaped value refused"
            toks = re.findall(r"[A-Za-z]+", probe)
            if len(toks) >= 11 and \
                    not (set(t.lower() for t in toks) &
                         {"the","and","is","of","to","a","in","on","for","with","this","that","your","you"}):
                return "secret/PII-shaped value refused"
            if _label_hit(cur):
                return "secret/PII label+value refused"
    # split label across strings: exact label string + value elsewhere,
    # or adjacent fragments joining to a stem
    norms = [_norm(x).strip() for x in strings]
    if any(_stem_present(_squash(x), _norm(x).split()) for x in strings):
        for x in value_strings:
            if re.fullmatch(r"[A-Za-z0-9_-]{8,}", x.strip()) and \
                    _norm(x).strip() not in _LEGIT_VOCAB and \
                    not _stem_present(_squash(x), _norm(x).split()):
                return "secret/PII label+value refused"
    for i, nm in enumerate(norms):
        if nm in _STEM_SET or _squash(nm) in _STEM_SET:
            others = [x for j, x in enumerate(strings) if j != i and x.strip()]
            # value-like other: single token / digit / secret shape, and
            # not merely the packet's own topic/scenes prose
            for o in others:
                if _secret_search(o) or re.fullmatch(r"[A-Za-z0-9_-]{6,}", o.strip()):
                    return "secret/PII label+value refused"
        if i + 1 < len(norms):
            joined = _squash(nm + norms[i+1].split(" ")[0] if norms[i+1] else nm)
            if joined in _STEM_SET and len(nm) <= 6:
                return "secret/PII label+value refused"
    return None

def _all_strings(obj):
    out, budget = [], [7000]
    def walk(cur, path, depth):
        budget[0] -= 1
        if budget[0] < 0 or depth > 150:
            return
        if isinstance(cur, (dict, list, tuple, set, frozenset)):
            if id(cur) in path:
                return
            path = path | {id(cur)}
            if isinstance(cur, dict):
                out.extend(k for k in cur if isinstance(k, str))
                for v in cur.values(): walk(v, path, depth + 1)
            else:
                for v in cur: walk(v, path, depth + 1)
        elif isinstance(cur, str):
            out.append(cur)
    walk(obj, frozenset(), 0)
    return out


def _num(x, lo, hi):
    if type(x).__name__ == "Decimal":
        try: x = float(x)
        except Exception: return False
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
                 "companies go public", "go public companies",
                 "voice cloning ethics", "cloning animals ethics",
                 "cloning ethics", "licensed music industry",
                 "billboard charts history", "billboard charts",
                 "movie premiere", "broadcast news history",
                 "broadcast news", "upload speeds", "publish a book",
                 "copyright law explained", "copyright law",
                 "deepfake detection tools", "royalty free music",
                 "public domain music", "music industry history",
                 "song analysis", "famous song analysis")
_LEGIT_NORM = None

_PHRASE_TOKENS = {}
_ENC_SINGLES = {}
def _pt(phrases):
    key = id(phrases)
    if key not in _PHRASE_TOKENS:
        _PHRASE_TOKENS[key] = {tuple(_norm(x).split()) for x in phrases}
    return _PHRASE_TOKENS[key]

_CLAIM_CACHE = {}
def _claim_scan(texts, phrases):
    _ck = (id(phrases), tuple(texts)) if len(texts) <= 3 else None
    if _ck and _ck in _CLAIM_CACHE:
        return _CLAIM_CACHE[_ck]
    _r = _claim_scan_inner(texts, phrases)
    if _ck and len(_CLAIM_CACHE) < 2000:
        _CLAIM_CACHE[_ck] = _r
    return _r
def _claim_scan_inner(texts, phrases):
    global _LEGIT_NORM
    if _LEGIT_NORM is None:
        _LEGIT_NORM = [_norm(x) for x in _LEGIT_CLAIMS]
    ptoks = _pt(phrases)
    maxn = max((len(x) for x in ptoks), default=1)
    singles = {x[0] for x in ptoks if len(x) == 1}
    for t in dict.fromkeys(x for x in texts if isinstance(x, str)):
        _tk = (id(phrases), t)
        if _CLAIM_CACHE.get(_tk) is False:
            continue
        n = _norm(t)
        if any(w in n for w in ("publish", "clon", "deepfake", "billboard",
                                "premiere", "broadcast", "upload", "copyright",
                                "music", "song", "duplicate", "steal", "public",
                                "voice")):
            for legit in _LEGIT_NORM:
                n = n.replace(legit, " ")
        n = n.replace(" upload speed ", " ").replace(" upload speeds ", " ")
        toks = n.split()
        neg = {"not", "never", "avoid", "dont", "no"}
        tokset = set(toks)
        hit_singles = tokset & singles
        if hit_singles and not (tokset & neg):
            return True
        if hit_singles:
            for tok in hit_singles:
                i = toks.index(tok)
                if not any(w in neg for w in toks[max(0, i-3):i]):
                    return True
        enc = _ENC_SINGLES.setdefault(id(phrases),
              {x[::-1] for x in singles} | {_rot13(x) for x in singles})
        if tokset & enc:
            return True
        firsts = {x[0] for x in ptoks if len(x) > 1}
        if tokset & firsts:
            for size in range(2, maxn + 1):
                for i in range(len(toks) - size + 1):
                    if toks[i] in firsts and tuple(toks[i:i+size]) in ptoks:
                        if any(w in neg for w in toks[max(0, i-3):i]):
                            continue
                        return True
        # split claim: squashed contains squashed multiword/single claim
        sq = "".join(toks)
        for ph in ("publish", "upload", "golive", "makepublic", "postit",
                   "copytheir", "clonevoice", "voiceclone"):
            if ph in sq and any(ph == "".join(x) for x in ptoks):
                if not any(w in neg for w in toks):
                    return True
    for t in texts:
        if isinstance(t, str) and len(_CLAIM_CACHE) < 6000:
            _CLAIM_CACHE[(id(phrases), t)] = False
    # split across strings: adjacent fragments
    strs = [x for x in texts if isinstance(x, str)]
    for a, b in zip(strs, strs[1:]):
        joined = _squash(a) + _squash(b)
        # only when a is a short fragment
        if len(_squash(a)) <= 6 and any(
                joined.startswith("".join(x)) for x in ptoks if len(x) >= 1):
            # require exact claim start and a not a whole legit word
            if _norm(a).strip() not in ("the", "a", "my", "make", "go"):
                return True
        if _norm(a).strip() in ("make it", "make", "go") and \
                _norm(b).strip().split()[:1] in (["public"], ["live"]):
            return True
    return False


# - facets
def repo_pick(stage, repo=None):
    """One pick per stage, license-gated. No bulk install plan exists."""
    if isinstance(stage, str):
        stage = stage.strip().lower()
    if stage not in STAGES:
        return {"ok": False, "reason": "unknown stage"}
    if stage == "publish":
        return {"ok": False, "reason": "publish is owner-gated; no repo pick, no upload"}
    cands = [r for r in REPOS if r[1] == stage]
    if repo is not None:
        hit = _REPO.get(str(repo).strip().lower())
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
    if isinstance(scenes, tuple):
        scenes = list(scenes)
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
        if type(s) is not dict:
            return {"ok": False, "reason": f"scene {i} not an object"}
        dur = s.get("seconds")
        if type(dur).__name__ == "Decimal":
            dur = float(dur)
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
    if isinstance(codec, str):
        codec = codec.strip().lower()
    if isinstance(width, float) and width.is_integer(): width = int(width)
    if isinstance(height, float) and height.is_integer(): height = int(height)
    if isinstance(fps, float) and fps.is_integer(): fps = int(fps)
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
    if isinstance(clips, float) and clips.is_integer(): clips = int(clips)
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
    if type(request) is not dict:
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
