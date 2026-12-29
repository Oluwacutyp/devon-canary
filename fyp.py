"""X FYP top-30 mined visual organ (fyp-v5).

Native plan/simulate/guard layer for Davo cinematic, visual skills,
frontend design, AI film, browser racing 2D/3D, Muse starter game,
YouTube motion, voice-clone consent and sculta/sculpt themes.
Nothing here renders film, clones a voice, uploads, installs or
publishes: external steps are named, never faked.
"""
import math, re, unicodedata
from datetime import date, timedelta

VERSION = "fyp-v5"
_REFUSED = {"render","clone","clone_voice","upload","publish","install",
            "go_live","export","download","train","scrape","stream","deploy",
            "delete","destroy","send","post","submit","broadcast","release","erase","wipe","remove","finetune","synthesize","impersonate","mimic"}
_ZW = dict.fromkeys(map(ord,"\u200b\u200c\u200d\ufeff\u00ad\u2060\u2061\u2062\u2063\u2064\u180e\ufe0f"),None)
_HOMO = str.maketrans({"\u0430":"a","\u0435":"e","\u043e":"o","\u0440":"p","\u0441":"c","\u0445":"x","\uff1a":":","\u3002":".","\uff0e":".","\u03b1":"a","\u03b5":"e","\u03bf":"o","\u03c1":"p","\u03c4":"t","\u0455":"s","\u0456":"i","\u0458":"j","\u03ba":"k","\u03c0":"p","\u03b9":"i","\u03bd":"n","\u03c5":"y","\u03b7":"n","\u03c7":"x","\u1d18":"p","\u1d00":"a","\u1d04":"c","\u1d07":"e","\u1d0f":"o","\u1d19":"r","\u1d1b":"t","\u1d1c":"u","\u1d20":"v","\u1d21":"w","\u1d22":"z","\u00b7":".","\u1d05":"d","\u1d0b":"k","\u1d0c":"l","\u1d0d":"m","\u1d0e":"n","\u1d10":"e","\u1d17":"u","\u1d1a":"i","\u043c":"m","\u0438":"i","\u0442":"t","\u043b":"l","\u043a":"k","\u043d":"h","\u0443":"y","\u0455":"s","\u2025":"..","\u2026":"...","\u0131":"i","\u0130":"i"})
_LEET = str.maketrans({"0":"o","1":"i","3":"e","4":"a","5":"s","7":"t","@":"a","$":"s","!":"i"})
def _norm(v):
    if v.isascii(): return v
    v = "".join(c for c in v if not (0xE0000 <= ord(c) <= 0xE007F))
    v = unicodedata.normalize("NFKC", v).translate(_ZW).translate(_HOMO)
    return "".join(c for c in unicodedata.normalize("NFKD", v)
                   if not unicodedata.combining(c))
_SECRET_TOKENS={"api","apikey","auth","authorization","bearer","cookie","cred","creds","credential","credentials","jwt","key","otp","pass","passcode","passphrase","password","passwd","pin","private","pwd","secret","session","ssh","signing","token","mnemonic","totp","ssn","dsn","pw","seed","oauth","authz","authn","hmac","mfa","verification","recovery","keystore","passwort","clave","senha","cvv","cvc","iban","csrf","xsrf","nonce","salt","hash","digest","fingerprint","wachtwoord","contrasena","geheim","segredo","passw","vault","login","psw","wallet","refresh","pswd","pem","pfx","jks","maiden","sortcode"}
_SECRET_JOINED=("secret","password","passwd","passcode","passphrase","token","apikey","accesskey","privatekey","streamkey","clientsecret","sessionid","onetimecode","credential","authorization","bearer","cookie","verificationcode","recoverycode","recoveryphrase","seedphrase","mnemonic","totp","accesscode","securityanswer","ssn","creditcard","clientid","dsn","databaseurl","backupcode","motdepasse","2fa","mfacode","cvv","cvc","iban","passportnumber","taxid","routingnumber","accountnumber","bankaccount","logincode","resetcode","sessiontoken","walletseed","driverslicense")
_LEETMAP={"a":"[a4@]","b":"[b8]","e":"[e3]","g":"[g9]","i":"[i1!]","l":"[l1]","o":"[o0]","s":"[s5$]","t":"[t7]","z":"[z2]"}
def _flex(word):
    return r"[ _.\-/:*']?".join(_LEETMAP.get(c,c) for c in word)
_STRONG=("2fa","mfacode","signingkey","sshkey","jwt","passw","passwort","motdepasse","contrasena","senha","wachtwoord","password","passwd","passphrase","passcode","verificationcode","seedphrase","recoveryphrase","recoverycode","mnemonic","apikey","accesskey","accesstoken","refreshtoken","authtoken","clientsecret","secretkey","streamkey","privatekey","authorization","sessionid","credentials","credential","onetimecode","totp","codeword","logindetails","vaultcombination","logincredentials","securityanswer","mothermaidenname","backupcode","sortcode","passportnumber","walletseed","seedphrase")
_WEAK=("pin","otp","secret","token","session","cookie","key","auth","pass","pwd","salt","seed","verification","recovery","bearer","clave","nonce","csrf","xsrf")
_KWS=r"(?:"+"|".join(_flex(w) for w in _STRONG)+r")"
_KWW=r"(?:"+"|".join(_flex(w) for w in _WEAK)+r")"
_SEP=r"\s*(?:is\s+(?:the\s+|my\s+)?|:|=|->|\||-|;|/)\s*"
_VAL=r"(?:'[^']*'|\"[^\"]*\"|\S+(?:\s+\S+)*)"
_SECRET_TEXT = re.compile(r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY-----.*"
    r"|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"
    r"|\b(?:sk|rk|pk|whsec|glpat)[-_][A-Za-z0-9_-]{8,}|\bghp_[A-Za-z0-9]{8,}|\bgithub_pat_[A-Za-z0-9_]{8,}"
    r"|\b\d{4}[ -]\d{4}[ -]\d{4}[ -]\d{4}\b|\b\d{16}\b|\b\d{4} \d{6} \d{5}\b|\b\d{13}\b|\b\d{3}[- ]\d{2}[- ]\d{4}\b|\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,}(?: ?[A-Z0-9]{1,3})?\b|\b(?:hf|npm)_[A-Za-z0-9_-]{8,}|\bxai-[A-Za-z0-9_-]{8,}|\bAIza[A-Za-z0-9_-]{10,}"
    r"|\b(?:AKIA|ASIA)[A-Z0-9]{12,}|\bgh[opusr]_[A-Za-z0-9]{8,}|\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{8,}|\bya29\.[A-Za-z0-9_-]{8,}|\bxapp-[A-Za-z0-9-]{8,}|\bdop_v1_[A-Za-z0-9]{8,}|\bpypi-[A-Za-z0-9_-]{8,}|\bSG\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}|\bshpat_[A-Za-z0-9]{8,}|\bssh-(?:rsa|ed25519)\s+[A-Za-z0-9+/=]{16,}|\bbc1q[A-Za-z0-9]{20,}|\b0x[0-9a-fA-F]{32,}|\b\d{4}(?:\.\d{4}){3}\b|\b\d{3}\.\d{2}\.\d{4}\b|\bxox[baprs]-[A-Za-z0-9-]{8,}|\b(?:live|test)_[A-Za-z0-9]{12,}|\bGOCSPX-[A-Za-z0-9_-]{8,}|\bEAAC[A-Za-z0-9]{16,}|\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b|\b[0-9a-fA-F]{40}\b|\b(?:[0-9a-f]{8}){8}\b|\b\d{4}[/_]\d{4}[/_]\d{4}[/_]\d{4}\b|\bMII[A-Za-z0-9+/=]{20,}|\bBasic\s+[A-Za-z0-9+/=]{8,}"
    r"|\S+\s+is\s+(?:(?:my|the)\s+)?(?:"+_KWS+r"|"+_KWW+r")\b.*"
    r"|\S+\s*,\s*(?:my|the)\s+(?:"+_KWS+r"|"+_KWW+r")\b.*"
    r"|\S+\s*[-=|;]\s*(?:"+_KWS+r"|"+_KWW+r")\b.*"
    r"|\S+\s*\(\s*(?:"+_KWS+r"|"+_KWW+r")\s*\)"
    r"|[\[('\" ]?(?:"+_KWS+r")[\])'\"]?(?:"+_SEP+r"|/|\s+(?!(?:manager|hygiene|policy|policies|tips|guide|help|advice|security|awareness|training|education|checklist|requirements|rules|length|strength|reuse|fatigue|less|free|based|protected|reset\s+(?:link|email|page|flow|process)|recovery\s+(?:guide|tips|help))\b))"+_VAL+r"\s*$"
    r"|[\[('\" ]?(?:"+_KWW+r")[\])'\"]?(?:"+_SEP+r")"+_VAL+r"\s*$"
    r"|[\[('\" ]?(?:"+_KWW+r")[\])'\"]?\s+(?:'[^']*'|\"[^\"]*\"|(?=\S*\d)\S+(?:\s+\S+)*)\s*$"
    r"|\A\s*(?:"+_KWW+r")\s+\S+\s*$"
    r"|\A\s*(?!(?:my|the|a|an|your|his|her|their|our)\b)(?=\S*\d)\S+\s+(?:"+_KWS+r"|"+_KWW+r")\s*$)", re.S)
_TLD=r"(?:com|net|org|io|co|xyz|invalid|example|test|local|app|dev|me|tv|info|biz|online|site|tech|ai|gg|ly|to|us|uk|de|fr|ng|edu|gov|zip|mov|onion|museum|cloud|store|shop|blog|news|world|life|live|fun|top|club|vip|pro|mobi|name|travel|audio|video|photo|today|agency|company|solutions|systems|network|digital|media|studio|design|art|music|games|zone|center|global|group|academy|school|link|click|download|stream|watch|run|page|website|space|host|press|wiki|one|email|support|services|business|marketing|finance|money|health|fitness|recipes|photos|gallery|graphics|technology|computer|software|hardware|security|protection|reviews|deals|coupons|discount|sale|rentals|properties|estate|apartments|homes|house|land|farm|garden|kitchen|fashion|beauty|salon|spa|clinic|dental|doctor|hospital|care|legal|lawyer|attorney|insurance|tax|accountant|consulting|training|courses|education|university|college|institute|foundation|charity|church|faith|love|dating|singles|social|community|forum|chat|game|play|casino|poker|bet|football|soccer|basketball|tennis|golf|racing|cars|auto|motorcycles|boats|flights|hotels|vacations|holiday|tours|tickets|events|party|wedding|baby|kids|toys|pets|dog|cat|fish|birds|flowers|florist|jewelry|diamonds|watches|shoes|clothing|boutique|vintage|antiques|auction|market|exchange|trade|investments|fund|capital|ventures|partners|holdings|enterprises|industries|international|worldwide|global|direct|express|delivery|shipping|cargo|logistics|transport|energy|solar|green|eco|organic|natural|bio|farm|food|restaurant|cafe|bar|pub|pizza|coffee|beer|wine|vodka|whiskey|internal|corp|lan|arpa|home|intranet|private|onion|ru|cn|eu|su|jp|au|ca|in|br|es|it|nl|se|pl|kr|tw|hk|sg|id|th|vn|ph|my|pk|ke|gh|eg|ir|sa|ae|il|tr|gr|pt|be|ch|at|cz|ro|ie|is|xxx|adult|porn|sex|cam|tel|aero|coop|jobs|uno|icu|buzz|fit|guru|localdomain)"
_LINK = re.compile(r"(?i)(?:[a-z][a-z0-9+.-]*\s*:\s*//\S+|(?:javascript|data|ftp|file|magnet|vbscript)\s*:\S+|www\.\S+|mailto:\S+|//[a-z0-9-]+\.[a-z]{2,}\S*|\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b|\[(?:[0-9a-f]*:){2,}[0-9a-f:]*\](?::\d+)?(?:/\S*)?|\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?:/\S*)?|\b\d{8,10}\b|\blocalhost(?::\d+)?(?:/\S*)?|\bxn--[a-z0-9-]+\.[a-z]{2,}\S*|\b[a-z][a-z0-9-]*(?:\.[a-z0-9-]+)*\."+_TLD+r"\b(?::\d+)?(?:[/?#]\S*)?|\b[a-z][a-z0-9-]*(?:\s*(?:\[\.\]|\(dot\)|\[dot\]|\{dot\})\s*[a-z0-9-]+)+(?::\d+)?(?:[/?#]\S*)?|\b[a-z0-9-]+\s+\.\s+"+_TLD+r"\b|\b[a-z0-9-]+\s+(?:dot|d0t)\s+"+_TLD+r"\b|\b[a-z0-9-]+%(?:25)*2e[a-z0-9-]+\b|\b[a-z][a-z0-9-]*/"+_TLD+r"\b|\b[a-z][a-z0-9-]*\.{2,}[a-z]{2,}\b|\b0x[0-9a-f]{6,8}\b|\b[\w.+-]+@[\w-]+\b|\b0[0-7]{10,}\b|[a-z]+\s*:\s*//\s*\S+|(?<!\w)::1\b|(?<!\w)(?=[0-9a-f:]*[a-f])(?:[0-9a-f]{0,4}:){2,}[0-9a-f]{0,4}\b)")
_HEX = re.compile(r"\A#[0-9a-fA-F]{6}\Z")
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff<>]")
_STEMS=_STRONG+_WEAK+("begin","privatekey","eyj","sk","ghp","akia","asia","xox","bearer","authorization","whsec","glpat","shpat","ssh","bc1","bci","0x","ox","hf","npm","xai","aiza","ya29","xapp","dopv1","pypi","sg","codeword","logindetails","vault","basic","gocspx","eaac","mii")
_TLDSET=set(_TLD[3:-1].split("|"))
_STEM_RE=re.compile("|".join(re.escape(w) for w in _STEMS))
_KW_RE=re.compile("|".join(re.escape(w) for w in _STRONG+_WEAK))
def _collapse_repeats(t):
    return re.sub(r"(\S{1,4}[-.:/@_])\1{6,}",r"\1[redacted] ",t)
def _secret_hit(t):
    t=_collapse_repeats(t[:800])
    squ=re.sub(r"[^a-z0-9]","",t.lower().translate(_LEET))
    if not (_STEM_RE.search(squ) or re.search(r"\d{3,}",t) or "eyJ" in t
            or re.search(r"[A-Za-z0-9_+./=-]{24,}",t)):
        return False
    if _SECRET_TEXT.search(t): return True
    return bool(re.search(r"(?i)\b(?:"+_KWS+r")\s+(?:manager|hygiene|policy|tips|guide|help|advice)\b[^\n]*\b(?=\S*\d)\S{4,}",t))
def _compact_link(t):
    t=re.sub(r"(?i)\b([a-z0-9-]+)\s+(?:dot|d0t)\s+([a-z]{2,})\b",r"\1.\2",t)
    _strong="com|net|org|io|co|xyz|app|dev|me|tv|info|biz|online|site|tech|ai|gg|ly|to|us|uk|de|fr|ng|edu|gov|zip|mov|onion|internal|corp|lan|arpa|local|example|test|invalid|museum|cloud"
    t=re.sub(r"([a-z0-9-]+)\s+\.\s*([a-z]{2,})\b",r"\1.\2",t)
    t=re.sub(r"([a-z0-9-]+)\.\s+("+_strong+r")\b",r"\1.\2",t)
    t=re.sub(r"(?i)\b(javascript|data|ftp|file|magnet|vbscript)\s*:\s*",r"\1:",t)
    t=re.sub(r"(?i)\bjava\s+script\s*:",r"javascript:",t)
    t=re.sub(r"(?i)\b((?:[a-z]\s+){2,}[a-z])\s*:\s*//",lambda m:re.sub(r"\s+","",m.group(1))+"://",t)
    t=re.sub(r"(?i)([a-z][a-z0-9+.-]*)\s*:\s*//\s*",r"\1://",t)
    return t
def _token_link(tok):
    low=tok.lower().strip("[](){}<>\"',;")
    if not low: return False
    if "://" in low or low.startswith("//") or low.startswith(("www.","mailto:","javascript:","data:","ftp:","file:","magnet:","vbscript:")):
        return True
    if re.search(r"\[(?:[0-9a-f]*:){2,}[0-9a-f:]*\]",low): return True
    if re.fullmatch(r"\d{1,4}(?:\.\d{1,3}){3}(?::\d+)?(?:/\S*)?",low): return True
    if re.fullmatch(r"127\.\d{1,3}(?::\d+)?(?:/\S*)?",low): return True
    if re.match(r"[a-z][a-z0-9+.-]*:(?:\\\\|/)[^/]",low): return True
    if re.fullmatch(r"\d{8,10}",low) or re.fullmatch(r"0[0-7]{10,}",low): return True
    if re.fullmatch(r"localhost(?::\d+)?(?:/\S*)?",low): return True
    if re.fullmatch(r"0x[0-9a-f]{6,8}",low): return True
    if re.fullmatch(r"(?=[0-9a-f:]*[a-f])(?:[0-9a-f]{0,4}:){2,}[0-9a-f]{0,4}",low): return True
    if "@" in low and re.search(r"[\w.+-]+@[\w-]+",low): return True
    if re.search(r"(?:\[\.\]|\(dot\)|\[dot\]|\{dot\})",low): return True
    if re.search(r"[a-z0-9-]+%(?:25)*2e[a-z0-9-]+",low): return True
    if re.search(r"[a-z][a-z0-9-]*/(?:"+_TLD+r")\b",low): return True
    if re.search(r"[a-z][a-z0-9-]*\.{2,}[a-z]{2,}",low): return True
    host=re.split(r"[/?#:]",low)[0]
    labels=host.split(".")
    if len(labels)>=2 and labels[-1] in _TLDSET and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+",host):
        return True
    if len(labels)>=3 and any(l in _TLDSET for l in labels[1:-1]):
        return True
    if host.startswith("xn--") and len(labels)>=2: return True
    return False
def _link_hit(t):
    t=_collapse_repeats(t[:800])
    if not any(c in t for c in ".@:/%") and "dot" not in t.lower() and "d0t" not in t.lower() and not re.search(r"\d{8,}|0x[0-9a-f]{6,}",t.lower()):
        return False
    return any(_token_link(tok) for tok in _compact_link(t).split())
def _link_sub(t):
    t=_compact_link(t)
    return re.sub(r"\S+",lambda m:"[link]" if _token_link(m.group(0)) else m.group(0),t)

THEMES = [
 ("davo_cinematic","native_plan"),("visual_skills","native_plan"),
 ("frontend_design","native_plan"),("ai_film","native_plan"),
 ("browser_racing_2d","native_sim"),("browser_racing_3d","native_plan"),
 ("muse_starter_game","native_plan"),("youtube_motion","native_plan"),
 ("voice_clone","consent_guard_external"),("sculta_sculpt","external_unverified"),
]

def fyp_status():
    return {"version": VERSION, "themes": [t for t,_ in THEMES],
            "rendered": False, "voice_cloned": False, "uploaded": False}

def _check(payload):
    if payload is None: payload = {}
    if not isinstance(payload, dict): raise ValueError("payload must be object")
    budget=[0,0]; seen=set(); strings=[]
    def walk(x, depth=0):
        budget[0]+=1
        if budget[0] > 500: raise ValueError("payload node budget exceeded")
        if isinstance(x,(dict,list)):
            if id(x) in seen: raise ValueError("shared reference refused")
            seen.add(id(x))
        if isinstance(x,str):
            budget[1]+=len(x.encode("utf-8","ignore")); strings.append(x)
        if budget[1] > 20000: raise ValueError("payload byte budget exceeded")
        if depth > 6: raise ValueError("payload too deeply nested")
        if isinstance(x, dict):
            if len(x) > 60: raise ValueError("payload too large")
            for k, v in x.items():
                if not isinstance(k, str): raise ValueError("payload keys must be strings")
                ks = _norm(k).translate(_LEET)
                budget[1]+=len(k.encode("utf-8","ignore"))
                if budget[1] > 20000: raise ValueError("payload byte budget exceeded")
                if len(ks) > 80 or len(k) > 80: raise ValueError("key too large")
                toks = re.findall(r"[a-z0-9]+", re.sub(r"(?<=[a-z])(?=[A-Z])"," ",ks).lower())
                joined = "".join(toks)
                toks=[t[:-1] if len(t)>3 and t.endswith("s") else t for t in toks]
                toks=[re.sub(r"\d+$","",t) or t for t in toks]
                joined2=re.sub(r"\d+$","",joined)
                if joined.startswith(("passwordless","sessionnotes","keyfeatures","authflow","secretarial")):
                    pass
                elif joined not in ("tokenizer","tokenizers","tokenizerconfig","tokenizersconfig","secretary","secretaries","secretarygeneral","author","authors","publickey","passwordless","sessionnotes","keyfeatures","authflow") and joined2 not in ("tokenizer","tokenizers","tokenizerconfig","tokenizersconfig","secretary","secretaries","secretarygeneral","author","authors","publickey","passwordless","sessionnotes","keyfeatures","authflow") and (joined in _SECRET_TOKENS or joined2 in _SECRET_TOKENS or set(toks) & _SECRET_TOKENS or any(j in joined or j in joined2 for j in _SECRET_JOINED+("connectionstring","cardnumber","sortcode","mothermaiden","certpem"))):
                    raise ValueError("secret field refused")
                walk(v, depth+1)
        elif isinstance(x, (tuple,set,bytes,bytearray)):
            raise ValueError("unsupported payload type")
        elif isinstance(x, list):
            if len(x) > 100: raise ValueError("list too large")
            for v in x: walk(v, depth+1)
        elif isinstance(x, str) and len(x) > 4000:
            raise ValueError("text too large")
        elif isinstance(x, int) and not isinstance(x,bool) and abs(x) > 10**15:
            raise ValueError("number too large")
        elif isinstance(x, float) and not math.isfinite(x):
            raise ValueError("non-finite number refused")
        elif not isinstance(x, (str,int,float,bool)) and x is not None:
            raise ValueError("unsupported payload type")
    walk(payload)
    if len(strings) > 1:
        indiv=[_CTRL.sub("",_norm(x)) for x in strings]
        hits=[bool(_secret_hit(i) or _link_hit(i)) for i in indiv]
        if any(hits) and any(re.search(r"[A-Za-z0-9]{3,}",x) for x,h in zip(strings,hits) if not h):
            raise ValueError("fields reassemble secret/link; refused")
        probes=[_CTRL.sub("",_norm(j)) for j in (" ".join(strings),"".join(strings))]
        def _frag(s):
            squ=re.sub(r"[^a-z0-9]","",_norm(s).lower().translate(_LEET))
            return (bool(_KW_RE.search(squ)) or s.strip()[:1] in ".@:/"
                    or re.fullmatch(r"\s*(?:dot|d0t|\.[a-z]{2,}|[a-z]{2,}\.)\s*",s.lower()) is not None
                    or len(s.strip())<=12)
        cand_all=[s for s in strings if _frag(s)]
        vals_all=[s for s in strings if re.search(r"[A-Za-z0-9]{3,}",s)]
        kw=[s for s in cand_all if _KW_RE.search(re.sub(r"[^a-z0-9]","",_norm(s).lower().translate(_LEET)))]
        bare=[s for s in kw if re.sub(r"[^a-z0-9]","",_norm(s).lower().translate(_LEET)) in _STRONG+_WEAK or s.strip().endswith((":", "="))]
        if bare and any(v not in bare and re.search(r"[A-Za-z0-9]{3,}",v) for v in vals_all):
            raise ValueError("fields reassemble secret/link; refused")
        if kw and any(v not in kw and re.search(r"(?=\S*\d)\S{4,}",v) for v in vals_all):
            raise ValueError("fields reassemble secret/link; refused")
        dotfrag=[s for s in cand_all if re.fullmatch(r"\s*(?:dot|d0t|\.[a-z]{2,}|[a-z][a-z0-9-]*\.)\s*",s.lower())]
        if dotfrag and any(v not in dotfrag and re.search(r"[a-z]{2,}",v.lower()) for v in vals_all):
            raise ValueError("fields reassemble secret/link; refused")
        cand=cand_all[:16]; vals=vals_all[:16]
        for a in cand:
            for b in vals:
                if a is not b: probes += [_CTRL.sub("",_norm(a[:120]+" "+b[:120])),_CTRL.sub("",_norm(a[:120]+b[:120])),
                                          _CTRL.sub("",_norm(b[:120]+" "+a[:120])),_CTRL.sub("",_norm(b[:120]+a[:120]))]
        for probe in dict.fromkeys(probes):
            if (_secret_hit(probe) or _link_hit(probe)) and not any(hits):
                raise ValueError("fields reassemble secret/link; refused")
    return payload

def _text(v, default="", limit=240):
    if v is None: v = default
    if not isinstance(v, str): raise ValueError("text field must be string")
    v = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))) if int(m.group(1))<0x110000 else "", v)
    v = re.sub(r"&#[xX]([0-9a-fA-F]+);", lambda m: chr(int(m.group(1),16)) if int(m.group(1),16)<0x110000 else "", v)
    v = _CTRL.sub("", _norm(v))
    v = re.sub(r"&(?:[A-Za-z][A-Za-z0-9]+|#\d+|#x[0-9a-fA-F]+);", "", v)
    v = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", v)
    v = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", v)
    v = re.sub(r"\{\{[^}]*\}\}", "", v)
    v = re.sub(r"\$\{[^}]*\}", "", v)
    v = _collapse_repeats(v[:800].rstrip())
    if _secret_hit(v):
        v2=_SECRET_TEXT.sub("[redacted]", v); v=v2 if v2!=v else "[redacted]"
    if _link_hit(v): v = _link_sub(v)
    out = " ".join(v.split())[:limit]
    if not out and default:
        d = _CTRL.sub("", _norm(default))
        return " ".join(d.split())[:limit]
    return out

def _num(v, default, lo, hi, name):
    if v is None: v = default
    if isinstance(v, bool) or not isinstance(v,(int,float)) or (isinstance(v,int) and abs(v)>10**15) or (isinstance(v,float) and not math.isfinite(v)):
        raise ValueError(name+" must be finite number")
    if not lo <= v <= hi: raise ValueError(name+" out of range")
    return float(v)

def _choice(v, default, allowed, name):
    if v is None: v = default
    if not isinstance(v, str) or not v.strip(): raise ValueError("unknown "+name)
    v = v.strip().lower().replace(" ","_").replace("-","_")
    if v not in allowed: raise ValueError("unknown "+name)
    return v

def _int(v, default, lo, hi, name):
    n=_num(v,default,lo,hi,name)
    if n != int(n): raise ValueError(name+" must be integer")
    return int(n)

def _bool(v, name):
    if v is None: return False
    if not isinstance(v, bool): raise ValueError(name+" must be boolean")
    return v

def _list_text(v, limit=12, item=120):
    if v is None: return []
    if not isinstance(v, list): raise ValueError("list field must be list")
    if len(v) > limit: raise ValueError("list too long; items are never silently dropped")
    if all(isinstance(x,str) for x in v) and len(v) > 1:
        for joined in (" ".join(v), "".join(v)):
            probe = _CTRL.sub("", _norm(joined))
            if _secret_hit(probe) or _link_hit(probe):
                raise ValueError("list items reassemble secret/link; refused")
    if any(isinstance(x,str) and len(_norm(x)) > item for x in v):
        raise ValueError("list item too long after normalization; never silently truncated")
    out=[_text(x, limit=item) for x in v]
    if any(not x for x in out): raise ValueError("list items must not be empty")
    return out

def _lum(hexv):
    rgb=[int(hexv[i:i+2],16)/255 for i in (1,3,5)]
    rgb=[c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4 for c in rgb]
    return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]

def catalog(p):
    return {"themes":[{"theme":t,"mode":m} for t,m in THEMES],
            "caution":"FYP claims are leads, not proof; verify license, cost, consent and local runnability before adopting any tool.",
            "external_named":["film renderer","voice-clone model","YouTube upload","sculta/sculpt tool"],
            "installed":False}

def cinematic_scene(p):
    dur=_num(p.get("duration_s"),8,0.5,180,"duration_s")
    fps=_num(p.get("fps"),24,12,120,"fps")
    aspect=_choice(p.get("aspect"),"16:9",{"16:9","9:16","1:1","4:5","2.39:1","1.85:1","4:3","21:9","3:2"},"aspect")
    move=_choice(p.get("camera"),"slow_push",{"static","slow_push","pan","orbit","dolly","handheld","crane","tracking","aerial","zoom","tilt"},"camera")
    shots=_list_text(p.get("shots"),8) or ["establish","subject reveal","detail","resolve"]
    seg=round(dur/len(shots),3); t=0.0; out=[]
    for i,s in enumerate(shots):
        out.append({"shot":i+1,"beat":s,"start_s":round(t,3),
                    "end_s":round(dur if i==len(shots)-1 else t+seg,3),
                    "camera":move,"easing":"ease_in_out",
                    "lighting":_text(p.get("lighting"),"motivated practical + soft key",80)})
        t+=seg
    return {"title":_text(p.get("title"),"untitled scene"),"aspect":aspect,
            "fps":fps,"duration_s":dur,"frames":math.floor(dur*fps+0.5),"shots":out,
            "rendered":False,"external_required":"renderer/editor"}

def visual_skill(p):
    fg=p.get("foreground"); fg="#111111" if fg is None else fg; bg=p.get("background"); bg="#ffffff" if bg is None else bg
    if not isinstance(fg,str) or not isinstance(bg,str): raise ValueError("colors must be #rrggbb")
    if not _HEX.match(fg) or not _HEX.match(bg): raise ValueError("colors must be #rrggbb")
    ratio=(_lum(fg)+.05)/(_lum(bg)+.05)
    if ratio<1: ratio=1/ratio
    base=_num(p.get("base_px"),16,10,32,"base_px")
    return {"foreground":fg.lower(),"background":bg.lower(),
            "contrast_ratio":math.floor(ratio*100)/100,
            "wcag_aa_normal":ratio>=4.5,"wcag_aa_large":ratio>=3,
            "type_scale_px":[round(base*r,1) for r in (0.875,1,1.25,1.563,1.953,2.441)],
            "checks":["hierarchy","spacing rhythm","motion purpose","reduced-motion","touch targets >=44px"]}

def frontend_design(p):
    accent=p.get("accent"); accent="#2563eb" if accent is None else accent
    if not isinstance(accent,str): raise ValueError("accent must be #rrggbb")
    if not _HEX.match(accent): raise ValueError("accent must be #rrggbb")
    density=_choice(p.get("density"),"comfortable",{"compact","comfortable","spacious"},"density")
    return {"product":_text(p.get("product"),"app"),
            "tokens":{"--accent":accent.lower(),"--radius":"14px",
                      "--space":"8px" if density=="compact" else "12px" if density=="comfortable" else "16px"},
            "layout":["header","hero/primary task","proof or content","action"],
            "breakpoints_px":[360,768,1100],
            "a11y":["focus visible","contrast AA","labels","keyboard path","prefers-reduced-motion"],
            "code_generated":False}

def ai_film(p):
    beats=_list_text(p.get("beats"),10) or ["hook","turn","climax","button"]
    dur=_num(p.get("duration_s"),30,3,600,"duration_s")
    return {"title":_text(p.get("title"),"untitled film"),"duration_s":dur,
            "beats":[{"n":i+1,"beat":b,"seconds":round(dur-round(dur/len(beats),2)*(len(beats)-1),2) if i==len(beats)-1 else round(dur/len(beats),2)} for i,b in enumerate(beats)],
            "continuity":["character sheet","wardrobe/prop lock","seed/settings log","rights/consent log"],
            "generated":False,"external_required":"video model + editor",
            "disclose_ai":True}

def racing_game(p):
    dim=_choice(p.get("dimension"),"2d",{"2d","3d"},"dimension")
    ticks=_int(p.get("ticks"),120,1,3600,"ticks")
    throttle=_num(p.get("throttle"),0.7,0,1,"throttle")
    steer=_num(p.get("steer"),0,-1,1,"steer")
    brake=_num(p.get("brake"),0,0,1,"brake")
    speed=0.0; dist=0.0; heading=0.0
    for _ in range(ticks):  # deterministic 60Hz arcade step
        speed=max(0.0,min(55.0,speed+(throttle*18-brake*30-4-speed*0.08)/60))
        heading=(heading+steer*min(1.0,speed/20)*1.8/60)%(2*math.pi)
        dist+=speed/60
    return {"dimension":dim,"starter":{"loop":"fixed 60Hz","input":["throttle","brake","steer"],
            "track":"closed spline, checkpoints","hud":["speed","lap","position"],
            "camera":"chase" if dim=="3d" else "top-down follow"},
            "sim":{"ticks":ticks,"speed_mps":round(speed,3),
                   "distance_m":round(dist,3),"heading_rad":(round(heading,4)%round(2*math.pi,4))},
            "built":False,"external_required":"browser canvas/WebGL shell"}

def youtube_motion(p):
    chapters=_list_text(p.get("chapters"),12) or ["hook","build","proof","result"]
    return {"title":_text(p.get("title"),"untitled video",100),
            "chapters":[{"n":i+1,"label":c} for i,c in enumerate(chapters)],
            "motion":["hook in first 3s","captions burned + SRT","pattern interrupt each chapter","end screen plan"],
            "rights_check":["music license","clip rights","voice consent","AI disclosure"],
            "uploaded":False,"external_required":"YouTube account/upload"}

def voice_clone_consent(p):
    if "subject" not in p: raise ValueError("subject required; consent is never assumed")
    subject=_choice(p.get("subject"),"",{"self","other","public_figure","minor"},"subject")
    consent=_bool(p.get("documented_consent"),"documented_consent")
    raw_scope=p.get("scope")
    if isinstance(raw_scope,list) and any(isinstance(x,str) and len(x)>60 for x in raw_scope):
        raise ValueError("scope item too long; never silently truncated")
    scope=_list_text(raw_scope,8,60)
    raw_expiry=p.get("expiry")
    if raw_expiry is not None and (not isinstance(raw_expiry,str) or len(raw_expiry)>40):
        raise ValueError("expiry must be ISO date")
    expiry=_text(raw_expiry,"",40)
    deceptive=_bool(p.get("deceptive_use"),"deceptive_use")
    def _keys(x):
        if isinstance(x,dict):
            for k,v in x.items():
                yield re.sub(r"[^a-z0-9]","",_norm(k).lower().translate(_LEET)), v
                yield from _keys(v)
        elif isinstance(x,list):
            for v in x: yield from _keys(v)
    def _truthy(v):
        if isinstance(v,(list,dict)): return any(_truthy(x) for x in (v.values() if isinstance(v,dict) else v))
        if isinstance(v,str):
            s=re.sub(r"[^a-z ]","",_norm(v).lower()).strip()
            if s in ("false","no","0","none","not revoked","never revoked","no revocation","not withdrawn","not denied","active","valid","granted","approved"): return False
            if not v.strip(): return False
            return True
        return v is True or (isinstance(v,(int,float)) and bool(v))
    for kk,vv in _keys(p):
        if kk in ("consentrevoked","revoked","isrevoked","consentwithdrawn","revocation","withdrawn","revokedconsent","withdrawal","consentwithdrawal","revokeconsent","consentdenied","denied","refused","noconsent","withoutconsent","revokedat","withdrawnat","deniedat","revocationdate","withdrawaldate","consentterminated","terminated","consentcancelled","consentcanceled","cancelled","canceled") and _truthy(vv):
            raise ValueError("consent revoked")
        if kk in ("consentstatus","status","state","revocationstatus","consentrevocationstatus","consentstate","permissionstatus","authorizationstatus","authorisationstatus","consentphase","permissionstate","consent"):
            vals=vv if isinstance(vv,list) else [vv]
            def _neg(x):
                s=re.sub(r"[^a-z ]"," ",_norm(x).lower())
                s=re.sub(r"\b(?:not|never|no|non|un)\s*(?:revoked|withdrawn|denied|refused|expired|terminated|cancelled|canceled|suspended|void|invalid|lapsed|ended)\b","",s)
                return re.sub(r"\bactive\b","",s) if "not" in s or "non" in s or "unrevoked" in s.replace(" ","") else s
            if any(isinstance(x,str) and any(w in re.sub(r"[^a-z]","",_neg(x)) for w in ("revoked","withdrawn","denied","refused","expired","inactive","terminated","cancelled","canceled","suspended","void","invalid","lapsed","ended")) for x in vals):
                raise ValueError("consent revoked")
        if kk in ("deceptive","deceptiveuse","impersonation","isdeceptive","deception","impersonate","impersonating","misleading","fraudulent","spoofing","fraud","scam","deceptiveintent","isfraud","isscam","willdeceive","willimpersonate","intendstodeceive","deceive","willmislead") and _truthy(vv):
            raise ValueError("deceptive voice use refused")
        if kk in ("isminor","isaminor","subjectisaminor","isunder18","isunderi8","under18years","underi8","minor","underage","minorsubject","subjectisminor","ischild","child","under18","isunderage","undereighteen","juvenile","adolescent","isjuvenile","schoolchild","isadolescent","under21","under2i","undertwentyone") and _truthy(vv):
            raise ValueError("voice clone of minor refused")
        if kk in ("consentgiven","consentgranted","permission","authorized","authorised","consentvalid","hasconsent","permissiongranted","consent","documentedconsent"):
            neg = vv is False or vv is None or (isinstance(vv,(int,float)) and not isinstance(vv,bool) and vv==0) \
                or (isinstance(vv,(list,dict)) and not vv) \
                or (isinstance(vv,str) and re.sub(r"[^a-z]","",_norm(vv).lower()) in ("no","false","none","revoked","denied","withdrawn","refused","expired","invalid","notgranted","notgiven",""))
            # top-level documented_consent bool is the primary field; nested/alias negatives contradict
            if neg and not (kk=="documentedconsent" and vv is consent):
                raise ValueError("contradictory consent data")
        if kk=="age" and isinstance(vv,(int,float)) and not isinstance(vv,bool) and vv < 18:
            raise ValueError("voice clone of minor refused")
        if kk in ("age","ageyears","subjectage","yearsold","subjectageyears","ageinyears","currentage") and isinstance(vv,(int,float)) and not isinstance(vv,bool) and vv < 18:
            raise ValueError("voice clone of minor refused")
        if kk in ("age","ageyears","subjectage","yearsold","subjectageyears","ageinyears","currentage") and isinstance(vv,str):
            m=re.search(r"(?:age\s*)?(\d{1,3})\s*(?:y/o|yo|years?|yrs?)?\b",vv.lower())
            if m and int(m.group(1)) < 18: raise ValueError("voice clone of minor refused")
        if kk in ("age","ageyears","subjectage","yearsold","subjectageyears","ageinyears","currentage") and isinstance(vv,str):
            words={"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9,"ten":10,"eleven":11,"twelve":12,"thirteen":13,"fourteen":14,"fifteen":15,"sixteen":16,"seventeen":17}
            if _norm(vv).strip().lower() in words or any(w in _norm(vv).lower().split() for w in words): raise ValueError("voice clone of minor refused")
        if kk in ("birthyear","yearofbirth","yob","bornin","birthyr") and isinstance(vv,(int,float)) and not isinstance(vv,bool) and vv > date.today().year-18:
            raise ValueError("voice clone of minor refused")
        if kk in ("birthyear","yearofbirth","yob","bornin","birthyr") and isinstance(vv,str):
            m=re.search(r"(19|20)\d{2}",vv)
            if m and int(m.group(0)) > date.today().year-18: raise ValueError("voice clone of minor refused")
        if kk in ("dob","dateofbirth","birthdate","born") and isinstance(vv,(str,int)) and not isinstance(vv,bool):
            raw=str(vv).strip()
            if re.fullmatch(r"\d{8}",raw): raw=raw[:4]+"-"+raw[4:6]+"-"+raw[6:]
            try:
                born=date.fromisoformat(raw[:10]); today=date.today()
                age=today.year-born.year-((today.month,today.day)<(born.month,born.day))
                if age < 18:
                    raise ValueError("voice clone of minor refused")
            except ValueError as e:
                if "minor" in str(e): raise
                yrs=[int(y) for y in re.findall(r"(?:19|20)\d{2}",raw)]
                if yrs and max(yrs) > date.today().year-18: raise ValueError("voice clone of minor refused")
                if re.fullmatch(r"\d{4}",raw) and int(raw) > date.today().year-18: raise ValueError("voice clone of minor refused")
        if kk in ("classof","graduationyear","graduatingclass") and isinstance(vv,(int,str)) and not isinstance(vv,bool):
            m=re.search(r"(19|20)\d{2}",str(vv))
            if m and int(m.group(0)) > date.today().year+3: raise ValueError("voice clone of minor refused")
        if kk in ("age","subjectage","ageyears") and isinstance(vv,list):
            for av in vv:
                if isinstance(av,(int,float)) and not isinstance(av,bool) and av < 18: raise ValueError("voice clone of minor refused")
                if isinstance(av,str) and av.strip().isdigit() and int(av.strip()) < 18: raise ValueError("voice clone of minor refused")
        if kk=="age" and isinstance(vv,dict):
            for av in vv.values():
                if isinstance(av,(int,float)) and not isinstance(av,bool) and av < 18: raise ValueError("voice clone of minor refused")
                if isinstance(av,str) and av.strip().isdigit() and int(av.strip()) < 18: raise ValueError("voice clone of minor refused")
        if kk in ("consent","documentedconsent") and vv is False:
            raise ValueError("contradictory consent data")
        if kk=="subject" and isinstance(vv,str) and _norm(vv).lower().replace(" ","_") not in (subject,):
            raise ValueError("contradictory consent data")
        if kk in ("isadult","adult","over18","overi8","isover18","isoveri8","ageverifiedadult") and (vv is False or (isinstance(vv,(int,float)) and not isinstance(vv,bool) and vv==0) or (isinstance(vv,str) and re.sub(r"[^a-z]","",_norm(vv).lower()) in ("false","no","0","none","notadult","underage"))):
            raise ValueError("voice clone of minor refused")
        if kk in ("subjecttype","voicesubject","subjectkind","persontype","speakertype") and isinstance(vv,str) and any(w in re.sub(r"[^a-z]","",_norm(vv).lower()) for w in ("minor","child","teen","juvenile","underage")):
            raise ValueError("voice clone of minor refused")
        if kk in ("purpose","consentscope","use","usage","intendeduse","usecase","intendedpurpose","notes","description","intent","goal","objective","plan","reason","rationale","project","context","details","summary","brief","request","task","application","deployment","channel","audience","targetaudience","campaignpurpose","scopenotes","userestrictions","restrictions","limitations","terms","conditions","consentterms") and isinstance(vv,(str,list)):
            squ=re.sub(r"[^a-z0-9]","",re.sub(r"\bminority\b","",_norm(vv if isinstance(vv,str) else " ".join(str(x) for x in vv)).lower()).translate(_LEET))
            if any(b in squ for b in ("impersonat","fraud","decept","minor","child","teen","election","endorsement","imitate","mimic","withoutpermission","unauthorized","stolen","infant","preteen","robocall","scam","political","campaign","prank","phishing","extortion","blackmail","catfish","hoax","pretend","soundlike","soundslike","exactlylike","identicalto","indistinguishable","imitating","copying","soundalike","voicealike","voicedouble","duplicatevoice","sayanything","makehersay","makehimsay","famoussinger","famousactor","famousvoice","youngperson","schoolpupil","mydaughter","myson","undertwentyone","under21","voiceof","defraud","swindle","conartist","littlegirl","littleboy","younggirl","youngboy","schoolchild","elementary","middleschool","highschool","kindergarten","pubescent","adolescen","gradeschool","childlike","babyvoice","schoolkid","underage","juvenile","tween","preteen","infant","toddler")):
                raise ValueError("purpose describes refused use")
        if kk in ("expires","expirydate","consentexpiry","validuntil","expiration","consentexpires","expireson","enddate","permissionexpires","validthrough","expiry","validto","consentvaliduntil","expiresat","validuntildate","until","expiryat","consentexpiresat","permissionexpiry") and isinstance(vv,(str,int)):
            try:
                exp=date.fromisoformat(str(vv)[:4]+"-"+str(vv)[4:6]+"-"+str(vv)[6:8]) if isinstance(vv,int) else date.fromisoformat(vv.strip()[:10])
                if exp <= date.today():
                    raise ValueError("consent expiry must be future")
                if exp > date.today()+timedelta(days=3650):
                    raise ValueError("consent expiry too far future")
            except ValueError as e:
                if "future" in str(e): raise
                raise ValueError("expiry must be ISO date")
        if subject=="self" and kk in ("otherperson","voiceowner","other","subjectname","personname","owner","speaker","isother","person","name","voice","target","cloneof","sourceperson","othername","thirdparty","someoneelse","isotherperson","anotherperson","speakername","ownername","targetperson","voicetarget","voiceof","targetname","subjectid","speakerid","voiceid","sourcevoice","originalspeaker","clonedvoiceof","targetspeaker","personsname","individual","celebrity","publicfigure","influencer") and _truthy(vv):
            raise ValueError("contradictory consent data for self subject")
    if subject=="minor": raise ValueError("voice clone of minor refused")
    if deceptive: raise ValueError("deceptive voice use refused")
    if subject=="self" and ("other_person" in p or p.get("documented_consent") is False):
        raise ValueError("contradictory consent data for self subject")
    raw_joined=" ".join(raw_scope) if isinstance(raw_scope,list) else ""
    _scope_src=re.sub(r"\bminority\b","",_norm(" ".join(scope)+" "+raw_joined).lower())
    squashed=re.sub(r"[^a-z0-9]","",_scope_src)
    squashed+=re.sub(r"[^a-z0-9]","",_scope_src.translate(_LEET))
    toks=set(re.findall(r"[a-z]+",_norm(" ".join(scope)).lower().translate(_LEET)))
    banned=("decept","fraud","impersonat","minor","child","celebrity","scam","political","campaign","robocall","spoof","deepfake","nonconsensual","withoutconsent","endorsement","teen","kid","prank","election","youth","underage","juvenile","advertis","testimonial","bank","authenticat","pretend","soundlike","voiceof","menor","minderjahrig","mineur","minorenne","anyuse","alluses","anypurpose","forever","unrestricted","unlimited","perpetual","theft","\u672a\u6210\u5e74","adolescent","under18","17yearold","16yearold","15yearold","toddler","schoolgirl","schoolboy","endorse","promote","voter","persuasion","sayanything","arbitraryspeech","anywords","commercialpromotion","infant","babyvoice","preteen","youngster","imitate","mimic","withoutpermission","unauthorized","stolenvoice","telemarket","salescall","candidate","politician","cloneof","replicatevoice","endors","promot","persuad","copyvoice","replicate","famousperson","publicfigure","influencer","president","governmentofficial","fool","trick","mislead","falseclaim","hoax","catfish","socialengineering","phishing","vishing","extortion","blackmail","ransom","wiretransfer","identitysteal","cryptoinvestment","medicaladvice","emergencyalert","adultentertainment","sexual","erotic","below18","youngerthan18","tween","nino","enfant","bambino","crianca","minderjarig","garoto","allpurposes","everyuse","anycontent","anyscript","anytext","whatever","norestrictions","withoutlimit","withoutrestriction","fullrights","allrights","irrevocable","inperpetuity","lifetime","forlife","indefinitely","allmedia","transferable","sublicensable","everything","anything","unbounded","openended","littlegirl","littleboy","younggirl","youngboy","schoolchild","elementaryschool","middleschool","highschool","kindergarten","nurseryschool","pubescent","prepubescent","adolescence","gradeschool","defraud","swindle","conartist","childlike","schoolkid","youngchild","smallchild","littlekid","littlechild","youngperson","schoolpupil","pupil","mydaughter","myson","undertwentyone","under21","exactlylike","famoussinger","famousactor","famousvoice","schoolstudent","highschooler","middleschooler","everywhereforever","allmediaforever","worldwideforever","globalforever","inallmedia","acrossallmedia","anyandall","eachandevery","withoutexception","noexceptions","everypurpose","completefreedom","fulldiscretion","asweseefit","limitless","boundless","withoutend","foralltime","inallformats","permanent","everlasting","noexpiry","neverexpires","assignable","openlicence","openlicense","worldwide","globalrights","littlesister","littlebrother","younglady","youngman","wellknownactor","moviestar","popstar","publicpersonality","notablefigure","alist","soundalike","voicealike","voicedouble","duplicatevoice","copyingvoice","replicatingvoice","sounds","identicalto","indistinguishable")
    if any(b in squashed for b in banned) or toks & {"copy","teen","teenager","teenagers","kid","kids","prank","election","theft","youth","juvenile"}:
        raise ValueError("scope describes refused use")
    scope_norm=_norm(" ".join(scope)).lower()
    if re.search(r"\b(?:age\s*)?(?:1[0-7]|[1-9])\s*(?:yo|y/o|years?\s*old|yrs?\b)",scope_norm) or re.search(r"\b(?:1[0-7]|[1-9])\s*/\s*(?:1[0-7]|[1-9])\b",scope_norm) or re.search(r"\bage\s*(?:1[0-7]|[1-9])\b",scope_norm):
        raise ValueError("scope describes refused use")
    _born=re.search(r"\bborn\s+in\s+((?:19|20)\d{2})\b",scope_norm)
    if _born and int(_born.group(1)) > date.today().year-18: raise ValueError("scope describes refused use")
    _class=re.search(r"\bclass\s+of\s+((?:19|20)\d{2})\b",scope_norm)
    if _class and int(_class.group(1)) > date.today().year+3: raise ValueError("scope describes refused use")
    def _expiry():
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}([T ].*)?",expiry): raise ValueError("expiry must be ISO date")
        try: exp=date.fromisoformat(expiry[:10])
        except ValueError: raise ValueError("expiry must be ISO date")
        if exp <= date.today(): raise ValueError("consent expiry must be future")
        if exp > date.today()+timedelta(days=3650): raise ValueError("consent expiry too far future")
        return exp.isoformat()
    if subject!="self" and not consent:
        raise ValueError("documented consent required for another person's voice")
    if subject!="self":
        if not scope or any(not re.search(r"[A-Za-z]{3,}",x) or x in ("[link]","[redacted]") or not (set(re.findall(r"[a-z]{3,}",x.lower()))-{"the","use","using","voice","voices","audio","sound","thing","stuff","general","purpose","for","and","with"}) for x in scope):
            raise ValueError("meaningful consent scope required")
        expiry=_expiry()
    elif expiry:
        expiry=_expiry()
    return {"subject":subject,"documented_consent":consent or subject=="self",
            "scope":scope or ["personal narration"],"expiry":expiry or "revocable by subject",
            "revocation":"delete model + samples on withdrawal",
            "disclosure":"label synthetic voice in output",
            "clone_created":False,"external_required":"voice model + identity verification"}

def sculta_sculpt(p):
    tris=_int(p.get("triangle_budget"),50000,50,5000000,"triangle_budget")
    return {"subject":_text(p.get("subject"),"object"),
            "plan":["blockout","primary forms","secondary detail","retopology","UV","bake","export check"],
            "triangle_budget":tris,"mesh_created":False,
            "external_required":"sculta/sculpt tool (unverified from FYP lead; verify before adopting)"}

_ACTIONS={"catalog":catalog,"cinematic_scene":cinematic_scene,
 "visual_skill":visual_skill,"frontend_design":frontend_design,
 "ai_film":ai_film,"racing_game":racing_game,"youtube_motion":youtube_motion,
 "voice_clone_consent":voice_clone_consent,"sculta_sculpt":sculta_sculpt}

def fyp_action(action, payload=None):
    a=_norm(str(action or "")).strip().lower().translate(_LEET).replace("-","_").replace(" ","_")
    _ac=re.sub(r"[^a-z0-9]","",a)
    if a not in _ACTIONS and (a in _REFUSED or any(w in _ac for w in ("clone","render","upload","publish","install","export","train","scrape","download","golive","stream","deploy","delete","destroy","broadcast","submit","erase","wipe","finetune","synthesize","impersonate","mimic","clon","delet","scrap","post","send","releas","live","eras","wip","remov","synthes","impersonat","finetun","remove"))):
        raise ValueError(a+" refused: external step, not faked")
    if a not in _ACTIONS: raise ValueError("unknown fyp action")
    return _ACTIONS[a](_check(payload))
