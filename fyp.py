"""X FYP top-30 mined visual organ (fyp-v2).

Native plan/simulate/guard layer for Davo cinematic, visual skills,
frontend design, AI film, browser racing 2D/3D, Muse starter game,
YouTube motion, voice-clone consent and sculta/sculpt themes.
Nothing here renders film, clones a voice, uploads, installs or
publishes: external steps are named, never faked.
"""
import math, re, unicodedata
from datetime import date

VERSION = "fyp-v2"
_REFUSED = {"render","clone","clone_voice","upload","publish","install",
            "go_live","export","download","train","scrape"}
_ZW = dict.fromkeys(map(ord,"\u200b\u200c\u200d\ufeff\u00ad"),None)
_HOMO = str.maketrans({"\u0430":"a","\u0435":"e","\u043e":"o","\u0440":"p","\u0441":"c","\u0445":"x","\uff1a":":","\u3002":".","\uff0e":".","\u03b1":"a","\u03b5":"e","\u03bf":"o","\u03c1":"p","\u03c4":"t","\u0455":"s","\u0456":"i","\u0458":"j"})
_LEET = str.maketrans({"0":"o","1":"i","3":"e","4":"a","5":"s","7":"t","@":"a","$":"s"})
def _norm(v):
    return unicodedata.normalize("NFKC", v).translate(_ZW).translate(_HOMO)
_SECRET_TOKENS={"api","apikey","auth","authorization","bearer","cookie","cred","creds","credential","credentials","jwt","key","otp","pass","passcode","passphrase","password","passwd","pin","private","pwd","secret","session","ssh","signing","token"}
_SECRET_JOINED=("secret","password","passwd","passcode","passphrase","token","apikey","accesskey","privatekey","streamkey","clientsecret","sessionid","onetimecode","credential","authorization","bearer","cookie")
_KW = r"(?:password|passwd|pwd|passphrase|passcode|pin|otp|one[ _-]?time[ _-]?code|api[ _.-]*key|access[ _.-]*(?:key|token)|refresh[ _.-]*token|auth[ _.-]*token|client[ _.-]*secret|secret(?:[ _.-]*key)?|stream[ _.-]*key|private[ _.-]*key|token|authorization|bearer|session(?:[ _.-]*id)?|cookie|credentials?)"
_SECRET_TEXT = re.compile(r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY-----.*|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|\S+\s+is\s+(?:my|the)\s+"+_KW+r"\b|['\"]?"+_KW+r"['\"]?\s*(?:is\s+(?:the\s+)?|:|=|-|->|\||\s)\s*(?:'[^']*'|\"[^\"]*\"|\S+(?:\s+\S+){0,3}?)(?=\s+(?:see|at|on|for|and)\b|$|\s{2,})|p\s+a\s+s\s+s\s+w\s+o\s+r\s+d\s+is\s+\S+|s\s+e\s+c\s+r\s+e\s+t\s+is\s+\S+)")
_LINK = re.compile(r"(?i)(?:[a-z][a-z0-9+.-]*://\S+|(?:javascript|data|ftp):\S+|www\.\S+|mailto:\S+|//[a-z0-9-]+\.[a-z]{2,}\S*|\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b|\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?:/\S*)?|\blocalhost(?::\d+)?(?:/\S*)?|\b[a-z0-9-]+(?:\s*(?:\[\.\]|\(dot\)|\.|%2e)\s*[a-z0-9-]+)+(?::\d+)?(?:[/?#]\S*)?)")
_HEX = re.compile(r"\A#[0-9a-fA-F]{6}\Z")
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff<>]")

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
    def walk(x, depth=0):
        if depth > 6: raise ValueError("payload too deeply nested")
        if isinstance(x, dict):
            if len(x) > 60: raise ValueError("payload too large")
            for k, v in x.items():
                if not isinstance(k, str): raise ValueError("payload keys must be strings")
                ks = _norm(k).translate(_LEET)
                if len(ks) > 80: raise ValueError("key too large")
                toks = re.findall(r"[a-z]+", re.sub(r"(?<=[a-z])(?=[A-Z])"," ",ks).lower())
                joined = "".join(toks)
                toks=[t[:-1] if len(t)>3 and t.endswith("s") else t for t in toks]
                if joined not in ("tokenizer","tokenizers") and (joined in _SECRET_TOKENS or set(toks) & _SECRET_TOKENS or any(j in joined for j in _SECRET_JOINED)):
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
    return payload

def _text(v, default="", limit=240):
    if v is None: v = default
    if not isinstance(v, str): raise ValueError("text field must be string")
    v = _CTRL.sub("", _norm(v))
    v = re.sub(r"&(?:lt|gt|amp|quot|#\d+|#x[0-9a-fA-F]+);", "", v)
    v = re.sub(r"\$\{[^}]*\}", "", v)
    v = _SECRET_TEXT.sub("[redacted]", v)
    v = _LINK.sub("[link]", v)
    return " ".join(v.split())[:limit]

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
    dur=_num(p.get("duration_s"),8,1,120,"duration_s")
    fps=_int(p.get("fps"),24,12,60,"fps")
    aspect=_choice(p.get("aspect"),"16:9",{"16:9","9:16","1:1","4:5","2.39:1"},"aspect")
    move=_choice(p.get("camera"),"slow_push",{"static","slow_push","pan","orbit","dolly","handheld","crane"},"camera")
    shots=_list_text(p.get("shots"),8) or ["establish","subject reveal","detail","resolve"]
    seg=round(dur/len(shots),3); t=0.0; out=[]
    for i,s in enumerate(shots):
        out.append({"shot":i+1,"beat":s,"start_s":round(t,3),
                    "end_s":round(dur if i==len(shots)-1 else t+seg,3),
                    "camera":move,"easing":"ease_in_out",
                    "lighting":_text(p.get("lighting"),"motivated practical + soft key",80)})
        t+=seg
    return {"title":_text(p.get("title"),"untitled scene"),"aspect":aspect,
            "fps":fps,"duration_s":dur,"frames":round(dur*fps),"shots":out,
            "rendered":False,"external_required":"renderer/editor"}

def visual_skill(p):
    fg=p.get("foreground"); fg="#111111" if fg is None else fg; bg=p.get("background"); bg="#ffffff" if bg is None else bg
    if not isinstance(fg,str) or not isinstance(bg,str): raise ValueError("colors must be #rrggbb")
    if not _HEX.match(fg) or not _HEX.match(bg): raise ValueError("colors must be #rrggbb")
    ratio=(_lum(fg)+.05)/(_lum(bg)+.05)
    if ratio<1: ratio=1/ratio
    base=_num(p.get("base_px"),16,12,24,"base_px")
    return {"foreground":fg.lower(),"background":bg.lower(),
            "contrast_ratio":round(ratio,2),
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
    dur=_num(p.get("duration_s"),30,5,600,"duration_s")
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
                   "distance_m":round(dist,3),"heading_rad":round(heading,4)},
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
    if subject=="minor": raise ValueError("voice clone of minor refused")
    if deceptive: raise ValueError("deceptive voice use refused")
    if subject=="self" and ("other_person" in p or p.get("documented_consent") is False):
        raise ValueError("contradictory consent data for self subject")
    squashed=re.sub(r"[^a-z0-9]","",_norm(" ".join(scope)).lower().translate(_LEET))
    toks=set(re.findall(r"[a-z]+",_norm(" ".join(scope)).lower().translate(_LEET)))
    banned=("decept","fraud","impersonat","minor","child","celebrity","scam","political","campaign","robocall","spoof","deepfake","nonconsensual","withoutconsent","endorsement")
    if any(b in squashed for b in banned) or toks & {"teen","teenager","teenagers","kid","kids","prank","election","theft"}:
        raise ValueError("scope describes refused use")
    def _expiry():
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",expiry): raise ValueError("expiry must be ISO date")
        try: exp=date.fromisoformat(expiry)
        except ValueError: raise ValueError("expiry must be ISO date")
        if exp <= date.today(): raise ValueError("consent expiry must be future")
        if exp.year > date.today().year+10: raise ValueError("consent expiry too far future")
        return exp.isoformat()
    if subject!="self" and not consent:
        raise ValueError("documented consent required for another person's voice")
    if subject!="self":
        if not scope or any(not re.search(r"[A-Za-z]{3,}",x) or x in ("[link]","[redacted]") for x in scope):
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
    tris=_int(p.get("triangle_budget"),50000,100,2000000,"triangle_budget")
    return {"subject":_text(p.get("subject"),"object"),
            "plan":["blockout","primary forms","secondary detail","retopology","UV","bake","export check"],
            "triangle_budget":tris,"mesh_created":False,
            "external_required":"sculta/sculpt tool (unverified from FYP lead; verify before adopting)"}

_ACTIONS={"catalog":catalog,"cinematic_scene":cinematic_scene,
 "visual_skill":visual_skill,"frontend_design":frontend_design,
 "ai_film":ai_film,"racing_game":racing_game,"youtube_motion":youtube_motion,
 "voice_clone_consent":voice_clone_consent,"sculta_sculpt":sculta_sculpt}

def fyp_action(action, payload=None):
    a=str(action or "").strip().lower().replace("-","_").replace(" ","_")
    if a not in _ACTIONS and (a in _REFUSED or any(w in a.replace("_","") for w in ("clone","render","upload","publish","install","export","train","scrape","download","golive"))):
        raise ValueError(a+" refused: external step, not faked")
    if a not in _ACTIONS: raise ValueError("unknown fyp action")
    return _ACTIONS[a](_check(payload))
