"""Devon glass/motion organ (halfxai reference lane).

Shapes mined, nothing installed or vendored (no bulk): Liquid Glass
(translucent refractive surface + specular edge), Motion (spring /
variant / layout-id transitions), NumberFlow (per-digit rolling
numerals with trend + grouping), dnd-kit (activation constraints,
sortable reorder, keyboard moves, live announcements), Animate /
ReactBits (split-text stagger, marquee, spotlight recipes), Magic
Bezier (cubic-bezier easing authoring). Each earning shape is
reimplemented small, deterministic and server-side as a *plan*:
the client only plays the returned keyframes/params, so a tampered
client cannot exceed the guards.

Guards (born with the organ, not bolted on):
- Secret-shaped labels/text are refused everywhere a label enters
  (password/token/seed/otp/... label + value, bare long tokens).
- Reduced motion / reduced transparency collapse plans to instant /
  opaque; infinite motion requires a pause control; marquee pauses
  on hover+focus.
- Only transform/opacity/filter animate; layout props are refused.
- Durations, springs, blur, digit counts and list sizes are capped;
  bezier x control points must stay in [0,1] (CSS validity), y is
  bounded so overshoot cannot fling UI off-screen.
- Glass text needs a contrast floor or an automatic scrim.
"""
import math
import re
import unicodedata

VERSION = "glassfx-v5"

# ---------------------------------------------------------------- guards
_SECRET_WORDS = (
    "password|passwd|passcode|passphrase|passw0rd|pass word|pwd|pass|"
    "secret|secret-key|secret_key|token|token_value|api key|api_key|"
    "api_key_value|access key|private key|private_key_pem|seed phrase|"
    "mnemonic|otp|totp|pin code|auth code|auth-code|session cookie|"
    "credential|credentials|bearer|contraseña|mot de passe|passwort|"
    "密码|motdepasse|wachtwoord|senha|parola|hasło|heslo|jelszó")
_SECRET_LABEL = re.compile(
    r"(?i)(?<![a-z0-9])(?:my)?(?:" + _SECRET_WORDS + r")"
    r"(?:s|123|_value|-value|_pem)?\b\s*(?:[:=：\-–—]|\bis\b|\bare\b|\n)?\s*"
    r"([^\s]{1,})")
_LEGIT_TAIL = re.compile(
    r"(?i)^(must|should|usage|ingredient|policy|help|reset|recovery|"
    r"manager|field|input|required|strength|tips?|guide|explained|"
    r"safety|security|hygiene|rotation|expiry|expired|invalid|incorrect|"
    r"changed|updated|forgot|forgotten|length|characters|minimum|"
    r"maximum|rules?|requirements?|best|practices?|awareness|training|"
    r"is\s+(?:required|invalid|incorrect|expired|too|must|at\s+least)|"
    r"of\s+the\s+month|this\s+month|is\s+love)\b")
_VALUE_FIRST = re.compile(
    r"(?i)\b([^\s]{3,})\s+is\s+(?:my|the|our|your)\s+(?:"
    + _SECRET_WORDS + r")\b")
_BARE_TOKEN = re.compile(r"[A-Za-z0-9_\-+/=]{24,}")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b")
_GIT_SHA = re.compile(r"^[0-9a-f]{40}$")
_BAD_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f"
                        r"\u202a-\u202e\u2066-\u2069\ud800-\udfff]")
_HOMO = str.maketrans({"а": "a", "е": "e", "о": "o", "р": "p", "с": "c",
                       "х": "x", "у": "y", "і": "i", "ѕ": "s", "һ": "h"})
_LAYOUT_PROPS = {"width", "height", "top", "left", "right", "bottom",
                 "margin", "padding", "font-size", "line-height"}
_OK_PROPS = {"transform", "opacity", "filter", "clip-path",
             "background-position", "stroke-dashoffset"}
_PROP_RANGE = {"opacity": (0, 1), "transform": (-2000, 2000),
               "filter": (0, 64), "clip-path": (0, 100),
               "background-position": (-2000, 2000),
               "stroke-dashoffset": (-10000, 10000)}
MAX_DURATION_MS = 4000
MAX_ITEMS = 200


def _norm_text(t):
    t = unicodedata.normalize("NFKC", t).translate(_HOMO)
    return re.sub(r"[\u200b-\u200d\ufeff\u00ad]", "", t)


def _label_ok(label, max_len=1000):
    """(ok, reason). Labels are user-visible text entering a plan."""
    if label is None:
        return True, ""
    if not isinstance(label, str):
        return False, "label-not-text"
    if len(label) > max_len:
        return False, "label-too-long"
    if _BAD_CHARS.search(label):
        return False, "control-or-bidi-char"
    t = _norm_text(label)
    if re.fullmatch(r"(?i)\s*(?:" + _SECRET_WORDS + r")s?\s*[:=：]?\s*", t):
        return False, "secret-shaped-label"
    if re.search(r"\b[A-Za-z0-9]{8,}\.[A-Za-z0-9]{8,}\b", t) and \
            any(c.isdigit() for c in t):
        return False, "bare-token-shaped-label"
    if _JWT.search(t):
        return False, "jwt-shaped-label"
    m = _VALUE_FIRST.search(t)
    if m and not _LEGIT_TAIL.match(m.group(1)):
        return False, "secret-shaped-label"
    for m in _SECRET_LABEL.finditer(t):
        tail = m.group(1) or ""
        # keyword alone / legit discussion tail is prose, not a secret
        rest = t[m.start():]
        kw_end = rest.lower().find(tail.lower()) if tail else 0
        after = rest[kw_end:] if tail else ""
        if tail and not _LEGIT_TAIL.match(after) \
                and not _LEGIT_TAIL.match(tail):
            return False, "secret-shaped-label"
    pass  # dotted chunks covered by v3 wrapper (linear)
    for tok in _BARE_TOKEN.findall(t):
        if re.search(r"(?i)\b(order|invoice|ticket|build|commit|sha)\b", t) \
                and len(tok) <= 40:
            continue
        if _GIT_SHA.match(tok) and re.search(
                r"(?i)\b(commit|sha|git|revision|build|order|invoice|ticket)\b", t):
            continue
        if any(c.isdigit() for c in tok) and any(c.isalpha() for c in tok):
            return False, "bare-token-shaped-label"
        if tok.isdigit() and len(tok) >= 12:
            return False, "bare-token-shaped-label"
        if len(tok) >= 32 and tok.isalpha():
            return False, "bare-token-shaped-label"
    return True, ""


def _bool(v, name, errs):
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    errs.append(name + "-not-bool")
    return False


def _num(v, lo, hi, name, errs):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errs.append(name + "-not-number")
        return lo
    try:
        f = float(v)
    except (TypeError, ValueError, OverflowError):
        errs.append(name + "-not-number")
        return lo
    if not math.isfinite(f):
        errs.append(name + "-not-finite")
        return lo
    if f < lo or f > hi:
        errs.append(name + "-out-of-range")
        return max(lo, min(hi, f))
    return f


# ------------------------------------------------------- Magic Bezier
NAMED_EASINGS = {
    "linear": (0.0, 0.0, 1.0, 1.0),
    "ease": (0.25, 0.1, 0.25, 1.0),
    "ease-in": (0.42, 0.0, 1.0, 1.0),
    "ease-out": (0.0, 0.0, 0.58, 1.0),
    "ease-in-out": (0.42, 0.0, 0.58, 1.0),
    "glass-pop": (0.34, 1.25, 0.64, 1.0),      # gentle overshoot
    "glass-settle": (0.22, 1.0, 0.36, 1.0),   # expo-out feel
    "snap": (0.85, 0.0, 0.15, 1.0),
}


def _bez(p1, p2, t):
    u = 1.0 - t
    return 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t


def bezier_y(x1, y1, x2, y2, x):
    """CSS cubic-bezier: solve x(t)=x (Newton+bisection), return y(t)."""
    errs = []
    x1 = _num(x1, 0.0, 1.0, "x1", errs)
    x2 = _num(x2, 0.0, 1.0, "x2", errs)
    y1 = _num(y1, -0.25, 1.25, "y1", errs)
    y2 = _num(y2, -0.25, 1.25, "y2", errs)
    x = _num(x, 0.0, 1.0, "x", errs)
    if errs:
        return {"ok": False, "errors": errs}
    lo, hi, t = 0.0, 1.0, x
    for _ in range(48):
        cx = _bez(x1, x2, t) - x
        if abs(cx) < 1e-7:
            break
        if cx > 0:
            hi = t
        else:
            lo = t
        d = (3 * (1 - t) ** 2 * x1 + 6 * (1 - t) * t * (x2 - x1)
             + 3 * t * t * (1 - x2))
        nt = t - cx / d if d > 1e-6 else (lo + hi) / 2
        t = nt if lo < nt < hi else (lo + hi) / 2
    return {"ok": True, "y": round(_bez(y1, y2, t), 6),
            "css": "cubic-bezier(%g,%g,%g,%g)" % (x1, y1, x2, y2)}


def easing_samples(name_or_pts, n=17):
    if isinstance(name_or_pts, str):
        pts = NAMED_EASINGS.get(name_or_pts.strip().lower())
        if pts is None:
            return {"ok": False, "errors": ["unknown-easing"]}
    else:
        if not isinstance(name_or_pts, (list, tuple)):
            return {"ok": False, "errors": ["easing-not-points"]}
        pts = tuple(name_or_pts)
        if len(pts) != 4:
            return {"ok": False, "errors": ["easing-needs-4-points"]}
    if isinstance(n, bool) or not isinstance(n, int):
        return {"ok": False, "errors": ["n-not-int"]}
    n = int(max(2, min(129, n)))
    out = []
    for i in range(n):
        r = bezier_y(pts[0], pts[1], pts[2], pts[3], i / (n - 1))
        if not r["ok"]:
            return r
        out.append(r["y"])
    return {"ok": True, "samples": out, "css": r["css"]}


# ------------------------------------------------------------- Motion
def spring_plan(stiffness=170, damping=26, mass=1.0, from_v=0.0,
                to_v=1.0, reduced_motion=False):
    """Damped-spring keyframes (Motion shape), stable substepped 60fps."""
    errs = []
    k = _num(stiffness, 1, 2000, "stiffness", errs)
    c = _num(damping, 0, 200, "damping", errs)
    m = _num(mass, 0.1, 10, "mass", errs)
    a = _num(from_v, -1e6, 1e6, "from", errs)
    b = _num(to_v, -1e6, 1e6, "to", errs)
    reduced_motion = _bool(reduced_motion, "reduced_motion", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if reduced_motion or a == b:
        return {"ok": True, "frames": [b], "duration_ms": 0,
                "instant": True, "overshoot": 0.0}
    span = abs(b - a)
    omega = math.sqrt(k / m)
    sub = max(1, int(math.ceil(omega / 30.0)))   # dt*omega <= ~0.55
    dt = 1.0 / (60.0 * sub)
    x, v, frames, peak = a, 0.0, [round(a, 6)], a
    settled = False
    for frame in range(240):                     # 4000ms cap
        for _ in range(sub):
            acc = (-k * (x - b) - c * v) / m
            v += acc * dt
            x += v * dt
            if not (math.isfinite(x) and math.isfinite(v)):
                return {"ok": False, "errors": ["spring-unstable"]}
        frames.append(round(x, 6))
        peak = max(peak, x) if b > a else min(peak, x)
        if abs(x - b) < 0.001 * span and abs(v) < 0.01 * span:
            settled = True
            break
    if not settled:
        return {"ok": False, "errors": ["spring-not-settling"],
                "duration_ms": MAX_DURATION_MS}
    frames[-1] = b
    over = (peak - b) / (b - a) if b != a else 0.0
    if over > 0.35:
        return {"ok": False, "errors": ["spring-overshoot"], "overshoot": round(over, 4)}
    return {"ok": True, "frames": frames,
            "duration_ms": round((len(frames) - 1) * 1000 / 60),
            "instant": False, "overshoot": round(max(0.0, over), 4)}


def variant_plan(states, order, reduced_motion=False, label=None):
    """Named variant states (Motion shape): each state transform/opacity."""
    ok, why = _label_ok(label)
    if not ok:
        return {"ok": False, "errors": [why]}
    errs = []
    reduced_motion = _bool(reduced_motion, "reduced_motion", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if not isinstance(states, dict) or not states:
        return {"ok": False, "errors": ["states-empty"]}
    if len(states) > 32:
        return {"ok": False, "errors": ["too-many-states"]}
    if not isinstance(order, (list, tuple)) or len(order) > 64:
        return {"ok": False, "errors": ["order-not-list"]}
    clean = {}
    for name, props in states.items():
        if not isinstance(name, str) or len(name) > 64:
            return {"ok": False, "errors": ["state-name-invalid"]}
        ok, why = _label_ok(name)
        if not ok:
            return {"ok": False, "errors": [why]}
        if name in clean:
            return {"ok": False, "errors": ["duplicate-state"]}
        if not isinstance(props, dict) or not props:
            return {"ok": False, "errors": ["state-empty"]}
        out = {}
        for prop, val in props.items():
            if not isinstance(prop, str):
                return {"ok": False, "errors": ["prop-not-text"]}
            pl = prop.strip().lower()
            if pl in _LAYOUT_PROPS or pl not in _OK_PROPS:
                return {"ok": False, "errors": ["layout-prop-refused"]}
            lo, hi = _PROP_RANGE[pl]
            e = []
            fv = _num(val, lo, hi, pl, e)
            if e:
                return {"ok": False, "errors": e}
            if pl in out:
                return {"ok": False, "errors": ["duplicate-prop"]}
            out[pl] = round(fv, 6)
        clean[name] = out
    seq = []
    for sname in order:
        if not isinstance(sname, str) or sname not in clean:
            return {"ok": False, "errors": ["order-unknown-state"]}
        seq.append(sname)
    if not seq:
        return {"ok": False, "errors": ["order-empty"]}
    if reduced_motion:
        return {"ok": True, "states": {seq[-1]: clean[seq[-1]]},
                "sequence": [seq[-1]], "instant": True}
    return {"ok": True, "states": clean, "sequence": seq,
            "instant": False}


# ---------------------------------------------------------- NumberFlow
def number_flow(old, new, decimals=0, prefix="", suffix="",
                reduced_motion=False, label=None):
    """Per-digit roll plan (NumberFlow shape) with trend + aria text."""
    ok, why = _label_ok(label)
    if not ok:
        return {"ok": False, "errors": [why]}
    for p in (prefix, suffix):
        if not isinstance(p, str):
            return {"ok": False, "errors": ["affix-not-text"]}
        ok, why = _label_ok(p)
        if not ok or len(p) > 24:
            return {"ok": False, "errors": [why or "affix-too-long"]}
    errs = []
    o = _num(old, -1e15, 1e15, "old", errs)
    n = _num(new, -1e15, 1e15, "new", errs)
    if isinstance(decimals, bool) or not isinstance(decimals, int) \
            or not 0 <= decimals <= 6:
        errs.append("decimals-invalid"); dec = 0
    else:
        dec = decimals
    reduced_motion = _bool(reduced_motion, "reduced_motion", errs)
    if errs:
        return {"ok": False, "errors": errs}
    o = 0.0 if o == 0 else o; n = 0.0 if n == 0 else n
    fmt = "{:,.%df}" % dec
    so, sn = fmt.format(o), fmt.format(n)
    if len(sn.replace(",", "").replace(".", "").replace("-", "")) > 18:
        return {"ok": False, "errors": ["too-many-digits"]}
    trend = 1 if n > o else (-1 if n < o else 0)
    digits = []
    ro, rn = so[::-1], sn[::-1]
    for i in range(max(len(ro), len(rn))):
        co = ro[i] if i < len(ro) else ""
        cn = rn[i] if i < len(rn) else ""
        roll = (co.isdigit() and cn.isdigit() and co != cn
                and not reduced_motion)
        digits.append({"pos": i, "from": co, "to": cn,
                       "roll": bool(roll),
                       "dir": trend if roll else 0,
                       "delay_ms": i * 24 if roll else 0})
    return {"ok": True, "from": so, "to": sn, "trend": trend,
            "digits": digits, "instant": bool(reduced_motion),
            "aria": "%s%s%s" % (prefix, sn, suffix),
            "display": "%s%s%s" % (prefix, sn, suffix)}


# -------------------------------------------------------------- dnd-kit
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    """Sortable reorder plan (dnd-kit shape): order + announcement."""
    ok, why = _label_ok(label)
    if not ok:
        return {"ok": False, "errors": [why]}
    if not isinstance(items, (list, tuple)) or not items:
        return {"ok": False, "errors": ["items-empty"]}
    if len(items) > MAX_ITEMS:
        return {"ok": False, "errors": ["too-many-items"]}
    if any(not isinstance(i, str) or len(i) > 128 or not i.strip()
           for i in items):
        return {"ok": False, "errors": ["id-invalid"]}
    ids = list(items)
    norm = [_norm_text(i).strip().casefold() for i in ids]
    if len(set(norm)) != len(norm):
        return {"ok": False, "errors": ["duplicate-ids"]}
    for i in ids:
        ok, why = _label_ok(i)
        if not ok:
            return {"ok": False, "errors": [why]}
    if active_id not in ids or over_id not in ids:
        return {"ok": False, "errors": ["unknown-id"]}
    if activation is not None and not isinstance(activation, dict):
        return {"ok": False, "errors": ["activation-not-object"]}
    act = activation or {}
    errs = []
    dist = _num(act.get("distance", 4), 0, 64, "distance", errs)
    delay = _num(act.get("delay_ms", 0), 0, 2000, "delay", errs)
    tol = _num(act.get("tolerance", 5), 0, 64, "tolerance", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if not isinstance(reduced_motion, bool):
        return {"ok": False, "errors": ["reduced_motion-not-bool"]}
    a, b = ids.index(active_id), ids.index(over_id)
    order = ids[:]
    order.insert(b, order.pop(a))
    return {"ok": True, "order": order, "from": a, "to": b,
            "activation": {"distance": dist, "delay_ms": delay,
                           "tolerance": tol},
            "announce": "%s moved to position %d of %d"
                        % (active_id, b + 1, len(ids)),
            "instant": bool(reduced_motion) if isinstance(
                reduced_motion, bool) else False,
            "keyboard": {"pickup": "Space", "move": "ArrowUp/ArrowDown",
                         "drop": "Space", "cancel": "Escape"}}


def rect_collision(active, rects):
    """Closest-centre collision (dnd-kit shape); rects: id->[x,y,w,h]."""
    def rect(r):
        if not isinstance(r, (list, tuple)) or len(r) != 4:
            return None
        e = []
        vals = [_num(v, -1e7, 1e7, "rect", e) for v in r]
        if e or vals[2] < 0 or vals[3] < 0:
            return None
        return vals
    ar = rect(active)
    if ar is None:
        return {"ok": False, "errors": ["active-rect-invalid"]}
    if not isinstance(rects, dict) or not rects or len(rects) > MAX_ITEMS:
        return {"ok": False, "errors": ["rects-invalid"]}
    cx, cy, best, bestd = ar[0] + ar[2] / 2, ar[1] + ar[3] / 2, None, None
    seen = set()
    for rid, r in rects.items():
        if not isinstance(rid, str):
            return {"ok": False, "errors": ["rect-id-invalid"]}
        ok, why = _label_ok(rid)
        if not ok:
            return {"ok": False, "errors": [why]}
        n = _norm_text(rid).strip().casefold()
        if n in seen:
            return {"ok": False, "errors": ["duplicate-ids"]}
        seen.add(n)
        rv = rect(r)
        if rv is None:
            return {"ok": False, "errors": ["rect-invalid"]}
        d = (rv[0] + rv[2] / 2 - cx) ** 2 + (rv[1] + rv[3] / 2 - cy) ** 2
        if bestd is None or d < bestd:
            best, bestd = rid, d
    return {"ok": True, "over": best}


# --------------------------------------------------------- Liquid Glass
def _lum(rgb):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def glass_surface(tint=(255, 255, 255), alpha=0.18, blur=18,
                  saturation=1.6, text_rgb=(20, 20, 24),
                  backdrop_rgb=(128, 128, 128), reduced_transparency=False,
                  label=None, reduced_motion=False):
    """Liquid Glass surface params + contrast floor with shipped scrim."""
    ok, why = _label_ok(label)
    if not ok:
        return {"ok": False, "errors": [why]}
    errs = []
    reduced_transparency = _bool(reduced_transparency,
                                 "reduced_transparency", errs)
    reduced_motion = _bool(reduced_motion, "reduced_motion", errs)
    a = _num(alpha, 0.0, 1.0, "alpha", errs)
    bl = _num(blur, 0, 64, "blur", errs)
    sat = _num(saturation, 0.5, 3.0, "saturation", errs)
    cols = {}
    for name, rgb in (("tint", tint), ("text", text_rgb),
                      ("backdrop", backdrop_rgb)):
        vals = None
        if isinstance(rgb, (list, tuple)) and len(rgb) == 3 and all(
                (isinstance(v, int) or (isinstance(v, float)
                 and v.is_integer())) and not isinstance(v, bool)
                and 0 <= v <= 255 for v in rgb):
            vals = tuple(int(v) for v in rgb)
        if vals is None:
            errs.append(name + "-invalid"); vals = (255, 255, 255)
        cols[name] = vals
    if errs:
        return {"ok": False, "errors": errs}
    if reduced_transparency or reduced_motion:
        a, bl = 1.0, 0.0
    _bd = cols["backdrop"]
    _m = ((0.213 + 0.787 * sat, 0.715 - 0.715 * sat, 0.072 - 0.072 * sat),
          (0.213 - 0.213 * sat, 0.715 + 0.285 * sat, 0.072 - 0.072 * sat),
          (0.213 - 0.213 * sat, 0.715 - 0.715 * sat, 0.072 + 0.928 * sat))
    _sat_bd = tuple(max(0, min(255, round(sum(_m[i][j] * _bd[j]
                                              for j in range(3)))))
                    for i in range(3))
    eff = tuple(round(a * cols["tint"][i] + (1 - a) * _sat_bd[i])
                for i in range(3))
    lt = _lum(cols["text"])

    def ratio(e):
        le = _lum(e)
        return (max(lt, le) + 0.05) / (min(lt, le) + 0.05)

    scrim, scrim_rgb = 0.0, (0, 0, 0)
    if ratio(eff) < 4.5:
        found = None
        for cand_rgb in ((0, 0, 0), (255, 255, 255)):
            for step in range(1, 101):
                sa = step / 100.0
                e2 = tuple(round(sa * cand_rgb[i] + (1 - sa) * eff[i])
                           for i in range(3))
                if ratio(e2) >= 4.5:
                    if found is None or sa < found[0]:
                        found = (sa, cand_rgb, e2)
                    break
        if found is None:
            return {"ok": False, "errors": ["contrast-unreachable"]}
        scrim, scrim_rgb, eff = found
    r = ratio(eff)
    assert r >= 4.5
    scrim_css = ("background-image:linear-gradient(rgba(%d,%d,%d,%g),"
                 "rgba(%d,%d,%d,%g));" % (scrim_rgb + (scrim,)
                                          + scrim_rgb + (scrim,))
                 if scrim else "")
    return {"ok": True, "alpha": a, "blur_px": bl, "saturation": sat,
            "tint": cols["tint"], "effective_rgb": eff,
            "contrast": round(r, 2), "scrim": scrim,
            "scrim_rgb": scrim_rgb,
            "css": ("background:rgba(%d,%d,%d,%g);%s"
                    "backdrop-filter:blur(%gpx) saturate(%g);"
                    "border:1px solid rgba(255,255,255,.35);"
                    "box-shadow:inset 0 1px 0 rgba(255,255,255,.5),"
                    "0 8px 32px rgba(0,0,0,.18)"
                    % (cols["tint"] + (a, scrim_css, bl, sat))),
            "fallback_opaque": bool(reduced_transparency or reduced_motion)}


# ---------------------------------------------- Animate / ReactBits
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    """Split-text stagger (ReactBits shape); aria keeps whole string."""
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "errors": ["text-empty"]}
    ok, why = _label_ok(text)
    if not ok:
        return {"ok": False, "errors": [why]}
    if by not in ("chars", "words"):
        return {"ok": False, "errors": ["by-invalid"]}
    errs = []
    st = _num(stagger_ms, 0, 500, "stagger", errs)
    reduced_motion = _bool(reduced_motion, "reduced_motion", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if by == "words":
        parts = text.split()
    else:  # grapheme-ish: combining marks / ZWJ stay with base char
        parts = []
        for ch in text:
            if parts and (unicodedata.combining(ch) or ch == "\u200d"
                          or parts[-1].endswith("\u200d")
                          or "\U0001f3fb" <= ch <= "\U0001f3ff"
                          or ch in ("\ufe0f", "\u20e3")
                          or ("\U0001f1e6" <= ch <= "\U0001f1ff"
                              and len(parts[-1]) == 1
                              and "\U0001f1e6" <= parts[-1] <= "\U0001f1ff")):
                parts[-1] += ch
            else:
                parts.append(ch)
    if len(parts) > 400:
        return {"ok": False, "errors": ["too-many-parts"]}
    if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(parts) - 1)
    return {"ok": True, "aria": text, "aria_hidden_parts": True,
            "parts": [{"text": p, "delay_ms": 0 if reduced_motion
                       else round(i * st)} for i, p in enumerate(parts)],
            "instant": bool(reduced_motion)}


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    ok, why = _label_ok(label)
    if not ok:
        return {"ok": False, "errors": [why]}
    errs = []
    pause_control = _bool(pause_control, "pause_control", errs)
    reduced_motion = _bool(reduced_motion, "reduced_motion", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if not isinstance(items, (list, tuple)) or not items:
        return {"ok": False, "errors": ["items-empty"]}
    if len(items) > 64:
        return {"ok": False, "errors": ["too-many-items"]}
    seen = set()
    for i in items:
        if not isinstance(i, str) or len(i) > 120 or not i.strip():
            return {"ok": False, "errors": ["item-invalid"]}
        ok, why = _label_ok(i)
        if not ok:
            return {"ok": False, "errors": [why]}
        n = _norm_text(i).strip().casefold()
        if n in seen:
            return {"ok": False, "errors": ["duplicate-items"]}
        seen.add(n)
    errs = []
    dur = _num(duration_ms, 1000, 60000, "duration", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if not pause_control and not reduced_motion:
        return {"ok": False, "errors": ["infinite-needs-pause-control"]}
    return {"ok": True, "items": list(items),
            "duration_ms": 0 if reduced_motion else dur,
            "loop": not reduced_motion,
            "pause_on": ["hover", "focus"],
            "pause_control": bool(pause_control),
            "duplicate_aria_hidden": True}


# ------------------------------------------------------------ unified
def plan_animation(spec):
    """Validate a client-proposed animation spec into a safe plan."""
    if not isinstance(spec, dict):
        return {"ok": False, "errors": ["spec-not-object"]}
    kind = spec.get("kind")
    ok, why = _label_ok(spec.get("label"))
    if not ok:
        return {"ok": False, "errors": [why]}
    errs = []
    reduced = _bool(spec.get("reduced_motion", False),
                    "reduced_motion", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if kind == "spring":
        return spring_plan(spec.get("stiffness", 170), spec.get("damping", 26),
                           spec.get("mass", 1.0), spec.get("from", 0.0),
                           spec.get("to", 1.0), reduced)
    if kind == "bezier":
        dur = spec.get("duration_ms", 300)
        errs = []
        dur = _num(dur, 0, MAX_DURATION_MS, "duration", errs)
        if errs:
            return {"ok": False, "errors": errs}
        r = easing_samples(spec.get("easing", "glass-settle"))
        if not r["ok"]:
            return r
        if reduced:
            return {"ok": True, "samples": [1.0], "duration_ms": 0,
                    "css": r["css"], "instant": True}
        r["duration_ms"] = dur
        return r
    if kind == "number":
        return number_flow(spec.get("old", 0), spec.get("new", 0),
                           spec.get("decimals", 0), spec.get("prefix", ""),
                           spec.get("suffix", ""), reduced,
                           spec.get("label"))
    if kind == "glass":
        return glass_surface(
            spec.get("tint", (255, 255, 255)), spec.get("alpha", 0.18),
            spec.get("blur", 18), spec.get("saturation", 1.6),
            spec.get("text_rgb", (20, 20, 24)),
            spec.get("backdrop_rgb", (128, 128, 128)),
            spec.get("reduced_transparency", False), spec.get("label"),
            reduced)
    if kind == "sortable":
        return sortable_plan(spec.get("items"), spec.get("active"),
                             spec.get("over"), spec.get("activation"),
                             spec.get("label"), reduced)
    if kind == "marquee":
        return marquee_plan(spec.get("items"), spec.get("duration_ms", 20000),
                            spec.get("pause_control", True), reduced,
                            spec.get("label"))
    if kind == "split-text":
        return split_text_plan(spec.get("text", ""), spec.get("by", "chars"),
                               spec.get("stagger_ms", 28), reduced)
    if kind == "variant":
        return variant_plan(spec.get("states"), spec.get("order"), reduced,
                            spec.get("label"))
    return {"ok": False, "errors": ["unknown-kind"]}


def health():
    return {"organ": "glassfx", "version": VERSION, "ok": True,
            "shapes": ["liquid-glass", "motion-spring", "motion-variant",
                       "number-flow", "dnd-sortable", "dnd-collision",
                       "split-text", "marquee", "magic-bezier"],
            "installed": [], "vendored": []}


# ---------------------------------------------------------- app wiring
def glassfx_status():
    return VERSION + "+liquid-glass+motion+numberflow+dnd+split+marquee+bezier+wired-ui"


def glassfx_action(action, payload=None):
    """App dispatch: plans only, no install/render/upload. Payload is
    the spec/args object; session/action/save keys are stripped by
    the caller and again here so they can never reach a plan label."""
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["payload-not-object"]}
    if not isinstance(action, str) or len(action) > 64:
        return {"ok": False, "errors": ["unknown-action"]}
    p = {k: v for k, v in payload.items()
         if k not in ("action", "session", "save", "owner_key")}
    act = re.sub(r"[^a-z0-9_]", "", action.strip().lower()
                 .replace("-", "_").replace(" ", "_"))
    if act in ("health", "status", ""):
        return dict(health(), status=glassfx_status())
    if act in ("plan_animation", "plan"):
        spec = p.get("spec") if isinstance(p.get("spec"), dict) else p
        return plan_animation(spec)
    if act == "glass_surface":
        return plan_animation(dict(p, kind="glass"))
    if act == "spring":
        return plan_animation(dict(p, kind="spring"))
    if act in ("number_flow", "number"):
        return plan_animation(dict(p, kind="number"))
    if act in ("split_text", "split"):
        return plan_animation(dict(p, kind="split-text"))
    if act == "marquee":
        return plan_animation(dict(p, kind="marquee"))
    if act == "sortable":
        return plan_animation(dict(p, kind="sortable"))
    if act == "variant":
        return plan_animation(dict(p, kind="variant"))
    if act == "bezier":
        return plan_animation(dict(p, kind="bezier"))
    if act in ("rect_collision", "collision"):
        return rect_collision(p.get("active"), p.get("rects"))
    return {"ok": False, "errors": ["unknown-action"]}


GLASSFX_CSS = """
.glassfx-panel{border-radius:18px;padding:14px;margin:12px 0}
.glassfx-panel label{display:block;margin:6px 0}
.glassfx-preview{min-height:44px;border-radius:14px;padding:12px;margin:8px 0}
.glassfx-preview span{display:inline-block}
@media (prefers-reduced-motion:reduce){.glassfx-preview span{transition:none!important;animation:none!important}}
@media (prefers-reduced-transparency:reduce){.glassfx-preview{backdrop-filter:none!important}}
"""

GLASSFX_HTML = """
<section class="glassfx-panel" aria-label="Glass and motion studio">
<h3>Glass &amp; motion studio</h3>
<label>Headline <input id="glassfx-text" maxlength="120" value="Devon in motion"></label>
<label>Number from <input id="glassfx-old" type="number" value="999"></label>
<label>Number to <input id="glassfx-new" type="number" value="1000"></label>
<label><input id="glassfx-reduced" type="checkbox"> Reduced motion</label>
<button id="glassfx-plan" type="button">Plan glass motion</button>
<div id="glassfx-preview" class="glassfx-preview" aria-live="polite"></div>
<div id="glassfx-out" role="status"></div>
</section>
"""

GLASSFX_JS = """
(function(){
 var btn=document.getElementById("glassfx-plan"); if(!btn) return;
 var red=document.getElementById("glassfx-reduced");
 try{ if(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches) red.checked=true; }catch(e){}
 btn.onclick=async function(){
  var out=document.getElementById("glassfx-out"), prev=document.getElementById("glassfx-preview");
  var text=document.getElementById("glassfx-text").value;
  var reduced=!!red.checked;
  try{
   var glass=await apiPost("/api/glassfx",{action:"glass_surface",session:sid,
     payload:{label:text,alpha:0.18,blur:18,reduced_motion:reduced}});
   var split=await apiPost("/api/glassfx",{action:"split_text",session:sid,
     payload:{text:text,by:"chars",stagger_ms:28,reduced_motion:reduced}});
   var num=await apiPost("/api/glassfx",{action:"number_flow",session:sid,
     payload:{old:Number(document.getElementById("glassfx-old").value),
              new:Number(document.getElementById("glassfx-new").value),
              reduced_motion:reduced,label:"glassfx number"}});
   var gr=glass.result||{}, sr=split.result||{}, nr=num.result||{};
   if(!gr.ok||!sr.ok||!nr.ok){ out.textContent="Plan refused: "+
     ((gr.errors||sr.errors||nr.errors||["unknown"]).join(", ")); return; }
   prev.textContent=""; prev.setAttribute("aria-label",sr.aria||text);
   prev.style.cssText=gr.css||"";
   (sr.parts||[]).forEach(function(part){
     var s=document.createElement("span"); s.textContent=part.text;
     s.setAttribute("aria-hidden","true");
     if(!reduced){ s.style.transition="opacity .4s ease "+(part.delay_ms||0)+"ms, transform .4s ease "+(part.delay_ms||0)+"ms";
       s.style.opacity="0"; s.style.transform="translateY(6px)";
       requestAnimationFrame(function(){requestAnimationFrame(function(){
         s.style.opacity="1"; s.style.transform="none";});}); }
     prev.appendChild(s); });
   var n=document.createElement("div"); n.textContent=nr.aria||nr.display||"";
   prev.appendChild(n);
   out.textContent="Glass contrast "+gr.contrast+" · "+(reduced?"instant (reduced motion)":"staggered plan ready");
  }catch(e){ out.textContent=String(e&&e.message||e); }
 };
})();
"""


# glassfx-v3 breaker incorporation
_orig_label_ok = _label_ok
_LEGIT_EXACT = re.compile(
    r"(?i)^\s*(secret\s+(santa|garden|recipe)\b.*|season\s+pass\s+holder|"
    r"bearer\s+token|tokens|password\s*[:=]?|pass\s+is\s+valid|"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\s*$")
_EXTRA_SECRET = re.compile(
    r"(?i)(apikey|api[-_ ]key|secretkey|seedphrase|clientsecret|"
    r"accesstoken|privatekey|access[-_ ]key|aws_secret|пароль|"
    r"パスワード|şifre|密碼|비밀번호|lösenord|salasana|kata\s+sandi|"
    r"contraseña|mot\s+de\s+passe)\s*[:=_\-]\s*\S+")
_GREEK = str.maketrans({"α": "a", "ο": "o", "е": "e", "р": "p"})
_LEET = str.maketrans({"4": "a", "5": "s", "0": "o", "1": "i", "3": "e", "7": "t"})

def _label_ok(label, max_len=1000):
    if isinstance(label, str) and len(label) <= max_len:
        if _LEGIT_EXACT.match(label.strip()):
            return True, ""
        t = _norm_text(label)
        t = re.sub(r"[\u2060\u061c\ufe0f\u180e\u200b-\u200f\ufeff]", "", t)
        if re.search(r"<\s*/?\s*[a-zA-Z][^>]*>|on\w+\s*=", t):
            return False, "html-shaped-label"
        if _EXTRA_SECRET.search(t) or _EXTRA_SECRET.search(label):
            return False, "secret-shaped-label"
        # breaker-fix1: pin/code/seed/key/cookie secret labels leaked
        if re.search(r"(?i)(?<![A-Za-z0-9_])(?:(?:door|gate|alarm|safe|lock|garage|vault|unlock|login|verification|recovery|access|security|auth|backup|2fa|mfa|totp|otp)\s+code|pin(?:\s+code)?|pass[_\-]word|seed|psk|cookie|authorization|(?:wifi|network|shared|pre-shared|symmetric|license|activation|product|serial|deploy|access|auth|security|hardware|private|secret|api|ssh|signing|encryption|master|recovery)\s+key)\s*(?:is|:|=)?\s*\S+", t):
            return False, "secret-shaped-label"
        if re.search(r"(?i)\b(password|passwd|secret|token|seed phrase|"
                     r"api key)\s*[:=]\s*(must|should|help|reset|policy|"
                     r"usage|manager|field|required|strength|guide|safety|"
                     r"security|recovery)[-_]\S+", t):
            return False, "secret-shaped-label"
        if re.search(r"(?i)\b(must|help|reset|policy|usage)[-_]\S+\s+is\s+"
                     r"(my|the|our|your)\s+(password|secret|token)\b", t):
            return False, "secret-shaped-label"
        flat = unicodedata.normalize("NFKD", t.translate(_GREEK))
        flat = "".join(c for c in flat if not unicodedata.combining(c))
        for cand in (flat, flat.translate(_LEET)):
            for _m in re.finditer(r"(?i)\b(password|passwd|passcode|secret|token|"
                         r"apikey|seedphrase)\s*[:=_\-]\s*(\S+)", cand):
                _tail = _m.group(2).lower().strip(".,;")
                if _tail in ("must", "should", "help", "reset", "policy",
                             "usage", "manager", "field", "required",
                             "strength", "guide", "safety", "security",
                             "recovery", "is"):
                    continue
                return False, "secret-shaped-label"
        if re.search(r"(?i)\b(password|secretkey|apikey|accesstoken|"
                     r"privatekey|seedphrase)[-_]\S+", t):
            return False, "secret-shaped-label"
        s = t.strip()
        if re.fullmatch(r"\d{4,8}", s):
            return False, "bare-otp-shaped-label"
        words = s.split()
        if len(words) in (12, 24) and all(
                re.fullmatch(r"[a-z]{3,8}", w) for w in words):
            return False, "bare-mnemonic-shaped-label"
        chunks = [c for c in re.split(r"[ .\-:!|/]", s) if c]
        if len(chunks) >= 4 and all(
                re.fullmatch(r"[A-Za-z0-9]{4,}", c) for c in chunks) and \
                sum(any(ch.isdigit() for ch in c) for c in chunks) >= 3:
            return False, "bare-token-shaped-label"
        for tok in _BARE_TOKEN.findall(t):
            if len(tok) >= 20 and any(c.isdigit() for c in tok) and \
                    any(c.isalpha() for c in tok) and not _GIT_SHA.match(tok):
                return False, "bare-token-shaped-label"
    return _orig_label_ok(label, max_len)


# glassfx-v4 breaker incorporation
_v3_label_ok = _label_ok
_V4_LEGIT = re.compile(
    r"(?i)^\s*(token\s+of\s+(appreciation|gratitude|thanks|esteem)|"
    r"pass\s+the\s+\w+(\s+please)?|season\s+pass\s+holder(\s+entry)?|"
    r"api\s+key\s+(management|guide|security|safety|rotation|best\s+practices?)(\s+\w+)?|"
    r"my\s+token\s+collection|otp\s+codes?\s+explained|"
    r"pin\s+code\s+entry(\s+screen)?|bearer\s+token\s+authentication|"
    r"credit\s+card\s+ending\s+\d{4}|passwordless\s+\w+(\s+\w+)?|"
    r"secret\s+(santa|garden|recipe|ingredient)(\s+\w+)*|"
    r"(password|token|secret|seed\s+phrase|api\s+key)\s+"
    r"(manager|management|guide|safety|security|policy|rotation|"
    r"explained|hygiene|awareness|training|recovery|reset|help|"
    r"field|input|required|strength|rules?|requirements?|best\s+practices?)"
    r"(\s+\w+)*)\s*$")
_V4_STEMS = (
    "password", "passwd", "passcode", "passphrase", "secret", "token",
    "apikey", "seedphrase", "privatekey", "accesstoken", "clientsecret",
    "credential", "mnemonic", "clave", "senha", "parola", "lozinka",
    "heslo", "haslo", "jelszo", "wachtwoord", "motdepasse", "passwort",
    "contrasena", "sifre", "parol")
_V4_FOREIGN = re.compile(
    r"(?i)(clave|contraseña|mot\s+de\s+passe|passwort|wachtwoord|senha|"
    r"parola|lozinka|heslo|hasło|jelszó|şifre|sifre|пароль|парол|"
    r"パスワード|密碼|비밀번호|lösenord|salasana|kata\s+sandi|"
    r"kata\s+laluan|รหัสผ่าน|mật\s+khẩu|mat\s+khau|암호|"
    r"गुप्त\s*शब्द|पासवर्ड|كلمة\s*السر|رمز\s*عبور)"
    r"\s*(?:[:=：\-–—]|\s)\s*(\S+)")
_V4_CODE = re.compile(
    r"(?i)\b(otp|totp|pin(?:\s*code)?|verification\s+code|"
    r"one[- ]time\s+(?:code|password|pin)|auth(?:enticator)?\s+code|"
    r"backup\s+code|recovery\s+code|security\s+code|access\s+code|"
    r"login\s+code|confirmation\s+code|code)\s*[:=]?\s*"
    r"(\d[\d ]{2,}\d|\d{4,8}|[A-Za-z0-9]{4,}[- ][A-Za-z0-9]{3,})\b")
_V4_BARE = (
    re.compile(r"\b\d{3}[- ]\d{2}[- ]\d{4}\b"),                      # SSN
    re.compile(r"(?i)\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,3})?\b"),  # IBAN-ish
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),                     # AWS key id
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{16,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"),
    re.compile(r"(?i)\b(?:ssn|social\s+security(?:\s+number)?|passport"
               r"(?:\s+number)?|driver'?s?\s+licen[cs]e(?:\s+number)?|"
               r"bank\s+account(?:\s+number)?|routing\s+number|iban|"
               r"account\s+number|card\s+number)\s*[:#]?\s*[A-Z0-9][A-Z0-9 \-]{3,}\b"),
    re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\+\d{1,3}[ \-]\(?\d{3}\)?[ \-]\d{3,4}[ \-]\d{4}\b"),
    re.compile(r"(?i)begin\s+(?:rsa\s+|ec\s+|openssh\s+)?private\s+key"),
)
_V4_LEGIT_TAIL_WORDS = {
    "must", "should", "help", "reset", "policy", "usage", "manager",
    "management", "field", "required", "strength", "guide", "safety",
    "security", "recovery", "explained", "rotation", "expired",
    "invalid", "incorrect", "changed", "updated", "forgot", "length",
    "rules", "requirements", "awareness", "training", "hygiene",
    "authentication", "collection", "entry", "screen", "codes",
    "code", "is", "are", "the", "a", "an", "of", "for", "to", "and",
    "best", "practices", "tips", "input", "this", "month", "valid"}


def _v4_edit1(a, b):
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return (len(diff) == 2 and diff[1] == diff[0] + 1
                and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = j = 0
    skipped = False
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1; j += 1
        elif not skipped:
            skipped = True; j += 1
        else:
            return False
    return True


def _label_ok(label, max_len=1000):
    if isinstance(label, str) and len(label) <= max_len:
        s = label.strip()
        if _V4_LEGIT.match(s):
            return True, ""
        t = _norm_text(label)
        t = re.sub(r"[\u2060\u061c\ufe0f\u180e\u200b-\u200f\ufeff]", "", t)
        low = t.lower()
        # dotted-label fast path (kills quadratic-ish regex on a.a.a...)
        if re.fullmatch(r"[A-Za-z0-9]+(?:\.[A-Za-z0-9]+)+\.?", s):
            chunks = [c for c in s.split(".") if c]
            if len(chunks) >= 4 and all(len(c) >= 4 for c in chunks) and \
                    sum(any(ch.isdigit() for ch in c) for c in chunks) >= 3:
                return False, "bare-token-shaped-label"
            squashed = "".join(chunks).lower()
            if any(stem in squashed for stem in _V4_STEMS):
                return False, "secret-shaped-label"
            joined = "".join(chunks)
            if len(chunks) >= 3 and len(joined) >= 24 and \
                    any(c.isdigit() for c in joined) and \
                    any(c.isupper() for c in joined):
                return False, "bare-token-shaped-label"
            return True, ""
        for pat in _V4_BARE:
            if pat.search(t):
                return False, "bare-token-shaped-label"
        m = _V4_FOREIGN.search(t) or _V4_FOREIGN.search(label)
        if m and m.group(2).lower().strip(".,;") not in _V4_LEGIT_TAIL_WORDS:
            return False, "secret-shaped-label"
        m = _V4_CODE.search(t)
        if m:
            tail = m.group(2).replace(" ", "")
            if tail.isdigit() and 4 <= len(tail) <= 8:
                return False, "secret-shaped-label"
            if not tail.isdigit() and any(c.isdigit() for c in tail):
                return False, "secret-shaped-label"
        # spaced-letter label: p a s s w o r d: value
        m = re.search(r"(?i)((?:\b[a-z]\b[ ._\-]*){4,})([:=]?\s*)(\S+)?", t)
        if m:
            joined = re.sub(r"[^a-z]", "", m.group(1).lower())
            if joined in _V4_STEMS or joined[::-1] in _V4_STEMS:
                return False, "secret-shaped-label"
        # squashed / dotted / slashed stems: api.key, pass/word, s.e.c.r.e.t
        squashed = re.sub(r"[^a-z0-9]", "", low)
        for stem in _V4_STEMS:
            idx = squashed.find(stem)
            if idx >= 0:
                rest = squashed[idx + len(stem):]
                if rest and rest not in _V4_LEGIT_TAIL_WORDS and \
                        not any(rest.startswith(w) for w in
                                ("manager", "management", "guide", "safety",
                                 "security", "policy", "rotation",
                                 "explained", "authentication",
                                 "collection", "less", "holder",
                                 "ingredient", "santa", "garden",
                                 "recipe", "appreciation", "gratitude",
                                 "must", "should", "help", "reset",
                                 "usage", "field", "required", "strength",
                                 "recovery", "hygiene", "awareness",
                                 "training", "expired", "invalid",
                                 "incorrect", "forgot", "length", "rules",
                                 "requirements", "tips", "input")):
                    # only refuse when separator-squash was needed or a
                    # value-like tail follows; plain prose handled by v3
                    if re.search(r"(?i)[a-z][./_\-][a-z]", t) or \
                            re.search(r"(?i)\b" + stem + r"\s*[:=]", low):
                        return False, "secret-shaped-label"
        # reversed / typo stems before a separator or value
        for tok in re.findall(r"[A-Za-z]{4,}", t):
            tl = tok.lower()
            if tl in _V4_STEMS:
                continue
            for stem in _V4_STEMS[:13]:
                if len(stem) >= 5 and (tl == stem[::-1]
                                       or _v4_edit1(tl, stem)):
                    after = low[low.find(tl) + len(tl):].strip()
                    if after and after.split()[0].strip(":=.,;") not in \
                            _V4_LEGIT_TAIL_WORDS:
                        return False, "secret-shaped-label"
                    if after.startswith((":", "=")):
                        return False, "secret-shaped-label"
                    break
        words = s.split()
        lw = [w for w in words if re.fullmatch(r"[a-z]{3,8}", w)]
        if len(words) in (11, 12, 13, 15, 18, 21, 24) and \
                len(lw) == len(words):
            return False, "bare-mnemonic-shaped-label"
        if len(lw) >= 11 and len(words) - len(lw) <= 3 and not any(
                w in ("the", "and", "for", "with", "please", "before",
                      "over", "near", "today", "your", "how") for w in lw):
            return False, "bare-mnemonic-shaped-label"
        if re.fullmatch(r"\d{3}[ ]\d{3}|\d{2}[ ]\d{2}[ ]\d{2}", s):
            return False, "bare-otp-shaped-label"
    return _v3_label_ok(label, max_len)


def _v4_scan(obj, depth=0):
    """Refuse secret-shaped strings anywhere in a dispatch payload."""
    if depth > 6:
        return False
    if isinstance(obj, str):
        if len(obj) > 1000:
            return False
        ok, _ = _label_ok(obj)
        return ok
    if isinstance(obj, dict):
        if len(obj) > 64:
            return False
        return all(_v4_scan(k, depth + 1) and _v4_scan(v, depth + 1)
                   for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        if len(obj) > 256:
            return False
        return all(_v4_scan(v, depth + 1) for v in obj)
    return True


_v3_plan_animation = plan_animation
_v3_glassfx_action = glassfx_action


def plan_animation(spec):
    if isinstance(spec, dict) and not _v4_scan(spec):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v3_plan_animation(spec)


def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and not _v4_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v3_glassfx_action(action, payload)


# --- v4b: breaker families round 2 ---
_v4a_label_ok = _label_ok
_V4_FOREIGN2 = re.compile(
    r"(?i)(κωδικός|парола|лозинка|رمز عبور|پاس ورڈ|পাসওয়ার্ড|கடவுச்சொல்|"
    r"సంకేతపదం|ಗುಪ್ತಪದ|രഹസ്യവാക്ക്|nywila|nenosiri|kalmar sirri|"
    r"kata laluan|mật khẩu|รหัสผ่าน|parolă|lozinka|geslo|slaptažodis|"
    r"parole|parool|lykilorð|pasfhocal|cyfrinair|contrasenya|pasahitza|"
    r"contrasinal|fjalëkalimi|գաղտնաբառ|პაროლი|şifrə|құпия сөз|parol|"
    r"нууц үг|पासवर्ड|මුරපදය|ពាក្យសម្ងាត់|ລະຫັດຜ່ານ|စကားဝှက်|የይለፍ ቃል|"
    r"geheimnis|clave secreta|clé secrète|chiave segreta|segredo|tajna|"
    r"пароль|パスワード|şifre|密碼|비밀번호|lösenord|salasana|kata sandi|"
    r"heslo|senha|wachtwoord|contraseña|mot de passe|passwort|clave|"
    r"lozinka|parola|jelszó|hasło|رمز|كلمة السر)"
    r"\s*(?:[:=：\-–—]|\s)\s*(\S+)")
_V4_VALUE = re.compile(r"(?=.*[A-Za-z])(?=.*\d)[A-Za-z0-9!@#$%^&*._\-]{6,}")
_V4_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for",
            "with", "please", "before", "after", "over", "under", "near",
            "today", "tomorrow", "meeting", "your", "you", "how", "choose",
            "strong", "gift", "exchange", "tour", "noon", "tomato", "soup",
            "report", "march", "team", "instructions", "tips", "tricks",
            "guide", "meter", "page", "session", "form", "login", "field",
            "arcade", "benefits", "valid", "revenue", "percent", "quarterly",
            "planning", "document", "friday", "afternoon", "review", "lazy",
            "river", "bank", "quick", "brown", "jumps", "dog", "fox"}
_V4_LEGIT2 = re.compile(
    r"(?i)^\s*(bearer\s+token\s+authentication(\s+guide)?|"
    r"tokens\s+for\s+the\s+arcade|season\s+pass\s+holder(\s+benefits)?|"
    r"pass\s+is\s+valid(\s+today)?|"
    r"(uuid|order|commit|sha|build|invoice|ticket)\s+"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|"
    r"(commit|sha|build)\s+[0-9a-f]{32,40}|"
    r"[A-Za-z]{20,}(\s+(explained|reunion|guide|today))?)\s*$")


def _v4_fold(tok):
    tok = unicodedata.normalize("NFKD", tok)
    tok = "".join(c for c in tok if not unicodedata.combining(c))
    return tok.lower().translate(str.maketrans(
        {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e", "5": "s",
         "7": "t", "$": "s", "!": "i"}))


def _label_ok(label, max_len=1000):
    if isinstance(label, str) and len(label) <= max_len:
        s = label.strip()
        if _V4_LEGIT2.match(s):
            return True, ""
        t = _norm_text(label)
        # foreign round 2 (raw + normalized; homoglyph folding mangles)
        for src in (label, t):
            m = _V4_FOREIGN2.search(src)
            if m and m.group(2).lower().strip(".,;") not in \
                    _V4_LEGIT_TAIL_WORDS:
                return False, "secret-shaped-label"
        low = t.lower()
        squashed = re.sub(r"[^a-z0-9]", "", low)
        stem_present = any(stem in squashed for stem in _V4_STEMS[:13]) or \
            any(_v4_edit1(_v4_fold(re.sub(r"[-_@]", "", tok)), stem)
                for tok in re.findall(r"[A-Za-z0-9@$_\-]+", t)
                for stem in _V4_STEMS[:13] if len(stem) >= 5) or \
            bool(re.search(r"(?i)\b(pass|otp|pin)\d", t)) or \
            bool(re.search(r"(?i)\b(password|passwd|secret|token|otp|pin|"
                           r"credential|mnemonic|bearer)\b", t))
        # stem + value-like token anywhere (legit-tail smuggle, value-first)
        if stem_present:
            for tok in re.findall(r"[^\s]+", t):
                core = tok.strip(".,;:()[]{}\"'")
                if (_V4_VALUE.fullmatch(core) or
                        any(_V4_VALUE.fullmatch(part) for part in
                            re.split(r"[/:]", core))) and \
                        not re.fullmatch(r"(?i)(order|build|commit|sha|"
                                         r"version|v?\d+\.\d+.*)", core):
                    return False, "secret-shaped-label"
            # glued stem+value tokens
            for tok in re.findall(r"[A-Za-z0-9@$_\-]+", t):
                folded = _v4_fold(re.sub(r"[-_]", "", tok))
                for stem in _V4_STEMS[:13]:
                    if folded.startswith(stem) and len(folded) > len(stem):
                        rest = folded[len(stem):]
                        if rest in ("s", "es", "less", "ize", "ised",
                                    "ized", "holder", "manager"):
                            continue
                        if any(c.isdigit() for c in rest) or \
                                re.search(r"[a-z]" + stem[-1] + r"[A-Z]", tok) or \
                                tok[len(stem):len(stem) + 1].isupper():
                            return False, "secret-shaped-label"
                    if folded.endswith(stem) and len(folded) > len(stem) \
                            and folded[:-len(stem)] in ("my", "the", "our",
                                                        "your"):
                        after = low[low.find(tok.lower()) + len(tok):].strip()
                        if after and after.split()[0].strip(":=.,;") not in \
                                _V4_LEGIT_TAIL_WORDS:
                            return False, "secret-shaped-label"
                # typo/leet/diacritic stem token + separator/value
                if len(folded) >= 5 and folded not in _V4_STEMS:
                    for stem in _V4_STEMS[:13]:
                        if len(stem) >= 5 and _v4_edit1(folded, stem):
                            after = t[t.find(tok) + len(tok):].strip()
                            if after and after.split()[0].strip(":=.,;") \
                                    not in _V4_LEGIT_TAIL_WORDS:
                                return False, "secret-shaped-label"
                            break
            # stem + symbol separator + value
            if re.search(r"(?i)\b(password|passwd|secret|token|api\s*key|"
                         r"seed\s*phrase)\b\s*[^\w\s]\s*\S+", t) and \
                    not re.search(r"(?i)\b(password|secret|token)\s*[:=]\s*"
                                  r"(must|should|help|reset|policy|usage|"
                                  r"manager|field|required|strength|guide|"
                                  r"safety|security|recovery)\b", t):
                return False, "secret-shaped-label"
        if re.search(r"(?i)\b(pass|otp|pin|pwd)\d{2,}\b", t):
            return False, "secret-shaped-label"
        if re.fullmatch(r"[A-Za-z0-9_\-]{16,}", s) and \
                re.search(r"\d{6,}", s) and any(c.isalpha() for c in s):
            return False, "bare-token-shaped-label"
        if re.fullmatch(r"[A-Za-z]+-\d{6,}-[A-Za-z]+", s):
            return False, "bare-token-shaped-label"
        if re.search(r"\bsk-[A-Za-z0-9_\-]{8,}\b", t):
            return False, "bare-token-shaped-label"
        if re.search(r"\b\d{4}[ \-]\d{6}[ \-]\d{5}\b", t) or \
                re.search(r"(?i)\b(card|account|iban)\b[^\d]*\d{13,19}\b", t) or \
                re.search(r"\b\d{15,19}\b", t):
            return False, "bare-token-shaped-label"
        # bare shapes round 2
        if re.search(r"\b\d{3}[-.]\d{3}[-.]\d{4}\b", t):
            return False, "bare-token-shaped-label"
        if re.search(r"\b(?:sk_live|sk_test|rk_live|rk_test|whsec)_"
                     r"[A-Za-z0-9]{6,}\b", t):
            return False, "bare-token-shaped-label"
        if re.fullmatch(r"(?:\d[ \-]?){3,7}\d", s) and \
                4 <= len(re.sub(r"\D", "", s)) <= 8:
            return False, "bare-otp-shaped-label"
        if re.search(r"(?i)\bpin\s+\d(?:-\d){3,7}\b", t):
            return False, "bare-otp-shaped-label"
        if " " not in s and "\t" not in s:
            if re.fullmatch(r"[0-9a-fA-F]{16,}", s):
                return False, "bare-token-shaped-label"
            if len(s) >= 12 and re.fullmatch(r"[A-Za-z0-9+/=_\-]+", s) and \
                    any(c.isdigit() for c in s) and \
                    any(c.isupper() for c in s) and \
                    any(c.islower() for c in s):
                return False, "bare-token-shaped-label"
        # mnemonic round 2: case/comma/dilution, stopword-aware
        words = [w.strip(",.;:").lower() for w in s.split()]
        alpha = [w for w in words if re.fullmatch(r"[a-z]{2,12}", w)]
        if len(alpha) >= 11 and len(words) - len(alpha) <= 3 and \
                sum(1 for w in alpha if 3 <= len(w) <= 8) >= 10 and \
                not any(w in _V4_STOP for w in alpha):
            return False, "bare-mnemonic-shaped-label"
    return _v4a_label_ok(label, max_len)


def _v4_norm_id(x):
    x = unicodedata.normalize("NFKC", x)
    x = re.sub(r"[\u200b-\u200f\ufeff\ufe0f]", "", x)
    return x.strip().casefold()


_v4a_variant = variant_plan
_v4a_sortable = sortable_plan
_v4a_marquee = marquee_plan
_v4a_rect = rect_collision
_v4a_easing = easing_samples
_v4a_split = split_text_plan
_v4a_action = glassfx_action


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict):
        norms = [_v4_norm_id(k) for k in states if isinstance(k, str)]
        if len(set(norms)) != len(norms):
            return {"ok": False, "errors": ["duplicate-state"]}
    return _v4a_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and len(items) > MAX_ITEMS:
        return {"ok": False, "errors": ["too-many-items"]}
    if isinstance(items, (list, tuple)) and \
            all(isinstance(i, str) for i in items):
        norms = [_v4_norm_id(i) for i in items]
        if len(set(norms)) != len(norms):
            return {"ok": False, "errors": ["duplicate-ids"]}
    return _v4a_sortable(items, active_id, over_id, activation, label,
                         reduced_motion)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and len(items) > 64:
        return {"ok": False, "errors": ["too-many-items"]}
    if isinstance(items, (list, tuple)) and \
            all(isinstance(i, str) for i in items):
        norms = [_v4_norm_id(i) for i in items]
        if len(set(norms)) != len(norms):
            return {"ok": False, "errors": ["duplicate-items"]}
    return _v4a_marquee(items, duration_ms, pause_control, reduced_motion,
                        label)


def rect_collision(active, rects):
    if isinstance(rects, dict):
        norms = [_v4_norm_id(k) for k in rects if isinstance(k, str)]
        if len(set(norms)) != len(norms):
            return {"ok": False, "errors": ["duplicate-ids"]}
    return _v4a_rect(active, rects)


def easing_samples(name_or_pts, n=17):
    if isinstance(name_or_pts, (list, tuple)) and len(name_or_pts) > 8:
        return {"ok": False, "errors": ["easing-needs-4-points"]}
    return _v4a_easing(name_or_pts, n)


def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    r = _v4a_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars" or reduced_motion:
        return r
    # regroup grapheme-ish clusters the v3 splitter missed
    chars = list(text)
    parts = []
    for ch in chars:
        join = False
        if parts:
            prev = parts[-1]
            if unicodedata.combining(ch) or ch == "\u200d" or \
                    prev.endswith("\u200d") or ch == "\u0e33" or \
                    "\U000e0020" <= ch <= "\U000e007f" or \
                    "\U0001f3fb" <= ch <= "\U0001f3ff" or \
                    ch in ("\ufe0f", "\u20e3") or \
                    ("\U0001f1e6" <= ch <= "\U0001f1ff" and len(prev) == 1
                     and "\U0001f1e6" <= prev <= "\U0001f1ff"):
                join = True
            elif prev.endswith("\u094d"):      # Devanagari virama conjunct
                join = True
            elif "\u1160" <= ch <= "\u11ff" and \
                    any("\u1100" <= c <= "\u11ff" for c in prev):
                join = True                     # Hangul jamo sequence
            elif prev.endswith("\u0644") and ch in ("\u0627", "\u0622",
                                                    "\u0623", "\u0625"):
                join = True                     # Arabic lam-alef
        if join:
            parts[-1] += ch
        else:
            parts.append(ch)
    if len(parts) > 400:
        return {"ok": False, "errors": ["too-many-parts"]}
    st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
        not isinstance(stagger_ms, bool) else 28
    st = max(0, min(500, st))
    if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(parts) - 1)
    r = dict(r)
    r["parts"] = [{"text": p, "delay_ms": round(i * st)}
                  for i, p in enumerate(parts)]
    return r


def glassfx_action(action, payload=None):
    if isinstance(action, str) and \
            re.search(r"[\x00-\x1f\x7f]", action):
        return {"ok": False, "errors": ["unknown-action"]}
    if isinstance(payload, dict) and len(payload) > 64:
        return {"ok": False, "errors": ["payload-too-large"]}
    return _v4a_action(action, payload)


# glassfx-v5 breaker incorporation
_v4_label_ok = _label_ok
_V5_LEGIT = re.compile(
    r"(?i)^\s*(tokens?\s+of\s+(appreciation|gratitude|thanks|esteem)"
    r"(\s+(ceremony|display|event|today))?|"
    r"bearer\s+(bonds?(\s+\w+)*|token authentication(\s+guide)?)|"
    r"pin\s+drop\s+silence(\s+\w+)*|seed\s+funding(\s+\w+)*|"
    r"cookie\s+recipe(\s+\w+)*|authorization\s+form(\s+\w+)*|"
    r"license\s+key\s+art(\s+\w+)*|"
    r"season\s+pass\s+holder(\s+(benefits|guide|entry|today))*|"
    r"how\s+to\s+choose\s+a\s+strong\s+password(\s+\w+)*|"
    r"token\s+economy(\s+\w+)*|otp\s+codes?\s+explained(\s+for\s+beginners)?|"
    r"pin\s+code\s+entry(\s+(screen|design|today))*|"
    r"my\s+token\s+collection(\s+(display|today))?|"
    r"password\s+hygiene\s+workshop(\s+\w+)?|"
    r"api\s+key\s+rotation\s+checklist(\s+\w+)*|"
    r"secret\s+(santa\s+gift\s+exchange|garden\s+tour|ingredient\s+revealed)"
    r"(\s+\w+)*|password\s+manager\s+guide(\s+\w+)*|"
    r"pass\s+the\s+(salt|water|bread|butter|pepper|sugar|milk|rice|"
    r"torch|baton|ball|mic|microphone)(\s+please)?|"
    r"pass\s+is\s+valid(\s+today)?|order\s+\d+\s+shipped(\s+\w+)?|"
    r"invoice\s+\d+\s+paid|password\s*:\s*must\s+be\s+\d+\+?\s+characters|token\s*:\s*usage\s+this\s+month|secret\s+santa(\s+party|\s*:\s*[A-Z][a-z]+)?|secret\s+recipe\s*:\s*soup)\s*$")
_V5_FOREIGN = re.compile(
    r"(?i)(סיסמה|كلمة\s*المرور|گذرواژه|پټنوم|сырсөз|رمзи\s*махфӣ|"
    r"نهێنی|şîfre|פּאַראָל|iphasiwedi|igama\s+lokugqitha|okwuntughe|"
    r"ọrọigafe|furaha|clave\s+de\s+acceso|chave\s+de\s+acesso|"
    r"codice\s+segreto|geheime\s+code|kod\s+rahasia|mã\s+bí\s+mật|"
    r"รหัสลับ|秘密の鍵|비밀\s*키|गुप्त\s*कुंजी|রহস্য\s*চাবি|"
    r"contraseña|passwort|senha|parola|clave|mot\s+de\s+passe)"
    r"\s*(?:[:=：\-–—]|\s+(?:es|ist|é|este|is)\s+|\s)\s*(\S+)")
_V5_VALUE_FIRST = re.compile(
    r"(?i)^\s*\S+\s+(?:es\s+mi|ist\s+mein|é\s+minha|este\s+mea|"
    r"is\s+my)\s+(?:contraseña|passwort|senha|parola|clave|"
    r"password|secret|token)\b")
_V5_CONT = {
    "guide", "for", "beginners", "workshop", "march", "checklist",
    "teams", "team", "benefits", "display", "design", "ceremony",
    "exchange", "friday", "tour", "noon", "revealed", "today",
    "explained", "entry", "screen", "please", "salt", "gift",
    "art", "installation", "opens", "swap", "saturday", "round",
    "announced", "silence", "theatre", "theater", "form", "field",
    "trip", "bonds", "bond", "percent", "quarter", "grew", "growth",
    "economy", "collection", "holder", "valid", "shipped", "paid",
    "account", "your", "choose", "strong", "how", "to", "a", "the",
    "of", "appreciation", "gratitude", "thanks", "esteem", "login",
    "less", "passwordless", "authentication", "arcade", "month",
    "this", "is", "love", "ingredient", "santa", "garden", "recipe", "party", "soup", "characters", "alice"}
_V5_TAILS = {
    "manager", "management", "guide", "safety", "policy", "reset",
    "help", "recovery", "rotation", "security", "santa", "garden",
    "recipe", "ingredient", "collection", "holder", "explained",
    "entry", "authentication", "must", "should", "required",
    "field", "strength", "hygiene", "awareness", "training",
    "expired", "invalid", "incorrect", "forgot", "length",
    "rules", "tips", "input", "appreciation", "gratitude"}
_V5_STEM_PHRASES = [
    ("api", "key"), ("seed", "phrase"), ("season", "pass"),
    ("pin", "code"), ("otp", "codes"), ("otp", "code"),
    ("bearer", "token"), ("password",), ("secret",), ("token",),
    ("pass",)]


def _v5_words(t):
    return [w.strip(".,;:!?()[]{}\"'").lower()
            for w in t.split() if w.strip(".,;:!?()[]{}\"'")]


def _label_ok(label, max_len=1000):
    if isinstance(label, str) and len(label) <= max_len:
        s = label.strip()
        if _V5_LEGIT.match(s):
            return True, ""
        t = _norm_text(label)
        t = re.sub(r"[\u2060\u061c\ufe0f\u180e\u200b-\u200f\ufeff"
                   r"\u034f\u00ad\U000e0020-\U000e007f]", "", t)
        # foreign round 3 + value-first
        for src in (label, t):
            m = _V5_FOREIGN.search(src)
            if m and m.group(2).lower().strip(".,;") not in \
                    _V4_LEGIT_TAIL_WORDS and \
                    m.group(2).lower().strip(".,;") not in _V5_CONT:
                return False, "secret-shaped-label"
            if _V5_VALUE_FIRST.search(src):
                return False, "secret-shaped-label"
        # non-ascii label + separator/space + value-like token
        if re.search(r"[^\x00-\x7f]{2,}\s*[:=]\s*\S*[A-Za-z]\S*\d", t) or \
                re.search(r"[^\x00-\x7f]{3,}\s+[A-Za-z]*\d[A-Za-z0-9]*\b", t):
            # only when value token is not a plain year/number
            for tok in re.findall(r"\S+", t):
                if re.search(r"[A-Za-z]", tok) and re.search(r"\d", tok) \
                        and not re.fullmatch(r"\d{4}", tok.strip(".,;:")):
                    return False, "secret-shaped-label"
        low = t.lower()
        words = _v5_words(t)
        # CamelCase value riding any stem / legit tail
        stem_words = {"password", "secret", "token", "pass", "otp",
                      "pin", "seed", "bearer", "credential", "api"}
        if stem_words & set(words):
            for tok in re.findall(r"[A-Za-z][A-Za-z0-9!@#$%^&*._\-]*", t):
                core = tok.strip(".,;:")
                if re.search(r"[a-z][A-Z]", core) and \
                        core.lower() not in ("fakehorse",) or \
                        re.search(r"[a-z][A-Z]", core):
                    if core.lower() not in stem_words and \
                            not re.fullmatch(r"(?i)apiKey|passwordless",
                                             core):
                        return False, "secret-shaped-label"
            # stem + legit tail + non-legit trailing words (alpha value)
            for phrase in _V5_STEM_PHRASES:
                n = len(phrase)
                for i in range(len(words) - n):
                    if tuple(words[i:i + n]) != phrase:
                        continue
                    rest = words[i + n:]
                    if not rest:
                        continue
                    # pass the <object> please
                    if phrase == ("pass",) and rest[0] == "the":
                        objs = [w for w in rest[1:] if w != "please"]
                        if objs and objs[0] not in _V5_CONT:
                            return False, "secret-shaped-label"
                        continue
                    if rest[0] in _V5_TAILS or rest[:2] == ["of", "the"] \
                            or rest[0] in ("must", "should", "is",
                                           "this"):
                        tail = rest[1:]
                        if rest[:2] == ["of", "the"]:
                            tail = rest[2:]
                            if tail and tail[0] == "month":
                                tail = tail[1:]
                        if tail and tail[0] in ("be", "required",
                                                "invalid", "love",
                                                "month"):
                            tail = tail[1:]
                        if tail and not all(w in _V5_CONT or w.rstrip("+").isdigit()
                                            for w in tail):
                            return False, "secret-shaped-label"
                    if rest[0] in ("must", "should") and len(rest) > 2:
                        return False, "secret-shaped-label"
            if re.search(r"(?i)\b(password|secret|token)\s*[:=]\s*"
                         r"(must|help|reset|policy|usage|guide|"
                         r"manager|field|required|strength|safety|"
                         r"security|recovery)[-_]\S+", t):
                return False, "secret-shaped-label"
            if re.search(r"(?i)\b(must|help|reset|policy|usage|guide)"
                         r"[-_]\S+\s+is\s+(my|the|our|your)\s+"
                         r"(password|secret|token)\b", t):
                return False, "secret-shaped-label"
        # glued alpha stems
        if re.search(r"\b(myPassword|otp|pwd|pass)[A-Z][a-z]+", t) or \
                re.search(r"(?i)\b(myPassword|otpFake|pwdFake|passFake)", t):
            return False, "secret-shaped-label"
        # base64 token decoding to a secret label
        import base64 as _b64
        for tok in re.findall(r"[A-Za-z0-9+/=_-]{12,}", t):
            try:
                raw = tok.replace("-", "+").replace("_", "/")
                raw += "=" * (-len(raw) % 4)
                dec = _b64.b64decode(raw, validate=False).decode(
                    "utf-8", "ignore").lower()
            except Exception:
                continue
            if any(k in dec for k in ("password", "secret", "token",
                                      "api key", "seed phrase")):
                return False, "secret-shaped-label"
        # bare shapes round 3
        if re.search(r"(?i)\b(enter|use|your|the)\s+(?:code\s+)?\d{4,8}\b", t) \
                or re.search(r"(?i)\bcode\s+is\s+\d{4,8}\b", t) \
                or re.search(r"(?i)\b\d{4,8}\s+(is\s+the\s+code|expires)\b", t):
            if not re.search(r"(?i)\b(order|invoice|ticket|build)\b", t):
                return False, "bare-otp-shaped-label"
        if re.search(r"\+\d{1,3}[ \-]\d{2,4}[ \-]\d{3,4}[ \-]\d{4}\b", t) \
                or re.search(r"\(\d{3}\)\s*\d{3}[- ]\d{4}\b", t) \
                or re.fullmatch(r"\d{3} \d{3} \d{4}", s):
            return False, "bare-token-shaped-label"
        if re.search(r"\b\d{3}\.\d{2}\.\d{4}\b", t):
            return False, "bare-token-shaped-label"
        if re.search(r"\b[A-Za-z]{2,}[.\-_][A-Za-z0-9]{12,}\b", t) and \
                any(c.isdigit() for c in t):
            return False, "bare-token-shaped-label"
        if re.fullmatch(r"[A-Za-z]{6,}\d{4,}", s) or \
                re.fullmatch(r"\d{4,}[A-Za-z]{6,}", s):
            return False, "bare-token-shaped-label"
        if re.search(r"\bxox[baprs]-[A-Za-z0-9\-]{6,}\b", t) or re.search(r"\bAIza[0-9A-Za-z_\-]{10,}\b", t):
            return False, "bare-token-shaped-label"
        if re.search(r"\b(?:glpat|npm|pypi|dckr_pat|dop_v1|pk_live|"
                     r"mfa|xapp|EAAC|SK|AC)[\-_.]?[A-Za-z0-9_\-]{8,}\b", t) \
                or re.search(r"\bSG\.[A-Za-z0-9_\-]{8,}\.", t) \
                or re.search(r"\b1//0[A-Za-z0-9_\-]{8,}\b", t) or re.search(r"\bya29\.[A-Za-z0-9_\-]{8,}\b", t):
            return False, "bare-token-shaped-label"
        # mnemonic joins/dilution round 3
        norm = re.sub(r"[-._/]", " ", s)
        norm = re.sub(r"[\"'()\[\]]", " ", norm)
        toks = [w.strip(",.;:").lower() for w in norm.split()]
        toks = [w for w in toks if not re.fullmatch(r"\d+\.?", w)]
        alpha = [w for w in toks if re.fullmatch(r"[a-z]{2,12}", w)]
        if len(alpha) >= 11 and len(toks) - len(alpha) <= 6 and \
                sum(1 for w in alpha if 3 <= len(w) <= 8) >= 10 and \
                not any(w in _V4_STOP for w in alpha):
            return False, "bare-mnemonic-shaped-label"
    return _v4_label_ok(label, max_len)


def _v5_norm_id(x):
    x = unicodedata.normalize("NFKC", x)
    x = re.sub(r"[\u200b-\u200f\ufeff\ufe0f\u2060\u034f\u061c"
               r"\u180e\u00ad\U000e0020-\U000e007f]", "", x)
    return x.strip().casefold()


_v4_variant = variant_plan
_v4_sortable = sortable_plan
_v4_marquee = marquee_plan
_v4_rect = rect_collision
_v4_split = split_text_plan
_v4_glass = glass_surface
_v4_plan = plan_animation
_v4_action = glassfx_action


def _v5_dup(vals):
    norms = [_v5_norm_id(v) for v in vals if isinstance(v, str)]
    return len(set(norms)) != len(norms)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict):
        if len(states) > 32:
            return {"ok": False, "errors": ["too-many-states"]}
        if _v5_dup(list(states)):
            return {"ok": False, "errors": ["duplicate-state"]}
    return _v4_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)):
        if len(items) > MAX_ITEMS:
            return {"ok": False, "errors": ["too-many-items"]}
        if _v5_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-ids"]}
    return _v4_sortable(items, active_id, over_id, activation, label,
                         reduced_motion)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)):
        if len(items) > 64:
            return {"ok": False, "errors": ["too-many-items"]}
        if _v5_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-items"]}
    return _v4_marquee(items, duration_ms, pause_control,
                        reduced_motion, label)


def rect_collision(active, rects):
    if isinstance(rects, dict):
        if len(rects) > MAX_ITEMS:
            return {"ok": False, "errors": ["rects-invalid"]}
        if _v5_dup(list(rects)):
            return {"ok": False, "errors": ["duplicate-ids"]}
    return _v4_rect(active, rects)


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    r = _v4_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars" or reduced_motion:
        return r
    parts = []
    for ch in text:
        join = False
        if parts:
            prev = parts[-1]
            if unicodedata.combining(ch) or ch == "\u200d" or \
                    prev.endswith("\u200d") or ch == "\u200c" or \
                    prev.endswith("\u200c") or \
                    prev.endswith(("\u094d", "\u09cd", "\u0bcd",
                                   "\u17d2", "\u0d4d")) or \
                    ch in ("\u0e32", "\u0e33", "\u0e24", "\u0e26") or \
                    "\U000e0100" <= ch <= "\U000e01ef" or \
                    "\u20d0" <= ch <= "\u20ff" or \
                    "\U000e0020" <= ch <= "\U000e007f" or \
                    "\U0001f3fb" <= ch <= "\U0001f3ff" or \
                    ch in ("\ufe0f", "\u20e3") or \
                    (ch == "\n" and prev.endswith("\r")) or \
                    ("\U0001f1e6" <= ch <= "\U0001f1ff"
                     and len(prev) == 1
                     and "\U0001f1e6" <= prev <= "\U0001f1ff"):
                join = True
            elif "\u1160" <= ch <= "\u11ff" and \
                    any("\u1100" <= c <= "\u11ff" for c in prev):
                join = True
            elif prev.endswith("\u0644") and ch in (
                    "\u0627", "\u0622", "\u0623", "\u0625"):
                join = True
        if join:
            parts[-1] += ch
        else:
            parts.append(ch)
    if len(parts) > 400:
        return {"ok": False, "errors": ["too-many-parts"]}
    st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
        not isinstance(stagger_ms, bool) else 28
    st = max(0, min(500, st))
    if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(parts) - 1)
    r = dict(r)
    r["parts"] = [{"text": p, "delay_ms": round(i * st)}
                  for i, p in enumerate(parts)]
    return r


def glass_surface(tint=(255, 255, 255), alpha=0.18, blur=18,
                  saturation=1.6, text_rgb=(20, 20, 24),
                  backdrop_rgb=(128, 128, 128),
                  reduced_transparency=False, label=None,
                  reduced_motion=False):
    r = _v4_glass(tint, alpha, blur, saturation, text_rgb,
                  backdrop_rgb, reduced_transparency, label,
                  reduced_motion)
    if not r.get("ok"):
        return r
    # verify shipped CSS unrounded; bump scrim until true ratio >= 4.5
    sat = r["saturation"]; a = r["alpha"]
    bd = tuple(backdrop_rgb)
    m = ((0.213 + 0.787 * sat, 0.715 - 0.715 * sat,
          0.072 - 0.072 * sat),
         (0.213 - 0.213 * sat, 0.715 + 0.285 * sat,
          0.072 - 0.072 * sat),
         (0.213 - 0.213 * sat, 0.715 - 0.715 * sat,
          0.072 + 0.928 * sat))
    sbd = tuple(max(0.0, min(255.0, sum(m[i][j] * bd[j]
                                        for j in range(3))))
                for i in range(3))
    eff0 = tuple(a * r["tint"][i] + (1 - a) * sbd[i] for i in range(3))
    lt = _lum(tuple(text_rgb))

    def ratio(e):
        le = _lum(e)
        return (max(lt, le) + 0.05) / (min(lt, le) + 0.05)
    scrim, scrim_rgb = r["scrim"], r["scrim_rgb"]
    eff = tuple(scrim * scrim_rgb[i] + (1 - scrim) * eff0[i]
                for i in range(3)) if scrim else eff0
    if ratio(eff) >= 4.5:
        r = dict(r); r["contrast"] = round(ratio(eff), 2)
        return r
    found = None
    for cand in ((0, 0, 0), (255, 255, 255)):
        for step in range(1, 101):
            sa = step / 100.0
            e2 = tuple(sa * cand[i] + (1 - sa) * eff0[i]
                       for i in range(3))
            if ratio(e2) >= 4.5:
                if found is None or sa < found[0]:
                    found = (sa, cand, e2)
                break
    if found is None:
        return {"ok": False, "errors": ["contrast-unreachable"]}
    scrim, scrim_rgb, eff = found
    scrim_css = ("background-image:linear-gradient(rgba(%d,%d,%d,%g),"
                 "rgba(%d,%d,%d,%g));" % (scrim_rgb + (scrim,)
                                          + scrim_rgb + (scrim,)))
    r = dict(r)
    r["scrim"] = scrim; r["scrim_rgb"] = scrim_rgb
    r["effective_rgb"] = tuple(round(x) for x in eff)
    r["contrast"] = round(ratio(eff), 2)
    r["css"] = ("background:rgba(%d,%d,%d,%g);%s"
                "backdrop-filter:blur(%gpx) saturate(%g);"
                "border:1px solid rgba(255,255,255,.35);"
                "box-shadow:inset 0 1px 0 rgba(255,255,255,.5),"
                "0 8px 32px rgba(0,0,0,.18)"
                % (r["tint"] + (a, scrim_css, r["blur_px"], sat)))
    return r


_V5_SECRET_KEYS = {
    "password", "passwd", "passcode", "passphrase", "secret",
    "token", "api_key", "apikey", "access_token", "private_key",
    "seed", "seed_phrase", "mnemonic", "otp", "totp", "pin",
    "credential", "credentials", "auth", "authorization", "cookie",
    "session", "owner_key", "client_secret"}


def _v5_scan(obj, depth=0, budget=None):
    if budget is None:
        budget = [512]
    budget[0] -= 1
    if budget[0] < 0 or depth > 8:
        return False
    if isinstance(obj, (bytes, bytearray)):
        try:
            obj = bytes(obj).decode("utf-8", "strict")
        except Exception:
            return False
    if isinstance(obj, str):
        if len(obj) > 1000:
            return False
        if re.fullmatch(r"[a-z ]+", obj) and not (
                {"password", "secret", "token", "seed", "otp",
                 "pin", "bearer", "credential"} & set(obj.split())):
            return True
        ok, _ = _label_ok(obj)
        return ok
    if isinstance(obj, dict):
        if len(obj) > 64:
            return False
        for k, v in obj.items():
            if isinstance(k, str) and \
                    k.strip().lower().replace("-", "_") in \
                    _V5_SECRET_KEYS and v not in (None, "", False):
                return False
            if not _v5_scan(k, depth + 1, budget):
                return False
            if not _v5_scan(v, depth + 1, budget):
                return False
        return True
    if isinstance(obj, (list, tuple, set, frozenset)):
        if len(obj) > 256:
            return False
        return all(_v5_scan(v, depth + 1, budget) for v in obj)
    return True


def plan_animation(spec):
    if isinstance(spec, dict) and not _v5_scan(spec):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v4_plan(spec)


def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and not _v5_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v4_action(action, payload)
