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

_ENCLOSED = {}
for _i in range(10):  # NFKC misses these enclosed digit families
    _ENCLOSED[0x24F5+_i] = str(_i+1)      # double circled 1-10
    _ENCLOSED[0x2776+_i] = str(_i+1)      # dingbat negative circled
    _ENCLOSED[0x2780+_i] = str(_i+1)      # dingbat circled sans
    _ENCLOSED[0x278A+_i] = str(_i+1)      # dingbat negative sans
for _i in range(10):
    _ENCLOSED[0x24EB+_i] = str(11+_i)     # negative circled 11-20
_ENCLOSED[0x24FF] = "0"; _ENCLOSED[0x1F10B] = "0"; _ENCLOSED[0x1F10C] = "0"
for _i in range(26):  # negative circled/squared letters NFKC misses
    _ENCLOSED[0x1F150+_i] = chr(65+_i)
    _ENCLOSED[0x1F170+_i] = chr(65+_i)
for _i, _v in enumerate((10,20,30,40,50,60,70,80)):
    _ENCLOSED[0x3248+_i] = str(_v)        # circled on black square
_CIRCLES = ("\u25cb-\u25ef\u25f4-\u25f7\u29be\u29bf\u2b24\u26aa-\u26ac"
            "\u2295-\u229d\u29b5-\u29c3\U0001f534\U0001f535\U0001f7e0-\U0001f7e4"
            "\u25ce\u25c9\u2b55\U0001f518\u23fa\u274d\u2686-\u2689\u25cc")
def _fold_circles(t):
    """Enclosed alphanumerics fold to plain text; decorative circles
    between word chars act as a dash separator (password●x redacts),
    elsewhere they are spacing, never silent width."""
    t = "".join(_ENCLOSED.get(ord(c), c) for c in t)
    t = "".join(chr(65+ord(c)-0x1F1E6) if 0x1F1E6 <= ord(c) <= 0x1F1FF
                else c for c in t)  # regional indicators fold to letters
    t = re.sub(r"\(([A-Za-z0-9])\)(?=[A-Za-z0-9])", r"\1", t)
    t = re.sub(r"(?<=[A-Za-z0-9])\(([A-Za-z0-9])\)", r"\1", t)
    for kw in ("password", "passwd", "secret", "token", "access", "api", "key"):
        pat = ("[" + _CIRCLES + r"]*").join(kw)
        t = re.sub(pat, kw, t, flags=re.I)  # circle inside keyword rejoins
    t = re.sub(r"(?<=[A-Za-z0-9])\s*[" + _CIRCLES + r"]+\s*(?=[A-Za-z0-9])",
               " - ", t)
    return re.sub(r"[" + _CIRCLES + r"]+", " ", t)

def _clean(text):
    t = str(text or "")
    for _ in range(4):  # multi-encoded entities decode too
        t = _html.unescape(t)
    t = unicodedata.normalize("NFKC", t)  # fullwidth/math/circled/small forms
    t = _fold_circles(t)
    t = t.replace("\u017f", "s").replace("\u212a", "K").replace("\u2800", " ")
    t = re.sub(r"[\u2010-\u2015\u2212\uff0d\ufe63\u2043\u2e3a\u2e3b\uff70\u2017]", "-", t)
    t = re.sub(r"<[^>]*>", "", t)
    t = t.replace("\t", " ")
    t = re.sub(r"[\u00ad\u034f\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufe00-\ufe0f\u061c\u20d0-\u20f0\ufffd\U000e0000-\U000e007f\U000e0100-\U000e01ef\x00-\x1f\x7f]", "", t)
    t = re.sub(r"(?<=[A-Za-z])\u0301(?=[A-Za-z\-])", "", t)
    kw = (r"(?:p[a\u0430]ssw[o\u043e]rds?|passwd|pwd|secret(?:[\s_\-]*key)?|"
          r"api[\s_\.\-/+:]*keys?|access[\s_\-]*token|tokens?)")
    t = re.sub(r"(?i)(?<![A-Za-z0-9_])" + kw +
               r"(?:\s*(?:is|[:=]+|->|-)) +\s*\S+".replace(" +", "+"), "[redacted]", t)
    t = re.sub(r"(?i)(?:sk|ghp|gho|github_pat|xox[baprs]|hf|glpat|npm|whsec|shpat|xai|gsk|dckr_pat)[-_][A-Za-z0-9_\-]{6,}",
               "[redacted]", t)
    t = re.sub(r"(?:ASIA[0-9A-Z]{16}|SG\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}|ya29\.[A-Za-z0-9_\-]{10,})",
               "[redacted]", t)
    t = re.sub(r"\b(?:\d[ \-\.]?){12,18}\d\b",
               lambda m: "[redacted]" if sum(c.isdigit() for c in m.group()) >= 13 else m.group(), t)
    t = re.sub(r"\bsk-\s+[A-Za-z0-9_\-]{8,}\b", "[redacted]", t)
    t = re.sub(r"AKIA[0-9A-Z]{16}", "[redacted]", t)
    t = re.sub(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}\b",
               "[redacted]", t)
    t = re.sub(r"\b[A-Za-z0-9_\-]{28,}\b",
               lambda m: "[redacted]" if (any(c.isdigit() for c in m.group())
               and any(c.isalpha() for c in m.group()))
               or (len(m.group()) >= 36 and any(c.isupper() for c in m.group())
                   and any(c.islower() for c in m.group())) else m.group(), t)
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
    if isinstance(scenes, (bytes, dict)) or isinstance(scenes, (int, float)):
        raise TypeError("scenes must be a list of scene texts/dicts")
    scenes = [scenes] if isinstance(scenes, str) else list(scenes or [])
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
                    "transition": (_clean(sc.get("transition"))[:40]
                                   if _clean(sc.get("transition")) else "spring-cut")})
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
            "variants": export_variants(scenes),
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
               0 if unicodedata.combining(c) or c == "\u200d"
               or unicodedata.category(c) in ("Mn", "Mc", "Me") else 1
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

_RTL = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff\U00010d00-\U00010d8f\U0001e900-\U0001e95f]")
def _direction(text):
    """Strong-direction verdict for a caption: rtl when RTL letters
    dominate, mixed when both scripts are present, else ltr."""
    rtl = len(_RTL.findall(text or ""))
    ltr = sum(1 for c in (text or "") if c.isalpha() and not _RTL.match(c))
    if rtl and rtl > ltr: return "rtl"
    if rtl: return "mixed"
    return "ltr"

def _em_width(text):
    """Conservative bold-glyph width estimate in em (W/M near 1em)."""
    w = 0.0
    for c in text:
        if unicodedata.east_asian_width(c) in "WF": w += 1.0
        elif unicodedata.combining(c) or c == "\u200d": pass
        elif c in "WM@%": w += 1.16
        elif c in "mw": w += 1.06
        elif c in "OQ": w += .84
        elif c.isupper(): w += 1.02 if ord(c) > 0x24f else .82
        elif c.isdigit(): w += .64
        elif c in "iljtf.,:;'|! ": w += .36
        elif _RTL.match(c): w += .58
        elif ord(c) >= 0x1F300: w += 1.15
        elif c.isalpha(): w += .92 if ord(c) > 0x24f else .68
        else: w += .92
    return w

def _render_spec(v, fits):
    """Deterministic canvas render geometry for one variant: the
    pixel plan the browser canvas draws (orb radius is the base;
    camera zoom/spring may scale it up to ~1.39x inside the safe zone) (safe rect, caption box with
    per-line y positions inside the safe zone, orb, fonts). Overflow
    scenes keep their verdict; lines beyond the caption box are counted
    in overflow_lines, never silently dropped from the plan."""
    W, H, safe = v["w"], v["h"], v["safe"]
    sx, sy = round(safe["side"] * W), round(safe["top"] * H)
    sw, sh = W - 2 * sx, H - sy - round(safe["bottom"] * H)
    font = max(18, int(sw / (v["caption_chars"] * 0.68)))
    line_h = round(font * 1.28)
    box_h = line_h * v["caption_lines"]
    box_y = sy + sh - box_h
    scenes = []
    for f in fits:
        shown = f["lines"][:v["caption_lines"]]
        scenes.append({"scene": f["scene"], "fits": f["fits"],
                       "overflow_lines": f["overflow_lines"],
                       "overflow_text": f["lines"][v["caption_lines"]:],
                       "direction": f.get("direction", "ltr"),
                       "lines": [{"text": t, "x": W // 2,
                                  "direction": _direction(t),
                                  "y": box_y + line_h * (i + 1) - round(font * .28)}
                                 for i, t in enumerate(shown)]})
    return {"canvas": {"w": W, "h": H},
            "safe_rect": {"x": sx, "y": sy, "w": sw, "h": sh},
            "caption_box": {"x": sx, "y": box_y, "w": sw, "h": box_h,
                            "font_px": font, "line_height": line_h,
                            "max_lines": v["caption_lines"]},
            "orb": {"cx": W // 2, "cy": round(sy + sh * .38),
                    "r": round(min(W, H) * .16)},
            "title_font_px": round(min(W, H) * .045),
            "scenes": scenes,
            "honest": "browser canvas renders at canvas.w x canvas.h; "
                      "WebM is recorded live from that canvas, "
                      "no server MP4 renderer"}

def variant_render_plan(scenes, variant_id):
    """Render plan for one named variant (vertical|portrait|square|wide)."""
    for v in export_variants(scenes):
        if v["id"] == variant_id:
            return {"variant": v["id"], "label": v["label"],
                    "platforms": v["platforms"], "all_fit": v["all_fit"],
                    "dropped_scenes": v["dropped_scenes"],
                    "truncated_scenes": v["truncated_scenes"],
                    "render": v["render"]}
    raise ValueError(f"unknown variant {variant_id!r}")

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
            sw = v["w"] - 2 * round(v["safe"]["side"] * v["w"])
            font = max(18, int(sw / (v["caption_chars"] * 0.68)))
            raw_widest = max((_em_width(l) for l in lines), default=0) * font
            widest = raw_widest * 1.12  # font-metric safety margin
            fits.append({"scene": i + 1, "lines": lines,
                         "direction": _direction(t),
                         "raw_est_width_px": round(raw_widest),
                         "fits": len(lines) <= v["caption_lines"] and widest <= sw,
                         "width_overflow": widest > sw,
                         "est_width_px": round(widest),
                         "overflow_lines": max(0, len(lines) - v["caption_lines"])})
        out.append({**copy.deepcopy(v), "aspect": round(v["w"] / v["h"], 4),
                    "input_scenes": len(raw),
                    "dropped_scenes": max(0, len(raw) - 24),
                    "truncated_scenes": truncated,
                    "caption_y": round(1 - v["safe"]["bottom"], 3),
                    "render": _render_spec(v, fits),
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
    return ("motion-v5: spring/easing/stagger + reduced-motion toggle, "
            "page transitions + micro-interactions, Devon Home pose "
            "animation, video studio timeline/kinetic captions/Tone-style "
            "audio, 15 styles, honest WebM/JSON/SRT/VTT/PNG export, "
            "4 platform variants 9:16/4:5/1:1/16:9 rendered on the "
            "browser canvas at full variant size with safe-zone guides "
            "+ caption-fit verdicts, RTL caption direction, "
            "fullwidth/API-KEY/entity-parity cleaners, enclosed/decorative-"
            "circle folding, canvas shrink verdicts")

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
    if len(parts) > 24:
        lines.append(f"({len(parts)-24} scene(s) dropped — 24 max, flagged not hidden.)")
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
#motion-canvas{width:auto;height:auto;max-width:100%;max-height:72vh;margin:0 auto;
aspect-ratio:16/9;border-radius:16px;background:#f5f3ff;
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
JSON/SRT/VTT/PNG always download; there is no server MP4 renderer. Pick an export size and the canvas itself renders at that variant's full pixel size with its safe zone outlined — captions that overflow the safe zone are flagged on-canvas, never silently truncated.</p>
<div class="setgrid">
<label class="wide">Scenes (one per line)<textarea id="motion-scenes" rows="3">Devon wakes up in her home
She builds your whole day
You just talk, she does it</textarea></label>
<label>Style<select id="motion-style"></select></label>
<label>Export size<select id="motion-variant">
<option value="wide">Wide 16:9 · YouTube/X</option>
<option value="vertical">Vertical 9:16 · TikTok/Reels/Shorts</option>
<option value="portrait">Portrait 4:5 · Feed</option>
<option value="square">Square 1:1 · Feed/X</option>
</select></label>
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
const VARIANTS={wide:{w:1920,h:1080,chars:42,lines:2,safe:{top:.06,bottom:.12,side:.05}},
vertical:{w:1080,h:1920,chars:24,lines:3,safe:{top:.12,bottom:.22,side:.06}},
portrait:{w:1080,h:1350,chars:30,lines:3,safe:{top:.08,bottom:.14,side:.06}},
square:{w:1080,h:1080,chars:32,lines:3,safe:{top:.08,bottom:.14,side:.06}}};
const SHOTS=["wide","closeup","orbit","tracking","hero","top"];
const CAM={wide:"slow push-in",closeup:"gentle handheld drift",orbit:"180 orbit",
 tracking:"lateral track",hero:"low-angle rise",top:"overhead slide"};
const $=id=>document.getElementById(id);
const ENT={amp:"&",lt:"<",gt:">",quot:'"',apos:"'",nbsp:" ",ensp:" ",emsp:" ",
thinsp:" ",hairsp:" ",ThickSpace:"\u205f\u200a",ThinSpace:" ",VeryThinSpace:" ",
MediumSpace:" ",ZeroWidthSpace:"\u200b",Tab:"\t",NewLine:"\n",colon:":",semi:";",
comma:",",period:".",sol:"/",bsol:"\\",vert:"|",verbar:"|",VerticalLine:"|",
Vert:"\u2016",num:"#",ast:"*",midast:"*",plus:"+",equals:"=",
lowbar:"_",UnderBar:"_",hyphen:"-",dash:"-",ndash:"\u2013",mdash:"\u2014",
minus:"\u2212",horbar:"\u2015",HorizontalLine:"\u2500",lpar:"(",rpar:")",
lsqb:"[",rsqb:"]",lcub:"{",rcub:"}",Hat:"^",grave:"`",DiacriticalGrave:"`",
tilde:"\u02dc",DiacriticalTilde:"\u02dc",macr:"\u00af",oline:"\u203e",OverBar:"\u203e",
quest:"?",excl:"!",commat:"@",percnt:"%",dollar:"$",lsquo:"\u2018",rsquo:"\u2019",
ldquo:"\u201c",rdquo:"\u201d",sbquo:"\u201a",bdquo:"\u201e",lsaquo:"\u2039",
rsaquo:"\u203a",laquo:"\u00ab",raquo:"\u00bb",prime:"\u2032",Prime:"\u2033",
hellip:"\u2026",bull:"\u2022",middot:"\u00b7",centerdot:"\u00b7",shy:"\u00ad",
zwnj:"\u200c",zwj:"\u200d",lrm:"\u200e",rlm:"\u200f",fjlig:"fj",circledS:"\u24c8",
alpha:"\u03b1",beta:"\u03b2",gamma:"\u03b3",delta:"\u03b4",epsilon:"\u03b5",
lambda:"\u03bb",mu:"\u03bc",pi:"\u03c0",sigma:"\u03c3",tau:"\u03c4",omega:"\u03c9",
Alpha:"\u0391",Beta:"\u0392",Gamma:"\u0393",Delta:"\u0394",Omega:"\u03a9",
infin:"\u221e",ne:"\u2260",le:"\u2264",ge:"\u2265",times:"\u00d7",divide:"\u00f7",
plusmn:"\u00b1",deg:"\u00b0",micro:"\u00b5",para:"\u00b6",sect:"\u00a7",
copy:"\u00a9",reg:"\u00ae",trade:"\u2122",euro:"\u20ac",pound:"\u00a3",yen:"\u00a5",
cent:"\u00a2",curren:"\u00a4",brvbar:"\u00a6",uml:"\u00a8",ordf:"\u00aa",ordm:"\u00ba",
iexcl:"\u00a1",iquest:"\u00bf",szlig:"\u00df",agrave:"\u00e0",aacute:"\u00e1",
eacute:"\u00e9",ccedil:"\u00e7",ntilde:"\u00f1",ouml:"\u00f6",uuml:"\u00fc",
AElig:"\u00c6",OElig:"\u0152",aelig:"\u00e6",oelig:"\u0153",aring:"\u00e5",
oslash:"\u00f8",eth:"\u00f0",thorn:"\u00fe",yuml:"\u00ff",rarr:"\u2192",larr:"\u2190",
uarr:"\u2191",darr:"\u2193",harr:"\u2194",spades:"\u2660",clubs:"\u2663",
hearts:"\u2665",diams:"\u2666",check:"\u2713",cross:"\u2717",star:"\u2606",
starf:"\u2605",phone:"\u260e",female:"\u2640",male:"\u2642",
NoBreak:"\u2060",numsp:"\u2007",puncsp:"\u2008",emsp13:"\u2004",emsp14:"\u2005",
NegativeThinSpace:"\u200b",NegativeMediumSpace:"\u200b",
NegativeThickSpace:"\u200b",NegativeVeryThinSpace:"\u200b",
ApplyFunction:"\u2061",InvisibleTimes:"\u2062",InvisibleComma:"\u2063",
notin:"\u2209",not:"\u00ac"};
for(const ch of "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
 for(const suf of ["opf","scr","fr"])ENT[ch+suf]=ch;
const studio={t:0,playing:false,raf:0,ctx:null,
 decodeEntities(t){let u=String(t||"");
  for(let i=0;i<4;i++){ /* multi-encoded too; textarea RCDATA decodes
     every HTML5 named entity exactly like Python html.unescape */
   try{const ta=document.createElement("textarea");
    ta.innerHTML=u.replace(/</g,"&lt;");u=ta.value;continue;}
   catch(e){/* node/stub fallback: numeric + separator/symbol map */}
   const c1={128:0x20ac,130:0x201a,131:0x0192,132:0x201e,133:0x2026,
    134:0x2020,135:0x2021,136:0x02c6,137:0x2030,138:0x0160,139:0x2039,
    140:0x0152,142:0x017d,145:0x2018,146:0x2019,147:0x201c,148:0x201d,
    149:0x2022,150:0x2013,151:0x2014,152:0x02dc,153:0x2122,154:0x0161,
    155:0x203a,156:0x0153,158:0x017e,159:0x0178};
   const chr=n=>(!n||n>0x10ffff||(n>=0xd800&&n<=0xdfff))?"\ufffd":
     String.fromCodePoint(c1[n]||n);
   u=u.replace(/&#x([0-9a-f]+);?/gi,(m,h)=>chr(parseInt(h,16)))
    .replace(/&#(\d+);?/g,(m,d)=>chr(+d))
    .replace(/&([A-Za-z][A-Za-z0-9]+);/g,(m,n)=>ENT[n]!==undefined?ENT[n]:m)
    .replace(/&(nbsp|amp|lt|gt|quot|copy|reg|not)(?!;)/g,(m,n)=>ENT[n]);}
  return u;},
 foldCircles(t){let out="";
  for(const c of t){const cp=c.codePointAt(0);
   if(cp>=0x24f5&&cp<=0x24fe)out+=String(cp-0x24f5+1);
   else if(cp>=0x2776&&cp<=0x277f)out+=String(cp-0x2776+1);
   else if(cp>=0x2780&&cp<=0x2789)out+=String(cp-0x2780+1);
   else if(cp>=0x278a&&cp<=0x2793)out+=String(cp-0x278a+1);
   else if(cp>=0x24eb&&cp<=0x24f4)out+=String(cp-0x24eb+11);
   else if(cp===0x24ff||cp===0x1f10b||cp===0x1f10c)out+="0";
   else if(cp>=0x1f150&&cp<=0x1f169)out+=String.fromCharCode(65+cp-0x1f150);
   else if(cp>=0x1f170&&cp<=0x1f189)out+=String.fromCharCode(65+cp-0x1f170);
   else if(cp>=0x3248&&cp<=0x324f)out+=String((cp-0x3248+1)*10);
   else out+=c;}
  const circ="[\\u25cb-\\u25ef\\u25f4-\\u25f7\\u29be\\u29bf\\u2b24\\u26aa-\\u26ac\\u2295-\\u229d\\u29b5-\\u29c3\\u{1f534}\\u{1f535}\\u{1f7e0}-\\u{1f7e4}\\u25ce\\u25c9\\u2b55\\u{1f518}\\u23fa\\u274d\\u2686-\\u2689\\u25cc]";
  out=[...out].map(c=>{const cp=c.codePointAt(0);
   return cp>=0x1f1e6&&cp<=0x1f1ff?String.fromCharCode(65+cp-0x1f1e6):c;}).join("");
  out=out.replace(/\(([A-Za-z0-9])\)(?=[A-Za-z0-9])/g,"$1")
         .replace(/(?<=[A-Za-z0-9])\(([A-Za-z0-9])\)/g,"$1");
  for(const kw of ["password","passwd","secret","token","access","api","key"])
   out=out.replace(new RegExp(kw.split("").join(circ+"*"),"giu"),kw);
  return out.replace(new RegExp("([A-Za-z0-9])\\s*"+circ+"+\\s*(?=[A-Za-z0-9])","gu"),"$1 - ")
            .replace(new RegExp(circ+"+","gu")," ");},
 clean(t){let u=this.foldCircles(this.decodeEntities(t).normalize("NFKC"))
   .replace(/\t/g," ");
  u=u.replace(/\u017f/g,"s").replace(/\u212a/g,"K").replace(/\u2800/g," ");
  return u.replace(/[\u2010-\u2015\u2212\uff0d\ufe63\u2043\u2e3a\u2e3b\uff70\u2017]/g,"-").replace(/<[^>]*>/g,"")
   .replace(/[\u00ad\u034f\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufe00-\ufe0f\u061c\u20d0-\u20f0\ufffd\u{e0000}-\u{e007f}\u{e0100}-\u{e01ef}\x00-\x1f\x7f]/gu,"")
   .replace(/([A-Za-z])\u0301(?=[A-Za-z-])/g,"$1")
   .replace(/(?<![A-Za-z0-9_])(?:p[a\u0430]ssw[o\u043e]rds?|passwd|pwd|secret(?:[\s_-]*key)?|api[\s_.\-/+:]*keys?|access[\s_-]*token|tokens?)(?:\s*(?:is|[:=]+|->|-))+\s*\S+/gi,"[redacted]")
   .replace(/(?:sk|ghp|gho|github_pat|xox[baprs]|hf|glpat|npm|whsec|shpat|xai|gsk|dckr_pat)[-_][A-Za-z0-9_\-]{6,}/gi,"[redacted]")
   .replace(/\bsk-\s+[A-Za-z0-9_\-]{8,}\b/g,"[redacted]")
   .replace(/(?:ASIA[0-9A-Z]{16}|SG\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}|ya29\.[A-Za-z0-9_\-]{10,})/g,"[redacted]")
   .replace(/\b(?:\d[ \-\.]?){12,18}\d\b/g,m=>m.replace(/\D/g,"").length>=13?"[redacted]":m)
   .replace(/AKIA[0-9A-Z]{16}/g,"[redacted]")
   .replace(/\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}\b/g,"[redacted]")
   .replace(/\b[A-Za-z0-9_\-]{28,}\b/g,m=>(/\d/.test(m)&&/[A-Za-z]/.test(m))||
     (m.length>=36&&/[A-Z]/.test(m)&&/[a-z]/.test(m))?"[redacted]":m)
   .trim().slice(0,240);},
 scenes(){if(this.recording&&this.recScenes)return this.recScenes;
  const raw=($("motion-scenes").value||"Devon").split("\n");
  this.truncated=raw.filter(s=>s.trim().length>240).length;
  const all=raw.map(s=>this.clean(s)).filter(Boolean);
  this.dropped=Math.max(0,all.length-24);
  const lines=all.slice(0,24);
  return (lines.length?lines:["Devon"]).map((text,i)=>({text,dur:2.5,
   start:i*2.5,end:(i+1)*2.5,shot:SHOTS[i%SHOTS.length]}));},
 style(){return STYLES.find(s=>s.id===$("motion-style").value)||STYLES[9];},
 variantId(){if(this.recording&&this.recVariant)return this.recVariant;
  const v=$("motion-variant");return (v&&VARIANTS[v.value])?v.value:"wide";},
 variant(){return VARIANTS[this.variantId()];},
 applyVariant(){const cv=$("motion-canvas"),v=this.variant();if(!cv||this.recording)return;
  if(cv.width!==v.w||cv.height!==v.h){cv.width=v.w;cv.height=v.h;}
  cv.style.aspectRatio=v.w+"/"+v.h;
  cv.setAttribute("aria-label","Motion video preview "+v.w+"x"+v.h);},
 dispW(t){let w=0;for(const c of t){const cp=c.codePointAt(0);
   if(/\p{M}/u.test(c)||cp===0x200d||cp===0xfe0f)w+=0;
   else if((cp>=0x1100&&cp<=0x115f)||(cp>=0x2e80&&cp<=0x303e)||
    (cp>=0x3041&&cp<=0x33ff)||(cp>=0x3400&&cp<=0x4dbf)||(cp>=0x4e00&&cp<=0x9fff)||
    (cp>=0xa000&&cp<=0xa4cf)||(cp>=0xac00&&cp<=0xd7a3)||(cp>=0xf900&&cp<=0xfaff)||
    (cp>=0xfe30&&cp<=0xfe6f)||(cp>=0xff00&&cp<=0xff60)||(cp>=0xffe0&&cp<=0xffe6)||
    (cp>=0x1f300&&cp<=0x1faff)||cp>=0x20000||cp===0x2b1b||cp===0x231b||
    cp===0x2b50||cp===0x2b55||(cp>=0x2600&&cp<=0x27bf)||(cp>=0x23e9&&cp<=0x23fa)||(cp>=0x2b00&&cp<=0x2bff))w+=2;
   else w+=1;}return w;},
 graphemes(t){try{return [...new Intl.Segmenter(undefined,{granularity:"grapheme"}).segment(t)].map(x=>x.segment);}
  catch(e){return [...t];}},
 wrapCaption(text,chars){const lines=[];let cur=[];
  const curW=()=>cur.reduce((a,t)=>a+this.dispW(t.text),0)+Math.max(0,cur.length-1);
  text.split(/\s+/).filter(Boolean).forEach((word,wi)=>{
   let w=word;
   while(this.dispW(w)>chars){if(cur.length){lines.push(cur);cur=[];}
    let frag="",acc=0;const gs=this.graphemes(w);
    while(gs.length&&acc+this.dispW(gs[0])<=chars){acc+=this.dispW(gs[0]);frag+=gs.shift();}
    if(!frag)frag=gs.shift();
    lines.push([{text:frag,wi}]);w=gs.join("");}
   if(w){if(cur.length&&curW()+1+this.dispW(w)>chars){lines.push(cur);cur=[{text:w,wi}];}
    else cur.push({text:w,wi});}});
  if(cur.length)lines.push(cur);
  return lines.length?lines:[[{text:"",wi:0}]];},
 duration(){return this.scenes().length*2.5;},
 timeline(){const sc=this.scenes(),st=this.style();
  return {style:st.id,variant:this.variantId(),
   canvas:{w:this.variant().w,h:this.variant().h},
   fps:30,bpm:+$("motion-bpm").value||96,
   duration:this.duration(),scenes:sc,caption:this.lastCaption||null,
   dropped_scenes:this.dropped||0,truncated_scenes:this.truncated||0,
   shot_list:sc.map((s,i)=>({scene:i+1,shot:s.shot,camera:CAM[s.shot],at:s.start})),
   export:{browser:"webm-canvas-captureStream-MediaRecorder",
    honest:"no server MP4 renderer"}};},
 srt(){const f=s=>{const ms=Math.round(s*1000);
   const p=(n,l)=>String(n).padStart(l,"0");
   return p(ms/36e5|0,2)+":"+p(ms/6e4%60|0,2)+":"+p(ms/1e3%60,2)+","+p(ms%1000,3);};
  return this.scenes().map((s,i)=>(i+1)+"\n"+f(s.start)+" --> "+f(s.end)+"\n"+s.text).join("\n\n")+"\n";},
 renderAt(t){t=Number.isFinite(t)?Math.max(0,Math.min(this.duration(),t)):0;
  /* pure frame-at-time: same t, same frame (scrub/export) */
  const cv=$("motion-canvas");if(!cv)return;this.applyVariant();
  const g=cv.getContext("2d");const vr=this.variant();
  const W=cv.width,H=cv.height,st=this.style(),sc=this.scenes();
  const cur=sc.find(s=>t>=s.start&&t<s.end)||sc[sc.length-1];
  const local=Math.min(1,Math.max(0,(t-cur.start)/cur.dur));
  const grad=g.createLinearGradient(0,0,W,H);
  grad.addColorStop(0,st.palette[0]);grad.addColorStop(1,st.palette[1]);
  g.fillStyle=grad;g.fillRect(0,0,W,H);
  const dark=st.palette[0].startsWith("#0")||st.palette[0].startsWith("#1");
  const sx=Math.round(vr.safe.side*W),sy=Math.round(vr.safe.top*H),sw=W-2*sx,
   sh=H-sy-Math.round(vr.safe.bottom*H);
  /* decorative circles: clipped inside the safe rect, radius bounded,
     centres clamped so no circle paints over platform chrome */
  g.save();g.beginPath();g.rect(sx,sy,sw,sh);g.clip();
  for(let i=0;i<7;i++){const ph=reduced()?0:Math.sin(t*1.3+i*1.7);
   const rad=Math.max(12,Math.min(64,44+26*Math.sin(i*2.1+t*(reduced()?0:.7)),
     sw/8,sh/8));
   const ccx=Math.max(sx+rad,Math.min(sx+sw-rad,W*(.12+i*.13)+ph*18));
   const ccy=Math.max(sy+rad,Math.min(sy+sh-rad,H*(.24+(i%3)*.2)+Math.cos(t+i)*12));
   g.beginPath();g.fillStyle=st.palette[i%3]+"55";
   g.arc(ccx,ccy,rad,0,7);g.fill();}
  g.restore();
  /* Devon orb: spring entrance + breathing, camera push-in scale */
  const enter=reduced()?1:springVal(local*1.4);
  const zoom=cur.shot==="wide"?1+local*.14:cur.shot==="closeup"?1.22:1.05;
  const cx=W/2,cy=sy+sh*.38,r=Math.min(W,H)*.16*enter*zoom;
  const og=g.createRadialGradient(cx-r*.3,cy-r*.3,r*.1,cx,cy,r);
  og.addColorStop(0,"#ffffff");og.addColorStop(.45,st.palette[2]);
  og.addColorStop(1,st.palette[1]);g.fillStyle=og;
  g.beginPath();g.arc(cx,cy+(reduced()?0:Math.sin(t*1.6)*7),Math.max(1,r),0,7);g.fill();
  g.fillStyle=dark?"#fff":"#2e1065";g.textAlign="center";
  g.font="700 "+Math.round(Math.min(W,H)*.045)+"px system-ui";
  g.fillText("Devon",cx,cy+Math.round(Math.min(W,H)*.016));
  /* safe-zone guide: captions must live inside this rect */
  g.save();g.setLineDash([14,10]);g.lineWidth=3;
  g.strokeStyle=dark?"rgba(255,255,255,.55)":"rgba(91,33,182,.55)";
  g.strokeRect(sx,sy,sw,sh);g.restore();
  /* kinetic caption: wrapped lines inside the safe zone, active word
     highlighted; overflow is flagged, never silently truncated */
  g.save();g.beginPath();g.rect(sx,sy,sw,sh);g.clip();
  const words=cur.text.split(/\s+/).filter(Boolean),
   step=cur.dur/Math.max(1,words.length);
  const active=Math.min(words.length-1,Math.floor((t-cur.start)/step));
  const capLines=this.wrapCaption(cur.text,vr.chars);
  const planFont=Math.max(18,Math.floor(sw/(vr.chars*.68)));
  let capFont=planFont;
  const shown=capLines.slice(0,vr.lines);
  const lineText=l=>l.map(t=>t.text).join(" ");
  g.font="800 "+capFont+"px system-ui";
  const widest=Math.max(1,...shown.map(l=>g.measureText(lineText(l)).width));
  let widthOverflow=false,shrunk=false;
  if(widest>sw){capFont=Math.floor(capFont*sw/widest);shrunk=capFont<planFont;
   if(capFont<26){widthOverflow=true;capFont=26;}
   g.font="800 "+capFont+"px system-ui";
   while(capFont>26&&Math.max(...shown.map(l=>g.measureText(lineText(l)).width))>sw){
    capFont--;shrunk=true;g.font="800 "+capFont+"px system-ui";}
   if(Math.max(...shown.map(l=>g.measureText(lineText(l)).width))>sw)
    widthOverflow=true;}
  this.lastCaption={planFont,capFont,shrunk,widthOverflow,
   widest:Math.round(widest),safeWidth:sw};
  const lineH=Math.round(planFont*1.28),boxY=sy+sh-lineH*vr.lines;
  const rtlText=/[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff\u{10d00}-\u{10d8f}\u{1e900}-\u{1e95f}]/u;
  shown.forEach((line0,li)=>{
   const joined=line0.map(t=>t.text).join(" ");
   const rtlCount=[...joined].filter(c=>rtlText.test(c)).length;
   const ltrCount=[...joined].filter(c=>/\p{L}/u.test(c)&&!rtlText.test(c)).length;
   const line=rtlCount>ltrCount?[...line0].reverse():line0;
   g.direction=rtlCount>ltrCount?"rtl":"ltr";
   const widths=line.map(t=>g.measureText(t.text+" ").width);
   let x=cx-widths.reduce((a,b)=>a+b,0)/2;
   const y=boxY+lineH*(li+1)-Math.round(capFont*.28);
   line.forEach((tok,i)=>{
    const pop=reduced()?1:Math.min(1,springVal(Math.max(0,(t-cur.start-tok.wi*step)*3)));
    g.save();g.translate(x+widths[i]/2,y);g.scale(pop,pop);
    g.fillStyle=tok.wi===active?st.palette[2]:(dark?"#fff":"#2e1065");
    g.fillText(tok.text,0,0);g.restore();x+=widths[i];});});
  const over=capLines.length-vr.lines;
  const warns=[];
  if(over>0)warns.push("caption overflow +"+over+" line(s)");
  if(widthOverflow)warns.push("caption too wide for safe zone at 26px floor");
  else if(shrunk)warns.push("caption shrunk "+planFont+"px\u2192"+capFont+"px to fit safe zone");
  if(this.dropped)warns.push(this.dropped+" scene(s) dropped (24 max)");
  if(this.truncated)warns.push(this.truncated+" scene(s) truncated at 240 chars");
  if(warns.length){
   const warn="⚠ "+warns.join(" · ");
   let wf=Math.round(capFont*.5);g.font="700 "+wf+"px system-ui";
   while(g.measureText(warn).width>sw&&wf>10){wf-=2;g.font="700 "+wf+"px system-ui";}
   g.fillStyle="#dc2626";g.fillText(warn,cx,sy+Math.round(Math.min(W,H)*.028)+wf+16);}
  {let ff=Math.round(Math.min(W,H)*.028);
   const foot=cur.shot+" · "+CAM[cur.shot]+" · "+st.label+" · "+
    this.variantId()+" "+W+"×"+H;
   g.font="600 "+ff+"px system-ui";
   while(g.measureText(foot).width>sw&&ff>14){ff-=2;g.font="600 "+ff+"px system-ui";}
   g.fillStyle=dark?"#e2e8f0":"#5b21b6";g.fillText(foot,cx,sy+ff+4);}
  g.restore();
  $("motion-scrub").value=Math.round(1000*t/this.duration());
  $("motion-shots").innerHTML=this.timeline().shot_list.map(s=>
   "<span>"+s.scene+". "+s.shot+" · "+s.camera+"</span>").join("");},
 draw(t){this.t=Number.isFinite(t)?Math.max(0,Math.min(this.duration(),t)):0;
  this.renderAt(this.t);},
 beat(from,to){ /* Tone-style transport: kick/hat/bass/chord via WebAudio */
  const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;
  this.ctx=this.ctx||new AC();const ac=this.ctx,bpm=+$("motion-bpm").value||96,
   spb=60/bpm,roots=[220,174.61,196,164.81],t0=ac.currentTime+.05;
  const tone=(f,at,dur,gain,type)=>{const o=ac.createOscillator(),
   gn=ac.createGain();o.type=type||"sine";o.frequency.value=f;
   gn.gain.setValueAtTime(gain,t0+at);
   gn.gain.exponentialRampToValueAtTime(.001,t0+at+dur);
   o.connect(gn).connect(ac.destination);o.start(t0+at);o.stop(t0+at+dur);(this.tones=this.tones||[]).push(o);};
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
  (this.tones||[]).forEach(o=>{try{o.stop()}catch(e){}});this.tones=[];
  $("motion-play").textContent="▶ Play with beat";},
 download(name,blob){const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),4000);},
 async exportWebM(){if(this.recording)return;const cv=$("motion-canvas"),msg=$("motion-msg");
  this.applyVariant();const recVariant=this.variantId();this.recVariant=recVariant;
  this.recScenes=this.scenes();
  if(!cv.captureStream||typeof MediaRecorder==="undefined"){
   msg.textContent="This browser cannot record WebM (no captureStream/MediaRecorder) — SRT/JSON/PNG downloads still work. No server MP4 is faked.";
   return;}
  const gen=(this.recGen=(this.recGen||0)+1);this.recGenActive=gen;
  let stream,rec;const chunks=[];
  try{stream=cv.captureStream(30);
   try{rec=new MediaRecorder(stream,{mimeType:"video/webm"});}
   catch(e){rec=new MediaRecorder(stream);}}
  catch(e){this.recGenActive=0;this.recScenes=null;
   msg.textContent="WebM recording unavailable in this browser — SRT/JSON/PNG still work.";return;}
  rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
  rec.onerror=()=>{if(this.recGenActive!==gen)return;
   this.recGenActive=0;this.recording=false;this.recScenes=null;this.pause();
   msg.textContent="WebM recording failed in this browser — SRT/JSON/PNG still work.";};
  rec.onstop=()=>{if(this.recGenActive!==gen)return;this.recGenActive=0;this.recording=false;this.recScenes=null;this.download("devon-motion-"+recVariant+".webm",
    new Blob(chunks,{type:"video/webm"}));
   msg.textContent="WebM exported from the live canvas recording.";};
  msg.textContent="Recording WebM in your browser…";this.recording=true;
  try{rec.start();}catch(e){this.recGenActive=0;this.recording=false;this.recScenes=null;
   msg.textContent="WebM recording could not start in this browser — SRT/JSON/PNG still work.";return;}
  if(this.playing)this.pause();this.draw(0);this.play();
  setTimeout(()=>{if(this.recGenActive!==gen)return;this.pause();
   try{rec.stop();}catch(e){this.recGenActive=0;this.recording=false;this.recScenes=null;this.pause();msg.textContent="WebM recording failed to finish — SRT/JSON/PNG still work.";}},
   this.duration()*1000+250);}
};
window.DevonMotion={ease:EASE,spring:springVal,reduced,staggerIn,tiltDoor,
 studio,homeMotion,renderAt:t=>studio.renderAt(t)};
function initStudio(){const sel=$("motion-style");if(!sel||sel.options.length)return;
 STYLES.forEach(s=>{const o=document.createElement("option");
  o.value=s.id;o.textContent=s.label;sel.appendChild(o);});
 sel.value="aurora-glass";
 ["motion-scenes","motion-style","motion-bpm","motion-variant"].forEach(id=>
  $(id).addEventListener("input",()=>studio.draw(studio.t)));
 $("motion-scrub").addEventListener("input",e=>
  studio.draw(studio.duration()*e.target.value/1000));
 $("motion-play").onclick=()=>studio.play();
 $("motion-export").onclick=()=>studio.exportWebM();
 $("motion-srt").onclick=()=>studio.download("devon-captions.srt",
   new Blob([studio.srt()],{type:"text/plain"}));
 $("motion-json").onclick=()=>studio.download("devon-timeline.json",
   new Blob([JSON.stringify(studio.timeline(),null,2)],{type:"application/json"}));
 $("motion-png").onclick=()=>{studio.applyVariant();studio.draw(studio.t);
   $("motion-canvas").toBlob(b=>
   studio.download("devon-frame-"+studio.variantId()+".png",b));};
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
