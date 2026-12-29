"""Devon motion + programmatic video studio (lane-motion-video).

Original stdlib implementation mined from 20 motion/video repos
(see docs/MOTION_MINING.md for per-repo used/rejected). No heavy deps:
easing/spring math, a deterministic frame-at-time timeline compiler
(scenes -> captions/kinetic words/audio pattern/shot list), Devon Home
avatar pose, and the CSS/JS that app.py splices in at three markers.
Export is honest: browser WebM via canvas.captureStream+MediaRecorder
when the browser supports it, plus JSON/SRT/VTT/PNG downloads.
There is no server MP4 renderer and none is claimed.
"""
import copy
import html as _html
import math
import unicodedata
import re

# ---------------------------------------------------------------- easing
def _clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else float(t)

EASINGS = {
    "linear": lambda t: t,
    "power2-out": lambda t: 1 - (1 - t) ** 3,
    "power3-inout": lambda t: 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2,
    "expo-out": lambda t: 1.0 if t >= 1 else 1 - 2 ** (-10 * t),
    "back-out": lambda t: 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2,
    "elastic-out": lambda t: (0.0 if t == 0 else 1.0 if t == 1 else
                              2 ** (-10 * t) * math.sin((t * 10 - .75) * (2 * math.pi / 3)) + 1),
    "bounce-out": lambda t: _bounce(t),
    "sine-inout": lambda t: -(math.cos(math.pi * t) - 1) / 2,
}

def _bounce(t):
    n, d = 7.5625, 2.75
    if t < 1 / d: return n * t * t
    if t < 2 / d: t -= 1.5 / d; return n * t * t + .75
    if t < 2.5 / d: t -= 2.25 / d; return n * t * t + .9375
    t -= 2.625 / d; return n * t * t + .984375

def ease(name, t):
    if name not in EASINGS:
        raise ValueError(f"unknown easing {name!r}")
    return EASINGS[name](_clamp01(t))

def spring(t, stiffness=170.0, damping=22.0, mass=1.0, reduced=False):
    """Analytic damped-spring step response 0->1 (Motion/GSAP shape).

    Under-damped springs overshoot then settle; reduced motion is instant.
    """
    if reduced:
        return 1.0
    if t <= 0:
        return 0.0
    w = math.sqrt(max(1.0, stiffness) / max(.01, mass))
    zeta = damping / (2 * math.sqrt(max(1.0, stiffness) * max(.01, mass)))
    if zeta >= 1:  # critically/over damped: no overshoot
        return 1 - math.exp(-w * t) * (1 + w * t)
    wd = w * math.sqrt(1 - zeta * zeta)
    return 1 - math.exp(-zeta * w * t) * (
        math.cos(wd * t) + (zeta * w / wd) * math.sin(wd * t))

def stagger(n, each=0.06, origin="start"):
    """Per-item delays; origin start|end|center|edges (GSAP stagger)."""
    n = max(0, int(n))
    if origin == "end":
        return [round((n - 1 - i) * each, 6) for i in range(n)]
    if origin == "center":
        mid = (n - 1) / 2
        return [round(abs(i - mid) * each, 6) for i in range(n)]
    if origin == "edges":
        mid = (n - 1) / 2
        return [round((mid - abs(i - mid)) * each, 6) for i in range(n)]
    return [round(i * each, 6) for i in range(n)]

# ---------------------------------------------------------------- styles
# 15 original presets named for the mg-styles-15 style families; palettes
# and kinetic behaviour are ours, no assets or prompts copied.
_ST = [
    ("line-boil", "Frame-by-frame line boil", ["#fff7e6", "#1c1917", "#f59e0b"], "wobble"),
    ("isometric", "Isometric 2.5D city", ["#e0f2fe", "#0369a1", "#facc15"], "rise"),
    ("flat-vector", "Flat vector pop", ["#fef9c3", "#7c3aed", "#ec4899"], "pop"),
    ("line-art", "One-line art", ["#fafaf9", "#292524", "#a8a29e"], "draw"),
    ("soft-3d", "Soft 3D render", ["#ede9fe", "#8b5cf6", "#f9a8d4"], "float"),
    ("shape-morph", "Shape morph", ["#ecfeff", "#0891b2", "#f97316"], "morph"),
    ("sticker", "Sticker explainer", ["#fff1f2", "#e11d48", "#fbbf24"], "pop"),
    ("hud", "Cyberpunk HUD", ["#0f172a", "#22d3ee", "#f472b6"], "scan"),
    ("collage", "Collage cut-out", ["#fef3c7", "#b45309", "#065f46"], "slide"),
    ("aurora-glass", "Aurora glassmorphism", ["#f5f3ff", "#7c3aed", "#22d3ee"], "float"),
    ("bauhaus", "Geometric Bauhaus", ["#fffbeb", "#dc2626", "#1d4ed8"], "slide"),
    ("synthwave", "80s synthwave VHS", ["#1e1b4b", "#ec4899", "#22d3ee"], "scan"),
    ("pixel", "Pixel art", ["#111827", "#a3e635", "#facc15"], "step"),
    ("liquid", "Liquid motion", ["#eff6ff", "#2563eb", "#2dd4bf"], "morph"),
    ("variety-captions", "Variety captions 9:16", ["#fdf4ff", "#a21caf", "#f59e0b"], "pop"),
]
STYLES = [{"id": i, "label": l, "palette": p, "kinetic": k} for i, l, p, k in _ST]
_STYLE = {s["id"]: s for s in STYLES}

SHOTS = {  # video-shotcraft shape: named shot -> camera move
    "wide": "slow push-in", "closeup": "gentle handheld drift",
    "top": "overhead slide", "orbit": "180 orbit", "tracking": "lateral track",
    "macro": "rack focus pull", "hero": "low-angle rise",
}

# ---------------------------------------------------------------- audio
# Tone.js shape, original code: a transport (bpm/bars) scheduling
# kick/hat/bass/chord/melody events the browser plays with WebAudio.
_ROOTS = [220.0, 174.61, 196.0, 164.81]           # Am F G E
_SCALE = [0, 3, 5, 7, 10, 12, 15]

def audio_pattern(bpm=90, duration=8.0):
    bpm = max(40, min(200, float(bpm)))
    spb = 60.0 / bpm
    events, bar = [], 0
    while bar * 4 * spb < duration:
        root, t0 = _ROOTS[bar % 4], bar * 4 * spb
        for semi in (0, 3, 7):
            events.append({"t": round(t0, 3), "kind": "chord",
                           "freq": round(root * 2 ** (semi / 12), 2),
                           "dur": round(4 * spb, 3), "gain": .07})
        for beat in range(4):
            bt = t0 + beat * spb
            events.append({"t": round(bt, 3), "kind": "kick", "freq": 58,
                           "dur": .16, "gain": .5})
            events.append({"t": round(bt + spb / 2, 3), "kind": "hat",
                           "freq": 6800, "dur": .04, "gain": .12})
            if beat in (0, 2):
                events.append({"t": round(bt, 3), "kind": "bass",
                               "freq": round(root / 2, 2), "dur": round(spb, 3),
                               "gain": .3})
            semi = _SCALE[(bar * 4 + beat * 2) % len(_SCALE)]
            events.append({"t": round(bt + spb / 2, 3), "kind": "melody",
                           "freq": round(root * 2 * 2 ** (semi / 12), 2),
                           "dur": round(spb / 2, 3), "gain": .14})
        bar += 1
    return [e for e in events if e["t"] < duration]

# ---------------------------------------------------------------- timeline
def _clean(text):
    t = _html.unescape(re.sub(r"<[^>]*>", "", str(text or "")))
    t = re.sub(r"[\u202a-\u202e\u2066-\u2069\ufeff]", "", t)
    t = re.sub(r"\b(?:sk|ghp|github_pat|xox[baprs])[-_][A-Za-z0-9_\-]{8,}\b",
               "[redacted]", t)
    t = re.sub(r"\b[A-Za-z0-9_\-]{32,}\b(?=.*\d)(?=.*[A-Za-z])",
               lambda m: "[redacted]" if any(c.isdigit() for c in m.group())
               and len(set(m.group())) > 12 else m.group(), t)
    return t.strip()[:240]

def kinetic_words(text, start, dur):
    words = _clean(text).split()
    if not words:
        return []
    step = dur / len(words)
    return [{"word": w, "start": round(start + i * step, 3),
             "end": round(start + (i + 1) * step, 3),
             "delay": round(i * 0.06, 3)} for i, w in enumerate(words)]

def _stamp(sec, comma=True):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{',' if comma else '.'}{ms:03d}"

def compile_timeline(scenes, fps=30, bpm=90, style="aurora-glass"):
    """Deterministic programmatic-video timeline (Remotion/HyperFrames
    shape): frame count, per-scene camera/kinetic words, SRT+VTT
    captions, a Tone-style audio pattern and an honest export plan."""
    if style not in _STYLE:
        raise ValueError(f"unknown style {style!r}")
    if not (1 <= int(fps) <= 60):
        raise ValueError("fps must be 1..60")
    if not scenes:
        raise ValueError("at least one scene")
    out, t = [], 0.0
    for raw in list(scenes)[:24]:
        sc = {"text": raw} if isinstance(raw, str) else dict(raw or {})
        text = _clean(sc.get("text")) or "Devon"
        dur = max(.5, min(30.0, float(sc.get("dur") or 2.5)))
        shot = sc.get("shot") if sc.get("shot") in SHOTS else "wide"
        out.append({"text": text, "start": round(t, 3), "end": round(t + dur, 3),
                    "dur": dur, "shot": shot, "camera": SHOTS[shot],
                    "frames": int(round(dur * fps)),
                    "words": kinetic_words(text, t, dur),
                    "transition": sc.get("transition") or "spring-cut"})
        t += dur
    srt = "\n\n".join(f"{i+1}\n{_stamp(s['start'])} --> {_stamp(s['end'])}\n"
                      f"{_html.escape(s['text'])}" for i, s in enumerate(out))
    vtt = "WEBVTT\n\n" + "\n\n".join(
        f"{_stamp(s['start'], False)} --> {_stamp(s['end'], False)}\n"
        f"{_html.escape(s['text'])}" for s in out)
    return {
        "style": _STYLE[style], "fps": int(fps), "bpm": bpm,
        "duration": round(t, 3), "frames": int(round(t * fps)),
        "scenes": out, "captions_srt": srt + "\n", "captions_vtt": vtt + "\n",
        "audio": audio_pattern(bpm, t),
        "shot_list": [{"scene": i + 1, "shot": s["shot"], "camera": s["camera"],
                       "at": s["start"]} for i, s in enumerate(out)],
        "export": {
            "browser": "WebM via canvas.captureStream + MediaRecorder when supported",
            "downloads": ["json", "srt", "vtt", "png-frame"],
            "variants": export_variants(out),
            "honest": "no server MP4 renderer — WebM is recorded live in "
                      "your browser; JSON/SRT/VTT/PNG always download",
        },
    }


# ---------------------------------------------------------------- exports
# Multi-platform variants (FFmpeg-skill shape: every size at once),
# deterministic geometry only — no server renderer is claimed.
VARIANTS = [
    {"id": "vertical", "label": "Vertical 9:16", "w": 1080, "h": 1920,
     "platforms": ["tiktok", "reels", "shorts"], "safe": {"top": .12, "bottom": .22, "side": .06},
     "caption_chars": 24, "caption_lines": 3},
    {"id": "portrait", "label": "Portrait 4:5", "w": 1080, "h": 1350,
     "platforms": ["feed"], "safe": {"top": .08, "bottom": .14, "side": .06},
     "caption_chars": 30, "caption_lines": 3},
    {"id": "square", "label": "Square 1:1", "w": 1080, "h": 1080,
     "platforms": ["feed", "x"], "safe": {"top": .08, "bottom": .14, "side": .06},
     "caption_chars": 32, "caption_lines": 3},
    {"id": "wide", "label": "Wide 16:9", "w": 1920, "h": 1080,
     "platforms": ["youtube", "x"], "safe": {"top": .06, "bottom": .12, "side": .05},
     "caption_chars": 42, "caption_lines": 2},
]

def _disp_w(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else
               0 if unicodedata.combining(c) or c == "\u200d" else 1
               for c in text)

def _wrap_lines(text, width):
    lines, cur = [], ""
    for w in _clean(text).split():
        while _disp_w(w) > width:  # unbreakable: hard-split at grapheme-safe edge
            if cur: lines.append(cur); cur = ""
            cut, acc = 0, 0
            while cut < len(w) and acc + _disp_w(w[cut]) <= width:
                acc += _disp_w(w[cut]); cut += 1
            while cut > 1 and cut < len(w) and (unicodedata.combining(w[cut])
                                                 or w[cut] == "\u200d"
                                                 or w[cut-1] == "\u200d"):
                cut -= 1
            lines.append(w[:cut]); w = w[cut:]
        if cur and _disp_w(cur) + 1 + _disp_w(w) > width:
            lines.append(cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur: lines.append(cur)
    return lines or [""]

def export_variants(scenes):
    """Per-platform geometry + caption-fit verdict per scene. Pure and
    deterministic; a scene that cannot fit is flagged, never truncated."""
    if isinstance(scenes, (str, bytes, dict)):
        raise TypeError("scenes must be a list of scene texts/dicts")
    raw = list(scenes or [])
    texts, truncated = [], 0
    for sc in raw[:24]:
        t = sc.get("text") if isinstance(sc, dict) else sc
        if len(str(t or "")) > 240: truncated += 1
        texts.append(_clean(t) or "Devon")
    out = []
    for v in VARIANTS:
        fits = []
        for i, t in enumerate(texts):
            lines = _wrap_lines(t, v["caption_chars"])
            fits.append({"scene": i + 1, "lines": lines,
                         "fits": len(lines) <= v["caption_lines"],
                         "overflow_lines": max(0, len(lines) - v["caption_lines"])})
        out.append({**copy.deepcopy(v), "aspect": round(v["w"] / v["h"], 4),
                    "input_scenes": len(raw),
                    "dropped_scenes": max(0, len(raw) - 24),
                    "truncated_scenes": truncated,
                    "caption_y": round(1 - v["safe"]["bottom"], 3),
                    "scenes": fits,
                    "all_fit": bool(fits) and all(f["fits"] for f in fits)
                    and len(raw) <= 24 and not truncated})
    return out

# ---------------------------------------------------------------- home pose
def home_pose(state="idle", t=0.0, reduced=False):
    """Devon Home avatar pose at time t for a live avatar_state.

    Breathing/blink/typing/celebrate/sleep/blocked derived from the
    same states devon_home_state emits; reduced motion zeroes movement
    but keeps the state readable."""
    state = state if state in ("idle", "typing", "thinking", "celebrate",
                               "sleep", "blocked") else "idle"
    if reduced:
        return {"state": state, "bob": 0, "blink": 1.0 if state == "sleep" else 0,
                "arm_wave": 0, "typing": 0, "tilt": 0, "particles": 0,
                "glow": .35}
    breathe = math.sin(t * 1.6) * (0.012 if state == "sleep" else 0.02)
    blink = 1.0 if state == "sleep" else (1.0 if (t % 3.7) > 3.55 else 0.0)
    return {
        "state": state,
        "bob": round(breathe + (abs(math.sin(t * 5)) * .05
                                if state == "celebrate" else 0), 4),
        "blink": blink,
        "arm_wave": round(max(0.0, math.sin(t * 6)) if state == "celebrate"
                          else 0.0, 4),
        "typing": round(abs(math.sin(t * 9)) if state == "typing" else 0.0, 4),
        "tilt": round(math.sin(t * .8) * (4 if state == "thinking" else 1.5), 3),
        "particles": 26 if state == "celebrate" else 10 if state == "typing" else 6,
        "glow": .85 if state == "celebrate" else .35 if state == "blocked" else .6,
    }

def motion_status():
    return ("motion-v2: spring/easing/stagger + reduced-motion toggle, "
            "page transitions + micro-interactions, Devon Home pose "
            "animation, video studio timeline/kinetic captions/Tone-style "
            "audio, 15 styles, honest WebM/JSON/SRT/VTT/PNG export, "
            "4 platform variants 9:16/4:5/1:1/16:9 with safe zones + caption-fit")

def motion_command(msg):
    """NL entry: 'make a video timeline: A | B | C' (shot list reply)."""
    m = re.match(r"(?i)(?:make|build|create)\s+(?:a\s+)?(?:video\s+)?"
                 r"timeline\s*[:\-]\s*(.+)", str(msg or "").strip())
    if not m:
        m = re.match(r"(?i)motion\s+styles?$", str(msg or "").strip())
        if m:
            return ("🎞 15 motion styles in Media studio: " +
                    ", ".join(s["label"] for s in STYLES) +
                    ". Open Media studio → Motion & video studio, pick one, "
                    "scrub the timeline, export WebM/SRT.", "media.motion.styles")
        return None
    parts = [p.strip() for p in re.split(r"\||\n", m.group(1)) if p.strip()]
    tl = compile_timeline(parts or ["Devon"])
    lines = [f"🎞 Timeline built: {len(tl['scenes'])} scene(s), "
             f"{tl['duration']}s at {tl['fps']}fps, style {tl['style']['label']}."]
    lines += [f"{s['scene']}. [{s['shot']} · {s['camera']}] "
              f"{tl['scenes'][s['scene']-1]['text']}" for s in tl["shot_list"]]
    lines.append("Open Media studio → Motion & video studio to play, scrub, "
                 "hear the beat and export (WebM in-browser, SRT/VTT/JSON "
                 "download — no server MP4, labelled honestly).")
    return "\n".join(lines), "media.motion.timeline"

# ---------------------------------------------------------------- surface
MOTION_CSS = r"""
/* motion-v1: tokens + page transitions + micro-interactions */
:root{--ease-out:cubic-bezier(.22,1,.36,1);--ease-spring:cubic-bezier(.34,1.56,.64,1);
--ease-inout:cubic-bezier(.65,0,.35,1);--dur-fast:.16s;--dur-med:.38s}
.page.active{animation:devon-page-in var(--dur-med) var(--ease-out)}
@keyframes devon-page-in{from{opacity:0;transform:translateY(14px) scale(.995)}to{opacity:1;transform:none}}
button,.mini,.chip,.navbtn,.door,.presetbtn{transition:transform var(--dur-fast) var(--ease-out),box-shadow var(--dur-fast),border-color var(--dur-fast)}
button:active,.mini:active,.chip:active{transform:scale(.96)}
.door:hover{transform:translateY(-4px) scale(1.01);box-shadow:0 14px 34px rgba(124,58,237,.22)}
.navbtn:hover{transform:translateX(3px)}
:focus-visible{outline:3px solid rgba(167,139,250,.75);outline-offset:2px}
.msg{animation:devon-msg-in .32s var(--ease-spring)}
@keyframes devon-msg-in{from{opacity:0;transform:translateY(8px) scale(.98)}to{opacity:1;transform:none}}
.motion-stagger>*{animation:devon-msg-in .45s var(--ease-out) backwards}
#home-motion-glow{position:absolute;inset:0;pointer-events:none;border-radius:20px;
background:radial-gradient(420px 220px at var(--hx,50%) var(--hy,38%),rgba(167,139,250,.34),transparent 70%);
transition:opacity .6s var(--ease-inout)}
#home-rooms button{transition:transform .25s var(--ease-spring)}
#home-rooms button:hover{transform:translateY(-3px) scale(1.04)}
.motion-studio{margin-top:18px;border-top:1px solid rgba(124,58,237,.25);padding-top:14px}
#motion-canvas{width:100%;aspect-ratio:16/9;border-radius:16px;background:#f5f3ff;
border:1px solid rgba(124,58,237,.3);display:block}
#motion-scrub{width:100%;accent-color:#7c3aed}
.motion-shots{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.motion-shots span{font-size:12px;padding:4px 9px;border-radius:999px;
background:rgba(124,58,237,.12);border:1px solid rgba(124,58,237,.3)}
@media(prefers-reduced-motion:reduce){.page.active,.msg,.motion-stagger>*{animation:none!important}
button,.door,.navbtn,#home-rooms button{transition:none!important}}
html[data-motion="off"] .page.active,html[data-motion="off"] .msg,
html[data-motion="off"] .motion-stagger>*{animation:none!important}
html[data-motion="off"] *{transition:none!important}
"""

MOTION_HTML = r"""
<div class="motion-studio" id="motion-studio">
<h3>🎞 Motion &amp; video studio</h3>
<p class="muted">Programmatic video: write scenes, pick one of 15 motion styles,
play/scrub the timeline with kinetic captions and a synthesized beat, then export.
Export is honest — WebM is recorded live in your browser (canvas + MediaRecorder),
JSON/SRT/VTT/PNG always download; there is no server MP4 renderer.</p>
<div class="setgrid">
<label class="wide">Scenes (one per line)<textarea id="motion-scenes" rows="3">Devon wakes up in her home
She builds your whole day
You just talk, she does it</textarea></label>
<label>Style<select id="motion-style"></select></label>
<label>Beat (bpm)<input id="motion-bpm" type="number" min="40" max="200" value="96"></label>
</div>
<canvas id="motion-canvas" width="960" height="540" aria-label="Motion video preview"></canvas>
<input id="motion-scrub" type="range" min="0" max="1000" value="0" aria-label="Scrub timeline">
<div class="rowbtns">
<button class="mini" id="motion-play" type="button">▶ Play with beat</button>
<button class="mini" id="motion-export" type="button">⬇ Export WebM</button>
<button class="mini" id="motion-srt" type="button">⬇ Captions SRT</button>
<button class="mini" id="motion-json" type="button">⬇ Timeline JSON</button>
<button class="mini" id="motion-png" type="button">⬇ PNG frame</button>
<button class="mini" id="motion-toggle" type="button">Motion: on</button>
</div>
<p class="muted" id="motion-msg"></p>
<h4>Shot list</h4><div class="motion-shots" id="motion-shots"></div>
</div>
"""

MOTION_JS = r"""
/* motion-v1: spring/easing, page+micro motion, home pose, video studio */
(function(){
"use strict";
const mq=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)");
let motionOff=false;
try{motionOff=localStorage.getItem("devon-motion")==="off"}catch(e){}
const reduced=()=>motionOff||!!(mq&&mq.matches);
function applyMotion(){document.documentElement.dataset.motion=reduced()?"off":"on";
 const b=document.getElementById("motion-toggle");
 if(b)b.textContent="Motion: "+(reduced()?"off (reduced)":"on");}
const EASE={out:t=>1-Math.pow(1-t,3),inout:t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2,
 back:t=>1+2.70158*Math.pow(t-1,3)+1.70158*Math.pow(t-1,2)};
function springVal(t,k,d){k=k||170;d=d||14;const w=Math.sqrt(k),z=d/(2*Math.sqrt(k));
 if(z>=1)return 1-Math.exp(-w*t)*(1+w*t);const wd=w*Math.sqrt(1-z*z);
 return 1-Math.exp(-z*w*t)*(Math.cos(wd*t)+(z*w/wd)*Math.sin(wd*t));}
function staggerIn(root){if(reduced()||!root)return;
 [...root.children].slice(0,24).forEach((el,i)=>{
  el.animate([{opacity:0,transform:"translateY(12px) scale(.98)"},
   {opacity:1,transform:"none"}],{duration:420,delay:i*55,
   easing:"cubic-bezier(.22,1,.36,1)",fill:"backwards"});});}
function tiltDoor(el){if(reduced())return;
 el.addEventListener("pointermove",e=>{const r=el.getBoundingClientRect();
  const x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
  el.style.transform="perspective(700px) rotateY("+(x*7)+"deg) rotateX("+(-y*7)+"deg) translateY(-3px)";});
 el.addEventListener("pointerleave",()=>{el.style.transform="";});}
document.querySelectorAll(".door").forEach(tiltDoor);
/* page transition: wrap the existing showPage chain once, stagger cards */
if(typeof showPage==="function"&&!showPage._motion){
 const prev=showPage;
 showPage=function(name,fromHash){prev(name,fromHash);
  const page=document.querySelector(".page.active");
  if(page&&!reduced()){page.classList.remove("motion-stagger");
   void page.offsetWidth;page.classList.add("motion-stagger");
   staggerIn(page.querySelector(".card")||page);}
  if(name==="office")homeMotion.start();else homeMotion.stop();
  if(name==="media")studio.draw(studio.t);};
 showPage._motion=1;}
/* ---- Devon Home pose overlay: breathing glow follows live avatar_state */
const homeMotion={raf:0,
 start(){const wrap=document.getElementById("office-wrap");if(!wrap||this.raf)return;
  let glow=document.getElementById("home-motion-glow");
  if(!glow){glow=document.createElement("div");glow.id="home-motion-glow";wrap.appendChild(glow);}
  const step=now=>{const st=(window.homeState&&homeState.avatar_state)||
     ((typeof homeState!=="undefined"&&homeState)||{}).avatar_state||"idle";
   const t=now/1000;
   if(reduced()){glow.style.opacity=.35;}
   else{const bob=st==="celebrate"?Math.abs(Math.sin(t*5))*.08:Math.sin(t*1.6)*.03;
    glow.style.setProperty("--hy",(38-bob*100)+"%");
    glow.style.setProperty("--hx",(50+Math.sin(t*.8)*(st==="thinking"?7:3))+"%");
    glow.style.opacity=st==="blocked"?.3:st==="celebrate"?.95:.65;}
   if(document.getElementById("page-office").classList.contains("active"))
     this.raf=requestAnimationFrame(step);else this.raf=0;};
  this.raf=requestAnimationFrame(step);},
 stop(){if(this.raf)cancelAnimationFrame(this.raf);this.raf=0;}};
window.homeMotion=homeMotion;
/* ---- video studio: deterministic renderAt(t), kinetic captions, beat */
const STYLES=__STYLES__;
const SHOTS=["wide","closeup","orbit","tracking","hero","top"];
const CAM={wide:"slow push-in",closeup:"gentle handheld drift",orbit:"180 orbit",
 tracking:"lateral track",hero:"low-angle rise",top:"overhead slide"};
const $=id=>document.getElementById(id);
const studio={t:0,playing:false,raf:0,ctx:null,
 scenes(){const lines=($("motion-scenes").value||"Devon").split("\n")
   .map(s=>s.trim()).filter(Boolean).slice(0,24);
  return (lines.length?lines:["Devon"]).map((text,i)=>({text,dur:2.5,
   start:i*2.5,end:(i+1)*2.5,shot:SHOTS[i%SHOTS.length]}));},
 style(){return STYLES.find(s=>s.id===$("motion-style").value)||STYLES[9];},
 duration(){return this.scenes().length*2.5;},
 timeline(){const sc=this.scenes(),st=this.style();
  return {style:st.id,fps:30,bpm:+$("motion-bpm").value||96,
   duration:this.duration(),scenes:sc,
   shot_list:sc.map((s,i)=>({scene:i+1,shot:s.shot,camera:CAM[s.shot],at:s.start})),
   export:{browser:"webm-canvas-captureStream-MediaRecorder",
    honest:"no server MP4 renderer"}};},
 srt(){const f=s=>{const ms=Math.round(s*1000);
   const p=(n,l)=>String(n).padStart(l,"0");
   return p(ms/36e5|0,2)+":"+p(ms/6e4%60|0,2)+":"+p(ms/1e3%60,2)+","+p(ms%1000,3);};
  return this.scenes().map((s,i)=>(i+1)+"\n"+f(s.start)+" --> "+f(s.end)+"\n"+s.text).join("\n\n")+"\n";},
 renderAt(t){ /* pure frame-at-time: same t, same frame (scrub/export) */
  const cv=$("motion-canvas");if(!cv)return;const g=cv.getContext("2d");
  const W=cv.width,H=cv.height,st=this.style(),sc=this.scenes();
  const cur=sc.find(s=>t>=s.start&&t<s.end)||sc[sc.length-1];
  const local=Math.min(1,Math.max(0,(t-cur.start)/cur.dur));
  const grad=g.createLinearGradient(0,0,W,H);
  grad.addColorStop(0,st.palette[0]);grad.addColorStop(1,st.palette[1]);
  g.fillStyle=grad;g.fillRect(0,0,W,H);
  const dark=st.palette[0].startsWith("#0")||st.palette[0].startsWith("#1");
  for(let i=0;i<7;i++){const ph=reduced()?0:Math.sin(t*1.3+i*1.7);
   g.beginPath();g.fillStyle=st.palette[i%3]+"55";
   g.arc(W*(.12+i*.13)+ph*18,H*(.24+(i%3)*.2)+Math.cos(t+i)*12,
     44+26*Math.sin(i*2.1+t*(reduced()?0:.7)),0,7);g.fill();}
  /* Devon orb: spring entrance + breathing, camera push-in scale */
  const enter=reduced()?1:springVal(local*1.4);
  const zoom=cur.shot==="wide"?1+local*.14:cur.shot==="closeup"?1.22:1.05;
  const cx=W/2,cy=H*.4,r=86*enter*zoom;
  const og=g.createRadialGradient(cx-r*.3,cy-r*.3,r*.1,cx,cy,r);
  og.addColorStop(0,"#ffffff");og.addColorStop(.45,st.palette[2]);
  og.addColorStop(1,st.palette[1]);g.fillStyle=og;
  g.beginPath();g.arc(cx,cy+(reduced()?0:Math.sin(t*1.6)*7),Math.max(1,r),0,7);g.fill();
  g.fillStyle=dark?"#fff":"#2e1065";g.textAlign="center";
  g.font="700 30px system-ui";g.fillText("Devon",cx,cy+10);
  /* kinetic caption: words pop in sequence, current word highlighted */
  const words=cur.text.split(/\s+/),step=cur.dur/Math.max(1,words.length);
  const active=Math.min(words.length-1,Math.floor((t-cur.start)/step));
  g.font="800 44px system-ui";
  const widths=words.map(w=>g.measureText(w+" ").width);
  let x=cx-widths.reduce((a,b)=>a+b,0)/2;
  words.forEach((w,i)=>{const pop=reduced()?1:
     springVal(Math.max(0,(t-cur.start-i*step)*3));
   g.save();g.translate(x+widths[i]/2,H*.78);g.scale(pop,pop);
   g.fillStyle=i===active?st.palette[2]:(dark?"#fff":"#2e1065");
   g.fillText(w,0,0);g.restore();x+=widths[i];});
  g.font="600 19px system-ui";g.fillStyle=dark?"#e2e8f0":"#5b21b6";
  g.fillText(cur.shot+" · "+CAM[cur.shot]+" · "+st.label,cx,H-26);
  $("motion-scrub").value=Math.round(1000*t/this.duration());
  $("motion-shots").innerHTML=this.timeline().shot_list.map(s=>
   "<span>"+s.scene+". "+s.shot+" · "+s.camera+"</span>").join("");},
 draw(t){this.t=Math.max(0,Math.min(this.duration(),t));this.renderAt(this.t);},
 beat(from,to){ /* Tone-style transport: kick/hat/bass/chord via WebAudio */
  const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;
  this.ctx=this.ctx||new AC();const ac=this.ctx,bpm=+$("motion-bpm").value||96,
   spb=60/bpm,roots=[220,174.61,196,164.81],t0=ac.currentTime+.05;
  const tone=(f,at,dur,gain,type)=>{const o=ac.createOscillator(),
   gn=ac.createGain();o.type=type||"sine";o.frequency.value=f;
   gn.gain.setValueAtTime(gain,t0+at);
   gn.gain.exponentialRampToValueAtTime(.001,t0+at+dur);
   o.connect(gn).connect(ac.destination);o.start(t0+at);o.stop(t0+at+dur);};
  for(let bar=0;bar*4*spb<to-from;bar++){const root=roots[bar%4],b=bar*4*spb;
   [0,3,7].forEach(semi=>tone(root*Math.pow(2,semi/12),b,4*spb,.05,"triangle"));
   for(let beat=0;beat<4;beat++){const bt=b+beat*spb;
    tone(58,bt,.16,.4);tone(6800,bt+spb/2,.04,.05,"square");
    if(beat%2===0)tone(root/2,bt,spb,.22,"triangle");}}},
 play(){if(this.playing){this.pause();return;}
  this.playing=true;$("motion-play").textContent="⏸ Pause";
  const startT=this.t>=this.duration()?0:this.t,wall=performance.now();
  this.beat(startT,this.duration());
  const step=now=>{if(!this.playing)return;
   const t=startT+(now-wall)/1000;
   if(t>=this.duration()){this.draw(this.duration());this.pause();return;}
   this.draw(t);this.raf=requestAnimationFrame(step);};
  this.raf=requestAnimationFrame(step);},
 pause(){this.playing=false;cancelAnimationFrame(this.raf);
  $("motion-play").textContent="▶ Play with beat";},
 download(name,blob){const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),4000);},
 async exportWebM(){const cv=$("motion-canvas"),msg=$("motion-msg");
  if(!cv.captureStream||typeof MediaRecorder==="undefined"){
   msg.textContent="This browser cannot record WebM (no captureStream/MediaRecorder) — SRT/JSON/PNG downloads still work. No server MP4 is faked.";
   return;}
  const stream=cv.captureStream(30),chunks=[];
  let rec;try{rec=new MediaRecorder(stream,{mimeType:"video/webm"});}
  catch(e){rec=new MediaRecorder(stream);}
  rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
  rec.onstop=()=>{this.download("devon-motion.webm",
    new Blob(chunks,{type:"video/webm"}));
   msg.textContent="WebM exported from the live canvas recording.";};
  msg.textContent="Recording WebM in your browser…";rec.start();
  this.draw(0);this.play();
  setTimeout(()=>{this.pause();rec.stop();},this.duration()*1000+250);}
};
window.DevonMotion={ease:EASE,spring:springVal,reduced,staggerIn,tiltDoor,
 studio,homeMotion,renderAt:t=>studio.renderAt(t)};
function initStudio(){const sel=$("motion-style");if(!sel||sel.options.length)return;
 STYLES.forEach(s=>{const o=document.createElement("option");
  o.value=s.id;o.textContent=s.label;sel.appendChild(o);});
 sel.value="aurora-glass";
 ["motion-scenes","motion-style","motion-bpm"].forEach(id=>
  $(id).addEventListener("input",()=>studio.draw(studio.t)));
 $("motion-scrub").addEventListener("input",e=>
  studio.draw(studio.duration()*e.target.value/1000));
 $("motion-play").onclick=()=>studio.play();
 $("motion-export").onclick=()=>studio.exportWebM();
 $("motion-srt").onclick=()=>studio.download("devon-captions.srt",
   new Blob([studio.srt()],{type:"text/plain"}));
 $("motion-json").onclick=()=>studio.download("devon-timeline.json",
   new Blob([JSON.stringify(studio.timeline(),null,2)],{type:"application/json"}));
 $("motion-png").onclick=()=>$("motion-canvas").toBlob(b=>
   studio.download("devon-frame.png",b));
 $("motion-toggle").onclick=()=>{motionOff=!motionOff;
  try{localStorage.setItem("devon-motion",motionOff?"off":"on")}catch(e){}
  applyMotion();studio.draw(studio.t);};
 applyMotion();studio.draw(1.2);}
if(document.readyState==="loading")
 document.addEventListener("DOMContentLoaded",initStudio);else initStudio();
})();
"""

import json as _json
MOTION_JS = MOTION_JS.replace("__STYLES__", _json.dumps(STYLES))
