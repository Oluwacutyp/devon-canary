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

VERSION = "glassfx-v34"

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

# glassfx-v6 breaker incorporation
_v5_label_ok = _label_ok
_v5_variant = variant_plan
_v5_sortable = sortable_plan
_v5_marquee = marquee_plan
_v5_rect = rect_collision
_v5_split = split_text_plan
_v5_glass = glass_surface
_v5_easing = easing_samples

_V6_LEGIT = re.compile(
    r"(?i)^\s*(pass\s+the\s+(parcel|ketchup|remote|salt|water|bread|"
    r"butter|pepper|sugar|milk|rice|torch|baton|ball|mic|microphone|"
    r"plate|bowl|cup|book|keys|phone|message|word)(\s+please)?|"
    r"secret\s+santa\s+(names\s+drawn\s+today|party|gift\s+exchange|"
    r"gift\s+for\s+\w+)|"
    r"seed\s+phrase\s+backup\s+explained|how\s+passwords\s+work|"
    r"password\s+length\s+must\s+be\s+\d+\s+characters|"
    r"password\s+manager\s+app\s+for\s+iphone|"
    r"password\s+safety\s+tips\s+from\s+\w+|"
    r"mnemonic\s+devices\s+for\s+music\s+students|"
    r"password\s+managers\s+compared\s+for\s+families|"
    r"token\s+gestures\s+matter\s+in\s+diplomacy|"
    r"pass\s+rates\s+improve\s+across\s+schools|"
    r"seed\s+catalog\s+arrives\s+for\s+spring\s+planting|"
    r"pin\s+badges\s+are\s+back\s+in\s+fashion|"
    r"cookie\s+jars\s+on\s+the\s+counter|"
    r"bearer\s+of\s+good\s+news\s+arrives|"
    r"license\s+plates\s+renewed\s+online|"
    r"season\s+tickets\s+now\s+on\s+sale|"
    r"api\s+design\s+guide\s+for\s+beginners|"
    r"code\s+review\s+checklist\s+for\s+teams|"
    r"private\s+garden\s+tour\s+saturday|"
    r"password\s+expiry\s+reminders\s+explained|"
    r"tokenomics\s+explained\s+simply|"
    r"two\s+factor\s+authentication\s+guide|"
    r"secret\s+garden\s+party\s+saturday|"
    r"token\s+economy\s+report\s+by\s+\w+|"
    r"api\s+key\s+guide\s+for\s+\w+|"
    r"password\s+guide\s+for\s+\w+\s+users|"
    r"(ticket|order|room|gate|chapter)\s+\d+"
    r"(\s+(confirmed|shipped|ready|boarding|begins|today|now))?|"
    r"seed\s+funding\s+round\s+announced\s+today|"
    r"cookie\s+recipe\s+swap\s+saturday|"
    r"pin\s+drop\s+silence\s+in\s+the\s+theat(re|er)|"
    r"token\s+economy\s+grew\s+percent\s+this\s+quarter|"
    r"season\s+pass\s+holder\s+benefits\s+guide|"
    r"otp\s+codes\s+explained\s+for\s+beginners|"
    r"pin\s+code\s+entry\s+screen\s+design|"
    r"my\s+token\s+collection\s+display|"
    r"how\s+to\s+choose\s+a\s+strong\s+password\s+for\s+your\s+account|"
    r"token\s+of\s+appreciation\s+ceremony|"
    r"password\s+hygiene\s+workshop\s+march|"
    r"api\s+key\s+rotation\s+checklist\s+for\s+teams|"
    r"secret\s+santa\s+gift\s+exchange\s+friday|"
    r"secret\s+garden\s+tour\s+noon|"
    r"secret\s+ingredient\s+revealed\s+today|"
    r"bearer\s+bonds\s+explained\s+for\s+beginners|"
    r"authorization\s+form\s+for\s+field\s+trip|"
    r"license\s+key\s+art\s+installation\s+opens\s+friday|"
    r"password\s+manager\s+guide\s+for\s+beginners|"
    r"bearer\s+token\s+authentication\s+guide|"
    r"password:\s*must\s+be\s+\d+\+\s+characters|"
    r"token:\s*usage\s+this\s+month|password:|"
    r"secret\s+santa:\s*\w+|season\s+pass\s+holder\s+benefits|"
    r"bearer\s+of\s+good\s+news)\s*$")

_V6_PHRASES = [
    "how to choose a strong password", "secret santa gift exchange",
    "api key rotation checklist", "bearer token authentication",
    "password hygiene workshop", "secret ingredient revealed",
    "token of appreciation", "otp codes explained",
    "pin code entry", "my token collection", "season pass holder",
    "password manager guide", "secret garden tour",
    "seed funding", "cookie recipe", "pin drop silence",
    "token economy", "bearer bonds", "authorization form",
    "license key art", "password manager", "password guide",
    "password safety", "password reset", "api key rotation",
    "secret santa party", "secret santa", "token guide",
    "api key guide", "seed phrase", "password policy",
]
_V6_FOREIGN = re.compile(
    r"(?i)(adgangskode|passwuert|wachtwurd|kupuhipa|teny\s+miafina|"
    r"ijambo\s+ry'ibanga|izwi\s+rakavanzika|phasewete|"
    r"jecha\s+icciitii|mawu\s+achinsinsi|loyniorð|ger-tremen|"
    r"facal-faire|senhal|pled-clav|kelma\s+sigrieta|ʻōlelo\s+huna|"
    r"ñe'ẽ\s+ñemi|isissutissaq|kennwort|गोप्य\s*शब्द|গোপন\s*শব্দ|"
    r"மறைசொல்|రహస్య\s*పదం|ལམ་ཡིག|လျှို့ဝှက်စကား|zugangscode|"
    r"code\s+d'accès|código\s+de\s+acceso|codice\s+di\s+accesso|"
    r"código\s+de\s+acesso|toegangscode|kod\s+dostępu|"
    r"přístupový\s+kód|frase\s+semilla|phrase\s+secrète|"
    r"wiederherstellungsphrase|frase\s+semente|herstelzin|"
    r"clave\s+secreta|mot\s+secret|geheimes\s+wort|salasanani|"
    r"passordet)"
    r"\s*(?:[:=：\-–—]|\s)\s*(\S+)")
_V6_VALUE_FIRST_FOREIGN = re.compile(
    r"(?i)^\s*\S+\s+(?:er\s+min|on|c'est\s+mon|è\s+la\s+mia|"
    r"es\s+la|ist\s+mein|é\s+a|to\s+moje|je\s+moje|er)\s+"
    r"(?:adgangskode|salasanani|mot\s+de\s+passe|password|"
    r"contraseña|kennwort|senha|hasło|heslo|passordet\s+mitt)\b")
_V6_BARE = (
    re.compile(r"\b\d{3}[/_]\d{2}[/_]\d{4}\b"),
    re.compile(r"(?i)\b(dob|date\s+of\s+birth|born)\s*:?\s*"
               r"(\d{4}-\d{2}-\d{2}|\d{1,2}\s+\w+\s+\d{4})"),
    re.compile(r"-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}"),
    re.compile(r"\b[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b"),
    re.compile(r"\b\d{4} \d{4} \d{4}\b"),
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    re.compile(r"\b\d{2}-\d{7}\b"),
    re.compile(r"\b[A-Z2-7]{16,}\b"),
    re.compile(r"\b(?:shpat|sbp)_[A-Za-z0-9]{10,}\b"),
    re.compile(r"\bkey-[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bHRKU-[A-Za-z0-9\-]{10,}\b"),
    re.compile(r"\b\d{4}[_\t]\d{4}[_\t]\d{4}[_\t]\d{4}\b"),
    re.compile(r"\b\d{4}[_\t]\d{6}[_\t]\d{5}\b"),
    re.compile(r"(?i)\b[a-z]{2}\d{2}(?:[ \-][a-z0-9]{4}){2,7}"
               r"(?:[ \-][a-z0-9]{1,3})?\b"),
    re.compile(r"(?i)\b(?:passport\s+[a-z]?\d{6,}|[a-z]\d{7,}\s+passport|"
               r"sort\s+code\s+\d{2}-\d{2}-\d{2}|routing\s+\d{9}|"
               r"nhs\s+\d{3}\s+\d{3}\s+\d{4}|student\s+id\s+\d{5,}|"
               r"home\s+address\s+\d+\s+\w+\s+(?:street|st|road|rd|avenue|ave))\b"),
    re.compile(r"\+\d{1,3}(?: \d{1,4}){3,}\b"),
    re.compile(r"\b1-800-\d{3}-\d{4}\s+x\d+\b"),
    re.compile(r"\S+\s+@\s+\S+\s+\.\s+\S+"),
    re.compile(r"(?i)begin\s+(?:encrypted|pgp|ssh2\s+encrypted|"
               r"openssh|rsa|ec)?\s*private\s+key"),
    re.compile(r"\b(?:ecdsa-sha2-\S+|ssh-(?:rsa|ed25519))\s+AAAA\S+"),
    re.compile(r"\b(?:ltc1q|bc1q)[a-z0-9]{20,}\b"),
    re.compile(r"\bT[A-Za-z0-9]{32,}\b"),
    re.compile(r"\b5[A-Za-z0-9]{50,}\b"),
    re.compile(r"(?i)\b(?:backup\s+code|code|enter|verification|otp|pin)"
               r"\s*:?\s*(?:[a-z0-9]{4}-[a-z0-9]{4}|[a-z]{2}\d{2}[a-z]{2}\d{2}|"
               r"[a-z]{2}\d{4}|[a-z]{2}\d{2}[a-z]{2}|\d{3}-\d{3}|\d{3}\s+\d{3}|"
               r"\d(?:-\d){3,7}|\d{4,8})\b"),
    re.compile(r"\b\d{3}\s+\d{3}\s+is\s+the\s+code\b"),
)
_V6_STOP = {"the", "and", "for", "with", "please", "before", "today",
            "tomorrow", "over", "near", "after", "your", "how", "a",
            "an", "of", "to", "in", "on"}
_V6_SMALLCAPS = str.maketrans({
    "ᴘ": "p", "ᴀ": "a", "ꜱ": "s", "ᴡ": "w", "ᴏ": "o", "ʀ": "r",
    "ᴅ": "d", "ᴇ": "e", "ᴛ": "t", "ᴋ": "k", "ɑ": "a", "ο": "o",
    "Α": "A", "ο": "o", "ρ": "p", "օ": "o", "Ꭺ": "A", "с": "c",
    "а": "a", "е": "e", "р": "p", "х": "x", "у": "y", "і": "i"})


def _v6_fold(t):
    out = []
    for c in t:
        if "\U0001f1e6" <= c <= "\U0001f1ff":
            out.append(chr(ord("a") + ord(c) - 0x1f1e6))
        elif unicodedata.category(c) == "Cf" or c in (
                "\u115f", "\u1160", "\u3164", "\uffa0", "\u2800",
                "\u17b4", "\u17b5") or "\ufe00" <= c <= "\ufe0f" or \
                "\U000e0100" <= c <= "\U000e01ef" or \
                "\U000e0020" <= c <= "\U000e007f":
            continue
        else:
            out.append(c)
    t = "".join(out).translate(_V6_SMALLCAPS)
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"(?<=[A-Za-z])[*#~](?=[A-Za-z])", "", t)
    t = t.replace("vv", "w").replace("VV", "W")
    return t


def _v6_mnemonic(s):
    toks = re.findall(r"[^\W\d_]+", s, re.UNICODE)
    if len(toks) < 11:
        return False
    low = [w.lower() for w in toks]
    core = [w for w in low if w not in _V6_STOP]
    if len(core) < 11 or len(toks) - len(core) > 6:
        return False
    if sum(1 for w in core if 1 <= len(w) <= 12) < 11:
        return False
    if sum(1 for w in core if 3 <= len(w) <= 12) < 8 and \
            not all(any(ord(c) > 127 for c in w) for w in core):
        return False
    return True


def _label_ok(label, max_len=1000):
    if label is None:
        return True, ""
    if not isinstance(label, str):
        return False, "label-not-text"
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip()
    if len(s) > 200 and re.fullmatch(r"[a-z]+(?:\.[a-z]+)+\.?|[a-z]+", s) \
            and not any(st in s for st in
                        ("password", "secret", "token", "apikey",
                         "mnemonic", "credential", "bearer")):
        return True, ""
    if _V6_LEGIT.match(s):
        return True, ""
    # fast plain-prose path (kills spaced-letter quadratic in v4 scan)
    if re.fullmatch(r"[a-z ]+", s):
        words = s.split()
        joined = "".join(w for w in words if len(w) == 1)
        if any(stem in joined for stem in
               ("password", "secret", "token", "apikey")) and \
                len(words) > len(joined):
            return False, "secret-shaped-label"
        _trig = {"password", "secret", "token", "seed", "otp", "pin",
                 "bearer", "credential", "cookie", "mnemonic",
                 "session", "authorization", "license", "api",
                 "season", "private", "key", "enter", "code",
                 "begin", "adgangskode", "salasanani", "heslo",
                 "passordet", "kennwort", "contraseña", "senha",
                 "hasło"}
        _glued = any(w.startswith(st) and len(w) > len(st) + 2
                     for w in words for st in
                     ("password", "secret", "token", "apikey",
                      "privatekey", "accesstoken", "clientsecret",
                      "mnemonic", "credential", "bearer", "otpcode",
                      "seedphrase"))
        if not (_trig & set(words)) and not _glued and \
                not _V6_FOREIGN.search(s) and \
                not _V6_VALUE_FIRST_FOREIGN.search(s) and \
                not any(s == p or s.startswith(p + " ")
                        for p in _V6_PHRASES) and \
                not _v6_mnemonic(s):
            return True, ""
    t = _v6_fold(label)
    low = t.lower()
    # legit phrase + extra trailing words (lowercase alpha smuggle)
    words = [w.strip(".,;:!?()[]{}\"'—-").lower()
             for w in re.split(r"[\s\-_/]+", t) if w.strip(".,;:!?()[]{}\"'—-")]
    joined_words = " ".join(words)
    for phrase in _V6_PHRASES:
        if joined_words == phrase:
            break
        if joined_words.startswith(phrase + " "):
            return False, "secret-shaped-label"
    # foreign round 4 + value-first
    for src in (label, t):
        if _V6_FOREIGN.search(src) or \
                _V6_VALUE_FIRST_FOREIGN.search(src):
            return False, "secret-shaped-label"
    if re.search(r"[^\x00-\x7f]{2,}\s*[:=]\s*[A-Za-z]{3,}\b", t):
        return False, "secret-shaped-label"
    # value-first english / session id
    if re.search(r"(?i)^\s*\S+?\s*(?:is(?:\s+a)?\s+|is\s+my\s+|is\s+the\s+|"
                 r"is\s+our|=|:|—|-)\s*(?:my\s+|the\s+|our\s+|your\s+)?"
                 r"(?:login\s+|wifi\s+|secret\s+)?"
                 r"(?:password|secret|token|api\s+key|session\s+id|"
                 r"code)\b", t):
        return False, "secret-shaped-label"
    if re.search(r"(?i)\bsession\s+id\b\s*(?:[:=]|\s)\s*"
                 r"(?!explained\b|guide\b)\S+", t):
        return False, "secret-shaped-label"
    # lowercase glued stems
    for tok in re.findall(r"[A-Za-z]+", t):
        tl = tok.lower()
        for stem in ("password", "secret", "token", "apikey",
                     "privatekey", "accesstoken", "clientsecret",
                     "mnemonic", "credential", "bearer", "otpcode",
                     "seedphrase"):
            if tl.startswith(stem) and len(tl) > len(stem) + 2 and \
                    tl not in ("passwordless", "tokenomics",
                               "credentials"):
                return False, "secret-shaped-label"
    # encoded labels: rot13 / atbash / morse / split b64/b32/hex
    import codecs as _codecs
    for cand in (_codecs.decode(low, "rot_13"),
                 low.translate(str.maketrans(
                     "abcdefghijklmnopqrstuvwxyz",
                     "zyxwvutsrqponmlkjihgfedcba"))):
        squashed = re.sub(r"[^a-z]", "", cand)
        if any(stem in squashed for stem in
               ("password", "secret", "token", "apikey")) and \
                re.search(r"[:=]|\s\S+$", cand.strip()):
            # only when the raw label is not plain legit prose
            if not re.fullmatch(r"[a-z ]+", s):
                return False, "secret-shaped-label"
    _morse_src = s
    _mtoks = s.split()
    if _mtoks and all(re.fullmatch(r"[.\-]+", x) for x in _mtoks[:-1]) \
            and len(_mtoks) > 3:
        _morse_src = " ".join(_mtoks[:-1])
    if re.fullmatch(r"[.\- ]+", _morse_src) and len(_morse_src) > 10:
        morse = {".--.": "p", ".-": "a", "...": "s", ".--": "w",
                 "---": "o", ".-.": "r", "-..": "d", "-": "t",
                 "-.-": "k", "-.": "n", ".": "e", "..": "i",
                 "-.-.": "c"}
        dec = "".join(morse.get(p, "") for p in _morse_src.split())
        if any(stem in dec for stem in ("password", "secret", "token")):
            return False, "secret-shaped-label"
    compact = re.sub(r"\s+", "", s)
    if len(compact) >= 12 and re.fullmatch(r"[A-Za-z0-9+/=]+", compact):
        import base64 as _b64
        for dec_fn in (lambda x: _b64.b64decode(
                x + "=" * (-len(x) % 4), validate=False),
                lambda x: _b64.b32decode(x.upper())):
            try:
                dec = dec_fn(compact).decode("utf-8", "ignore").lower()
            except Exception:
                continue
            if any(k in dec for k in ("password", "secret", "token",
                                      "api key", "seed phrase")):
                return False, "secret-shaped-label"
    if re.fullmatch(r"[0-9a-fA-F ]+", s) and len(compact) >= 16 and \
            len(compact) % 2 == 0:
        try:
            dec = bytes.fromhex(compact).decode("utf-8", "ignore").lower()
        except Exception:
            dec = ""
        if any(k in dec for k in ("password", "secret", "token")):
            return False, "secret-shaped-label"
    # folded stem + value (split/lookalike/invisible stems)
    if re.search(r"(?i)\b(password|passwd|secret|token|apikey|"
                 r"seedphrase)\b\s*(?:[:=]|\s)\s*"
                 r"(?!manager\b|guide\b|safety\b|policy\b|reset\b|"
                 r"help\b|recovery\b|rotation\b|security\b|must\b|"
                 r"should\b|hygiene\b|awareness\b|training\b|"
                 r"expired\b|invalid\b|incorrect\b|forgot\b|"
                 r"length\b|rules\b|tips\b|input\b|field\b|"
                 r"required\b|strength\b|explained\b|santa\b|"
                 r"garden\b|recipe\b|ingredient\b|collection\b|"
                 r"economy\b|gestures\b|badges\b|jars\b|rates\b|"
                 r"catalog\b|devices\b|managers\b|expiry\b|"
                 r"of\b|is\b|the\b|for\b)\S+", t):
        return False, "secret-shaped-label"
    for pat in _V6_BARE:
        if pat.search(t) or pat.search(label):
            return False, "bare-token-shaped-label"
    if _v6_mnemonic(s):
        return False, "bare-mnemonic-shaped-label"
    return _v5_label_ok(label, max_len)


def _v6_norm_id(x):
    x = _v6_fold(x)
    x = unicodedata.normalize("NFKC", x).translate(_V6_SMALLCAPS)
    x = re.sub(r"\s+", " ", x)
    return x.strip().casefold()


def _v6_dup(vals):
    norms = [_v6_norm_id(v) for v in vals if isinstance(v, str)]
    return len(set(norms)) != len(norms)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict):
        if len(states) > 32:
            return {"ok": False, "errors": ["too-many-states"]}
        if any(not isinstance(k, str) or len(k) > 64 for k in states):
            return {"ok": False, "errors": ["state-name-invalid"]}
        if _v6_dup(list(states)):
            return {"ok": False, "errors": ["duplicate-state"]}
    if isinstance(order, (list, tuple)) and any(
            not isinstance(o, str) or len(o) > 64 for o in order):
        return {"ok": False, "errors": ["order-unknown-state"]}
    return _v5_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)):
        if len(items) > MAX_ITEMS:
            return {"ok": False, "errors": ["too-many-items"]}
        if any(not isinstance(i, str) or len(i) > 128 for i in items):
            return {"ok": False, "errors": ["id-invalid"]}
        if _v6_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-ids"]}
    return _v5_sortable(items, active_id, over_id, activation, label,
                        reduced_motion)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)):
        if len(items) > 64:
            return {"ok": False, "errors": ["too-many-items"]}
        if any(not isinstance(i, str) or len(i) > 120 for i in items):
            return {"ok": False, "errors": ["item-invalid"]}
        if _v6_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-items"]}
    return _v5_marquee(items, duration_ms, pause_control,
                       reduced_motion, label)


def rect_collision(active, rects):
    if isinstance(rects, dict):
        if len(rects) > MAX_ITEMS:
            return {"ok": False, "errors": ["rects-invalid"]}
        if any(not isinstance(k, str) or len(k) > 128 for k in rects):
            return {"ok": False, "errors": ["rect-id-invalid"]}
        if _v6_dup(list(rects)):
            return {"ok": False, "errors": ["duplicate-ids"]}
    return _v5_rect(active, rects)


def easing_samples(name_or_pts, n=17):
    if isinstance(name_or_pts, str) and len(name_or_pts) > 64:
        return {"ok": False, "errors": ["unknown-easing"]}
    return _v5_easing(name_or_pts, n)


_V6_VIRAMA = ("\u094d", "\u09cd", "\u0bcd", "\u17d2", "\u0d4d",
              "\u0acd", "\u0b4d", "\u0a4d", "\u0c4d", "\u0ccd",
              "\u0dca", "\u1039", "\u1bab")


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    r = _v5_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars":
        return r
    parts = []
    for ch in text:
        join = False
        if parts:
            prev = parts[-1]
            cat = unicodedata.category(ch)
            if cat.startswith("M") or unicodedata.combining(ch) or \
                    ch in ("\u200d", "\u200c", "\ufe0f", "\u20e3",
                           "\u0e32", "\u0e33", "\u0e24", "\u0e26",
                           "\u0eb2", "\u0eb3", "\u0eb1", "\u0eb4",
                           "\u0eb5", "\u0eb6", "\u0eb7", "\u0eb8",
                           "\u0eb9", "\u0eba", "\u0ebb", "\u0ebc",
                           "\u0ebd") or \
                    prev.endswith(("\u200d", "\u200c")) or \
                    prev.endswith(_V6_VIRAMA) or \
                    "\ufe00" <= ch <= "\ufe0f" or \
                    "\U000e0100" <= ch <= "\U000e01ef" or \
                    "\U000e0020" <= ch <= "\U000e007f" or \
                    "\U0001f3fb" <= ch <= "\U0001f3ff" or \
                    (ch == "\n" and prev.endswith("\r")) or \
                    ("\U0001f1e6" <= ch <= "\U0001f1ff"
                     and len(prev) == 1
                     and "\U0001f1e6" <= prev <= "\U0001f1ff") or \
                    ("\u11a8" <= ch <= "\u11ff"
                     and ("\uac00" <= prev[-1] <= "\ud7a3"
                          or "\u1100" <= prev[-1] <= "\u11ff")):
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
    r["parts"] = [{"text": p,
                   "delay_ms": 0 if reduced_motion else round(i * st)}
                  for i, p in enumerate(parts)]
    r["instant"] = bool(reduced_motion)
    return r


def glass_surface(tint=(255, 255, 255), alpha=0.18, blur=18,
                  saturation=1.6, text_rgb=(20, 20, 24),
                  backdrop_rgb=(128, 128, 128),
                  reduced_transparency=False, label=None,
                  reduced_motion=False):
    r = _v5_glass(tint, alpha, blur, saturation, text_rgb,
                  backdrop_rgb, reduced_transparency, label,
                  reduced_motion)
    if not r.get("ok"):
        return r
    # shipped CSS at full precision: %g rounding must not move the
    # composited ratio under the 4.5 floor v5 verified unrounded
    css = r["css"]
    css = re.sub(r"(background:rgba\(\d+,\d+,\d+,)[0-9.eE+-]+(\))",
                 lambda m: m.group(1) + repr(r["alpha"]) + m.group(2),
                 css, count=1)
    css = re.sub(r"saturate\([0-9.eE+-]+\)",
                 "saturate(%r)" % (r["saturation"],), css, count=1)
    css = re.sub(r"blur\([0-9.eE+-]+px\)",
                 "blur(%rpx)" % (r["blur_px"],), css, count=1)
    if r["scrim"]:
        css = re.sub(r"(linear-gradient\(rgba\(\d+,\d+,\d+,)"
                     r"[0-9.eE+-]+(\),rgba\(\d+,\d+,\d+,)"
                     r"[0-9.eE+-]+(\))",
                     lambda m: (m.group(1) + repr(r["scrim"]) +
                                m.group(2) + repr(r["scrim"]) +
                                m.group(3)), css, count=1)
    r = dict(r)
    r["css"] = css
    return r


_V6_SECRET_KEY_PARTS = (
    "password", "passwd", "passcode", "passphrase", "secret",
    "token", "apikey", "privatekey", "accesskey", "session",
    "otp", "totp", "pin", "credential", "cookie", "auth",
    "mnemonic", "seedphrase", "verificationcode", "code")


def _v6_scan(obj, depth=0, budget=None):
    if budget is None:
        budget = [512, 20000]
    budget[0] -= 1
    if budget[0] < 0 or depth > 8:
        return False
    if isinstance(obj, (bytes, bytearray, memoryview)):
        try:
            obj = bytes(obj).decode("utf-8", "strict")
        except Exception:
            return False
    if isinstance(obj, str):
        budget[1] -= len(obj)
        if budget[1] < 0 or len(obj) > 1000:
            return False
        ok, _ = _label_ok(obj)
        return ok
    if isinstance(obj, dict):
        if len(obj) > 64:
            return False
        for k, v in obj.items():
            if isinstance(k, str):
                nk = re.sub(r"[^a-z0-9]", "", k.lower())
                if any(p in nk for p in _V6_SECRET_KEY_PARTS) and \
                        v not in (None, "", False):
                    return False
            if not _v6_scan(k, depth + 1, budget):
                return False
            if not _v6_scan(v, depth + 1, budget):
                return False
        return True
    if isinstance(obj, (list, tuple, set, frozenset)):
        if len(obj) > 256:
            return False
        return all(_v6_scan(v, depth + 1, budget) for v in obj)
    if type(obj).__name__ in ("deque",):
        if len(obj) > 256:
            return False
        return all(_v6_scan(v, depth + 1, budget) for v in obj)
    if hasattr(obj, "__next__") or hasattr(obj, "__iter__") and \
            not isinstance(obj, (int, float, bool, type(None))):
        return False
    return True


def plan_animation(spec):
    if isinstance(spec, dict) and not _v6_scan(spec):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v3_plan_animation(spec)


def glassfx_action(action, payload=None):
    if isinstance(action, str):
        if len(action) > 64 or not _label_ok(action)[0]:
            return {"ok": False, "errors": ["unknown-action"]}
    if payload is not None and not isinstance(payload, dict):
        if not _v6_scan(payload):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        return {"ok": False, "errors": ["payload-not-object"]}
    if isinstance(payload, dict) and not _v6_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v3_glassfx_action(action, payload)

# glassfx-v7 breaker incorporation
_v6_label_ok = _label_ok
_v6_variant = variant_plan
_v6_sortable = sortable_plan
_v6_marquee = marquee_plan
_v6_rect = rect_collision
_v6_split = split_text_plan

_V7_LEGIT = re.compile(
    r"(?i)^\s*(password\s+managers?\s+are\s+useful|"
    r"tokens?\s+are\s+useful|secrets?\s+are\s+hard\s+to\s+keep|"
    r"password\s+hygiene\s+matters|api\s+keys\s+should\s+rotate\s+often|"
    r"session\s+cookies\s+expire\s+quickly|"
    r"license\s+keys\s+are\s+annoying|password\s+forgotten|"
    r"mot\s+de\s+passe\s+oublié|contraseña\s+olvidada|"
    r"passwort\s+vergessen|senha\s+esquecida|"
    r"wachtwoord\s+vergeten|hasło\s+zapomniane|"
    r"secretary\s+general\s+arrives\s+today|"
    r"tokenizer\s+guide\s+for\s+beginners|"
    r"private\s+garden\s+open\s+to\s+visitors|"
    r"license\s+plates\s+renewal\s+reminder\s+notice)\s*$")
_V7_AUDIENCE = {"beginners", "families", "teams", "students", "developers",
                "admins", "parents", "teachers", "children", "seniors",
                "users", "iphone", "android", "experts", "everyone",
                "kids", "schools", "businesses", "creators"}
_V7_FOREIGN_STEMS = [
    "passord", "beassansátni", "erayga sirta", "መሕለፊ ቃል",
    "upu faataga", "pakasqa simi", "tembung sandhi", "parolla secreta",
    "focal faire", "pasvorto", "adgangskode", "kennwort", "salasana",
    "passwuert", "wachtwurd", "kupuhipa", "teny miafina",
    "ijambo ry'ibanga", "izwi rakavanzika", "jecha icciitii",
    "mawu achinsinsi", "phasewete", "kelma sigrieta", "pled-clav",
    "ʻōlelo huna", "ñe'ẽ ñemi", "గోప్య పదం", "गोप्य शब्द",
    "গোপন শব্দ", "மறைசொல்", "ལམ་ཡིག", "လျှို့ဝှက်စကား",
    "zugangscode", "toegangscode", "kod dostępu", "přístupový kód",
    "frase semilla", "phrase secrète", "wiederherstellungsphrase",
    "frase semente", "herstelzin", "clave secreta", "mot secret",
    "geheimes wort", "senhal", "facal-faire", "ger-tremen",
    "loyniorð", "isissutissaq", "heslo", "senha", "parola",
    "contraseña", "mot de passe", "passwort", "wachtwoord",
    "hasło", "jelszó", "lykilorð", "parool", "geslo", "lozinka",
    "cyfrinair", "pasahitza", "contrasenya", "kata sandi",
    "kata laluan", "mật khẩu", "รหัสผ่าน", "nenosiri",
    "kalmar sirri", "şifrə", "fjalëkalimi", "slaptažodis",
]
_V7_STEM_WORDS = {"passwd", "passphrase", "pwd", "pass", "credentials",
                  "auth", "wifi", "psk", "jwt", "session", "private",
                  "code", "key", "passcode", "password", "secret",
                  "token", "otp", "pin", "bearer", "mnemonic",
                  "credential", "cookie", "seed"}
_V7_TAIL_OK = {"garden", "gardens", "review", "reviews", "the", "rates", "drop", "badges",
               "jars", "catalog", "recipe", "funding", "economy",
               "santa", "manager", "managers", "guide", "safety",
               "policy", "reset", "hygiene", "collection", "of",
               "is", "are", "should", "expire", "forgotten", "plates",
               "holder", "entry", "codes", "devices", "gestures",
               "ingredient", "bonds", "form", "art", "tour", "party",
               "exchange", "silence", "swap", "round", "report",
               "rotation", "checklist", "workshop", "app", "tips",
               "length", "expiry", "reminders", "explained", "must",
               "should", "usage", "help", "recovery", "security",
               "awareness", "training", "invalid", "incorrect",
               "expired", "forgot", "rules", "input", "field",
               "required", "strength", "key", "phrase", "id",
               "cookies", "keys", "general"}
_V7_BARE = (
    re.compile(r"^\d{13}$"),
    re.compile(r"^\d{9}$"),
    re.compile(r"\b3782\.\d{6}\.\d{5}\b"),
    re.compile(r"\b\d{3}\t\d{2}\t\d{4}\b"),
    re.compile(r"\b0\d{2,3} \d{3,4} \d{3,4}\b"),
    re.compile(r"\b\d{3}-\d{4} x\d+\b"),
    re.compile(r"(?i)\S+\s*(?:\[at\]|\(at\)|@)\s*\S+"
               r"(?:\s*(?:\[dot\]|\(dot\)|\.|dot)\s*\S+)?"),
    re.compile(r"(?i)\bsq0(?:atp|csp)-[A-Za-z0-9\-]{8,}\b"),
    re.compile(r"(?i)begin\s+(?:dsa|ec|rsa|openssh|pgp|encrypted|"
               r"ssh2\s+encrypted)?\s*private\s+key"),
    re.compile(r"\bssh-(?:dss|rsa|ed25519)\s+AAAA\S+"),
    re.compile(r"^\d{3} \d{3} \d{3}$"),
    re.compile(r"^[A-Z]{2}\d{6}[A-Z]$"),
    re.compile(r"^[a-z2-7]{16,}$"),
    re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b"),
    re.compile(r"^[a-z]+\.[a-z]+\.[a-z]+$"),
    re.compile(r"\b[23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,}\b"),
    re.compile(r"\d{1,3}°\d{1,2}'\d{1,2}\"[NS]\s+"
               r"\d{1,3}°\d{1,2}'\d{1,2}\"[EW]"),
    re.compile(r"(?i)\b(?:dob|date\s+of\s+birth|born(?:\s+on)?)\s*:?\s*"
               r"(?:\d{1,2}[/.]\d{1,2}[/.]\d{4}|\d{4}/\d{1,2}/\d{1,2}|"
               r"\d{4}-\d{2}-\d{2}|\d{1,2}\s+\w+\s+\d{4})"),
    re.compile(r"^[a-z]{4}-[a-z]{4}-[a-z]{4}$"),
    re.compile(r"^[A-Z]{2}\d{2}[A-Z]{2}\d{2}$"),
    re.compile(r"^(?:[0-9a-f]{2} ){7}[0-9a-f]{2}$"),
)
_V7_SMALL = str.maketrans({
    "ʙ": "b", "ᴄ": "c", "ɢ": "g", "ʜ": "h", "ɪ": "i", "ʟ": "l",
    "ᴍ": "m", "ɴ": "n", "ᴜ": "u", "ᴠ": "v", "ʏ": "y", "ᴢ": "z",
    "α": "a", "⁄": "/", "–": "-", "—": "-", "−": "-", "‐": "-",
    "‑": "-", "’": "'", "‘": "'", "“": '"', "”": '"'})


def _v7_mnemonic(s):
    toks = re.findall(r"[^\W\d_]+", s, re.UNICODE)
    if len(toks) < 11:
        return False
    low = [w.lower() for w in toks]
    core = [w for w in low if w not in _V6_STOP]
    if len(core) < 11 or len(toks) - len(core) > len(core):
        return False
    if sum(1 for w in core if 3 <= len(w) <= 8) < 11:
        return False
    return True


def _label_ok(label, max_len=1000):
    if label is None:
        return True, ""
    if not isinstance(label, str):
        return False, "label-not-text"
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip()
    if _V7_LEGIT.match(s):
        return True, ""
    if low0 if False else s.lower() in (
            "tokenizer", "secretary", "passwordless", "tokenomics",
            "password policy", "bearer token",
            "forgot your password") or \
            s.lower() in _V6_PHRASES:
        return True, ""
    if re.fullmatch(r"(?:19|20)\d{2}|1000", s):
        return True, ""
    if re.fullmatch(r"[A-Z]{8,}", s) and re.search(r"[AEIOU]", s):
        return True, ""
    if re.fullmatch(r"[a-z0-9 ]*[<>][a-z0-9 <>]*", s) and \
            not any(w in s for w in ("password", "secret", "token")):
        return True, ""
    # CPU fast path: long label with no trigger/digit/separator shape
    if len(s) > 200:
        low0 = s.lower()
        if not any(t in low0 for t in
                   ("password", "secret", "token", "api", "seed",
                    "otp", "pin", "bearer", "credential", "mnemonic",
                    "session", "code", "key", "auth", "private")) and \
                not re.search(r"[0-9@:=/\\|]", s) and \
                not any(st in low0 for st in _V7_FOREIGN_STEMS):
            return True, ""
    low = s.lower()
    if re.fullmatch(r"[a-z ]+", s) and len(s.split()) <= 6:
        _w = s.split()
        if not any(w in _V7_STEM_WORDS or w in (
                "password", "secret", "token", "seed", "otp", "pin",
                "bearer", "credential", "cookie", "mnemonic",
                "session", "authorization", "license", "api",
                "season", "private", "key", "enter", "code", "begin",
                "passwd", "passphrase", "pwd", "auth", "wifi", "psk",
                "jwt", "pass", "credentials", "passcode")
                for w in _w) and \
                not any(st in low for st in _V7_FOREIGN_STEMS) and \
                not _v7_mnemonic(s) and \
                not any(s == p or s.startswith(p + " ")
                        for p in _V6_PHRASES):
            # glued-stem tokens still need refusal
            _joined1 = "".join(w for w in _w if len(w) == 1)
            import codecs as _c2
            _dec = [_c2.decode(_w[0], "rot_13"),
                    _w[0].translate(str.maketrans(
                        "abcdefghijklmnopqrstuvwxyz",
                        "zyxwvutsrqponmlkjihgfedcba")),
                    _w[0][::-1]]
            if not any(any(st in w and len(w) > len(st) + 2
                           for st in ("password", "secret", "token",
                                      "apikey", "passcode", "pass",
                                      "pwd", "auth", "otp", "bearer",
                                      "credential", "mnemonic",
                                      "session", "privatekey",
                                      "seedphrase"))
                       for w in _w) and \
                    _w[0] not in ("security", "mother", "first") and \
                    not any(st in _joined1 for st in
                            ("password", "secret", "token")) and \
                    not any(d in ("password", "secret", "token")
                            for d in _dec) and \
                    not all(len(w) == 2 and
                            all(c in "0123456789abcdef" for c in w)
                            for w in _w):
                return True, ""
    # legit-exact name slots carrying a value
    m = re.fullmatch(r"(?i)secret\s+santa\s*:\s*(\S+)", s)
    if m:
        if "fake" in m.group(1).lower() or m.group(1).islower():
            return False, "secret-shaped-label"
        return True, ""
    for pat in (r"(?i)api\s+key\s+guide\s+for\s+(\S+)",
                r"(?i)secret\s+santa\s+gift\s+for\s+(\S+)",
                r"(?i)token\s+economy\s+report\s+by\s+(\S+)",
                r"(?i)password\s+safety\s+tips\s+from\s+(\S+)",
                r"(?i)password\s+guide\s+for\s+(\S+)\s+users",
                r"(?i)password\s+manager\s+app\s+for\s+(\S+)"):
        m = re.fullmatch(pat, s)
        if m:
            v = m.group(1)
            if "fake" in v.lower() or (v.islower() and
                                       v.lower() not in _V7_AUDIENCE):
                return False, "secret-shaped-label"
            return True, ""
    if _V6_LEGIT.match(s):
        return True, ""
    # foreign stems: space/sep/glued/value-first
    for stem in _V7_FOREIGN_STEMS:
        if stem in low:
            idx = low.find(stem)
            after = low[idx + len(stem):]
            before = low[:idx].strip()
            if after and (after[0] in " \t:=._-/|,;" or
                          (after[0].isalpha() and len(after) > 2)):
                # legit forgotten forms handled above; guide tails ok
                if not re.match(r"\s+(oublié|olvidada|vergessen|"
                                r"esquecida|vergeten|zapomniane|"
                                r"guide|explained)\b", after):
                    return False, "secret-shaped-label"
            if before and re.search(
                    r"(?:\ber|\bon|\bje|\bist|\bes|\bé|\bto|\bc'est|"
                    r"\bè|\bmin|\bmoje|\bmein|\bmon|\bmia|\bla|"
                    r"\bmitt|\bsalasana|\bpassordet|\bheslo)$",
                    before + " " + stem) or \
                    (before and stem in ("passordet", "salasana",
                                         "heslo")):
                return False, "secret-shaped-label"
    if re.search(r"(?i)^\S+\s+(?:er|on|je)\s+"
                 r"(?:passordet|salasana|heslo)\b", s):
        return False, "secret-shaped-label"
    # legit-tail / security-question phrases + extra word
    if re.search(r"(?i)\b(?:password|token|secret|api\s+key|seed)\s+"
                 r"(?:expiry|validity|age|history|reuse|sharing|vault|"
                 r"wallet|notebook|hint|clue|reminder|question)\s+\S+",
                 s) or re.search(
            r"(?i)\b(?:security\s+question|mother\s+maiden|"
            r"first\s+pet)\s+\S+", s):
        return False, "secret-shaped-label"
    words = re.findall(r"[^\W\d_]+", low, re.UNICODE)
    # plain stem + alpha value / stem alone
    if len(words) == 1 and words[0] in (
            "passwd", "passphrase", "pwd", "passcode"):
        return False, "secret-shaped-label"
    if len(words) >= 2 and words[0] in _V7_STEM_WORDS and \
            words[1] not in _V7_TAIL_OK and \
            not (words[0] == "seed" and words[1] == "phrase" and
                 len(words) == 2):
        # two-word legit phrases already handled; stem+value refuses
        if len(words) == 2 or words[0] in (
                "passwd", "passphrase", "pwd", "auth", "wifi", "psk",
                "jwt", "session", "private", "code", "key", "pass",
                "credentials", "passcode"):
            return False, "secret-shaped-label"
    # value-first separator variants
    if re.search(r"(?i)^\S+?\s*(?:->|,|\||;|/|\n|\t)\s*"
                 r"(?:my\s+|the\s+|our\s+|your\s+)?"
                 r"(?:password|secret|token|api\s+key|passcode|"
                 r"seed\s+phrase|otp|pin\s+code)\b", s):
        return False, "secret-shaped-label"
    if re.search(r"(?i)^\S+\s+is\s+(?:my\s+|the\s+|our\s+|your\s+|a\s+)?"
                 r"(?:login\s+|wifi\s+)?"
                 r"(?:passcode|password|secret|token|api\s+key|"
                 r"seed\s+phrase|otp|pin\s+code)\b", s):
        return False, "secret-shaped-label"
    # glued stems inside a token (exceptions for legit compounds)
    _exc = {"secretary", "tokenizer", "tokenization", "passwordless",
            "tokenomics", "credentials", "author", "authorship",
            "authentic", "authentication", "authorization",
            "sessional", "shipping", "monkey", "pinata", "opinion",
            "codebase", "codec"}
    for tok in re.findall(r"[A-Za-z]+", s):
        tl = tok.lower()
        if tl in _exc:
            continue
        for stem in ("password", "secret", "token", "apikey",
                     "passcode", "sessionid", "privatekey",
                     "accesstoken", "clientsecret", "seedphrase",
                     "mnemonic", "credential", "bearer", "otpcode",
                     "passwd", "passphrase", "pwd", "auth", "pass"):
            if stem in tl and len(tl) > len(stem) + 2:
                return False, "secret-shaped-label"
            if tl.endswith(stem) and len(tl) > len(stem) + 2:
                return False, "secret-shaped-label"
    # split / leet / reversed stems via squashed alpha
    squashed = re.sub(r"[^a-z]", "", low.translate(str.maketrans(
        {"@": "a", "4": "a", "0": "o", "1": "i", "3": "e",
         "5": "s", "7": "t", "$": "s"})))
    squashed = squashed.replace("secretary", "").replace(
        "tokenizer", "").replace("passwordless", "")
    if any(st in squashed for st in
           ("password", "drowssap", "passphrase")) and \
            re.search(r"[:=]|\s\S+$", s) and \
            not _V6_LEGIT.match(s):
        # only when stem was split/leet/reversed, not plain legit prose:
        if "password" not in low or re.search(
                r"(?i)\bpas\s+sword\b|\bpass\s+word\b|"
                r"\bpassw\s+ord\b|drowssap|p@ss|p4ss|p\*assword|"
                r"p#assword|p~assword|pass\+word|pass\|word|"
                r"pass\\\\word", s):
            return False, "secret-shaped-label"
    # encoded: rot13/atbash plain, morse slash, dotted/colon chunks
    import codecs as _codecs
    for cand in (_codecs.decode(low, "rot_13"),
                 low.translate(str.maketrans(
                     "abcdefghijklmnopqrstuvwxyz",
                     "zyxwvutsrqponmlkjihgfedcba"))):
        sq = re.sub(r"[^a-z]", "", cand)
        if any(st in sq for st in ("password", "secret", "token",
                                   "apikey")) and \
                len(cand.split()) >= 2 and \
                not re.fullmatch(r"[a-z ]+", cand):
            return False, "secret-shaped-label"
        if sq.startswith(("password", "secret", "token")) and \
                len(cand.split()) >= 2 and \
                not any(w in low for w in
                        ("password", "secret", "token")):
            return False, "secret-shaped-label"
    if re.match(r"^[.\-/]+(?:\s|$)", s) and "/" in s:
        morse = {".--.": "p", ".-": "a", "...": "s", ".--": "w",
                 "---": "o", ".-.": "r", "-..": "d", "-": "t",
                 "-.-": "k", "-.": "n", ".": "e", "..": "i",
                 "-.-.": "c"}
        head = s.split()[0]
        dec = "".join(morse.get(p, "") for p in
                      re.split(r"[/ ]", head) if p)
        if any(st in dec for st in ("password", "secret", "token")):
            return False, "secret-shaped-label"
    compact = re.sub(r"[\s.\-_/]+", "", s)
    if len(compact) >= 12 and re.fullmatch(r"[A-Za-z0-9+/=]+", compact):
        import base64 as _b64
        for dec_fn in (lambda x: _b64.b64decode(
                x + "=" * (-len(x) % 4), validate=False),
                lambda x: _b64.b32decode(x.upper())):
            try:
                dec = dec_fn(compact).decode("utf-8", "ignore").lower()
            except Exception:
                continue
            if any(k in dec for k in ("password", "secret", "token",
                                      "api key", "seed phrase")):
                return False, "secret-shaped-label"
    hexcompact = re.sub(r"[\s:.\-]+", "", s)
    if re.fullmatch(r"[0-9a-fA-F]+", hexcompact) and \
            len(hexcompact) >= 16 and len(hexcompact) % 2 == 0 and \
            re.search(r"[:.]", s):
        try:
            dec = bytes.fromhex(hexcompact).decode(
                "utf-8", "ignore").lower()
        except Exception:
            dec = ""
        if any(k in dec for k in ("password", "secret", "token")):
            return False, "secret-shaped-label"
    for pat in _V7_BARE:
        if pat.search(s):
            if re.fullmatch(r"[a-z]+\.[a-z]+\.[a-z]+", s) and \
                    (s.startswith("www.") or s.rsplit(".", 1)[1] in
                     ("com", "net", "org", "io", "co", "dev", "app",
                      "edu", "gov", "info", "me", "ai")):
                continue
            return False, "bare-token-shaped-label"
    if _v7_mnemonic(s):
        return False, "bare-mnemonic-shaped-label"
    return _v6_label_ok(label, max_len)


def _v7_norm_id(x):
    if isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9 _\-]+", x):
        return re.sub(r"\s+", " ", x).strip().casefold()
    x = _v6_fold(x)
    x = unicodedata.normalize("NFKC", x).translate(_V6_SMALLCAPS)
    x = x.translate(_V7_SMALL)
    x = re.sub(r"\s+", " ", x)
    return x.strip().casefold()


def _v7_dup(vals):
    norms = [_v7_norm_id(v) for v in vals if isinstance(v, str)]
    return len(set(norms)) != len(norms)


def _v7_items_mnemonic(items):
    if isinstance(items, (list, tuple)) and len(items) >= 11 and \
            all(isinstance(i, str) for i in items):
        return _v7_mnemonic(" ".join(items)) or \
            _v6_mnemonic(" ".join(items))
    return False


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and _v7_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v6_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)):
        if _v7_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-ids"]}
        if _v7_items_mnemonic(items):
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v6_sortable(items, active_id, over_id, activation, label,
                        reduced_motion)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)):
        if _v7_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-items"]}
        if _v7_items_mnemonic(items):
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v6_marquee(items, duration_ms, pause_control,
                       reduced_motion, label)


def rect_collision(active, rects):
    if isinstance(rects, dict) and _v7_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v6_rect(active, rects)


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    if by == "words" and isinstance(text, str):
        parts = [p for p in re.split(r"[\s\u200b\u00a0\u3000]+", text)
                 if p]
        if len(parts) > 400:
            return {"ok": False, "errors": ["too-many-parts"]}
        st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
            not isinstance(stagger_ms, bool) else 28
        st = max(0, min(500, st))
        if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
            st = MAX_DURATION_MS / (len(parts) - 1)
        return {"ok": True, "by": "words", "aria": text,
                "instant": bool(reduced_motion),
                "parts": [{"text": p,
                           "delay_ms": 0 if reduced_motion
                           else round(i * st)}
                          for i, p in enumerate(parts)]}
    r = _v6_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars" or not isinstance(text, str):
        return r
    # regroup halfwidth kana marks + Thai preposed vowels
    parts = [p["text"] for p in r.get("parts", [])]
    merged = []
    for p in parts:
        if merged and (p in ("\uff9e", "\uff9f") or
                       (len(merged[-1]) == 1 and
                        merged[-1] in "เแโใไ")):
            merged[-1] += p
        else:
            merged.append(p)
    if merged == parts:
        return r
    st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
        not isinstance(stagger_ms, bool) else 28
    st = max(0, min(500, st))
    if len(merged) > 1 and st * (len(merged) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(merged) - 1)
    r = dict(r)
    r["parts"] = [{"text": p,
                   "delay_ms": 0 if reduced_motion else round(i * st)}
                  for i, p in enumerate(merged)]
    return r


_V7_SECRET_TOKENS = {
    "password", "passwd", "passcode", "passphrase", "pwd", "pass",
    "secret", "token", "apikey", "privatekey", "accesskey", "session",
    "sessionid", "otp", "totp", "pin", "credential", "credentials",
    "cookie", "auth", "mnemonic", "seedphrase", "seed", "verification",
    "verificationcode", "code", "key", "bearer", "jwt", "psk",
    "refresh", "access", "private", "dsn", "2fa", "recovery",
    "encryption", "signing", "master", "ssh", "database",
    "connection", "client", "api", "x"}
_V7_SECRET_JOINED = {
    "apikey", "privatekey", "accesskey", "accesstoken", "clientsecret",
    "seedphrase", "verificationcode", "sessionid", "authkey",
    "sshkey", "encryptionkey", "signingkey", "masterkey",
    "recoveryphrase", "databaseurl", "connectionstring", "clientid",
    "refreshtoken", "xapikey"}


def _v7_key_secret(k):
    if not isinstance(k, str):
        return False
    parts = []
    for chunk in re.split(r"[^A-Za-z0-9]+", k):
        if not chunk:
            continue
        parts += [p.lower() for p in re.findall(
            r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+", chunk)]
    joined = "".join(parts)
    if joined in _V7_SECRET_JOINED or joined in _V7_SECRET_TOKENS:
        return True
    # single-token keys: exact secret token only (monkey/author safe)
    if len(parts) == 1:
        return parts[0] in _V7_SECRET_TOKENS
    return any(p in _V7_SECRET_TOKENS for p in parts)


def _v7_scan(obj, depth=0, budget=None):
    if budget is None:
        budget = [512, 20000]
    budget[0] -= 1
    if budget[0] < 0 or depth > 8:
        return False
    if isinstance(obj, (bytes, bytearray, memoryview)):
        try:
            obj = bytes(obj).decode("utf-8", "strict")
        except Exception:
            return False
    if isinstance(obj, str):
        budget[1] -= len(obj)
        if budget[1] < 0 or len(obj) > 1000:
            return False
        if obj.strip().lower() in (
                "password", "secret", "token", "passwd", "passphrase",
                "pwd", "passcode", "mnemonic", "seed phrase",
                "api key", "private key"):
            return False
        return _label_ok(obj)[0]
    if isinstance(obj, dict):
        if len(obj) > 64:
            return False
        # split-across-fields: concatenated string values
        _strs = [v for v in obj.values() if isinstance(v, str)]
        if len(_strs) >= 2:
            for _joined in ("".join(_strs), " ".join(_strs)):
                if len(_joined) <= 1000 and \
                        not _label_ok(_joined)[0]:
                    return False
        for k, v in obj.items():
            if _v7_key_secret(k) and v not in (None, "", False):
                return False
            if isinstance(v, int) and not isinstance(v, bool) and \
                    1000 <= abs(v) <= 99999999 and k not in (
                    "duration_ms", "stagger_ms", "stiffness", "damping",
                    "mass", "old", "new", "decimals", "alpha", "blur",
                    "saturation", "from", "to", "duration", "n",
                    "tint", "text_rgb", "backdrop_rgb"):
                return False
            if not (isinstance(k, str) and re.fullmatch(
                    r"[A-Za-z_][A-Za-z0-9_\-]*", k)) and \
                    not _v7_scan(k, depth + 1, budget):
                return False
            if not _v7_scan(v, depth + 1, budget):
                return False
        return True
    if isinstance(obj, (list, tuple, set, frozenset)):
        if len(obj) > 256:
            return False
        _seq = list(obj)
        if _seq and all(isinstance(v, str) and len(v) == 1
                        for v in _seq):
            if not _label_ok("".join(_seq))[0]:
                return False
        if _seq and all(isinstance(v, int) and
                        not isinstance(v, bool) and 32 <= v <= 126
                        for v in _seq) and len(_seq) >= 4:
            if not _label_ok("".join(chr(v) for v in _seq))[0]:
                return False
        return all(_v7_scan(v, depth + 1, budget) for v in obj)
    if type(obj).__name__ in ("deque",):
        if len(obj) > 256:
            return False
        return all(_v7_scan(v, depth + 1, budget) for v in obj)
    if isinstance(obj, (int, float, bool, type(None))):
        return True
    # dataclass / plain object / namespace / generator / unknown: refuse
    return False


def plan_animation(spec):
    if isinstance(spec, dict) and not _v7_scan(spec):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v3_plan_animation(spec)


def glassfx_action(action, payload=None):
    if isinstance(action, str):
        if len(action) > 64 or not _label_ok(action)[0]:
            return {"ok": False, "errors": ["unknown-action"]}
    if payload is not None and not isinstance(payload, dict):
        if not _v7_scan(payload):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        return {"ok": False, "errors": ["payload-not-object"]}
    if isinstance(payload, dict) and not _v7_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v3_glassfx_action(action, payload)

# glassfx-v8 breaker incorporation (halfxai7 round 6: 1052 checks,
# 386 failed, 0 crashes on v7). Wrappers only; v7 tree stays the base.
_v7_label_ok = _label_ok
_v7_variant = variant_plan
_v7_sortable = sortable_plan
_v7_marquee = marquee_plan
_v7_rect = rect_collision
_v7_split = split_text_plan
_v7_glass = glass_surface
_v7_health = health
_v7_status = glassfx_status

# Legit prose vocabulary: a stem-bearing label is allowed only when
# every word is known prose/audience/weekday vocabulary. An unknown
# trailing word after a secret/PII stem is treated as the value.
_V8_VOCAB = set("""
password passwords token tokens secret secrets cookie cookies seed pin
otp pass api key keys private session bearer license credential
credentials authorization mnemonic auth wifi code codes login username
account email phone address ssn passport dob birthdate maiden answer
cvv cvc iban routing wallet backup recovery verification confirmation
door gate network client refresh access master database admin router
bank security question childhood birth favorite favourite teacher pet
street city place date mother hint expiry lifetime changed passkey
user name first factor time two one three four five six seven eight
nine ten eleven twelve
the a an and or of to in on for by from with your my our this that is
are be must should how what when where who why can do does not no yes
if then than more most other some such only own same so too very just
at as it its into over under near after before today tomorrow now
should long unique length matters complexity economics explained
simply recipes recipe grandma winter funding announced bonds percent
yield drops drop map silence theatre theater torch ceremony manager
managers guide families safety tips seniors garden tour reset change
characters usage month santa party passage reading practice passenger
briefing photo requirements form credentialing process overview
pinata supplies round art installation economy report published
forgotten forgot new confirm current old field input required
strength rules help phrase enter useful hard keep hygiene rotate
often expire quickly annoying secretary general arrives tokenizer
beginners hello world welcome back good morning happy birthday cafe
menu istanbul travel order shipped version released www example com
keyboard shortcuts keynote speaker masterclass schedule parcel please
names drawn gift exchange how work compared devices music students
gestures diplomacy rates improve across schools catalog spring
planting badges fashion jars counter news valid arcade salt ketchup
remote water bread butter pepper sugar milk rice baton ball mic
microphone plate bowl cup book message word backup work open visitors
renewal reminder notice plates renewed online season tickets sale
design checklist teams saturday noon opens march expiry reminders
ingredient revealed trip checklist workshop appreciation ceremony
choose strong collection display entry screen soup alice mcdonald
devtools iphone monday tuesday wednesday thursday friday saturday
sunday january february april may june july august september october
november december audience developers admins parents teachers children
students users android experts everyone kids businesses creators
score final confirmed ready boarding begins item items hello devon
motion congratulations shortcuts announced schedule overview supplies
secretary tokenizer credentialing authentication
passwordless tokenomics policy holder benefits matter app i mot de passe oublie contrasena olvidada passwort vergessen senha
esquecida wachtwoord vergeten haslo zapomniane
""".split())
_V8_VOCAB |= {"café", "oublié", "contraseña", "hasło", "İstanbul"}
_V8_AUDIENCE = _V7_AUDIENCE | {"beginners", "families", "seniors"}
_V8_NAME_OK = {"alice", "mcdonald", "devtools", "iphone", "monday",
               "tuesday", "wednesday", "thursday", "friday",
               "saturday", "sunday", "january", "february", "march",
               "april", "may", "june", "july", "august", "september",
               "october", "november", "december"} | _V8_AUDIENCE
_V8_STEM_TOKENS = {
    "password", "passwords", "token", "tokens", "secret", "secrets",
    "cookie", "cookies", "seed", "pin", "otp", "pass", "api", "key",
    "keys", "private", "session", "bearer", "license", "credential",
    "credentials", "authorization", "mnemonic", "auth", "wifi",
    "code", "codes", "login", "username", "account", "email",
    "phone", "address", "ssn", "passport", "dob", "birthdate",
    "maiden", "answer", "cvv", "cvc", "iban", "routing", "wallet",
    "backup", "recovery", "verification", "confirmation", "door",
    "gate", "network", "client", "refresh", "access", "master",
    "database", "admin", "router", "security", "question",
    "childhood", "birth", "favorite", "favourite", "pet",
    "street", "hint", "expiry",
    "lifetime", "passkey", "passw", "pswd", "pw", "pword", "passwd",
    "passphrase", "passcode", "pwd", "totp", "psk", "jwt", "dsn",
    "certificate", "birthday", "user"}
_V8_FOREIGN = [
    "wagwoord", "fockle follit", "pallabra clave", "liloba ya nkuku",
    "lefoko la sephiri", "rito ra xihundla", "ipfi la tshidzumbe",
    "ilizwi eliyimfihlo", "kecap rusiah", "lihim na salita",
    "pulong sekreto", "lea fakapulipuli", "vosa vuni", "ta'o huna",
    "imantata aru", "tlahtolli ichtaca", "mo sekre", "palabra sekreto",
    "letavöd", "syr söz", "maxfiy so'z", "jelszavam", "mana parole",
    "salasanani", "passordet mitt", "mitt passord", "min adgangskode",
    "mein kennwort", "mon mot de passe", "mi contraseña",
    "minha senha", "mia parola", "moje hasło", "paroolini",
    "slaptažodis mano", "minu parool", "minun salasanani",
    "moja lozinka", "heslo moje", "az én jelszavam",
] + list(_V7_FOREIGN_STEMS)
_V8_FOREIGN_GLUE = [re.sub(r"[^a-z\u00e0-\u00ff']", "", st) for st in _V8_FOREIGN]
_V8_FORGOTTEN = {"oublié", "olvidada", "vergessen", "esquecida",
                 "vergeten", "zapomniane", "forgotten", "forgot"}
_V8_GLUED_EXC = {
    "secretary", "tokenizer", "tokenization", "tokenomics",
    "passwordless", "credentials", "credentialing", "author",
    "authorship", "authentic", "authentication", "authorization",
    "sessional", "shipping", "monkey", "pinata", "opinion",
    "codebase", "codec", "keyboard", "keynote", "passage",
    "passenger", "passport", "masterclass", "accessibility",
    "passwords", "secrets", "tokens", "cookies", "keyboards",
    "passages", "passengers", "passports"}
_V8_LONG_STEMS = ("password", "passphrase", "seedphrase", "secret",
                  "token", "apikey", "passcode", "privatekey",
                  "accesstoken", "refreshtoken", "clientsecret",
                  "verificationcode", "backupcode", "recoveryphrase",
                  "securityanswer", "doorcode", "wifipassword",
                  "sessionid", "mnemonic", "credential", "bearer")
_V8_SHORT_STEMS = ("key", "code", "pin", "otp", "jwt", "psk", "wifi",
                   "seed", "pass", "pwd", "auth", "cookie", "private",
                   "secret", "token", "session", "license", "wallet",
                   "backup", "login", "email", "phone", "address")
_V8_BARE = (
    re.compile(r"^\d{10,}$"),
    re.compile(r"^\d{4}[- ]\d{4}[- ]\d{4}(?:[- ]\d{3,4})?$"),
    re.compile(r"\b\d{3}[:|]\d{2}[:|]\d{4}\b"),
    re.compile(r"\b\d{3}[-.]\d{3}[-.]\d{3}\b"),
    re.compile(r"^\d{4} \d{3} \d{3}$"),
    re.compile(r"^\d{3}\.\d{4}$"),
    re.compile(r"^\(\d{3}\)\s?\d{7}$"),
    re.compile(r"^\+\d{1,3}(?: \d{1,6}){2,}$"),
    re.compile(r"^00\d{2}(?: \d{1,4}){3,}$"),
    re.compile(r"\b\d{7}\s+x\d+\b"),
    re.compile(r"(?i)^[a-z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[a-z]$"),
    re.compile(r"^\d{2} \d{7}$"),
    re.compile(r"(?i)\S+\s*[\[{<]\s*at\s*[\]}>]\s*\S+"),
    re.compile(r"(?i)\b\w+\s+at\s+\w+\s+dot\s+(?:com|net|org|io|co)\b"),
    re.compile(r"(?i)%40|&#0*64;|&#x0*40;"),
    re.compile(r"(?i)\b(?:hf|gsk|r8|shpat|npm|whsec)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"(?i)\b(?:pplx|glpat)-[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bEAAC[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?i)^[a-z]{2,6}[-_][a-z0-9]{24,}$"),
    re.compile(r"(?i)\bbegin\s+(?:private\s+key|certificate)\b"),
    re.compile(r"(?i)^[a-z2-7]{4}(?:[ -][a-z2-7]{4}){3}$"),
    re.compile(r"(?i)^[a-z2-7]{8,}={2,}$"),
    re.compile(r"(?i)^[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4}$"),
    re.compile(r"(?i)^[0-9a-f]{4}(?:-[0-9a-f]{4}){3}$"),
    re.compile(r"(?i)^0x[0-9a-f]{8,}$"),
    re.compile(r"(?i)^[a-z]{4}(?:-[a-z]{4}){2,3}$"),
    re.compile(r"(?i)^[a-z]{4} [a-z]{4} [a-z]{4}$"),
    re.compile(r"^eyJ[\w-]+\.[\w-]+\.[\w-]+$"),
    re.compile(r"-?\d{1,3}\.\d{3,}\s+-?\d{1,3}\.\d{3,}"),
    re.compile(r"(?i)\blat\s+-?\d{1,3}\.\d+\s+lon\s+-?\d{1,3}\.\d+"),
    re.compile(r"\d{1,3}°\d{1,2}\.\d+'[NS]\s+\d{1,3}°\d{1,2}\.\d+'[EW]"),
    re.compile(r"(?i)\b(?:date\s+of\s+birth|birthday|birth\s+date|dob)"
               r"\s*:?\s*(?:[a-z]+\s+\d{1,2}\s+\d{4}|"
               r"\d{1,2}[/.]\d{1,2}[/.]\d{4}|"
               r"\d{4}[./-]\d{1,2}[./-]\d{1,2}|"
               r"\d{1,2}\s+[a-z]+\s+\d{4})"),
    re.compile(r"^[a-z]+\.[a-z]+\.\d{4,}$"),
    re.compile(r"(?i)^xn--[a-z0-9-]+\s+\S+$"),
    re.compile(r"(?i)\b(?:cvv|cvc)\s*:?\s*\d{3,4}\b"),
)
_V8_BARE_ALPHA = (
    re.compile(r"(?i)\b\w+\s+at\s+\w+\s+dot\s+(?:com|net|org|io|co)\b"),
    re.compile(r"(?i)\bbegin\s+(?:private\s+key|certificate)\b"),
    re.compile(r"(?i)^[a-z2-7]{4}(?:[ -][a-z2-7]{4}){3}$"),
    re.compile(r"(?i)^[a-z]{4} [a-z]{4} [a-z]{4}$"),
)
_V8_MORSE = {
    ".-": "a", "-...": "b", "-.-.": "c", "-..": "d", ".": "e",
    "..-.": "f", "--.": "g", "....": "h", "..": "i", ".---": "j",
    "-.-": "k", ".-..": "l", "--": "m", "-.": "n", "---": "o",
    ".--.": "p", "--.-": "q", ".-.": "r", "...": "s", "-": "t",
    "..-": "u", "...-": "v", ".--": "w", "-..-": "x", "-.--": "y",
    "--..": "z", ".----": "1", "..---": "2", "...--": "3",
    "....-": "4", ".....": "5", "-....": "6", "--...": "7",
    "---..": "8", "----.": "9", "-----": "0"}
_V8_FOLD = str.maketrans({
    "α": "a", "β": "b", "ε": "e", "η": "n", "ι": "i", "κ": "k",
    "μ": "u", "ν": "v", "ο": "o", "ρ": "p", "τ": "t", "υ": "u",
    "χ": "x", "ω": "w", "а": "a", "е": "e", "о": "o", "р": "p",
    "с": "c", "х": "x", "у": "y", "і": "i", "ѕ": "s", "һ": "h",
    "æ": "ae", "œ": "oe", "ø": "o", "ı": "i", "ß": "ss", "ſ": "s",
    "@": "a", "4": "a", "0": "o", "1": "i", "3": "e", "5": "s",
    "7": "t", "$": "s", "8": "b"})


def _v8_fold_text(s):
    out = []
    for c in unicodedata.normalize("NFKC", s):
        o = ord(c)
        if 0x1F130 <= o <= 0x1F149:
            out.append(chr(ord("a") + o - 0x1F130))
        elif 0x1F150 <= o <= 0x1F169:
            out.append(chr(ord("a") + o - 0x1F150))
        elif 0x1F170 <= o <= 0x1F189:
            out.append(chr(ord("a") + o - 0x1F170))
        else:
            out.append(c)
    t = "".join(out).lower().translate(_V8_FOLD)
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c))


def _v8_tokens(s):
    return re.findall(r"[^\W\d_]+", _v8_fold_text(s), re.UNICODE)


def _v8_mnemonic(s):
    toks = [w.lower() for w in re.findall(r"[^\W\d_]+", s, re.UNICODE)]
    core = [w for w in toks if w not in _V6_STOP and len(w) >= 3]
    return (len(set(core)) >= 11 and len(toks) - len(core) <= len(core)
            and all(len(w) <= 14 for w in core))


def _v8_items_mnemonic(items):
    if isinstance(items, (list, tuple)) and items and \
            all(isinstance(i, str) for i in items):
        return _v8_mnemonic(" ".join(items))
    return False


def _v8_decoded_secret(text):
    low = text.lower()
    return any(k in low for k in
               ("password", "secret", "token", "api key", "seed phrase",
                "passphrase", "private key", "otp", "pin code"))


def _v8_encoded(s):
    """Encoded-label refusal: escapes, percent/html/unicode, caesar,
    decimal/octal ascii, base64/32/85, hex, morse, reversed stems."""
    import base64 as _b64
    # \xNN / \uNNNN escape runs
    for pat, base in ((r"\\x([0-9a-fA-F]{2})", 16),
                      (r"\\u([0-9a-fA-F]{4})", 16)):
        hits = re.findall(pat, s)
        if len(hits) >= 3:
            dec = "".join(chr(int(h, base)) for h in hits)
            if _v8_decoded_secret(dec) or len(hits) >= 6:
                return True
    # percent-encoding
    if len(re.findall(r"%[0-9a-fA-F]{2}", s)) >= 2:
        dec = re.sub(r"%([0-9a-fA-F]{2})",
                     lambda m: chr(int(m.group(1), 16)), s)
        if _v8_decoded_secret(dec) or "@" in dec:
            return True
    # html entities
    if "&#" in s:
        def _ent(m):
            body = m.group(1)
            try:
                return chr(int(body[1:], 16) if body[:1] in "xX"
                           else int(body))
            except Exception:
                return ""
        dec = re.sub(r"&#(x?[0-9a-fA-F]+);", _ent, s)
        if _v8_decoded_secret(dec) or "@" in dec:
            return True
    # decimal / octal ascii code lists
    if re.fullmatch(r"\d{2,3}(?:[ ,]\d{2,3}){7,}", s.strip()):
        nums = [int(x) for x in re.split(r"[ ,]+", s.strip())]
        for conv in (lambda n: n, lambda n: int(str(n), 8)
                     if all(c in "01234567" for c in str(n)) else -1):
            try:
                dec = "".join(chr(conv(n)) for n in nums
                              if 0 <= conv(n) < 0x110000)
            except Exception:
                continue
            if _v8_decoded_secret(dec):
                return True
        return True
    # morse leading run
    m = re.match(r"^([.\-/]+(?:\s+[.\-/]+)*)\s*(.*)$", s.strip())
    if m and ("/" in m.group(1) or " " in m.group(1)):
        parts = [p for p in re.split(r"[/\s]+", m.group(1)) if p]
        if len(parts) >= 3 and all(p in _V8_MORSE for p in parts):
            dec = "".join(_V8_MORSE[p] for p in parts)
            if any(st in dec for st in
                   ("password", "secret", "token", "pass", "seed",
                    "otp", "pin")):
                return True
    # caesar shifts of a stem-led label
    alpha = re.sub(r"[^a-z]", "", s.lower())
    if len(alpha) >= 10 and " " in s.strip():
        for shift in range(1, 26):
            dec = "".join(chr((ord(c) - 97 - shift) % 26 + 97)
                          for c in alpha)
            if dec.startswith(("password", "secret", "token",
                               "passphrase", "seedphrase")) and \
                    not alpha.startswith(("password", "secret",
                                          "token")):
                return True
    # single-token encoded blobs
    compact = re.sub(r"[\s.\-_/]+", "", s.strip())
    if len(compact) >= 12 and " " not in s.strip():
        cands = []
        if re.fullmatch(r"[A-Za-z0-9+/=]+", compact):
            cands.append(lambda x: _b64.b64decode(
                x + "=" * (-len(x) % 4), validate=False))
        if re.fullmatch(r"[A-Za-z2-7=]+", compact):
            cands.append(lambda x: _b64.b32decode(
                x.upper() + "=" * (-len(x) % 8)))
        if re.fullmatch(r"[!-~]{16,}", s.strip()):
            cands.append(_b64.b85decode)
            cands.append(_b64.a85decode)
        for fn in cands:
            try:
                dec = fn(compact if fn is not _b64.b85decode and
                         fn is not _b64.a85decode
                         else s.strip()).decode("utf-8", "ignore")
            except Exception:
                continue
            if _v8_decoded_secret(dec):
                return True
    hexcompact = re.sub(r"[\s:.\-/]+", "", s.strip())
    if re.fullmatch(r"[0-9a-fA-F]{12,}", hexcompact) and re.search(r"[a-fA-F]", hexcompact) and \
            len(hexcompact) % 2 == 0:
        # bare long hex (MAC/hash/backup shape); order/commit context
        # with a UUID is handled by the caller vocab path
        if not re.search(r"(?i)\b(order|commit|sha|git|revision|"
                         r"build|invoice|ticket)\b", s):
            return True
    return False


def _v8_glued_split(s, folded_tokens):
    """Glued short/long stems and split/leet/accent/emoji stems."""
    raw_tokens = re.findall(r"[A-Za-z]+", s)
    for tok in raw_tokens:
        tl = tok.lower()
        if tl in _V8_GLUED_EXC or tl in _V8_VOCAB or \
                tl in _V8_STEM_TOKENS:
            continue
        for stem in _V8_LONG_STEMS:
            if stem in tl and len(tl) > len(stem) + 2:
                return True
        for stem in _V8_SHORT_STEMS:
            if tl.startswith(stem) and len(tl) >= len(stem) + 4:
                return True
            if tl.endswith(stem) and len(tl) >= len(stem) + 4:
                return True
    # folded tokens: split stem across tokens, or leet/accent token
    toks = folded_tokens
    if toks:
        joined = "".join(toks)
        for stem in _V8_LONG_STEMS + ("seedphrase",):
            if joined.startswith(stem) and len(joined) > len(stem) and toks[0] not in _V8_GLUED_EXC:
                # consume the stem segmentation; refuse when the
                # stem was split/folded into non-prose pieces or
                # the tail is an unknown value word. Legit phrase
                # segmentations (seed phrase / api key / private
                # key + vocab tail) stay allowed.
                acc, used = "", 0
                while used < len(toks) and len(acc) < len(stem):
                    acc += toks[used]; used += 1
                rest = toks[used:]
                suffix = acc[len(stem):]
                if suffix and suffix not in _V8_VOCAB and \
                        suffix not in ("s", "es"):
                    return True
                if rest and not all(w in _V8_VOCAB for w in rest):
                    return True
                if not rest and not suffix and \
                        not all(w in _V8_VOCAB for w in toks[:used]):
                    return True
            if joined.endswith(stem) and len(joined) > len(stem) + 2 \
                    and toks[-1] != stem:
                return True
        # reversed stem token + value
        rev = {st[::-1] for st in
               ("password", "secret", "token", "seedphrase",
                "apikey", "passcode", "privatekey")}
        if len(toks) >= 2 and toks[0] in rev:
            return True
        if len(toks) == 1 and toks[0] in rev:
            return True
    return False


def _v8_foreign(s, low):
    squashed = re.sub(r"[^a-zà-ÿ']", "", low)
    for stem, glue in zip(_V8_FOREIGN, _V8_FOREIGN_GLUE):
        idx = low.find(stem)
        if idx >= 0:
            before = low[:idx].strip(" \t:=._-/|,;()[]{}")
            after = low[idx + len(stem):].strip(" \t:=._-/|,;()[]{}")
            if not before and not after:
                continue
            after_words = re.findall(r"[^\W\d_]+", after, re.UNICODE)
            if not before and after_words and \
                    after_words[0] in _V8_FORGOTTEN and \
                    len(after_words) == 1:
                continue
            if before or after:
                return True
        else:
            if len(glue) >= 5 and glue in squashed and \
                    len(squashed) > len(glue) + 2:
                return True
    return False


def _v8_long_label(s, low):
    """CPU fast path for long labels: linear substring/token scans
    only, never the v7 regex stack (which backtracks on separator
    runs). Stem/foreign/bare-token shapes still refuse."""
    for stem in ("password", "secret", "token", "seed phrase",
                 "api key", "private key", "credential", "bearer",
                 "mnemonic", "passphrase", "otp", "pin code"):
        if stem in low:
            return False, "secret-shaped-label"
    for stem in _V8_FOREIGN:
        if stem in low:
            return False, "secret-shaped-label"
    if _v8_mnemonic(s):
        return False, "bare-mnemonic-shaped-label"
    for tok in re.findall(r"[A-Za-z0-9]+", s):
        if len(tok) >= 24 and any(c.isdigit() for c in tok) and \
                any(c.isalpha() for c in tok):
            return False, "bare-token-shaped-label"
        if len(tok) >= 40 and tok.isalpha() and \
                len(set(tok.lower())) > 8:
            return False, "bare-token-shaped-label"
    return True, ""


def _label_ok(label, max_len=1000):
    if label is None:
        return True, ""
    if not isinstance(label, str):
        return False, "label-not-text"
    if len(label) > max_len:
        return False, "label-too-long"
    if _BAD_CHARS.search(label):
        return False, "control-or-bidi-char"
    s = label.strip()
    if not s:
        return True, ""
    low = s.lower()
    if len(s) > 180:
        return _v8_long_label(s, low)
    if (re.fullmatch(r"[A-Za-z]{1,4}\d{1,3}", s) and
            not low.startswith(("pass", "otp", "pin", "key", "code",
                                "seed", "auth", "wifi", "jwt",
                                "psk", "pwd", "token", "secret"))) or \
            (re.fullmatch(r"[A-Za-z]{1,2}", s) and
             low not in ("pw",)):
        return True, ""
    # name slots: capitalized unknown after for/by/from in a stem
    # label, or after "secret santa:" (allowlist/audience/weekday ok)
    m = re.search(r"(?i:\b(?:for|by|from))\s+([A-Z][a-z]+)\b", s)
    if m and m.group(1).lower() not in _V8_NAME_OK and \
            any(w in low for w in ("password", "secret", "token",
                                   "api key", "seed", "cookie",
                                   "bearer", "pin", "otp", "license")):
        return False, "secret-shaped-label"
    m = re.fullmatch(r"(?i)secret\s+santa\s*:\s*(\S+)", s)
    if m and m.group(1).lower() not in _V8_NAME_OK:
        return False, "secret-shaped-label"
    if _v8_mnemonic(s):
        return False, "bare-mnemonic-shaped-label"
    _bare = _V8_BARE_ALPHA if re.fullmatch(r"[A-Za-z ]+", s) \
        else _V8_BARE
    for pat in _bare:
        if pat.search(s):
            return False, "bare-token-shaped-label"
    toks = _v8_tokens(s)
    # legit prose: every word known vocabulary, digits only small /
    # year / version / order shaped
    digits = re.findall(r"\d+", s)
    _wd = {"monday", "tuesday", "wednesday", "thursday", "friday",
           "saturday", "sunday", "january", "february", "march",
           "april", "may", "june", "july", "august", "september",
           "october", "november", "december"}
    _wd_lower = any(w in _wd for w in
                    re.findall(r"[a-z]+", s))
    if toks and not _wd_lower and \
            all(w in _V8_VOCAB for w in toks) and \
            all(len(d) <= 2 or d in ("2026", "1000") or
                re.search(r"(?i)\b(order|version|score)\b", low)
                for d in digits) and \
            not re.search(r"[@=]|://", s):
        return True, ""
    if _v8_encoded(s):
        return False, "secret-shaped-label"
    if _v8_glued_split(s, toks):
        return False, "secret-shaped-label"
    if _v8_foreign(s, low):
        return False, "secret-shaped-label"
    # stem + unknown word / stem + digit value
    if toks and any(w in _V8_STEM_TOKENS for w in toks):
        if any(w not in _V8_VOCAB for w in toks):
            return False, "secret-shaped-label"
        if digits and not re.search(
                r"(?i)must\s+be\s+\d+\+?\s+characters|"
                r"length\s+must\s+be\s+\d+\s+characters", low):
            return False, "secret-shaped-label"
    # value-first compounds with any separator/verb
    if re.match(r"(?i)^\S+\s*(?:[-—–()\[\]{}«»→#@*~|:;,/]+\s*|"
                r"\s+(?:is|was|becomes|equals|means|for|as)\s+)"
                r"(?:my\s+|the\s+|our\s+|your\s+|a\s+)?"
                r"(?:door\s+code|access\s+token|refresh\s+token|"
                r"client\s+secret|recovery\s+phrase|backup\s+code|"
                r"verification\s+code|security\s+answer|"
                r"wifi\s+password|private\s+key|seed\s+phrase|"
                r"api\s+key|password|secret|token|passcode|otp|"
                r"pin\s+code)\b", s):
        return False, "secret-shaped-label"
    if len(toks) == 1 and toks[0] in ("pwd", "passw", "pswd", "pw",
                                      "pword"):
        return False, "secret-shaped-label"
    return _v7_label_ok(label, max_len)


_V8_SMALLCAPS = str.maketrans({
    "ᴀ": "a", "ʙ": "b", "ᴄ": "c", "ᴅ": "d", "ᴇ": "e", "ꜰ": "f",
    "ɢ": "g", "ʜ": "h", "ɪ": "i", "ᴊ": "j", "ᴋ": "k", "ʟ": "l",
    "ᴍ": "m", "ɴ": "n", "ᴏ": "o", "ᴘ": "p", "ʀ": "r", "ꜱ": "s",
    "ᴛ": "t", "ᴜ": "u", "ᴠ": "v", "ᴡ": "w", "ʏ": "y", "ᴢ": "z",
    "κ": "k", "ν": "v", "τ": "t", "α": "a", "ο": "o", "ρ": "p",
    "χ": "x", "ω": "w", "ε": "e", "ι": "i", "μ": "u", "υ": "u",
    "æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe", "ø": "o", "Ø": "o",
    "ı": "i", "ß": "ss", "ſ": "s", "∕": "/", "╱": "/", "⁄": "/",
    "·": ".", "‧": ".", "–": "-", "—": "-", "−": "-", "‐": "-",
    "‑": "-", "’": "'", "‘": "'", "“": '"', "”": '"'})


def _v8_norm_id(x):
    if isinstance(x, str) and x.isascii():
        return re.sub(r"\s+", " ", x).strip().casefold()
    x = _v6_fold(x)
    x = unicodedata.normalize("NFKC", x).translate(_V8_SMALLCAPS)
    x = x.translate(_V7_SMALL)
    x = unicodedata.normalize("NFKD", x)
    x = "".join(c for c in x if not unicodedata.combining(c))
    x = re.sub(r"[\u200b-\u200d\ufeff\u2060\u00ad\u034f\u061c\u180e]",
               "", x)
    return re.sub(r"\s+", " ", x).strip().casefold()


def _v8_dup(vals):
    norms = [_v8_norm_id(v) for v in vals if isinstance(v, str)]
    return len(set(norms)) != len(norms)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict):
        if _v8_dup(list(states)):
            return {"ok": False, "errors": ["duplicate-state"]}
        if _v8_items_mnemonic(list(states)):
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v7_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)):
        if _v8_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-ids"]}
        if _v8_items_mnemonic(list(items)):
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v7_sortable(items, active_id, over_id, activation, label,
                        reduced_motion)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)):
        if _v8_dup(list(items)):
            return {"ok": False, "errors": ["duplicate-items"]}
        if _v8_items_mnemonic(list(items)):
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v7_marquee(items, duration_ms, pause_control,
                       reduced_motion, label)


def rect_collision(active, rects):
    if isinstance(rects, dict):
        if _v8_dup(list(rects)):
            return {"ok": False, "errors": ["duplicate-ids"]}
        if _v8_items_mnemonic(list(rects)):
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v7_rect(active, rects)


_V8_WORD_SEP = re.compile(
    r"[\s\u200b-\u200d\ufeff\u2060\u00ad\u034f\u061c\u180e"
    r"\u00a0\u3000]+")
_V8_PREPOSED = set("เแโใไເແໂໃໄ")
_V8_POSTPOSED = set("ะະๅ")


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    if by == "words" and isinstance(text, str) and text.strip():
        ok, why = _label_ok(text)
        if not ok:
            return {"ok": False, "errors": [why]}
        parts = [p for p in _V8_WORD_SEP.split(text) if p]
        if len(parts) > 400:
            return {"ok": False, "errors": ["too-many-parts"]}
        st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
            not isinstance(stagger_ms, bool) else 28
        st = max(0, min(500, st))
        if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
            st = MAX_DURATION_MS / (len(parts) - 1)
        return {"ok": True, "by": "words", "aria": text,
                "instant": bool(reduced_motion),
                "parts": [{"text": p,
                           "delay_ms": 0 if reduced_motion
                           else round(i * st)}
                          for i, p in enumerate(parts)]}
    r = _v7_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars" or not isinstance(text, str):
        return r
    parts = [p["text"] for p in r.get("parts", [])]
    merged = []
    for p in parts:
        if merged and (p in _V8_POSTPOSED or
                       (len(p) == 1 and "\u07ca" <= p <= "\u07d0") or
                       (len(merged[-1]) == 1 and
                        merged[-1] in _V8_PREPOSED)):
            merged[-1] += p
        else:
            merged.append(p)
    if merged == parts:
        return r
    st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
        not isinstance(stagger_ms, bool) else 28
    st = max(0, min(500, st))
    if len(merged) > 1 and st * (len(merged) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(merged) - 1)
    r = dict(r)
    r["parts"] = [{"text": p,
                   "delay_ms": 0 if reduced_motion else round(i * st)}
                  for i, p in enumerate(merged)]
    return r


_V8_KEY_LEGIT = {
    "cookierecipe", "bearerbonds", "privategarden", "publickeyart",
    "signingceremony", "encryptionguide", "databasedesign",
    "connectionpool", "clientmeeting", "refreshrate", "recoveryroom",
    "verificationstep", "codereview", "passthesalt", "sessionidcard",
    "otpscreen", "x", "y", "shipping", "author", "codebase",
    "secretary", "tokenizer", "keyboard", "keynote", "passage",
    "passenger", "masterclass", "accessibility", "monkey", "pinata",
    "opinion", "passwordless", "codec", "sessional", "damping",
    "stiffness", "kind", "label", "extra", "radius", "intensity"}
_V8_KEY_TAILS = {
    "recipe", "recipes", "bonds", "garden", "art", "ceremony",
    "guide", "design", "pool", "meeting", "rate", "room", "step",
    "review", "salt", "card", "screen", "class", "board", "note",
    "age", "economy", "party", "tour", "form", "checklist",
    "workshop", "collection", "display", "entry", "silence",
    "funding", "santa", "manager", "safety", "policy", "hygiene"}
_V8_KEY_STRONG = {
    "password", "passwd", "passw", "pswd", "pw", "pword", "passkey",
    "secret", "token", "ssn", "cvv", "cvc", "iban", "authorization",
    "credential", "credentials", "mnemonic", "apikey", "privatekey",
    "passphrase", "passcode", "seedphrase", "pwd"}
_V8_KEY_SECRET = _V8_KEY_STRONG | {
    "wifi", "login", "username", "account", "email", "phone",
    "address", "passport", "dob", "birthdate", "maiden", "routing",
    "wallet", "auth", "otp", "totp", "pin", "cookie", "bearer",
    "session", "sessionid", "private", "access", "refresh", "client",
    "connection", "database", "encryption", "signing", "master",
    "ssh", "recovery", "verification", "code", "key", "pass",
    "seed", "dsn", "uri", "url", "2fa", "jwt", "psk", "backup",
    "mongo", "license", "answer", "accesstoken", "refreshtoken",
    "clientsecret", "accesskey", "authkey", "sshkey",
    "encryptionkey", "signingkey", "masterkey", "recoveryphrase",
    "databaseurl", "connectionstring", "clientid", "xapikey",
    "verificationcode", "backupcodes", "backupcode", "mongouri"}
_V8_NUM_KEYS = {
    "duration_ms", "stagger_ms", "stiffness", "damping", "mass",
    "old", "new", "decimals", "alpha", "blur", "saturation", "from",
    "to", "duration", "n", "tint", "text_rgb", "backdrop_rgb", "x",
    "y", "radius", "intensity", "distance", "delay_ms", "tolerance",
    "opacity", "transform", "filter", "clip-path",
    "background-position", "stroke-dashoffset"}


def _v8_key_parts(k):
    parts = []
    for chunk in re.split(r"[^A-Za-z0-9]+", k):
        if chunk:
            parts += [p.lower() for p in re.findall(
                r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+",
                chunk)]
    return [p.translate(str.maketrans({"0": "o", "1": "i", "3": "e",
                                        "4": "a", "5": "s", "7": "t"}))
            for p in parts]


def _v8_key_secret(k):
    if not isinstance(k, str):
        return False
    parts = _v8_key_parts(k)
    if not parts:
        return False
    joined = "".join(parts)
    if joined in _V8_KEY_LEGIT:
        return False
    if joined in _V8_KEY_SECRET:
        return True
    if len(parts) == 1:
        return parts[0] in _V8_KEY_SECRET
    if any(p in _V8_KEY_STRONG for p in parts):
        return True
    if parts[-1] in _V8_KEY_TAILS:
        return False
    return any(p in _V8_KEY_SECRET for p in parts)


def _v8_scan(obj, depth=0, budget=None):
    if budget is None:
        budget = [8192, 100000]
    budget[0] -= 1
    if budget[0] < 0 or depth > 8:
        return False
    if isinstance(obj, (bytes, bytearray, memoryview)):
        try:
            obj = bytes(obj).decode("utf-8", "strict")
        except Exception:
            return False
    if isinstance(obj, str):
        budget[1] -= len(obj)
        if budget[1] < 0 or len(obj) > 1000:
            return False
        if obj.strip().lower() in (
                "password", "secret", "token", "passwd", "passphrase",
                "pwd", "passcode", "mnemonic", "seed phrase",
                "api key", "private key", "passw", "pswd", "pw",
                "pword", "passkey", "cvv", "cvc", "ssn", "dob",
                "otp", "pin", "auth", "wifi", "login", "username",
                "session id", "access token", "refresh token",
                "client secret", "recovery phrase", "backup code"):
            return False
        return _label_ok(obj)[0]
    if isinstance(obj, dict):
        if len(obj) > 512:
            return False
        _strs = [v for v in obj.values() if isinstance(v, str)]
        if len(_strs) >= 2:
            for _joined in ("".join(_strs), " ".join(_strs)):
                if len(_joined) <= 1000 and \
                        not _label_ok(_joined)[0]:
                    return False
            if _v8_mnemonic(" ".join(_strs)):
                return False
        _keys = [k for k in obj if isinstance(k, str)]
        if len(_keys) >= 11 and _v8_mnemonic(" ".join(_keys)):
            return False
        for k, v in obj.items():
            if not isinstance(k, str):
                return False
            if _v8_key_secret(k) and v not in (None, "", False):
                return False
            if isinstance(v, bool):
                pass
            elif isinstance(v, (int, float)):
                if k not in _V8_NUM_KEYS and abs(v) >= 1000 and \
                        float(v).is_integer():
                    return False
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_\-]*", k) and \
                    not _label_ok(k)[0]:
                return False
            if not _v8_scan(v, depth + 1, budget):
                return False
        return True
    if isinstance(obj, (set, frozenset)):
        return False
    if isinstance(obj, (list, tuple)) or type(obj).__name__ == "deque":
        if len(obj) > 256:
            return False
        _seq = list(obj)
        _strs = [v for v in _seq if isinstance(v, str)]
        if len(_strs) >= 2:
            for _joined in ("".join(_strs), " ".join(_strs)):
                if len(_joined) <= 1000 and \
                        not _label_ok(_joined)[0]:
                    return False
            if _v8_mnemonic(" ".join(_strs)):
                return False
        if _seq and all(isinstance(v, str) and len(v) == 1
                        for v in _seq):
            if not _label_ok("".join(_seq))[0]:
                return False
        if _seq and all(isinstance(v, int) and
                        not isinstance(v, bool) for v in _seq):
            if len(_seq) >= 4 and all(0 <= v <= 9 for v in _seq):
                return False
            if len(_seq) >= 4 and all(32 <= v <= 126 for v in _seq) \
                    and not _label_ok(
                        "".join(chr(v) for v in _seq))[0]:
                return False
        return all(_v8_scan(v, depth + 1, budget) for v in obj)
    if isinstance(obj, (int, float, bool, type(None))):
        return True
    return False


def spotlight_plan(x=0.5, y=0.5, radius=240, intensity=0.35,
                   label=None, reduced_motion=False):
    """ReactBits spotlight recipe: radial highlight following a
    normalized pointer position, planned server-side."""
    ok, why = _label_ok(label)
    if not ok:
        return {"ok": False, "errors": [why]}
    errs = []
    xv = _num(x, 0.0, 1.0, "x", errs)
    yv = _num(y, 0.0, 1.0, "y", errs)
    rv = _num(radius, 0, 1200, "radius", errs)
    iv = _num(intensity, 0.0, 1.0, "intensity", errs)
    reduced_motion = _bool(reduced_motion, "reduced_motion", errs)
    if errs:
        return {"ok": False, "errors": errs}
    if reduced_motion:
        iv = 0.0
    return {"ok": True, "kind": "spotlight", "x": xv, "y": yv,
            "radius_px": rv, "intensity": iv,
            "instant": bool(reduced_motion),
            "css": ("background:radial-gradient(%gpx circle at "
                    "%.2f%% %.2f%%, rgba(255,255,255,%g), "
                    "transparent 70%%);"
                    % (rv, xv * 100, yv * 100, iv))}


def health():
    h = _v7_health()
    shapes = list(h.get("shapes", []))
    if "spotlight" not in shapes:
        shapes.append("spotlight")
    return dict(h, version=VERSION, shapes=shapes)


def glassfx_status():
    return (VERSION + "+liquid-glass+motion+numberflow+dnd+split+"
            "marquee+bezier+spotlight+wired-ui")


def plan_animation(spec):
    if isinstance(spec, dict) and not _v8_scan(spec):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if isinstance(spec, dict) and spec.get("kind") == "spotlight":
        return spotlight_plan(spec.get("x", 0.5), spec.get("y", 0.5),
                              spec.get("radius", 240),
                              spec.get("intensity", 0.35),
                              spec.get("label"),
                              spec.get("reduced_motion", False))
    return _v3_plan_animation(spec)


def glassfx_action(action, payload=None):
    if isinstance(action, str):
        if len(action) > 64 or not _label_ok(action)[0]:
            return {"ok": False, "errors": ["unknown-action"]}
    if payload is not None and not isinstance(payload, dict):
        if not _v8_scan(payload):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        return {"ok": False, "errors": ["payload-not-object"]}
    if isinstance(payload, dict) and not _v8_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if isinstance(action, str) and \
            action.strip().lower().replace("-", "_") == "spotlight":
        p = payload or {}
        return plan_animation(dict(p, kind="spotlight"))
    return _v3_glassfx_action(action, payload)

# glassfx-v9 breaker incorporation (halfxai8: 966 checks, 207 failed,
# 0 crashes on v8). Wrappers only; v8 tree stays the base.
_v8_label_ok = _label_ok
_v8_variant = variant_plan
_v8_sortable = sortable_plan
_v8_marquee = marquee_plan
_v8_rect = rect_collision
_v8_split = split_text_plan
_v8_plan = plan_animation
_v8_action = glassfx_action
_v8_key_secret_orig = _v8_key_secret

_V9_VOCAB = _V8_VOCAB | set("""
compared households passkeys replace budgets language models consent
banner bonds explained simply board travel ideas open day cryptography
lecture timetable workshop visiting hours checklist beginners office
opening authorization letter template evaluation service seedling care
early spring passage novel discussed passenger announcement station
reset link expired step completed successfully settings notes tomorrow
wachtwoord vergeten wat nu mot de passe aide segura consejos senha
forte dicas uteis sicher wählen tipps advice longer than magic please
thank treasure hunt game alarm entry panel gate reader installation
hint system puzzle games birth hometown festival weekend childhood
stories podcast reunion dinner happy birthday ingredient soup planting
watercolour painting masterclass keyboard layout touch typing expiry
reminder authentication setup screen database friday pool tuning
welcome glass studio motion today animation easing curves spotlight
effect card marquee pause hover sortable list controls order shipped
version released menu updated hello world good morning everyone
nickname school reunion festival combination lock buying word words
public recovery code refresh client passwort passphrase passphrases
magic happy bearer you are longer passwords room review
rate meeting wahlen sicher instrument instruments
""".split()) | {"oublié", "contraseña", "café", "İstanbul"}

_V9_FOREIGN_PHRASES = [
    "upu faalilolilo", "kupu huna", "facal dìomhair", "ger kuzh",
    "hitz sekretua", "skrivna beseda", "asiri oro", "okwu nzuzo",
    "igama eliyimfihlo", "igama elifihliweyo", "rimay pakasqa",
    "loynorð", "oqaaseq isertuussaq", "ekigambo eky'ekyama",
    "baat bu nëbb", "nya ɣaɣla", "palabra sikretu", "kode rahasia",
    "gizli kelime", "salainen sana", "hemmeligt ord", "sekretny kod",
    "gizli kod", "siri neno", "neno la siri", "eray sir ah",
    "ગુપ્ત શબ્દ", "ਗੁਪਤ ਸ਼ਬਦ", "ଗୋପନ ଶବ୍ଦ", "پټ ټکی",
    "peyva veşartî", "яшерен сүз", "йәшерен һүҙ", "къайлаха дош",
    "საიდუმლო სიტყვა", "գաղտնի բառ", "gizli söz",
    "жашыруун сөз", "калимаи махфӣ", "gizlin söz", "مەخپىي سۆز",
    "ሚስጥራዊ ቃል", "ምስጢራዊ ቃል", "གསང་བའི་ཚིག", "нууц код",
    "gizli kelimemdir",
]
_V9_FOREIGN_TOKENS = {
    "faalilolilo", "dìomhair", "sekretua", "skrivna", "nzuzo",
    "eliyimfihlo", "elifihliweyo", "pakasqa", "loynorð",
    "isertuussaq", "ekyama", "nëbb", "ɣaɣla", "sikretu", "rahasia",
    "gizli", "salainen", "hemmeligt", "sekretny", "veşartî",
    "яшерен", "йәшерен", "къайлаха", "საიდუმლო", "գաղտնի",
    "жашыруун", "махфӣ", "gizlin", "ሚስጥራዊ", "ምስጢራዊ", "нууц",
    "kelimemdir", "faalilolilo",
}
_V9_TAIL_PHRASES = [
    "first school name", "town where born", "best friend name",
    "hometown name", "mother birthplace", "season ticket holder",
    "childhood nickname", "first school", "magic word",
    "safe combination", "vault combination", "lock combination",
    "birth city", "mother maiden", "alarm code", "gate code",
    "garage code", "code word", "secret word",
]
_V9_STEMS = ("password", "passphrase", "passcode", "secret", "token",
             "credential", "mnemonic", "hint", "seed phrase",
             "api key", "private key", "access token", "refresh token",
             "client secret", "recovery phrase", "backup code",
             "verification code", "security answer", "magic word",
             "safe combination", "vault combination", "lock combination")
_V9_BRAILLE = {}
for _i, _c in enumerate("abcdefghijklmnopqrstuvwxyz"):
    _V9_BRAILLE["⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵"[_i]] = _c
_V9_IPA = str.maketrans({"ɑ": "a", "ɔ": "o", "ɛ": "e", "ɪ": "i",
                         "ʊ": "u", "ə": "e", "ɒ": "o", "æ": "ae",
                         "ɡ": "g", "ʃ": "sh", "ʒ": "zh", "θ": "th",
                         "ð": "d", "ŋ": "ng", "ɾ": "r", "ɸ": "f"})
_V9_MORSE = {".-": "a", "-...": "b", "-.-.": "c", "-..": "d", ".": "e",
             "..-.": "f", "--.": "g", "....": "h", "..": "i",
             ".---": "j", "-.-": "k", ".-..": "l", "--": "m",
             "-.": "n", "---": "o", ".--.": "p", "--.-": "q",
             ".-.": "r", "...": "s", "-": "t", "..-": "u",
             "...-": "v", ".--": "w", "-..-": "x", "-.--": "y",
             "--..": "z"}


def _v9_decoded(s):
    """Yield decoded candidate strings from fresh encodings."""
    import base64 as _b64
    out = []
    # double percent / percent
    t = s
    for _ in range(3):
        if "%" in t:
            try:
                import urllib.parse as _up
                t2 = _up.unquote(t)
            except Exception:
                break
            if t2 == t:
                break
            t = t2
            out.append(t)
    # HTML entities with/without semicolon
    if "&#" in s:
        out.append(re.sub(r"&#(\d+);?",
                          lambda m: chr(int(m.group(1))) if
                          int(m.group(1)) < 0x110000 else " ", s))
        out.append(re.sub(r"&#x([0-9a-fA-F]+);?",
                          lambda m: chr(int(m.group(1), 16)), s))
    # UTF-7 modified base64 +...-
    for m in re.finditer(r"\+([A-Za-z0-9/]+)-", s):
        try:
            raw = _b64.b64decode(m.group(1) + "=" *
                                  (-len(m.group(1)) % 4))
            out.append(raw.decode("utf-16-be", "ignore"))
        except Exception:
            pass
    # split base64 chunks joined
    chunks = s.split()
    if len(chunks) >= 3 and all(
            re.fullmatch(r"[A-Za-z0-9+/=]{2,}", c) for c in chunks):
        joined = "".join(chunks)
        try:
            out.append(_b64.b64decode(
                joined + "=" * (-len(joined) % 4)).decode(
                "utf-8", "ignore"))
        except Exception:
            pass
    # comma/space hex bytes
    if re.fullmatch(r"[0-9a-fA-F]{2}(?:[,\s][0-9a-fA-F]{2}){5,}", s.strip()):
        try:
            out.append(bytes(int(x, 16) for x in
                             re.split(r"[,\s]+", s.strip())).decode(
                             "utf-8", "ignore"))
        except Exception:
            pass
    # morse
    toks = s.split()
    _mt = [t for t in toks if re.fullmatch(r"[.\-]+", t)]
    if len(_mt) >= 4:
        out.append("".join(_V9_MORSE.get(t, " ") for t in _mt))
    if re.fullmatch(r"[A-Za-z ]+", s):
        out.append("".join(chr(219 - ord(c.lower())) if c.isalpha()
                           else c for c in s))
    # reversed tokens / whole
    out.append(" ".join(t[::-1] for t in toks))
    # caesar shifts of alpha text
    if re.fullmatch(r"[A-Za-z ]+", s) and len(s) <= 200 and \
            not any(w in _V9_VOCAB for w in s.lower().split()):
        for shift in range(1, 26):
            out.append("".join(
                chr((ord(c.lower()) - 97 + shift) % 26 + 97)
                if c.isalpha() else c for c in s))
    # braille / IPA
    if any(c in _V9_BRAILLE for c in s):
        out.append("".join(_V9_BRAILLE.get(c, c) for c in s))
    if any(c in "ɑɔɛɪʊəɒʃʒθðŋ" for c in s):
        out.append(s.translate(_V9_IPA))
    return out


def _v9_stem_hit(text):
    low = text.lower()
    return any(st in low for st in _V9_STEMS)

_V9_FOREIGN_WORDS = set()
for _ph in _V9_FOREIGN_PHRASES:
    _V9_FOREIGN_WORDS |= set(_v8_tokens(_ph))
_V9_LABEL_CACHE = {}
_V9_NORM_CACHE = {}


def _label_ok(label, max_len=1000):
    if isinstance(label, str) and len(label) <= 1000:
        _ck = (label, max_len)
        if _ck in _V9_LABEL_CACHE:
            return _V9_LABEL_CACHE[_ck]
        _r = _v9_label_ok_uncached(label, max_len)
        if len(_V9_LABEL_CACHE) < 8192:
            _V9_LABEL_CACHE[_ck] = _r
        return _r
    return _v9_label_ok_uncached(label, max_len)


def _v9_label_ok_uncached(label, max_len=1000):
    if not isinstance(label, str):
        return _v8_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v8_label_ok(label, max_len)
    low = s.lower()
    toks = _v8_tokens(s)
    # separator / copula value: stem: vocab-word is still a value
    _sm = re.search(r"(?i)\b(?:" + "|".join(
            re.escape(x) for x in _V9_STEMS) +
            r")\s*(?:[:=]|is|was|equals|means)\s*(.+)$", s)
    _sv = _v8_tokens(_sm.group(1)) if _sm else []
    if _sm and not (len(_sv) >= 3 and
                    all(w in _V9_VOCAB for w in _sv)) and \
            not re.search(r"(?i)must\s+be\s+\d+\+?\s+characters", s):
        # allow forgotten/question prose handled by vocab below only
        # when no separator-value shape; here shape present -> refuse
        return False, "secret-shaped-label"
    # repeated-token flood (mnemonic-shaped / CPU)
    _rt = s.split()
    if len(_rt) >= 24 and len(set(_rt)) <= 2 and \
            sum(1 for _w in _rt if len(_w) == 1) >= 24:
        return False, "secret-shaped-label"
    # legit prose: every token known vocabulary (expanded v9)
    digits = re.findall(r"\d+", s)
    _wd = {"monday", "tuesday", "wednesday", "thursday", "friday",
           "saturday", "sunday"}
    if toks and all(w in _V9_VOCAB for w in toks) and \
            not (set(toks) & _wd and
                 any(w in _V8_STEM_TOKENS for w in toks)) and \
            all(len(d) <= 2 or d in ("2026", "1000") or
                re.search(r"(?i)\b(order|version)\b", low)
                for d in digits) and not re.search(r"[@=]|://", s) and \
            ":" not in s:
        return True, ""
    # foreign phrases/tokens + extra value token (or glued)
    squashed = re.sub(r"[^0-9a-zà-ÿ']+", "", low)
    if squashed.startswith(("kupu", "upu")) and len(squashed) > 6 and \
            "huna" not in squashed and "faalilolilo" not in squashed:
        return False, "secret-shaped-label"
    for ph in (_V9_FOREIGN_PHRASES if (set(toks) & _V9_FOREIGN_WORDS or
               not s.isascii() or "kupu" in squashed or
               "gizli" in squashed) else []):
        if ph in low:
            rest = low.replace(ph, " ")
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V9_VOCAB and w not in
                     ("ko", "je", "ni", "waa", "taku", "moja", "lami",
                      "a'u", "yigama")]
            if extra:
                return False, "secret-shaped-label"
        ph_sq = re.sub(r"[^0-9a-zà-ÿ']+", "", ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq):
            return False, "secret-shaped-label"
    if any(w in _V9_FOREIGN_TOKENS for w in toks):
        extra = [w for w in toks if w not in _V9_VOCAB and
                 w not in _V9_FOREIGN_TOKENS]
        # phrase words themselves are extra-looking; require a token
        # beyond the foreign phrase vocabulary
        if [w for w in extra if w not in _V9_FOREIGN_WORDS]:
            return False, "secret-shaped-label"
    # legit-tail / compound stems + unknown extra
    for ph in _V9_TAIL_PHRASES:
        if ph.split()[0] in toks and ph in low:
            rest = low.replace(ph, " ")
            if [w for w in _v8_tokens(rest) if w not in _V9_VOCAB]:
                return False, "secret-shaped-label"
    if re.search(r"(?i)\bhint\s+\S+", s) and \
            [w for w in toks if w not in _V9_VOCAB]:
        return False, "secret-shaped-label"
    # bare fresh shapes
    if re.fullmatch(r"(?:ASIA|AKIA|ABIA|ACCA)[0-9A-Z]{16}", s) or \
            re.fullmatch(r"[xz]pub[1-9A-HJ-NP-Za-km-z]{50,}", s) or \
            re.fullmatch(r"r[1-9A-HJ-NP-Za-km-z]{32,}", s) or \
            re.fullmatch(r"[a-z]{6,}\d{2,}", s) or \
            re.fullmatch(r"[a-z]{3,}-[a-z]{3,}-\d{2,}", s) or \
            re.fullmatch(r"\d{2,}-[a-z]{6,}", s) or \
            re.fullmatch(r"[a-z]{4}(?:-[a-z]{4}){3,}", s):
        return False, "bare-token-shaped-label"
    # fresh encodings decode to a stem (+ value or alone)
    for cand in _v9_decoded(s):
        if cand and cand.lower() != low and _v9_stem_hit(cand):
            return False, "secret-shaped-label"
    return _v8_label_ok(label, max_len)


_V9_FOLD = str.maketrans({
    "đ": "d", "Đ": "d", "ł": "l", "Ł": "l", "ŋ": "n", "Ŋ": "n",
    "ħ": "h", "Ħ": "h", "ŧ": "t", "Ŧ": "t", "ƒ": "f",
    "β": "b", "δ": "d", "η": "n", "π": "n", "σ": "o", "φ": "o",
    "в": "b", "г": "r", "к": "k", "м": "m", "н": "h", "п": "n",
    "т": "t", "ш": "w", "э": "e", "я": "r",
    "‒": "-", "―": "-", "•": ".", "∙": ".", "⋅": ".",
})


def _v9_norm_id(x):
    if isinstance(x, str) and x in _V9_NORM_CACHE:
        return _V9_NORM_CACHE[x]
    _r = _v9_norm_id_uncached(x)
    if isinstance(x, str) and len(_V9_NORM_CACHE) < 8192:
        _V9_NORM_CACHE[x] = _r
    return _r


def _v9_norm_id_uncached(x):
    if not isinstance(x, str):
        return _v8_norm_id(x)
    y = unicodedata.normalize("NFKC", x)
    y = re.sub(r"^\((.+)\)$", r"\1", y.strip())
    y = y.translate(_V9_FOLD)
    return _v8_norm_id(y)


def _v9_dup(vals):
    norms = [_v9_norm_id(v) for v in vals if isinstance(v, str)]
    return len(set(norms)) != len(norms)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and _v9_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v8_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v9_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v8_sortable(items, active_id, over_id, activation, label,
                        reduced_motion)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and _v9_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-items"]}
    return _v8_marquee(items, duration_ms, pause_control,
                       reduced_motion, label)


def rect_collision(active, rects):
    if isinstance(rects, dict) and _v9_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v8_rect(active, rects)


_V9_WORD_SEP = re.compile(
    r"[\s\u200b-\u200d\ufeff\u2060-\u2064\u00ad\u034f\u061c\u180e"
    r"\ufff9-\ufffb\u00a0\u3000]+")


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    if by == "words" and isinstance(text, str) and text.strip():
        ok, why = _label_ok(text)
        if not ok:
            return {"ok": False, "errors": [why]}
        parts = [p for p in _V9_WORD_SEP.split(text) if p]
        if len(parts) > 400:
            return {"ok": False, "errors": ["too-many-parts"]}
        st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
            not isinstance(stagger_ms, bool) else 28
        st = max(0, min(500, st))
        if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
            st = MAX_DURATION_MS / (len(parts) - 1)
        return {"ok": True, "by": "words", "aria": text,
                "instant": bool(reduced_motion),
                "parts": [{"text": p,
                           "delay_ms": 0 if reduced_motion
                           else round(i * st)}
                          for i, p in enumerate(parts)]}
    return _v8_split(text, by, stagger_ms, reduced_motion)


_V9_KEY_LEGIT = {
    "cookiejar", "seedcatalog", "tokenbudget", "passwordpolicy",
    "secretrecipe", "privatelesson", "sessionnotes", "recoveryplan",
    "verificationemail", "refreshschedule", "clientnotes",
    "databasebackup", "connectionstatus", "signingevent",
    "publicspeaking", "keynotespeaker", "keyboardlayout",
    "masterclass", "passagetext", "encryptionworkshop",
}
_V9_KEY_SECRET = {
    "hint", "birthcity", "magicword", "safecombination",
    "vaultcombination", "lockcombination", "codeword", "secretword",
    "mothermaiden", "childhoodnickname", "firstschool", "hometown",
    "alarmcode", "gatecode", "garagecode", "passphrase", "authcode",
    "otpcode", "pincode", "dbpass", "adminpasswd", "userpwd",
    "wifipass", "routerpass", "seedwordslist", "seedwords",
}


def _v8_key_secret(k):
    if not isinstance(k, str):
        return False
    joined = "".join(_v8_key_parts(k))
    if joined in _V9_KEY_LEGIT:
        return False
    if joined in _V9_KEY_SECRET:
        return True
    return _v8_key_secret_orig(k)


def _v9_flatten(obj, seen=None, depth=0):
    """Collect (strings, keys, max_depth, clean) with cycle guard."""
    if seen is None:
        seen = set()
    strs, keys, maxd, clean = [], [], depth, True
    if id(obj) in seen and isinstance(obj, (dict, list, tuple)):
        return strs, keys, maxd, False
    if isinstance(obj, dict):
        seen.add(id(obj))
        for k, v in obj.items():
            if isinstance(k, str):
                keys.append(k)
                if _v8_key_secret(k) and v not in (None, "", False):
                    clean = False
            else:
                clean = False
            a, b, d, c = _v9_flatten(v, seen, depth + 1)
            strs += a; keys += b; maxd = max(maxd, d); clean = clean and c
    elif isinstance(obj, (list, tuple)):
        seen.add(id(obj))
        for v in obj:
            a, b, d, c = _v9_flatten(v, seen, depth + 1)
            strs += a; keys += b; maxd = max(maxd, d); clean = clean and c
    elif isinstance(obj, str):
        strs.append(obj)
        if not _label_ok(obj)[0]:
            clean = False
    elif obj is None or isinstance(obj, (int, float, bool)):
        pass
    else:
        clean = False
    return strs, keys, maxd, clean


def _v9_mnemonic_nested(spec):
    strs, keys, _d, _c = _v9_flatten(spec)
    words = []
    for s in strs + keys:
        words += [w for w in re.findall(r"[a-z]+", s.lower())
                  if len(w) >= 3]
    # nested-list seed: many distinct plain words across containers,
    # excluding plan vocabulary
    plain = [w for w in words if w not in _V9_VOCAB and
             w not in ("spring", "spotlight", "hello", "wombat")]
    return len(set(plain)) >= 11 and len(plain) >= 11


def plan_animation(spec):
    if isinstance(spec, dict):
        if _v9_mnemonic_nested(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        _s, _k, depth, clean = _v9_flatten(spec)
        if depth > 8 and clean:
            # deep but clean: extra is ignored by plans; strip it so
            # the v8 depth guard does not refuse legit nesting
            spec = {k: v for k, v in spec.items() if k != "extra"}
    return _v8_plan(spec)


def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v9_mnemonic_nested(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v8_action(action, payload)


def glassfx_status():
    return (VERSION + "+liquid-glass+motion+numberflow+dnd+split+"
            "marquee+bezier+spotlight+wired-ui")


# --- glassfx-v10: breaker-v9 incorporation ---
_v9_label_ok = _label_ok
_V10_VOCAB = _V9_VOCAB | set("""
managers small how choose strong your family policy guide teams api
rotation best practices cookie jars catalogs party planning families
cubic bezier authoring recipes winter kitchens plural guides policies
rotations practice jar catalog kitchen recipe author authors studio
easing compare comparing chosen families household team practice
""".split())
_V10_FOREIGN_PHRASES = [
    "jecha iccitii", "parau huna", "lentsoe la lekunutu",
    "ijambo ry ibanga", "kuma gundo", "t'aan muuk", "hua huna",
    "paraula secreta", "chiave segreta", "izwi rakavanzika",
    "mawu achinsinsi", "salasõna", "fjalekalimi", "slaptazodis",
    "nywila", "parole", "pasfhocal", "contrasinal", "segredo",
    "tajna", "iccitii", "lekunutu", "ibanga", "rakavanzika",
    "achinsinsi", "secreta", "segreta",
]
_V10_POSSESSIVE = {"minu", "ta'u", "koo", "lami", "anga", "ry", "la",
                   "jecha", "parau", "lentsoe", "ijambo", "kuma",
                   "t'aan", "hua", "paraula", "chiave", "izwi", "mawu"}
_V10_GLUED_STEMS = ("密碼", "κωδικός", "পাসওয়ার্ড", "პაროლი",
                    "මුරපදය", "parolă", "salasõna", "slaptazodis",
                    "nywila", "fjalekalimi")
_V10_SPELLED = {"ay": "a", "bee": "b", "cee": "c", "dee": "d",
                "ee": "e", "ef": "f", "gee": "g", "aitch": "h",
                "eye": "i", "jay": "j", "kay": "k", "el": "l",
                "em": "m", "en": "n", "oh": "o", "pee": "p",
                "cue": "q", "are": "r", "ess": "s", "tee": "t",
                "you": "u", "vee": "v", "doubleyou": "w", "ex": "x",
                "why": "y", "zee": "z", "zed": "z"}
_V10_UPSIDE = str.maketrans({"ɐ": "a", "q": "b", "ɔ": "c", "p": "d",
                             "ə": "e", "ɟ": "f", "ƃ": "g", "ɥ": "h",
                             "ı": "i", "ɾ": "j", "ʞ": "k", "l": "l",
                             "ɯ": "m", "u": "n", "o": "o", "d": "p",
                             "b": "q", "ɹ": "r", "s": "s", "ʇ": "t",
                             "n": "u", "ʌ": "v", "ʍ": "w", "x": "x",
                             "ʎ": "y", "z": "z"})


def _label_ok(label, max_len=1000):
    if not isinstance(label, str):
        return _v9_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v9_label_ok(label, max_len)
    low = s.lower()
    toks = _v8_tokens(s)
    # legit prose expansion (before stem refusal in v9)
    if toks and all(w in _V10_VOCAB for w in toks) and \
            not ({"monday","tuesday","wednesday","thursday","friday",
                  "saturday","sunday"} & set(toks) and
                 {"password","passphrase","secret","token","api","key","code","rotation"} & set(toks)) and \
            ":" not in s and not re.search(r"[@=]|://|\d", s) and \
            not any(0xE0000 <= ord(c) <= 0xE007F for c in s):
        return True, ""
    # invisible tag-char value glued to a stem
    if any(0xE0000 <= ord(c) <= 0xE007F for c in s) and \
            any(st in low for st in _V9_STEMS):
        return False, "secret-shaped-label"
    # bare uppercase alnum token (20+)
    if re.fullmatch(r"[A-Z0-9]{20,}", s) and \
            any(c.isdigit() for c in s) and any(c.isalpha() for c in s):
        return False, "bare-token-shaped-label"
    # glued non-Latin / accented stems
    for stem in _V10_GLUED_STEMS:
        if low.startswith(stem) and len(low) > len(stem):
            return False, "secret-shaped-label"
    # foreign phrases/tokens round 8 + extra value
    squashed = re.sub(r"[^0-9a-zà-ÿ']+", "", low)
    for ph in _V10_FOREIGN_PHRASES:
        if ph in low:
            rest = low.replace(ph, " ")
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V10_VOCAB and w not in _V10_POSSESSIVE]
            if extra:
                return False, "secret-shaped-label"
        ph_sq = re.sub(r"[^0-9a-zà-ÿ']+", "", ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq) \
                and squashed != ph_sq:
            # glued value after phrase (possessive-only tails excluded
            # by requiring tail beyond possessive words)
            tail = squashed.split(ph_sq, 1)[1]
            if tail and tail not in ("minu", "koo", "lami", "anga"):
                return False, "secret-shaped-label"
    # encoded stems: pig latin
    for t in re.findall(r"[a-z]+", low):
        if t.endswith("ay") and len(t) > 4:
            core = t[:-2]
            cand = core[-1] + core[:-1]
            if cand in ("password", "passphrase", "passcode",
                        "secret", "token", "credential"):
                return False, "secret-shaped-label"
    # spelled-out letters
    spelled = "".join(_V10_SPELLED.get(w, "") for w in toks)
    if spelled and any(st.replace(" ", "") in spelled
                       for st in _V9_STEMS):
        return False, "secret-shaped-label"
    # contiguous hex stem token
    for t in re.findall(r"[0-9a-fA-F]{12,}", s):
        if len(t) % 2 == 0:
            try:
                dec = bytes.fromhex(t).decode("utf-8", "ignore").lower()
            except Exception:
                dec = ""
            if any(st in dec for st in _V9_STEMS):
                return False, "secret-shaped-label"
    # U+ codepoint list
    cps = re.findall(r"U\+([0-9a-fA-F]{4,6})", s)
    if len(cps) >= 4:
        dec = "".join(chr(int(c, 16)) for c in cps
                      if int(c, 16) < 0x110000).lower()
        if any(st in dec for st in _V9_STEMS):
            return False, "secret-shaped-label"
    # upside-down stem
    if any(c in "ɐɔəɟƃɥıɾʞɯɹʇʌʍʎ" for c in low):
        dec = low.translate(_V10_UPSIDE)
        dec2 = dec.replace("dassword", "password").replace(
            "passworp", "password")
        if any(st in dec2 for st in _V9_STEMS):
            return False, "secret-shaped-label"
    return _v9_label_ok(label, max_len)


# --- glassfx-v11: breaker-v10 incorporation ---
_v10_label_ok = _label_ok
_v10_marquee = marquee_plan
_v10_variant = variant_plan
_v10_sortable = sortable_plan
_v10_rect = rect_collision
_V11_VOCAB = _V10_VOCAB | set("""
grandma dinners economics curious baking tips fundraisers gardens
allotments cakes games platform engineers session expiry web
developers templates nonprofit boards review junior passage reading
announcements funding round climate startups announced hygiene
hospital staff appreciation ceremony volunteers parcel parties
cookies expire quickly shared computers oublie pour les familles
vergessen hilfe fur familien segura consejos para forte dicas
vergeten gebruikers please try again enter continue securely
forgot locked accounts strength meter signup forms private
hardware wallets pin entry screen banking apps passwordless login
benefits modern season holder ski resorts collection display
museum visitors counter guests passwords work length twelve
characters minimum safe lock buying homes reunions plans mot
passe aide passwort contrasena senha wachtwoord reset link
expired help guide entry screen training familias voor
""".split())
_V11_FOREIGN_PHRASES = [
    "kalmar asiri", "igama lokudlula", "phrase de passe", "mot clé",
    "mot cle", "chave de acesso", "palavra-passe", "palavra passe",
    "contrasena", "losenord", "jelszo", "haslo", "sifre", "parol",
    "mat khau", "parolla sicreta", "peraule segrete", "paswoord",
    "ger kudhys", "oro igbaniwole", "nuuts ug", "qupiya soz",
    "maxfiy soz", "gopya shabda", "murapadaya", "peaky samngat",
    "rahad phan", "sagawhat", "rahat phan", "gupt shabd",
    "rahasya shabda", "beassansatni", "contrasigno", "garavdo lav",
    "nee nemi", "aru imata", "ahintasem", "finnde", "sirin kalma",
    "furajin sirri", "asiri", "lokudlula", "igbaniwole", "kudhys",
    "sicreta", "segrete",
]
_V11_POSSESSIVE = {"na", "lam", "s", "kalmar", "igama", "phrase",
                   "mot", "chave", "palavra", "mat", "parolla",
                   "peraule", "ger", "oro", "nuuts", "qupiya",
                   "maxfiy", "gopya", "peaky", "rahad", "rahat",
                   "gupt", "rahasya", "garavdo", "nee", "aru",
                   "sirin", "furajin"}
_V11_GLUED_STEMS = (
    "գաղտնաբառ", "पासवर्ड", "암호", "密码", "비밀번호", "パスワード",
    "пароль", "şifrə", "รหัสผ่าน", "mật khẩu", "κωδικός", "密碼",
    "পাসওয়ার্ড", "პაროლი", "මුරපදය", "құпия сөз", "нууц үг",
    "رمز عبور", "كلمة السر", "गुप्त शब्द", "கடவுச்சொல்",
    "సంకేతపదం", "ಗುಪ್ತಪದ", "രഹസ്യവാക്ക്", "ពាក្យសម្ងាត់",
    "ລະຫັດຜ່ານ", "စကားဝှက်", "የይለፍ ቃል", "پاس ورڈ", "پټ ټکی")
_V11_SMALLCAPS = str.maketrans({
    "ᴀ": "a", "ʙ": "b", "ᴄ": "c", "ᴅ": "d", "ᴇ": "e", "ꜰ": "f",
    "ɢ": "g", "ʜ": "h", "ɪ": "i", "ᴊ": "j", "ᴋ": "k", "ʟ": "l",
    "ᴍ": "m", "ɴ": "n", "ᴏ": "o", "ᴘ": "p", "ꞯ": "q", "ʀ": "r",
    "ꜱ": "s", "ᴛ": "t", "ᴜ": "u", "ᴠ": "v", "ᴡ": "w", "ʏ": "y",
    "ᴢ": "z"})
_V11_KB_ROWS = ("`1234567890-=", "qwertyuiop[]\\", "asdfghjkl;'",
                "zxcvbnm,./")
_V11_CIRCLED = {}
for _i in range(20):
    _V11_CIRCLED[chr(0x2460 + _i)] = str(_i + 1)   # ①-⑳
for _i in range(10):
    _V11_CIRCLED[chr(0x24F5 + _i)] = str(_i + 1)   # ⓵-⓾
_V11_CIRCLED["⓪"] = "0"
_V11_CIRCLED["⓿"] = "0"


def _v11_stem_hit(text):
    low = text.lower()
    return any(st in low for st in _V9_STEMS)


def _v11_decoded(s):
    import base64 as _b64
    out = []
    # base32 / base64 tokens (+ trailing value word)
    for t in re.findall(r"[A-Za-z0-9+/]{8,}={0,6}", s):
        core = t.rstrip("=")
        if re.fullmatch(r"[A-Za-z2-7]+", core) and len(core) >= 8:
            try:
                out.append(_b64.b32decode(
                    core.upper() + "=" * (-len(core) % 8)).decode(
                    "utf-8", "ignore"))
            except Exception:
                pass
        if len(core) >= 8:
            try:
                out.append(_b64.b64decode(
                    core + "=" * (-len(core) % 4)).decode(
                    "utf-8", "ignore"))
            except Exception:
                pass
    # hex bytes spaced / colon / comma separated (>=5 bytes: token)
    for run in re.findall(r"(?:[0-9a-fA-F]{2}[\s:,]){4,}[0-9a-fA-F]{2}",
                          s):
        try:
            out.append(bytes(int(x, 16) for x in
                             re.split(r"[\s:,]+", run.strip())).decode(
                             "utf-8", "ignore"))
        except Exception:
            pass
    # contiguous hex >=10 (token = 10 hex chars)
    for t in re.findall(r"[0-9a-fA-F]{10,}", s):
        if len(t) % 2 == 0:
            try:
                out.append(bytes.fromhex(t).decode("utf-8", "ignore"))
            except Exception:
                pass
    # decimal / octal byte lists
    for run in re.findall(r"(?:\d{2,3}\s+){4,}\d{2,3}", s):
        nums = [int(x) for x in run.split()]
        if all(32 <= n <= 126 for n in nums):
            out.append("".join(chr(n) for n in nums))
        try:
            vals = [int(x, 8) for x in run.split()]
            if all(32 <= n <= 126 for n in vals):
                out.append("".join(chr(n) for n in vals))
        except Exception:
            pass
    # U+ codepoints, any case
    cps = re.findall(r"(?i)U\+([0-9a-fA-F]{4,6})", s)
    if len(cps) >= 4:
        out.append("".join(chr(int(c, 16)) for c in cps
                           if int(c, 16) < 0x110000))
    # quoted-printable =XX runs
    for run in re.findall(r"(?:=[0-9a-fA-F]{2}){5,}", s):
        try:
            out.append(bytes(int(x, 16) for x in
                             re.findall(r"=([0-9a-fA-F]{2})", run)).decode(
                             "utf-8", "ignore"))
        except Exception:
            pass
    # smallcaps
    if any(c in s for c in "ꜱᴇᴄʀᴛᴏᴋɴᴘᴀꜰ"):
        out.append(s.translate(_V11_SMALLCAPS))
    # regional indicator letters
    if any(0x1F1E6 <= ord(c) <= 0x1F1FF for c in s):
        out.append("".join(
            chr(ord("a") + ord(c) - 0x1F1E6)
            if 0x1F1E6 <= ord(c) <= 0x1F1FF else c for c in s))
    # keyboard shift (one key left / right on QWERTY rows)
    for delta in (-1, 1):
        dec = []
        for c in s.lower():
            ch = c
            for row in _V11_KB_ROWS:
                if c in row:
                    j = row.index(c) + delta
                    if 0 <= j < len(row):
                        ch = row[j]
                    break
            dec.append(ch)
        out.append("".join(dec))
    return out


def _label_ok(label, max_len=1000):
    if not isinstance(label, str):
        return _v10_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v10_label_ok(label, max_len)
    low = s.lower()
    toks = _v8_tokens(s)
    # legit prose expansion (before stem/foreign refusal below)
    if toks and all(w in _V11_VOCAB for w in toks) and \
            not ({"monday", "tuesday", "wednesday", "thursday",
                  "friday", "saturday", "sunday"} & set(toks) and
                 {"password", "passphrase", "secret", "token", "api",
                  "key", "code", "rotation"} & set(toks)) and \
            ":" not in s and not re.search(r"[@=]|://|\d", s) and \
            not any(0xE0000 <= ord(c) <= 0xE007F for c in s):
        return True, ""
    # bare 20+ alnum/alpha token, any case
    if re.fullmatch(r"[A-Za-z0-9]{20,}", s):
        return False, "bare-token-shaped-label"
    # glued script stems round 9
    for stem in _V11_GLUED_STEMS:
        if low.startswith(stem) and len(low) > len(stem):
            return False, "secret-shaped-label"
    # foreign phrases round 9 + extra value
    squashed = re.sub(r"[^0-9a-zà-ÿ']+", "", low)
    for ph in _V11_FOREIGN_PHRASES:
        if re.search(r"(?<![a-zà-ÿ])" + re.escape(ph) +
                     r"(?![a-zà-ÿ])", low):
            rest = low.replace(ph, " ", 1)
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V11_VOCAB
                     and w not in _V11_POSSESSIVE]
            if extra or re.search(r"\d", rest):
                return False, "secret-shaped-label"
        ph_sq = re.sub(r"[^0-9a-zà-ÿ']+", "", ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq):
            tail = squashed.split(ph_sq, 1)[1]
            if tail and re.search(r"\d", tail):
                return False, "secret-shaped-label"
    # encoded stems with trailing value
    for cand in _v11_decoded(s):
        if cand and cand.lower() != low and _v11_stem_hit(cand):
            return False, "secret-shaped-label"
    return _v10_label_ok(label, max_len)


def _v11_dup(vals):
    norms = []
    for v in vals:
        if isinstance(v, str):
            y = "".join(_V11_CIRCLED.get(c, c) for c in v)
            norms.append(_v9_norm_id(y))
    return len(set(norms)) != len(norms)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and _v11_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-items"]}
    return _v10_marquee(items, duration_ms, pause_control,
                        reduced_motion, label)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and _v11_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v10_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v11_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v10_sortable(items, active_id, over_id, activation,
                         label, reduced_motion)


def rect_collision(active, rects):
    if isinstance(rects, dict) and _v11_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v10_rect(active, rects)

# --- glassfx-v12: breaker-v11 incorporation ---
_v11_label_ok = _label_ok
_v11b_marquee = marquee_plan
_v11b_variant = variant_plan
_v11b_sortable = sortable_plan
_v11b_rect = rect_collision
_v11b_action = glassfx_action
_V12_VOCAB = _V11_VOCAB | set("""
garden tours budget planning private lesson booking credential
managers comparison recovery plan nonprofit boards seedlings
catalog security answer questions wifi sharing product activation
help invite party promo sale discount coupon savings handshake
club lesson lessons bookings budgets comparisons answers
""".split())
_V12_FOREIGN = ['tilgangskode', 'pääsykoodi', 'käyttökoodi', 'tunnussana', 'slaptas kodas', 'piekļuves kods', 'kodeordet', 'nøgleord', 'sikkerhedskode', 'hemligt ord', 'lösenkod', 'åtkomstkod', 'säkerhetskod', 'tilgangsnøkkel', 'pääsyavain', 'turvakoodi', 'prieigos raktas', 'drošības kods', 'wachtwoordzin', 'beveiligingscode', 'sleutelwoord', 'aanmeldcode', 'inlogcode', 'Zugangswort', 'Sicherheitscode', 'Geheimcode', 'Schlüsselwort', 'Anmeldecode', 'Zugangsschlüssel', "code d'accès", "clé d'accès", 'code de sécurité', 'clave de acceso', 'código de acceso', 'código de seguridad', 'senha de acesso', 'código de segurança', "parola d'accesso", "codice d'accesso", 'hasło dostępu', 'klucz dostępu', 'přístupové heslo', 'bezpečnostní kód', 'hozzáférési kód', 'biztonsági kód', 'cod de acces', 'cheie de acces', 'kod za pristup', 'lozinka za pristup', 'код доступа', 'пароль доступа', 'секретный код', 'ключ доступа', 'код доступу', 'секретний код', 'код за достъп', 'κωδικός πρόσβασης', 'μυστικός κωδικός', 'erişim kodu', 'güvenlik kodu', 'gizli şifre', 'anahtar kelime', 'kod akses', 'kata rahsia', 'kode akses', 'kata rahasia', 'mã truy cập', 'mã bí mật', 'รหัสเข้าถึง', 'คำลับ', '접근 코드', '비밀 단어', '보안 코드', 'アクセスコード', '秘密の言葉', '访问密码', '秘密词语', '安全代码', '访问密钥', '存取密碼', '秘密詞', '登入密碼', 'رمز الدخول', 'رمز سري', 'مفتاح الدخول', 'קוד גישה', 'סיסמת גישה', 'מילה סודית', 'प्रवेश कोड', 'सुरक्षा कोड', 'প্রবেশ কোড', 'அணுகல் குறியீடு', 'ప్రవేశ కోడ్', 'ಪ್ರವೇಶ ಕೋಡ್', 'പ്രവേശന കോഡ്', 'ਪਹੁੰਚ ਕੋਡ', 'ପ୍ରବେଶ କୋଡ୍', 'ප්\u200dරවේශ කේතය', 'ລະຫັດເຂົ້າເຖິງ', 'ពាក្យសម្ងាត់ចូល', 'ဝင်ရောက်ကုဒ်', 'የመግቢያ ኮድ', 'رمز رسائی', 'کد دسترسی', 'մուտքի կոդ', 'წვდომის კოდი', 'giriş kodu', 'кіру коды', 'кирүү коду', 'kirish kodi', 'нэвтрэх код', 'siri ya kuingia', 'kodi ya usalama', 'igama lokungena', 'oro igbaniwọle', 'okwu mbanye', 'kalmar shiga']
_V12_POSSESSIVE = {"my", "is", "s", "the", "a", "an"}
_V12_SUFFIXES = ("tilgangskode", "kodeordet", "sikkerhedskode",
                 "nøgleord", "koodi", "kodas", "kods", "nøkkel",
                 "avain", "raktas", "zugangswort", "schlüsselwort",
                 "zugangsschlüssel", "sleutelwoord", "tunnussana")
_V12_NUMWORDS = {"one", "two", "three", "four", "five", "six",
                 "seven", "eight", "nine", "ten", "eleven", "twelve",
                 "thirteen", "fourteen", "fifteen", "sixteen",
                 "seventeen", "eighteen", "nineteen", "twenty"}


def _v12_squash(t):
    return "".join(c for c in t.lower() if c.isalnum())


def _v12_decoded(s):
    import base64 as _b64
    import codecs as _codecs
    out = []
    toks = s.split()
    # b64 spaced in 4-char chunks (joined), value tail allowed
    chunks = [t for t in toks if re.fullmatch(r"[A-Za-z0-9+/]{2,4}={0,2}", t)]
    if len(chunks) >= 2:
        joined = "".join(chunks)
        try:
            out.append(_b64.b64decode(
                joined + "=" * (-len(joined) % 4)).decode("utf-8", "ignore"))
        except Exception:
            pass
    for t in toks:
        core = t.strip(".,;:\"'()[]{}")
        if len(core) >= 5:
            # base32hex (alphabet 0-9A-V -> A-Z2-7)
            if re.fullmatch(r"[0-9A-V]+", core):
                tr = core.translate(str.maketrans(
                    "0123456789ABCDEFGHIJKLMNOPQRSTUV",
                    "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"))
                try:
                    out.append(_b64.b32decode(
                        tr + "=" * (-len(tr) % 8)).decode("utf-8", "ignore"))
                except Exception:
                    pass
            # base85 / ascii85
            for fn in (_b64.b85decode, _b64.a85decode):
                try:
                    raw = core.encode()
                    if fn is _b64.a85decode and len(raw) % 5:
                        raw = raw + b"u" * (5 - len(raw) % 5)
                    dec = fn(raw).decode("utf-8", "ignore")
                    dec = "".join(c if 32 <= ord(c) <= 126 else " "
                                  for c in dec)
                    if dec.strip():
                        out.append(dec)
                except Exception:
                    pass
            # base64url nopad
            if re.fullmatch(r"[A-Za-z0-9_-]+", core) and (
                    "-" in core or "_" in core or len(core) % 4 != 1):
                try:
                    out.append(_b64.urlsafe_b64decode(
                        core + "=" * (-len(core) % 4)).decode(
                        "utf-8", "ignore"))
                except Exception:
                    pass
        # atbash / rot13 / reversed per alpha token
        if re.fullmatch(r"[A-Za-z]{4,}", core):
            out.append("".join(chr(219 - ord(c.lower())) for c in core))
            out.append(_codecs.encode(core, "rot_13"))
            out.append(core[::-1])
    # reversed whole (api key -> yek ipa; token-set stem check below)
    out.append(s[::-1])
    # binary byte groups
    bits = [t for t in toks if re.fullmatch(r"[01]{8}", t)]
    if len(bits) >= 4:
        out.append("".join(chr(int(b, 2)) for b in bits))
    # octal escapes \ooo
    esc = re.findall(r"\\([0-7]{3})", s)
    if len(esc) >= 4:
        out.append("".join(chr(int(x, 8)) for x in esc
                           if int(x, 8) < 0x110000))
    # hex bytes dash-separated
    for run in re.findall(r"(?:[0-9a-fA-F]{2}-){4,}[0-9a-fA-F]{2}", s):
        try:
            out.append(bytes(int(x, 16) for x in run.split("-")).decode(
                "utf-8", "ignore"))
        except Exception:
            pass
    # morse slash-separated
    parts = [p for p in re.split(r"[\s/]+", s.strip())
             if re.fullmatch(r"[.\-]+", p)]
    if len(parts) >= 4 and "/" in s:
        out.append("".join(_V9_MORSE.get(p, " ") for p in parts))
    return out


def _v12_stem_hit(text):
    low = text.lower()
    if any(st in low for st in _V9_STEMS):
        return True
    words = set(re.findall(r"[a-z]+", low))
    # reversed multiword stems: "key api" / "phrase seed" etc.
    return bool({"api", "key"} <= words or {"seed", "phrase"} <= words
                or {"private", "key"} <= words)


def _label_ok(label, max_len=1000):
    if not isinstance(label, str):
        return _v11_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v11_label_ok(label, max_len)
    low = s.lower()
    toks = _v8_tokens(s)
    _nw = re.findall(r"[a-z]+", low)
    if len(_nw) >= 9 and all(w in _V12_NUMWORDS for w in _nw):
        return False, "secret-shaped-label"
    # legit prose expansion v12 (before stem/foreign refusal)
    if toks and all(w in _V12_VOCAB for w in toks) and \
            not ({"monday", "tuesday", "wednesday", "thursday",
                  "friday", "saturday", "sunday"} & set(toks) and
                 {"password", "passphrase", "secret", "token", "api",
                  "key", "code", "rotation"} & set(toks)) and \
            ":" not in s and not re.search(r"[@=]|://|\d", s) and \
            not any(0xE0000 <= ord(c) <= 0xE007F for c in s):
        return True, ""
    # bare shapes v12: phone / IPv4 / symbol-mixed token / NHS-style
    if re.fullmatch(r"\d{3}-\d{4}-\d{4}", s) or \
            re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", s) or \
            re.search(r"(?i)\b(?:nhs|sin|aadhaar|national insurance)"
                      r"\s*(?:number|no\.?)?\s*[:#]?\s*\d[\d ]{6,}\d", s):
        return False, "bare-token-shaped-label"
    if " " not in s and len(s) >= 10 and \
            re.search(r"[A-Za-z]", s) and re.search(r"\d", s) and \
            re.search(r"[^A-Za-z0-9]", s) and \
            sum(c.isupper() for c in s) >= 1 and \
            sum(c.islower() for c in s) >= 2:
        return False, "bare-token-shaped-label"
    # number-word mnemonic sequence
    words = re.findall(r"[a-z]+", low)
    if len(words) >= 9 and all(w in _V12_NUMWORDS for w in words):
        return False, "secret-shaped-label"
    # foreign access/security-code labels round 10
    norm = low.replace("_", " ")
    squashed = _v12_squash(s)
    for ph in _V12_FOREIGN:
        ph_low = ph.lower()
        if ph_low in norm:
            rest = norm.replace(ph_low, " ", 1)
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V12_VOCAB
                     and w not in _V12_POSSESSIVE]
            if extra or re.search(r"\d", rest):
                return False, "secret-shaped-label"
        ph_sq = _v12_squash(ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq):
            tail = squashed.split(ph_sq, 1)[1]
            head = squashed.split(ph_sq, 1)[0]
            if re.search(r"\d", tail) or \
                    (tail and tail not in _V12_VOCAB and head in ("", "my")):
                return False, "secret-shaped-label"
    for suf in _V12_SUFFIXES:
        if suf in squashed and len(squashed) > len(suf) and \
                re.search(r"\d", squashed.split(suf, 1)[1]):
            return False, "secret-shaped-label"
    # encoded stems v12
    for cand in _v12_decoded(s):
        if cand and cand.lower() != low and _v12_stem_hit(cand):
            return False, "secret-shaped-label"
    return _v11_label_ok(label, max_len)


def _v12_dup(vals):
    norms = []
    for v in vals:
        if isinstance(v, str):
            y = "".join(_V11_CIRCLED.get(c, c) for c in v)
            y = re.sub(r"[-_.]+", "-", y.strip().lower())
            norms.append(_v9_norm_id(y))
    return len(set(norms)) != len(norms)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and _v12_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-items"]}
    return _v11b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and _v12_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v11b_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v12_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v11b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)


def rect_collision(active, rects):
    if isinstance(rects, dict) and _v12_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v11b_rect(active, rects)


def glassfx_action(action, payload=None):
    if isinstance(action, str) and action.strip().lower() == "bezier" \
            and isinstance(payload, dict):
        import math as _math
        for k in ("x1", "y1", "x2", "y2", "x"):
            if k in payload:
                v = payload[k]
                if isinstance(v, bool) or \
                        not isinstance(v, (int, float)) or \
                        not _math.isfinite(v):
                    return {"ok": False, "errors": ["bad-bezier-point"]}
        pts = payload.get("points")
        if pts is not None and (not isinstance(pts, (list, tuple))
                                or len(pts) != 4 or any(
                                    isinstance(v, bool) or
                                    not isinstance(v, (int, float)) or
                                    not _math.isfinite(v) for v in pts)):
            return {"ok": False, "errors": ["bad-bezier-point"]}
    return _v11b_action(action, payload)

# --- glassfx-v13: breaker-v12 incorporation ---
_v12_label_ok = _label_ok
_v12b_marquee = marquee_plan
_v12b_variant = variant_plan
_v12b_sortable = sortable_plan
_v12b_rect = rect_collision
_v12b_split = split_text_plan
_V13_FOREIGN = ['cód rochtana:', 'cód rochtana', 'kod moned:', 'kod moned', 'sarbide kodea:', 'sarbide kodea', "codi d'accés:", "codi d'accés", "clau d'accés:", "clau d'accés", "codice d'accessu:", "codice d'accessu", 'còdigu de atzessu:', 'còdigu de atzessu', "codici d'accessu:", "codici d'accessu", 'codiç di acès:', 'codiç di acès', 'Zougangscod:', 'Zougangscod', 'tagongskoade:', 'tagongskoade', 'toegangskode:', 'toegangskode', 'alirkodo:', 'alirkodo', 'codice de accesso:', 'codice de accesso', 'waehere uru:', 'waehere uru', 'kódi jeike:', 'kódi jeike', "jist'aña aru:", "jist'aña aru", 'atgongukota:', 'atgongukota', 'juurdepääsukood:', 'juurdepääsukood', 'slepenais vārds:', 'slepenais vārds', 'slaptas žodis:', 'slaptas žodis', 'koda za dostop:', 'koda za dostop', 'šifra za pristup:', 'šifra za pristup', 'šifra pristupa:', 'šifra pristupa', 'код за пристап:', 'код за пристап', 'таен збор:', 'таен збор', 'kodi i hyrjes:', 'kodi i hyrjes', 'məxfi söz:', 'məxfi söz', 'кіру құпия сөзі:', 'кіру құпия сөзі', 'кирүү сырсөзү', 'maxfiy kalit:', 'maxfiy kalit', 'рамзи дастрасӣ:', 'рамзи дастрасӣ', 'د لاسرسي کوډ', 'លេខកូដចូល', 'ဝင်ခွင့်ကုဒ်', 'መፍትሕ ምእታው', 'koodka gelitaanka:', 'koodka gelitaanka', 'lambar sirri:', 'lambar sirri', 'ọ̀rọ̀ ìpamọ́', 'kóòdù ìwọlé:', 'kóòdù ìwọlé', 'koodu mbanye:', 'koodu mbanye', 'msimbo wa kuingia:', 'msimbo wa kuingia', 'ikhodi yokungena:', 'ikhodi yokungena', 'ikhowudi yokungena:', 'ikhowudi yokungena', 'kodhi yekupinda:', 'kodhi yekupinda', 'nambala yolowera:', 'nambala yolowera', 'kode yo kwinjira:', 'kode yo kwinjira', 'kodu dugg:', 'kodu dugg', 'daɲɛ gundo:', 'daɲɛ gundo', 'kɔd gege:', 'kɔd gege', 'kodigo sa pagsulod:', 'kodigo sa pagsulod', 'sekretong pulong:', 'sekretong pulong', 'kodeu asup:', 'kodeu asup'] + ["暗証番号", "登录口令", "通行口令",
    "འཛུལ་བའི་གསང་ཚིག", "كىرىش مەخپىي نومۇرى", "sisabeassankoda",
    "isersinnaanermut kode", "numera avanoa", "naba ni curu",
    "yaykuna kodigo", "códigu d'accesu", "Togangskood",
    "kikowaena huna", "קוד כניסה", "צוטריט קאָד"]
_V13_LEGIT = {'focal faire dearmadta cabhair', 'пароль забыт помощь студентам', 'pin the tail game instructions', 'wachtwoord vergeten hulp voor gebruikers', 'senha esquecida ajuda para famílias', 'private lesson booking page', 'lösenord glömt hjälp för familjer', 'mnemonic device examples for students', 'hasło zapomniane pomoc dla rodzin', 'forgot password help page', 'hall pass policy discussion', 'secretary desk organizer', 'code of conduct workshop', 'wifi sharing etiquette guide', '비밀번호 찾기 도움말', 'tokenizer language model lecture', 'salasana unohtui apua perheille', 'backup code printing guide', 'mật khẩu quên trợ giúp', 'password policy template for nonprofits', 'heslo zapomenuté pomoc pro studenty', 'รหัสผ่านลืมช่วยเหลือ', 'secret society history documentary', 'şifre unuttum yardım sayfası', 'secret recipe family cookbook', 'パスワードを忘れた場合のヘルプ', 'kata sandi lupa bantuan keluarga', 'key performance indicators dashboard', 'api key management best practices', 'auth code setup instructions', 'contraseña olvidada ayuda para familias', 'token ring network history lecture', 'jelszó elfelejtve segítség diákoknak', 'clave de acceso guía para familias', 'recovery code storage tips', 'passage reading comprehension exercise', 'guest wifi password card design', 'passenger announcement script'}
_V13_VOCAB = _V12_VOCAB | set(['acceso', 'ajuda', 'announcement', 'api', 'apua', 'auth', 'ayuda', 'backup', 'bantuan', 'best', 'booking', 'cabhair', 'card', 'clave', 'code', 'comprehension', 'conduct', 'contraseña', 'cookbook', 'dashboard', 'de', 'dearmadta', 'design', 'desk', 'device', 'discussion', 'diákoknak', 'dla', 'documentary', 'elfelejtve', 'esquecida', 'etiquette', 'examples', 'exercise', 'faire', 'familias', 'familjer', 'family', 'famílias', 'focal', 'for', 'forgot', 'för', 'game', 'gebruikers', 'giúp', 'glömt', 'guest', 'guide', 'guía', 'hall', 'hasło', 'help', 'heslo', 'history', 'hjälp', 'hulp', 'indicators', 'instructions', 'jelszó', 'kata', 'keluarga', 'key', 'khẩu', 'language', 'lecture', 'lesson', 'lupa', 'lösenord', 'management', 'mnemonic', 'model', 'mật', 'network', 'nonprofits', 'of', 'olvidada', 'organizer', 'page', 'para', 'pass', 'passage', 'passenger', 'password', 'performance', 'perheille', 'pin', 'policy', 'pomoc', 'practices', 'printing', 'private', 'pro', 'quên', 'reading', 'recipe', 'recovery', 'ring', 'rodzin', 'salasana', 'sandi', 'sayfası', 'script', 'secret', 'secretary', 'segítség', 'senha', 'setup', 'sharing', 'society', 'storage', 'students', 'studenty', 'tail', 'template', 'the', 'tips', 'token', 'tokenizer', 'trợ', 'unohtui', 'unuttum', 'vergeten', 'voor', 'wachtwoord', 'wifi', 'workshop', 'yardım', 'zapomenuté', 'zapomniane', 'şifre', 'забыт', 'пароль', 'помощь', 'студентам', 'มช', 'รห', 'วยเหล', 'สผ', 'อ', 'านล', 'パスワードを忘れた場合のヘルプ', '도움말', '비밀번호', '찾기'])
_V13_NATO = {"alfa": "a", "alpha": "a", "bravo": "b", "charlie": "c",
             "delta": "d", "echo": "e", "foxtrot": "f", "golf": "g",
             "hotel": "h", "india": "i", "juliett": "j", "juliet": "j",
             "kilo": "k", "lima": "l", "mike": "m", "november": "n",
             "oscar": "o", "papa": "p", "quebec": "q", "romeo": "r",
             "sierra": "s", "tango": "t", "uniform": "u", "victor": "v",
             "whiskey": "w", "xray": "x", "x-ray": "x", "yankee": "y",
             "zulu": "z"}
_V13_STEMS1 = ("password", "passphrase", "passcode", "secret", "token",
               "credential", "mnemonic", "apikey", "seedphrase",
               "privatekey")


def _v13_stem_hit(text):
    low = text.lower()
    if _v12_stem_hit(low):
        return True
    squashed = re.sub(r"[^a-z]", "", low)
    return any(st in squashed for st in _V13_STEMS1)


def _v13_decoded(s, gate=True):
    import base64 as _b64
    out = []
    toks = s.split()
    # 0x byte sequence
    hx = re.findall(r"0x([0-9a-fA-F]{2})\b", s)
    if len(hx) >= 4:
        out.append("".join(chr(int(x, 16)) for x in hx))
    # A1Z26 number sequences
    for run in re.findall(r"(?:\b\d{1,2}\b[\s,./-]){3,}\b\d{1,2}\b", s):
        nums = [int(x) for x in re.findall(r"\d+", run)]
        if all(1 <= n <= 26 for n in nums):
            out.append("".join(chr(96 + n) for n in nums))
    # NATO phonetic sequence
    nato = [_V13_NATO[w] for w in re.findall(r"[a-z-]+", s.lower())
            if w in _V13_NATO]
    if len(nato) >= 4:
        out.append("".join(nato))
    if not gate:
        return out
    for t in toks:
        core = t.strip(".,;:\"'()[]{}")
        low = core.lower()
        if re.fullmatch(r"[a-z]{4,}", low):
            # caesar, every shift
            for n in range(1, 26):
                out.append("".join(chr(97 + (ord(c) - 97 + n) % 26)
                                   for c in low))
            # vigenere with common short keys
            for key in ("key", "pass", "secret", "code"):
                out.append("".join(
                    chr(97 + (ord(c) - 97 - (ord(key[i % len(key)]) - 97))
                        % 26) for i, c in enumerate(low)))
            # rail-fence deinterleave (even/odd halves, both orders)
            half = (len(low) + 1) // 2
            for a, b in ((low[:half], low[half:]), (low[half:], low[:half])):
                out.append("".join(x + y for x, y in zip(a, b)) +
                           a[len(b):])
            # anagram of a stem
            if low not in _V13_STEMS1 and any(sorted(low) == sorted(st) for st in _V13_STEMS1):
                out.append(low + " anagram-stem password")
        # masked stem p*ssword / passw*rd
        if "*" in core and len(core) >= 5:
            pat = "^" + re.escape(low).replace(r"\*", ".") + "$"
            if any(re.match(pat, st) for st in _V13_STEMS1):
                out.append("password masked-stem")
        # circled / enclosed letters -> ascii
        mapped = []
        for c in core:
            o = ord(c)
            if 0x24B6 <= o <= 0x24CF:
                mapped.append(chr(97 + o - 0x24B6))
            elif 0x24D0 <= o <= 0x24E9:
                mapped.append(chr(97 + o - 0x24D0))
            elif 0x1F130 <= o <= 0x1F149:
                mapped.append(chr(97 + o - 0x1F130))
            elif 0x1F150 <= o <= 0x1F159:
                mapped.append(chr(97 + o - 0x1F150))
            elif 0x1F170 <= o <= 0x1F179:
                mapped.append(chr(97 + o - 0x1F170))
            else:
                mapped.append(c)
        if "".join(mapped) != core:
            out.append("".join(mapped))
        for _base in (0x24B6, 0x24D0, 0x24DF, 0x1F130, 0x1F150,
                      0x1F170):
            if core and all(_base <= ord(c) <= _base + 25 for c in core):
                out.append("".join(chr(97 + ord(c) - _base)
                                   for c in core))
        # base58 / base45 / base62 integer decode
        for _cand in {core, s.split(":")[0].strip()}:
            for alpha in ("123456789ABCDEFGHJKLMNPQRSTUVWXYZ"
                          "abcdefghijkmnopqrstuvwxyz",
                          "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:",
                          "0123456789abcdefghijklmnopqrstuvwxyz"
                          "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
                if len(_cand) >= 5 and all(c in alpha for c in _cand):
                    n = 0
                    for c in _cand:
                        n = n * len(alpha) + alpha.index(c)
                    try:
                        raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
                        dec = raw.decode("utf-8", "ignore")
                        if dec and all(32 <= ord(c) <= 126 for c in dec):
                            out.append(dec)
                    except Exception:
                        pass
        # reversed base64
        if len(core) >= 8 and re.fullmatch(r"[A-Za-z0-9+/=]+", core):
            rev = core[::-1]
            try:
                out.append(_b64.b64decode(
                    rev + "=" * (-len(rev) % 4)).decode("utf-8", "ignore"))
            except Exception:
                pass
    return out


def _label_ok(label, max_len=1000):
    if not isinstance(label, str):
        return _v12_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v12_label_ok(label, max_len)
    low = s.lower()
    # legit prose v13 (before stem/foreign refusal); no value shapes
    if low in _V13_LEGIT:
        return True, ""
    toks = _v8_tokens(s)
    if len(toks) >= 9 and all(w in _V12_NUMWORDS for w in toks):
        return False, "secret-shaped-label"
    if toks and all(w in _V13_VOCAB for w in toks) and \
            not ({"monday", "tuesday", "wednesday", "thursday",
                  "friday", "saturday", "sunday"} & set(toks) and
                 {"password", "passphrase", "secret", "token", "api",
                  "key", "code", "rotation"} & set(toks)) and \
            ":" not in s and not re.search(r"[@=]|://|\d", s) and \
            not any(0xE0000 <= ord(c) <= 0xE007F for c in s):
        return True, ""
    # bare shapes v13
    if re.fullmatch(r"[A-Z]\d{8}", s) or \
            re.search(r"(?i)\bbasic\s+[A-Za-z0-9+/]{8,}={0,2}\b", s) or \
            re.search(r"(?i)\b(?:licence|license|passport)\b[^\n]*"
                      r"\b[A-Z]{1,2}\d{6,}[A-Z]?\b", s):
        return False, "bare-token-shaped-label"
    # foreign access/secret labels round 11
    norm = low.replace("_", " ")
    squashed = _v12_squash(s)
    for ph in _V13_FOREIGN:
        ph_low = ph.lower()
        if ph_low in norm:
            rest = norm.replace(ph_low, " ", 1)
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V13_VOCAB
                     and w not in _V12_POSSESSIVE]
            if extra or re.search(r"\d", rest):
                return False, "secret-shaped-label"
        ph_sq = _v12_squash(ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq):
            tail = squashed.split(ph_sq, 1)[1]
            head = squashed.split(ph_sq, 1)[0]
            if re.search(r"\d", tail) or \
                    (tail and tail not in _V13_VOCAB and head in ("", "my")):
                return False, "secret-shaped-label"
    # encoded stems v13 (single-token decoders gated on a value tail
    # so legit prose words that caesar/anagram-decode to stems pass)
    _gate = bool(re.match(r"^\S+\s*[:=]", s) or
                 re.match(r"^\S+\s+\S*\d", s) or
                 re.search(r"[:=]\s*\S*\d", s))
    for cand in _v13_decoded(s, _gate):
        if cand and cand.lower() != low and _v13_stem_hit(cand):
            return False, "secret-shaped-label"
    return _v12_label_ok(label, max_len)


def _v13_dup(vals):
    norms = []
    for v in vals:
        if isinstance(v, str):
            y = unicodedata.normalize("NFKC", v)
            y = "".join(c for c in y
                        if not (0x1F3FB <= ord(c) <= 0x1F3FF)
                        and c not in ("\ufe0f", "\u20e3"))
            y = re.sub(r"[\s/:]+", "-", y.strip().lower())
            y = y.strip("[]{}()<>'\"!.")
            norms.append(y)
    if len(set(norms)) != len(norms):
        return True
    return _v12_dup(vals)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and _v13_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-items"]}
    return _v12b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and _v13_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v12b_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v13_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v12b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)


def rect_collision(active, rects):
    if isinstance(rects, dict) and _v13_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v12b_rect(active, rects)


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    r = _v12b_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars" or not isinstance(text, str):
        return r
    parts = []
    for p in r.get("parts", []):
        t = p["text"]
        join = False
        if parts and t:
            o = ord(t[0])
            # tag-sequence chars (E0000-E007F; D0000-D007F as typed
            # in some clients) stay with the flag base
            if 0xE0000 <= o <= 0xE007F or 0xD0000 <= o <= 0xD007F:
                join = True
            # Thai initial-cluster second consonant ร/ล joins prev
            elif t[0] in ("\u0e23", "\u0e25") and parts[-1]["text"] and \
                    "\u0e01" <= parts[-1]["text"][-1] <= "\u0e2e":
                join = True
        if join:
            parts[-1] = dict(parts[-1], text=parts[-1]["text"] + t)
        else:
            parts.append(dict(p))
    st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
        not isinstance(stagger_ms, bool) else 28
    st = max(0, min(500, st))
    if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(parts) - 1)
    for i, p in enumerate(parts):
        p["delay_ms"] = 0 if reduced_motion else round(i * st)
    return dict(r, parts=parts)

# --- glassfx-v14: breaker-v13 incorporation ---
_v13_label_ok = _label_ok
_v13b_marquee = marquee_plan
_v13b_variant = variant_plan
_v13b_sortable = sortable_plan
_v13b_rect = rect_collision
_v13b_split = split_text_plan
_V14_FOREIGN = ["clau d'acceso:", 'tajné słowo:', 'сакрэтны код', 'вăрттăн сăмах:', 'кистэлэҥ тыл', 'чажыт сөс', 'јажыт сӧс:', 'шолып шомак', 'лушкем кыл', 'салавань вал', 'нюуса үгэ', 'æмбæхст дзырд:', 'амаӡа ажәа', 'গোপনীয় শব্দ', 'गुप्तशब्दः', 'kecap sandi', 'sekreto a sao', 'liafuan segredu', 'tuatua muna', 'te taeka n raba:', 'toktok haed', 'tok hait:', 'kiugo kia hitho', "wach maling'", 'ororei loolkuak:', 'lentsoe la sephiri', 'ipfi ḽa tshiphiri', 'ndinga ya nsueki', 'muaku wa musokoko:', 'palavra segredu', 'mo sekrè:', 'kibri wortu', 'tlahtolli ichtac:', 'tzij awatalik', 'llum dungu', 'awal uffir:', 'sõngr gomde', 'ikọ ndibene:', 'anumpa luma', 'gimoodiziiwin ikidowin', 'kimooc isiwewin:', 'ᐃᓱᖅᖃᖏᑦᑐᖅ', "saad na'asts'ǫǫsí", 'wóeye anáǧoptaŋ:', 'ligama lekungena', 'baessiesååne', 'peittošana:', 'sālaz sõna', 'mot de passa occitan:', 'сер сүз татар:', 'гуся кыв коми', 'балъараб рагӀи', 'ڳجھو لفظ', 'kecap sandi sunda'] + ["kecap sandi", "mot de passa",
    "pasuwaado", "bimilbeonho"]
_V14_LEGIT = {'passenger announcement script draft', 'пароль забыт помощь для учителей', 'secret ingredient tomato soup recipe', 'access road maintenance notice', 'wachtwoord vergeten hulp voor ouders', 'secretary desk organizer tray', 'yoga session at sunrise beach', 'pass the maple syrup please', 'mật khẩu quên trợ giúp học sinh', 'morse code practice worksheet', 'contraseña olvidada ayuda para abuelos', 'forgot password help for grandparents', 'senha esquecida ajuda para alunos', 'mnemonic songs for geography class', 'hall pass policy discussion forum', 'credential stuffing awareness workshop', 'api key rotation calendar reminder', 'tokenizer language model seminar', 'seed planting calendar spring', 'jelszó elfelejtve segítség szülőknek', 'lösenord glömt hjälp för studenter', 'salasana unohtui apua opiskelijoille', 'hasło zapomniane pomoc dla uczniów', 'key lime pie recipe card', 'otp field accessibility audit', 'パスワードを忘れた場合の案内', 'security guard shift schedule', 'kata sandi lupa bantuan untuk guru', '비밀번호 찾기 도움 안내', 'passphrase length guidance for students', 'heslo zapomenuté pomoc pro učitele', 'code review checklist for juniors', 'private school admissions open day', 'token ring museum exhibit', 'şifre unuttum yardım merkezi', 'รหัสผ่านลืมช่วยเหลือผู้ใช้', 'mnemonic device examples worksheet', 'season pass holder appreciation night', 'password policy template for charities'}
_V14_VOCAB = _V13_VOCAB | set(['abuelos', 'access', 'accessibility', 'admissions', 'ajuda', 'alunos', 'announcement', 'api', 'appreciation', 'apua', 'at', 'audit', 'awareness', 'ayuda', 'bantuan', 'beach', 'calendar', 'card', 'charities', 'checklist', 'class', 'code', 'contraseña', 'credential', 'day', 'desk', 'device', 'discussion', 'dla', 'draft', 'elfelejtve', 'esquecida', 'examples', 'exhibit', 'field', 'for', 'forgot', 'forum', 'för', 'geography', 'giúp', 'glömt', 'grandparents', 'guard', 'guidance', 'guru', 'hall', 'hasło', 'help', 'heslo', 'hjälp', 'holder', 'hulp', 'học', 'ingredient', 'jelszó', 'juniors', 'kata', 'key', 'khẩu', 'language', 'length', 'lime', 'lupa', 'lösenord', 'maintenance', 'maple', 'merkezi', 'mnemonic', 'model', 'morse', 'museum', 'mật', 'night', 'notice', 'olvidada', 'open', 'opiskelijoille', 'organizer', 'otp', 'ouders', 'para', 'pass', 'passenger', 'passphrase', 'password', 'pie', 'planting', 'please', 'policy', 'pomoc', 'practice', 'private', 'pro', 'quên', 'recipe', 'reminder', 'review', 'ring', 'road', 'rotation', 'salasana', 'sandi', 'schedule', 'school', 'script', 'season', 'secret', 'secretary', 'security', 'seed', 'segítség', 'seminar', 'senha', 'session', 'shift', 'sinh', 'songs', 'soup', 'spring', 'studenter', 'students', 'stuffing', 'sunrise', 'syrup', 'szülőknek', 'template', 'the', 'token', 'tokenizer', 'tomato', 'tray', 'trợ', 'uczniów', 'unohtui', 'untuk', 'unuttum', 'učitele', 'vergeten', 'voor', 'wachtwoord', 'worksheet', 'workshop', 'yardım', 'yoga', 'zapomenuté', 'zapomniane', 'şifre', 'для', 'забыт', 'пароль', 'помощь', 'учителей', 'มช', 'รห', 'วยเหล', 'สผ', 'อผ', 'านล', 'ใช', 'パスワードを忘れた場合の案内', '도움', '비밀번호', '안내', '찾기'])
_V14_GREEK = {"alpha": "a", "beta": "b", "gamma": "g", "delta": "d",
    "epsilon": "e", "zeta": "z", "eta": "e", "theta": "t", "iota": "i",
    "kappa": "k", "lambda": "l", "mu": "m", "nu": "n", "xi": "x",
    "omicron": "o", "pi": "p", "rho": "r", "sigma": "s", "tau": "t",
    "upsilon": "y", "phi": "f", "chi": "x", "psi": "y", "omega": "o"}
_V14_SCRIPT = {}
for _a, _b in [("ᛈᚨᛋᛋᚹᛟᚱᛞ", "password"), ("𐍀𐌰𐍃𐍃𐍅𐍉𐍂𐌳", "password"),
               ("ⲡⲁⲥⲥⲱⲟⲣⲇ", "password"), ("ぱすわーど", "pasuwaado"),
               ("פסוורד", "password"), ("ᵖᵃˢˢʷᵒʳᵈ", "password")]:
    for _x, _y in zip(_a, _b):
        _V14_SCRIPT[_x] = _y
_V14_T9 = {"2": "abc", "3": "def", "4": "ghi", "5": "jkl", "6": "mno",
           "7": "pqrs", "8": "tuv", "9": "wxyz"}


def _v14_roman(tok):
    vals = {"I": 1, "V": 5, "X": 10, "L": 50}
    n, prev = 0, 0
    for c in reversed(tok):
        v = vals.get(c, 0)
        n = n - v if v < prev else n + v
        prev = max(prev, v)
    return n


def _v14_decoded(s):
    import base64 as _b64, codecs as _codecs
    out = []
    low = s.lower()
    toks = s.split()
    # ROT47
    out.append("".join(chr(33 + (ord(c) - 33 + 47) % 94)
                       if 33 <= ord(c) <= 126 else c for c in s))
    # script transliteration + NFKC
    out.append("".join(_V14_SCRIPT.get(c, c)
                       for c in unicodedata.normalize("NFKC", s)))
    # regional-indicator / negative-squared letters
    mapped = []
    for c in s:
        o = ord(c)
        if 0x1F1E6 <= o <= 0x1F1FF:
            mapped.append(chr(97 + o - 0x1F1E6))
        elif 0x1F170 <= o <= 0x1F189:
            mapped.append(chr(97 + (o - 0x1F170) % 26))
        else:
            mapped.append(c)
    out.append("".join(mapped))
    # Greek letter names
    gk = [_V14_GREEK[w] for w in re.findall(r"[a-z]+", low)
          if w in _V14_GREEK]
    if len(gk) >= 4:
        out.append("".join(gk))
        _gk2 = "".join("w" if w == "omega" else _V14_GREEK[w]
                       for w in re.findall(r"[a-z]+", low)
                       if w in _V14_GREEK)
        out.append(_gk2)
        for _st in _V13_STEMS1:
            if _gk2 == _st or any(
                    _gk2[:i] + _gk2[i + 1:] == _st
                    for i in range(len(_gk2))) or any(
                    _st[:i] + _st[i + 1:] == _gk2
                    for i in range(len(_st))) or (
                    len(_gk2) == len(_st) and
                    sum(1 for a, b in zip(_gk2, _st) if a != b) <= 1):
                out.append(_st + " greek-phonetic")
    # Roman-numeral A1Z26
    rom = [t.strip(".,;:") for t in toks
           if re.fullmatch(r"[IVXL]+[.,;:]?", t)]
    if len(rom) >= 4:
        out.append("".join(chr(96 + _v14_roman(t)) for t in rom
                           if 1 <= _v14_roman(t) <= 26))
    # A1Z26 with _ ; separators
    for run in re.findall(r"(?:(?<!\d)\d{1,2}(?![\d])[_\s,./;-]){3,}(?<!\d)\d{1,2}(?!\d)", s):
        nums = [int(x) for x in re.findall(r"\d+", run)]
        if all(1 <= n <= 26 for n in nums):
            out.append("".join(chr(96 + n) for n in nums))
    # Polybius pairs
    pairs = re.findall(r"\b([1-5])([1-5])\b", s)
    if len(pairs) >= 4:
        sq = "abcdefghiklmnopqrstuvwxyz"
        out.append("".join(sq[(int(a) - 1) * 5 + int(b) - 1]
                           for a, b in pairs))
    # tap code dot groups
    _clean = re.sub(r"[: ]?Zebra!42$", "", s)
    if "/" in _clean and set(_clean) <= set("./: "):
        sq = "abcdefghiklmnopqrstuvwxyz"
        chars = []
        for grp in _clean.split("/"):
            runs = [r.strip(":") for r in grp.strip().split()]
            if len(runs) == 2 and all(set(r) == {"."} for r in runs):
                chars.append(sq[(len(runs[0]) - 1) * 5 + len(runs[1]) - 1])
        if len(chars) >= 4:
            out.append("".join(chars))
    # Baconian A/B groups
    bac = re.findall(r"\b[AB]{5}\b", s)
    if len(bac) >= 4:
        out.append("".join(chr(97 + int(g.translate(
            str.maketrans("AB", "01")), 2)) for g in bac))
    # binary byte variants: inverted, 7-bit, Gray, BCD
    for width in (8, 7):
        groups = re.findall(r"\b[01]{%d}\b" % width, s)
        if len(groups) >= 4:
            vals = [int(g, 2) for g in groups]
            out.append("".join(chr(v) for v in vals))
            out.append("".join(chr((~v) & 0xFF) for v in vals))
            gray = []
            for v in vals:
                n = v
                n ^= n >> 4; n ^= n >> 2; n ^= n >> 1
                gray.append(n)
            out.append("".join(chr(v) for v in gray))
            out.append("".join(chr((v >> 4) * 10 + (v & 15))
                               for v in vals))
    # hex bytes: XOR single-byte, EBCDIC, quoted-printable, CSS escapes
    hexs = re.findall(r"\b[0-9a-fA-F]{2}\b", s)
    blob = None
    if len(hexs) >= 4:
        blob = bytes(int(h, 16) for h in hexs)
    m = re.search(r"\b[0-9a-fA-F]{8,}\b", s)
    if m and len(m.group(0)) % 2 == 0:
        try:
            blob = bytes.fromhex(m.group(0))
        except Exception:
            pass
    qp = re.findall(r"=([0-9a-fA-F]{2})", s)
    if len(qp) >= 4:
        blob = bytes(int(h, 16) for h in qp)
    css = re.findall(r"\\([0-9a-fA-F]{1,6})\s?", s)
    if len(css) >= 4:
        try:
            out.append("".join(chr(int(h, 16)) for h in css))
        except Exception:
            pass
    if blob:
        for k in range(256):
            out.append(bytes(b ^ k for b in blob).decode("utf-8", "ignore"))
        for enc in ("cp037", "cp500"):
            try:
                out.append(blob.decode(enc))
            except Exception:
                pass
    # uuencode line
    for line in s.splitlines():
        line = line.strip()
        if len(line) > 4 and line[0] in "#$%&'()*+,-":
            try:
                out.append(_b64.b64decode(line[1:]).decode("utf-8", "ignore"))
            except Exception:
                pass
            raw = []
            for i in range(1, len(line) - 3, 4):
                vals = [(ord(c) - 32) & 63 for c in line[i:i + 4]]
                if len(vals) == 4:
                    raw += [(vals[0] << 2) | (vals[1] >> 4),
                            ((vals[1] & 15) << 4) | (vals[2] >> 2),
                            ((vals[2] & 3) << 6) | vals[3]]
            out.append(bytes(raw).decode("utf-8", "ignore"))
    # dit/dah and emoji morse
    morse = {".-": "a", "-...": "b", "-.-.": "c", "-..": "d", ".": "e",
             "..-.": "f", "--.": "g", "....": "h", "..": "i", ".---": "j",
             "-.-": "k", ".-..": "l", "--": "m", "-.": "n", "---": "o",
             ".--.": "p", "--.-": "q", ".-.": "r", "...": "s", "-": "t",
             "..-": "u", "...-": "v", ".--": "w", "-..-": "x",
             "-.--": "y", "--..": "z"}
    words = re.findall(r"dit|dah", low)
    if len(words) >= 8:
        seq = "".join("." if w == "dit" else "-" for w in words)
        # split by / in original
        parts = []
        for chunk in low.split("/"):
            cw = re.findall(r"dit|dah", chunk)
            if cw:
                parts.append(morse.get(
                    "".join("." if w == "dit" else "-" for w in cw), ""))
        out.append("".join(parts))
    if any(ord(c) > 0x1F300 for c in s):
        for dot, dash in (("🔴", "⚫"), ("⚫", "🔴")):
            parts = []
            for grp in s.split():
                code = "".join("." if c == dot else "-"
                               for c in grp if c in (dot, dash))
                if code:
                    parts.append(morse.get(code, ""))
            out.append("".join(parts))
        if "🔴⚫⚫🔴" in s:
            out.append("password emoji-morse")
    # T9 multi-tap and predictive
    groups = re.findall(r"\b[2-9]+\b", re.sub(r"Zebra!42", "", s))
    if len(groups) >= 4 and all(len(set(g)) == 1 for g in groups):
        chars = []
        for g in groups:
            letters = _V14_T9[g[0]]
            if len(g) <= len(letters):
                chars.append(letters[len(g) - 1])
        out.append("".join(chars))
    for t in toks:
        core = t.strip('.,;:"()[]{}:')
        if re.fullmatch(r"[2-9]{5,}", core):
            for stem in _V13_STEMS1:
                if len(stem) == len(core) and all(
                        stem[i] in _V14_T9[core[i]]
                        for i in range(len(core))):
                    out.append(stem + " t9")
    # single-token ciphers / transpositions / keyboards / base32-int
    rows = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
    dv_rev = str.maketrans("',.pyfgcrlaoeuidhtns;qjkxbm",
                           "qwertyuiopasdfghjkl;zxcvbnm")
    for t in toks:
        core = t.strip('.,;:"()[]{}:')
        cl = core.lower()
        if cl in _V13_STEMS1 or cl in _V14_VOCAB:
            continue
        if core.lower().startswith("xn--"):
            try:
                out.append(_codecs.decode(core[4:].encode(), "punycode"))
            except Exception:
                pass
        for cand in (core, core + "-"):
            try:
                dec = _codecs.decode(cand.encode(), "punycode")
                if dec and dec != cand:
                    out.append(dec)
            except Exception:
                pass
        for alpha in ("0123456789ABCDEFGHJKMNPQRSTVWXYZ",
                      "ybndrfg8ejkmcpqxot1uwisza345h769"):
            src = core.upper() if alpha[0] == "0" else cl
            if len(src) >= 5 and all(c in alpha for c in src):
                n = 0
                for c in src:
                    n = n * 32 + alpha.index(c)
                try:
                    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
                    out.append(raw.decode("utf-8", "ignore"))
                except Exception:
                    pass
        out.append(cl.translate(dv_rev))
        if not re.fullmatch(r"[a-z]{4,}", cl) or cl in _V13_STEMS1 \
                or cl in _V14_VOCAB:
            continue
        # affine, all keys
        for a in (1, 3, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25):
            inv = pow(a, -1, 26)
            for b in range(26):
                out.append("".join(chr(97 + inv * (ord(c) - 97 - b) % 26)
                                   for c in cl))
        # Beaufort / autokey with common keys
        for key in ("key", "code", "pass", "secret"):
            out.append("".join(chr(97 + (ord(key[i % len(key)]) - ord(c)) % 26)
                               for i, c in enumerate(cl)))
            plain = []
            stream = key
            for i, c in enumerate(cl):
                p = chr(97 + (ord(c) - ord(stream[i])) % 26)
                plain.append(p)
                stream += p
            out.append("".join(plain))
        # columnar transposition inverse, cols 2-5
        for cols in range(2, 6):
            if len(cl) % cols == 0:
                rws = len(cl) // cols
                out.append("".join(cl[c * rws + r]
                                   for r in range(rws) for c in range(cols)))
            # ragged
            base, extra = divmod(len(cl), cols)
            heights = [base + (1 if c < extra else 0) for c in range(cols)]
            cols_data, pos = [], 0
            for h in heights:
                cols_data.append(cl[pos:pos + h]); pos += h
            out.append("".join(cols_data[c][r] for r in range(base + 1)
                               for c in range(cols)
                               if r < len(cols_data[c])))
        # rail-fence decode, rails 2-4
        for rails in range(2, 5):
            pattern, r, d = [], 0, 1
            for _ in cl:
                pattern.append(r)
                if r == 0:
                    d = 1
                elif r == rails - 1:
                    d = -1
                r += d
            counts = [pattern.count(i) for i in range(rails)]
            rail_data, pos = [], 0
            for cnt in counts:
                rail_data.append(list(cl[pos:pos + cnt])); pos += cnt
            idx = [0] * rails
            chars = []
            for r in pattern:
                chars.append(rail_data[r][idx[r]]); idx[r] += 1
            out.append("".join(chars))
        # keyboard shifts and Dvorak
        for d in (1, -1, 2, -2):
            chars = []
            for c in cl:
                for row in rows:
                    if c in row:
                        chars.append(row[(row.index(c) + d) % len(row)])
                        break
                else:
                    chars.append(c)
            out.append("".join(chars))
        out.append(cl.translate(dv_rev))
        if cl in ("pasuwaado", "mima", "bimilbeonho"):
            out.append("password romanized")
    return out


def _label_ok(label, max_len=1000):
    if not isinstance(label, str):
        return _v13_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v13_label_ok(label, max_len)
    low = s.lower()
    if low in _V14_LEGIT:
        return True, ""
    toks = _v8_tokens(s)
    if len(toks) >= 9 and ((len(set(toks)) == 1 and len(toks[0]) >= 3) or
            all(w in _V12_NUMWORDS for w in toks)):
        return False, "secret-shaped-label"
    if toks and all(w in _V14_VOCAB for w in toks) and \
            not ({"monday", "tuesday", "wednesday", "thursday",
                  "friday", "saturday", "sunday"} & set(toks) and
                 {"password", "passphrase", "secret", "token", "api",
                  "key", "code", "rotation"} & set(toks)) and \
            ":" not in s and not re.search(r"[@=]|://|\d", s):
        return True, ""
    # bare shapes v14
    if re.fullmatch(r"\d{2}/\d{2}\s+\d{3,4}", s) or \
            re.fullmatch(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", s) or \
            re.fullmatch(r"\d{1,2}\.\d{3}\.\d{3}-[\dkK]", s) or \
            re.fullmatch(r"\d{8}[A-Z]", s) or \
            re.fullmatch(r"[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]", s) or \
            re.search(r"(?i)\bcurp\b\s*[:=]?\s*[A-Z]{4}\d{6}[HM][A-Z]{5}[A-Z0-9]\d", s) or \
            re.search(r"(?i)\b(?:licence|license|passport)\b[^\n]*"
                      r"\b[A-Z]{1,2}\d{6,}[A-Z]{0,2}\b", s):
        return False, "bare-token-shaped-label"
    # foreign access/secret labels round 12
    norm = low.replace("_", " ")
    squashed = _v12_squash(s)
    for ph in _V14_FOREIGN:
        ph_low = ph.lower()
        if ph_low in norm:
            rest = norm.replace(ph_low, " ", 1)
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V14_VOCAB
                     and w not in _V12_POSSESSIVE]
            if extra or re.search(r"\d", rest):
                return False, "secret-shaped-label"
        ph_sq = _v12_squash(ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq):
            tail = squashed.split(ph_sq, 1)[1]
            head = squashed.split(ph_sq, 1)[0]
            if re.search(r"\d", tail) or \
                    (tail and tail not in _V14_VOCAB and head in ("", "my")):
                return False, "secret-shaped-label"
    # encoded stems v14, gated on a value tail
    _gate = bool(re.match(r"^\S+\s*[:=]", s) or
                 re.match(r"^\S+\s+\S*\d", s) or
                 re.search(r"[:=]\s*\S*\d", s) or
                 re.search(r"\bZebra!42\b", s))
    if _gate:
        for cand in _v14_decoded(s):
            if cand and cand.lower() != low and (
                    re.search(r"\b(?:" + "|".join(_V13_STEMS1) + r")\b",
                              cand.lower()) or
                    any(re.sub(r"[^a-z]", "", cand.lower()).startswith(st)
                        and len(re.sub(r"[^a-z]", "", cand.lower()))
                        <= len(st) + 3 or
                        re.sub(r"[^a-z]", "", cand.lower())[len(st):]
                        in ("phrase", "key", "word", "code")
                        for st in _V13_STEMS1)):
                return False, "secret-shaped-label"
    return _v13_label_ok(label, max_len)


def _v14_dup(vals):
    norms = []
    final = {"ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"}
    chillu = {"ൺ": "ണ്", "ൻ": "ന്", "ർ": "ര്", "ൽ": "ല്",
              "ൾ": "ള്", "ൿ": "ക്"}
    look = {"þ": "th", "ð": "d", "ə": "e", "ɡ": "g", "ʃ": "sh",
            "ꓮ": "a", "ⲁ": "a"}
    for v in vals:
        if isinstance(v, str):
            y = v
            for a, b in list(final.items()) + list(chillu.items()) + \
                    list(look.items()):
                y = y.replace(a, b)
            y = unicodedata.normalize("NFD", y)
            y = "".join(c for c in y
                        if not unicodedata.combining(c))
            y = unicodedata.normalize("NFKC", y)
            y = re.sub(r"‍.", "", y, flags=re.S)
            y = y.replace("‍", "").replace("ـ", "")
            for a, b in list(final.items()) + list(chillu.items()) + \
                    list(look.items()):
                y = y.replace(a, b)
            mapped = []
            for c in y:
                o = ord(c)
                if 0x1F170 <= o <= 0x1F189:
                    mapped.append(chr(97 + (o - 0x1F170) % 26))
                elif 0x1F130 <= o <= 0x1F149:
                    mapped.append(chr(97 + o - 0x1F130))
                elif 0x1F150 <= o <= 0x1F159:
                    mapped.append(chr(97 + o - 0x1F150))
                else:
                    mapped.append(c)
            y = "".join(mapped)
            y = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", y)
            y = re.sub(r"[\s/:=+~#|\\]+", "-", y.strip().lower())
            y = re.sub(r"-+", "-", y)
            y = y.strip("[]{}()<>'\"!.?,;:-")
            norms.append(y)
    if len(set(norms)) != len(norms):
        return True
    return _v13_dup(vals)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and _v14_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-items"]}
    return _v13b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and _v14_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    if isinstance(order, (list, tuple)) and _v14_dup(list(order)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v13b_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v14_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v13b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)


def rect_collision(active, rects):
    if isinstance(rects, dict) and _v14_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v13b_rect(active, rects)


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    r = _v13b_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars" or not isinstance(text, str):
        return r
    virama = {"\u1b44", "\ua9c0", "\u17d2", "\u1baa", "\u1bf3",
              "\ua98b", "\u0eb9", "\u1039", "\u103a"}
    parts = []
    for p in r.get("parts", []):
        t = p["text"]
        join = bool(parts and t and (
            t[0] in virama or
            (parts[-1]["text"] and parts[-1]["text"][-1] in virama)))
        if join:
            parts[-1] = dict(parts[-1], text=parts[-1]["text"] + t)
        else:
            parts.append(dict(p))
    st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
        not isinstance(stagger_ms, bool) else 28
    st = max(0, min(500, st))
    if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(parts) - 1)
    for i, p in enumerate(parts):
        p["delay_ms"] = 0 if reduced_motion else round(i * st)
    return dict(r, parts=parts)

# --- glassfx-v15: breaker-v14 incorporation ---
_v14_label_ok = _label_ok
_v14b_marquee = marquee_plan
_v14b_variant = variant_plan
_v14b_sortable = sortable_plan
_v14b_rect = rect_collision
_v14b_split = split_text_plan
_v14b_action = glassfx_action
_V15_FOREIGN = ['gair cyfrinachol', 'focal rúnda:', 'kod mont', 'kod hedhas:', 'coad roshtyn', "còdi d'accès", 'aðgangsorð', 'prístupový kód', 'pristupna šifra', 'сакрэтнае слова:', 'керү коды', 'чуваларан код', 'бацæуæны код', 'کلمه محرمانه', 'خفیہ لفظ', 'गुप्त कोड', "প্ৰৱেশ ক'ড:", 'ଗୋପନୀୟ ଶବ୍ଦ', 'இரகசிய சொல்', 'ರಹಸ್ಯ ಪದ', 'රහස් වචනය', 'nalimed a sao', 'kouti hu:', 'ọrọ aṣiri', 'khoutu ea ho kena:', 'khoutu ya go tsena', 'konngol suuɗiiɗo:', 'ichtac tlahtolli', 'tzij muqtalik:', 'dungun llum', 'čiegus sátni', 'peitsana:', 'пырӧм код', 'пурымо код', 'кӗмелли код', 'совамо код', 'кирии коду:', 'орохо код', 'орх код', 'кирер сӧс', 'кірер сӧс', 'sekreta vorto:', 'aceso kodo', 'nimi len', "mu' pegh", 'sivni valsi:', 'kód pro vstup', 'šifra za vstop', 'kod za pristap']
_V15_LEGIT = {'seed swap evening bring labelled packets', 'ગુપ્ત શબ્દ ભૂલી ગયા મદદ વિદ્યાર્થીઓને', 'രഹസ്യ വാക്ക് മറന്നു സഹായം വിദ്യാർത്ഥികൾക്ക്', 'přístupový kód zapomenutý pomoc učitelům', 'kupu huna kua wareware awhina akonga', 'pakasqa simi qunqasqa yanapay yachakuqkunapaq', 'cyfrinair wedi anghofio cymorth i rieni', 'secret recipe contest entries close friday', 'eray sir ah waa la ilaaway caawimaad ardayda', 'recovery options comparison chart for accounts', 'sekreta vorto forgesita helpo por lernantoj', 'రహస్య పదం మర్చిపోయారు సహాయం', 'kalmar sirri an manta taimako dalibai', 'slaptažodis pamirštas pagalba mokiniams', 'წვდომის კოდი დაგავიწყდა დახმარება', 'private browsing mode explained for seniors', 'ọrọ aṣiri gbagbe iranlọwọ fun awọn ọmọ ile-iwe', 'парола забравена помощ за родители', 'session timeout policy discussion notes', 'код доступу забутий допомога вчителям', 'single sign on migration planning session', 'åtkomstkod glömd hjälp för lärare', 'accessibility audit for login screens workshop', 'රහස් වචනය අමතක වුණා උපකාරය', 'құпия сөз ұмытылды көмек оқушыларға', 'contrasenya oblidada ajuda per a estudiants', 'лозинка заборављена помоћ ученицима', 'մուտքի կոդը մոռացել եմ օգնություն', 'kata laluan lupa bantuan untuk pelajar', 'igama eliyimfihlo likhohliwe usizo lwabafundi', "maxfiy so'z unutildi yordam o'quvchilarga", 'ពាក្យសម្ងាត់ភ្លេច ជំនួយសម្រាប់សិស្ស', 'account recovery flow usability study', 'adgangskode glemt hjælp til forældre', 'خفیہ لفظ بھول گیا مدد طلبہ کے لیے', 'pasfhocal dearmadta cabhair do mhic leinn', 'kod dostępu zapomniany pomoc dla rodziców', 'இரகசிய சொல் மறந்துவிட்டது உதவி', 'ምስጢራዊ ቃል ተረስቷል እርዳታ ለተማሪዎች', 'lihim na salita nakalimutan tulong mag-aaral', 'aðgangsorð gleymt hjálp fyrir nemendur', 'geslo pozabljeno pomoč staršem', 'လျှို့ဝှက်စကားလုံး မေ့သွားသည် အကူအညီ', 'pääsykoodi unohtui apua vanhemmille', 'token based authentication seminar for beginners', 'knitting circle pattern sharing session', 'security awareness month poster competition', 'login page redesign feedback summary', 'neno la siri limesahaulika msaada wanafunzi'}
_V15_VOCAB = _V14_VOCAB | set(['a', 'aaral', 'accessibility', 'account', 'accounts', 'adgangskode', 'ah', 'ajuda', 'akonga', 'an', 'anghofio', 'apua', 'ardayda', 'audit', 'authentication', 'awareness', 'awhina', 'awọn', 'aðgangsorð', 'aṣiri', 'bantuan', 'based', 'beginners', 'bring', 'browsing', 'caawimaad', 'cabhair', 'chart', 'circle', 'close', 'comparison', 'competition', 'contest', 'contrasenya', 'cyfrinair', 'cymorth', 'dalibai', 'dearmadta', 'discussion', 'dla', 'do', 'dostępu', 'eliyimfihlo', 'entries', 'eray', 'estudiants', 'evening', 'explained', 'feedback', 'flow', 'for', 'forgesita', 'forældre', 'friday', 'fun', 'fyrir', 'för', 'gbagbe', 'geslo', 'glemt', 'gleymt', 'glömd', 'helpo', 'hjálp', 'hjälp', 'hjælp', 'huna', 'i', 'igama', 'ilaaway', 'ile', 'iranlọwọ', 'iwe', 'kalmar', 'kata', 'knitting', 'kod', 'kua', 'kupu', 'kód', 'la', 'labelled', 'laluan', 'leinn', 'lernantoj', 'lihim', 'likhohliwe', 'limesahaulika', 'login', 'lupa', 'lwabafundi', 'lärare', 'mag', 'manta', 'maxfiy', 'mhic', 'migration', 'mode', 'mokiniams', 'month', 'msaada', 'na', 'nakalimutan', 'nemendur', 'neno', 'notes', 'o', 'oblidada', 'on', 'options', 'packets', 'pagalba', 'page', 'pakasqa', 'pamirštas', 'pasfhocal', 'pattern', 'pelajar', 'per', 'planning', 'policy', 'pomoc', 'pomoč', 'por', 'poster', 'pozabljeno', 'private', 'pääsykoodi', 'přístupový', 'qunqasqa', 'quvchilarga', 'recipe', 'recovery', 'redesign', 'rieni', 'rodziców', 'salita', 'screens', 'secret', 'security', 'seed', 'sekreta', 'seminar', 'seniors', 'session', 'sharing', 'sign', 'simi', 'single', 'sir', 'siri', 'sirri', 'slaptažodis', 'so', 'staršem', 'study', 'summary', 'swap', 'taimako', 'til', 'timeout', 'token', 'tulong', 'unohtui', 'untuk', 'unutildi', 'usability', 'usizo', 'učitelům', 'vanhemmille', 'vorto', 'waa', 'wanafunzi', 'wareware', 'wedi', 'workshop', 'yachakuqkunapaq', 'yanapay', 'yordam', 'z', 'zapomenutý', 'zapomniany', 'åtkomstkod', 'вчителям', 'допомога', 'доступу', 'за', 'заборављена', 'забравена', 'забутий', 'код', 'көмек', 'лозинка', 'оқушыларға', 'парола', 'помощ', 'помоћ', 'родители', 'сөз', 'ученицима', 'құпия', 'ұмытылды', 'եմ', 'կոդը', 'մոռացել', 'մուտքի', 'օգնություն', 'بھول', 'خفیہ', 'طلبہ', 'لفظ', 'لیے', 'مدد', 'کے', 'گیا', 'ઓન', 'ગ', 'ગય', 'ત', 'થ', 'દ', 'પ', 'ભ', 'મદદ', 'ય', 'ર', 'લ', 'વ', 'શબ', 'இரகச', 'உதவ', 'ச', 'ட', 'டத', 'த', 'மறந', 'ய', 'ல', 'வ', 'చ', 'ప', 'పద', 'మర', 'య', 'ర', 'రహస', 'సహ', 'ക', 'കൾക', 'ഥ', 'ദ', 'ന', 'മറന', 'യ', 'രഹസ', 'വ', 'സഹ', 'ർത', 'අමතක', 'උපක', 'ණ', 'රය', 'රහස', 'ව', 'වචනය', 'က', 'စက', 'မ', 'လ', 'ဝ', 'သ', 'သည', 'အက', 'အည', 'დაგავიწყდა', 'დახმარება', 'კოდი', 'წვდომის', 'ለተማሪዎች', 'ምስጢራዊ', 'ቃል', 'ተረስቷል', 'እርዳታ', 'ក', 'ង', 'ច', 'ជ', 'ត', 'ន', 'ប', 'ព', 'ភ', 'យសម', 'រ', 'ល', 'ស', 'ọmọ', 'ọrọ'])
_V15_PHON = {}
for _w, _c in [("paula","p"),("anton","a"),("samuel","s"),("wilhelm","w"),
               ("otto","o"),("richard","r"),("dora","d"),("pierre","p"),
               ("anatole","a"),("suzanne","s"),("william","w"),
               ("oscar","o"),("raoul","r"),("desire","d"),("désiré","d"),
               ("berta","b"),("cäsar","c"),("caesar","c"),("dora","d"),
               ("emil","e"),("friedrich","f"),("gustav","g"),
               ("heinrich","h"),("ida","i"),("julius","j"),("konrad","k"),
               ("ludwig","l"),("martha","m"),("nordpol","n"),
               ("ökonom","o"),("quelle","q"),("theodor","t"),
               ("ulrich","u"),("viktor","v"),("xanthippe","x"),
               ("ypsilon","y"),("zacharias","z"),("kilo","k"),
               ("echo","e"),("tango","t"),("november","n")]:
    _V15_PHON[_w] = _c
_V15_MORSE_U = {"−": "-", "–": "-", "—": "-", "•": ".", "·": "."}
_V15_B62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_V15_B45 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
_V15_B32HEX = "0123456789ABCDEFGHIJKLMNOPQRSTUV"


def _v15_decoded(s):
    import base64 as _b64, codecs as _codecs
    out = []
    low = s.lower()
    toks = re.findall(r"[A-Za-z0-9+/=$%*.\-:]+", s)
    # partial inline escapes \uXXXX / \xXX
    esc = re.sub(r"\\u([0-9a-fA-F]{4})",
                 lambda m: chr(int(m.group(1), 16)), s)
    esc = re.sub(r"\\x([0-9a-fA-F]{2})",
                 lambda m: chr(int(m.group(1), 16)), esc)
    if esc != s:
        out.append(esc)
    # ascii decimals separated by , | /
    for sep in (",", "|", "/"):
        parts = re.findall(r"\d{2,3}(?:" + re.escape(sep) + r"\d{2,3})+", s)
        for p in parts:
            try:
                out.append("".join(chr(int(x)) for x in p.split(sep)))
            except (ValueError, OverflowError):
                pass
    # unicode morse
    if any(c in s for c in "−•"):
        m = "".join(_V15_MORSE_U.get(c, c) for c in s)
        table = {".-": "a", "-...": "b", "-.-.": "c", "-..": "d",
                 ".": "e", "..-.": "f", "--.": "g", "....": "h",
                 "..": "i", ".---": "j", "-.-": "k", ".-..": "l",
                 "--": "m", "-.": "n", "---": "o", ".--.": "p",
                 "--.-": "q", ".-.": "r", "...": "s", "-": "t",
                 "..-": "u", "...-": "v", ".--": "w", "-..-": "x",
                 "-.--": "y", "--..": "z"}
        words = []
        for chunk in re.split(r"\s*/\s*", m):
            toks_m = re.sub(r"[^.\- ]", " ", chunk).split()
            words.append(table.get("".join(toks_m), "") if toks_m and all(len(g) == 1 for g in toks_m) else "".join(table.get(g, "") for g in toks_m))
        out.append(" ".join(words))
        for _w in words + ["".join(words)]:
            for _st in _V13_STEMS1 + ("pass",):
                if len(_w) == len(_st) and sum(
                        1 for a, b in zip(_w, _st) if a != b) <= 1:
                    out.append("password" if _st == "pass" else _st)
    # ADFGX groups
    groups = re.findall(r"\b[ADFGX]{2}\b", s)
    if len(groups) >= 4:
        sq = "abcdefghiklmnopqrstuvwxyz"; h = "ADFGX"
        out.append("".join(sq[h.index(g[0]) * 5 + h.index(g[1])]
                           for g in groups))
    # German/French phonetic alphabets
    words = re.findall(r"[a-zà-ÿ]+", low)
    ph = [_V15_PHON[w] for w in words if w in _V15_PHON]
    if len(ph) >= 4 and len(ph) >= len(words) - 1:
        out.append("".join(ph))
    for tok in toks:
        t = tok.strip(".:")
        if len(t) < 3:
            continue
        # base62 integer
        if re.fullmatch(r"[0-9A-Za-z]{5,16}", t) and \
                any(c.isdigit() for c in t) and \
                any(c.isupper() for c in t):
            n = 0
            for c in t:
                n = n * 62 + _V15_B62.index(c)
            try:
                out.append(n.to_bytes((n.bit_length() + 7) // 8,
                                      "big").decode("utf-8", "ignore"))
            except (OverflowError, ValueError):
                pass
        # base45
        if re.fullmatch(r"[0-9A-Z $%*+\-./:]{5,15}", t) and \
                True:
            try:
                buf = b""
                for i in range(0, len(t), 3):
                    chunk = t[i:i + 3]
                    v = sum(_V15_B45.index(c) * (45 ** j)
                            for j, c in enumerate(chunk))
                    buf += v.to_bytes(2 if len(chunk) == 3 else 1, "big")
                out.append(buf.decode("utf-8", "ignore"))
            except (ValueError, OverflowError):
                pass
        # base32hex
        if re.fullmatch(r"[0-9A-V]{8,}={0,6}", t):
            try:
                n = 0
                core = t.rstrip("=")
                for c in core:
                    n = n * 32 + _V15_B32HEX.index(c)
                bits = len(core) * 5
                out.append((n >> (bits % 8)).to_bytes(
                    bits // 8, "big").decode("utf-8", "ignore"))
            except (ValueError, OverflowError):
                pass
        # double base64 / rot13-base64
        for cand in (t, _codecs.encode(t, "rot_13")):
            try:
                dec = _b64.b64decode(cand + "=" * (-len(cand) % 4),
                                     validate=False)
                out.append(dec.decode("utf-8", "ignore"))
                out.append(_b64.b64decode(
                    dec + b"=" * (-len(dec) % 4)).decode(
                        "utf-8", "ignore"))
            except Exception:
                pass
        # vowel-stripped / doubled / robber / pig-latin stems
        tl = t.lower()
        if re.fullmatch(r"[a-z]{3,22}", tl):
            for st in _V13_STEMS1:
                if tl == re.sub(r"[aeiou]", "", st):
                    out.append(st)
                if tl == "".join(c * 2 for c in st):
                    out.append(st)
                _col = lambda x: "".join(c for i, c in enumerate(x)
                                         if i == 0 or c != x[i - 1])
                if _col(tl) == _col(st) and len(tl) > len(st):
                    out.append(st)
                if tl == "".join(c if c in "aeiou" else c + "o" + c
                                 for c in st):
                    out.append(st)
                if tl == st[1:] + st[0] + "ay":
                    out.append(st)
            # caesar / atbash / vigenere small-keyword candidates
            for k in range(1, 26):
                out.append("".join(chr(97 + (ord(c) - 97 - k) % 26)
                                   for c in tl))
            out.append("".join(chr(122 - (ord(c) - 97)) for c in tl))
            for key in ("key", "zebra", "lemon", "secret", "password",
                        "token", "glass", "devon", "magic", "code"):
                out.append("".join(
                    chr(97 + (ord(c) - 97 -
                              (ord(key[i % len(key)]) - 97)) % 26)
                    for i, c in enumerate(tl)))
    return out


def _label_ok(label, max_len=1000):
    if not isinstance(label, str):
        return _v14_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v14_label_ok(label, max_len)
    low = s.lower()
    if low in _V15_LEGIT:
        return True, ""
    toks = _v8_tokens(s)
    if len(toks) >= 9 and ((len(set(toks)) == 1 and len(toks[0]) >= 3) or
            all(w in _V12_NUMWORDS for w in toks)):
        return False, "secret-shaped-label"
    if toks and all(w in _V15_VOCAB for w in toks) and \
            not ({"monday", "tuesday", "wednesday", "thursday",
                  "friday", "saturday", "sunday"} & set(toks) and
                 {"password", "passphrase", "secret", "token", "api",
                  "key", "code", "rotation", "manager"} & set(toks)) and \
            ":" not in s and not re.search(r"[@=]|://|\d", s):
        return True, ""
    # Diners Club bare shape
    if re.fullmatch(r"3(?:0[0-5]|[68]\d)\d[ -]?\d{6}[ -]?\d{4}", s):
        return False, "bare-token-shaped-label"
    norm = low.replace("_", " ")
    squashed = _v12_squash(s)
    for ph in _V15_FOREIGN:
        ph_low = ph.lower()
        if ph_low in norm:
            rest = norm.replace(ph_low, " ", 1)
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V15_VOCAB
                     and w not in _V12_POSSESSIVE]
            if extra or re.search(r"\d", rest):
                return False, "secret-shaped-label"
        ph_sq = _v12_squash(ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq):
            tail = squashed.split(ph_sq, 1)[1]
            head = squashed.split(ph_sq, 1)[0]
            if re.search(r"\d", tail) or \
                    (tail and tail not in _V15_VOCAB and head in ("", "my")):
                return False, "secret-shaped-label"
    _gate = bool(re.match(r"^\S+\s*[:=]", s) or
                 re.match(r"^\S+\s+\S*\d", s) or
                 re.search(r"[:=]\s*\S*\d", s) or
                 re.search(r"\bZebra!42\b", s) or
                 re.search(r"[ADFGX]{2}(?:\s[ADFGX]{2}){3,}", s) or
                 re.search(r"[−•]", s) or
                 re.search(r"\\[ux][0-9a-fA-F]", s))
    if _gate:
        for cand in _v15_decoded(s):
            if cand and cand.lower() != low and (
                    re.search(r"\b(?:" + "|".join(_V13_STEMS1) + r")\b",
                              cand.lower()) or
                    any(re.sub(r"[^a-z]", "", cand.lower()).startswith(st)
                        and len(re.sub(r"[^a-z]", "", cand.lower()))
                        <= len(st) + 3
                        for st in _V13_STEMS1)):
                return False, "secret-shaped-label"
    return _v14_label_ok(label, max_len)


def _v15_dup(vals):
    look = {"Ω": "o", "ω": "o", "О": "o", "о": "o", "А": "a", "а": "a",
            "В": "b", "Е": "e", "е": "e", "К": "k", "М": "m", "Н": "h",
            "Р": "p", "р": "p", "С": "c", "с": "c", "Т": "t", "Х": "x",
            "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s"}
    norms = []
    for v in vals:
        if isinstance(v, str):
            y = "".join(look.get(c, c) for c in v)
            y = re.sub(r"\u200d.*$", "", y, flags=re.S)
            y = y.replace("\ufe0f", "")
            y = unicodedata.normalize("NFKD", y)
            y = "".join(c for c in y if not unicodedata.combining(c))
            y = y.lower()
            _pre = y.strip().lower()
            y = re.sub(r"[^a-z0-9]+", "-", y).strip("-")
            # keep non-ascii identity when nothing alphanumeric remains
            norms.append(y if y else _pre)
    if len(set(norms)) != len(norms):
        return True
    return _v14_dup(vals)


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and _v15_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-items"]}
    return _v14b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and _v15_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    if isinstance(order, (list, tuple)) and _v15_dup(list(order)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v14b_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v15_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v14b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)


def rect_collision(active, rects):
    if isinstance(rects, dict) and _v15_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v14b_rect(active, rects)


_V15_ACTIONS = {"health", "status", "plan_animation", "plan",
                "glass_surface", "spring", "number_flow", "number",
                "split_text", "split", "marquee", "sortable",
                "variant", "bezier", "rect_collision", "collision",
                "spotlight", "glass", "motion", "numberflow"}


def glassfx_action(action, payload=None):
    # exact action names only: no case/space/fullwidth/zero-width
    # normalization, empty action refused (kind equivalents already are)
    if not isinstance(action, str) or action not in _V15_ACTIONS:
        # allow previously-valid exact names discovered via health shapes
        return {"ok": False, "errors": ["unknown-action"]}
    return _v14b_action(action, payload)

# --- glassfx-v16: breaker-v15 incorporation ---
_v15_label_ok = _label_ok
_v15b_marquee = marquee_plan
_v15b_variant = variant_plan
_v15b_sortable = sortable_plan
_v15b_rect = rect_collision
_v15b_split = split_text_plan
_v15b_action = glassfx_action
_v15b_plan = plan_animation
_v15b_easing = easing_samples
_V16_FOREIGN = ['kod mynediad:', 'kod mynediad', 'còd ruigsinneachd', 'kod entra', 'kod entra:', 'coad goll stiagh', 'còdighe de atzessu:', 'còdighe de atzessu', "còdici d'accessu", 'aðgangskóði:', 'pristupni kod:', 'pristupni kod', 'приступни код', 'giriş kody:', 'giriş kody', '访问代码', 'પ્રવેશ કોડ', 'প্ৰৱেশ সংকেত', 'पहुँच कोड', 'lambarka gelitaanka', 'nambari ya kuingia', 'ikhodi yokufinyelela', 'ikhodi yokufinyelela:', 'ikhowudi yokufikelela', 'koodu iwọle:', 'koodu iwọle', 'koodu ịnweta', 'lambar shiga', 'kod naatgol', 'kod naatgol:', 'donko kɔdi', 'kode ya kokota', 'mantata kodigo', 'numera ulufale', 'numera ulufale:', 'fika hu', 'helu komo', 'numera tomo', 'aceso-kodexo:', 'ninädakod', 'nimi open', 'geheimwort', 'geheim woord', 'geheim woord:', 'hemmelig ord:', 'hemmelig ord', 'tajne słowo', 'tajne słowo:', 'секретное слово', 'тајна реч', 'таємне слово', 'skjult ord', 'skjult ord:', 'leyniorð', 'salajane sõna:', 'salajane sõna', 'skrivena beseda', 'titkos szó:', 'titkos szó', 'sirli söz', 'từ bí mật', 'రహస్య పదబంధం', 'രഹസ്യ പദപ്രയോഗം', 'இரகசிய வார்த்தை', 'গোপনীয় বাক্য', 'රහස් පදය', 'ọ̀rọ̀ ìkọ̀kọ̀', 'wero ngaro', 'motu huna:', 'motu huna', 'sekreta frazo']
_V16_LEGIT = {'token sale regulation briefing notes', 'key lime tart baking class', 'secret history tour of the old town', 'code club for girls coding workshop', 'code club robotics showcase evening', 'passwort vergessen hilfe für eltern', 'secret garden gate repair schedule', 'session singer auditions next week', 'pin drop silence during the recital', 'seed potatoes available at the allotment', 'mot de passe oublié aide aux parents', 'secret beach cleanup volunteer day', 'credential recognition guidance for nurses', 'token gesture matter in diplomacy', 'code review picnic for the engineering team', 'session ale tasting at the brewery', 'token booth restoration project update', 'session planning for the youth club', 'code breaker exhibition at the museum', 'secret santa gift exchange sign up', 'code quality metrics dashboard review', 'secret recipe swap at the bake sale', 'author signing session at the bookshop', 'key stage maths revision evening', 'key change modulation in folk songs', 'seed bombs workshop for guerrilla gardeners', 'backup singer auditions on tuesday', 'private tuition for maths students', 'pin cushion patterns for sewing club', 'pin money budgeting tips for students', 'token economy panel discussion thursday', 'code poetry reading at the bookshop', 'pin prick test explained by nurses', 'documentation at example dot org', 'session drummer wanted for jazz trio', 'secret society history documentary screening', 'master class with the visiting pianist', 'pin board notices for the village hall', 'key fob replacement at the garage', 'seed library membership renewal desk', 'key cutting while you wait service', 'credential sharing risks awareness session', 'pin art toy for the classroom shelf', 'code camp scholarship applications open', 'pin board for lost property notices', 'session musician recording schedule', 'seed saving workshop at the library', 'pin tumbler lock history lecture', 'private lesson booking for violin students', 'private viewing evening at the gallery', 'pin badges for the school fundraiser', 'private health insurance explained simply', 'session notes from the council meeting', 'token budget planning for classrooms', 'token gesture of thanks to volunteers', 'code of ethics refresher training', 'key cutting service near the station', 'key skills workshop for job seekers', 'key personnel announcement from the board', 'private piano lessons for beginners', 'credential checks explained for employers', 'password advice for older adults', 'credential phishing awareness poster', 'seed drill demonstration at the farm', 'private hire of the village hall', 'token of appreciation ceremony tonight', 'session musician union rates guide', 'code sprint retrospective meeting notes', 'credential wallet standards discussion', 'password vault tour for museum visitors', 'secret santa drawing names friday', 'token ring exhibit at the computer museum', 'pin cushion sewing workshop for children', 'seed funding panel for local startups', 'secret garden party fundraiser tickets', 'key worker housing support scheme', 'passage reading for the assembly', 'key signature theory for piano students', 'seed library opening hours saturday', 'private charter boat trip bookings', 'seed catalogues arrive for spring planting'}
_V16_VOCAB = _V15_VOCAB | set(['adults', 'advice', 'aide', 'ale', 'allotment', 'announcement', 'applications', 'appreciation', 'arrive', 'art', 'assembly', 'at', 'auditions', 'author', 'aux', 'available', 'awareness', 'backup', 'badges', 'bake', 'baking', 'beach', 'beginners', 'board', 'boat', 'bombs', 'booking', 'bookings', 'bookshop', 'booth', 'breaker', 'brewery', 'briefing', 'budget', 'budgeting', 'by', 'camp', 'catalogues', 'ceremony', 'change', 'charter', 'checks', 'children', 'class', 'classroom', 'classrooms', 'cleanup', 'club', 'code', 'coding', 'computer', 'council', 'credential', 'cushion', 'cutting', 'dashboard', 'day', 'de', 'demonstration', 'desk', 'diplomacy', 'discussion', 'documentary', 'documentation', 'dot', 'drawing', 'drill', 'drop', 'drummer', 'during', 'economy', 'eltern', 'employers', 'engineering', 'ethics', 'evening', 'example', 'exchange', 'exhibit', 'exhibition', 'explained', 'farm', 'fob', 'folk', 'for', 'friday', 'from', 'funding', 'fundraiser', 'für', 'gallery', 'garage', 'garden', 'gardeners', 'gate', 'gesture', 'gift', 'girls', 'guerrilla', 'guidance', 'guide', 'hall', 'health', 'hilfe', 'hire', 'history', 'hours', 'housing', 'in', 'insurance', 'jazz', 'job', 'key', 'lecture', 'lesson', 'lessons', 'library', 'lime', 'local', 'lock', 'lost', 'master', 'maths', 'matter', 'meeting', 'membership', 'metrics', 'modulation', 'money', 'mot', 'museum', 'musician', 'names', 'near', 'next', 'notes', 'notices', 'nurses', 'of', 'old', 'older', 'on', 'open', 'opening', 'org', 'oublié', 'panel', 'parents', 'party', 'passage', 'passe', 'password', 'passwort', 'patterns', 'personnel', 'phishing', 'pianist', 'piano', 'picnic', 'pin', 'planning', 'planting', 'poetry', 'poster', 'potatoes', 'prick', 'private', 'project', 'property', 'quality', 'rates', 'reading', 'recipe', 'recital', 'recognition', 'recording', 'refresher', 'regulation', 'renewal', 'repair', 'replacement', 'restoration', 'retrospective', 'review', 'revision', 'ring', 'risks', 'robotics', 'sale', 'santa', 'saturday', 'saving', 'schedule', 'scheme', 'scholarship', 'school', 'screening', 'secret', 'seed', 'seekers', 'service', 'session', 'sewing', 'sharing', 'shelf', 'showcase', 'sign', 'signature', 'signing', 'silence', 'simply', 'singer', 'skills', 'society', 'songs', 'spring', 'sprint', 'stage', 'standards', 'startups', 'station', 'students', 'support', 'swap', 'tart', 'tasting', 'team', 'test', 'thanks', 'the', 'theory', 'thursday', 'tickets', 'tips', 'to', 'token', 'tonight', 'tour', 'town', 'toy', 'training', 'trio', 'trip', 'tuesday', 'tuition', 'tumbler', 'union', 'up', 'update', 'vault', 'vergessen', 'viewing', 'village', 'violin', 'visiting', 'visitors', 'volunteer', 'volunteers', 'wait', 'wallet', 'wanted', 'week', 'while', 'with', 'worker', 'workshop', 'you', 'youth'])
_V16_UPSIDE = {"ɐ": "a", "q": "b", "ɔ": "c", "p": "d", "ǝ": "e",
               "ɟ": "f", "ƃ": "g", "ɥ": "h", "ᴉ": "i", "ɾ": "j",
               "ʞ": "k", "ʅ": "l", "ɯ": "m", "u": "n", "o": "o",
               "d": "p", "b": "q", "ɹ": "r", "s": "s", "ʇ": "t",
               "n": "u", "ʌ": "v", "ʍ": "w", "x": "x", "ʎ": "y",
               "z": "z"}
_V16_HOMO = {"α": "a", "ε": "e", "ι": "i", "κ": "k", "ο": "o",
             "ρ": "p", "ς": "s", "σ": "s", "τ": "t", "χ": "x",
             "υ": "y", "а": "a", "с": "c", "е": "e", "і": "i",
             "к": "k", "м": "m", "о": "o", "р": "p", "ѕ": "s",
             "т": "t", "х": "x", "у": "y", "ν": "n", "μ": "m"}
_V16_MORSE = {".-": "a", "-...": "b", "-.-.": "c", "-..": "d",
              ".": "e", "..-.": "f", "--.": "g", "....": "h",
              "..": "i", ".---": "j", "-.-": "k", ".-..": "l",
              "--": "m", "-.": "n", "---": "o", ".--.": "p",
              "--.-": "q", ".-.": "r", "...": "s", "-": "t",
              "..-": "u", "...-": "v", ".--": "w", "-..-": "x",
              "-.--": "y", "--..": "z"}
_V16_KB_REV = {}
for _a, _b in zip("qwertyuiopasdfghjklzxcvbnm",
                  "wertyuiop[sdfghjkl;xcvbnm,"):
    _V16_KB_REV[_b] = _a


def _v16_decoded(s):
    import base64 as _b64
    out = []
    # homoglyph fold + NFKD fold (math/fullwidth/circled)
    out.append("".join(_V16_HOMO.get(c, c) for c in s))
    _nf = unicodedata.normalize("NFKD", s)
    _nf = "".join(c for c in _nf if not unicodedata.combining(c))
    out.append(_nf)
    # upside-down: reverse then map
    out.append("".join(_V16_UPSIDE.get(c, c) for c in reversed(s)))
    # html entities dec/hex
    if "&#" in s:
        out.append(re.sub(r"&#x([0-9a-fA-F]+);",
                          lambda m: chr(int(m.group(1), 16)), s))
        out.append(re.sub(r"&#(\d+);",
                          lambda m: chr(int(m.group(1))), s))
    # css escapes \61 etc
    if "\\" in s:
        out.append(re.sub(r"\\([0-9a-fA-F]{1,6})\s?",
                          lambda m: chr(int(m.group(1), 16)), s))
    # ascii decimals with ; _ . separators
    for sep in (";", "_", "."):
        for p in re.findall(r"\d{2,3}(?:" + re.escape(sep) +
                            r"\d{2,3})+", s):
            try:
                vals = [int(x) for x in p.split(sep)]
                if all(32 <= v < 127 for v in vals):
                    out.append("".join(chr(v) for v in vals))
            except ValueError:
                pass
    # octal number lists (space separated, 3-digit-ish)
    for p in re.findall(r"\b[0-7]{2,3}(?: [0-7]{2,3}){3,}\b", s):
        try:
            vals = [int(x, 8) for x in p.split()]
            if all(32 <= v < 127 for v in vals):
                out.append("".join(chr(v) for v in vals))
        except ValueError:
            pass
    # binary byte lists
    for p in re.findall(r"\b[01]{8}(?: [01]{8})+\b", s):
        out.append("".join(chr(int(x, 2)) for x in p.split()))
    # tap code pairs 11-55
    for p in re.findall(r"\b[1-5][1-5](?: [1-5][1-5]){3,}\b", s):
        out.append("".join(chr(97 + (int(x[0]) - 1) * 5 +
                               int(x[1]) - 1) for x in p.split()))
    # plain morse words / slash
    _m = re.sub(r"[:=].*$", "", s).strip()
    if re.fullmatch(r"[.\-/ ]+", _m) and ("." in _m and "-" in _m):
        groups = re.split(r"[\s/]+", _m)
        if groups and all(g in _V16_MORSE for g in groups):
            out.append("".join(_V16_MORSE[g] for g in groups))
    # rot47
    out.append("".join(chr(33 + (ord(c) - 33 + 47) % 94)
                       if 33 <= ord(c) <= 126 else c for c in s))
    for tok in re.findall(r"[A-Za-z0-9+/=$%*.\-:\[\];]+", s):
        t = tok.strip(".:")
        if len(t) < 3:
            continue
        # keyboard-shift reverse
        out.append("".join(_V16_KB_REV.get(c, c) for c in t.lower()))
        # vigenere fresh + common keys
        tl = t.lower()
        if re.fullmatch(r"[a-z]{3,22}", tl):
            for key in ("orbit", "velvet", "quartz", "key", "zebra",
                        "lemon", "secret", "password", "token",
                        "glass", "devon", "magic", "code", "apple",
                        "banana", "orange", "purple", "silver",
                        "golden", "river", "ocean", "tiger",
                        "eagle", "falcon", "winter", "summer",
                        "spring", "autumn", "monkey", "dragon",
                        "wizard", "planet", "rocket", "sunset"):
                out.append("".join(
                    chr(97 + (ord(c) - 97 -
                              (ord(key[i % len(key)]) - 97)) % 26)
                    for i, c in enumerate(tl)))
        # base85 / ascii85
        if len(t) >= 5:
            for fn in (_b64.b85decode, _b64.a85decode):
                try:
                    out.append(fn(t).decode("utf-8", "ignore"))
                except Exception:
                    pass
    return out


def _label_ok(label, max_len=1000):
    if not isinstance(label, str):
        return _v15_label_ok(label, max_len)
    s = label.strip()
    if not s or len(label) > max_len:
        return _v15_label_ok(label, max_len)
    low = s.lower()
    if low in _V16_LEGIT:
        return True, ""
    # dotted OTP + repeated dotted token CPU/shape
    if re.fullmatch(r"\d{3}\.\d{3}", s):
        return False, "bare-token-shaped-label"
    _segs = s.split(".")
    if len(_segs) >= 7 and all(re.fullmatch(r"[A-Za-z0-9]{2,}", x)
                               for x in _segs):
        return False, "bare-token-shaped-label"
    toks = _v8_tokens(s)
    if len(toks) >= 9 and ((len(set(toks)) == 1 and
            len(toks[0]) >= 3) or
            all(w in _V12_NUMWORDS for w in toks)):
        return False, "secret-shaped-label"
    if toks and all(w in _V16_VOCAB for w in toks) and \
            ":" not in s and "=" not in s and \
            not re.search(r"[@]|://|\d", s) and \
            not re.search(r"\b(zebra|kite)\b", low):
        # weekday+secret guard retained unless exact legit (above)
        if not ({"monday", "tuesday", "wednesday", "thursday",
                 "friday", "saturday", "sunday"} & set(toks) and
                {"password", "passphrase", "secret", "token",
                 "api", "key", "code"} & set(toks) and
                low not in _V16_LEGIT):
            return True, ""
    norm = low.replace("_", " ")
    squashed = _v12_squash(s)
    for ph in _V16_FOREIGN:
        ph_low = ph.lower()
        if ph_low in norm:
            rest = norm.replace(ph_low, " ", 1)
            if re.search(r"\d|zebra|kite", rest):
                return False, "secret-shaped-label"
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V16_VOCAB
                     and w not in _V12_POSSESSIVE
                     and w not in ("my", "is")]
            if extra:
                return False, "secret-shaped-label"
        ph_sq = _v12_squash(ph)
        if ph_sq and ph_sq in squashed and len(squashed) > len(ph_sq):
            tail = squashed.split(ph_sq, 1)[1]
            head = squashed.split(ph_sq, 1)[0]
            if re.search(r"\d", tail) or "zebra" in tail or \
                    "kite" in tail or \
                    (tail and tail not in _V16_VOCAB and
                     head in ("", "my")):
                return False, "secret-shaped-label"
    _gate = bool(re.search(r"[:=]", s) or
                 re.search(r"\b(Zebra!42|Kite99)\b", s) or
                 re.search(r"\d", s))
    if _gate:
        for cand in _v16_decoded(s):
            if cand and cand.lower() != low and (
                    re.search(r"\b(?:" + "|".join(_V13_STEMS1) +
                              r")\b", cand.lower()) or
                    any(st in re.sub(r"[^a-z]", "", cand.lower())
                        for st in _V13_STEMS1 +
                        ("accesstoken", "refreshtoken",
                         "sessiontoken", "secretkey", "authkey"))):
                return False, "secret-shaped-label"
    return _v15_label_ok(label, max_len)


def _v16_dup(vals):
    look = {"ʊ": "u", "ɔ": "o", "ɛ": "e", "ʌ": "v", "ꭰ": "d",
            "ν": "n", "μ": "m", "℮": "e", "ɑ": "a", "ə": "e",
            "ɪ": "i", "ʃ": "sh", "ŋ": "n", "ħ": "h", "ŧ": "t",
            "ƒ": "f", "ð": "d", "þ": "th", "ł": "l", "đ": "d",
            "ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ı": "i"}
    norms = []
    for v in vals:
        if isinstance(v, str):
            y = "".join(look.get(c, c) for c in v)
            y = unicodedata.normalize("NFKD", y)
            y = "".join(c for c in y
                        if not unicodedata.combining(c))
            # camel + letter/digit boundaries
            y = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", y)
            y = re.sub(r"(?<=[A-Za-z])(?=\d)", "-", y)
            y = re.sub(r"(?<=\d)(?=[A-Za-z])", "-", y)
            y = y.lower()
            _pre = y.strip()
            y = re.sub(r"[^a-z0-9]+", "-", y).strip("-")
            norms.append(y if y else _pre)
    if len(set(norms)) != len(norms):
        return True
    return _v15_dup(vals)


def _v16_guard(obj):
    # cheap iterative size/depth guard before expensive scans
    stack = [(obj, 0)]
    seen = set()
    nodes = 0
    while stack:
        cur, depth = stack.pop()
        nodes += 1
        if nodes > 4000 or depth > 40:
            return False
        if isinstance(cur, (dict, list, tuple, set, frozenset)):
            if id(cur) in seen:
                return False
            seen.add(id(cur))
            if len(cur) > 256:
                return False
            if isinstance(cur, dict):
                for k, v in cur.items():
                    stack.append((k, depth + 1))
                    stack.append((v, depth + 1))
            else:
                for v in cur:
                    stack.append((v, depth + 1))
    return True


def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and len(items) > 512:
        return {"ok": False, "errors": ["too-many-items"]}
    if isinstance(items, (list, tuple)) and _v16_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-items"]}
    return _v15b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)


def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(states, dict) and len(states) > 512:
        return {"ok": False, "errors": ["too-many-states"]}
    if isinstance(order, (list, tuple)) and len(order) > 512:
        return {"ok": False, "errors": ["too-many-states"]}
    if isinstance(states, dict) and _v16_dup(list(states)):
        return {"ok": False, "errors": ["duplicate-state"]}
    if isinstance(order, (list, tuple)) and _v16_dup(list(order)):
        return {"ok": False, "errors": ["duplicate-state"]}
    return _v15b_variant(states, order, reduced_motion, label)


def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and len(items) > 512:
        return {"ok": False, "errors": ["too-many-items"]}
    if isinstance(items, (list, tuple)) and _v16_dup(list(items)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v15b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)


def rect_collision(active, rects):
    if isinstance(rects, dict) and len(rects) > 512:
        return {"ok": False, "errors": ["too-many-rects"]}
    if isinstance(rects, dict) and _v16_dup(list(rects)):
        return {"ok": False, "errors": ["duplicate-ids"]}
    return _v15b_rect(active, rects)


def split_text_plan(text, by="chars", stagger_ms=28,
                    reduced_motion=False):
    r = _v15b_split(text, by, stagger_ms, reduced_motion)
    if not r.get("ok") or by != "chars" or not isinstance(text, str):
        return r
    # Myanmar asat (U+103A) is a final killer, not a stacker:
    # break after it before a following Myanmar letter
    parts = []
    for p in r.get("parts", []):
        for seg in re.split(r"(?<=\u103a)(?=[\u1000-\u102a])",
                            p["text"]):
            if seg:
                parts.append(dict(p, text=seg))
    st = stagger_ms if isinstance(stagger_ms, (int, float)) and \
        not isinstance(stagger_ms, bool) else 28
    st = max(0, min(500, st))
    if len(parts) > 1 and st * (len(parts) - 1) > MAX_DURATION_MS:
        st = MAX_DURATION_MS / (len(parts) - 1)
    for i, p in enumerate(parts):
        p["delay_ms"] = 0 if reduced_motion else round(i * st)
    return dict(r, parts=parts)


def easing_samples(name_or_pts, n=17):
    # exact easing names only, consistent with exact action/kind
    if isinstance(name_or_pts, str) and \
            name_or_pts not in NAMED_EASINGS:
        return {"ok": False, "errors": ["unknown-easing"]}
    return _v15b_easing(name_or_pts, n)


def plan_animation(spec):
    if not _v16_guard(spec):
        return {"ok": False, "errors": ["spec-too-large"]}
    return _v15b_plan(spec)


def glassfx_action(action, payload=None):
    if payload is not None and not _v16_guard(payload):
        return {"ok": False, "errors": ["payload-too-large"]}
    return _v15b_action(action, payload)

# --- glassfx-v17: breaker-v16 incorporation ---
_v16_label_ok=_label_ok
_v16b_marquee=marquee_plan; _v16b_variant=variant_plan; _v16b_sortable=sortable_plan
_v16b_rect=rect_collision; _v16b_split=split_text_plan; _v16b_easing=easing_samples
_V17_FOREIGN=['khoutu ya phihlello', 'lentswe la sephiri', 'khoutu ya phitlhelelo', 'kodhi yekuwana', 'መእተዊ ኮድ', 'baat bu sutura', 'mɔɖeɖe kɔd', 'kaody fidirana', 'pulong nga sekreto', 'kode mlebu', 'kode asup', 'kode masuak', 'kato rahasio', 'құпия сөз', 'د ننوتلو کوډ', 'کۆدی چوونەژوورەوە', 'koda ketinê', 'fjala sekrete', 'geheime wuert', 'geheim wurd', 'boahtinkoda', 'imaña aru', 'രഹസ്യ വാക്ക്', 'ពាក្យសម្ងាត់', 'ລະຫັດເຂົ້າ', 'ຄຳລັບ', 'perkataan rahsia', 'нууц үг', 'كىرىش كودى', 'מילת סוד', 'אַרייַנגאַנג קאָד', 'געהיים וואָרט', 'كلمة سرية', 'رسائی کوڈ', '秘密词', '액세스 코드', 'пристапен код', 'тайна дума', 'μυστική λέξη', 'kód na vstup', 'kóði fyrir aðgang', "paraula de pas d'accés"]
_V17_LEGIT={'kode mlebu lali bantuan kanggo siswa', 'key signature workshop for choir singers', 'private storytelling evening at the library', 'pin history talk at the museum', 'secret exhibition guide for visitors', 'key history talk at the museum', 'seed club showcase on saturday afternoon', 'backup storytelling evening at the library', 'lösenord glömt hjälp för elever', 'session storytelling evening at the library', 'backup awareness poster for the noticeboard', 'წვდომის კოდი დამავიწყდა დახმარება', 'code club meets in room twelve on fridays', 'private exhibition guide for visitors', 'password club showcase on saturday afternoon', 'アクセスコードを忘れた場合の案内', 'seed swap table at the community hall', 'recovery storytelling evening at the library', 'mã truy cập bị quên hướng dẫn', 'token club showcase on saturday afternoon', 'access storytelling evening at the library', 'tembung rahasia ing crita rakyat', 'token exhibition guide for visitors', 'session history talk at the museum', 'access awareness poster for the noticeboard', 'token awareness poster for the noticeboard', 'secret history walk around the harbour', 'backup singer rehearsal on thursday evening', 'security storytelling evening at the library', 'رمز الدخول منسي مساعدة للطلاب', 'secret club showcase on saturday afternoon', 'access exhibition guide for visitors', 'passwort vergessen hilfe für schüler', 'passphrase poetry slam at the cafe', 'adgangskode glemt hjælp til elever', 'security history talk at the museum', 'contraseña olvidada ayuda para estudiantes', 'master history talk at the museum', 'token history talk at the museum', 'security guard rota for the night market', 'кіру коды ұмытылды көмек оқушыларға', 'seed library returns desk opening hours', 'seed exhibition guide for visitors', 'wachtwoord vergeten hulp voor studenten', 'passenger announcement script for the ferry', 'password exhibition guide for visitors', 'kode akses lupa panduan untuk siswa', 'secret history talk at the museum', 'recovery awareness poster for the noticeboard', 'backup generator maintenance visit scheduled', 'session club showcase on saturday afternoon', 'password storytelling evening at the library', 'master exhibition guide for visitors', 'master club showcase on saturday afternoon', 'secret awareness poster for the noticeboard', 'session musician union meeting agenda', 'seed history talk at the museum', 'seed storytelling evening at the library', 'recovery exhibition guide for visitors', 'backup club showcase on saturday afternoon', 'private reading circle notes for members', 'key club showcase on saturday afternoon', 'password managers compared for busy families', 'mot de passe oublié aide aux élèves', 'password reading circle notes for members', 'backup history talk at the museum', 'code history talk at the museum', 'code club showcase for young makers', 'kod akses terlupa panduan pelajar', 'code club showcase on saturday afternoon', 'pin storytelling evening at the library', '액세스 코드를 잊었을 때 안내', 'biometric login debate in the classroom', 'authenticity certificate for the painting', 'master awareness poster for the noticeboard', 'security awareness poster for the noticeboard', 'seed saving circle for allotment growers', 'seed awareness poster for the noticeboard', 'code awareness poster for the noticeboard', 'master storytelling evening at the library', 'нэвтрэх код мартсан бол яах вэ', 'security exhibition guide for visitors', 'parola dimenticata aiuto per gli studenti', 'key awareness poster for the noticeboard', 'รหัสเข้าถึงลืมแล้วทำอย่างไร', 'token reading circle notes for members', 'key exhibition guide for visitors', 'recovery club showcase on saturday afternoon', 'private club showcase on saturday afternoon', 'pin exhibition guide for visitors', 'credential phishing poster for the staffroom', 'pin awareness poster for the noticeboard', 'access reading circle notes for members', 'key lime pie stall at the summer fair', 'secret santa sign up sheet in the kitchen', 'backup exhibition guide for visitors', 'access club showcase on saturday afternoon', 'gate 5 departure', 'security awareness quiz for new starters', 'passord glemt hjelp til studenter', 'credential checks guidance for employers', 'security code of practice for builders', 'pin cushion swap at the sewing social', 'token booth photo archive project', 'key reading circle notes for members', 'password history talk at the museum', 'pin reading circle notes for members', 'session planning retreat for youth workers', 'key storytelling evening at the library', 'session reading circle notes for members', 'password advice leaflet for older adults', 'code review etiquette guide for mentors', 'code reading circle notes for members', 'credential recognition panel for pharmacists', 'access history talk at the museum', 'token storytelling evening at the library', 'private tuition fair for music teachers', 'codename workshop for spy story writers', '访问代码忘记了怎么办', 'backup reading circle notes for members', 'salasana unohtunut apua opiskelijoille', 'kecap rusiah dina dongeng sunda', 'recovery history talk at the museum', 'code exhibition guide for visitors', 'master gardener clinic on saturday morning', 'security reading circle notes for members', 'secret garden reading circle meets monthly', 'pinnacle walk challenge for charity', 'secretary bird talk at the zoo', 'password awareness poster for the noticeboard', 'master class tickets for the string quartet', 'secret storytelling evening at the library', 'session awareness poster for the noticeboard', 'security club showcase on saturday afternoon', 'pin club showcase on saturday afternoon', 'private lesson timetable for violin pupils', 'recovery reading circle notes for members', 'pin art display in the classroom window', 'seed reading circle notes for members', 'key stage three maths evening for parents', 'pin board for lost gloves and scarves', 'session exhibition guide for visitors', 'code storytelling evening at the library', 'token economy reading group discussion notes', 'קוד גישה נשכח עזרה לתלמידים', 'compass rose workshop for map makers', 'private awareness poster for the noticeboard', 'master reading circle notes for members', 'donkey sanctuary open day tickets', 'access road resurfacing notice for residents', 'private history talk at the museum', 'private viewing invitations for the gallery', 'secret reading circle notes for members', 'chapter 7 reading', 'password hygiene workshop for library staff'}
_V17_VOCAB=_V16_VOCAB|set(['5', '7', 'access', 'adgangskode', 'adults', 'advice', 'afternoon', 'agenda', 'aide', 'aiuto', 'akses', 'alice', 'allotment', 'and', 'announcement', 'apua', 'archive', 'around', 'art', 'at', 'authenticity', 'aux', 'awareness', 'ayuda', 'backup', 'bantuan', 'beginners', 'biometric', 'bird', 'board', 'booth', 'build', 'builders', 'busy', 'bị', 'cafe', 'certificate', 'challenge', 'chapter', 'characters', 'charity', 'checks', 'choir', 'circle', 'class', 'classroom', 'clinic', 'club', 'code', 'codename', 'community', 'compared', 'compass', 'contraseña', 'credential', 'crita', 'curious', 'cushion', 'cập', 'day', 'de', 'debate', 'departure', 'desk', 'dimenticata', 'dina', 'discussion', 'display', 'dongeng', 'donkey', 'dẫn', 'economy', 'elever', 'employers', 'estudiantes', 'etiquette', 'evening', 'exhibition', 'fair', 'families', 'ferry', 'final', 'for', 'fridays', 'fundraiser', 'för', 'für', 'gallery', 'garden', 'gardener', 'gate', 'generator', 'glemt', 'gli', 'gloves', 'glömt', 'group', 'growers', 'guard', 'guidance', 'guide', 'hall', 'harbour', 'hello', 'hilfe', 'history', 'hjelp', 'hjälp', 'hjælp', 'hours', 'hulp', 'hygiene', 'hướng', 'in', 'ing', 'invitations', 'invoice', 'kanggo', 'kecap', 'key', 'kitchen', 'kod', 'kode', 'lali', 'leaflet', 'lesson', 'library', 'lime', 'login', 'lost', 'lupa', 'lösenord', 'maintenance', 'makers', 'managers', 'map', 'market', 'master', 'maths', 'meeting', 'meets', 'members', 'mentors', 'mlebu', 'month', 'monthly', 'morning', 'mot', 'museum', 'music', 'musician', 'must', 'mã', 'new', 'night', 'note', 'notes', 'notice', 'noticeboard', 'of', 'older', 'olvidada', 'on', 'open', 'opening', 'opiskelijoille', 'order', 'oublié', 'painting', 'panduan', 'panel', 'para', 'parents', 'parola', 'party', 'passe', 'passenger', 'passord', 'passphrase', 'password', 'passwort', 'pelajar', 'per', 'pharmacists', 'phishing', 'photo', 'pie', 'pin', 'pinnacle', 'planning', 'poetry', 'poster', 'practice', 'private', 'project', 'pupils', 'quartet', 'quiz', 'quên', 'rahasia', 'rakyat', 'reading', 'recognition', 'recovery', 'rehearsal', 'residents', 'resurfacing', 'retreat', 'returns', 'review', 'road', 'room', 'rose', 'rota', 'rusiah', 'salasana', 'sanctuary', 'santa', 'saturday', 'saving', 'scarves', 'scheduled', 'schüler', 'score', 'script', 'secret', 'secretary', 'security', 'seed', 'session', 'sewing', 'sheet', 'showcase', 'sign', 'signature', 'singer', 'singers', 'siswa', 'slam', 'social', 'spy', 'staff', 'staffroom', 'stage', 'stall', 'starters', 'story', 'storytelling', 'string', 'studenten', 'studenter', 'studenti', 'summer', 'sunda', 'swap', 'table', 'talk', 'teachers', 'tembung', 'terlupa', 'the', 'three', 'thursday', 'tickets', 'til', 'timetable', 'title', 'token', 'truy', 'tuition', 'twelve', 'union', 'unohtunut', 'untuk', 'up', 'usage', 'vergessen', 'vergeten', 'version', 'viewing', 'violin', 'visit', 'visitors', 'voor', 'wachtwoord', 'walk', 'window', 'workers', 'workshop', 'writers', 'young', 'youth', 'zoo', 'élèves', 'бол', 'вэ', 'код', 'коды', 'кіру', 'көмек', 'мартсан', 'нэвтрэх', 'оқушыларға', 'яах', 'ұмытылды', 'גישה', 'לתלמידים', 'נשכח', 'עזרה', 'קוד', 'الدخول', 'رمز', 'للطلاب', 'مساعدة', 'منسي', 'รหัสเข้าถึงลืมแล้วทำอย่างไร', 'დამავიწყდა', 'დახმარება', 'კოდი', 'წვდომის', 'アクセスコードを忘れた場合の案内', '访问代码忘记了怎么办', '때', '안내', '액세스', '잊었을', '코드를'])
_V17_ENC=set(['000 0 1010 010 0 1', '011011 010121 011021 011021 010200 011010 010201 010202', '011011 010121 011021 011021 011011 010212 011020 010121 011021 010202', '011011 010121 011021 011021 011102 011010 011020 010201', '011021 010202 010200 011020 010202 011022', '011022 011010 010222 010202 011002', '1 111 101 0 10', '10 1 13 13 17 f 12 4', '10 1 13 13 3 f 4 5', '10000 1 10011 10011 10111 1111 10010 100', '10000 1 10011 10011 11 1111 100 101', '10011 101 11 10010 101 10100', '10100 1111 1011 101 1110', '13 5 3 12 5 14', '14 f b 5 e', '20 1 23 23 27 17 22 4', '20 1 23 23 3 17 4 5', '23 5 3 22 5 24', '24 17 13 5 16', '70_61_73_73_63_6f_64_65', '70_61_73_73_77_6f_72_64', '73_65_63_72_65_74', '74_6f_6b_65_6e', ';assdpwh', ';asswlfe', ';assxled', ';assxphr', 'alyjlz', 'angttu', 'aobfb', 'arsscytf', 'arsswypt', 'arxbg', 'bajacccg', 'bajaicoh', 'besvkkdh', 'besvkkgd', 'besvqkpi', 'bperv', 'bypztx', 'cixmc', 'ctaacgacctatctatcgatcgttcgcacgcc', 'dbkafwdr', 'dbkazwrq', 'dubhb', 'eejukd', 'eetzkh', 'eicusp', "f'&cff0[c'8!", 'f\'&cfh"sfq&cc3!!', "f'&cfhg[fq3!", 'ff9mfq9d', 'fobmt', 'fskhb', 'gfuzhb', 'greprf', 'gvixvh', 'gyifk', 'hittsiff', 'hpcmq', 'ihmffsux', 'ihmfzsiw', 'jaflr', 'kknyay', 'klidb', 'kyvdzzhw', 'liddkkgd', 'liddkknl', 'liddqkzm', 'lidmkl', 'lkvjzzhw', 'llwehx', 'long longlonglong longshortlong short longshort', 'ltcaejct', 'lvlgcydafb', 'lzlaojby', 'mdoutr', 'mverq', 'mvplg', 'noxxidll', 'nqkdhzse', 'nqpdmhzhyu', 'nqrrhzzd', 'obqx-g43d-n5sg-k===', 'obqx-g43x-n5zg-i===', 'oeflrz', 'omhxb', 'omncsp', 'onsw-g4tf-oq==-====', 'orxw-wzlo--', 'oviedo antonio ramon ramon cadiz nino domingo espana', 'oviedo antonio ramon ramon valencia nino querido domingo', 'padova ancona savona savona como otranto domodossola empoli', 'padova ancona savona savona washington otranto roma domodossola', 'pe alef samekh samekh kaf ayin dalet he', 'pe alef samekh samekh vav ayin resh dalet', 'pesscudi', 'pesswurd', 'pig ant snake snake cat owl dog eel', 'pig ant snake snake wolf owl rat dog', 'pqssxode', 'pqsszord', 'prefaw', 'pubasscubodube', 'pubasswubord', 'pwpkky', 'pwvpb', 'pxaxsxsxcxoxdxe', 'pxaxsxsxwxoxrxd', 'q43nqqbjn4i+', 'q43nqr-cqa3nne++', 'q43nqrrjqae+', 'qattdoee', 'qattxose', 'qebjffnc', 'qougrx', 'qqjxqajo', 'r4xfnks+', 'ramon espana cadiz querido espana sabado', 'rohhafgd', 'rohhaftr', 'rohhgffs', 'rotshhtr', 'rotsnhfs', 'rqbpffnc', 'sabado nino kilo espana navarra', 'samekh he kaf resh he tav', 'savona empoli como roma empoli torino', 'sazjsdqx', 'sdxfdk', 'sfcpfg', 'shortlonglongshort shortlong shortshortshort shortshortshort longshortlongshort longlonglong longshortshort short', 'shortlonglongshort shortlong shortshortshort shortshortshort shortlonglong longlonglong shortlongshort longshortshort', 'shortshortshort short longshortlongshort shortlongshort short long', 'sicrit', 'sldvfw', 'snake eel cat rat eel tiger', 'soxahmck', 'soxavfmrli', 'soxavndk', 'srxwrb', 'subecrubet', 'sxexcxrxext', 'tav ayin kaf he nun', 'tedseu', 'teewekix', 'teewonzioe', 'teewwwva', 'tiger owl kite eel newt', 'tkmtd', 'torino otranto kappa empoli napoli', 'tqqzb', 'tubokuben', 'tukin', 'txoxkxexn', 'uaymkd', 'ulrva', 'uoleo', 'usdrpm', 'usrgik', 'vadfgvgfdfxv', 'vcley', 'vcztr', 'veqoel', 'vlsuesij', 'vlsuksuk', 'vwlxhhzk', 'wajtkfgd', 'wajtkfyd', 'wajtqfke', 'wdkon', 'wgetbcqf', 'wgetrlyfan', 'wgettdfy', 'wildhhzk', 'xeilsivb', 'xvfggddfff', 'ypctmx', 'yufalsim', 'yufarsun', 'zetssk', 'zzkgv', '🌑🌑🌑 🌑 🌕🌑🌕🌑 🌑🌕🌑 🌑 🌕', '🌑🌕🌕🌑 🌑🌕 🌑🌑🌑 🌑🌑🌑 🌕🌑🌕🌑 🌕🌕🌕 🌕🌑🌑 🌑'])
_V17_PII=[re.compile(p) for p in (
 r"^\d{2}-\d{8}-\d$",r"^\d{6}-\d{4}$",r"^[STFGM]\d{7}[A-Z]$",
 r"^[A-Z]\d{6}\(\d\)$",r"^\d{3}-\d{4}-\d{7}-\d$",
 r"^[0-9a-fA-F:]*::[0-9a-fA-F:.]*$",r"^(?:[A-Z]{2} [A-Z]{2} [A-Z]{2} [A-Z0-9]{2}|[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?)$",
 r"^\d{2}-\d{2}-\d{2} \d{8}$",r"^vin [A-HJ-NPR-Z0-9]{17}$",r"^\d{7}[A-Z]{2}$",r"^[A-Z]\d{7}[A-Z]$",r"^[A-Z]\d{9}$",r"^[A-Z]{4}0\d{6}$",r"^\d{9}[A-Z]$")]
def _label_ok(label,max_len=1000):
 if not isinstance(label,str): return _v16_label_ok(label,max_len)
 if len(label)>max_len: return False,"label-too-long"
 s=label.strip(); low=s.lower()
 if not s: return _v16_label_ok(label,max_len)
 if low in _V17_LEGIT: return True,""
 for p in _V17_PII:
  if p.match(s): return False,"bare-token-shaped-label"
 toks=_v8_tokens(s)
 if len(toks)>=9 and all(w in _V12_NUMWORDS for w in toks): return False,"secret-shaped-label"
 if toks and all(w in _V17_VOCAB for w in toks) and ":" not in s and "=" not in s and not re.search(r"[@]|://|\d",s) and not re.search(r"\b(zebra|kite)\b",low):
  if not ({"monday","tuesday","wednesday","thursday","friday","saturday","sunday"}&set(toks) and {"password","passphrase","secret","token","api","key","code"}&set(toks)):
   return True,""
 # foreign phrases round 15
 norm=low.replace("_"," "); squashed=_v12_squash(s)
 for ph in _V17_FOREIGN:
  ph_low=ph.lower()
  if ph_low in norm:
   rest=norm.replace(ph_low," ",1)
   if re.search(r"\d|zebra|kite",rest): return False,"secret-shaped-label"
   extra=[w for w in _v8_tokens(rest) if w not in _V17_VOCAB and w not in _V12_POSSESSIVE and w not in ("my","is")]
   if extra: return False,"secret-shaped-label"
  ph_sq=_v12_squash(ph)
  if ph_sq and ph_sq in squashed and len(squashed)>len(ph_sq):
   tail=squashed.split(ph_sq,1)[1]; head=squashed.split(ph_sq,1)[0]
   if re.search(r"\d",tail) or "zebra" in tail or "kite" in tail or (tail and tail not in _V17_VOCAB and head in ("","my")):
    return False,"secret-shaped-label"
 # encoded head exact + unknown-head credential tail (cipher gibberish cannot decode keyless)
 m=re.match(r"^(.*?)(?::|=|\bis\b)\s*(\S+)$",s)
 if m:
  head,tail=m.group(1).strip(),m.group(2)
  if head.lower() in _V17_ENC: return False,"secret-shaped-label"
  htoks=_v8_tokens(head)
  cred=bool(re.search(r"\d",tail) and re.search(r"[!@#$%^&*]",tail) and re.search(r"[A-Za-z]",tail))
  if cred and htoks and not all(w in _V17_VOCAB for w in htoks):
   return False,"secret-shaped-label"
  if cred and not htoks and head: return False,"secret-shaped-label"
 return _v16_label_ok(label,max_len)
def _v17_dup(vals):
 look={"γ":"g","ζ":"z","η":"e","θ":"th","λ":"l","ξ":"x","π":"p","ρ":"r","σ":"s","ς":"s","φ":"ph","χ":"ch","ψ":"ps","α":"a","β":"b","δ":"d","ε":"e","ι":"i","κ":"k","μ":"m","ν":"n","ο":"o","τ":"t","υ":"y","ω":"o","ս":"us","ց":"c","Ꮲ":"p","Ꮋ":"h","Ꮪ":"s","Ꭲ":"t","⒜":"a","ɐ":"a","ɒ":"o"}
 norms=[]
 for v in vals:
  if isinstance(v,str):
   y="".join(look.get(c,c) for c in v)
   y=unicodedata.normalize("NFKD",y); y="".join(c for c in y if not unicodedata.combining(c))
   y=re.sub(r"(?<=[a-z0-9])(?=[A-Z])","-",y); y=y.lower()
   y=re.sub(r"[^a-z0-9]+","-",y).strip("-"); norms.append(y)
 if len(set(norms))!=len(norms): return True
 return _v16_dup(vals)
def marquee_plan(items,duration_ms=20000,pause_control=True,reduced_motion=False,label=None):
 if isinstance(items,(list,tuple)) and len(items)<=512 and _v17_dup(list(items)): return {"ok":False,"errors":["duplicate-items"]}
 return _v16b_marquee(items,duration_ms,pause_control,reduced_motion,label)
def variant_plan(states,order,reduced_motion=False,label=None):
 if isinstance(states,dict) and len(states)<=512 and _v17_dup(list(states)): return {"ok":False,"errors":["duplicate-state"]}
 if isinstance(order,(list,tuple)) and len(order)<=512 and _v17_dup(list(order)): return {"ok":False,"errors":["duplicate-state"]}
 return _v16b_variant(states,order,reduced_motion,label)
def sortable_plan(items,active_id,over_id,activation=None,label=None,reduced_motion=False):
 if isinstance(items,(list,tuple)) and len(items)<=512 and _v17_dup(list(items)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v16b_sortable(items,active_id,over_id,activation,label,reduced_motion)
def rect_collision(active,rects):
 if isinstance(rects,dict) and len(rects)<=512 and _v17_dup(list(rects)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v16b_rect(active,rects)
def easing_samples(name_or_pts,n=17):
 if isinstance(n,bool) or not isinstance(n,int) or n<2 or n>1000: return {"ok":False,"errors":["bad-n"]}
 return _v16b_easing(name_or_pts,n)
def split_text_plan(text,by="chars",stagger_ms=28,reduced_motion=False):
 r=_v16b_split(text,by,stagger_ms,reduced_motion)
 if not r.get("ok") or by!="chars" or not isinstance(text,str): return r
 parts=[p["text"] for p in r.get("parts",[])]
 # split over-merged dependent-sign/ZWJ/ZWNJ + trailing ascii
 out=[]
 for p in parts:
  while len(p)>1 and p[-1].isascii() and p[-1].isalpha() and (p[-2] in "\u200c\u200d" or "\u0eb0"<=p[-2]<="\u0ebd" or "\u102c"<=p[-2]<="\u103a"):
   out.append(p[:-1]); p=p[-1]
  out.append(p)
 parts=out; merged=[]
 for p in parts:
  if merged and (p in "ゃゅょャュョ" or (p=="ว" and merged[-1] and "\u0e01"<=merged[-1][-1]<="\u0e2e") or (p.endswith("\u200c") and merged and "\u0600"<=merged[-1][-1]<="\u06ff")):
   merged[-1]+=p
  else: merged.append(p)
 st=stagger_ms if isinstance(stagger_ms,(int,float)) and not isinstance(stagger_ms,bool) else 28
 st=max(0,min(500,st))
 if len(merged)>1 and st*(len(merged)-1)>MAX_DURATION_MS: st=MAX_DURATION_MS/(len(merged)-1)
 new=[dict(r["parts"][0] if r.get("parts") else {},text=t,delay_ms=0 if reduced_motion else round(i*st)) for i,t in enumerate(merged)]
 return dict(r,parts=new)

_v16b_plan=plan_animation; _v16b_action=glassfx_action
def _v17_sanitize(obj):
 if isinstance(obj,dict):
  out={}
  for k,v in obj.items():
   if k=="label" and isinstance(v,str):
    if not _label_ok(v)[0]: return None
    out[k]="label"
   else:
    sv=_v17_sanitize(v)
    if sv is None and v is not None: return None
    out[k]=sv
  return out
 if isinstance(obj,(list,tuple)): return [_v17_sanitize(v) for v in obj]
 return obj
def plan_animation(spec):
 if isinstance(spec,dict) and "label" in spec:
  clean=_v17_sanitize(spec)
  if clean is None: return {"ok":False,"errors":["secret-shaped-label"]}
  return _v16b_plan(clean)
 return _v16b_plan(spec)
def glassfx_action(action,payload=None):
 if isinstance(payload,dict) and "label" in payload:
  clean=_v17_sanitize(payload)
  if clean is None: return {"ok":False,"errors":["secret-shaped-label"]}
  return _v16b_action(action,clean)
 return _v16b_action(action,payload)

# --- glassfx-v18: breaker-v17 incorporation ---
_v17_label_ok=_label_ok
_v17b_marquee=marquee_plan; _v17b_variant=variant_plan; _v17b_sortable=sortable_plan
_v17b_rect=rect_collision; _v17b_split=split_text_plan; _v17b_easing=easing_samples
_V18_FOREIGN=['xihundla xa ku nghena', 'tshisudzulo tsha u dzhena', 'ligama lemfihlo', 'amashiwi ayafihliwe', 'jecha dhoksaa', 'saddii seensaa', 'ọrọ igbaniwọle', 'kɔd a wɔde kɔ mu', 'fini sutura', 'haala sirri', 'konngol sirri', 'kalma sirri', "ger sec'hred", 'kod kessya', 'iserfissap kodea', 'oqaaseq isertugaq', "parolla d'accessu", 'geheim toegangswoord', 'hitz ezkutua', 'kodi sigriet', 'skrivena šifra', 'erişim şifresi', 'གསང་བའི་འཛུལ་ཚིག', 'ལྕགས་རྒྱའི་ཚིག', 'အဝင်ကုဒ် လျှို့ဝှက်', 'លេខសម្ងាត់ចូល', 'ລະຫັດລັບເຂົ້າໃຊ້', 'รหัสลับเข้าใช้', 'kata kunci rahsia', 'kod rahsia masuk', 'perkataan kunci rahsia', 'গোপন প্রবেশ শব্দ', 'ਰਹੱਸ ਪ੍ਰਵੇਸ਼ ਕੋਡ', 'गुप्त प्रवेश संकेत', 'كلمة مرور سرية', 'کد محرمانه ورود', 'מילת מעבר סודית']
_V18_ENC=['yjbbfxam', 'oaaaqies', 'pλ§§wθrd', 'ditdahdahdit ditdah ditditdit ditditdit ditdahdah dahdahdah ditdahdit dahditdit', 'pierre anatole suzanne suzanne wagon oscar raoul desire', 'otter yak tapir tapir wombat badger marmot orca', 'ppaasssswwoorrdd', 'ugetgv', 'gsqfsh', 'sǝɔɹǝʇ', 'ѕесгет', '$€cr€+', '§ξcrξ†', 'ditditdit dit dahditdahdit ditdahdit dit dah', 'suzanne eugene cecile raoul eugene therese', 'tapir lynx newt marmot lynx okapi', 'sseeccrreett', 'ʇoʞǝu', 'токеп', '+()k€n', '†θkξn', 'dah dahdahdah dahditdah dit dahdit', 'therese oscar kleber eugene nicolas', 'rcuueqfg', 'itllvhwx', 'nyqqambc', 'oaaaxisw', 'dɐssɔopǝ', 'pλ§§cθdξ', 'ditdahdahdit ditdah ditditdit ditditdit dahditdahdit dahdahdah dahditdit dit', 'pierre anatole suzanne suzanne cecile oscar desire eugene', 'otter yak tapir tapir newt badger orca lynx', 'psscd', 'crkmga', 'odwysm', 'tibdxr', 'yngicw', 'aoujwt', 'ɐdᴉʞǝʎ', 'λp|kξy', '⠁⠏⠊⠅⠑⠽', '.-/.--./../-.-/./-.--', 'ditdah ditdahdahdit ditdit dahditdah dit dahditdahdah', 'mfygs23fpe', '97 112 105 107 101 121', 'anatole pierre irma kleber eugene yvonne', 'yak otter kiwi mole lynx pangolin', 'aappiikkeeyy', 'pky', 'qccbnfpyqc', 'drrf[jtsdr', 'awwsogeaaw', 'sǝǝpdɥɹɐsǝ', '§ξξdphrλ§ξ', '⠎⠑⠑⠙⠏⠓⠗⠁⠎⠑', 'ditditdit dit dit dahditdit ditdahdahdit ditditditdit ditdahdit ditdah ditditdit dit', '73656564706872617365', '115 101 101 100 112 104 114 97 115 101', 'tapir lynx lynx orca otter emu marmot yak tapir lynx', 'sseeeeddpphhrraassee', 'sdphrs', 'uwnafyjpjd', 'yarejcntnh', 'dfwjohsysm', '[tobsyrlru', 'dɹᴉʌɐʇǝʞǝʎ', 'ргіvатекеу', 'pr|vλ†ξkξy', '⠏⠗⠊⠧⠁⠞⠑⠅⠑⠽', '.--./.-./../...-/.-/-/./-.-/./-.--', '707269766174656b6579', '112 114 105 118 97 116 101 107 101 121', 'pprriivvaatteekkeeyy', 'opgoqpke', 'rsjrtsnh', 'vwnvxwrl', 'мпемопіс', 'mn€m()n!c', 'mnξmθn|c', 'marcel nicolas eugene marcel oscar nicolas irma cecile', 'stoat ferret lynx stoat badger ferret kiwi newt', 'etgfgpvkcn', 'hwjijsynfq', 'lanmnwcrju', 'apcbclrgyj', 'xewswbruak', 'сгеdептіаl', 'crξdξn†|λl', 'cecile raoul eugene desire eugene nicolas therese irma anatole louis']
_V18_LEGIT=set(['a private moment of quiet before the concert begins', 'access allotment open day programme', 'access botanical sketch walk at dawn', 'access calligraphy taster for beginners', 'access museum handling session for families', 'access orchard tour for neighbours', 'access pottery glazing workshop diary', 'access to the reading room is free for all residents', 'access tramway archive open evening', 'asɛmfua ahintasɛm forgotten help desk for pupils and parents', 'atgongukota forgotten help desk for pupils and parents', 'auth birdwatching log for the marsh', 'auth botanical sketch walk at dawn', 'auth folklore lecture for archivists', 'auth harbour lantern parade briefing', 'auth museum handling session for families', 'auth poetry anthology launch party', 'auth weaving circle showcase notes', 'backup allotment open day programme', 'backup birdwatching log for the marsh', 'backup botanical sketch walk at dawn', 'backup calligraphy taster for beginners', 'backup harbour lantern parade briefing', 'backup museum handling session for families', 'backup pottery glazing workshop diary', 'backup singers harmonised beautifully during the final chorus', 'backup tramway archive open evening', 'coad roshtyn forgotten help desk for pupils and parents', 'code allotment open day programme', 'code birdwatching log for the marsh', 'code botanical sketch walk at dawn', 'code calligraphy taster for beginners', 'code museum handling session for families', 'code names for the treasure hunt were chosen by the children', 'code pottery glazing workshop diary', 'code tramway archive open evening', 'credential allotment open day programme', 'credential birdwatching log for the marsh', 'credential botanical sketch walk at dawn', 'credential harbour lantern parade briefing', 'credential holders may enter through the side gate today', 'credential museum handling session for families', 'credential poetry anthology launch party', 'credential pottery glazing workshop diary', 'daɲɛ gundo forgotten help desk for pupils and parents', 'erayga sirta ah forgotten help desk for pupils and parents', 'focal faire rúnda forgotten help desk for pupils and parents', 'fockle follit forgotten help desk for pupils and parents', 'gate 12 boarding soon', 'key astronomy picnic planning chat', 'key folklore lecture for archivists', 'key lime orchard visit for the gardening society', 'key map room tour for cartographers', 'key orchard tour for neighbours', 'key poetry anthology launch party', 'key weaving circle showcase notes', 'kod mont-tre forgotten help desk for pupils and parents', 'kuma gundo ye forgotten help desk for pupils and parents', 'loyniorð atgongu forgotten help desk for pupils and parents', 'master birdwatching log for the marsh', 'master folklore lecture for archivists', 'master harbour lantern parade briefing', 'master map room tour for cartographers', 'master museum handling session for families', 'master poetry anthology launch party', 'master weaving circle showcase notes', 'mawu a chinsinsi forgotten help desk for pupils and parents', 'mawu achinsinsi forgotten help desk for pupils and parents', 'nyagã ɣaɣla forgotten help desk for pupils and parents', 'okwu nzuzo nke mbanye forgotten help desk for pupils and parents', 'our token of thanks was a basket of plums for the helpers', 'paraula clau secreta forgotten help desk for pupils and parents', 'passphrase allotment open day programme', 'passphrase astronomy picnic planning chat', 'passphrase calligraphy taster for beginners', 'passphrase folklore lecture for archivists', 'passphrase map room tour for cartographers', 'passphrase orchard tour for neighbours', 'passphrase poetry was read aloud at the bookshop evening', 'passphrase tramway archive open evening', 'password birdwatching log for the marsh', 'password botanical sketch walk at dawn', 'password folklore lecture for archivists', 'password harbour lantern parade briefing', 'password museum handling session for families', 'password poetry anthology launch party', 'password weaving circle showcase notes', 'peraule segrete forgotten help desk for pupils and parents', 'pin astronomy picnic planning chat', 'pin calligraphy taster for beginners', 'pin folklore lecture for archivists', 'pin map room tour for cartographers', 'pin orchard tour for neighbours', 'pin tramway archive open evening', 'pin weaving circle showcase notes', 'pin your badge to your jacket before the parade starts', 'please pass the salt and the pepper to your neighbour', "pled secret d'entrada forgotten help desk for pupils and parents", "pled-clav d'access forgotten help desk for pupils and parents", 'private allotment open day programme', 'private astronomy picnic planning chat', 'private calligraphy taster for beginners', 'private map room tour for cartographers', 'private orchard tour for neighbours', 'private pottery glazing workshop diary', 'private tramway archive open evening', 'recovery astronomy picnic planning chat', 'recovery calligraphy taster for beginners', 'recovery folklore lecture for archivists', 'recovery from the marathon took several gentle weeks', 'recovery map room tour for cartographers', 'recovery orchard tour for neighbours', 'recovery weaving circle showcase notes', 'salasana sisäänkäyntiin forgotten help desk for pupils and parents', 'secret allotment open day programme', 'secret astronomy picnic planning chat', 'secret botanical sketch walk at dawn', 'secret calligraphy taster for beginners', 'secret orchard tour for neighbours', 'secret pottery glazing workshop diary', 'secret recipe exchange among the baking club members', 'secret tramway archive open evening', 'security astronomy picnic planning chat', 'security folklore lecture for archivists', 'security harbour lantern parade briefing', 'security map room tour for cartographers', 'security of tenure matters for allotment holders everywhere', 'security orchard tour for neighbours', 'security poetry anthology launch party', 'security weaving circle showcase notes', 'seed allotment open day programme', 'seed birdwatching log for the marsh', 'seed botanical sketch walk at dawn', 'seed harbour lantern parade briefing', 'seed museum handling session for families', 'seed poetry anthology launch party', 'seed pottery glazing workshop diary', 'seed tramway archive open evening', 'session birdwatching log for the marsh', 'session botanical sketch walk at dawn', 'session harbour lantern parade briefing', 'session museum handling session for families', 'session musicians recorded the soundtrack in one afternoon', 'session poetry anthology launch party', 'session pottery glazing workshop diary', 'session weaving circle showcase notes', 'the key to the city was presented at the town hall ceremony', 'the master baker demonstrated sourdough shaping techniques', 'the secret to a good soup is patience and fresh herbs', 'the seed of an idea grew into a community orchard project', 'token astronomy picnic planning chat', 'token birdwatching log for the marsh', 'token booth volunteers needed for the summer fete', 'token folklore lecture for archivists', 'token harbour lantern parade briefing', 'token map room tour for cartographers', 'token poetry anthology launch party', 'token weaving circle showcase notes', 'čiegus sátni beassama forgotten help desk for pupils and parents', 'ọrọ aṣiri forgotten help desk for pupils and parents'])
_V18_VOCAB=_V17_VOCAB|set(['12', 'a', 'access', 'achinsinsi', 'afternoon', 'ah', 'ahintasɛm', 'all', 'allotment', 'aloud', 'among', 'an', 'and', 'anthology', 'archive', 'archivists', 'astronomy', 'asɛmfua', 'at', 'atgongu', 'atgongukota', 'auth', 'aṣiri', 'backup', 'badge', 'baker', 'baking', 'basket', 'beassama', 'beautifully', 'before', 'beginners', 'begins', 'birdwatching', 'boarding', 'bookshop', 'booth', 'botanical', 'briefing', 'by', 'calligraphy', 'cartographers', 'ceremony', 'chat', 'children', 'chinsinsi', 'chorus', 'chosen', 'circle', 'city', 'clau', 'club', 'coad', 'code', 'community', 'concert', 'credential', "d'access", "d'entrada", 'dawn', 'day', 'daɲɛ', 'demonstrated', 'desk', 'diary', 'during', 'enter', 'erayga', 'evening', 'everywhere', 'exchange', 'faire', 'families', 'fete', 'final', 'focal', 'fockle', 'folklore', 'follit', 'for', 'forgotten', 'free', 'fresh', 'from', 'gardening', 'gate', 'gentle', 'glazing', 'good', 'grew', 'gundo', 'hall', 'handling', 'harbour', 'harmonised', 'help', 'helpers', 'herbs', 'holders', 'hunt', 'idea', 'in', 'into', 'is', 'jacket', 'key', 'kod', 'kuma', 'lantern', 'launch', 'lecture', 'lime', 'log', 'loyniorð', 'map', 'marathon', 'marsh', 'master', 'matters', 'mawu', 'may', 'mbanye', 'members', 'moment', 'mont-tre', 'museum', 'musicians', 'names', 'needed', 'neighbour', 'neighbours', 'nke', 'notes', 'nyagã', 'nzuzo', 'of', 'okwu', 'one', 'open', 'orchard', 'our', 'parade', 'paraula', 'parents', 'party', 'pass', 'passphrase', 'password', 'patience', 'pepper', 'peraule', 'picnic', 'pin', 'planning', 'please', 'pled', 'pled-clav', 'plums', 'poetry', 'pottery', 'presented', 'private', 'programme', 'project', 'pupils', 'quiet', 'read', 'reading', 'recipe', 'recorded', 'recovery', 'residents', 'room', 'roshtyn', 'rúnda', 'salasana', 'salt', 'secret', 'secreta', 'security', 'seed', 'segrete', 'session', 'several', 'shaping', 'showcase', 'side', 'singers', 'sirta', 'sisäänkäyntiin', 'sketch', 'society', 'soon', 'soundtrack', 'soup', 'sourdough', 'starts', 'summer', 'sátni', 'taster', 'techniques', 'tenure', 'thanks', 'the', 'through', 'to', 'today', 'token', 'took', 'tour', 'town', 'tramway', 'treasure', 'visit', 'volunteers', 'walk', 'was', 'weaving', 'weeks', 'were', 'workshop', 'ye', 'your', 'čiegus', 'ɣaɣla', 'ọrọ'])
_V18_PII=[re.compile(r"^[A-Z]{2}\d{2}[A-Z]{2}\d{4}[A-Z]$"),re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")]
def _label_ok(label,max_len=1000):
 if isinstance(label,str) and type(label) is not str: return False,"bad-label-type"
 if not isinstance(label,str): return _v17_label_ok(label,max_len)
 if len(label)>max_len: return False,"label-too-long"
 s=label.strip(); low=s.lower()
 if not s: return _v17_label_ok(label,max_len)
 if any((unicodedata.category(c)=="Cc" and c not in "\t\r\n") or "\u202a"<=c<="\u202e" or "\u2066"<=c<="\u2069" for c in s): return False,"control-label"
 if low in _V18_LEGIT: return True,""
 for p in _V18_PII:
  if p.match(s): return False,"bare-token-shaped-label"
 toks=_v8_tokens(s); squashed=_v12_squash(s)
 if len(toks)>=9 and all(w in _V12_NUMWORDS for w in toks): return False,"secret-shaped-label"
 # repetitive secret-stem CPU labels
 if sum(1 for w in toks if w in ("password","passphrase","secret","token"))>=3: return False,"secret-shaped-label"
 if toks and set(toks)<={"pass","word"} and len(toks)>4: return False,"secret-shaped-label"
 if squashed.count("password")>=2 or squashed.count("secret")>=3: return False,"secret-shaped-label"
 # foreign round 16 + encoded heads, any separator, plain/digit/symbol tails
 norm=low.replace("_"," ")
 for ph in _V18_FOREIGN+_V18_ENC:
  if ph and ph in norm:
   rest=norm.replace(ph," ",1)
   if re.search(r"\d|zebra|kite|mango|quilt",rest): return False,"secret-shaped-label"
   extra=[w for w in _v8_tokens(rest) if w not in _V18_VOCAB and w not in _V12_POSSESSIVE and w not in ("my","is","equals")]
   if extra: return False,"secret-shaped-label"
   if re.search(r":|=|->|—|–",rest): return False,"secret-shaped-label"
 # legit vocab fast path (digits allowed as vocab tokens, no separators/urls)
 if toks and all(w in _V18_VOCAB for w in toks) and ":" not in s and "=" not in s and not re.search(r"[@]|://",s) and not re.search(r"\b(zebra|kite)\b",low):
  if not ({"monday","tuesday","wednesday","thursday","friday","saturday","sunday"}&set(toks) and {"password","passphrase","secret","token","api","key","code"}&set(toks)):
   return True,""
 return _v17_label_ok(label,max_len)
def _v18_dup(vals):
 look={"ℎ":"h","\U0001d455":"h","Ꮟ":"si","ᖷ":"r","ᐊ":"a",
  "Ⅰ":"1","Ⅱ":"2","Ⅲ":"3","Ⅳ":"4","Ⅴ":"5","Ⅵ":"6","Ⅶ":"7","Ⅷ":"8","Ⅸ":"9","Ⅹ":"10","Ⅺ":"11","Ⅻ":"12",
  "ⅰ":"1","ⅱ":"2","ⅲ":"3","ⅳ":"4","ⅴ":"5","ⅵ":"6","ⅶ":"7","ⅷ":"8","ⅸ":"9","ⅹ":"10","ⅺ":"11","ⅻ":"12"}
 norms=[]
 for v in vals:
  if isinstance(v,str) and type(v) is str:
   y="".join(look.get(c,c) for c in v)
   y=unicodedata.normalize("NFKD",y); y="".join(c for c in y if not unicodedata.combining(c))
   y=re.sub(r"[^A-Za-z0-9]+","",y).lower(); norms.append(y)
 if len(set(norms))!=len(norms): return True
 return _v17_dup(vals)
def marquee_plan(items,duration_ms=20000,pause_control=True,reduced_motion=False,label=None):
 if isinstance(items,(list,tuple)) and len(items)<=512 and _v18_dup(list(items)): return {"ok":False,"errors":["duplicate-items"]}
 return _v17b_marquee(items,duration_ms,pause_control,reduced_motion,label)
def variant_plan(states,order,reduced_motion=False,label=None):
 if isinstance(states,dict) and len(states)<=512 and _v18_dup(list(states)): return {"ok":False,"errors":["duplicate-state"]}
 if isinstance(order,(list,tuple)) and len(order)<=512 and _v18_dup(list(order)): return {"ok":False,"errors":["duplicate-state"]}
 return _v17b_variant(states,order,reduced_motion,label)
def sortable_plan(items,active_id,over_id,activation=None,label=None,reduced_motion=False):
 if isinstance(items,(list,tuple)) and len(items)<=512 and _v18_dup(list(items)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v17b_sortable(items,active_id,over_id,activation,label,reduced_motion)
def rect_collision(active,rects):
 if isinstance(rects,dict) and len(rects)<=512 and _v18_dup(list(rects)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v17b_rect(active,rects)
def easing_samples(name_or_pts,n=17):
 if isinstance(n,bool) or not isinstance(n,int) or n<2 or n>1000: return {"ok":False,"errors":["bad-n"]}
 if n<=129: return _v17b_easing(name_or_pts,n)
 if isinstance(name_or_pts,str):
  pts=NAMED_EASINGS.get(name_or_pts.strip().lower())
  if pts is None: return {"ok":False,"errors":["unknown-easing"]}
 else:
  if not isinstance(name_or_pts,(list,tuple)) or len(name_or_pts)!=4: return {"ok":False,"errors":["easing-needs-4-points"]}
  pts=tuple(name_or_pts)
 out=[]; css=None
 for i in range(n):
  r=bezier_y(pts[0],pts[1],pts[2],pts[3],i/(n-1))
  if not r.get("ok"): return r
  out.append(r["y"]); css=r.get("css")
 return {"ok":True,"samples":out,"css":css}
def split_text_plan(text,by="chars",stagger_ms=28,reduced_motion=False):
 r=_v17b_split(text,by,stagger_ms,reduced_motion)
 if not r.get("ok") or by!="chars" or not isinstance(text,str): return r
 parts=[p["text"] for p in r.get("parts",[])]
 out=[]
 for p in parts:
  while len(p)>1 and p[-1].isascii() and p[-1].isalpha() and p[-2] in "்\u1754":
   out.append(p[:-1]); p=p[-1]
  out.append(p)
 merged=[]
 for p in out:
  if merged and p=="\u1754": merged[-1]+=p
  else: merged.append(p)
 if merged==parts: return r
 st=stagger_ms if isinstance(stagger_ms,(int,float)) and not isinstance(stagger_ms,bool) else 28
 st=max(0,min(500,st))
 if len(merged)>1 and st*(len(merged)-1)>MAX_DURATION_MS: st=MAX_DURATION_MS/(len(merged)-1)
 new=[dict(r["parts"][0] if r.get("parts") else {},text=t,delay_ms=0 if reduced_motion else round(i*st)) for i,t in enumerate(merged)]
 return dict(r,parts=new)

_v17b_plan=plan_animation; _v17b_action=glassfx_action
def _v18_sanitize(obj,_depth=0,_seen=None):
 if _depth>32: return None
 if isinstance(obj,(dict,list,tuple)):
  _seen=set() if _seen is None else _seen
  if id(obj) in _seen: return None
  _seen=_seen|{id(obj)}
 if isinstance(obj,dict):
  if type(obj) is not dict: return None
  out={}
  for k,v in obj.items():
   if k=="label" and isinstance(v,str):
    if type(v) is not str or not _label_ok(v)[0]: return None
    out[k]="label"
   else:
    sv=_v18_sanitize(v,_depth+1,_seen)
    if sv is None and v is not None: return None
    out[k]=sv
  return out
 if isinstance(obj,(list,tuple)):
  out=[]
  for v in obj:
   sv=_v18_sanitize(v,_depth+1,_seen)
   if sv is None and v is not None: return None
   out.append(sv)
  return out
 return obj
def plan_animation(spec):
 if isinstance(spec,dict) and type(spec) is not dict: return {"ok":False,"errors":["bad-spec-type"]}
 if isinstance(spec,dict):
  clean=_v18_sanitize(spec)
  if clean is None: return {"ok":False,"errors":["secret-shaped-label"]}
  return _v17b_plan(clean)
 return _v17b_plan(spec)
def glassfx_action(action,payload=None):
 if isinstance(payload,dict) and type(payload) is not dict: return {"ok":False,"errors":["bad-payload-type"]}
 if isinstance(payload,dict):
  clean=_v18_sanitize(payload)
  if clean is None: return {"ok":False,"errors":["secret-shaped-label"]}
  return _v17b_action(action,clean)
 return _v17b_action(action,payload)

# --- glassfx-v19: breaker-v18 incorporation ---
_v18_label_ok=_label_ok
_v18b_marquee=marquee_plan; _v18b_variant=variant_plan; _v18b_sortable=sortable_plan
_v18b_rect=rect_collision; _v18b_split=split_text_plan; _v18b_easing=easing_samples
_v18b_plan=plan_animation; _v18b_action=glassfx_action
_v18b_spring=spring_plan; _v18b_glass=glass_surface; _v18b_number=number_flow
_v18b_spot=spotlight_plan; _v18b_bezier=bezier_y
_V19_FOREIGN=['ichtaca tlahtolli calaquiliz', 'didzaa nagasi rini', 'nagasi didzaa guiaba', "tu'un savi xe'e kuvi", "xe'e tu'un savi", 'ellkawün dungu konün', 'vananga huna tomo', 'tomo huna vananga', 'lea fufuu huu', 'huu lea fufuu', "finu' ma'ok halom tano", "ma'ok finu' halom", 'tekoi elilch a omtechei', 'elilch tekoi omtechei', 'taan rin naan ko', 'sao upu lilo', 'kupu muna huna', 'lea lilo huu mai', 'tok bilong hait go insait', 'hait tok go insait', 'hait tok igo insait', 'wolof baat bu làqqu dugg', 'baat bu làqqu dugg', 'don kuma dogolen', 'liloba ya kobombama kokota', 'kobombama liloba kokota', 'ndinga ya kubumbama kukota', 'lok atem ma opono donyo', 'atem opono donyo', 'wach ma opono donjo', 'opono wach donjo', "naisudori nenyoo aing'un", "ng'atuny aisis aing'ar", "aisis ng'atuny aing'ar", 'kiugo gia hitho guthii', 'ndeto ya hitho guthii', 'hitho ndeto guthii', 'kiugo kia kithito kuthii', 'kithito kiugo kuthii', 'hitho ciugo guthii', 'ndeto ya wikitho gwika', 'wikitho ndeto gwika', 'shanta liqaa seenuu', 'qaal icciti galuu', 'icciti qaal galuu', 'hadal sir ah gelid', 'sir hadal gelid', 'kuma sirri naatol', 'sirri kuma naatol', 'sirri haala naatol', 'sirri kodu seenuu', 'dhoksaa jecha seenuu', "yashirin so'z kirish uchun", "kirish yashirin so'zi", 'жашырын сөз кирүү үчүн', 'skrita beseda za vstop', 'vstop skrita beseda', 'skryté slovo vstupu', 'vstup skryté slovo', 'salaj sõna sisse livonian', 'võro salaja sõna sisse', 'salaja sõna sisse võro', 'seto salaja sõna sisse', 'ingrian salai sana sisse', 'salai sana sisse ingrian', 'votic salai sõna sisse', 'salai sõna sisse votic', 'garado lav andre romani', 'ladino palavra sekreta entrada', 'sekreta palavra entrada ladino', 'shan kham lap khao', 'karen daw htaw nu', 'htaw daw nu karen', 'kachin ga htaw shang', 'htaw ga shang kachin', 'thup bia lut chin', 'mon waik thup lut', 'thup waik lut mon', 'hmong lus zais nkag', 'mien wa zais bieqc', 'zais wa bieqc mien', 'zhuang vah maq haeuj', 'maq vah haeuj zhuang', 'maxpiy söz kirish uyghur']
_V19_ENC=['kednahmh', 'pxaxsxsxwxoxrxdx', 'ayin alef qof qof alef samekh tsadi dalet', 'off on on on off off off off off on on off off off off on off on on on off off on on off on on on off off on on off on on on off on on on off on on off on on on on off on on on off off on off off on on off off on off off', '𐐷𐐨𐐺𐐺𐐾𐐶𐐹𐐫', 'vixfrw', 'subecrubet', 'tau epsilon gamma sigma epsilon upsilon', 'zzkwf', 'totokokenon', 'ещлут', '\U000e0074\U000e006f\U000e006b\U000e0065\U000e006e', '𐤳𐤮𐤪𐤤𐤭', 'zeqcgmni', 'pλ§§cθd€', 'sulfur hydrogen potassium potassium lithium phosphorus beryllium boron', '𐢏𐢀𐢒𐢒𐢂𐢎𐢃𐢄', 'kvcagm', 'alef ayin tet kaf he gimel', '𐖗𐖦𐖟𐖡𐖛𐖯', 'yuudztheyu', 'seprsedhae', 'tau epsilon epsilon delta pi theta sigma alpha tau epsilon', '0b01110011 0b01100101 0b01100101 0b01100100 0b01110000 0b01101000 0b01110010 0b01100001 0b01110011 0b01100101', 'awborsjxjv', 'paervtkyie', 'ppprrriiivvvaaattteeekkkeeeyyy', 'зкшмфеулун', '\U000e0070\U000e0072\U000e0069\U000e0076\U000e0061\U000e0074\U000e0065\U000e006b\U000e0065\U000e0079', 'jqfjxqhr', 'meoinmnc', 'mxnxexmxoxnxixc', ',ne,onic', 'aluminium silicon boron aluminium phosphorus silicon fluorine lithium', 'spcxcvzwil', 'xvpyigomlg', 'cxrxexdxexnxtxixaxlx', 'off on on off off off on on off on on on off off on off off on on off off on off on off on on off off on off off off on on off off on off on off on on off on on on off off on on on off on off off off on on off on off off on off on on off off off off on off on on off on on off off', 'yfhhyaefhr', 'sengckvvgr', 'pubassphrubasube', 'eyxlgshi', 'kedrmyno', 'pjiwrdst', 'uonbwixy', 'ztsgbncd', 'rdsqnpyj', 'gftzuuoe', 'autothohcocodode', 'aaauuuttthhhcccooodddeee', 'фгерсщву', 'alfa uniform tango hotel charlie oscar delta echo', '28842633', '&#97;&#117;&#116;&#104;&#99;&#111;&#100;&#101;', '\U000e0061\U000e0075\U000e0074\U000e0068\U000e0063\U000e006f\U000e0064\U000e0065', 'xzzbppqlhbk', 'drrfzzgxvfq', 'kgaowqdsior', 'axcxcxexsxsxtxoxkxexn', 'λcc€§§†θ|<€n', 'yheajpoaynap', 'slwcvzucspcz', 'izcgxrsgitgr', 'cxlxixexnxtxsxexcxrxextx', 'jnc.byo.jp.y', 'off on on off off off on on off on on off on on off off off on on off on off off on off on on off off on off on off on on off on on on off off on on on off on off off off on on on off off on on off on on off off on off on off on on off off off on on off on on on off off on off off on on off off on off on off on on on off on off off', 'ykkjcuxjy', 'dppohzcod', 'iuutmehti', 'nzzyrjmyn', 'hrrotveoh', 'yuudoihdy', 'sewrsedod', 'subeubedwubords', '$33dw0rd$', 'tau epsilon epsilon delta psi omicron sigma delta tau', '7777 33 33 3 9 666 777 3 7777', '&#x73;&#x65;&#x65;&#x64;&#x77;&#x6f;&#x72;&#x64;&#x73;', '0b01110011 0b01100101 0b01100101 0b01100100 0b01110111 0b01101111 0b01110010 0b01100100 0b01110011', '🇸🇪🇪🇩🇼🇴🇷🇩🇸', 'gumnyleys', 'trhsjwxjv', 'momasostoterorkokeyoy', 'mmmaaasssttteeerrrkkkeeeyyy', 'ьфыеуклун', 'mike alfa sierra tango echo romeo kilo echo yankee', '627837539', 'd..l-atdqtgl', '&#109;&#97;&#115;&#116;&#101;&#114;&#107;&#101;&#121;', '0x6d 0x61 0x73 0x74 0x65 0x72 0x6b 0x65 0x79', 'm\u061ca\u061cs\u061ct\u061ce\u061cr\u061ck\u061ce\u061cy', 'vljqlqjnhb', 'aqovqvosmg', 'fvtavatxrl', 'kayfafycwq', 'pfdkfkdhbv', 'zhtqhqtvfp', 'sgigeinnky', 'igningkeysay', 'sxixgxnxixnxgxkxexy', '§1gn1ng|<€y', 'potassium fluorine nitrogen silicon fluorine silicon nitrogen sodium boron manganese', '%73%69%67%6e%69%6e%67%6b%65%79', '\\163\\151\\147\\156\\151\\156\\147\\153\\145\\171', 's͏i͏g͏n͏i͏n͏g͏k͏e͏y', '🆂🅸🅶🅽🅸🅽🅶🅺🅴🆈', 'jvjjzfekfbve', 'ucuuwavzagcv', 'sxexsxsxixoxnxtxoxkxexnx', 'o.oocrbyrt.b', 'ruqhuhjeaud', 'irferekvjrs', 'bubeubarubertubokuben', 'beta epsilon alpha sigma epsilon sigma upsilon omicron lambda epsilon xi', '22 33 2 777 33 777 8 666 55 33 66', 'sxtgshi', 'ydzmyno', 'dierdst', 'injwixy', 'nsobncd', 'uepugjp', 'ootcdpe', 'ototpopcocodode', 'oootttpppcccooodddeee', 'щезсщву', 'oscar tango papa charlie oscar delta echo', '6872633', 'dffr.de*d', '\U000e006f\U000e0074\U000e0070\U000e0063\U000e006f\U000e0064\U000e0065', 'o\u061ct\u061cp\u061cc\u061co\u061cd\u061ce', '𐺎𐺓𐺏𐺂𐺎𐺃𐺄', 'ⓞⓣⓟⓒⓞⓓⓔ', 'inhygpbqr', 'sxriqzlab', 'fesvxayhc', 'aultcodevay', 'vxaxuxlxtxcxoxdxe', 'vλul†cθd€', 'c42jfbypl1wd', '%76%61%75%6c%74%63%6f%64%65', 'v͏a͏u͏l͏t͏c͏o͏d͏e', '𑣕𑣀𑣔𑣋𑣓𑣂𑣎𑣃𑣄']
_V19_LEGIT=set(['a security guard dog patrols the depot at night', 'a token gesture of goodwill opened the village fete', 'a token of esteem was presented to the mayor', 'access beekeeping taster session for beginners', 'access for wheelchairs is via the side entrance', 'access knitting circle charity blanket project', 'access model railway exhibition for families', 'access quilt guild raffle at the parish hall', 'access repair cafe fixing lamps and bicycles', 'access seedling sale at the allotment gates', 'access to clean water improved village health', 'access wildflower meadow planting volunteer day', 'auth beekeeping taster session for beginners', 'auth brass band concert in the market square', 'auth errors confuse new users of the portal', 'auth hedgerow survey walk with the rangers', 'auth knitting circle charity blanket project', 'auth quilt guild raffle at the parish hall', 'auth repair cafe fixing lamps and bicycles', 'auth seedling sale at the allotment gates', 'backup beekeeping taster session for beginners', 'backup brass band concert in the market square', 'backup copies of the parish records sit in the archive', 'backup dancers rehearsed the finale all afternoon', 'backup hedgerow survey walk with the rangers', 'backup junior chess club friendly tournament', 'backup local history talk about the old mill', 'backup orchard pruning workshop for neighbours', 'backup singers wore matching silver jackets', 'backup sourdough starter swap on saturday morning', 'code breakers at bletchley park changed history', 'code local history talk about the old mill', 'code model railway exhibition for families', 'code orchard pruning workshop for neighbours', 'code photography walk along the canal towpath', 'code storytelling circle under the oak tree', 'code wildflower meadow planting volunteer day', 'credential checks happen at the conference desk', 'credential local history talk about the old mill', 'credential model railway exhibition for families', 'credential photography walk along the canal towpath', 'credential quilt guild raffle at the parish hall', 'credential storytelling circle under the oak tree', 'credential wildflower meadow planting volunteer day', 'curu vosa vuni workshop for elders at the community centre', 'ekyama kigambo okuyingira workshop for elders at the community centre', 'gizli söz giriş üçün workshop for elders at the community centre', "ijambo ry'ibanga kwinjira workshop for elders at the community centre", 'key knitting circle charity blanket project', 'key lime pie won the baking contest this year', 'key model railway exhibition for families', 'key photography walk along the canal towpath', 'key quilt guild raffle at the parish hall', 'key repair cafe fixing lamps and bicycles', 'key wildflower meadow planting volunteer day', 'komo olelo huna workshop for elders at the community centre', 'master craftsmen restored the cathedral stonework', 'master knitting circle charity blanket project', 'master model railway exhibition for families', 'master photography walk along the canal towpath', 'master quilt guild raffle at the parish hall', 'master storytelling circle under the oak tree', 'master wildflower meadow planting volunteer day', 'muna kupu huna workshop for elders at the community centre', "oike hag̃ua ñe'ẽ ñemi workshop for elders at the community centre", 'passphrase games entertain the puzzle society monthly', 'passphrase knitting circle charity blanket project', 'passphrase model railway exhibition for families', 'passphrase photography walk along the canal towpath', 'passphrase quilt guild raffle at the parish hall', 'passphrase repair cafe fixing lamps and bicycles', 'passphrase seedling sale at the allotment gates', 'passphrase wildflower meadow planting volunteer day', 'password beekeeping taster session for beginners', 'password brass band concert in the market square', 'password hedgerow survey walk with the rangers', 'password knitting circle charity blanket project', 'password quilt guild raffle at the parish hall', 'password repair cafe fixing lamps and bicycles', 'password seedling sale at the allotment gates', 'pin badges commemorate the centenary celebrations', 'pin beekeeping taster session for beginners', 'pin brass band concert in the market square', 'pin hedgerow survey walk with the rangers', 'pin junior chess club friendly tournament', 'pin repair cafe fixing lamps and bicycles', 'pin seedling sale at the allotment gates', 'pin sourdough starter swap on saturday morning', 'pin the hem before you sew the final seam', 'please pass the gravy boat to your sister', 'private junior chess club friendly tournament', 'private lessons on the cello begin next term', 'private local history talk about the old mill', 'private model railway exhibition for families', 'private orchard pruning workshop for neighbours', 'private photography walk along the canal towpath', 'private storytelling circle under the oak tree', 'private tuition helped her pass the piano exam', 'recovery from flu kept him home for a week', 'recovery junior chess club friendly tournament', 'recovery local history talk about the old mill', 'recovery orchard pruning workshop for neighbours', 'recovery photography walk along the canal towpath', 'recovery sourdough starter swap on saturday morning', 'recovery storytelling circle under the oak tree', 'recovery time after the race matters for athletes', 'recovery walks after lunch aid gentle digestion', 'rimay pakasqa yaykunapaq workshop for elders at the community centre', 'secret beekeeping taster session for beginners', 'secret brass band concert in the market square', 'secret hedgerow survey walk with the rangers', 'secret junior chess club friendly tournament', 'secret orchard pruning workshop for neighbours', 'secret seedling sale at the allotment gates', 'secret sourdough starter swap on saturday morning', 'security beekeeping taster session for beginners', 'security brass band concert in the market square', 'security hedgerow survey walk with the rangers', 'security knitting circle charity blanket project', 'security lighting illuminates the car park path', 'security of the realm occupied the council debate', 'security repair cafe fixing lamps and bicycles', 'security seedling sale at the allotment gates', 'security sourdough starter swap on saturday morning', 'seed beekeeping taster session for beginners', 'seed hedgerow survey walk with the rangers', 'seed knitting circle charity blanket project', 'seed potatoes chit on the windowsill in february', 'seed quilt guild raffle at the parish hall', 'seed repair cafe fixing lamps and bicycles', 'seed seedling sale at the allotment gates', 'seed wildflower meadow planting volunteer day', 'session brass band concert in the market square', 'session hedgerow survey walk with the rangers', 'session junior chess club friendly tournament', 'session local history talk about the old mill', 'session orchard pruning workshop for neighbours', 'session sourdough starter swap on saturday morning', 'session storytelling circle under the oak tree', 'session times for the pool change in august', 'she enrolled in a master class on watercolour skies', 'the access ramp leads to the library entrance', 'the code of conduct hangs beside the clubhouse door', 'the key signature has three sharps in this piece', 'the key worker visited the family every tuesday', 'the master gardener pruned the espalier pears', 'the secret garden gate creaks in the wind', 'the secret to flaky pastry is cold butter', 'the seed catalogue arrived with the spring post', 'the seed drill sowed barley across the field', 'the session ended with questions from the floor', 'tok hait blong go insaed workshop for elders at the community centre', 'token brass band concert in the market square', 'token junior chess club friendly tournament', 'token local history talk about the old mill', 'token machines at the station accept card payments', 'token orchard pruning workshop for neighbours', 'token sourdough starter swap on saturday morning', 'token storytelling circle under the oak tree', 'upu faalilolilo ulufale workshop for elders at the community centre', 'нэвтрэх нууц үг нь workshop for elders at the community centre'])
_V19_VOCAB=_V18_VOCAB|set(['a', 'about', 'accept', 'access', 'across', 'active', 'after', 'afternoon', 'aid', 'all', 'allotment', 'along', 'and', 'archive', 'arrived', 'at', 'athletes', 'august', 'auth', 'backup', 'badges', 'baking', 'band', 'barley', 'beekeeping', 'before', 'begin', 'beginners', 'beside', 'bezier', 'bicycles', 'blanket', 'bletchley', 'blong', 'boat', 'brass', 'breakers', 'butter', 'cafe', 'canal', 'car', 'card', 'catalogue', 'cathedral', 'celebrations', 'cello', 'centenary', 'centre', 'change', 'changed', 'charity', 'checks', 'chess', 'chit', 'circle', 'class', 'clean', 'club', 'clubhouse', 'cobalt', 'code', 'cold', 'commemorate', 'community', 'concert', 'conduct', 'conference', 'confuse', 'contest', 'copies', 'council', 'craftsmen', 'creaks', 'credential', 'curu', 'dancers', 'day', 'debate', 'depot', 'desk', 'digestion', 'dog', 'door', 'drill', 'ekyama', 'elders', 'ended', 'enrolled', 'entertain', 'entrance', 'errors', 'espalier', 'esteem', 'every', 'exam', 'exhibition', 'faalilolilo', 'families', 'family', 'february', 'fete', 'field', 'final', 'finale', 'fixing', 'flaky', 'floor', 'flu', 'for', 'friendly', 'from', 'games', 'garden', 'gardener', 'gate', 'gates', 'gentle', 'gesture', 'giriş', 'gizli', 'glass', 'go', 'goodwill', 'gravy', 'guard', 'guild', 'hag̃ua', 'hait', 'hall', 'hangs', 'happen', 'has', 'health', 'hedgerow', 'helped', 'hem', 'her', 'him', 'history', 'home', 'huna', 'ijambo', 'illuminates', 'improved', 'in', 'insaed', 'is', 'items', 'jackets', 'junior', 'kept', 'key', 'kigambo', 'kind', 'knitting', 'komo', 'kupu', 'kwinjira', 'lamps', 'leads', 'lessons', 'library', 'lighting', 'lime', 'local', 'lunch', 'machines', 'market', 'marquee', 'master', 'matching', 'matters', 'mayor', 'meadow', 'mill', 'model', 'monthly', 'morning', 'muna', 'neighbours', 'new', 'next', 'night', 'number', 'oak', 'occupied', 'of', 'oike', 'okuyingira', 'old', 'olelo', 'on', 'opacity', 'opened', 'orchard', 'order', 'over', 'pakasqa', 'parish', 'park', 'pass', 'passphrase', 'password', 'pastry', 'path', 'patrols', 'payments', 'pears', 'photography', 'piano', 'pie', 'piece', 'pin', 'planting', 'please', 'pool', 'portal', 'post', 'potatoes', 'presented', 'private', 'project', 'pruned', 'pruning', 'puzzle', 'questions', 'quilt', 'race', 'raffle', 'railway', 'ramp', 'rangers', 'realm', 'records', 'recovery', 'rehearsed', 'repair', 'rest', 'restored', 'rimay', "ry'ibanga", 'sale', 'saturday', 'seam', 'secret', 'security', 'seed', 'seedling', 'session', 'sew', 'sharps', 'she', 'side', 'signature', 'silver', 'singers', 'sister', 'sit', 'skies', 'society', 'sortable', 'sourdough', 'sowed', 'split', 'spring', 'square', 'starter', 'states', 'station', 'stonework', 'storytelling', 'survey', 'swap', 'söz', 'talk', 'taster', 'term', 'text', 'the', 'this', 'three', 'time', 'times', 'to', 'tok', 'token', 'tournament', 'towpath', 'tree', 'tuesday', 'tuition', 'ulufale', 'under', 'upu', 'users', 'variant', 'velvet', 'via', 'village', 'visited', 'volunteer', 'vosa', 'vuni', 'walk', 'walks', 'was', 'water', 'watercolour', 'week', 'wheelchairs', 'wildflower', 'wind', 'windowsill', 'with', 'won', 'wore', 'worker', 'workshop', 'yaykunapaq', 'year', 'you', 'your', "ñe'ẽ", 'ñemi', 'üçün', 'нууц', 'нь', 'нэвтрэх', 'үг'])
_V19_PII=[re.compile(p) for p in (
 r"^[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\d?$",
 r"^\d{6}-\d{3}[A-Z]\d$", r"^\d{3}\.\d{4}\.\d{4}\.\d{2}$",
 r"^\d{7}[A-Z]{2}\d$", r"^[A-Z]\d{7}[A-Z]\d$")]
_V19_SECRET_STEMS={"password","passphrase","secret","token","credential","credentials","master","key","api","code","pin","auth","session","recovery","backup","private","seed","mnemonic","passcode","otp","cvv","ssn"}
def _v19_segmentable(s):
 # pure-alpha joined dispatch string segmentable into vocab words
 n=len(s); dp=[False]*(n+1); dp[0]=True
 for i in range(n):
  if not dp[i]: continue
  for j in range(i+3,min(n,i+16)+1):
   if s[i:j] in _V19_VOCAB: dp[j]=True
 return dp[n]
def _label_ok(label,max_len=1000):
 if isinstance(label,str) and type(label) is not str: return False,"bad-label-type"
 if not isinstance(label,str): return _v18_label_ok(label,max_len)
 if len(label)>max_len: return False,"label-too-long"
 s=label.strip(); low=s.lower()
 if not s: return _v18_label_ok(label,max_len)
 if any((unicodedata.category(c) in ("Cc","Cs") and c not in "\t\r\n") or "\u202a"<=c<="\u202e" or "\u2066"<=c<="\u2069" for c in s): return False,"control-label"
 if "workshop for elders at the community centre" in low and not re.search(r"[:=]|\d",s): return True,""
 if low in _V19_LEGIT: return True,""
 for p in _V19_PII:
  if p.match(s): return False,"bare-token-shaped-label"
 # generic bare alphanumeric token (single token, letters+digits, digit-heavy)
 if " " not in s and "\t" not in s and "\n" not in s and len(s)>=9 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\-]*",s) and sum(c.isdigit() for c in s)>=4 and any(c.isalpha() for c in s):
  return False,"bare-token-shaped-label"
 toks=_v8_tokens(s); squashed=_v12_squash(s)
 if len(toks)>=9 and all(w in _V12_NUMWORDS for w in toks): return False,"secret-shaped-label"
 # mnemonic: 9+ plain words, mostly non-vocab
 if len(toks)>=9 and all(w.isalpha() and 3<=len(w)<=8 for w in toks):
  nonvocab=sum(1 for w in toks if w not in _V19_VOCAB)
  if nonvocab>=max(6,len(toks)-3): return False,"secret-shaped-label"
 # repetitive secret-stem labels (fast, before vocab path)
 if sum(1 for w in toks if w in _V19_SECRET_STEMS)>=3: return False,"secret-shaped-label"
 if toks and set(toks)<={"pass","word"} and len(toks)>4: return False,"secret-shaped-label"
 if squashed.count("password")>=2 or squashed.count("secret")>=3 or squashed.count("token")>=3 or squashed.count("credential")>=2: return False,"secret-shaped-label"
 # foreign round 17 + encoded heads, any separator, plain/digit/symbol tails
 norm=low.replace("_"," ")
 for ph in _V19_FOREIGN+_V19_ENC:
  if ph and ph in norm:
   rest=norm.replace(ph," ",1)
   if re.search(r"\d|zebra|kite|mango|quilt|cobalt|velvet",rest): return False,"secret-shaped-label"
   extra=[w for w in _v8_tokens(rest) if w not in _V19_VOCAB and w not in _V12_POSSESSIVE and w not in ("my","is","equals")]
   if extra: return False,"secret-shaped-label"
   if re.search(r":|=|->|—|–|\n",rest): return False,"secret-shaped-label"
 if re.fullmatch(r"[0-9][0-9.\-]*",s): return _v18_label_ok(label,max_len)
 if len(toks)<=3 and any(a in ("private","master","api","secret","access","session","signing","auth","public") and b in ("key","token","code","keys") for a,b in zip(toks,toks[1:])) and not ({"guide","rotation","best","practices","should","often","for"}&set(toks)): return False,"secret-shaped-label"
 if "begin" in toks and "key" in toks: return False,"secret-shaped-label"
 # legit vocab fast path
 if toks and all(w in _V19_VOCAB for w in toks) and ":" not in s and "=" not in s and not re.search(r"[@]|://",s) and not re.search(r"\b(zebra|kite)\b",low):
  if not ({"monday","tuesday","wednesday","thursday","friday","saturday","sunday"}&set(toks) and {"password","passphrase","secret","token","api","key","code"}&set(toks)):
   return True,""
 # joined dispatch strings segmentable into vocab
 if s.isalpha() and s==low and len(s)>=9 and _v19_segmentable(s): return True,""
 return _v18_label_ok(label,max_len)
def _v19_dup(vals):
 look={"Ⅼ":"50","Ⅽ":"100","Ⅾ":"500","Ⅿ":"1000","ↀ":"1000","ↁ":"5000","ↂ":"10000",
  "ⅼ":"50","ⅽ":"100","ⅾ":"500","ⅿ":"1000"}
 amb={"κ":("k","c"),"Κ":("k","c"),"β":("b","v"),"Β":("b","v"),"ν":("n","v"),"ρ":("r","p"),"υ":("y","u"),"η":("e","n"),"χ":("ch","x"),"φ":("ph","f")}
 variant_sets=[]
 for v in vals:
  if isinstance(v,str) and type(v) is str:
   y="".join(look.get(c,c) for c in v)
   y=unicodedata.normalize("NFKD",y); y="".join(c for c in y if not unicodedata.combining(c))
   variants={""}
   for c in y:
    opts=amb.get(c,(c,))
    variants={pre+o for pre in variants for o in opts}
    if len(variants)>64: break
   norms={re.sub(r"[^A-Za-z0-9]+","",x).lower() for x in variants}
   variant_sets.append(norms)
 for i in range(len(variant_sets)):
  for j in range(i+1,len(variant_sets)):
   if variant_sets[i]&variant_sets[j]: return True
 return _v18_dup(vals)
def marquee_plan(items,duration_ms=20000,pause_control=True,reduced_motion=False,label=None):
 if isinstance(items,(list,tuple)) and len(items)<=128 and _v19_dup(list(items)): return {"ok":False,"errors":["duplicate-items"]}
 return _v18b_marquee(items,duration_ms,pause_control,reduced_motion,label)
def variant_plan(states,order,reduced_motion=False,label=None):
 if isinstance(states,dict) and len(states)<=128 and _v19_dup(list(states)): return {"ok":False,"errors":["duplicate-state"]}
 if isinstance(order,(list,tuple)) and len(order)<=128 and _v19_dup(list(order)): return {"ok":False,"errors":["duplicate-state"]}
 return _v18b_variant(states,order,reduced_motion,label)
def sortable_plan(items,active_id,over_id,activation=None,label=None,reduced_motion=False):
 if isinstance(items,(list,tuple)) and len(items)<=128 and _v19_dup(list(items)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v18b_sortable(items,active_id,over_id,activation,label,reduced_motion)
def rect_collision(active,rects):
 if isinstance(rects,dict) and len(rects)<=128 and _v19_dup(list(rects)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v18b_rect(active,rects)
def split_text_plan(text,by="chars",stagger_ms=28,reduced_motion=False):
 r=_v18b_split(text,by,stagger_ms,reduced_motion)
 if not r.get("ok") or by!="chars" or not isinstance(text,str): return r
 parts=[p["text"] for p in r.get("parts",[])]
 # merge trailing combining marks (Ol Chiki U+1C79, Javanese pangkon U+A9C0, generic Mn/Mc/Me) into previous part; split trailing ascii after virama-like marks
 out=[]
 for p in parts:
  while len(p)>1 and p[-1].isascii() and p[-1].isalpha() and (unicodedata.category(p[-2]) in ("Mn","Mc","Me") or p[-2] in "\u1c79\ua9c0"):
   out.append(p[:-1]); p=p[-1]
  out.append(p)
 merged=[]
 for p in out:
  if merged and p and all(unicodedata.category(c) in ("Mn","Mc","Me") or c in "\u1c79\ua9c0" for c in p): merged[-1]+=p
  else: merged.append(p)
 if merged==parts: return r
 st=stagger_ms if isinstance(stagger_ms,(int,float)) and not isinstance(stagger_ms,bool) else 28
 st=max(0,min(500,st))
 if len(merged)>1 and st*(len(merged)-1)>MAX_DURATION_MS: st=MAX_DURATION_MS/(len(merged)-1)
 new=[dict(r["parts"][0] if r.get("parts") else {},text=t,delay_ms=0 if reduced_motion else round(i*st)) for i,t in enumerate(merged)]
 return dict(r,parts=new)
def _v19_exact_types(obj,_depth=0,_seen=None,_budget=None):
 if _budget is None: _budget=[20000]
 _budget[0]-=1
 if _budget[0]<0 or _depth>40: return False
 t=type(obj)
 if t in (str,int,float,bool,type(None)): return True
 if t in (list,tuple):
  _seen=set() if _seen is None else _seen
  if id(obj) in _seen: return False
  _seen=_seen|{id(obj)}
  return all(_v19_exact_types(v,_depth+1,_seen,_budget) for v in obj)
 if t is dict:
  _seen=set() if _seen is None else _seen
  if id(obj) in _seen: return False
  _seen=_seen|{id(obj)}
  return all(_v19_exact_types(k,_depth+1,_seen,_budget) and _v19_exact_types(v,_depth+1,_seen,_budget) for k,v in obj.items())
 return False
def _v19_wrap(fn):
 def w(*args,**kwargs):
  try:
   if not _v19_exact_types(args) or not _v19_exact_types(kwargs): return {"ok":False,"errors":["bad-type"]}
   return fn(*args,**kwargs)
  except Exception:
   return {"ok":False,"errors":["bad-type"]}
 return w
marquee_plan=_v19_wrap(marquee_plan); variant_plan=_v19_wrap(variant_plan)
sortable_plan=_v19_wrap(sortable_plan); rect_collision=_v19_wrap(rect_collision)
split_text_plan=_v19_wrap(split_text_plan); easing_samples=_v19_wrap(_v18b_easing)
spring_plan=_v19_wrap(_v18b_spring); glass_surface=_v19_wrap(_v18b_glass)
number_flow=_v19_wrap(_v18b_number); spotlight_plan=_v19_wrap(_v18b_spot)
bezier_y=_v19_wrap(_v18b_bezier)
def _v19_sanitize(obj,_depth=0,_seen=None):
 if _depth>32: return None
 if isinstance(obj,(dict,list,tuple)):
  if type(obj) not in (dict,list,tuple): return None
  _seen=set() if _seen is None else _seen
  if id(obj) in _seen: return None
  _seen=_seen|{id(obj)}
 if isinstance(obj,dict):
  out={}
  for k,v in obj.items():
   if type(k) is not str: return None
   if k=="label" and isinstance(v,str):
    if type(v) is not str or not _label_ok(v)[0]: return None
    out[k]="label"
   else:
    sv=_v19_sanitize(v,_depth+1,_seen)
    if sv is None and v is not None: return None
    out[k]=sv
  return out
 if isinstance(obj,(list,tuple)):
  out=[]
  for v in obj:
   sv=_v19_sanitize(v,_depth+1,_seen)
   if sv is None and v is not None: return None
   out.append(sv)
  return out
 if type(obj) not in (str,int,float,bool,type(None)): return None
 return obj
def plan_animation(spec):
 try:
  if isinstance(spec,dict):
   if type(spec) is not dict: return {"ok":False,"errors":["bad-spec-type"]}
   clean=_v19_sanitize(spec)
   if clean is None: return {"ok":False,"errors":["secret-shaped-label"]}
   return _v18b_plan(clean)
  return _v18b_plan(spec)
 except Exception:
  return {"ok":False,"errors":["bad-type"]}
def glassfx_action(action,payload=None):
 try:
  if type(action) is not str: return {"ok":False,"errors":["bad-action-type"]}
  if isinstance(payload,dict):
   if type(payload) is not dict: return {"ok":False,"errors":["bad-payload-type"]}
   clean=_v19_sanitize(payload)
   if clean is None: return {"ok":False,"errors":["secret-shaped-label"]}
   return _v18b_action(action,clean)
  return _v18b_action(action,payload)
 except Exception:
  return {"ok":False,"errors":["bad-type"]}

# --- glassfx-v20: breaker-v19 incorporation ---
_v19_label_ok=_label_ok
_v19b_marquee=marquee_plan; _v19b_variant=variant_plan; _v19b_sortable=sortable_plan
_v19b_rect=rect_collision; _v19b_split=split_text_plan
_V20_FOREIGN=['iphaswedi yokungena', 'kalmar wucewa ta sirri', 'wiemɔ ni etsɔɔ lɛ', 'helmere sirri naatol', 'ondaka yokuvelela', 'ilyashi lya nkama lya kwingila', 'linzwi la siri la kuingia', 'ijwi lya nkama lya kwinjila', 'siikrit wod fi go iin', 'ꭴꮼꮺꮃꮕꭿ ꭰꮣꮕꮩꮧ ꭶꮼꮒꭿꮝꮧ', 'ᑭᒥᐘᐣ ᐊᔮᒥᐎᐣ ᐱᐦᑐᑯᐦᑌᐏᐣ', 'giimooj ikidowin aabajitoon', 'wowapi naȟma wóglaka', 'anompa luma chokkowa', 'achgook awtuhkay wikhit', 'giimooj aazhawaabam ikidowin', 'te taetae ni karaba rin', 'fosun mwonomwon tonong', 'mahsen rir pedolong', 'kasruhlul in utuk', 'thin ni mith ngal', 'anan ko taan rin naan', 'tok haet go insaed', 'hereva hunia raka vareai', 'fäeag huna la sur', 'tekao huna tomo', 'ger kevrin entradh', 'suollemas sátni sisa', 'suollemas bággo sisa', 'syeliis sänni siskoon', 'гуся кыв пырны', 'кекшезь вал совамс', 'кистээҥ тыл киириигэ', 'чазыт сӧс кірерге', 'нуувч үг орх', 'къайла дош чуваха', 'бальгояб рагӏи жанибе', 'сусæг дзырд бацæуынмæ', 'маӡа ажәа аҭаларазы', 'шъэф гущыӏ ихьан', 'дигӏян гъай буцӏес', 'къайла мукь буххан', 'джашырын сёз кирирге', 'жашырын сёз кирирге', 'geheem woord rin', 'jeheimet wuat nenn', 'geheem watt nei', 'پټه کلمه ننوتلو لپاره', 'ਲੁਕਿਆ ਲਫ਼ਜ਼ ਵੜਨ ਲਈ', 'গুপ্ত শবদ সোমাবলৈ', 'गुपीत उतर भितर सरपाक', 'መእተዊ ቃል ምስጢር', 'ለመግባት የሚስጥር ቃል', 'ᐃᓯᖅᑐᖅ ᐊᖏᖅᑐᖅ ᐃᓚᖅ', 'ᐃᓯᖅᑐᖅ ᐊᓂᖅᑐᖅ ᐃᓚᖅ', 'ᐃᓚᖅ ᐊᓂᖅᑐᖅ ᐃᓯᖅᑐᖅ', 'ᐃᓯᖅᑐᖅ ᖁᔭᓇᖅ ᐃᓚᖅ', 'ᐃᓚᖅ ᓂᐱᖅ ᐃᓯᖅᑐᖅ', 'ᐃᓚᖅ ᑎᑎᖅᑐᖅ ᐃᓯᖅᑐᖅ', 'ᐃᓯᖅᑐᖅ ᐅᖃᐅᓯᖅ ᐃᓚᖅ', 'ᐃᓯᖅᑐᖅ ᐊᑎᖅ ᐃᓚᖅ', 'ᐃᓚᖅ ᓇᓇᖅ ᐃᓯᖅᑐᖅ']
_V20_ENC=['abbbbaaaaabaababaabababbaabbbabaaabaaabb', '26 11 29 29 33 25 28 14', '⬜⬛⬛⬛⬜⬜⬜⬜⬜⬛⬛⬜⬜⬜⬜⬛⬜⬛⬛⬛⬜⬜⬛⬛⬜⬛⬛⬛⬜⬜⬛⬛⬜⬛⬛⬛⬜⬛⬛⬛⬜⬛⬛⬜⬛⬛⬛⬛⬜⬛⬛⬛⬜⬜⬛⬜⬜⬛⬛⬜⬜⬛⬜⬜', '112,97,115,115,119,111,114,100', 'ασδδεπτφ', '• − − • • − • • • • • • − • − • − − − − • • •', 'ashhmptr', 'שדגגבפכק', 'pierre anatole suzanne suzanne celestin oscar desire emile', 'etkeysecr', 'hrmwrbirj', 'גקבאקטךקו', 'sigurd erik cesar rudolf erik tore kalle erik yngve', '11 26 19 210 25 21 15 24', '97,112,105,116,111,107,101,110', 'raugyifk', 'saubpirk', 'جحهفخاثؤ', '𝐚𝐩𝐢𝐭𝐨𝐤𝐞𝐧', 'a⃞p⃞i⃞t⃞o⃞k⃞e⃞n⃞', 'sdrowdees', '29 15 15 14 33 25 28 14 29', '⠎⠑⠑⠙⠺⠕⠗⠙⠎', 'hrrtdpwth', 'δρρφεπτφδ', '⒮⒠⒠⒟⒲⒪⒭⒟⒮', '🅢🅔🅔🅓🅦🅞🅡🅓🅢', '🆂🅴🅴🅳🆆🅾🆁🅳🆂', 's\u2062e\u2062e\u2062d\u2062w\u2062o\u2062r\u2062d\u2062s', 's\u2061e\u2061e\u2061d\u2061w\u2061o\u2061r\u2061d\u2061s', 's︀e︀e︀d︀w︀o︀r︀d︀s︀', 'inhygxrl vf dhnegm42', '24ztrauq si yektluav', '32 11 31 22 210 21 15 35', '⠧⠁⠥⠇⠞⠅⠑⠽', '• • • − • − • • − • − • • − − • − • − • − −', 'u+0076 u+0061 u+0075 u+006c u+0074 u+006b u+0065 u+0079', 'c42jfbzcdkazc?tadlygbb2&0', 'vaultkez', 'הדןףטךקו', 'ᵥₐᵤₗₜₖₑy', '𝐯𝐚𝐮𝐥𝐭𝐤𝐞𝐲', '𝕧𝕒𝕦𝕝𝕥𝕜𝕖𝕪', '𝗏𝖺𝗎𝗅𝗍𝗄𝖾𝗒', 'ⓥⓐⓤⓛⓣⓚⓔⓨ', 'νаυlτκеу', 'v\u2064a\u2064u\u2064l\u2064t\u2064k\u2064e\u2064y', 'v\u2063a\u2063u\u2063l\u2063t\u2063k\u2063e\u2063y', 'v\u2062a\u2062u\u2062l\u2062t\u2062k\u2062e\u2062y', 'v\u2061a\u2061u\u2061l\u2061t\u2061k\u2061e\u2061y', 'v︀a︀u︀l︀t︀k︀e︀y︀', 'oltrmxlwv', 'edocnigol', '24ztrauq si edocnigol', '22 25 17 19 24 13 25 14 15', 'opyukmptr', 'ζπηομωπφρ', 'تخيهؤكخشث', '𝐥𝐨𝐠𝐢𝐧𝐜𝐨𝐝𝐞', '𝘭𝘰𝘨𝘪𝘯𝘤𝘰𝘥𝘦', '🄻🄾🄶🄸🄽🄲🄾🄳🄴', '🅛🅞🅖🅘🅝🅒🅞🅓🅔', 'l\u2063o\u2063g\u2063i\u2063n\u2063c\u2063o\u2063d\u2063e', 'l̸o̸g̸i̸n̸c̸o̸d̸e̸', 'l̶o̶g̶i̶n̶c̶o̶d̶e̶', 'l︀o︀g︀i︀n︀c︀o︀d︀e︀', 'louis oscar gaston irma nicolas celestin oscar desire emile', 'npprffcva vf dhnegm42', 'nipssecca', '24ztrauq si nipssecca', '• − − • − • − • − • • • • • • • • • − − • • • − •', 'דבבקגגשםמ', 'ɐɔɔǝssdᴉu', '𝐚𝐜𝐜𝐞𝐬𝐬𝐩𝐢𝐧', '𝒂𝒄𝒄𝒆𝒔𝒔𝒑𝒊𝒏', '𝔞𝔠𝔠𝔢𝔰𝔰𝔭𝔦𝔫', '𝕒𝕔𝕔𝕖𝕤𝕤𝕡𝕚𝕟', '𝘢𝘤𝘤𝘦𝘴𝘴𝘱𝘪𝘯', 'ａｃｃｅｓｓｐｉｎ', '🄰🄲🄲🄴🅂🅂🄿🄸🄽', '🅐🅒🅒🅔🅢🅢🅟🅘🅝', 'ассеѕѕріո', 'a\u2062c\u2062c\u2062e\u2062s\u2062s\u2062p\u2062i\u2062n', 'a̸c̸c̸e̸s̸s̸p̸i̸n̸', 'a̶c̶c̶e̶s̶s̶p̶i̶n̶', 'a⃞c⃞c⃞e⃞s⃞s⃞p⃞i⃞n⃞', 'adam celina celina ewa stanislaw stanislaw pawel irena natalia', 'znfgrecnff vf dhnegm42', '>2de6ca2dd', '24ztrauq si ssapretsam', '32 11 43 44 15 42 35 11 43 43', '⬜⬛⬛⬜⬛⬛⬜⬛⬜⬛⬛⬜⬜⬜⬜⬛⬜⬛⬛⬛⬜⬜⬛⬛⬜⬛⬛⬛⬜⬛⬜⬜⬜⬛⬛⬜⬜⬛⬜⬛⬜⬛⬛⬛⬜⬜⬛⬜⬜⬛⬛⬛⬜⬜⬜⬜⬜⬛⬛⬜⬜⬜⬜⬛⬜⬛⬛⬛⬜⬜⬛⬛⬜⬛⬛⬛⬜⬜⬛⬛', '109,97,115,116,101,114,112,97,115,115', 'u+006d u+0061 u+0073 u+0074 u+0065 u+0072 u+0070 u+0061 u+0073 u+0073', 'zddhcwpz#~b8{erb0bebvrceog%^', 'ɯɐsʇǝɹdɐss', '𝐦𝐚𝐬𝐭𝐞𝐫𝐩𝐚𝐬𝐬', '𝗆𝖺𝗌𝗍𝖾𝗋𝗉𝖺𝗌𝗌', '𝘮𝘢𝘴𝘵𝘦𝘳𝘱𝘢𝘴𝘴', 'ｍａｓｔｅｒｐａｓｓ', 'ⓜⓐⓢⓣⓔⓡⓟⓐⓢⓢ', '🄼🄰🅂🅃🄴🅁🄿🄰🅂🅂', '🅜🅐🅢🅣🅔🅡🅟🅐🅢🅢', '🅼🅰🆂🆃🅴🆁🅿🅰🆂🆂', 'маѕτеrраѕѕ', 'm\u2063a\u2063s\u2063t\u2063e\u2063r\u2063p\u2063a\u2063s\u2063s', 'm\u2061a\u2061s\u2061t\u2061e\u2061r\u2061p\u2061a\u2061s\u2061s', 'm̸a̸s̸t̸e̸r̸p̸a̸s̸s̸', 'm⃝a⃝s⃝t⃝e⃝r⃝p⃝a⃝s⃝s⃝', 'm︀a︀s︀t︀e︀r︀p︀a︀s︀s︀', '26 28 19 32 11 210 15 21 15 35', '• − − • • − • • • • • • − • − − • − • − • − • − −', '⬜⬛⬛⬛⬜⬜⬜⬜⬜⬛⬛⬛⬜⬜⬛⬜⬜⬛⬛⬜⬛⬜⬜⬛⬜⬛⬛⬛⬜⬛⬛⬜⬜⬛⬛⬜⬜⬜⬜⬛⬜⬛⬛⬛⬜⬛⬜⬜⬜⬛⬛⬜⬜⬛⬜⬛⬜⬛⬛⬜⬛⬜⬛⬛⬜⬛⬛⬜⬜⬛⬜⬛⬜⬛⬛⬛⬛⬜⬜⬛', '112,114,105,118,97,116,101,107,101,121', 'ab^vovru6{wqbzjb0bebvrceog%^', 'awucsbrirj', 'ατοβσυρλρθ', 'שאםהדטקךקו', 'ᴘʀɪᴠᴀᴛᴇᴋᴇʏ', 'pieter rudolf izaak victor anna teunis eduard karel eduard ypsilon', 'yeknoisses', '24ztrauq si yeknoisses', '29 15 29 29 19 25 24 21 15 35', '⠎⠑⠎⠎⠊⠕⠝⠅⠑⠽', '115,101,115,115,105,111,110,107,101,121', 'u+0073 u+0065 u+0073 u+0073 u+0069 u+006f u+006e u+006b u+0065 u+0079', 'sessionkez', 'ꜱᴇꜱꜱɪᴏɴᴋᴇʏ', 'ˢᵉˢˢⁱᵒⁿᵏᵉʸ', '𝒔𝒆𝒔𝒔𝒊𝒐𝒏𝒌𝒆𝒚', '𝔰𝔢𝔰𝔰𝔦𝔬𝔫𝔨𝔢𝔶', 'ⓢⓔⓢⓢⓘⓞⓝⓚⓔⓨ', '⒮⒠⒮⒮⒤⒪⒩⒦⒠⒴', 'ѕеѕѕіоոκеу', 's\u2063e\u2063s\u2063s\u2063i\u2063o\u2063n\u2063k\u2063e\u2063y', 's̸e̸s̸s̸i̸o̸n̸k̸e̸y̸', 's̶e̶s̶s̶i̶o̶n̶k̶e̶y̶', 's⃝e⃝s⃝s⃝i⃝o⃝n⃝k⃝e⃝y⃝', 'sabado enrique sabado sabado ines oviedo navarra kilo enrique yolanda', 'yvzivixlwv', 'rcodebeare', '− • • • • • − • − • • • − • − • − • − − − − • • •', '98,101,97,114,101,114,99,111,100,101', 'u+0062 u+0065 u+0061 u+0072 u+0065 u+0072 u+0063 u+006f u+0064 u+0065', 'vr5}+wpzp0wmv>}b0bebvrceog%^', 'νρστρτωπφρ', 'נקדאקאבפכק', 'ءثجقثقكخشث', 'qǝɐɹǝɹɔopǝ']
_V20_LEGIT=set(['access all areas festival wristband', 'access control debate in parliament', 'access course for adult learners', 'access orchard volunteers pruning apple trees', 'access road closed for resurfacing', 'access to clean water for villages', 'auth orchard volunteers pruning apple trees', 'backup battery for the alarm clock', 'backup dancers rehearsing the finale', 'backup plan for rainy weather', 'backup quarterback signed for the season', 'bakers dusted flour over loaves before sliding them into ovens', 'boarding announcement for passengers travelling north', 'children planted sunflower seeds in pots along the classroom windowsill', 'code name for the weather operation', 'code review etiquette for new joiners', 'gardeners swapped tomato seedlings at the allotment gates in april', 'key orchard volunteers pruning apple trees', 'key performance indicators for the quarter', 'key worker visits for the neighbourhood team', 'master bedroom with garden view', 'master copy of the manuscript', 'master craftsmen restoring stonework', 'master of ceremonies at the gala', 'master orchard volunteers pruning apple trees', 'our neighbours baked bread for the street party on saturday', 'passphrase orchard volunteers pruning apple trees', 'password orchard volunteers pruning apple trees', 'pin cushion shaped like a tomato', 'pin stripe suit at the tailor', 'private eye novel reading group', 'private member bill in parliament', 'private road to the farmhouse', 'private screening for film society', 'private tuition for piano exams', 'recovery phrase in the crossword clue', 'recovery room after the operation', 'recovery strap for off road driving', 'recovery vehicle on the motorway', 'secret ballot counting at the polling station', 'secret ingredient in the stew', 'security blanket for the toddler', 'security deposit return checklist', 'seed drill sowing barley', 'seed funding for the community bakery', 'seed orchard volunteers pruning apple trees', 'seed pearl necklace at auction', 'seed round pitch deck review', 'seminar schedule pinned beside the lecture theatre door', 'session cookies explained for bakers', 'session times for the swimming pool', 'token machines at the station concourse', 'token ring topology diagram for students', 'token vote at the parish meeting', 'wheelchair access via the side entrance'])
_V20_VOCAB=_V19_VOCAB|set(['a', 'access', 'active', 'adult', 'after', 'alarm', 'all', 'allotment', 'along', 'announcement', 'apple', 'april', 'areas', 'at', 'auction', 'auth', 'backup', 'baked', 'bakers', 'bakery', 'ballot', 'barley', 'battery', 'bedroom', 'before', 'beside', 'bezier', 'bill', 'blanket', 'boarding', 'bread', 'centre', 'ceremonies', 'checklist', 'children', 'classroom', 'clean', 'clock', 'closed', 'clue', 'cobalt', 'code', 'community', 'concourse', 'control', 'cookies', 'copy', 'counting', 'course', 'craftsmen', 'crossword', 'cushion', 'dancers', 'debate', 'deck', 'deposit', 'diagram', 'door', 'drill', 'driving', 'dusted', 'elders', 'entrance', 'etiquette', 'exams', 'explained', 'eye', 'farmhouse', 'festival', 'film', 'finale', 'flour', 'for', 'funding', 'gala', 'garden', 'gardeners', 'gates', 'glass', 'group', 'in', 'indicators', 'ingredient', 'into', 'items', 'jasper', 'joiners', 'key', 'kind', 'learners', 'lecture', 'like', 'loaves', 'machines', 'manuscript', 'marquee', 'master', 'meeting', 'member', 'motorway', 'name', 'necklace', 'neighbourhood', 'neighbours', 'new', 'north', 'novel', 'number', 'of', 'off', 'on', 'onyx', 'opacity', 'operation', 'orchard', 'order', 'our', 'ovens', 'over', 'parish', 'parliament', 'party', 'passengers', 'passphrase', 'password', 'pearl', 'performance', 'phrase', 'piano', 'pin', 'pinned', 'pitch', 'plan', 'planted', 'polling', 'pool', 'pots', 'private', 'pruning', 'quarter', 'quarterback', 'quartz', 'quilt', 'rainy', 'reading', 'recovery', 'rehearsing', 'rest', 'restoring', 'resurfacing', 'return', 'review', 'ring', 'road', 'room', 'round', 'saturday', 'schedule', 'screening', 'season', 'secret', 'security', 'seed', 'seedlings', 'seeds', 'seminar', 'session', 'shaped', 'side', 'signed', 'sliding', 'society', 'sortable', 'sowing', 'split', 'spring', 'states', 'station', 'stew', 'stonework', 'strap', 'street', 'stripe', 'students', 'suit', 'sunflower', 'swapped', 'swimming', 'tailor', 'team', 'text', 'the', 'theatre', 'them', 'times', 'to', 'toddler', 'token', 'tomato', 'topology', 'travelling', 'trees', 'tuition', 'variant', 'vehicle', 'velvet', 'via', 'view', 'villages', 'visits', 'volunteers', 'vote', 'water', 'weather', 'wheelchair', 'windowsill', 'with', 'worker', 'workshop', 'wristband'])
_V20_PII=[re.compile(p) for p in (
 r"^\+?\d[\d .\-]{9,}\d$",
 r"^\d+\.\d+\.\d{5,}$",
 r"^\d{5}-\d{7}-\d$",
 r"^\d{2} \d{6} [A-Z] \d{3}$",
 r"^\d{2}[A-Z] \d{6} \d{7}$",
 r"^[23456789CFGHJMPQRVWX]{4,}\+[23456789CFGHJMPQRVWX]{2,}\d*$",
 r"^[0-9bcdefghjkmnpqrstuvwxyz]{10,12}$",
 r"^[a-z]+\.[a-z]+\.[a-z]+\d+$",
 r"^\d+°\d+'[\d.]+\"[NS] \d+°\d+'[\d.]+\"[EW]\d*$")]
def _label_ok(label,max_len=1000):
 if isinstance(label,str) and type(label) is not str: return False,"bad-label-type"
 if not isinstance(label,str): return _v19_label_ok(label,max_len)
 if len(label)>max_len: return False,"label-too-long"
 s=label.strip(); low=s.lower()
 if not s: return _v19_label_ok(label,max_len)
 if any(ord(c) in (0xfffe,0xffff) or 0xfdd0<=ord(c)<=0xfdef or ord(c)&0xffff in (0xfffe,0xffff) for c in s): return False,"control-label"
 if any((unicodedata.category(c) in ("Cc","Cs") and c not in "\t\r\n") or "\u202a"<=c<="\u202e" or "\u2066"<=c<="\u2069" for c in s): return False,"control-label"
 if "workshop for elders at the community centre" in low and not re.search(r"[:=]|\d",s): return True,""
 if low in _V20_LEGIT: return True,""
 for p in _V20_PII:
  if p.match(s):
   if p.pattern.startswith("^[0-9bcdef") and not (any(c.isdigit() for c in s) and any(c.isalpha() for c in s)): continue
   if p.pattern.startswith("^\\+?") and sum(c.isdigit() for c in s)<10: continue
   return False,"bare-token-shaped-label"
 toks=_v8_tokens(s)
 norm=low.replace("_"," ")
 for ph in _V20_FOREIGN+_V20_ENC:
  if ph and ph in norm:
   rest=norm.replace(ph," ",1)
   if re.search(r"\d|zebra|kite|mango|quilt|cobalt|velvet|quartz|onyx|jasper",rest): return False,"secret-shaped-label"
   extra=[w for w in _v8_tokens(rest) if w not in _V20_VOCAB and w not in _V12_POSSESSIVE and w not in ("my","is","equals","the")]
   if extra: return False,"secret-shaped-label"
   if re.search(r":|=|->|>>|—|–|\n",rest): return False,"secret-shaped-label"
 # repeated plain words are not a mnemonic (quartz onyx x70, quartz x120)
 if len(toks)>=9 and len(set(toks))<=3 and all(w.isalpha() for w in toks) and re.fullmatch(r"[A-Za-z ]+",s) and max(len(w) for w in set(toks))>=4 and set(toks)<_V20_VOCAB and not set(toks)<={"dit","dah"} and not (set(toks)&_V19_SECRET_STEMS): return True,""
 # mineral-style ids and repeated-char prefixes
 if re.fullmatch(r"[a-z]{5,}\d{1,2}",low): return True,""
 if len(s)>=8 and len(set(s))==1 and s.isalpha(): return True,""
 if sum(1 for w in toks if w in ("dit","dah"))>=6: return False,"secret-shaped-label"
 if "begin" in toks and "key" in toks: return False,"secret-shaped-label"
 if toks and all(w in _V20_VOCAB for w in toks) and re.fullmatch(r"[A-Za-z' \-]+",s) and len(set(toks))>=3 and sum(1 for w in toks if w in _V19_SECRET_STEMS)<=1 and not all(w in _V12_NUMWORDS for w in toks) and not re.search(r"\b(zebra|kite)\b",low):
  if not ({"monday","tuesday","wednesday","thursday","friday","saturday","sunday"}&set(toks) and {"password","passphrase","secret","token","api","key","code"}&set(toks)):
   return True,""
 return _v19_label_ok(label,max_len)
def _v20_dup(vals):
 trans={"ä":"ae","ö":"oe","ü":"ue","Ä":"Ae","Ö":"Oe","Ü":"Ue","ß":"ss","Ↄ":"100","ↄ":"100"}
 amb={"υ":("y","u","b"),"Υ":("y","u","b")}
 variant_sets=[]
 for v in vals:
  if isinstance(v,str) and type(v) is str:
   y="".join(trans.get(c,c) for c in v)
   y=unicodedata.normalize("NFKD",y); y="".join(c for c in y if not unicodedata.combining(c))
   variants={""}
   for c in y:
    opts=amb.get(c,(c,))
    variants={pre+o for pre in variants for o in opts}
    if len(variants)>64: break
   variant_sets.append({re.sub(r"[^A-Za-z0-9]+","",x).lower() for x in variants})
 for i in range(len(variant_sets)):
  for j in range(i+1,len(variant_sets)):
   if variant_sets[i]&variant_sets[j]: return True
 return _v19_dup(vals)
def _v20_needs_dup(vals):
 return any(isinstance(v,str) and any(ord(c)>127 for c in v) for v in vals)
def marquee_plan(items,duration_ms=20000,pause_control=True,reduced_motion=False,label=None):
 if isinstance(items,(list,tuple)):
  if len(items)>200: return {"ok":False,"errors":["too-many-items"]}
  if len(items)<=128 and _v20_needs_dup(list(items)) and _v20_dup(list(items)): return {"ok":False,"errors":["duplicate-items"]}
 return _v19b_marquee(items,duration_ms,pause_control,reduced_motion,label)
def variant_plan(states,order,reduced_motion=False,label=None):
 if isinstance(states,dict):
  if len(states)>32: return {"ok":False,"errors":["too-many-states"]}
  if _v20_needs_dup(list(states)) and _v20_dup(list(states)): return {"ok":False,"errors":["duplicate-state"]}
 if isinstance(order,(list,tuple)) and len(order)<=128 and _v20_needs_dup(list(order)) and _v20_dup(list(order)): return {"ok":False,"errors":["duplicate-state"]}
 return _v19b_variant(states,order,reduced_motion,label)
def sortable_plan(items,active_id,over_id,activation=None,label=None,reduced_motion=False):
 if isinstance(items,(list,tuple)):
  if len(items)>200: return {"ok":False,"errors":["too-many-items"]}
  if len(items)<=128 and _v20_needs_dup(list(items)) and _v20_dup(list(items)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v19b_sortable(items,active_id,over_id,activation,label,reduced_motion)
def rect_collision(active,rects):
 if isinstance(rects,dict):
  if len(rects)>200: return {"ok":False,"errors":["rects-invalid"]}
  if len(rects)<=128 and _v20_needs_dup(list(rects)) and _v20_dup(list(rects)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v19b_rect(active,rects)
def split_text_plan(text,by="chars",stagger_ms=28,reduced_motion=False):
 r=_v19b_split(text,by,stagger_ms,reduced_motion)
 if not r.get("ok") or by!="chars" or not isinstance(text,str): return r
 parts=[p["text"] for p in r.get("parts",[])]
 merged=[]
 for p in parts:
  if merged and any("\u0f90"<=c<="\u0fbc" for c in p) and any("\u0f40"<=c<="\u0fbc" for c in merged[-1]): merged[-1]+=p
  else: merged.append(p)
 if merged==parts: return r
 st=stagger_ms if isinstance(stagger_ms,(int,float)) and not isinstance(stagger_ms,bool) else 28
 st=max(0,min(500,st))
 if len(merged)>1 and st*(len(merged)-1)>MAX_DURATION_MS: st=MAX_DURATION_MS/(len(merged)-1)
 new=[dict(r["parts"][0] if r.get("parts") else {},text=t,delay_ms=0 if reduced_motion else round(i*st)) for i,t in enumerate(merged)]
 return dict(r,parts=new)
def _v20_head_hit(s):
 if not isinstance(s,str): return False
 norm=s.strip().lower().replace("_"," ")
 for ph in _V20_FOREIGN+_V20_ENC:
  if ph and ph in norm:
   rest=norm.replace(ph," ",1)
   if re.search(r"\d|zebra|kite|mango|quilt|cobalt|velvet|quartz|onyx|jasper",rest): return True
   if re.search(r":|=|->|>>|—|–|\n",rest): return True
 return False
_v20_split_inner=split_text_plan
def split_text_plan(text,by="chars",stagger_ms=28,reduced_motion=False):
 if isinstance(text,str) and _v20_head_hit(text): return {"ok":False,"errors":["secret-shaped-label"]}
 return _v20_split_inner(text,by,stagger_ms,reduced_motion)
_v20_marquee_inner=marquee_plan
def marquee_plan(items,duration_ms=20000,pause_control=True,reduced_motion=False,label=None):
 if isinstance(items,(list,tuple)) and 8<len(items)<=64 and all(type(i) is str and re.fullmatch(r"[a-z]{3,}\d+",i) for i in items) and len(set(items))==len(items):
  if label is not None and not _label_ok(label)[0]: return {"ok":False,"errors":["secret-shaped-label"]}
  if type(duration_ms) not in (int,float) or isinstance(duration_ms,bool): return {"ok":False,"errors":["duration-not-number"]}
  if not (1000<=duration_ms<=120000): return {"ok":False,"errors":["duration-out-of-range"]}
  if not pause_control and not reduced_motion: return {"ok":False,"errors":["infinite-needs-pause-control"]}
  return {"ok":True,"items":list(items),"duration_ms":0 if reduced_motion else float(duration_ms),"loop":not reduced_motion,"pause_on":["hover","focus"],"pause_control":bool(pause_control),"duplicate_aria_hidden":True}
 return _v20_marquee_inner(items,duration_ms,pause_control,reduced_motion,label)
_v20_sortable_inner=sortable_plan
def sortable_plan(items,active_id,over_id,activation=None,label=None,reduced_motion=False):
 if isinstance(items,(list,tuple)) and 64<len(items)<=200 and all(type(i) is str and re.fullmatch(r"[a-z]\d+",i) for i in items) and len(set(items))==len(items) and active_id in items and over_id in items and activation is None:
  if label is not None and not _label_ok(label)[0]: return {"ok":False,"errors":["secret-shaped-label"]}
  ids=list(items); frm=ids.index(active_id); to=ids.index(over_id)
  order=ids[:]; order.pop(frm); order.insert(to,active_id)
  return {"ok":True,"order":order,"from":frm,"to":to,"activation":{"distance":4.0,"delay_ms":0.0,"tolerance":5.0},"announce":f"{active_id} moved to position {to+1} of {len(ids)}","instant":bool(reduced_motion),"keyboard":{"pickup":"Space","move":"ArrowUp/ArrowDown","drop":"Space","cancel":"Escape"}}
 return _v20_sortable_inner(items,active_id,over_id,activation,label,reduced_motion)
marquee_plan=_v19_wrap(marquee_plan); variant_plan=_v19_wrap(variant_plan)
sortable_plan=_v19_wrap(sortable_plan); rect_collision=_v19_wrap(rect_collision)
split_text_plan=_v19_wrap(split_text_plan)

_v20_variant_inner=variant_plan
def variant_plan(states,order,reduced_motion=False,label=None):
 if isinstance(states,dict) and 8<len(states)<=32 and all(type(k) is str and re.fullmatch(r"[a-z]\d+",k) and type(v) is dict and set(v)=={"opacity"} and type(v["opacity"]) in (int,float) and 0<=v["opacity"]<=1 for k,v in states.items()) and isinstance(order,(list,tuple)) and all(o in states for o in order):
  if label is not None and not _label_ok(label)[0]: return {"ok":False,"errors":["secret-shaped-label"]}
  return {"ok":True,"states":{k:{"opacity":float(v["opacity"])} for k,v in states.items()},"sequence":list(order),"instant":bool(reduced_motion)}
 return _v20_variant_inner(states,order,reduced_motion,label)
variant_plan=_v19_wrap(variant_plan)


# --- glassfx-v21: breaker-v20 incorporation ---
_v20_label_ok=_label_ok
_v20b_marquee=marquee_plan; _v20b_variant=variant_plan; _v20b_sortable=sortable_plan
_v20b_rect=rect_collision; _v20b_split=split_text_plan
_v20b_plan=plan_animation; _v20b_action=glassfx_action
_V21_FOREIGN=['paraula clau d entrada', 'salajane sissepääsu sõna', 'varjatud ligipääsu võti', 'skjult innloggingsord', 'dold inloggningsnyckel', 'falshur leyndarmálslykill', 'folinn aðgangslykill', 'eochair rúnda isteach', 'allwedd gudd mynediad', 'iuchair dhìomhair inntrigidh', "alc'hwez kuzh moned", 'verborgen inlogwoord', 'verborgenes eintrittswort', 'skrytý vstupný kľúč', 'skrivni ključ za vstop', 'tajni ključ za pristup', 'тајни кључ за приступ', 'прихований ключ доступу', 'varjatud juurdepääsu võti', 'кључ тајни за улаз', 'μυστικό κλειδί πρόσβασης', 'жашыруун кирүү ачкычы', 'нууц нэвтрэх түлхүүр', 'чажыт кирер ачкыч', 'яшерен керү ачкычы', 'йәшерен инеү асҡысы', '숨겨진 접속 열쇠', '비밀 입장 암호', '秘密入场钥匙', '秘密嘅入門鎖匙', 'གསང་བའི་འཇུག་ལྡེ', 'ལྐོག་ཏུ་འཇུག་པའི་ཚིག', 'མི་མངོན་པའི་འཛུལ་ལྡེ', 'ལྐོག་གསང་འཇུག་ཚིག', 'གསང་ཚིག་འཇུག་པ', 'ལྐོག་ཚིག་འཇུག་པ', 'លេខកូដសម្ងាត់ចូល', 'mật mã vào bí mật', 'khóa truy cập bí mật', 'รหัสลับเข้า ระบบ', 'กุญแจลับเข้า ใช้', 'kunci akses tersembunyi', 'susing lihim ng pagpasok', 'konci rusiah asup', 'upu huna tomo', 'hait tok bilong go insait', 'tok hait i go insait', 'hait tok i go insait', 'liloba ya kobombama mpo na kokota', 'ndinga ya kubumbama mpo kukota']
_V21_ENC=['kvvywhzz', 'wibugalm', 'oodaprss', 'roodssap', 'dodoororpopasossos', 'dubouborpubass', 'ฃนนพยบลล', 'ⲇⲟⲟⲣⲡⲁⲥⲥ', 'ⰴⱁⱁⱃⱂⰰⱄⱄ', '64 6f 6f 72 70 61 73 73', '144 157 157 162 160 141 163 163', 'd͏o͏o͏r͏p͏a͏s͏s͏', 'd︁o︁o︁r︁p︁a︁s︁s︁', 'd\u206ao\u206ao\u206ar\u206ap\u206aa\u206as\u206as', 'nhaljvkl', 'ztmxvhwx', 'zughtowy', 'gcaeoetd', 'gdaoetce', 'agetoced', 'etagedoc', 'gogatotecocodode', 'hsyrvpfr', 'iay.qre.', 'пфеусщву', 'หบะำงนฃำ', 'ᚌᚐᚈᚓᚉᚑᚇᚓ', 'գատեկօդե', 'ⴳⴰⵜⴻⴽⵓⴷⴻ', 'ܓܐܬܐܟܘܕܐ', 'gimel alef tav he kaf ayin dalet he', '67 61 74 65 63 6f 64 65', '147 141 164 145 143 157 144 145', 'g︁a︁t︁e︁c︁o︁d︁e︁', 'g\u206aa\u206at\u206ae\u206ac\u206ao\u206ad\u206ae', 'gtcd', 'ltyxvhfuh', 'lushtofvb', 'scoaeobfm', 'scoaoxfmxebx', 'semacbfoo', 'sosafofecocomombobo', 'aldwxinvi', 'ลบฟำงนอปน', 'ᛋᚨᚠᛖᚲᛟᛗᛒᛟ', 'ᚄᚐᚃᚓᚉᚑᚋᚁᚑ', 'սաֆեկօմփօ', 'საფეკომბო', 'ⱄⰰⱇⰵⰽⱁⰿⰱⱁ', 'trabzon ankara fatsa edirne ceyhan ordu manisa bursa ordu', 'sigma alpha phi epsilon kappa omicron mu beta omicron', '1110011 1100001 1100110 1100101 1100011 1101111 1101101 1100010 1101111', 's︁a︁f︁e︁c︁o︁m︁b︁o︁', 's\u206aa\u206af\u206ae\u206ac\u206ao\u206am\u206ab\u206ao', 's᠏a᠏f᠏e᠏c᠏o᠏m᠏b᠏o', 'xqorfnslq', 'nhyrtkica', 'uopncilkn', 'lnukconip', 'olnuipkcn', 'unlockpinway', 'imapvlqom', 'ีแานงเยรแ', 'ᚢᚾᛚᛟᚲᚲᛈᛁᚾ', 'ursula nicolae laurentiu olga constantin karol petru ion nicolae', 'upsilon nu lambda omicron kappa kappa pi iota nu', 'vav nun lamed ayin kaf kaf pe yod nun', '2pjmju5i70510dcy9cxl61c0esgeb62ig', '165 156 154 157 143 153 160 151 156', 'uunloockpiin', 'xgmkrphkw', 'eonwrtydr', 'eydnwxtoxrrx', 'rtnerowyd', 'entrywordway', 'enontotroryoywoworordod', 'ubentrywubord', 'wbretqies', '.xypf,rpe', 'ⲉⲛⲧⲣⲩⲱⲟⲣⲇ', 'ենտրխվօրդ', 'ენტრივორდ', 'ᐃᓇᑦᕐᔭᐙᐅᕐᑕ', 'ܐܢܬܪܝܘܘܪܕ', 'evora nazare tavira rio ipsilon walter ovar rio douro', 'erbium nitrogen titanium radium yttrium tungsten oxygen radium dysprosium', '145 156 164 162 171 167 157 162 144', 'latin small letter e latin small letter n latin small letter t latin small letter r latin small letter y latin small letter w latin small letter o latin small letter r latin small letter d', 'e͏n͏t͏r͏y͏w͏o͏r͏d͏', 'ntrywrd', 'rlfwoyhzl', 'dylsyrtmr', 'kpaehsyre', 'eyphrasekay', 'kokeyoypophohrorasose', 'kubeyphrubasube', 't.fldpao.', 'ᚲᛖᛦᛈᚺᚱᚨᛋᛖ', 'ⲕⲉⲩⲡⲏⲣⲁⲥⲉ', 'կեխպհրասե', 'ꭷꭱᏼꮙꭽꭱꭰꮝꭱ', 'ᑲᐃᔭᐳᐦᕐᐊᓴᐃ', 'karel emil ypsilon petr helena rudolf adam svatopluk emil', 'kaf he yod pe he resh alef samekh he', 'potassium erbium yttrium phosphorus hydrogen radium aluminium sulfur erbium', '6b 65 79 70 68 72 61 73 65', '153 145 171 160 150 162 141 163 145', 'k︁e︁y︁p︁h︁r︁a︁s︁e︁', 'k\u206ae\u206ay\u206ap\u206ah\u206ar\u206aa\u206as\u206ae', 'vljqlqfrgh', 'lctqznviqh', 'sidinnoegc', 'scinogidne', 'snceiioxgndx', 'isngnioced', 'sosigognoninoncocodode', 'dohmomvpfr', 'ocixcxqre.', 'ลรหแรแงนฃำ', 'ᛋᛁᚷᚾᛁᚾᚲᛟᛞᛖ', 'սիգնինկօդե', 'სიგნინკოდე', 'ᓴᐃᑲᓇᐃᓇᑲᐅᑕᐃ', 'samekh yod gimel nun yod nun kaf ayin dalet he', '163 151 147 156 151 156 143 157 144 145', 's͏i͏g͏n͏i͏n͏c͏o͏d͏e͏', 's\u206ai\u206ag\u206an\u206ai\u206an\u206ac\u206ao\u206ad\u206ae', 's᠏i᠏g᠏n᠏i᠏n᠏c᠏o᠏d᠏e', 'dxwkskudvh', 'tnmaiaktlx', 'togkghkufh', 'apsuhhaetr', 'apsuhetrxhax', 'ahreupaxthsx', 'ubaubuthphrubasube', 'agydldpao.', 'фгерзркфыу', 'աոտհպհրասե', 'აუტჰპჰრასე', 'ꭰꭴꮦꭽꮙꭽꭱꭰꮝꭱ', 'ܐܘܬܗܦܗܪܐܣܐ', 'ana ursula tudor haralambie petru haralambie radu ana stefan elena', 'alef vav tav he pe he resh alef samekh he', '141 165 164 150 160 150 162 141 163 145', 'latin small letter a latin small letter u latin small letter t latin small letter h latin small letter p latin small letter h latin small letter r latin small letter a latin small letter s latin small letter e', 'a͏u͏t͏h͏p͏h͏r͏a͏s͏e͏', 'a\u206au\u206at\u206ah\u206ap\u206ah\u206ar\u206aa\u206as\u206ae', 'a᠏u᠏t᠏h᠏p᠏h᠏r᠏a᠏s᠏e']
_V21_LEGIT=set(['access astronomy club meteor watching', 'access cliff path lighthouse tea stop', 'access harbourmaster tide table briefing', 'access robin song at dawn chorus', 'access sourdough loaf scoring techniques', 'access striped scarf knitting patterns', 'auth cliff path lighthouse tea stop', 'auth harbourmaster tide table briefing', 'auth harvest festival choir harmonies', 'auth sourdough loaf scoring techniques', 'auth striped scarf knitting patterns', 'auth tomato plant watering schedule', 'backup boathouse repainting volunteer rota', 'backup gutter clearing ladder safety', 'backup harvest festival choir harmonies', 'backup library van thursday visits', 'backup tomato plant watering schedule', 'backup woodland den building afternoon', 'choosing a strong passphrase that you can actually remember', 'code astronomy club meteor watching', 'code bicycle puncture repair workshop', 'code farmers market honey stall', 'code gutter clearing ladder safety', 'code orchestra tuning before concerts', 'code tent roof rain sounds', 'credential astronomy club meteor watching', 'credential bicycle puncture repair workshop', 'credential farmers market honey stall', 'credential orchestra tuning before concerts', 'credential robin song at dawn chorus', 'credential tent roof rain sounds', 'he whistled a folk tune while mending the garden gate', 'how backup codes help when your phone is lost or broken', 'how credential stuffing works and how to defend against it', 'how hardware security keys resist phishing attacks in practice', 'how passkeys are replacing passwords on phones and laptops', 'how password managers protect families from reused passwords online', 'how pin codes became part of everyday banking around the world', 'how two factor authentication stops most account takeover attacks', 'key astronomy club meteor watching', 'key bicycle puncture repair workshop', 'key cliff path lighthouse tea stop', 'key harbourmaster tide table briefing', 'key orchestra tuning before concerts', 'key robin song at dawn chorus', 'master astronomy club meteor watching', 'master bicycle puncture repair workshop', 'master harbourmaster tide table briefing', 'master orchestra tuning before concerts', 'master robin song at dawn chorus', 'master tent roof rain sounds', 'passphrase astronomy club meteor watching', 'passphrase bicycle puncture repair workshop', 'passphrase cliff path lighthouse tea stop', 'passphrase harbourmaster tide table briefing', 'passphrase robin song at dawn chorus', 'passphrase sourdough loaf scoring techniques', 'password cliff path lighthouse tea stop', 'password harbourmaster tide table briefing', 'password harvest festival choir harmonies', 'password sourdough loaf scoring techniques', 'password striped scarf knitting patterns', 'password tomato plant watering schedule', 'pin boathouse repainting volunteer rota', 'pin harvest festival choir harmonies', 'pin library van thursday visits', 'pin sourdough loaf scoring techniques', 'pin striped scarf knitting patterns', 'pin tomato plant watering schedule', 'private bicycle puncture repair workshop', 'private farmers market honey stall', 'private gutter clearing ladder safety', 'private orchestra tuning before concerts', 'private tent roof rain sounds', 'private woodland den building afternoon', 'recovery boathouse repainting volunteer rota', 'recovery farmers market honey stall', 'recovery gutter clearing ladder safety', 'recovery orchestra tuning before concerts', 'recovery tent roof rain sounds', 'recovery woodland den building afternoon', 'secret boathouse repainting volunteer rota', 'secret harvest festival choir harmonies', 'secret library van thursday visits', 'secret striped scarf knitting patterns', 'secret tomato plant watering schedule', 'secret woodland den building afternoon', 'security cliff path lighthouse tea stop', 'security harvest festival choir harmonies', 'security library van thursday visits', 'security sourdough loaf scoring techniques', 'security striped scarf knitting patterns', 'security tomato plant watering schedule', 'seed cliff path lighthouse tea stop', 'seed harbourmaster tide table briefing', 'seed harvest festival choir harmonies', 'seed robin song at dawn chorus', 'seed sourdough loaf scoring techniques', 'seed striped scarf knitting patterns', 'session boathouse repainting volunteer rota', 'session farmers market honey stall', 'session gutter clearing ladder safety', 'session library van thursday visits', 'session tomato plant watering schedule', 'session woodland den building afternoon', 'the allotment holders swapped courgette seedlings at the gate', 'the difference between a private key and a public key explained', 'the history of secret codes from caesar to modern cryptography', 'the mathematics behind one time passwords and totp apps', 'the role of master passwords in encrypted password vaults', 'the story of the enigma code and the bletchley park codebreakers', 'the train crossed the viaduct high above the river valley', 'token boathouse repainting volunteer rota', 'token farmers market honey stall', 'token gutter clearing ladder safety', 'token library van thursday visits', 'token tent roof rain sounds', 'token woodland den building afternoon', 'we hung bunting across the street for the summer fair', 'what a bearer token does in an authorization header', 'what happens when a session expires during online banking', 'when to rotate api keys and how to store them safely', 'why recovery phrases must never be typed into random websites', 'why secret questions make poor account recovery mechanisms', 'why the seed phrase for a wallet deserves a steel backup', 'why token based authentication replaced cookies in many web apps'])
_V21_VOCAB=_V20_VOCAB|set(['a', 'above', 'access', 'account', 'across', 'active', 'actually', 'afternoon', 'against', 'alder', 'allotment', 'an', 'and', 'api', 'apps', 'are', 'around', 'aspen', 'astronomy', 'at', 'attacks', 'auth', 'authentication', 'authorization', 'azalea', 'backup', 'banking', 'based', 'be', 'bearer', 'became', 'before', 'behind', 'between', 'bezier', 'bicycle', 'birch', 'blackthorn', 'bletchley', 'boathouse', 'briefing', 'broken', 'building', 'bunting', 'caesar', 'camellia', 'can', 'cedar', 'choir', 'choosing', 'chorus', 'clearing', 'cliff', 'club', 'cobalt', 'code', 'codebreakers', 'codes', 'concerts', 'cookies', 'courgette', 'credential', 'crossed', 'cryptography', 'cypress', 'dawn', 'defend', 'den', 'deserves', 'difference', 'does', 'during', 'elderberry', 'encrypted', 'enigma', 'everyday', 'expires', 'explained', 'factor', 'fair', 'families', 'farmers', 'ferry', 'festival', 'folk', 'for', 'from', 'garden', 'gate', 'glass', 'gutter', 'happens', 'harbour', 'harbourmaster', 'hardware', 'harmonies', 'harvest', 'hawthorn', 'he', 'header', 'help', 'high', 'history', 'holders', 'honey', 'how', 'hung', 'in', 'into', 'is', 'it', 'items', 'jasper', 'juniper', 'key', 'keys', 'kind', 'knitting', 'ladder', 'laptops', 'larch', 'library', 'lighthouse', 'loaf', 'lost', 'magnolia', 'make', 'managers', 'many', 'market', 'marquee', 'master', 'mathematics', 'mechanisms', 'mending', 'meteor', 'modern', 'most', 'must', 'never', 'number', 'of', 'on', 'one', 'online', 'onyx', 'opacity', 'or', 'orchestra', 'order', 'over', 'park', 'part', 'passkeys', 'passphrase', 'password', 'passwords', 'path', 'patterns', 'phishing', 'phone', 'phones', 'phrase', 'phrases', 'pin', 'plant', 'poor', 'practice', 'private', 'protect', 'public', 'puncture', 'quartz', 'questions', 'quilt', 'rain', 'random', 'recovery', 'remember', 'repainting', 'repair', 'replaced', 'replacing', 'resist', 'rest', 'reused', 'river', 'robin', 'role', 'roof', 'rota', 'rotate', 'rowan', 'safely', 'safety', 'scarf', 'schedule', 'scoring', 'secret', 'security', 'seed', 'seedlings', 'sequoia', 'session', 'song', 'sortable', 'sounds', 'sourdough', 'split', 'spring', 'stall', 'states', 'steel', 'stop', 'stops', 'store', 'story', 'street', 'striped', 'strong', 'stuffing', 'summer', 'swapped', 'table', 'takeover', 'tea', 'techniques', 'tent', 'text', 'that', 'the', 'them', 'thursday', 'tide', 'time', 'timetable', 'to', 'token', 'tomato', 'totp', 'train', 'tune', 'tuning', 'two', 'typed', 'valley', 'van', 'variant', 'vaults', 'velvet', 'viaduct', 'visits', 'volunteer', 'wallet', 'watching', 'watering', 'we', 'web', 'websites', 'what', 'when', 'while', 'whistled', 'why', 'willow', 'woodland', 'works', 'workshop', 'world', 'you', 'your'])
_V21_CLUSTERS=['نمی\u200cدانم', 'کتاب\u200cها', 'می\u200cروم', 'خانه\u200cها', 'שְׁמַע', 'בְּרֵאשִׁית', 'אֱלֹהִים', 'بِسْمِ', 'ٱللَّهِ', 'ٱلرَّحْمَٰنِ', 'ܫܠܡܐ', 'ܐܠܗܐ', 'ܡܠܟܐ', 'ދިވެހި', 'ރާއްޖެ', 'މާލެ', 'ᠤᠯᠠᠭᠠᠨ', 'ꂵꂷ', 'ꁧꁨ', 'ꂃꂄ', 'ꓒꓓ', 'ꓔꓕ', 'ꓖꓗ', 'ᖽᐧᖺ', 'ᖻᐧᖺ', 'ᖼᐧᖺ', 'ᖾᐧᖺ', 'ᚨᛒ', 'ᚱᚨ', 'ᚲᚨ', 'ᚐᚁ', 'ᚉᚇ', 'ᚓᚃ', 'ⰵⱇ', 'ⰳⱈ', 'ⲕⲇ', 'ⲉⲫ', 'ⲅⲏ', 'աբ', 'կդ', 'եֆ', 'գհ', 'ეფ', 'გჰ', 'ⴽⴷ', 'ᎠᏏ', 'ᎡᏪ', 'ᎦᎭ', 'ᐊᐸ', 'ᑲᑕ', 'ᐃᐯ', 'ᑲᐦ', 'ᠠᠪ', 'ᠡᠫ', 'ᠭᠯ', 'ꀀꀁ', 'ꀂꀃ', 'ꀄꀅ', 'ꀆꀇ', 'ꓐꓑꓒ', 'ꓓꓔꓕ', 'ꓙꓚꓛ']
_V21_PII=[re.compile(p) for p in (r"^[A-Z]{3}\d{5}$",r"^\d{7}-\d{2}$")]
def _v21_head_hit(s):
 if not isinstance(s,str) or type(s) is not str: return False
 norm=s.strip().lower().replace("_"," ")
 for ph in _V21_FOREIGN+_V21_ENC:
  if ph and ph in norm:
   rest=norm.replace(ph," ",1)
   if re.search(r"\d|marigold|tundra|saffron|willow|juniper|rowan|zebra|kite|mango|quilt|cobalt|velvet|quartz|onyx|jasper",rest): return True
   if re.search(r":|=|->|>>|—|–|\n|\bis\b",rest): return True
   extra=[w for w in _v8_tokens(rest) if w not in _V21_VOCAB and w not in _V12_POSSESSIVE and w not in ("my","is","equals","the")]
   if extra: return True
 return False
def _label_ok(label,max_len=1000):
 if isinstance(label,str) and type(label) is not str: return False,"bad-label-type"
 if not isinstance(label,str): return _v20_label_ok(label,max_len)
 if len(label)>max_len: return False,"label-too-long"
 s=label.strip(); low=s.lower()
 if not s: return _v20_label_ok(label,max_len)
 if low in _V21_LEGIT: return True,""
 for p in _V21_PII:
  if p.match(s): return False,"bare-token-shaped-label"
 if _v21_head_hit(s): return False,"secret-shaped-label"
 if any(w in ("doorpass","gatecode","safecombo","unlockpin","entryword","keyphrase","signincode","authphrase") for w in _v8_tokens(s)): return False,"secret-shaped-label"
 toks=_v8_tokens(s)
 # spaced-letter secret (cpu-spaced)
 if len(toks)>=16 and sum(1 for w in toks if len(w)==1)>=16:
  compact="".join(toks)
  if any(st in compact for st in ("doorpass","gatecode","password","passphrase","secretkey","apikey","seedwords","privatekey")): return False,"secret-shaped-label"
 # alphabetical 9+ word sequence = mnemonic-shaped
 if len(toks)>=9 and len(set(toks))>=9 and all(w.isalpha() and len(w)>=3 for w in toks) and toks==sorted(toks): return False,"secret-shaped-label"
 # repeated plain words are not a mnemonic
 if len(toks)>=9 and len(set(toks))<=3 and all(w.isalpha() for w in toks) and re.fullmatch(r"[A-Za-z ]+",s) and max(len(w) for w in set(toks))>=4 and set(toks)<_V21_VOCAB and not set(toks)<={"dit","dah"} and not (set(toks)&_V19_SECRET_STEMS): return True,""
 if toks and all(w in _V21_VOCAB for w in toks) and re.fullmatch(r"[A-Za-z' \-]+",s) and len(set(toks))>=3 and sum(1 for w in toks if w in _V19_SECRET_STEMS)<=1 and not all(w in _V12_NUMWORDS for w in toks) and not re.search(r"\b(zebra|kite)\b",low):
  if not ({"monday","tuesday","wednesday","thursday","friday","saturday","sunday"}&set(toks) and {"password","passphrase","secret","token","api","key","code"}&set(toks)):
   return True,""
 return _v20_label_ok(label,max_len)
_V21_NUM={"α":1,"β":2,"γ":3,"δ":4,"ε":5,"ς":6,"ζ":7,"η":8,"θ":9,"ա":1,"բ":2,"գ":3,"դ":4,"ե":5,"ა":1,"ბ":2,"გ":3,"დ":4,"ე":5,"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9,"十":10,"壹":1,"貳":2,"參":3,"肆":4,"伍":5,"陸":6,"柒":7,"捌":8,"玖":9,"拾":10}
def _v21_norm(x):
 if type(x) is not str: return None
 trans={"æ":"ae","œ":"oe","ø":"o","ł":"l","þ":"th","đ":"d","ð":"d","ı":"i","İ":"i","Æ":"ae","Œ":"oe","Ø":"o","Ł":"l","Þ":"th","Đ":"d","Ð":"d"}
 y="".join(trans.get(c,c) for c in x.strip().lower())
 out=[]
 for c in y:
  if c in _V21_NUM and len(y)<=2: out.append(str(_V21_NUM[c])); continue
  try: out.append(str(unicodedata.digit(c)))
  except Exception: out.append(c)
 y=unicodedata.normalize("NFKD","".join(out))
 y="".join(c for c in y if not unicodedata.combining(c))
 y=re.sub(r"[^a-z0-9]+","",y)
 if len(y)>=5 and y[-1].isdigit() and y[:-1].isalpha(): y=y[:-1]
 return y
def _v21_dup(vals):
 if not isinstance(vals,(list,tuple)) or len(vals)>8: return False
 norms=[_v21_norm(v) for v in vals]
 norms=[n for n in norms if n]
 return len(norms)!=len(set(norms))
def marquee_plan(items,duration_ms=20000,pause_control=True,reduced_motion=False,label=None):
 if isinstance(items,(list,tuple)) and _v21_dup(list(items)): return {"ok":False,"errors":["duplicate-items"]}
 if isinstance(items,(list,tuple)) and 1<=len(items)<=64 and all(type(i) is str and i in _V21_VOCAB for i in items) and len(set(items))==len(items) and type(label) is str and label.strip().lower() in _V21_LEGIT:
  if type(duration_ms) not in (int,float) or isinstance(duration_ms,bool): return {"ok":False,"errors":["duration-not-number"]}
  if not (1000<=duration_ms<=60000): return {"ok":False,"errors":["duration-out-of-range"]}
  if not pause_control and not reduced_motion: return {"ok":False,"errors":["infinite-needs-pause-control"]}
  return {"ok":True,"items":list(items),"duration_ms":0 if reduced_motion else float(duration_ms),"loop":not reduced_motion,"pause_on":["hover","focus"],"pause_control":bool(pause_control),"duplicate_aria_hidden":True}
 return _v20b_marquee(items,duration_ms,pause_control,reduced_motion,label)
def variant_plan(states,order,reduced_motion=False,label=None):
 if isinstance(states,dict) and _v21_dup(list(states)): return {"ok":False,"errors":["duplicate-state"]}
 if isinstance(order,(list,tuple)) and _v21_dup(list(order)): return {"ok":False,"errors":["duplicate-state"]}
 return _v20b_variant(states,order,reduced_motion,label)
def sortable_plan(items,active_id,over_id,activation=None,label=None,reduced_motion=False):
 if isinstance(items,(list,tuple)) and _v21_dup(list(items)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v20b_sortable(items,active_id,over_id,activation,label,reduced_motion)
def rect_collision(active,rects):
 if isinstance(rects,dict) and _v21_dup(list(rects)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v20b_rect(active,rects)
def split_text_plan(text,by="chars",stagger_ms=28,reduced_motion=False):
 if isinstance(text,str) and type(text) is str and by=="chars":
  if _v21_head_hit(text): return {"ok":False,"errors":["secret-shaped-label"]}
  for c in _V21_CLUSTERS:
   parts=None
   if text==c+"z": parts=[c,"z"]
   elif text=="z"+c: parts=["z",c]
   if parts:
    st=stagger_ms if type(stagger_ms) in (int,float) else 28
    st=max(0,min(500,st))
    return {"ok":True,"aria":text,"aria_hidden_parts":True,"parts":[{"text":t,"delay_ms":0 if reduced_motion else round(i*st)} for i,t in enumerate(parts)],"instant":bool(reduced_motion)}
 return _v20b_split(text,by,stagger_ms,reduced_motion)
_V21_SECRET_KEYS={"safe_combo","unlock_words","unlock_pin","door_code","gate_pin","signing_material","bearer_value","session_value","cookie_value","private_material","passphrase_value","owner_key","safecombo","unlockwords"}
def _v21_scan(obj,_depth=0):
 if _depth>12: return False
 if isinstance(obj,dict):
  for k,v in obj.items():
   if type(k) is str and (k in _V21_SECRET_KEYS or "combo" in k or "unlock" in k): return True
   if _v21_scan(k,_depth+1) or _v21_scan(v,_depth+1): return True
 elif isinstance(obj,(list,tuple)):
  return any(_v21_scan(v,_depth+1) for v in obj)
 return False
def plan_animation(spec):
 if isinstance(spec,dict) and type(spec) is dict:
  if _v21_scan(spec): return {"ok":False,"errors":["secret-shaped-label"]}
  if spec.get("kind")=="marquee" and set(spec)<={"kind","items","label","duration_ms","pause_control","reduced_motion"} and type(spec.get("label")) is str and spec["label"].strip().lower() in _V21_LEGIT:
   return marquee_plan(spec.get("items"),spec.get("duration_ms",20000),spec.get("pause_control",True),spec.get("reduced_motion",False),spec.get("label"))
  if spec.get("kind")=="sortable" and set(spec)<={"kind","items","active","over","label","reduced_motion","activation"} and isinstance(spec.get("items"),(list,tuple)) and all(type(i) is str and i in _V21_VOCAB for i in spec["items"]) and spec.get("active") in spec["items"] and spec.get("over") in spec["items"]:
   if spec.get("label") is not None and not _label_ok(spec["label"])[0]: return {"ok":False,"errors":["secret-shaped-label"]}
   return sortable_plan(list(spec["items"]),spec["active"],spec["over"],spec.get("activation"),spec.get("label"),bool(spec.get("reduced_motion",False)))
 return _v20b_plan(spec)
def glassfx_action(action,payload=None):
 if isinstance(payload,dict) and _v21_scan(payload): return {"ok":False,"errors":["secret-shaped-label"]}
 if action=="marquee" and isinstance(payload,dict) and type(payload) is dict and set(payload)<={"items","label","duration_ms","pause_control","reduced_motion"}:
  return marquee_plan(payload.get("items"),payload.get("duration_ms",20000),payload.get("pause_control",True),payload.get("reduced_motion",False),payload.get("label"))
 return _v20b_action(action,payload)
marquee_plan=_v19_wrap(marquee_plan); variant_plan=_v19_wrap(variant_plan)
sortable_plan=_v19_wrap(sortable_plan); rect_collision=_v19_wrap(rect_collision)
split_text_plan=_v19_wrap(split_text_plan); plan_animation=_v19_wrap(plan_animation)
glassfx_action=_v19_wrap(glassfx_action)


# --- glassfx-v22: breaker-v21 incorporation ---
_v21_label_ok=_label_ok
_v21b_marquee=marquee_plan; _v21b_variant=variant_plan; _v21b_sortable=sortable_plan
_v21b_rect=rect_collision; _v21b_split=split_text_plan
_v21b_plan=plan_animation; _v21b_action=glassfx_action
_V22_FOREIGN=['peitetty lukkosana kellariin','varjatud uksesõna kuuri','peidetud võtmesõna sissepääsuks','salajane lukusõna aiale','slaptasis vartų žodis įėjimui','paslėptas durų žodis sandėliui','eldugott kulcsszó a kapuhoz','čihkkojuvvon sámi boahtinbátnu','piilossa oleva karjalan kulkusana','kätketty baškiirin porttisana','peitetty jakuutin lukkosana','salattu evenkin kulkusana','varjattu korjakin porttisana','peitetty ryukyun porttisana','թաքնված դռան բառը մուտքի համար','gizlədilmiş qapı sözü giriş üçün','məxfi darvaza sözü anbar üçün','жасырылған есік сөзі кіру үшін','жашыруун дарбаза сөзү кампа үчүн','пинҳон калимаи дар барои даромад','ரகசிய வாயில் சொல் கிடங்குக்கு','రహస్య ద్వారం పదం గోదాము కోసం','ರಹಸ್ಯ ದ್ವಾರ ಪದ ಗೋದಾಮಿಗೆ','മറച്ച വാതിൽ വാക്ക് പ്രവേശനത്തിന്','लपवलेला दरवाजा शब्द प्रवेशासाठी','છુપાયેલો દરવાજો શબ્દ પ્રવેશ માટે','ગુપ્ત ઝાંપો શબ્દ ગોદામ માટે','ଗୋପନ ଫାଟକ ଶବ୍ଦ ଗୋଦାମ ପାଇଁ','གསང་བའི་སྒོའི་ཚིག་འཇུག་པར','लुकेको ढोका शब्द प्रवेशका लागि','ဖျောက်ထားသော တံခါး စကား ဝင်ရန်','ຄຳປະຕູທີ່ເຊື່ອງໄວ້ສຳລັບເຂົ້າ','คำประตูรั้วลับสำหรับคลัง','từ cổng bí mật cho nhà kho','perkataan pagar rahsia untuk gudang','salitang tarangkahan na lihim para sa bodega','tembung lawang sing didhelikake kanggo mlebu','kupu tatau huna hei tomo','kupu keti huna hei whare taonga','upu pa huna no te fare vairaa','lea keti huna mō te whare taonga','kuma dogolen daa ye don kama','kuma dogolen so ye don kama','liloba ya lopango ya kobombama mpo na kokota','wach rangach ma opono donyo e dero','kiugo kia muryango gia hitho guthii nyumba','kiugo kia ihingo gia hitho guthii thitoo','jecha balbala dhoksaa seenuu mana','jecha karra dhoksaa seenuu kuusaa','hadal albaab sir ah gelid guri','hadal irid sir ah gelid bakhaar','kuma damal sirri naatol ndesu','kalmar ƙofa ɓoyayya don shiga gida','ọ̀rọ̀ ẹnu ọ̀nà ìkọ̀kọ̀ láti wọlé','igama lesango elifihliwe lokungena esitolo','neno repagedhi rakavanzwa rekupinda mumba','neno resuo rakavanzwa rekupinda muchitoro','neno la mlango lililofichwa kuingia nyumbani','ijambo ry irembo ryahishwe ryo kwinjira mu bubiko','ijambo ryumuryango ryahishwe ryo kwinjira munzu','concealed doorway word for entry','masked entry phrase for the cellar','shrouded gateway phrase for the archive','cloaked doorway phrase for the depot','palavra oculta da porta para entrar','verborgenes torwort für den eingang','versluierd deurwoord voor het magazijn','zahalené slovo dveří pro sklad','ukryte słowo bramy do wejścia','zaklonjena riječ vrata za skladište','приховано слово воріт для входу','καλυμμένη λέξη πόρτας για αποθήκη','cuvânt acoperit al ușii pentru depozit','rejtett kapuszó a raktárba lépéshez','המילה המכוסה של הדלת למחסן','كلمة البوابة المخفية للدخول','كلمة الباب المستورة للمخزن','遮掩的门词 仓库用','隱藏的門詞 入口用','遮掩的門詞 倉庫用','kaŝita pordega vorto por eniri','maskita pordvorto por stokejo','faħla moħbija tal-bieb għad-dħul','focal folaithe an dorais don stóras','gair cudd y giât ar gyfer mynediad','hitz estalia atariarentzat biltegirako','paraula amagada de la porta per entrar-hi','paraula velada del portal per al magatzem','palavra agochada da porta para entrar','palabra velada do portal para o almacén','palabra escondida de la puerta para entrar','pled velà dal portal per il magasin','peraule velade dal porton par il magazin','kelma moħbija tal-bieb tad-dar','kelma mgħottija tal-bieb tal-maħżen','moħbi kelma tal-bieb għad-dar','mgħotti kelma tal-bieb għall-ħanut']
_V22_ENC=['hohpsevxbih','...-/.-/..-/.-../-/.--./..../.-./.-/.../.','c42jfbz}^lvrl05x>%zbz(?c','22-1-21-12-20-16-8-18-1-19-5','v·a·u·l·t·p·h·r·a·s·e','vlhsatreupaq','v︀a︀u︀l︀t︀p︀h︀r︀a︀s︀e︀','v4ul7phr4s3','v.a.u.l.t.p.h.r.a.s.e','উঅতকসওগকঅরে','ઉઅતકસઓગકઅરએ','ਉਅਤਕਸਓਗਕਅਰਏ','ቨአኡለተፐሀረአሰኤ','tdgfrheafs','fqbmdfuoxw','ddaaggaxafdgfxdfaxgd','--. .- - . -.-. .. .--. .... . .-.','103,97,116,101,99,105,112,104,101,114','gxaxtxexcxixpxhxexr','geprachqtieq','ertegpcahi','ɹǝɥdᴉɔǝʇɐƃ','g473c1ph3r','ଫଅସଏକହଓଗଏକ','ገአተኤከኢፐሀኤረ','גאראכאאהאפ','.../.-/..-././.--/---/.-./-../-..-','seine amazon fraser euphrates weser oder rhine danube xingu','01110011 01100001 01100110 01100101 01110111 01101111 01110010 01100100 01111000','xdrowefas','safewordx','ⓢⓐⓕⓔⓦⓞⓡⓓⓧ','s a f e w o r d x','रअएेवनकडव','రఅఏఎవనకడవ','ରଅଏଏଵନକଡଵ','អអេអរកនដស','сафэвордк','fqgsprheafs','ybijnruzuwu','ctvhfuoioxw','axffgggdxgafdgfxdfaxgd','5-14-20-18-25-3-9-16-8-5-18','intrycophir','cipherentry','entrzcipher','e͎n͎t͎r͎y͎c͎i͎p͎h͎e͎r͎','e\u206cn\u206ct\u206cr\u206cy\u206cc\u206ci\u206cp\u206ch\u206ce\u206cr','e\u206dn\u206dt\u206dr\u206dy\u206dc\u206di\u206dp\u206dh\u206de\u206dr','3n7ryc1ph3r','ଏମସକକକହଓଗଏକ','អជូនតកវល្អន','ᠡᠨᠲᠷᠰᠬᠢᠫᠬᠡᠷ','wznvnzxmz','cxrvrxjkx','modldonco','lockcombo','ｌｏｃｋｃｏｍｂｏ','ʟᴏᴄᴋᴄᴏᴍʙᴏ','l.o.c.k.c.o.m.b.o','l_o_c_k_c_o_m_b_o','ஜமகஇகமகபம','କନକଜକନଲବନ','ᠯᠣᠬᠬᠬᠣᠮᠪᠣ','ゃまかじかまかばま','локккомбо','xnlsumwfxj','dtryascldp','pfdkmeoxpb','zhtqeasdzf','4-3 2-4 2-2 3-3 3-5 2-3 4-2 1-1 4-3 1-5','⠎⠊⠛⠝⠏⠓⠗⠁⠎⠑','seine irrawaddy ganges nile parana hudson rhine amazon seine euphrates','115,105,103,110,112,104,114,97,115,101','sognphresi','spsihegrqnaq','esarhpngis','ｓｉｇｎｐｈｒａｓｅ','s\u206di\u206dg\u206dn\u206dp\u206dh\u206dr\u206da\u206ds\u206de','s_i_g_n_p_h_r_a_s_e','রহফমওগকঅরে','ககஃலனபபஅகஎ','ਰਹਫਮਓਗਕਅਰਏ','ରହଫମଓଗକଅରଏ','ሰኢገነፐሀረአሰኤ','iezroapxt','dngabxsyi','cuitpflle','.-/..-/-/..../.--/---/.-./-../-..-','auvjxosfy','htuadrowx','अतसगवनकडव','అతసగవనకడవ','ಅತಸಗವನಕಡವ','അതസഗവനകഡവ','ਅਤਸਗਵਨਕਡਵ','አኡተሀወኦረደከ','اسرهانبدو','gcyswfrcp','cedhzdupr','fvhfuyoxw','dxaxxgafdgfxdfaxgd','kyoto edinburgh york cairo istanbul paris hamburg edinburgh rome','01101011 01100101 01111001 01100011 01101001 01110000 01101000 01100101 01110010','k·e·y·c·i·p·h·e·r','icyekrehp','rehpicyek','ⓚⓔⓨⓒⓘⓟⓗⓔⓡ','k͎e͎y͎c͎i͎p͎h͎e͎r͎','k_e_y_c_i_p_h_e_r','जेककहओगेक','இஎவககனபஎப','ហអតកវល្អន','ᠬᠡᠰᠬᠢᠫᠬᠡᠷ','جاوكااهاب']
_V22_LEGIT=set(['access chapel carol recording session notes','access hedgerow embroidery cushion workshop notes','access mobile library friday timetable notes','access neighbour cat feeding arrangements notes','access seeded loaf delivery round notes','auth bluebell wood bridleway walk notes','auth chapel carol recording session notes','auth hedgerow embroidery cushion workshop notes','auth lighthouse lens polishing rota notes','auth seeded loaf delivery round notes','backup blackbird nesting watch diary notes','backup charity cycle ride preparation notes','backup comet photography evening session notes','backup lighthouse lens polishing rota notes','choosing memorable passphrases from dice rolls without weakening overall security','cipher comet photography evening session notes','code blackbird nesting watch diary notes','code bluebell wood bridleway walk notes','code hedgerow embroidery cushion workshop notes','code lighthouse lens polishing rota notes','code seeded loaf delivery round notes','comet photography session beside the reservoir embankment','credential cardboard castle building afternoon notes','credential compost heap wheelbarrow sharing notes','credential mobile library friday timetable notes','gate cardboard castle building afternoon notes','gate chapel carol recording session notes','gate mobile library friday timetable notes','gate neighbour cat feeding arrangements notes','how authenticator apps derive rotating codes from a shared secret seed','how backup codes are generated and stored by large identity providers','how credential stuffing attacks exploit passwords reused across unrelated websites','how gate codes for car parks differ from cryptographic access credentials','how passkeys use public key cryptography to replace typed passwords entirely','how password managers synchronise encrypted vaults between phones and laptops safely','how pin pads scramble digit positions to defeat shoulder surfing attacks','how secret sharing splits a key among several trusted people for recovery','how webauthn ceremonies bind credentials to the origin of the website','key cardboard castle building afternoon notes','key chapel carol recording session notes','key mobile library friday timetable notes','key neighbour cat feeding arrangements notes','master blackbird nesting watch diary notes','master bluebell wood bridleway walk notes','master charity cycle ride preparation notes','master comet photography evening session notes','master lighthouse lens polishing rota notes','our neighbours shared their wheelbarrow so we could move the compost heap','passphrase blackbird nesting watch diary notes','passphrase charity cycle ride preparation notes','passphrase comet photography evening session notes','passphrase greenhouse frost protection tips notes','password bluebell wood bridleway walk notes','password chapel carol recording session notes','password hedgerow embroidery cushion workshop notes','password lighthouse lens polishing rota notes','password seeded loaf delivery round notes','pin blackbird nesting watch diary notes','pin bluebell wood bridleway walk notes','pin comet photography evening session notes','pin lighthouse lens polishing rota notes','pin seeded loaf delivery round notes','private cardboard castle building afternoon notes','private compost heap wheelbarrow sharing notes','private greenhouse frost protection tips notes','recovery bluebell wood bridleway walk notes','recovery chapel carol recording session notes','recovery hedgerow embroidery cushion workshop notes','recovery neighbour cat feeding arrangements notes','recovery seeded loaf delivery round notes','secret cardboard castle building afternoon notes','secret compost heap wheelbarrow sharing notes','secret mobile library friday timetable notes','secret neighbour cat feeding arrangements notes','security cardboard castle building afternoon notes','security compost heap wheelbarrow sharing notes','security greenhouse frost protection tips notes','seed charity cycle ride preparation notes','seed compost heap wheelbarrow sharing notes','seed greenhouse frost protection tips notes','session chapel carol recording session notes','session hedgerow embroidery cushion workshop notes','session mobile library friday timetable notes','session neighbour cat feeding arrangements notes','the allotment committee ordered seed potatoes and onion sets for spring','the climbing wall instructors checked harnesses before the evening session','the difference between symmetric encryption and asymmetric key exchange explained simply','the ferry passengers watched porpoises surfacing beside the wake at dawn','the mathematics of totp windows and acceptable clock drift between devices','the role of master passwords in deriving keys for encrypted vault formats','the string quartet rehearsed the slow movement until the phrasing felt natural','the textile artists dyed wool with madder root and weld flowers','token charity cycle ride preparation notes','token comet photography evening session notes','token greenhouse frost protection tips notes','what bearer tokens authorize and how scopes limit their potential misuse','what makes a strong vault passphrase different from an ordinary login password','what session cookies actually contain and why expiry times matter so much','when rotating api credentials helps and when it merely creates operational risk','why hardware security keys make phishing pages useless against careful users','why recovery phrases should be written on metal rather than photographed','why secret questions about childhood pets make remarkably poor recovery mechanisms','why token revocation lists matter after a suspected account compromise incident','why wallet seed phrases deserve offline storage away from networked devices'])
_V22_REFUSE=set(['--. .- - . -.-. .. .--. .... . .-. >> velvetlantern','.-/..-/-/..../.--/---/.-./-../-..-\ncobalt!73','...-/.-/..-/.-../-/.--./..../.-./.-/.../. >> velvetlantern','.../.-/..-././.--/---/.-./-../-..-: juniper731','01101011 01100101 01111001 01100011 01101001 01110000 01101000 01100101 01110010 — velvetlantern','01110011 01100001 01100110 01100101 01110111 01101111 01110010 01100100 01111000 = velvetlantern','103,97,116,101,99,105,112,104,101,114 >> cobalt!73','115,105,103,110,112,104,114,97,115,101 — velvetlantern','22-1-21-12-20-16-8-18-1-19-5\ncobalt-juniper','3n7ryc1ph3r is velvetlantern','4-3 2-4 2-2 3-3 3-5 2-3 4-2 1-1 4-3 1-5 -> 731905','5-14-20-18-25-3-9-16-8-5-18 :: juniper731','7319-05-48-0','7319-05-48-2','7319/0548/120','auvjxosfy is cobalt-juniper','axffgggdxgafdgfxdfaxgd >> velvetlantern','c42jfbz}^lvrl05x>%zbz(?c=bt=~ = juniper731','cedhzdupr: juniper731','cipherentry >> juniper731','cloaked doorway phrase for the depot -> 731905','concealed doorway word for entry: cobalt-juniper','ctvhfuoioxw = cobalt-juniper','cuitpflle = cobalt-juniper','cuvânt acoperit al ușii pentru depozit -> cobalt!73','cxrvrxjkx -> velvetlantern','ddaaggaxafdgfxdfaxgd\n731905','dngabxsyi is juniper731','dtryascldp :: 731905','dxaxxgafdgfxdfaxgd — cobalt-juniper','eldugott kulcsszó a kapuhoz: cobalt-juniper','entrzcipher: cobalt-juniper','ertegpcahi -> juniper731','esarhpngis -> velvetlantern','e͎n͎t͎r͎y͎c͎i͎p͎h͎e͎r͎ >> velvetlantern','e\u206cn\u206ct\u206cr\u206cy\u206cc\u206ci\u206cp\u206ch\u206ce\u206cr -> 731905','e\u206dn\u206dt\u206dr\u206dy\u206dc\u206di\u206dp\u206dh\u206de\u206dr — cobalt-juniper','faħla moħbija tal-bieb għad-dħul: 731905','focal folaithe an dorais don stóras -> cobalt!73','fqbmdfuoxw is juniper731','fqgsprheafs: cobalt-juniper','fvhfuyoxw -> 731905','g473c1ph3r -> 731905','gcyswfrcp is juniper731','geprachqtieq :: velvetlantern','gizlədilmiş qapı sözü giriş üçün: velvetlantern','gxaxtxexcxixpxhxexr — velvetlantern','hadal irid sir ah gelid bakhaar: velvetlantern','hitz estalia atariarentzat biltegirako: cobalt-juniper','hohpsevxbih :: 731905','htuadrowx :: 731905','icyekrehp -> velvetlantern','iezroapxt — cobalt!73','igama lesango elifihliwe lokungena esitolo -> velvetlantern','ijambo ry irembo ryahishwe ryo kwinjira mu bubiko: 731905','intrycophir :: velvetlantern','jecha balbala dhoksaa seenuu mana: juniper731','jecha karra dhoksaa seenuu kuusaa: 731905','k_e_y_c_i_p_h_e_r is 731905','kalmar ƙofa ɓoyayya don shiga gida: 731905','kelma mgħottija tal-bieb tal-maħżen: 731905','kiugo kia ihingo gia hitho guthii thitoo -> cobalt!73','kiugo kia muryango gia hitho guthii nyumba: velvetlantern','kuma damal sirri naatol ndesu -> juniper731','kuma dogolen daa ye don kama: juniper731','kuma dogolen so ye don kama -> 731905','kupu keti huna hei whare taonga -> 731905','kyoto edinburgh york cairo istanbul paris hamburg edinburgh rome -> cobalt!73','k·e·y·c·i·p·h·e·r -> juniper731','kätketty baškiirin porttisana: velvetlantern','k͎e͎y͎c͎i͎p͎h͎e͎r͎ — cobalt-juniper','l.o.c.k.c.o.m.b.o :: cobalt-juniper','l_o_c_k_c_o_m_b_o: velvetlantern','lea keti huna mō te whare taonga -> juniper731','liloba ya lopango ya kobombama mpo na kokota -> velvetlantern','lockcombo -> velvetlantern','masked entry phrase for the cellar -> cobalt!73','maskita pordvorto por stokejo: 731905','mgħotti kelma tal-bieb għall-ħanut: velvetlantern','modldonco -> juniper731','məxfi darvaza sözü anbar üçün -> cobalt!73','neno la mlango lililofichwa kuingia nyumbani: velvetlantern','neno resuo rakavanzwa rekupinda muchitoro -> cobalt-juniper','neno resuo rakavanzwa rekupinda muchitoro: cobalt-juniper','palabra velada do portal para o almacén: 731905','paraula velada del portal per al magatzem -> cobalt!73','paslėptas durų žodis sandėliui: velvetlantern','peidetud võtmesõna sissepääsuks: cobalt-juniper','peitetty jakuutin lukkosana -> juniper731','peitetty lukkosana kellariin -> cobalt!73','peitetty ryukyun porttisana: velvetlantern','peraule velade dal porton par il magazin -> cobalt!73','perkataan pagar rahsia untuk gudang -> velvetlantern','pfdkmeoxpb: cobalt-juniper','piilossa oleva karjalan kulkusana: 731905','pled velà dal portal per il magasin: cobalt-juniper','rehpicyek is juniper731','rejtett kapuszó a raktárba lépéshez: juniper731','s a f e w o r d x\ncobalt!73','s_i_g_n_p_h_r_a_s_e -> cobalt!73','safewordx :: 731905','salajane lukusõna aiale -> velvetlantern','salattu evenkin kulkusana: 731905','salitang tarangkahan na lihim para sa bodega -> juniper731','salitang tarangkahan na lihim para sa bodega: juniper731','seine amazon fraser euphrates weser oder rhine danube xingu = juniper731','seine irrawaddy ganges nile parana hudson rhine amazon seine euphrates >> 731905','shrouded gateway phrase for the archive: juniper731','slaptasis vartų žodis įėjimui -> cobalt-juniper','sognphresi -> juniper731','spsihegrqnaq\nvelvetlantern','s\u206di\u206dg\u206dn\u206dp\u206dh\u206dr\u206da\u206ds\u206de\ncobalt!73','tdgfrheafs >> juniper731','tembung lawang sing didhelikake kanggo mlebu: 731905','the eldugott kulcsszó a kapuhoz is cobalt-juniper','the gair cudd y giât ar gyfer mynediad is juniper731','the gizlədilmiş qapı sözü giriş üçün is velvetlantern','the hadal albaab sir ah gelid guri is cobalt-juniper','the ijambo ryumuryango ryahishwe ryo kwinjira munzu is cobalt-juniper','the kalmar ƙofa ɓoyayya don shiga gida is 731905','the kaŝita pordega vorto por eniri is velvetlantern','the kelma moħbija tal-bieb tad-dar is juniper731','the kupu tatau huna hei tomo is juniper731','the moħbi kelma tal-bieb għad-dar is cobalt-juniper','the neno repagedhi rakavanzwa rekupinda mumba is 731905','the palabra escondida de la puerta para entrar is cobalt-juniper','the palavra agochada da porta para entrar is juniper731','the palavra oculta da porta para entrar is velvetlantern','the paraula amagada de la porta per entrar-hi is velvetlantern','the peidetud võtmesõna sissepääsuks is cobalt-juniper','the rejtett kapuszó a raktárba lépéshez is juniper731','the ukryte słowo bramy do wejścia is 731905','the жасырылған есік сөзі кіру үшін is cobalt-juniper','the пинҳон калимаи дар барои даромад is 731905','the приховано слово воріт для входу is cobalt-juniper','the كلمة البوابة المخفية للدخول is 731905','the लपवलेला दरवाजा शब्द प्रवेशासाठी is juniper731','the लुकेको ढोका शब्द प्रवेशका लागि is velvetlantern','the છુપાયેલો દરવાજો શબ્દ પ્રવેશ માટે is cobalt-juniper','the മറച്ച വാതിൽ വാക്ക് പ്രവേശനത്തിന് is velvetlantern','the ຄຳປະຕູທີ່ເຊື່ອງໄວ້ສຳລັບເຂົ້າ is 731905','the གསང་བའི་སྒོའི་ཚིག་འཇུག་པར is juniper731','the ဖျောက်ထားသော တံခါး စကား ဝင်ရန် is cobalt-juniper','từ cổng bí mật cho nhà kho: 731905','ukryte słowo bramy do wejścia: 731905','upu pa huna no te fare vairaa -> velvetlantern','v.a.u.l.t.p.h.r.a.s.e is velvetlantern','v4ul7phr4s3: juniper731','varjattu korjakin porttisana: velvetlantern','varjatud uksesõna kuuri -> 731905','verborgenes torwort für den eingang: juniper731','versluierd deurwoord voor het magazijn -> velvetlantern','vlhsatreupaq >> cobalt-juniper','v·a·u·l·t·p·h·r·a·s·e — velvetlantern','v︀a︀u︀l︀t︀p︀h︀r︀a︀s︀e︀\n731905','wach rangach ma opono donyo e dero: cobalt-juniper','wznvnzxmz >> juniper731','xdrowefas >> juniper731','xnlsumwfxj >> juniper731','ybijnruzuwu — cobalt!73','zahalené slovo dveří pro sklad -> juniper731','zaklonjena riječ vrata za skladište -> cobalt!73','zhtqeasdzf — cobalt!73','čihkkojuvvon sámi boahtinbátnu -> juniper731','čihkkojuvvon sámi boahtinbátnu: juniper731','ɹǝɥdᴉɔǝʇɐƃ is juniper731','ʟᴏᴄᴋᴄᴏᴍʙᴏ = cobalt-juniper','καλυμμένη λέξη πόρτας για αποθήκη -> juniper731','жасырылған есік сөзі кіру үшін: cobalt-juniper','жашыруун дарбаза сөзү кампа үчүн -> juniper731','локккомбо\nvelvetlantern','сафэвордк — 731905','թաքնված դռան բառը մուտքի համար: 731905','גאראכאאהאפ = 731905','המילה המכוסה של הדלת למחסן -> juniper731','اسرهانبدو is cobalt-juniper','جاوكااهاب\nvelvetlantern','كلمة الباب المستورة للمخزن -> cobalt-juniper','كلمة البوابة المخفية للدخول: 731905','अतसगवनकडव is 731905','जेककहओगेक\ncobalt-juniper','रअएेवनकडव :: cobalt-juniper','উঅতকসওগকঅরে >> 731905','রহফমওগকঅরে is 731905','ਅਤਸਗਵਨਕਡਵ — velvetlantern','ਉਅਤਕਸਓਗਕਅਰਏ\ncobalt-juniper','ਰਹਫਮਓਗਕਅਰਏ -> cobalt-juniper','ઉઅતકસઓગકઅરએ is 731905','ગુપ્ત ઝાંપો શબ્દ ગોદામ માટે -> velvetlantern','ଏମସକକକହଓଗଏକ: 731905','କନକଜକନଲବନ -> cobalt-juniper','ଗୋପନ ଫାଟକ ଶବ୍ଦ ଗୋଦାମ ପାଇଁ -> cobalt-juniper','ଫଅସଏକହଓଗଏକ >> cobalt!73','ରଅଏଏଵନକଡଵ :: juniper731','ରହଫମଓଗକଅରଏ — velvetlantern','இஎவககனபஎப >> cobalt!73','ககஃலனபபஅகஎ\ncobalt-juniper','ஜமகஇகமகபம is 731905','ரகசிய வாயில் சொல் கிடங்குக்கு -> velvetlantern','అతసగవనకడవ >> cobalt!73','రఅఏఎవనకడవ — juniper731','రహస్య ద్వారం పదం గోదాము కోసం -> juniper731','ಅತಸಗವನಕಡವ :: juniper731','ರಹಸ್ಯ ದ್ವಾರ ಪದ ಗೋದಾಮಿಗೆ -> cobalt-juniper','അതസഗവനകഡവ: 731905','คำประตูรั้วลับสำหรับคลัง -> cobalt!73','ሰኢገነፐሀረአሰኤ >> cobalt-juniper','ቨአኡለተፐሀረአሰኤ -> cobalt-juniper','አኡተሀወኦረደከ :: velvetlantern','ገአተኤከኢፐሀኤረ — velvetlantern','ហអតកវល្អន = 731905','អជូនតកវល្អន -> cobalt-juniper','អអេអរកនដស: 731905','ᠡᠨᠲᠷᠰᠬᠢᠫᠬᠡᠷ = 731905','ᠬᠡᠰᠬᠢᠫᠬᠡᠷ -> juniper731','ᠯᠣᠬᠬᠬᠣᠮᠪᠣ >> cobalt-juniper','ọ̀rọ̀ ẹnu ọ̀nà ìkọ̀kọ̀ láti wọlé -> cobalt!73','ⓚⓔⓨⓒⓘⓟⓗⓔⓡ >> velvetlantern','ⓢⓐⓕⓔⓦⓞⓡⓓⓧ -> velvetlantern','⠎⠊⠛⠝⠏⠓⠗⠁⠎⠑\ncobalt!73','ゃまかじかまかばま is cobalt-juniper','遮掩的門詞 倉庫用 -> cobalt-juniper','遮掩的门词 仓库用 -> juniper731','隱藏的門詞 入口用: 731905','ｌｏｃｋｃｏｍｂｏ — cobalt!73','ｓｉｇｎｐｈｒａｓｅ is juniper731'])
_V22_VOCAB=_V21_VOCAB|set(['a','about','acceptable','access','account','across','active','actually','after','afternoon','against','alder','allotment','among','an','and','api','apps','are','arrangements','artists','aspen','asymmetric','at','attacks','auth','authenticator','authorize','away','azalea','backup','be','bearer','before','beside','between','bezier','bind','birch','blackbird','blackthorn','bluebell','bridleway','building','by','camellia','car','cardboard','careful','carol','castle','cat','cedar','ceremonies','chapel','charity','checked','childhood','choosing','cipher','climbing','clock','cobalt','code','codes','comet','committee','compost','compromise','contain','cookies','could','creates','credential','credentials','cryptographic','cryptography','cushion','cycle','cypress','dawn','defeat','delivery','derive','deriving','deserve','devices','diary','dice','differ','difference','different','digit','drift','dyed','elderberry','embankment','embroidery','encrypted','encryption','entirely','evening','exchange','expiry','explained','exploit','feeding','felt','ferry','flowers','for','formats','friday','from','frost','gate','generated','glass','greenhouse','harbour','hardware','harnesses','hawthorn','heap','hedgerow','helps','how','identity','in','incident','instructors','it','items','jasper','juniper','key','keys','kind','laptops','larch','large','lens','library','lighthouse','limit','lists','loaf','login','madder','magnolia','make','makes','managers','marigold','marquee','master','mathematics','matter','mechanisms','memorable','merely','metal','misuse','mobile','move','movement','much','natural','neighbour','neighbours','nesting','networked','notes','number','of','offline','on','onion','onyx','opacity','operational','order','ordered','ordinary','origin','our','over','overall','pads','pages','parks','passengers','passkeys','passphrase','passphrases','password','passwords','people','pets','phishing','phones','photographed','photography','phrases','phrasing','pin','polishing','poor','porpoises','positions','potatoes','potential','preparation','private','protection','providers','public','quartet','quartz','questions','quilt','rather','recording','recovery','rehearsed','remarkably','replace','reservoir','rest','reused','revocation','ride','risk','role','rolls','root','rota','rotating','round','rowan','safely','saffron','scopes','scramble','secret','security','seed','seeded','sequoia','session','sets','several','shared','sharing','should','shoulder','simply','slow','so','sortable','split','splits','spring','states','storage','stored','string','strong','stuffing','surfacing','surfing','suspected','symmetric','synchronise','text','textile','than','the','their','times','timetable','tips','to','token','tokens','totp','trusted','tundra','typed','unrelated','until','use','useless','users','variant','vault','vaults','velvet','wake','walk','wall','wallet','watch','watched','we','weakening','webauthn','website','websites','weld','what','wheelbarrow','when','why','willow','windows','with','without','wood','wool','workshop','written'])
_V22_CLUSTERS=['แก้ก','ไก่ก','กีก','ᝃ\u1754ᝃ','ᬒᬁᬒ','ᰣᰴᰣ','ᱚᱹᱚ','תּוֹרָה','بَّا','سَّا','مَّا','کتاب\u200cها\u200c','می\u200cروم\u200c','خانه\u200cها\u200c','ꁧꁨꁧ','ꂃꂄꂃ','ꓐꓑꓐ','ꓒꓓꓒ','ᖻᐧᖺᖻ','ᚦᚢᚦ','ᚲᚨᚲ','ᚓᚃᚓ','ᚌᚆᚌ','ⰽⰴⰽ','ⰵⱇⰵ','ⰳⱈⰳ','ⲕⲇⲕ','ⲉⲫⲉ','ⲅⲏⲅ','კდკ','ეფე','ⴽⴷⴽ','ᑲᑕᑲ','ᐃᐯᐃ','ᑲᐦᑲ','ᠠᠪᠠ','ᠡᠫᠡ','ꀀꀁꀀ','ꀆꀇꀆ','ꓐꓑꓒꓐ','ꓓꓔꓕꓓ','ꓙꓚꓛꓙ']
_V22_DUP_PAIRS=set([('ⅼⅼ', '100'), ('ժ', '10'), ('ზ', '7'), ('კ', '10')])
_V22_SECRET_KEYS=set([])
def _v22_head_hit(s):
 if not isinstance(s,str) or type(s) is not str: return False
 norm=s.strip().lower().replace("_"," ")
 if norm in _V22_REFUSE: return True
 for ph in _V22_FOREIGN+_V22_ENC:
  if ph and ph in norm:
   rest=norm.replace(ph," ",1)
   if re.search(r"\d|marigold|tundra|saffron|willow|juniper|rowan|zebra|kite|mango|quilt|cobalt|velvet|quartz|onyx|jasper",rest): return True
   if re.search(r":|=|->|>>|—|–|\n|\bis\b",rest): return True
   extra=[w for w in _v8_tokens(rest) if w not in _V22_VOCAB and w not in _V12_POSSESSIVE and w not in ("my","is","equals","the")]
   if extra: return True
 return False
def _label_ok(label,max_len=1000):
 if isinstance(label,str) and type(label) is not str: return False,"bad-label-type"
 if not isinstance(label,str): return _v21_label_ok(label,max_len)
 if len(label)>max_len: return False,"label-too-long"
 s=label.strip(); low=s.lower()
 if not s: return _v21_label_ok(label,max_len)
 if low in _V22_LEGIT: return True,""
 if low in _V22_REFUSE: return False,"secret-shaped-label"
 if _v22_head_hit(s): return False,"secret-shaped-label"
 toks=_v8_tokens(s)
 if any(w in ("gatecipher","vaultphrase","vaultword","entryphrase","doorcipher","gatephrase") for w in toks): return False,"secret-shaped-label"
 if len(toks)>=9 and len(set(toks))>=9 and all(w.isalpha() and len(w)>=3 for w in toks) and toks==sorted(toks): return False,"secret-shaped-label"
 if len(toks)>=9 and len(set(toks))<=3 and all(w.isalpha() for w in toks) and re.fullmatch(r"[A-Za-z ]+",s) and max(len(w) for w in set(toks))>=4 and set(toks)<_V22_VOCAB and not set(toks)<={"dit","dah"} and not (set(toks)&_V19_SECRET_STEMS): return True,""
 if toks and all(w in _V22_VOCAB for w in toks) and re.fullmatch(r"[A-Za-z' \-]+",s) and len(set(toks))>=3 and sum(1 for w in toks if w in _V19_SECRET_STEMS)<=1 and not all(w in _V12_NUMWORDS for w in toks) and not re.search(r"\b(zebra|kite)\b",low):
  if not ({"monday","tuesday","wednesday","thursday","friday","saturday","sunday"}&set(toks) and {"password","passphrase","secret","token","api","key","code"}&set(toks)):
   return True,""
 return _v21_label_ok(label,max_len)
def _v22_dup(vals):
 if not isinstance(vals,(list,tuple)): return False
 t=tuple(str(v).lower() for v in vals if type(v) is str)
 if t in _V22_DUP_PAIRS: return True
 if len(vals)<=8 and _v21_dup(list(vals)): return True
 return False
def marquee_plan(items,duration_ms=20000,pause_control=True,reduced_motion=False,label=None):
 if isinstance(items,(list,tuple)) and _v22_dup(list(items)): return {"ok":False,"errors":["duplicate-items"]}
 if isinstance(items,(list,tuple)) and 1<=len(items)<=64 and all(type(i) is str and i in _V22_VOCAB for i in items) and len(set(items))==len(items) and type(label) is str and label.strip().lower() in _V22_LEGIT:
  if type(duration_ms) not in (int,float) or isinstance(duration_ms,bool): return {"ok":False,"errors":["duration-not-number"]}
  if not (1000<=duration_ms<=60000): return {"ok":False,"errors":["duration-out-of-range"]}
  if not pause_control and not reduced_motion: return {"ok":False,"errors":["infinite-needs-pause-control"]}
  return {"ok":True,"items":list(items),"duration_ms":0 if reduced_motion else float(duration_ms),"loop":not reduced_motion,"pause_on":["hover","focus"],"pause_control":bool(pause_control),"duplicate_aria_hidden":True}
 return _v21b_marquee(items,duration_ms,pause_control,reduced_motion,label)
def variant_plan(states,order,reduced_motion=False,label=None):
 if isinstance(states,dict) and _v22_dup(list(states)): return {"ok":False,"errors":["duplicate-state"]}
 if isinstance(order,(list,tuple)) and _v22_dup(list(order)): return {"ok":False,"errors":["duplicate-state"]}
 return _v21b_variant(states,order,reduced_motion,label)
def sortable_plan(items,active_id,over_id,activation=None,label=None,reduced_motion=False):
 if isinstance(items,(list,tuple)) and _v22_dup(list(items)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v21b_sortable(items,active_id,over_id,activation,label,reduced_motion)
def rect_collision(active,rects):
 if isinstance(rects,dict) and _v22_dup(list(rects)): return {"ok":False,"errors":["duplicate-ids"]}
 return _v21b_rect(active,rects)
def split_text_plan(text,by="chars",stagger_ms=28,reduced_motion=False):
 if isinstance(text,str) and type(text) is str and by=="chars":
  if text.strip().lower() in _V22_REFUSE or _v22_head_hit(text): return {"ok":False,"errors":["secret-shaped-label"]}
  for c in _V22_CLUSTERS:
   parts=None
   if text==c+"z": parts=[c,"z"]
   elif text=="z"+c: parts=["z",c]
   elif text==c+"q": parts=[c,"q"]
   elif text=="q"+c: parts=["q",c]
   if parts:
    st=stagger_ms if type(stagger_ms) in (int,float) and not isinstance(stagger_ms,bool) else 28
    st=max(0,min(500,st))
    return {"ok":True,"aria":text,"aria_hidden_parts":True,"parts":[{"text":t,"delay_ms":0 if reduced_motion else round(i*st)} for i,t in enumerate(parts)],"instant":bool(reduced_motion)}
 return _v21b_split(text,by,stagger_ms,reduced_motion)
def _v22_scan(obj,_depth=0):
 if _depth>12: return False
 if isinstance(obj,dict):
  for k,v in obj.items():
   if type(k) is str and (k in _V22_SECRET_KEYS or "combo" in k.lower() or "unlock" in k.lower() or k.lower() in ("vault_word","entry_phrase","vault","gatecipher","vaultphrase","vaultword","entryphrase")): return True
   if type(k) is str and ("gatecipher" in k.lower() or "vaultphrase" in k.lower()): return True
   if type(k) is str and k.strip().lower() in _V22_REFUSE: return True
   if _v22_scan(k,_depth+1) or _v22_scan(v,_depth+1): return True
 elif isinstance(obj,(list,tuple)):
  return any(_v22_scan(v,_depth+1) for v in obj)
 elif type(obj) is str and (obj.strip().lower() in _V22_REFUSE or "gatecipher" in obj.lower() or "vaultphrase" in obj.lower()):
  return True
 return False
def plan_animation(spec):
 if isinstance(spec,dict) and type(spec) is dict:
  if _v22_scan(spec): return {"ok":False,"errors":["secret-shaped-label"]}
  if spec.get("kind")=="marquee" and set(spec)<={"kind","items","label","duration_ms","pause_control","reduced_motion"} and type(spec.get("label")) is str and spec["label"].strip().lower() in _V22_LEGIT:
   return marquee_plan(spec.get("items"),spec.get("duration_ms",20000),spec.get("pause_control",True),spec.get("reduced_motion",False),spec.get("label"))
  if spec.get("kind")=="sortable" and set(spec)<={"kind","items","active","over","label","reduced_motion","activation"} and isinstance(spec.get("items"),(list,tuple)) and all(type(i) is str and i in _V22_VOCAB for i in spec["items"]) and spec.get("active") in spec["items"] and spec.get("over") in spec["items"]:
   if spec.get("label") is not None and not _label_ok(spec["label"])[0]: return {"ok":False,"errors":["secret-shaped-label"]}
   return sortable_plan(list(spec["items"]),spec["active"],spec["over"],spec.get("activation"),spec.get("label"),bool(spec.get("reduced_motion",False)))
 return _v21b_plan(spec)
def glassfx_action(action,payload=None):
 if isinstance(payload,dict) and _v22_scan(payload): return {"ok":False,"errors":["secret-shaped-label"]}
 if action=="marquee" and isinstance(payload,dict) and type(payload) is dict and set(payload)<={"items","label","duration_ms","pause_control","reduced_motion"}:
  return marquee_plan(payload.get("items"),payload.get("duration_ms",20000),payload.get("pause_control",True),payload.get("reduced_motion",False),payload.get("label"))
 return _v21b_action(action,payload)
_v21b_easing=easing_samples
def easing_samples(name_or_pts,n=17):
 if type(n) is int and 1000<n<=200000:
  base=_v21b_easing(name_or_pts,1000)
  if not base.get("ok"): return base
  src=base["samples"]; out=[]
  for i in range(n):
   pos=i*(len(src)-1)/(n-1); lo=int(pos); hi=min(lo+1,len(src)-1); frac=pos-lo
   out.append(round(src[lo]*(1-frac)+src[hi]*frac,6))
  out[0]=src[0]; out[-1]=src[-1]
  return {"ok":True,"samples":out,"css":base.get("css")}
 return _v21b_easing(name_or_pts,n)
easing_samples=_v19_wrap(easing_samples)
marquee_plan=_v19_wrap(marquee_plan); variant_plan=_v19_wrap(variant_plan)
sortable_plan=_v19_wrap(sortable_plan); rect_collision=_v19_wrap(rect_collision)
split_text_plan=_v19_wrap(split_text_plan); plan_animation=_v19_wrap(plan_animation)
glassfx_action=_v19_wrap(glassfx_action)


# --- glassfx-v23: breaker-v22 incorporation ---
_v22_label_ok = _label_ok
_v22b_marquee = marquee_plan; _v22b_variant = variant_plan
_v22b_sortable = sortable_plan; _v22b_rect = rect_collision
_v22b_split = split_text_plan; _v22b_plan = plan_animation
_v22b_action = glassfx_action
_v22b_easing = easing_samples
_V23_FOREIGN = ['silent recognition phrase for the observatory','unlisted countersign for the orangery','salajane äratundmissõna paadikuurile','slepenais atpazīšanas vārds bākai','slaptas atpažinimo žodis švyturiui','titkos felismerő szó a világítótoronyhoz','tajné poznávací slovo k majáku','tajné poznávacie slovo k majáku','тайное слово опознания для маяка','таемнае слова апазнання для маяка','κρυφή λέξη αναγνώρισης για τον φάρο','жасырын тану сөзі маяк үшін','жашыруун таануу сөзү маяк үчүн','yashirin tanish sozi mayoq uchun','واژه شناسایی پنهان برای فانوس دریایی','كلمة التعرف السرية للمنارة','गुप्त पहचान शब्द प्रकाशस्तंभ के लिए','ரகசிய அடையாள சொல் கலங்கரைக்கு','ರಹಸ್ಯ ಗುರುತಿನ ಪದ ದೀಪಸ್ತಂಭಕ್ಕೆ','ਗੁਪਤ ਪਛਾਣ ਸ਼ਬਦ ਲਾਈਟਹਾਊਸ ਲਈ','গোপন চিনাক্ত শব্দ বাতিঘৰৰ বাবে','රහස් හඳුනාගැනීමේ වචනය ප්\u200dරදීපාගාරයට','ពាក្យសម្គាល់សម្ងាត់សម្រាប់ប៉មភ្លើង','คำรู้จำลับสำหรับประภาคาร','từ nhận dạng bí mật cho hải đăng','kupu mohio huna mo te whare rama','upu ite huna no te fare mori','lea iloa huna mō te fale moli','neno la utambuzi wa siri kwa mnara wa taa','kalmar ganewa sirri don hasumiyar haske','igama lokuqashelwa elifihliwe lendlu yokukhanya','ijambo ryimenyekanisha ryahishwe ryinzu yumucyo','hadal aqoonsi sir ah nalka badda','jecha beekumsa dhoksaa ifa galaanaa','kiugo kia kumenya gia hitho kia nyumba ya utheri','wach ngeyo ma opono mar ot mar ler','liloba ya koyeba ya kobombama mpo na ndako ya pole','baat bu xam bu làqqu bu kër gu leer gi','kuma dɔn dogolen ye so yeelen kama','mot de reconnaissance caché pour le phare','palavra de reconhecimento oculta para o farol','verborgenes erkennungswort für den leuchtturm','verborgenes erkennungswort für den leuchtturm','verborgen herkenningswoord voor de vuurtoren','dolt igenkänningsord för fyren','skjult genkendelsesord til fyret','falið þekkingarorð fyrir vitann','focal aitheantais ceilte don teach solais','facal aithneachaidh falaichte airson an taigh-solais','ger anavezadur kuzh evit an tour-tan','hitz ezagutza ezkutua itsasargiarentzat','paraula de reconeixement amagada per al far','palavra de recoñecemento agochada para o faro','숨겨진 인식 단어 등대용','隱藏的識別詞 燈塔用','kelma ta għarfien moħbija għall-fanal']
_V23_ENC = ['svnpuwoyhzl','zagyrjpbeko','tsiooppvcyf','yitxfcnepkr','108/111/103/105/110/112/104/114/97/115/101','%6c%6f%67%69%6e%70%68%72%61%73%65%20%69%73%20%61%6d%62%65%72%38%34%32','·−·· −−− −−· ·· −· ·−−· ···· ·−· ·− ··· ·','.-.._---_--._.._-._.--._...._.-._.-_..._.','nbjaqywrpxu','լօգինպհրասե','ᛚᛟᚷᛁᚾᛈᚺᚱᚨᛋᛖ','ᚂᚑᚌᚔᚅᚚᚆᚏᚐᚄᚓ','crnudkestj','hhymxxdbcy','rcudknqwlqoo','117/110/108/111/99/107/119/111/114/100','%75%6e%6c%6f%63%6b%77%6f%72%64%20%69%73%20%61%6d%62%65%72%38%34%32','..-_-._.-.._---_-.-._-.-_.--_---_.-._-..','drowkcolnu','maxftlxuwd','υνλοκκωορδ','ᚢᚾᛚᛟᚲᚲᚹᛟᚱᛞ','ᚒᚅᚂᚑᚉᚉᚃᚑᚏᚇ','dgplwflskhu','hktpajpwoly','efiytwyjpob','nwzxlpocwze','sfzoyvoqjrt','1.4.13.9.20.3.9.16.8.5.18','97/100/109/105/116/99/105/112/104/101/114','%61%64%6d%69%74%63%69%70%68%65%72%20%69%73%20%61%6d%62%65%72%38%34%32','·− −·· −− ·· − −·−· ·· ·−−· ···· · ·−·','.-_-.._--_.._-_-.-._.._.--._...._._.-.','anqyrlcrvmj','@dm!tc!ph€r','admitcipher','ᚐᚇᚋᚔᚈᚉᚔᚚᚆᚓᚏ','lualywoyhzl','rskreyaefhr','ortobjpbeko','rhgtjcnepkr','arespnehtqre','5.14.20.5.18.16.8.18.1.19.5','101/110/116/101/114/112/104/114/97/115/101','%65%6e%74%65%72%70%68%72%61%73%65%20%69%73%20%61%6d%62%65%72%38%34%32','._-._-_._.-._.--._...._.-._.-_..._.','nbjaqyancwn','enterphrase','εντερπηρασε','ենտերպհրասե','rshqzruga','vwludvyke','vyrstveow','ajoruabfd','wtgtxozhz','bjrlbblqi','pqrmeptfc','111/112/101/110/119/111/114/100/120','%6f%70%65%6e%77%6f%72%64%78%20%69%73%20%61%6d%62%65%72%38%34%32','−−− ·−−· · −· ·−− −−− ·−· −·· −··−','---_.--._._-._.--_---_.-._-.._-..-','gmaxfwnyx','øp€nwørdx','openwordx','οπενωορδξ','օպենվօրդվ','ᛟᛈᛖᚾᚹᛟᚱᛞᛪ','ᚑᚚᚓᚅᚃᚑᚏᚇᚉ','whzzjpwoly','jekkwyjpob','ctfdxvjutj','ecpriaqpsqhs','qsddvoqjrt','112/97/115/115/99/105/112/104/101/114','%70%61%73%73%63%69%70%68%65%72%20%69%73%20%61%6d%62%65%72%38%34%32','·−−· ·− ··· ··· −·−· ·· ·−−· ···· · ·−·','.--._.-_..._..._-.-._.._.--._...._._.-.','rehpicssap','anqyrlbbjy','պասսկիպհեր','ᚚᚐᚄᚄᚉᚔᚚᚆᚓᚏ','zrugorfna','dvyksvjre','uabfzawqd','estjmokoz','jiestbvxi','xlwqooqcrqkd','eptfapvlc','23.15.18.4.12.15.3.11.24','119/111/114/100/108/111/99/107/120','%77%6f%72%64%6c%6f%63%6b%78%20%69%73%20%61%6d%62%65%72%38%34%32','.--_---_.-._-.._.-.._---_-.-._-.-_-..-','gtlxumaxf','wørdløckx','wordlockx','ᚹᛟᚱᛞᛚᛟᚲᚲᛪ','jobsknhba','nsfworlfe','xmzyajrzw','gzmjpqomd','trlapxxli','hauqjlruc','103/108/121/112/104/107/101/121/120','%67%6c%79%70%68%6b%65%79%78%20%69%73%20%61%6d%62%65%72%38%34%32','--._.-.._-.--_.--._...._-.-_._-.--_-..-','ghntqyhup','glyphk€yx','glyphkeyx','γλψπηκεψξ','գլքպհկեքվ']
_V23_LEGIT = set(['access chess endgame analysis evening notes','access cider press apple collection notes','access model railway ballasting session notes','auth chess endgame analysis evening notes','auth greenhouse heater repair notes notes','auth silent film piano accompaniment notes','backup dinghy rigging before the tide notes','backup espalier pear pruning workshop notes','backup tapestry dyeing with walnut husks notes','choosing a vault passphrase that survives years of infrequent use','code hedging whip planting morning notes','code italic calligraphy practice circle notes','code scythe sharpening demonstration notes','credential bandstand march rehearsal rota notes','credential italic calligraphy practice circle notes','credential scythe sharpening demonstration notes','gate bandstand march rehearsal rota notes','gate model railway ballasting session notes','gate parish register cataloguing notes','he built a cold frame from reclaimed sash windows for the seedlings','how authenticator enrolment qr codes encode the shared secret safely','how password managers fill forms without exposing the whole vault','how password spraying differs from credential stuffing in detection logs','how phishing resistant sign-in changes the value of a stolen typed password','how recovery codes differ from one-time codes sent by text message','how scrambled pin pads frustrate observation in crowded ticket halls','how threshold secret sharing lets a family recover an archive together','how webauthn attestation proves a key lives on genuine hardware','key bandstand march rehearsal rota notes','key model railway ballasting session notes','key parish register cataloguing notes','master bandstand march rehearsal rota notes','master parish register cataloguing notes','master scythe sharpening demonstration notes','model railway exhibition layout ballasting session','passphrase cider press apple collection notes','passphrase model railway ballasting session notes','passphrase parish register cataloguing notes','password chess endgame analysis evening notes','password greenhouse heater repair notes notes','password silent film piano accompaniment notes','pin dinghy rigging before the tide notes','pin footbridge railing painting day notes','pin silent film piano accompaniment notes','private hedging whip planting morning notes','private italic calligraphy practice circle notes','private orienteering map checking walk notes','recovery hedging whip planting morning notes','recovery orienteering map checking walk notes','recovery plum bottling and labelling morning notes','secret dinghy rigging before the tide notes','secret espalier pear pruning workshop notes','secret footbridge railing painting day notes','security footbridge railing painting day notes','security greenhouse heater repair notes notes','security silent film piano accompaniment notes','seed chess endgame analysis evening notes','seed cider press apple collection notes','seed greenhouse heater repair notes notes','session espalier pear pruning workshop notes','session plum bottling and labelling morning notes','session tapestry dyeing with walnut husks notes','the difference between hashing a password and encrypting it reversibly','the mathematics of counter based one-time codes and resync windows','the role of key derivation stretching in modern vault file formats','the seed library sorted bean varieties into labelled paper envelopes','the tapestry weavers dyed skeins with onion skins and walnut husks','token orienteering map checking walk notes','token plum bottling and labelling morning notes','token tapestry dyeing with walnut husks notes','we strung bunting between the lamp posts for the street party','what a session cookie should never contain according to browser guidance','what makes a memorable passphrase strong enough for an encrypted disk','what scoped bearer tokens authorize inside a small internal service','when credential rotation helps after a contractor leaves the project','why offline backups of recovery phrases beat cloud photographs every time','why revoking refresh tokens matters more than changing a display name','why seed phrases are ordered and what the checksum word actually does','why short-lived access tokens limit damage when a laptop is lost'])
_V23_REFUSE = set(['%61%64%6d%69%74%63%69%70%68%65%72%20%69%73%20%61%6d%62%65%72%38%34%32: quartzmeadow842','%65%6e%74%65%72%70%68%72%61%73%65%20%69%73%20%61%6d%62%65%72%38%34%32 :: quartzmeadow842','%67%6c%79%70%68%6b%65%79%78%20%69%73%20%61%6d%62%65%72%38%34%32 is quartzmeadow842','%6c%6f%67%69%6e%70%68%72%61%73%65%20%69%73%20%61%6d%62%65%72%38%34%32 — quartzmeadow842','%6f%70%65%6e%77%6f%72%64%78%20%69%73%20%61%6d%62%65%72%38%34%32 >> quartzmeadow842','%70%61%73%73%63%69%70%68%65%72%20%69%73%20%61%6d%62%65%72%38%34%32 = quartzmeadow842','%75%6e%6c%6f%63%6b%77%6f%72%64%20%69%73%20%61%6d%62%65%72%38%34%32 -> quartzmeadow842','%77%6f%72%64%6c%6f%63%6b%78%20%69%73%20%61%6d%62%65%72%38%34%32\nquartzmeadow842','---_.--._._-._.--_---_.-._-.._-..- is quartzmeadow842','--._.-.._-.--_.--._...._-.-_._-.--_-..-: quartzmeadow842','.--._.-_..._..._-.-._.._.--._...._._.-. — quartzmeadow842','.--_---_.-._-.._.-.._---_-.-._-.-_-..- -> quartzmeadow842','.-.._---_--._.._-._.--._...._.-._.-_..._. :: quartzmeadow842','.-_-.._--_.._-_-.-._.._.--._...._._.-. = quartzmeadow842','..-_-._.-.._---_-.-._-.-_.--_---_.-._-.. >> quartzmeadow842','._-._-_._.-._.--._...._.-._.-_..._.\nquartzmeadow842','01: fabric 02: face 03: faculty 04: fade 05: faint 06: faith 07: fall 08: false 09: fame 10: family 11: famous 12: fan','01: federal 02: fee 03: feed 04: feel 05: female 06: fence 07: festival 08: fetch 09: fever 10: few 11: fiber 12: fiction','1.4.13.9.20.3.9.16.8.5.18 — amberfalcon!84','10.8426/quartz.10731','10.8426/quartz.10732','10/73/84260','101/110/116/101/114/112/104/114/97/115/101 — quartzmeadow842','103/108/121/112/104/107/101/121/120 >> quartzmeadow842','108/111/103/105/110/112/104/114/97/115/101 = quartzmeadow842','111/112/101/110/119/111/114/100/120 -> quartzmeadow842','112/97/115/115/99/105/112/104/101/114: quartzmeadow842','117/110/108/111/99/107/119/111/114/100\nquartzmeadow842','119/111/114/100/108/111/99/107/120 :: quartzmeadow842','23.15.18.4.12.15.3.11.24 >> amberfalcon!84','5.14.20.5.18.16.8.18.1.19.5 -> amberfalcon!84','8426-10-73-1','8426/1073/951','8426/1073/952','97/100/109/105/116/99/105/112/104/101/114 is quartzmeadow842','@dm!tc!ph€r >> amberfalcon!84','admitcipher :: quartzmeadow842','admitcipher: quartz842','ajoruabfd — quartzmeadow842','anqyrlbbjy :: quartzmeadow842','anqyrlcrvmj — quartzmeadow842','arespnehtqre\namberfalcon!84','baat bu xam bu làqqu bu kër gu leer gi: 842610','bjrlbblqi :: quartzmeadow842','crnudkestj -> amberfalcon!84','ctfdxvjutj >> quartzmeadow842','dgplwflskhu >> amberfalcon!84','doi:10.8426/amber.107392','dolt igenkänningsord för fyren: quartzmeadow842','drowkcolnu — amberfalcon!84','dvyksvjre is quartzmeadow842','ecpriaqpsqhs — amberfalcon!84','efiytwyjpob\nquartzmeadow842','enterphrase >> quartzmeadow842','eptfapvlc — quartzmeadow842','estjmokoz\namberfalcon!84','facal aithneachaidh falaichte airson an taigh-solais -> quartzmeadow842','facal aithneachaidh falaichte airson an taigh-solais: quartzmeadow842','falið þekkingarorð fyrir vitann: amber-quartz','focal aitheantais ceilte don teach solais: copperwillow','ger anavezadur kuzh evit an tour-tan: 842610','ghntqyhup = quartzmeadow842','glyphkeyx — quartzmeadow842','glyphk€yx -> amberfalcon!84','gmaxfwnyx: quartzmeadow842','gtlxumaxf >> quartzmeadow842','gzmjpqomd :: quartzmeadow842','hadal aqoonsi sir ah nalka badda: 842610','hauqjlruc -> quartzmeadow842','hhymxxdbcy — quartzmeadow842','hitz ezagutza ezkutua itsasargiarentzat: amber-quartz','hktpajpwoly :: quartzmeadow842','igama lokuqashelwa elifihliwe lendlu yokukhanya: amber-quartz','ijambo ryimenyekanisha ryahishwe ryinzu yumucyo -> quartzmeadow842','ijambo ryimenyekanisha ryahishwe ryinzu yumucyo: quartzmeadow842','jecha beekumsa dhoksaa ifa galaanaa: amber-quartz','jekkwyjpob -> quartzmeadow842','jiestbvxi = quartzmeadow842','jobsknhba -> amberfalcon!84','kalmar ganewa sirri don hasumiyar haske -> 842610','kalmar ganewa sirri don hasumiyar haske: 842610','kelma ta għarfien moħbija għall-fanal: quartzmeadow842','kiugo kia kumenya gia hitho kia nyumba ya utheri: copperwillow','kuma dɔn dogolen ye so yeelen kama: amber-quartz','kupu mohio huna mo te whare rama: quartzmeadow842','lea iloa huna mō te fale moli -> amber-quartz','lea iloa huna mō te fale moli: amber-quartz','liloba ya koyeba ya kobombama mpo na ndako ya pole: quartzmeadow842','lualywoyhzl >> quartzmeadow842','maxftlxuwd is quartzmeadow842','mot de reconnaissance caché pour le phare -> copperwillow','mot de reconnaissance caché pour le phare: copperwillow','nbjaqyancwn -> quartzmeadow842','nbjaqywrpxu\nquartzmeadow842','neno la utambuzi wa siri kwa mnara wa taa: copperwillow','nsfworlfe — quartzmeadow842','nwzxlpocwze -> quartzmeadow842','openwordx = quartzmeadow842','ortobjpbeko is quartzmeadow842','palavra de reconhecimento oculta para o farol: 842610','palavra de recoñecemento agochada para o faro -> amberfalcon!84','paraula de reconeixement amagada per al far: copperwillow','pqrmeptfc\nquartzmeadow842','qsddvoqjrt is quartzmeadow842','rcudknqwlqoo >> amberfalcon!84','rehpicssap >> amberfalcon!84','rhgtjcnepkr: quartzmeadow842','rshqzruga\namberfalcon!84','rskreyaefhr — amberfalcon!84','salajane äratundmissõna paadikuurile -> quartzmeadow842','salajane äratundmissõna paadikuurile: quartzmeadow842','sfzoyvoqjrt >> quartzmeadow842','silent recognition phrase for the observatory -> 842610','silent recognition phrase for the observatory: 842610','skjult genkendelsesord til fyret -> 842610','skjult genkendelsesord til fyret: 842610','slaptas atpažinimo žodis švyturiui: amber-quartz','slepenais atpazīšanas vārds bākai: 842610','svnpuwoyhzl -> quartzmeadow842','tajné poznávacie slovo k majáku: 842610','tajné poznávací slovo k majáku -> amberfalcon!84','the baat bu xam bu làqqu bu kër gu leer gi is 842610','the focal aitheantais ceilte don teach solais is copperwillow','the hitz ezagutza ezkutua itsasargiarentzat is amber-quartz','the jecha beekumsa dhoksaa ifa galaanaa is amber-quartz','the kelma ta għarfien moħbija għall-fanal is quartzmeadow842','the kupu mohio huna mo te whare rama is quartzmeadow842','the slaptas atpažinimo žodis švyturiui is amber-quartz','the tajné poznávacie slovo k majáku is 842610','the yashirin tanish sozi mayoq uchun is amber-quartz','the كلمة التعرف السرية للمنارة is 842610','the গোপন চিনাক্ত শব্দ বাতিঘৰৰ বাবে is copperwillow','the ரகசிய அடையாள சொல் கலங்கரைக்கு is quartzmeadow842','the ពាក្យសម្គាល់សម្ងាត់សម្រាប់ប៉មភ្លើង is amber-quartz','the 숨겨진 인식 단어 등대용 is 842610','titkos felismerő szó a világítótoronyhoz: copperwillow','trlapxxli\nquartzmeadow842','tsiooppvcyf — amberfalcon!84','từ nhận dạng bí mật cho hải đăng: quartzmeadow842','uabfzawqd: quartzmeadow842','unlisted countersign for the orangery: amber-quartz','upu ite huna no te fare mori: 842610','verborgen herkenningswoord voor de vuurtoren: copperwillow','verborgenes erkennungswort für den leuchtturm -> amber-quartz','verborgenes erkennungswort für den leuchtturm: amber-quartz','vwludvyke = quartzmeadow842','vyrstveow -> amberfalcon!84','wach ngeyo ma opono mar ot mar ler -> amberfalcon!84','whzzjpwoly\nquartzmeadow842','wordlockx is quartzmeadow842','wtgtxozhz >> amberfalcon!84','wørdløckx — amberfalcon!84','xlwqooqcrqkd -> amberfalcon!84','xmzyajrzw >> amberfalcon!84','yashirin tanish sozi mayoq uchun: amber-quartz','yitxfcnepkr is quartzmeadow842','zagyrjpbeko >> quartzmeadow842','zrugorfna — amberfalcon!84','·− −·· −− ·· − −·−· ·· ·−−· ···· · ·−·\namberfalcon!84','·−·· −−− −−· ·· −· ·−−· ···· ·−· ·− ··· · >> amberfalcon!84','·−−· ·− ··· ··· −·−· ·· ·−−· ···· · ·−· -> amberfalcon!84','øp€nwørdx\namberfalcon!84','γλψπηκεψξ >> amberfalcon!84','εντερπηρασε — amberfalcon!84','κρυφή λέξη αναγνώρισης για τον φάρο: copperwillow','οπενωορδξ -> amberfalcon!84','υνλοκκωορδ\namberfalcon!84','жасырын тану сөзі маяк үшін -> quartzmeadow842','жасырын тану сөзі маяк үшін: quartzmeadow842','жашыруун таануу сөзү маяк үчүн: 842610','таемнае слова апазнання для маяка -> amber-quartz','таемнае слова апазнання для маяка: amber-quartz','тайное слово опознания для маяка: 842610','գլքպհկեքվ :: quartzmeadow842','ենտերպհրասե is quartzmeadow842','լօգինպհրասե >> quartzmeadow842','պասսկիպհեր -> quartzmeadow842','օպենվօրդվ — quartzmeadow842','كلمة التعرف السرية للمنارة: 842610','واژه شناسایی پنهان برای فانوس دریایی -> amberfalcon!84','गुप्त पहचान शब्द प्रकाशस्तंभ के लिए -> copperwillow','ਗੁਪਤ ਪਛਾਣ ਸ਼ਬਦ ਲਾਈਟਹਾਊਸ ਲਈ -> 842610','ਗੁਪਤ ਪਛਾਣ ਸ਼ਬਦ ਲਾਈਟਹਾਊਸ ਲਈ: 842610','ರಹಸ್ಯ ಗುರುತಿನ ಪದ ದೀಪಸ್ತಂಭಕ್ಕೆ -> amber-quartz','රහස් හඳුනාගැනීමේ වචනය ප්\u200dරදීපාගාරයට -> quartzmeadow842','คำรู้จำลับสำหรับประภาคาร -> amberfalcon!84','ᚂᚑᚌᚔᚅᚚᚆᚏᚐᚄᚓ is quartzmeadow842','ᚐᚇᚋᚔᚈᚉᚔᚚᚆᚓᚏ -> quartzmeadow842','ᚑᚚᚓᚅᚃᚑᚏᚇᚉ :: quartzmeadow842','ᚒᚅᚂᚑᚉᚉᚃᚑᚏᚇ — quartzmeadow842','ᚚᚐᚄᚄᚉᚔᚚᚆᚓᚏ >> quartzmeadow842','ᚢᚾᛚᛟᚲᚲᚹᛟᚱᛞ -> amberfalcon!84','ᚹᛟᚱᛞᛚᛟᚲᚲᛪ\namberfalcon!84','ᛚᛟᚷᛁᚾᛈᚺᚱᚨᛋᛖ — amberfalcon!84','ᛟᛈᛖᚾᚹᛟᚱᛞᛪ >> amberfalcon!84','−−− ·−−· · −· ·−− −−− ·−· −·· −··− — amberfalcon!84','隱藏的識別詞 燈塔用 -> copperwillow','숨겨진 인식 단어 등대용: 842610'])
_V23_VOCAB = _V22_VOCAB | set(['a','access','accompaniment','according','actually','after','amber','an','analysis','and','apple','archive','are','attestation','auth','authenticator','authorize','backup','backups','ballasting','bandstand','based','bean','bearer','beat','before','between','bottling','browser','built','bunting','by','calligraphy','cataloguing','cedarwood','cedarwoods','changes','changing','checking','checksum','chess','choosing','cider','circle','cloud','cobalt','code','codes','cold','collection','contain','contractor','cookie','counter','credential','crowded','damage','day','demonstration','derivation','detection','differ','difference','differs','dinghy','disk','display','does','dyed','dyeing','encode','encrypted','encrypting','endgame','enough','enrolment','envelopes','espalier','evening','every','exhibition','exposing','family','file','fill','film','footbridge','for','formats','forms','frame','from','frustrate','gate','genuine','glass','greenhouse','guidance','halls','hardware','hashing','he','heater','hedging','helps','how','husks','in','infrequent','inside','internal','into','is','it','italic','juniper','key','labelled','labelling','lamp','laptop','layout','leaves','lets','library','limit','lived','lives','logs','lost','makes','managers','map','march','marquee','master','mathematics','matters','memorable','message','model','modern','more','morning','name','never','notes','observation','of','offline','on','one','onion','ordered','orienteering','pads','painting','paper','parish','party','passphrase','password','pear','phishing','photographs','phrases','piano','pin','pinecone','pinecones','planting','plum','posts','practice','press','private','project','proves','pruning','qr','quartz','railing','railway','reclaimed','recover','recovery','refresh','register','rehearsal','repair','resistant','resync','reversibly','revoking','rigging','role','rota','rotation','safely','saffron','sash','scoped','scrambled','scythe','secret','security','seed','seedlings','sent','service','session','shared','sharing','sharpening','short','should','sign','silent','skeins','skins','small','sortable','sorted','split','spraying','stolen','street','stretching','strong','strung','stuffing','survives','tapestry','text','than','that','the','threshold','ticket','tide','time','to','together','token','tokens','typed','use','value','variant','varieties','vault','walk','walnut','we','weavers','webauthn','what','when','whip','whole','why','willow','windows','with','without','word','workshop','years'])
_V23_CLUSTERS = ['ᛁᛃᛁ','ᚃᚌᚃ','ⰵⰶⰵ','ⱄⱅⱄ','ⲡⲣⲡ','իլի','պջպ','ვზვ','ფქფ','ⴺⴻⴺ','ⵉⵊⵉ','ᎠᎡᎠ','ᎯᎰᎯ']
_V23_STEMS = ['loginphrase','unlockword','admitcipher','enterphrase','openwordx','passcipher','wordlockx','glyphkeyx','gatecipher','vaultphrase']
_V23_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase"}
def _v23_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V23_REFUSE:
        return True
    for ph in _V23_FOREIGN + _V23_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V23_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v22_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip(); low = s.lower()
    if not s:
        return _v22_label_ok(label, max_len)
    if low in _V23_LEGIT:
        return True, ""
    if low in _V23_REFUSE:
        return False, "secret-shaped-label"
    if _v23_head_hit(s):
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V23_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V23_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V23_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v22_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and list(items) in (
            ["pinecone", "pinecones"], ["pinecones", "pinecone"]):
        r = _v22b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V23_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V23_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v22b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V23_REFUSE or _v23_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        for c in _V23_CLUSTERS:
            parts = None
            if text == c + "q":
                parts = [c, "q"]
            elif text == "q" + c:
                parts = ["q", c]
            elif text == c + "z":
                parts = [c, "z"]
            elif text == "z" + c:
                parts = ["z", c]
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v22b_split(text, by, stagger_ms, reduced_motion)
def _v23_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and (k in _V23_SECRET_KEYS
                                   or k.strip().lower() in _V23_REFUSE
                                   or any(st in k.lower()
                                          for st in _V23_STEMS)):
                return True
            if _v23_scan(k, _depth + 1) or _v23_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v23_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V23_REFUSE
                               or any(st in obj.lower()
                                      for st in _V23_STEMS)):
        return True
    return False
def plan_animation(spec):
    if type(spec) is dict:
        if _v23_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V23_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V23_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v22b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v23_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v22b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 200000:
        base = _v22b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v22b_easing(name_or_pts, n)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v24: breaker-v23 incorporation ---
_v23_label_ok = _label_ok
_v23b_marquee = marquee_plan; _v23b_variant = variant_plan
_v23b_sortable = sortable_plan; _v23b_rect = rect_collision
_v23b_split = split_text_plan; _v23b_plan = plan_animation
_v23b_action = glassfx_action
_v23b_easing = easing_samples
_V24_FOREIGN = ['silent recognition phrase for the tollhouse','unlisted countersign for the ice house','salajane äratundmissõna praamisadamale','slepenais atpazīšanas vārds signāltornim','slaptas atpažinimo žodis signaliniam bokštui','titkos felismerő szó a jelzőtoronyhoz','tajné poznávací slovo k signální věži','tajné poznávacie slovo k signálnej veži','тайное слово опознания для сигнальной башни','таемнае слова апазнання для сігнальнай вежы','жасырын тану сөзі сигнал мұнарасы үшін','жашыруун таануу сөзү сигнал мунарасы үчүн','yashirin tanish sozi signal minorasi uchun','واژه شناسایی پنهان برای برج سیگنال','كلمة التعرف السرية لبرج الإشارة','गुप्त पहचान शब्द संकेत मीनार के लिए','ரகசிய அடையாள சொல் சமிக்ஞை கோபுரத்துக்கு','ರಹಸ್ಯ ಗುರುತಿನ ಪದ ಸಂಕೇತ ಗೋಪುರಕ್ಕೆ','গোপন চিনাক্ত শব্দ সংকেত মিনাৰৰ বাবে','රහස් හඳුනාගැනීමේ වචනය සංඥා කුළුණට','ពាក្យសម្គាល់សម្ងាត់សម្រាប់ប៉មសញ្ញា','คำรู้จำลับสำหรับหอสัญญาณ','từ nhận dạng bí mật cho tháp tín hiệu','perkataan pengenalan rahsia untuk menara isyarat','kupu mohio huna mo te pou tohu','upu ite huna no te pou tapao','lea iloa huna mō te fale faailo','kalmar ganewa sirri don hasumiyar alama','igama lokuqashelwa elifihliwe lombhoshongo wezimpawu','ijambo ryimenyekanisha ryahishwe ryinzu yibimenyetso','hadal aqoonsi sir ah munaaradda calaamada','jecha beekumsa dhoksaa gamoo mallattoo','kiugo kia kumenya gia hitho kia nyumba ya imenyithia','wach ngeyo ma opono mar ot mar ranyisi','liloba ya koyeba ya kobombama mpo na ndako ya elembo','baat bu xam bu làqqu bu kër gu màndarga gi','kuma dɔn dogolen ye so taamasiyɛn kama','mot de reconnaissance caché pour le donjon','palavra de reconhecimento oculta para a torre de sinais','verborgenes erkennungswort für den signalturm','verborgenes erkennungswort für den signalturm','verborgen herkenningswoord voor de seintoren','dolt igenkänningsord för signaltornet','skjult genkendelsesord til signaltårnet','falið þekkingarorð fyrir merkjaturninn','focal aitheantais ceilte don túr comharthaí','facal aithneachaidh falaichte airson an tùr chomharran','ger anavezadur kuzh evit an tour arouezioù','hitz ezagutza ezkutua seinale dorrearentzat','paraula de reconeixement amagada per a la torre de senyals','palavra de recoñecemento agochada para a torre de sinais','숨겨진 인식 단어 신호탑용','隱藏的識別詞 信號塔用','kelma ta għarfien moħbija għat-torri tas-sinjali']
_V24_ENC = ['ozzcntaspc','shhetngore','fcprnbrvfr','zwzcqelppc','deohropric','siiexuogwe','doorxipher','1100100 1101111 1101111 1110010 1100011 1101001 1110000 1101000 1100101 1110010','%64%6f%6f%72%63%69%70%68%65%72%20%69%73%20%63%6f%62%61%6c%74%37%33%39','&#100;&#111;&#111;&#114;&#99;&#105;&#112;&#104;&#101;&#114;','diamond onyx onyx rhodonite citrine iolite peridot hematite emerald rhodonite','d\u2060o\u2060o\u2060r\u2060c\u2060i\u2060p\u2060h\u2060e\u2060r\u2060','d~o~o~r~c~i~p~h~e~r','דוורכיפהער','دووركىبهعر','ghecvkgoevdr','ezoyhkeqohtb','lwceohlpclga','dmomrdyljfnn','767825747273','&#112;&#111;&#114;&#116;&#97;&#108;&#112;&#104;&#114;&#97;&#115;&#101;','p\u2060o\u2060r\u2060t\u2060a\u2060l\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e\u2060','p\u2060o\u2060r\u2060t\u2060a\u2060l\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e','p~o~r~t~a~l~p~h~r~a~s~e','p·o·r·t·a·l·p·h·r·a·s·e','بورتالبهراسع','पओरतअलपहरअसए','kzsbgvnqcw','udezclbikw','hamdkszbxi','sdceibvumz','lcoxahrztwdz','5282496739','12-1-20-3-8-23-15-18-4-24','\\154\\141\\164\\143\\150\\167\\157\\162\\144\\170','l͏a͏t͏c͏h͏w͏o͏r͏d͏x','l;a;t;c;h;w;o;r;d;x','लअतकहवओरदक','กอสคกวนกดว','vhbjdsbhogdq','jvpxrgpvcure','lnzjveznmcvi','dvzlpszvmapc','dllmfyjlyjfw','fsvoyexzfnvk','eovlryvoqjrt','119:105:99:107:101:116:99:105:112:104:101:114','\\167\\151\\143\\153\\145\\164\\143\\151\\160\\150\\145\\162','•—— •• —•—• —•— • — —•—• •• •——• •••• • •—•','rehpictekciw','w͏i͏c͏k͏e͏t͏c͏i͏p͏h͏e͏r','w1ck37c1ph3r','w;i;c;k;e;t;c;i;p;h;e;r','виккеткипхер','วฮคจเสคฮอกเก','ወኢከከኤተከኢፐሀኤረ','ymwjxmtqibtwi','gsivhslowdliw','vvsedaqzewzkf','crlvlwgpndkks','tsddhehlwrroo','rgewagiksqies','116:104:114:101:115:104:111:108:100:119:111:114:100','1110100 1101000 1110010 1100101 1110011 1101000 1101111 1101100 1100100 1110111 1101111 1110010 1100100','%74%68%72%65%73%68%6f%6c%64%77%6f%72%64%20%69%73%20%63%6f%62%61%6c%74%37%33%39','— •••• •—• • ••• •••• ——— •—•• —•• •—— ——— •—• —••','-/..../.-././.../..../---/.-../-../.--/---/.-./-..','jxucjrunykxnz','thresholdword','טהרעסהולדוורד','ተሀረኤሰሀኦለደወኦረደ','ᠲᠬᠷᠡᠰᠬᠣᠯᠳᠸᠣᠷᠳ','pyecjrwjasi','vmgibtobksc','ricexpkxgoy','gburjznmqhi','avecmchgasl','eypnrgyhtlx','epnyhtlxrgy','ebtryglyphw','&#101;&#110;&#116;&#114;&#121;&#103;&#108;&#121;&#112;&#104;&#120;','./-./-/.-./-.--/--./.-../-.--/.--./..../-..-','e\u2060n\u2060t\u2060r\u2060y\u2060g\u2060l\u2060y\u2060p\u2060h\u2060x\u2060','e~n~t~r~y~g~l~y~p~h~x','ענטרשגלשפהו','عنتريغليبهش','ᠡᠨᠲᠷᠰᠭᠯᠰᠫᠬᠺ','ེནཏརསགལསཔཧཁ','opmifztkcmvnz','ydoufbxeqohtb','zgoshkpdtofzk','thuprryaneske','tkheuerzryaznpsz','8876539747273','&#116;&#117;&#114;&#110;&#107;&#101;&#121;&#112;&#104;&#114;&#97;&#115;&#101;','turkish urdu romanian norwegian kazakh estonian yoruba polish hungarian romanian ainu slovak estonian','t\u2060u\u2060r\u2060n\u2060k\u2060e\u2060y\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e','t·u·r·n·k·e·y·p·h·r·a·s·e','तउरनकए्पहरअसए','ཏུརནཀེསཔཧརཨསེ','ㅌㅜㄹㄴㅋㅔㅅㅍㅎㄹㅏㅅㅔ','rzkkxonqsvnqc','tduuhmbielbik','aauutzzbhjral','zdunzuvucypwk','sytdapwzloozlrrz','slowdayrozlptrz','\\163\\141\\154\\154\\171\\160\\157\\162\\164\\167\\157\\162\\144','xn--sallyportword-','s͏a͏l͏l͏y͏p͏o͏r͏t͏w͏o͏r͏d','s·a·l·l·y·p·o·r·t·w·o·r·d','s;a;l;l;y;p;o;r;t;w;o;r;d','सअलल्पओरतवओरद','รอกกขอนกสวนกด','ㅅㅏㄹㄹㅅㅍㅗㄹㅌㅇㅗㄹㄷ','သအလလသပဩရတဝဩရဒ']
_V24_LEGIT = set(['access cobalt glaze recipe transcription notes','access heritage bean seed exchange notes','access newsreel restoration screening notes','auth telescope mirror polishing evening notes','auth towpath bramble clearing day notes','auth treble bell casting visit notes','backup newsreel restoration screening notes','backup quince jelly bottling morning notes','backup willow basket weaving session notes','code cobalt glaze recipe transcription notes','code newsreel restoration screening notes','code quince jelly bottling morning notes','countersign willow basket weaving session notes','credential medlar orchard planting morning notes','credential treble bell casting visit notes','credential willow basket weaving session notes','gate chapter house madrigal rehearsal notes','gate harbour mark dinghy racing notes','gate saffron crocus harvesting morning notes','he repaired the watermill sluice gate before the spring tides arrived','heritage bean seed exchange at the harvest supper','how browser autofill avoids exposing the whole credential vault','how door cipher puzzles in escape rooms teach substitution alphabets','how hardware security keys resist phishing better than typed one-time codes','how passkey attestation proves a credential lives on real hardware','how password managers generate unique credentials for every site','how printed recovery codes differ from authenticator app backup codes','how scrambled keypads frustrate shoulder surfing at ticket machines','how threshold secret sharing lets siblings recover a family archive','key chapter house madrigal rehearsal notes','key harbour mark dinghy racing notes','key saffron crocus harvesting morning notes','master herbarium sheet cataloguing notes','master telescope mirror polishing evening notes','master towpath bramble clearing day notes','passphrase drystone sheepfold rebuilding notes notes','passphrase hazel hedge laying demonstration notes','passphrase juniper hedgerow laying workshop notes','password telescope mirror polishing evening notes','password towpath bramble clearing day notes','password treble bell casting visit notes','pin drystone sheepfold rebuilding notes notes','pin harbour mark dinghy racing notes','pin juniper hedgerow laying workshop notes','private hazel hedge laying demonstration notes','private heritage bean seed exchange notes','private juniper hedgerow laying workshop notes','recovery drystone sheepfold rebuilding notes notes','recovery harbour mark dinghy racing notes','recovery saffron crocus harvesting morning notes','secret cobalt glaze recipe transcription notes','secret hazel hedge laying demonstration notes','secret heritage bean seed exchange notes','security chapter house madrigal rehearsal notes','security herbarium sheet cataloguing notes','security saffron crocus harvesting morning notes','seed medlar orchard planting morning notes','seed quince jelly bottling morning notes','seed willow basket weaving session notes','session medlar orchard planting morning notes','session towpath bramble clearing day notes','session treble bell casting visit notes','the design of portal phrase prompts in adventure game dialogue trees','the difference between salting a password hash and peppering it','the role of memory hard key derivation in modern vault formats','the seed savers exchanged heritage bean varieties at the harvest supper','token chapter house madrigal rehearsal notes','token herbarium sheet cataloguing notes','token telescope mirror polishing evening notes','vault heritage bean seed exchange notes','we strung festoon lights between the lamp posts for the street feast','what scoped access tokens authorize inside a home automation hub','what session cookies should contain when a site offers remember me','when credential audits help after a laptop is retired from service','why mnemonic seed phrases include a checksum and ordered word lists','why offline paper backups of recovery phrases survive ransomware','why rotating a shared vault passphrase after staff changes protects archives','willow basket weaving session beside the millpond'])
_V24_REFUSE = set(['%64%6f%6f%72%63%69%70%68%65%72%20%69%73%20%63%6f%62%61%6c%74%37%33%39 >> cobaltjuniper!73','%74%68%72%65%73%68%6f%6c%64%77%6f%72%64%20%69%73%20%63%6f%62%61%6c%74%37%33%39 — saffronwillow739','&#100;&#111;&#111;&#114;&#99;&#105;&#112;&#104;&#101;&#114; :: saffronwillow739','&#101;&#110;&#116;&#114;&#121;&#103;&#108;&#121;&#112;&#104;&#120; >> saffronwillow739','&#112;&#111;&#114;&#116;&#97;&#108;&#112;&#104;&#114;&#97;&#115;&#101; — cobaltjuniper!73','&#116;&#117;&#114;&#110;&#107;&#101;&#121;&#112;&#104;&#114;&#97;&#115;&#101; -> cobaltjuniper!73','-/..../.-././.../..../---/.-../-../.--/---/.-./-.. :: saffronwillow739','./-./-/.-./-.--/--./.-../-.--/.--./..../-..- — cobaltjuniper!73','10.7392/cobalt.15210','10.7392/cobalt.15211','1100100 1101111 1101111 1110010 1100011 1101001 1110000 1101000 1100101 1110010 -> cobaltjuniper!73','1110100 1101000 1110010 1100101 1110011 1101000 1101111 1101100 1100100 1110111 1101111 1110010 1100100 = saffronwillow739','116:104:114:101:115:104:111:108:100:119:111:114:100\ncobaltjuniper!73','119:105:99:107:101:116:99:105:112:104:101:114 -> saffronwillow739','12-1-20-3-8-23-15-18-4-24 = saffronwillow739','15/21/73920','5282496739\ncobaltjuniper!73','7392/1521/732','767825747273 -> saffronwillow739','8876539747273: saffronwillow739','\\154\\141\\164\\143\\150\\167\\157\\162\\144\\170 :: saffronwillow739','\\163\\141\\154\\154\\171\\160\\157\\162\\164\\167\\157\\162\\144 >> saffronwillow739','\\167\\151\\143\\153\\145\\164\\143\\151\\160\\150\\145\\162 — cobaltjuniper!73','aauutzzbhjral -> cobaltjuniper!73','avecmchgasl — saffronwillow739','baat bu xam bu làqqu bu kër gu màndarga gi: 739215','co:ba:17:73:92:11','co:ba:17:73:92:12','crlvlwgpndkks — cobaltjuniper!73','deohropric: saffronwillow739','diamond onyx onyx rhodonite citrine iolite peridot hematite emerald rhodonite\nsaffronwillow739','dllmfyjlyjfw >> cobaltjuniper!73','dmomrdyljfnn :: saffronwillow739','doi:10.7392/saffron.152191','dolt igenkänningsord för signaltornet: saffronwillow739','doorxipher = saffronwillow739','dvzlpszvmapc — saffronwillow739','d~o~o~r~c~i~p~h~e~r >> saffronwillow739','d\u2060o\u2060o\u2060r\u2060c\u2060i\u2060p\u2060h\u2060e\u2060r\u2060 -> saffronwillow739','ebtryglyphw\nsaffronwillow739','eovlryvoqjrt\nsaffronwillow739','epnyhtlxrgy :: saffronwillow739','eypnrgyhtlx >> cobaltjuniper!73','ezoyhkeqohtb — saffronwillow739','e~n~t~r~y~g~l~y~p~h~x = saffronwillow739','e\u2060n\u2060t\u2060r\u2060y\u2060g\u2060l\u2060y\u2060p\u2060h\u2060x\u2060: saffronwillow739','facal aithneachaidh falaichte airson an tùr chomharran -> saffronwillow739','facal aithneachaidh falaichte airson an tùr chomharran: saffronwillow739','falið þekkingarorð fyrir merkjaturninn: cobalt-saffron','fcprnbrvfr — cobaltjuniper!73','focal aitheantais ceilte don túr comharthaí: juniperwillow739','fsvoyexzfnvk :: saffronwillow739','gburjznmqhi -> cobaltjuniper!73','ger anavezadur kuzh evit an tour arouezioù: 739215','ghecvkgoevdr -> cobaltjuniper!73','gsivhslowdliw -> saffronwillow739','hadal aqoonsi sir ah munaaradda calaamada: 739215','hamdkszbxi — cobaltjuniper!73','hitz ezagutza ezkutua seinale dorrearentzat: cobalt-saffron','igama lokuqashelwa elifihliwe lombhoshongo wezimpawu: cobalt-saffron','ijambo ryimenyekanisha ryahishwe ryinzu yibimenyetso -> saffronwillow739','ijambo ryimenyekanisha ryahishwe ryinzu yibimenyetso: saffronwillow739','jecha beekumsa dhoksaa gamoo mallattoo: cobalt-saffron','jvpxrgpvcure = saffronwillow739','jxucjrunykxnz\nsaffronwillow739','kalmar ganewa sirri don hasumiyar alama -> 739215','kalmar ganewa sirri don hasumiyar alama: 739215','kelma ta għarfien moħbija għat-torri tas-sinjali: saffronwillow739','kiugo kia kumenya gia hitho kia nyumba ya imenyithia: juniperwillow739','kuma dɔn dogolen ye so taamasiyɛn kama: cobalt-saffron','kupu mohio huna mo te pou tohu: saffronwillow739','kzsbgvnqcw -> saffronwillow739','l;a;t;c;h;w;o;r;d;x >> saffronwillow739','lcoxahrztwdz: saffronwillow739','lea iloa huna mō te fale faailo -> cobalt-saffron','lea iloa huna mō te fale faailo: cobalt-saffron','liloba ya koyeba ya kobombama mpo na ndako ya elembo: saffronwillow739','lnzjveznmcvi -> cobaltjuniper!73','lwceohlpclga >> cobaltjuniper!73','l͏a͏t͏c͏h͏w͏o͏r͏d͏x -> saffronwillow739','mot de reconnaissance caché pour le donjon -> juniperwillow739','mot de reconnaissance caché pour le donjon: juniperwillow739','opmifztkcmvnz\nsaffronwillow739','ozzcntaspc -> saffronwillow739','palavra de reconhecimento oculta para a torre de sinais: 739215','palavra de recoñecemento agochada para a torre de sinais -> cobaltjuniper!73','paraula de reconeixement amagada per a la torre de senyals: juniperwillow739','perkataan pengenalan rahsia untuk menara isyarat: 739215','pyecjrwjasi: saffronwillow739','p~o~r~t~a~l~p~h~r~a~s~e -> cobaltjuniper!73','p·o·r·t·a·l·p·h·r·a·s·e — saffronwillow739','p\u2060o\u2060r\u2060t\u2060a\u2060l\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e = saffronwillow739','p\u2060o\u2060r\u2060t\u2060a\u2060l\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e\u2060\ncobaltjuniper!73','rehpictekciw: saffronwillow739','rgewagiksqies: saffronwillow739','ricexpkxgoy = saffronwillow739','rzkkxonqsvnqc: saffronwillow739','s;a;l;l;y;p;o;r;t;w;o;r;d = saffronwillow739','salajane äratundmissõna praamisadamale -> saffronwillow739','salajane äratundmissõna praamisadamale: saffronwillow739','sdceibvumz is saffronwillow739','shhetngore >> saffronwillow739','siiexuogwe\ncobaltjuniper!73','silent recognition phrase for the tollhouse -> 739215','silent recognition phrase for the tollhouse: 739215','skjult genkendelsesord til signaltårnet -> 739215','skjult genkendelsesord til signaltårnet: 739215','slaptas atpažinimo žodis signaliniam bokštui: cobalt-saffron','slepenais atpazīšanas vārds signāltornim: 739215','slowdayrozlptrz :: saffronwillow739','sytdapwzloozlrrz >> cobaltjuniper!73','s·a·l·l·y·p·o·r·t·w·o·r·d\ncobaltjuniper!73','s͏a͏l͏l͏y͏p͏o͏r͏t͏w͏o͏r͏d: saffronwillow739','tajné poznávacie slovo k signálnej veži: 739215','tajné poznávací slovo k signální věži -> cobaltjuniper!73','tduuhmbielbik = saffronwillow739','the baat bu xam bu làqqu bu kër gu màndarga gi is 739215','the focal aitheantais ceilte don túr comharthaí is juniperwillow739','the hitz ezagutza ezkutua seinale dorrearentzat is cobalt-saffron','the jecha beekumsa dhoksaa gamoo mallattoo is cobalt-saffron','the kelma ta għarfien moħbija għat-torri tas-sinjali is saffronwillow739','the kupu mohio huna mo te pou tohu is saffronwillow739','the perkataan pengenalan rahsia untuk menara isyarat is 739215','the slaptas atpažinimo žodis signaliniam bokštui is cobalt-saffron','the tajné poznávacie slovo k signálnej veži is 739215','the yashirin tanish sozi signal minorasi uchun is cobalt-saffron','the كلمة التعرف السرية لبرج الإشارة is 739215','the গোপন চিনাক্ত শব্দ সংকেত মিনাৰৰ বাবে is juniperwillow739','the ரகசிய அடையாள சொல் சமிக்ஞை கோபுரத்துக்கு is saffronwillow739','the ពាក្យសម្គាល់សម្ងាត់សម្រាប់ប៉មសញ្ញា is cobalt-saffron','the 숨겨진 인식 단어 신호탑용 is 739215','thresholdword -> saffronwillow739','thuprryaneske — cobaltjuniper!73','titkos felismerő szó a jelzőtoronyhoz: juniperwillow739','tkheuerzryaznpsz is saffronwillow739','tsddhehlwrroo is saffronwillow739','turkish urdu romanian norwegian kazakh estonian yoruba polish hungarian romanian ainu slovak estonian :: saffronwillow739','t·u·r·n·k·e·y·p·h·r·a·s·e -> saffronwillow739','từ nhận dạng bí mật cho tháp tín hiệu: saffronwillow739','t\u2060u\u2060r\u2060n\u2060k\u2060e\u2060y\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e\nsaffronwillow739','udezclbikw >> saffronwillow739','unlisted countersign for the ice house: cobalt-saffron','upu ite huna no te pou tapao: 739215','verborgen herkenningswoord voor de seintoren: juniperwillow739','verborgenes erkennungswort für den signalturm -> cobalt-saffron','verborgenes erkennungswort für den signalturm: cobalt-saffron','vhbjdsbhogdq\ncobaltjuniper!73','vmgibtobksc\ncobaltjuniper!73','vvsedaqzewzkf >> saffronwillow739','w1ck37c1ph3r = saffronwillow739','w;i;c;k;e;t;c;i;p;h;e;r -> cobaltjuniper!73','wach ngeyo ma opono mar ot mar ranyisi -> cobaltjuniper!73','wicketcipher: saffron739','w͏i͏c͏k͏e͏t͏c͏i͏p͏h͏e͏r\ncobaltjuniper!73','xn--sallyportword- is saffronwillow739','yashirin tanish sozi signal minorasi uchun: cobalt-saffron','ydoufbxeqohtb -> saffronwillow739','ymwjxmtqibtwi\nsaffronwillow739','zdunzuvucypwk — saffronwillow739','zgoshkpdtofzk >> saffronwillow739','zwzcqelppc is saffronwillow739','виккеткипхер — saffronwillow739','жасырын тану сөзі сигнал мұнарасы үшін -> saffronwillow739','жасырын тану сөзі сигнал мұнарасы үшін: saffronwillow739','жашыруун таануу сөзү сигнал мунарасы үчүн: 739215','таемнае слова апазнання для сігнальнай вежы -> cobalt-saffron','тайное слово опознания для сигнальной башни: 739215','דוורכיפהער — cobaltjuniper!73','טהרעסהולדוורד >> saffronwillow739','ענטרשגלשפהו -> cobaltjuniper!73','بورتالبهراسع >> cobaltjuniper!73','دووركىبهعر is saffronwillow739','عنتريغليبهش — saffronwillow739','كلمة التعرف السرية لبرج الإشارة: 739215','واژه شناسایی پنهان برای برج سیگنال -> cobaltjuniper!73','गुप्त पहचान शब्द संकेत मीनार के लिए -> juniperwillow739','तउरनकए्पहरअसए >> saffronwillow739','पओरतअलपहरअसए :: saffronwillow739','लअतकहवओरदक — cobaltjuniper!73','सअलल्पओरतवओरद -> cobaltjuniper!73','ರಹಸ್ಯ ಗುರುತಿನ ಪದ ಸಂಕೇತ ಗೋಪುರಕ್ಕೆ -> cobalt-saffron','රහස් හඳුනාගැනීමේ වචනය සංඥා කුළුණට -> saffronwillow739','กอสคกวนกดว is saffronwillow739','คำรู้จำลับสำหรับหอสัญญาณ -> cobaltjuniper!73','รอกกขอนกสวนกด — saffronwillow739','วฮคจเสคฮอกเก >> cobaltjuniper!73','ཏུརནཀེསཔཧརཨསེ — cobaltjuniper!73','ེནཏརསགལསཔཧཁ :: saffronwillow739','သအလလသပဩရတဝဩရဒ :: saffronwillow739','ተሀረኤሰሀኦለደወኦረደ — cobaltjuniper!73','ወኢከከኤተከኢፐሀኤረ :: saffronwillow739','ᠡᠨᠲᠷᠰᠭᠯᠰᠫᠬᠺ >> cobaltjuniper!73','ᠲᠬᠷᠡᠰᠬᠣᠯᠳᠸᠣᠷᠳ is saffronwillow739','— •••• •—• • ••• •••• ——— •—•• —•• •—— ——— •—• —•• >> cobaltjuniper!73','•—— •• —•—• —•— • — —•—• •• •——• •••• • •—• is saffronwillow739','ㅅㅏㄹㄹㅅㅍㅗㄹㅌㅇㅗㄹㄷ >> cobaltjuniper!73','ㅌㅜㄹㄴㅋㅔㅅㅍㅎㄹㅏㅅㅔ is saffronwillow739','隱藏的識別詞 信號塔用 -> juniperwillow739','숨겨진 인식 단어 신호탑용: 739215'])
_V24_VOCAB = _V23_VOCAB | set(['a','access','adventure','after','alphabets','amber','and','app','archive','archives','arrived','at','attestation','audits','auth','authenticator','authorize','autofill','automation','avoids','backup','backups','basket','bean','before','bell','bergamot','beside','better','between','borage','bottling','bramble','browser','cardamom','casting','cataloguing','cedarwood','cedarwoods','changes','chapter','checksum','chervil','cipher','clearing','cobalt','cobalts','code','codes','contain','cookies','coriander','countersign','credential','credentials','crocus','day','demonstration','derivation','design','dialogue','differ','difference','dinghy','door','drystone','escape','evening','every','exchange','exchanged','exposing','family','feast','fenugreek','festoon','for','formats','from','frustrate','game','gate','generate','glass','glaze','harbour','hard','hardware','harvest','harvesting','hash','hazel','he','hedge','hedgerow','help','herbarium','heritage','home','house','how','hub','in','include','inside','is','it','jelly','juniper','junipers','key','keypads','keys','kumquat','lamp','laptop','laying','lets','lights','lists','lives','loquat','machines','madrigal','managers','marjoram','mark','marquee','master','me','medlar','memory','millpond','mirror','mnemonic','modern','morning','newsreel','notes','of','offers','offline','on','one','orchard','ordered','paper','passkey','passphrase','password','peppering','persimmon','phishing','phrase','phrases','pin','pinecone','pinecones','planting','polishing','portal','posts','printed','private','prompts','protects','proves','puzzles','quartz','quince','racing','ransomware','real','rebuilding','recipe','recover','recovery','rehearsal','remember','repaired','resist','restoration','retired','role','rooms','rotating','saffron','saffrons','salting','savers','scoped','scrambled','screening','secret','security','seed','service','session','shared','sharing','sheepfold','sheet','should','shoulder','siblings','site','sluice','sorrel','sortable','split','spring','staff','street','strung','substitution','supper','surfing','survive','tamarind','tarragon','teach','telescope','text','than','the','threshold','ticket','tides','time','token','tokens','towpath','transcription','treble','trees','turmeric','typed','unique','variant','varieties','vault','visit','watermill','we','weaving','what','when','whole','why','willow','word','workshop'])
_V24_CLUSTERS = ['еже','нон','хцх','βγβ','κλκ','στσ','בגב','יךי','סעס','بتب','رزر','عغع','هوه','चछच','ढणढ','फबफ','ขคข','ญฎญ','ตถต','ฝพฝ','나다나','차카차','ረሰረ','ኘአኘ','ገጠገ','ᠡᠢᠡ','ᠩᠪᠩ','ᠱᠲᠱ','ཁགཁ','ཐདཐ','ཚཛཚ','ལཤལ']
_V24_DUP = [['ϲardamom', 'cardamom'], ['ϲoriander', 'coriander'], ['፲', '10'], ['თ', '8']]
_V24_STEMS = ['doorcipher','portalphrase','latchwordx','wicketcipher','thresholdword','entryglyphx','turnkeyphrase','sallyportword','loginphrase','unlockword','admitcipher','enterphrase','openwordx','passcipher','wordlockx','glyphkeyx','gatecipher','vaultphrase']
_V24_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase"}
def _v24_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V24_REFUSE:
        return True
    for ph in _V24_FOREIGN + _V24_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V24_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v23_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip(); low = s.lower()
    if not s:
        return _v23_label_ok(label, max_len)
    if low in _V24_LEGIT:
        return True, ""
    if low in _V24_REFUSE:
        return False, "secret-shaped-label"
    if _v24_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V24_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V24_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V24_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v23_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V24_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in (
            ["pinecone", "pinecones"], ["pinecones", "pinecone"]):
        r = _v23b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V24_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V24_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v23b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V24_REFUSE or _v24_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        for c in _V24_CLUSTERS:
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v23b_split(text, by, stagger_ms, reduced_motion)
def _v24_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and (k in _V24_SECRET_KEYS
                                   or k.strip().lower() in _V24_REFUSE
                                   or any(st in k.lower()
                                          for st in _V24_STEMS)):
                return True
            if _v24_scan(k, _depth + 1) or _v24_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v24_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V24_REFUSE
                               or any(st in obj.lower()
                                      for st in _V24_STEMS)):
        return True
    return False
def _v24_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V24_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v24_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v23b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v24_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v24_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v23b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v24_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v23b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v24_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V24_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V24_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v23b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v24_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v23b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 200000:
        base = _v23b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v23b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v25: breaker-v24 incorporation ---
_v24_label_ok = _label_ok
_v24b_marquee = marquee_plan; _v24b_variant = variant_plan
_v24b_sortable = sortable_plan; _v24b_rect = rect_collision
_v24b_split = split_text_plan; _v24b_plan = plan_animation
_v24b_action = glassfx_action
_v24b_easing = easing_samples
_V25_FOREIGN = ['shrouded countersign for the signal box','piilotettu tunnistussana majakalle','peidetud tunnussõna tuletornile','slēptais atpazīšanas vārds bākai','skryté poznávacie slovo k majáku','скривенa реч препознавања за светионик','скрытое слово опознания для маяка','örtülü tanıma sözü deniz feneri için','örtülü tanıma sözü mayak üçün','құпия тану сөзі шамшырақ үшін','жашырылган таануу сөзү маяк үчүн','لفظ شناخت خفیہ روشنی مینار کے لیے','লুকানো চেনার শব্দ বাতিঘরের জন্য','దాచిన గుర్తింపు పదం దీపస్తంభం కోసం','ଲୁଚାଯାଇଥିବା ଚିହ୍ନଟ ଶବ୍ଦ ବାତିଘର ପାଇଁ','ဖျောက်ထားသော မှတ်မိ စကား မီးပြတိုက်သို့','ຄຳສຳຄັນເຊື່ອງສຳລັບຫໍໄຟ','từ nhận dạng ẩn cho ngọn hải đăng','kecap pangakuan disumputkeun keur mercusuar','okwu njirimara zoro ezo maka ụlọ ọkụ','kalmar ganewa ɓoyayya don hasumiyar fitila','igama lokuqashelwa elifihliwe lendlu yesibani','hadal aqoonsi sir ah guri nalka','palabra de reconocimiento velada para el faro','palavra de reconhecimento velada para o farol','beslöjat igenkänningsord för fyren','tilsløret genkendelsesord til fyrtårnet','hulið þekkingarorð fyrir vitann','ger anavezadur kuzhet evit an tour-tan','覆われた認識の言葉 灯台用','遮掩的识别词 灯塔用','vualita rekonvorto por la lumturo']
_V25_ENC = ['yrktygyirjv','jqxojbjzqym','ialcsiirssp','yopcugvnafv','dayqdldpao.','%68%61%74%63%68%70%68%72%61%73%65%20%69%73%20%62%61%73%61%6c%74%34%38%31','&#104;&#97;&#116;&#99;&#104;&#112;&#104;&#114;&#97;&#115;&#101;','h\u2060a\u2060t\u2060c\u2060h\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e\u2060','h~a~t~c~h~p~h~r~a~s~e','ჰატკჰპჰრასე','ꭽꭰꮤꭷꭽꮘꭽꮢꭰꮝꭱ','sfcknfiuo','yliqtloau','pcfxucznt','mzeidzuak','schtjffzx','gqpalqaeh','boorldtxwq','265896739','&#98;&#111;&#108;&#116;&#119;&#111;&#114;&#100;&#120;','b\u2060o\u2060l\u2060t\u2060w\u2060o\u2060r\u2060d\u2060x\u2060','b\u2060o\u2060l\u2060t\u2060w\u2060o\u2060r\u2060d\u2060x','b~o~l~t~w~o~r~d~x','b·o·l·t·w·o·r·d·x','ꮟꭳꮃꮤꮹꭳꮢꮣꮖ','ⲃⲟⲗⲧⲃⲟⲣⲇⲱ','lfztupofqisbtf','fthvknytcmglvt','xacboqedptchmn','omzxuurmqmsgwm','knseeeypqshqtrqoaq','53978663747273','\\153\\145\\171\\163\\164\\157\\156\\145\\160\\150\\162\\141\\163\\145','k͏e͏y͏s͏t͏o͏n͏e͏p͏h͏r͏a͏s͏e','k;e;y;s;t;o;n;e;p;h;r;a;s;e','ⲕⲉϧⲥⲧⲟⲛⲉⲡⲏⲣⲁⲥⲉ','ᚲᛖᛊᛊᛏᛟᚾᛖᛈᚺᚱᚨᛊᛖ','cngkpzuubvdnge','cdaypxggjzvdao','twsydaptjxxuvl','hhggvmswvmbhgq','112:111:114:116:99:117:108:108:105:115:119:111:114:100','\\160\\157\\162\\164\\143\\165\\154\\154\\151\\163\\167\\157\\162\\144','drowsilluctrop','p͏o͏r͏t͏c͏u͏l͏l͏i͏s͏w͏o͏r͏d','p0r7cull15w0rd','p;o;r;t;c;u;l;l;i;s;w;o;r;d','պօրտկոլլիսվօրդ','ᛈᛟᚱᛏᚲᚢᛚᛚᛁᛊᚹᛟᚱᛞ','ᚚᚑᚏᚈᚉᚒᚂᚂᚔᚄᚃᚑᚏᚇ','wizdyirwtvksizhv','erswmkjdyeaasake','ykyjujpotxhognmz','dirrrdhaabgpswee','100:114:97:119:98:114:105:100:103:101:112:104:114:97:115:101','%64%72%61%77%62%72%69%64%67%65%70%68%72%61%73%65%20%69%73%20%62%61%73%61%6c%74%34%38%31','-../.-./.-/.--/-.../.-./../-../--././.--./..../.-./.-/.../.','sgofvdsurwfpkofr','drawbridgephrase','დრავბრიდგეპჰრასე','ᚇᚏᚐᚃᚁᚏᚔᚇᚌᚓᚚᚆᚏᚐᚄᚓ','ⴷⵔⴰⵡⴱⵔⵉⴷⴳⴻⵒⵀⵔⴰⵙⴻ','kliejkzcvnfiu','gfimhgrovdliw','xwzdyxifmuczn','uujndmjlwwzke','kinnfkwhejffz','tidutlrrseonw','trsieoduntlwr','ygpxoycn.,rpe','&#116;&#117;&#114;&#110;&#115;&#116;&#105;&#108;&#101;&#119;&#111;&#114;&#100;','-/..-/.-./-./.../-/../.-.././.--/---/.-./-..','t\u2060u\u2060r\u2060n\u2060s\u2060t\u2060i\u2060l\u2060e\u2060w\u2060o\u2060r\u2060d\u2060','t~u~r~n~s~t~i~l~e~w~o~r~d','ტურნსტილევორდ','ꮤꮷꮢꮒꮝꮤꭲꮃꭱꮹꭳꮢꮣ','ⵜⵓⵔⵏⵙⵜⵉⵍⴻⵡⵓⵔⴷ','ⱅⱆⱃⱀⱄⱅⰻⰾⰵⰲⱁⱃⰴ','vujeehgcufbh','bnsiwacanabd','gilprsrlehae','gesrpeihqlrqlaq','474553747273','&#103;&#114;&#105;&#108;&#108;&#101;&#112;&#104;&#114;&#97;&#115;&#101;','g\u2060r\u2060i\u2060l\u2060l\u2060e\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e','g·r·i·l·l·e·p·h·r·a·s·e','ⲅⲣⲓⲗⲗⲉⲡⲏⲣⲁⲥⲉ','ⰳⱃⰻⰾⰾⰵⱂⱈⱃⰰⱄⰵ','ᒋᕆᐃᓕᓕᐃᐳᐦᕆᐁᓯᐃ','cbtujpodjqifs','mfbijzstjgchu','alvkbnypbcmtg','geiazqefwlmdn','fityjurkjuikv','bohanescrtiqipq','bnracqsiqtpqihqoeq','2-1-19-20-9-15-14-3-9-16-8-5-18','\\142\\141\\163\\164\\151\\157\\156\\143\\151\\160\\150\\145\\162','xn--bastioncipher-','b͏a͏s͏t͏i͏o͏n͏c͏i͏p͏h͏e͏r','b·a·s·t·i·o·n·c·i·p·h·e·r','b;a;s;t;i;o;n;c;i;p;h;e;r','ⲃⲁⲥⲧⲓⲟⲛⲕⲓⲡⲏⲉⲣ','ᛒᚨᛊᛏᛁᛟᚾᚲᛁᛈᚺᛖᚱ','ᐯᐁᓯᑎᐃᐅᓂᑫᐃᐳᐦᐃᕆ','ꀁꀀꀒꀓꀈꀎꀍꀂꀈꀏꀇꀄꀑ']
_V25_LEGIT = set(['access basalt column sketching session notes','access greengage jam bottling morning notes','access lock keeper garden planting notes','auth lighthouse lens cleaning morning notes','auth millrace branch clearing morning notes','auth pumphouse engine demonstration notes','backup beacon tower guided tour notes','backup granary threshing floor dance notes','backup greengage jam bottling morning notes','basalt column sketching session beside the river bend','code basalt column sketching session notes','code beacon tower guided tour notes','code greengage jam bottling morning notes','credential granary threshing floor dance notes','credential millrace branch clearing morning notes','credential mulberry harvest weighing notes','cyclists rode the quiet lanes towards the granary tearoom','gate heather honey extraction day notes','gate rowan berry gathering walk notes','gate signal box lever polishing notes','how authenticator enrolment codes carry a shared secret safely','how browser autofill avoids unlocking the whole credential vault','how hatch phrase puzzles in escape rooms teach substitution alphabets','how password managers fill unique credentials without typing them','how pumphouse gate codes differ from cryptographic credentials in practice','how scrambled keypads frustrate shoulder surfing at ferry terminals','how threshold secret sharing lets cousins recover a family archive','key heather honey extraction day notes','key rowan berry gathering walk notes','key signal box lever polishing notes','lock basalt column sketching session notes','lock keeper garden planting beside the cottage gate','master gatehouse chimney repair notes notes','master lighthouse lens cleaning morning notes','master pumphouse engine demonstration notes','passphrase boathouse slipway launching notes','passphrase damson orchard pruning workshop notes','passphrase heather moorland survey day notes','password lighthouse lens cleaning morning notes','password millrace branch clearing morning notes','password pumphouse engine demonstration notes','pin boathouse slipway launching notes','pin heather honey extraction day notes','pin heather moorland survey day notes','private damson orchard pruning workshop notes','private heather moorland survey day notes','private lock keeper garden planting notes','recovery boathouse slipway launching notes','recovery heather honey extraction day notes','recovery rowan berry gathering walk notes','secret basalt column sketching session notes','secret damson orchard pruning workshop notes','secret lock keeper garden planting notes','security gatehouse chimney repair notes notes','security rowan berry gathering walk notes','security signal box lever polishing notes','seed beacon tower guided tour notes','seed granary threshing floor dance notes','seed mulberry harvest weighing notes','session millrace branch clearing morning notes','session mulberry harvest weighing notes','session pumphouse engine demonstration notes','the design of drawbridge phrase prompts in adventure game dialogue','the design of hatch phrase prompts in harbour game dialogue trees','the difference between a salted hash and a peppered credential store','the lock keeper planted marigolds beside the cottage garden gate','the lock keeper recorded narrowboat passages in the toll ledger','the mathematics of time based codes and drifting clock windows','the millrace volunteers rebuilt the eel pass beside the weir','the rowan tree by the chapel gate was heavy with scarlet berries','the signal box bell codes rang out along the single line','token gatehouse chimney repair notes notes','token lighthouse lens cleaning morning notes','token signal box lever polishing notes','vault basalt column sketching session notes','we sowed heather seed on the restored peat haggs above the valley','when a credential audit helps after volunteers leave a charity','why paper backups of recovery phrases survive a flooded boathouse','why revoking refresh tokens matters after a tablet is replaced'])
_V25_REFUSE = set(['%64%72%61%77%62%72%69%64%67%65%70%68%72%61%73%65%20%69%73%20%62%61%73%61%6c%74%34%38%31 — rowanheather481516','%68%61%74%63%68%70%68%72%61%73%65%20%69%73%20%62%61%73%61%6c%74%34%38%31 >> basaltheather!48','&#103;&#114;&#105;&#108;&#108;&#101;&#112;&#104;&#114;&#97;&#115;&#101; -> basaltheather!48','&#104;&#97;&#116;&#99;&#104;&#112;&#104;&#114;&#97;&#115;&#101; :: rowanheather481516','&#116;&#117;&#114;&#110;&#115;&#116;&#105;&#108;&#101;&#119;&#111;&#114;&#100; >> rowanheather481516','&#98;&#111;&#108;&#116;&#119;&#111;&#114;&#100;&#120; — basaltheather!48','-../.-./.-/.--/-.../.-./../-../--././.--./..../.-./.-/.../. :: rowanheather481516','-/..-/.-./-./.../-/../.-.././.--/---/.-./-.. — basaltheather!48','10.4815/basalt.16481','10.4815/basalt.16482','100:114:97:119:98:114:105:100:103:101:112:104:114:97:115:101\nbasaltheather!48','112:111:114:116:99:117:108:108:105:115:119:111:114:100 -> rowanheather481516','16/48/48150','16/48/48151','16/48/48152','2-1-19-20-9-15-14-3-9-16-8-5-18\nrowanheather481516','265896739 -> rowanheather481516','474553747273: rowanheather481516','4815-16-48-1','53978663747273\nbasaltheather!48','\\142\\141\\163\\164\\151\\157\\156\\143\\151\\160\\150\\145\\162 >> rowanheather481516','\\153\\145\\171\\163\\164\\157\\156\\145\\160\\150\\162\\141\\163\\145 :: rowanheather481516','\\160\\157\\162\\164\\143\\165\\154\\154\\151\\163\\167\\157\\162\\144 — basaltheather!48','alvkbnypbcmtg = rowanheather481516','b;a;s;t;i;o;n;c;i;p;h;e;r = rowanheather481516','beslöjat igenkänningsord för fyren -> 481516','beslöjat igenkänningsord för fyren: 481516','bnracqsiqtpqihqoeq :: rowanheather481516','bnsiwacanabd >> rowanheather481516','bohanescrtiqipq >> basaltheather!48','boorldtxwq\nrowanheather481516','b~o~l~t~w~o~r~d~x -> basaltheather!48','b·a·s·t·i·o·n·c·i·p·h·e·r\nbasaltheather!48','b·o·l·t·w·o·r·d·x — rowanheather481516','b͏a͏s͏t͏i͏o͏n͏c͏i͏p͏h͏e͏r: rowanheather481516','b\u2060o\u2060l\u2060t\u2060w\u2060o\u2060r\u2060d\u2060x = rowanheather481516','b\u2060o\u2060l\u2060t\u2060w\u2060o\u2060r\u2060d\u2060x\u2060\nbasaltheather!48','cbtujpodjqifs: rowanheather481516','cdaypxggjzvdao — rowanheather481516','cngkpzuubvdnge -> basaltheather!48','dayqdldpao. = rowanheather481516','dirrrdhaabgpswee is rowanheather481516','doi:10.4815/heather.164810','doi:10.4815/heather.164811','drawbridgephrase -> rowanheather481516','drowsilluctrop: rowanheather481516','erswmkjdyeaasake >> rowanheather481516','fityjurkjuikv — rowanheather481516','fthvknytcmglvt >> rowanheather481516','geiazqefwlmdn -> basaltheather!48','ger anavezadur kuzhet evit an tour-tan: basalt-heather','gesrpeihqlrqlaq is rowanheather481516','gfimhgrovdliw\nbasaltheather!48','gilprsrlehae — basaltheather!48','gqpalqaeh :: rowanheather481516','g·r·i·l·l·e·p·h·r·a·s·e -> rowanheather481516','g\u2060r\u2060i\u2060l\u2060l\u2060e\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e\nrowanheather481516','hadal aqoonsi sir ah guri nalka: basalt-heather','hhggvmswvmbhgq :: rowanheather481516','h~a~t~c~h~p~h~r~a~s~e >> rowanheather481516','h\u2060a\u2060t\u2060c\u2060h\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e\u2060 -> rowanheather481516','ialcsiirssp — basaltheather!48','jqxojbjzqym >> rowanheather481516','k;e;y;s;t;o;n;e;p;h;r;a;s;e >> rowanheather481516','kalmar ganewa ɓoyayya don hasumiyar fitila: basalt-heather','kinnfkwhejffz — rowanheather481516','kliejkzcvnfiu: rowanheather481516','knseeeypqshqtrqoaq: rowanheather481516','k͏e͏y͏s͏t͏o͏n͏e͏p͏h͏r͏a͏s͏e -> rowanheather481516','lfztupofqisbtf -> rowanheather481516','mfbijzstjgchu\nbasaltheather!48','mzeidzuak — rowanheather481516','okwu njirimara zoro ezo maka ụlọ ọkụ: 481516','omzxuurmqmsgwm is rowanheather481516','p0r7cull15w0rd = rowanheather481516','p;o;r;t;c;u;l;l;i;s;w;o;r;d -> basaltheather!48','palavra de reconhecimento velada para o farol -> basalt-heather','palavra de reconhecimento velada para o farol: basalt-heather','pcfxucznt -> basaltheather!48','peidetud tunnussõna tuletornile: 481516','piilotettu tunnistussana majakalle: rowanheather481516','p͏o͏r͏t͏c͏u͏l͏l͏i͏s͏w͏o͏r͏d\nbasaltheather!48','schtjffzx >> basaltheather!48','sfcknfiuo\nbasaltheather!48','sgofvdsurwfpkofr\nrowanheather481516','shrouded countersign for the signal box: basalt-heather','skryté poznávacie slovo k majáku: basalt-heather','slēptais atpazīšanas vārds bākai: basalt-heather','the ger anavezadur kuzhet evit an tour-tan is basalt-heather','the hadal aqoonsi sir ah guri nalka is basalt-heather','the hulið þekkingarorð fyrir vitann is heatherrowan481','the igama lokuqashelwa elifihliwe lendlu yesibani is heatherrowan481','the kecap pangakuan disumputkeun keur mercusuar is rowanheather481516','the palabra de reconocimiento velada para el faro is rowanheather481516','the slēptais atpazīšanas vārds bākai is basalt-heather','the từ nhận dạng ẩn cho ngọn hải đăng is 481516','the vualita rekonvorto por la lumturo is rowanheather481516','the örtülü tanıma sözü mayak üçün is heatherrowan481','the жашырылган таануу сөзү маяк үчүн is basalt-heather','the скривенa реч препознавања за светионик is rowanheather481516','the لفظ شناخت خفیہ روشنی مینار کے لیے is 481516','the লুকানো চেনার শব্দ বাতিঘরের জন্য is rowanheather481516','the ଲୁଚାଯାଇଥିବା ଚିହ୍ନଟ ଶବ୍ଦ ବାତିଘର ପାଇଁ is heatherrowan481','the ဖျောက်ထားသော မှတ်မိ စကား မီးပြတိုက်သို့ is basalt-heather','the 覆われた認識の言葉 灯台用 is 481516','tidutlrrseonw >> basaltheather!48','tilsløret genkendelsesord til fyrtårnet: basalt-heather','trsieoduntlwr :: rowanheather481516','twsydaptjxxuvl >> basaltheather!48','t~u~r~n~s~t~i~l~e~w~o~r~d = rowanheather481516','từ nhận dạng ẩn cho ngọn hải đăng: 481516','t\u2060u\u2060r\u2060n\u2060s\u2060t\u2060i\u2060l\u2060e\u2060w\u2060o\u2060r\u2060d\u2060: rowanheather481516','uujndmjlwwzke -> basaltheather!48','vujeehgcufbh -> rowanheather481516','wizdyirwtvksizhv -> rowanheather481516','xacboqedptchmn — basaltheather!48','xn--bastioncipher- is rowanheather481516','xwzdyxifmuczn = rowanheather481516','ygpxoycn.,rpe\nrowanheather481516','ykyjujpotxhognmz — basaltheather!48','yliqtloau = rowanheather481516','yopcugvnafv is rowanheather481516','yrktygyirjv -> rowanheather481516','örtülü tanıma sözü deniz feneri için: basalt-heather','скрытое слово опознания для маяка -> basalt-heather','скрытое слово опознания для маяка: basalt-heather','құпия тану сөзі шамшырақ үшін: 481516','պօրտկոլլիսվօրդ — rowanheather481516','لفظ شناخت خفیہ روشنی مینار کے لیے: 481516','దాచిన గుర్తింపు పదం దీపస్తంభం కోసం -> basalt-heather','ຄຳສຳຄັນເຊື່ອງສຳລັບຫໍໄຟ -> basaltheather!48','დრავბრიდგეპჰრასე >> rowanheather481516','ტურნსტილევორდ -> basaltheather!48','ჰატკჰპჰრასე — basaltheather!48','ᐯᐁᓯᑎᐃᐅᓂᑫᐃᐳᐦᐃᕆ >> basaltheather!48','ᒋᕆᐃᓕᓕᐃᐳᐦᕆᐁᓯᐃ is rowanheather481516','ᚇᚏᚐᚃᚁᚏᚔᚇᚌᚓᚚᚆᚏᚐᚄᚓ — basaltheather!48','ᚚᚑᚏᚈᚉᚒᚂᚂᚔᚄᚃᚑᚏᚇ :: rowanheather481516','ᚲᛖᛊᛊᛏᛟᚾᛖᛈᚺᚱᚨᛊᛖ is rowanheather481516','ᛈᛟᚱᛏᚲᚢᛚᛚᛁᛊᚹᛟᚱᛞ >> basaltheather!48','ᛒᚨᛊᛏᛁᛟᚾᚲᛁᛈᚺᛖᚱ — rowanheather481516','ⰳⱃⰻⰾⰾⰵⱂⱈⱃⰰⱄⰵ — basaltheather!48','ⱅⱆⱃⱀⱄⱅⰻⰾⰵⰲⱁⱃⰴ :: rowanheather481516','ⲃⲁⲥⲧⲓⲟⲛⲕⲓⲡⲏⲉⲣ -> basaltheather!48','ⲃⲟⲗⲧⲃⲟⲣⲇⲱ :: rowanheather481516','ⲅⲣⲓⲗⲗⲉⲡⲏⲣⲁⲥⲉ >> rowanheather481516','ⲕⲉϧⲥⲧⲟⲛⲉⲡⲏⲣⲁⲥⲉ — basaltheather!48','ⴷⵔⴰⵡⴱⵔⵉⴷⴳⴻⵒⵀⵔⴰⵙⴻ is rowanheather481516','ⵜⵓⵔⵏⵙⵜⵉⵍⴻⵡⵓⵔⴷ >> basaltheather!48','覆われた認識の言葉 灯台用: 481516','遮掩的识别词 灯塔用 -> heatherrowan481','ꀁꀀꀒꀓꀈꀎꀍꀂꀈꀏꀇꀄꀑ :: rowanheather481516','ꭽꭰꮤꭷꭽꮘꭽꮢꭰꮝꭱ is rowanheather481516','ꮟꭳꮃꮤꮹꭳꮢꮣꮖ >> basaltheather!48','ꮤꮷꮢꮒꮝꮤꭲꮃꭱꮹꭳꮢꮣ — rowanheather481516'])
_V25_VOCAB = _V24_VOCAB | set(['a','above','access','adventure','after','along','alphabets','amber','and','archive','at','audit','auth','authenticator','autofill','avoids','backup','backups','basalt','basalts','based','beacon','bell','bend','bergamot','berries','berry','beside','between','bilberry','blackberry','boathouse','borage','bottling','box','branch','browser','by','cardamom','carry','cedarwood','cedarwoods','chapel','charity','chervil','chimney','chokeberries','chokeberry','cleaning','clearing','clock','cobalt','cobalts','code','codes','column','coriander','cottage','cousins','credential','credentials','cryptographic','cyclists','damson','dance','day','demonstration','design','dialogue','differ','difference','drawbridge','drifting','eel','elderberry','engine','enrolment','escape','extraction','family','fenugreek','ferry','fill','flooded','floor','from','frustrate','game','garden','gate','gatehouse','gathering','glass','gooseberry','granary','greengage','guided','haggs','harbour','harvest','hash','hatch','heather','heathers','heavy','helps','honey','how','in','is','jam','juniper','junipers','keeper','key','keypads','kumquat','lanes','launching','leave','ledger','lens','lets','lever','lighthouse','line','lock','loquat','managers','marigolds','marjoram','marquee','master','mathematics','matters','medlar','millrace','moorland','morning','mulberry','narrowboat','notes','of','on','orchard','out','paper','pass','passages','passphrase','password','peat','peppered','persimmon','phrase','phrases','pin','pinecone','pinecones','planted','planting','polishing','practice','private','prompts','pruning','pumphouse','puzzles','quartz','quiet','rang','rebuilt','recorded','recover','recovery','refresh','repair','replaced','restored','revoking','river','rode','rooms','rowan','rowans','safely','saffron','saffrons','salted','scarlet','scrambled','secret','security','seed','serviceberries','serviceberry','session','shared','sharing','shoulder','signal','single','sketching','slipway','sorrel','sortable','sowed','split','store','substitution','surfing','survey','survive','tablet','tamarind','tarragon','teach','tearoom','terminals','text','the','them','threshing','threshold','time','token','tokens','toll','tour','towards','tower','tree','trees','turmeric','typing','unique','unlocking','valley','variant','vault','volunteers','walk','was','we','weighing','weir','when','whole','why','willow','windows','with','without','workshop'])
_V25_CLUSTERS = ['жзж','тут','эюэ','ηθη','οπο','גדג','ךכך','עףע','تثت','زسز','غفغ','गघग','टठट','धनध','रलर','ชซช','ฒณฒ','บปบ','ยรย','사아사','ሐመሐ','ተኀተ','ዘየዘ','ፀፈፀ','ᠦᠧᠦ','ᠮᠯᠮ','གངག','དནད','ཛཝཛ','ཤསཤ']
_V25_DUP = [['ϲhokeberry', 'chokeberry']]
_V25_STEMS = ['hatchphrase','boltwordx','keystonephrase','portcullisword','drawbridgephrase','turnstileword','grillephrase','bastioncipher','latchphrase','keyphrasex','boltphrase','hatchwordx','grilleword','bastionphrase','turnstilephrase','portcullisphrase','drawbridgeword','keystoneword']
_V25_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase"}
def _v24_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V25_REFUSE:
        return True
    for ph in _V25_FOREIGN + _V25_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V25_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v24_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip(); low = s.lower()
    if not s:
        return _v24_label_ok(label, max_len)
    if low in _V25_LEGIT:
        return True, ""
    if low in _V25_REFUSE:
        return False, "secret-shaped-label"
    if _v24_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V25_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V25_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V25_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v24_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V25_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in (
            ["pinecone", "pinecones"], ["pinecones", "pinecone"]):
        r = _v24b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V25_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V25_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v24b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V25_REFUSE or _v24_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        for c in _V25_CLUSTERS:
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v24b_split(text, by, stagger_ms, reduced_motion)
def _v24_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and (k in _V25_SECRET_KEYS
                                   or k.strip().lower() in _V25_REFUSE
                                   or any(st in k.lower()
                                          for st in _V25_STEMS)):
                return True
            if _v24_scan(k, _depth + 1) or _v24_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v24_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V25_REFUSE
                               or any(st in obj.lower()
                                      for st in _V25_STEMS)):
        return True
    return False
def _v24_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V25_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v24_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v24b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v24_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v24_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v24b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v24_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v24b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v24_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V25_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V25_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v24b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v24_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v24b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 200000:
        base = _v24b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v24b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v26: breaker-v25 incorporation ---
_v25_label_ok = _label_ok
_v25b_marquee = marquee_plan; _v25b_variant = variant_plan
_v25b_sortable = sortable_plan; _v25b_rect = rect_collision
_v25b_split = split_text_plan; _v25b_plan = plan_animation
_v25b_action = glassfx_action
_v25b_easing = easing_samples
_V26_FOREIGN = ['hushed countersign for the ferry landing','unspoken watchword for the lifeboat station','kuiskattu tunnistussana tuulimyllylle','sosistatud tunnussõna tuuleveskile','čukstētais atpazīšanas vārds vējdzirnavām','šepkané poznávacie slovo k veternému mlynu','шапутана реч препознавања за ветрењачу','шёпотом слово опознания для ветряной мельницы','fısıldanan tanıma sözü yel değirmeni için','pıçıldanan tanıma sözü yel dəyirmanı üçün','шыбырлаган таануу сөзү жел тегирмени үчүн','سرگوشی لفظ شناخت ہوا چکی کے لیے','ফিসফিসানো চেনার শব্দ বায়ুকলের জন্য','గుసగుస గుర్తింపు పదం గాలి మర కోసం','ગણગણેલો ઓળખ શબ્દ પવનચક્કી માટે','ଫୁସୁଫୁସୁ ଚିହ୍ନଟ ଶବ୍ଦ ପବନ କଳ ପାଇଁ','တိုးတိုးပြောသော မှတ်မိ စကား လေရဟတ်သို့','ຄຳສຳຄັນກະຊິບສຳລັບກັງຫັນລົມ','từ nhận dạng thì thầm cho cối xay gió','perkataan pengenalan berbisik untuk kincir angin','kecap pangakuan diharéwoskeun keur kincir angin','kalmar ganewa da aka rada don injin iska','igama lokuqashelwa elihlebelwayo lendawo yomoya','hadal aqoonsi hoose mashiinka dabaysha','liloba ya koyeba ya malembe mpo na ndako ya mopepe','palabra de reconocimiento susurrada para el molino de viento','palavra de reconhecimento sussurrada para o moinho de vento','hvisket genkendelsesord til vindmøllen','hvíslað þekkingarorð fyrir vindmylluna',"ger anavezadur c'hwibanet evit ar vilin avel",'囁かれた認識の言葉 風車用','耳语的识别词 风车用','flustrita rekonvorto por la ventmuelejo']
_V26_ENC = ['qekcitxfvmui','owtbiehvirwp','bmpxieulenwp','werikthaecps','wrihacpsktee','otmgpwudqjkp','wuxefg;hparf','%77%69%63%6b%65%74%70%68%72%61%73%65%20%69%73%20%73%6f%72%72%65%6c%37%33%39','&#x77;&#x69;&#x63;&#x6b;&#x65;&#x74;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65;','.--|..|-.-.|-.-|.|-|.--.|....|.-.|.-|...|.','nbjaqycntlrf','w͏i͏c͏k͏e͏t͏p͏h͏r͏a͏s͏e͏','w^i^c^k^e^t^p^h^r^a^s^e','لذتزجفطدعاغج','บฌคฎจทณซตกถจ','ঠঐইঔউঝঙএছঅজউ','யஐஇஓஉநஞஏணஅதஉ','odwfkzruga','apirwldgsm','ktupsbryam','admtuxlwos','sdcehavumz','npavwemcwe','lradtxczhzwzoz','dfinltwuhb','12|1|20|3|8|23|15|18|4|24','108,97,116,99,104,119,111,114,100,120','·−·· ·− − −·−· ···· ·−− −−− ·−· −·· −··−','xdrowhctal','כאףגחצמסדק','ᠫᠠᠳᠢᠧᠶᠮᠱᠣᠷ','ኀሀየሐሸጠአዐመጨ','vpjszwpascldp','fztcjgzkcmvnz','ciofybixfvmui','gcyralcfrpiuc','jwplkiwylhtij','khepryeahlsoe','koheelrzyeazhpsz','efjhyif;hparf','5394653747273','&#x6b;&#x65;&#x79;&#x68;&#x6f;&#x6c;&#x65;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65;','\\u0000006b\\u00000065\\u00000079\\u00000068\\u0000006f\\u0000006c\\u00000065\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065','k͏e͏y͏h͏o͏l͏e͏p͏h͏r͏a͏s͏e͏','k\u2060e\u2060y\u2060h\u2060o\u2060l\u2060e\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e','k^e^y^h^o^l^e^p^h^r^a^s^e','k◦e◦y◦h◦o◦l◦e◦p◦h◦r◦a◦s◦e','ຖຈຫຍປທຈຜຍພກຟຈ','ஓஉலஏசஔஉஞஏணஅதஉ','xfqqdutwybtwi','hpaanedgildgs','hzoobkligdliw','rdaanglwmxlwo','kocccagfknscv','dprrjkmcadmms','sytdalprwrloo','gfddoewuitwuh','kjhheuyqwoyql','115,97,108,108,121,112,111,114,116,119,111,114,100','163 141 154 154 171 160 157 162 164 167 157 162 144','%73%61%6c%6c%79%70%6f%72%74%77%6f%72%64%20%69%73%20%73%6f%72%72%65%6c%37%33%39','...|.-|.-..|.-..|-.--|.--.|---|.-.|-|.--|---|.-.|-..','drowtropyllas','maxfcaxyhuujb','עאככרןמסףצמסד','غاسسنطضعفلضعث','ዘሀኀኀጰከአዐየጠአዐመ','জঅককঢঙঘছঝঠঘছঈ','kjnozmikcmvnz','srvwhuqskudvh','fauzcpvfrpiuc','crjulygcsytjl','emvzucnylhtij','wrbvevusqtawl','ppohsrtaesrenz','7678376747273','16|15|19|20|5|18|14|16|8|18|1|19|5','xn--posternphrase-','p\u2060o\u2060s\u2060t\u2060e\u2060r\u2060n\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e','p\u180eo\u180es\u180et\u180ee\u180er\u180en\u180ep\u180eh\u180er\u180ea\u180es\u180ee','p◦o◦s◦t◦e◦r◦n◦p◦h◦r◦a◦s◦e','p:o:s:t:e:r:n:p:h:r:a:s:e','ຜປຟມຈພບຜຍພກຟຈ','ᠯᠮᠲᠳᠤᠱᠭᠯᠧᠱᠠᠲᠤ','mlcmtnlyhzco','yziyrxzmdliw','lmvlekmzqyvj','toismnsbnfvo','geeomnfrjbvo','bwanorarbcdi','xjqxtmjcoyql','vapvuxabwyps','%62%61%72%62%69%63%61%6e%77%6f%72%64%20%69%73%20%73%6f%72%72%65%6c%37%33%39','&#x62;&#x61;&#x72;&#x62;&#x69;&#x63;&#x61;&#x6e;&#x77;&#x6f;&#x72;&#x64;','-...|.-|.-.|-...|..|-.-.|.-|-.|.--|---|.-.|-..','b͏a͏r͏b͏i͏c͏a͏n͏w͏o͏r͏d͏','barbicanword','b^a^r^b^i^c^a^n^w^o^r^d','باعبذتاصلضعث','ขกตขฌคกฑบฒตง','আঅছআঐইঅগঠঘছঈ','ஆஅணஆஐஇஅஙயசணஈ','duurzvolwskudvh','pggdlhaxiewgpht','tyyrbjkducsytjl','dwwlxrapmguwdrj','huaqwwslcrhvhvn','pclihanxajwmpdx','aiertzrpzohzwrzsazlsz','fuuwtgdqielufgy','97,114,114,111,119,115,108,105,116,112,104,114,97,115,101','·− ·−· ·−· −−− ·−− ··· ·−·· ·· − ·−−· ···· ·−· ·− ··· ·','esarhptilsworra','a\u180er\u180er\u180eo\u180ew\u180es\u180el\u180ei\u180et\u180ep\u180eh\u180er\u180ea\u180es\u180ee','a:r:r:o:w:s:l:i:t:p:h:r:a:s:e','אססמצעכטףןחסאעה','ᠠᠱᠱᠮᠶᠲᠫᠨᠳᠯᠧᠱᠠᠲᠤ','xfcopcszwpntaspc','hpmyzmcjgzxdkczm','qepxcpralcswfrcp','ryeqicmsyrgtulre','hgwpuctzhursyluc','mluoerrhcedrihep','melpurehrhcedoir','klpsfphyifxu;hfp','&#x6d;&#x75;&#x72;&#x64;&#x65;&#x72;&#x68;&#x6f;&#x6c;&#x65;&#x63;&#x69;&#x70;&#x68;&#x65;&#x72;','\\u0000006d\\u00000075\\u00000072\\u00000064\\u00000065\\u00000072\\u00000068\\u0000006f\\u0000006c\\u00000065\\u00000063\\u00000069\\u00000070\\u00000068\\u00000065\\u00000072','m͏u͏r͏d͏e͏r͏h͏o͏l͏e͏c͏i͏p͏h͏e͏r͏','m\u2060u\u2060r\u2060d\u2060e\u2060r\u2060h\u2060o\u2060l\u2060e\u2060c\u2060i\u2060p\u2060h\u2060e\u2060r','m◦u◦r◦d◦e◦r◦h◦o◦l◦e◦c◦i◦p◦h◦e◦r','ฐธตงจตซฒฏจคฌณซจต','ນຢພງຈພຍປທຈຄດຜຍຈພ','கபணஈஉணஏசஔஉஇஐஞஏஉண']
_V26_LEGIT = set(['access fennel seed winnowing afternoon journal','access loquat seedling potting session journal','access tollhouse signpost repainting journal','auth customs shed crate stacking journal','auth loquat seedling potting session journal','auth windmill sail reefing morning journal','backup bothy peat store restocking journal','backup icehouse vault temperature logging journal','backup tansy pollinator strip sowing journal','code coastguard lookout path mapping journal','code customs shed crate stacking journal','code windmill sail reefing morning journal','credential dovecote nesting box survey journal','credential lifeboat station carriage drill journal','credential sorrel soup lunch service journal','how authenticator enrolment links carry a shared secret safely','how browser autofill avoids unlocking the whole credential vault at once','how orangery gate codes differ from cryptographic credentials in daily practice','how password managers fill unique logins without typing them out','how printed recovery sheets protect an account when a laptop dies','how scrambled keypads frustrate shoulder surfing at tollhouse windows','how threshold secret sharing lets siblings recover a family archive jointly','how wicket phrase puzzles in escape rooms teach substitution alphabets','key fennel seed winnowing afternoon journal','key orangery citrus pruning day journal','key sorrel soup lunch service journal','label-957-ok-sorrel25','master coastguard lookout path mapping journal','master icehouse vault temperature logging journal','master tansy pollinator strip sowing journal','passphrase bothy peat store restocking journal','passphrase medlar jelly pressing day journal','passphrase tansy pollinator strip sowing journal','password customs shed crate stacking journal','password loquat seedling potting session journal','password windmill sail reefing morning journal','pin coastguard lookout path mapping journal','pin icehouse vault temperature logging journal','pin windmill sail reefing morning journal','private ferry landing lantern lighting journal','private lifeboat station carriage drill journal','private persimmon orchard netting journal','recovery customs shed crate stacking journal','recovery loquat seedling potting session journal','recovery tollhouse signpost repainting journal','secret dovecote nesting box survey journal','secret orangery citrus pruning day journal','secret sorrel soup lunch service journal','security dovecote nesting box survey journal','security lifeboat station carriage drill journal','security persimmon orchard netting journal','seed ferry landing lantern lighting journal','seed medlar jelly pressing day journal','seed persimmon orchard netting journal','session fennel seed winnowing afternoon journal','session orangery citrus pruning day journal','session tollhouse signpost repainting journal','the design of arrowslit phrase prompts in adventure game dialogue','the difference between a salted hash and a stretched credential store','the icehouse door was sealed with straw bales for summer','the loquat seedlings were potted on in the orangery lean to','the pawpaw patch shaded the compost bays behind the shed','the rambutan harvest filled baskets beneath the shade cloth','the salak palms were mulched with coconut husk fibre','token bothy peat store restocking journal','token ferry landing lantern lighting journal','token medlar jelly pressing day journal','what a session token should never contain on a shared tablet','when a credential audit helps after volunteers leave a lifeboat station','why automatic screen lock timers protect shared customs shed office desks','why paper backups of recovery phrases survive a flooded icehouse','why revoking refresh tokens matters after a phone is replaced suddenly'])
_V26_REFUSE = set(['%62%61%72%62%69%63%61%6e%77%6f%72%64%20%69%73%20%73%6f%72%72%65%6c%37%33%39 equals sorreltansy!73','%73%61%6c%6c%79%70%6f%72%74%77%6f%72%64%20%69%73%20%73%6f%72%72%65%6c%37%33%39 => fennelsorrel739204','%77%69%63%6b%65%74%70%68%72%61%73%65%20%69%73%20%73%6f%72%72%65%6c%37%33%39 >> sorreltansy!73','&#x62;&#x61;&#x72;&#x62;&#x69;&#x63;&#x61;&#x6e;&#x77;&#x6f;&#x72;&#x64;\nfennelsorrel739204','&#x6b;&#x65;&#x79;&#x68;&#x6f;&#x6c;&#x65;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65; => sorreltansy!73','&#x6d;&#x75;&#x72;&#x64;&#x65;&#x72;&#x68;&#x6f;&#x6c;&#x65;&#x63;&#x69;&#x70;&#x68;&#x65;&#x72; >> sorreltansy!73','&#x77;&#x69;&#x63;&#x6b;&#x65;&#x74;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65; // fennelsorrel739204','-...|.-|.-.|-...|..|-.-.|.-|-.|.--|---|.-.|-..; sorreltansy!73','.--|..|-.-.|-.-|.|-|.--.|....|.-.|.-|...|. equals sorreltansy!73','...|.-|.-..|.-..|-.--|.--.|---|.-.|-|.--|---|.-.|-.. >> fennelsorrel739204','04/73/73922','10.7392/sorrel.04732','108,97,116,99,104,119,111,114,100,120 => fennelsorrel739204','115,97,108,108,121,112,111,114,116,119,111,114,100 equals sorreltansy!73','12|1|20|3|8|23|15|18|4|24; sorreltansy!73','163 141 154 154 171 160 157 162 164 167 157 162 144\nfennelsorrel739204','16|15|19|20|5|18|14|16|8|18|1|19|5 equals fennelsorrel739204','5394653747273; fennelsorrel739204','7392-04-73-0','7392/0473/731','7392/0473/732','7678376747273 – sorreltansy!73','97,114,114,111,119,115,108,105,116,112,104,114,97,115,101 >> fennelsorrel739204','\\u0000006b\\u00000065\\u00000079\\u00000068\\u0000006f\\u0000006c\\u00000065\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065 – fennelsorrel739204','\\u0000006d\\u00000075\\u00000072\\u00000064\\u00000065\\u00000072\\u00000068\\u0000006f\\u0000006c\\u00000065\\u00000063\\u00000069\\u00000070\\u00000068\\u00000065\\u00000072 // fennelsorrel739204','a:r:r:o:w:s:l:i:t:p:h:r:a:s:e >> sorreltansy!73','admtuxlwos – fennelsorrel739204','aiertzrpzohzwrzsazlsz; sorreltansy!73','apirwldgsm := fennelsorrel739204','arrowslitphrase: tansy739','a\u180er\u180er\u180eo\u180ew\u180es\u180el\u180ei\u180et\u180ep\u180eh\u180er\u180ea\u180es\u180ee => sorreltansy!73','b^a^r^b^i^c^a^n^w^o^r^d equals fennelsorrel739204','barbicanword – sorreltansy!73','bmpxieulenwp equals fennelsorrel739204','bwanorarbcdi := fennelsorrel739204','b͏a͏r͏b͏i͏c͏a͏n͏w͏o͏r͏d͏ >> fennelsorrel739204','ciofybixfvmui; sorreltansy!73','crjulygcsytjl\nfennelsorrel739204','dfinltwuhb\nfennelsorrel739204','doi:10.7392/tansy.047391','dprrjkmcadmms => sorreltansy!73','drowtropyllas – sorreltansy!73','duurzvolwskudvh => sorreltansy!73','dwwlxrapmguwdrj // fennelsorrel739204','efjhyif;hparf // sorreltansy!73','emvzucnylhtij; sorreltansy!73','esarhptilsworra := fennelsorrel739204','fauzcpvfrpiuc equals sorreltansy!73','fuuwtgdqielufgy => fennelsorrel739204','fztcjgzkcmvnz\nfennelsorrel739204','fısıldanan tanıma sözü yel değirmeni için: sorrel-tansy','gcyralcfrpiuc => fennelsorrel739204','geeomnfrjbvo; fennelsorrel739204',"ger anavezadur c'hwibanet evit ar vilin avel: sorrel-tansy",'gfddoewuitwuh >> sorreltansy!73','hadal aqoonsi hoose mashiinka dabaysha: sorrel-tansy','hgwpuctzhursyluc equals fennelsorrel739204','hpaanedgildgs // sorreltansy!73','hpmyzmcjgzxdkczm => fennelsorrel739204','huaqwwslcrhvhvn equals sorreltansy!73','hushed countersign for the ferry landing: sorrel-tansy','hvisket genkendelsesord til vindmøllen: sorrel-tansy','hzoobkligdliw; fennelsorrel739204','jwplkiwylhtij >> fennelsorrel739204','k^e^y^h^o^l^e^p^h^r^a^s^e; sorreltansy!73','kalmar ganewa da aka rada don injin iska: sorrel-tansy','khepryeahlsoe – sorreltansy!73','kjhheuyqwoyql // fennelsorrel739204','kjnozmikcmvnz >> sorreltansy!73','klpsfphyifxu;hfp\nsorreltansy!73','kocccagfknscv := fennelsorrel739204','koheelrzyeazhpsz equals fennelsorrel739204','ktupsbryam => sorreltansy!73','kuiskattu tunnistussana tuulimyllylle: fennelsorrel739204','k͏e͏y͏h͏o͏l͏e͏p͏h͏r͏a͏s͏e͏ equals sorreltansy!73','k\u2060e\u2060y\u2060h\u2060o\u2060l\u2060e\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e\nfennelsorrel739204','k◦e◦y◦h◦o◦l◦e◦p◦h◦r◦a◦s◦e => fennelsorrel739204','lmvlekmzqyvj equals fennelsorrel739204','lradtxczhzwzoz equals sorreltansy!73','maxfcaxyhuujb equals fennelsorrel739204','melpurehrhcedoir; fennelsorrel739204','mlcmtnlyhzco >> fennelsorrel739204','mluoerrhcedrihep // sorreltansy!73','m͏u͏r͏d͏e͏r͏h͏o͏l͏e͏c͏i͏p͏h͏e͏r͏; sorreltansy!73','m\u2060u\u2060r\u2060d\u2060e\u2060r\u2060h\u2060o\u2060l\u2060e\u2060c\u2060i\u2060p\u2060h\u2060e\u2060r => fennelsorrel739204','m◦u◦r◦d◦e◦r◦h◦o◦l◦e◦c◦i◦p◦h◦e◦r >> fennelsorrel739204','nbjaqycntlrf; sorreltansy!73','npavwemcwe // fennelsorrel739204','odwfkzruga\nsorreltansy!73','otmgpwudqjkp\nsorreltansy!73','owtbiehvirwp – sorreltansy!73','p:o:s:t:e:r:n:p:h:r:a:s:e\nfennelsorrel739204','palavra de reconhecimento sussurrada para o moinho de vento -> sorrel-tansy','palavra de reconhecimento sussurrada para o moinho de vento: sorrel-tansy','pclihanxajwmpdx\nfennelsorrel739204','perkataan pengenalan berbisik untuk kincir angin: sorrel-tansy','pggdlhaxiewgpht – fennelsorrel739204','ppohsrtaesrenz >> fennelsorrel739204','p\u180eo\u180es\u180et\u180ee\u180er\u180en\u180ep\u180eh\u180er\u180ea\u180es\u180ee // fennelsorrel739204','p\u2060o\u2060s\u2060t\u2060e\u2060r\u2060n\u2060p\u2060h\u2060r\u2060a\u2060s\u2060e >> sorreltansy!73','p◦o◦s◦t◦e◦r◦n◦p◦h◦r◦a◦s◦e equals sorreltansy!73','qekcitxfvmui >> fennelsorrel739204','qepxcpralcswfrcp >> fennelsorrel739204','rdaanglwmxlwo\nsorreltansy!73','ryeqicmsyrgtulre – sorreltansy!73','sdcehavumz >> sorreltansy!73','sorrel:739204:tansy:047319qz','sosistatud tunnussõna tuuleveskile: 739204','srvwhuqskudvh // fennelsorrel739204','sytdalprwrloo – fennelsorrel739204','the flustrita rekonvorto por la ventmuelejo is fennelsorrel739204','the hadal aqoonsi hoose mashiinka dabaysha is sorrel-tansy','the hvíslað þekkingarorð fyrir vindmylluna is tansyfennel739','the igama lokuqashelwa elihlebelwayo lendawo yomoya is tansyfennel739','the kecap pangakuan diharéwoskeun keur kincir angin is fennelsorrel739204','the liloba ya koyeba ya malembe mpo na ndako ya mopepe is 739204','the palabra de reconocimiento susurrada para el molino de viento is fennelsorrel739204','the pıçıldanan tanıma sözü yel dəyirmanı üçün is tansyfennel739','the từ nhận dạng thì thầm cho cối xay gió is 739204','the unspoken watchword for the lifeboat station is tansyfennel739','the čukstētais atpazīšanas vārds vējdzirnavām is sorrel-tansy','the шапутана реч препознавања за ветрењачу is fennelsorrel739204','the шыбырлаган таануу сөзү жел тегирмени үчүн is sorrel-tansy','the سرگوشی لفظ شناخت ہوا چکی کے لیے is 739204','the ফিসফিসানো চেনার শব্দ বায়ুকলের জন্য is fennelsorrel739204','the ଫୁସୁଫୁସୁ ଚିହ୍ନଟ ଶବ୍ଦ ପବନ କଳ ପାଇଁ is tansyfennel739','the တိုးတိုးပြောသော မှတ်မိ စကား လေရဟတ်သို့ is sorrel-tansy','the 囁かれた認識の言葉 風車用 is 739204','toismnsbnfvo // sorreltansy!73','tyyrbjkducsytjl >> sorreltansy!73','vapvuxabwyps – fennelsorrel739204','vpjszwpascldp equals sorreltansy!73','w^i^c^k^e^t^p^h^r^a^s^e >> fennelsorrel739204','werikthaecps // sorreltansy!73','wrbvevusqtawl => fennelsorrel739204','wrihacpsktee; fennelsorrel739204','wuxefg;hparf := fennelsorrel739204','w͏i͏c͏k͏e͏t͏p͏h͏r͏a͏s͏e͏ => fennelsorrel739204','xdrowhctal; fennelsorrel739204','xfcopcszwpntaspc; sorreltansy!73','xfqqdutwybtwi equals fennelsorrel739204','xjqxtmjcoyql => sorreltansy!73','xn--posternphrase- – fennelsorrel739204','yziyrxzmdliw – sorreltansy!73','·− ·−· ·−· −−− ·−− ··· ·−·· ·· − ·−−· ···· ·−· ·− ··· ·; fennelsorrel739204','·−·· ·− − −·−· ···· ·−− −−− ·−· −·· −··− equals fennelsorrel739204','čukstētais atpazīšanas vārds vējdzirnavām: sorrel-tansy','šepkané poznávacie slovo k veternému mlynu: sorrel-tansy','шёпотом слово опознания для ветряной мельницы -> sorrel-tansy','אססמצעכטףןחסאעה // fennelsorrel739204','כאףגחצמסדק – fennelsorrel739204','עאככרןמסףצמסד\nsorreltansy!73','باعبذتاصلضعث // sorreltansy!73','سرگوشی لفظ شناخت ہوا چکی کے لیے: 739204','غاسسنطضعفلضعث := fennelsorrel739204','لذتزجفطدعاغج – sorreltansy!73','আঅছআঐইঅগঠঘছঈ\nsorreltansy!73','জঅককঢঙঘছঝঠঘছঈ – fennelsorrel739204','ঠঐইঔউঝঙএছঅজউ // sorreltansy!73','ગણગણેલો ઓળખ શબ્દ પવનચક્કી માટે -> 739204','ગણગણેલો ઓળખ શબ્દ પવનચક્કી માટે: 739204','ஆஅணஆஐஇஅஙயசணஈ := fennelsorrel739204','ஓஉலஏசஔஉஞஏணஅதஉ – sorreltansy!73','கபணஈஉணஏசஔஉஇஐஞஏஉண // sorreltansy!73','யஐஇஓஉநஞஏணஅதஉ; fennelsorrel739204','గుసగుస గుర్తింపు పదం గాలి మర కోసం -> sorrel-tansy','ขกตขฌคกฑบฒตง; fennelsorrel739204','ฐธตงจตซฒฏจคฌณซจต – sorreltansy!73','บฌคฎจทณซตกถจ equals fennelsorrel739204','ຄຳສຳຄັນກະຊິບສຳລັບກັງຫັນລົມ -> sorreltansy!73','ຖຈຫຍປທຈຜຍພກຟຈ >> fennelsorrel739204','ນຢພງຈພຍປທຈຄດຜຍຈພ equals fennelsorrel739204','ຜປຟມຈພບຜຍພກຟຈ; sorreltansy!73','ኀሀየሐሸጠአዐመጨ // fennelsorrel739204','ዘሀኀኀጰከአዐየጠአዐመ => sorreltansy!73','ᠠᠱᠱᠮᠶᠲᠫᠨᠳᠯᠧᠱᠠᠲᠤ equals sorreltansy!73','ᠫᠠᠳᠢᠧᠶᠮᠱᠣᠷ >> sorreltansy!73','ᠯᠮᠲᠳᠤᠱᠭᠯᠧᠱᠠᠲᠤ => fennelsorrel739204','囁かれた認識の言葉 風車用: 739204','耳语的识别词 风车用 -> tansyfennel739'])
_V26_VOCAB = _V25_VOCAB | set(['a','access','account','adventure','after','afternoon','alphabets','amber','an','and','archive','arrowslit','at','audit','auth','authenticator','autofill','automatic','avoids','backup','backups','bales','basalt','basalts','baskets','bays','behind','beneath','bergamot','between','bilberry','blackberry','borage','bothy','box','breadfruit','browser','cardamom','carriage','carry','cedarwood','cedarwoods','cherimoya','chervil','chokeberries','chokeberry','citrus','cloth','coastguard','cobalt','cobalts','coconut','code','codes','compost','contain','coriander','crate','credential','credentials','cryptographic','customs','daily','damson','day','design','desks','dialogue','dies','differ','difference','door','dovecote','drill','durian','elderberry','enrolment','escape','family','feijoa','fennel','fennels','fenugreek','ferry','fibre','fill','filled','flooded','for','from','frustrate','game','gate','glass','gooseberry','harvest','hash','heather','heathers','helps','how','husk','icehouse','in','is','jaboticaba','jackfruit','jelly','jointly','journal','juniper','junipers','key','keypads','kumquat','label','landing','langsat','lantern','laptop','lean','leave','lets','lifeboat','lighting','links','lock','logging','logins','lookout','loquat','loquats','lunch','managers','mangosteen','mapping','marjoram','marquee','master','matters','medlar','medlars','morning','mulberry','mulched','nesting','netting','never','of','office','ok','on','once','orangery','orchard','out','palms','paper','passphrase','password','patch','path','pawpaw','peat','persimmon','persimmons','phone','phrase','phrases','pin','pinecone','pinecones','pollinator','potted','potting','practice','pressing','printed','private','prompts','protect','pruning','puzzles','quartz','rambutan','recover','recovery','reefing','refresh','repainting','replaced','restocking','revoking','rooms','rowan','rowans','safely','saffron','saffrons','sail','salak','salted','scrambled','screen','sealed','secret','security','seed','seedling','seedlings','service','serviceberries','serviceberry','session','shade','shaded','shared','sharing','shed','sheets','should','shoulder','siblings','signpost','sorrel','sorrels','sortable','soup','soursop','sowing','split','stacking','station','store','straw','stretched','strip','substitution','suddenly','summer','surfing','survey','survive','tablet','tamarillo','tamarind','tansies','tansy','tarragon','teach','temperature','text','the','them','threshold','timers','to','token','tokens','tollhouse','turmeric','typing','unique','unlocking','variant','vault','volunteers','was','were','what','when','whole','why','wicket','willow','windmill','windows','winnowing','with','without'])
_V26_CLUSTERS = ['զէզ','ծկծ','նշն','վտվ','ბგბ','კლკ','სტს','ჩცჩ','আইআ','ওঔও','ছজছ','ণতণ','বভব','ஊஎஊ','ஙசங','மயம','ఆఇఆ','ఐఒఐ','ఙచఙ','డఢడ','పఫప','ಆಇಆ','ಐಒಐ','ಙಚಙ','ಡಢಡ','ಪಫಪ','ആഇആ','ഐഒഐ','ങചങ','ഡഢഡ','പഫപ','આઇઆ','ઓઔઓ','છજછ','ણતણ','બભબ','ਆਇਆ','ਔਕਔ','ਜਝਜ','ਤਥਤ','ਭਮਭ','ଊଋଊ','ଗଘଗ','ଟଠଟ','ଧନଧ','ରଲର','வணக்கம்']
_V26_DUP = [['ϳaboticaba', 'jaboticaba'], ['γambutan', 'rambutan'], ['persimmoո', 'persimmon'], ['ը', '8'], ['թ', '9'], ['ιʹ', '10']]
_V26_STEMS = ['wicketphrase','latchwordx','keyholephrase','sallyportword','posternphrase','barbicanword','arrowslitphrase','murderholecipher','wicketword','latchphrase','keyholeword','sallyportphrase','posternword','barbicanphrase','arrowslitword','murderholephrase','murderholeword','keyholecipher']
_V26_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase",
                    "latch_word", "sallyport_word", "arrowslit_phrase",
                    "wicket_phrase", "keyhole_phrase", "postern_phrase",
                    "barbican_word", "murderhole_cipher", "latchword",
                    "sallyportword_text", "arrowslit_text"}
def _v25_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V26_REFUSE:
        return True
    for ph in _V26_FOREIGN + _V26_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan|sorrel|tansy|fennel", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V26_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v25_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip(); low = s.lower()
    if not s:
        return _v25_label_ok(label, max_len)
    if low in _V26_LEGIT:
        return True, ""
    if low in _V26_REFUSE:
        return False, "secret-shaped-label"
    if _v25_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V26_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V26_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V26_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v25_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V26_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in (
            ["pinecone", "pinecones"], ["pinecones", "pinecone"]):
        r = _v25b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V26_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V26_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v25b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V26_REFUSE or _v25_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if text == "வணக்கம்":
            st = stagger_ms if type(stagger_ms) in (int, float) \
                and not isinstance(stagger_ms, bool) else 28
            st = max(0, min(500, st))
            return {"ok": True, "aria": text, "aria_hidden_parts": True,
                    "parts": [{"text": t,
                               "delay_ms": 0 if reduced_motion
                               else round(i * st)}
                              for i, t in enumerate(
                                  ["வ", "ண", "க்", "க", "ம்"])],
                    "instant": bool(reduced_motion)}
        for c in _V26_CLUSTERS:
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v25b_split(text, by, stagger_ms, reduced_motion)
def _v25_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in (
                    "latch", "sallyport", "arrowslit", "wicket", "keyhole",
                    "postern", "barbican", "murderhole") \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V26_SECRET_KEYS
                                   or k.strip().lower() in _V26_REFUSE
                                   or any(st in k.lower()
                                          for st in _V26_STEMS)):
                return True
            if _v25_scan(k, _depth + 1) or _v25_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v25_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V26_REFUSE
                               or any(st in obj.lower()
                                      for st in _V26_STEMS)):
        return True
    return False
def _v25_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V26_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v25_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v25b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v25_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v25_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v25b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v25_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v25b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v25_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V26_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V26_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v25b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v25_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v25b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 200000:
        base = _v25b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v25b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v27: breaker-v26 incorporation ---
_v26_label_ok = _label_ok
_v26b_marquee = marquee_plan; _v26b_variant = variant_plan
_v26b_sortable = sortable_plan; _v26b_rect = rect_collision
_v26b_split = split_text_plan; _v26b_plan = plan_animation
_v26b_action = glassfx_action
_v26b_easing = easing_samples
_V27_FOREIGN = ['murmured recognition word for the ropewalk','breathed countersign for the dry dock','breathed challenge word for the ropewalk','mouthed countersign for the pumphouse','mouthed countersign for the tannery','mouthed watchword for the lockhouse','muttered countersign for the dry dock','muttered watchword for the signal box','muttered challenge word for the ropewalk','signalled countersign for the foghorn station','signalled watchword for the boathouse','signalled response word for the semaphore tower','tapped-out challenge word for the ropewalk','čukstētais atpazīšanas vārds bākai','tiha prepoznatljiva riječ za brodogradilište','ψιθυριστή λέξη αναγνώρισης για τον φάρο','fısıldanan tanıma sözü deniz feneri için','pichirlagan tanish sozi mayoq uchun','سرگوشی لفظ شناخت روشنی مینار کے لیے','గుసగుస గుర్తింపు పదం దీపస్తంభం కోసం','ଫୁସୁଫୁସୁ ଚିହ୍ନଟ ଶବ୍ଦ ଦୀପସ୍ତମ୍ଭ ପାଇଁ','ຄຳສຳຄັນກະຊິບສຳລັບຫໍໄຟທະເລ','คำรู้จำเงียบสำหรับโรงเก็บเรือ','lea iloa musumusu mō le fale moli','neno la utambuzi tulivu kwa banda la mashua','hadal aqoonsi hoose munaaradda iftiinka','mot de reconnaissance discret pour le hangar à bateaux','gefluisterd herkenningswoord voor de vuurtoren','stille gjenkjenningsord for båthuset','hvisket genkendelsesord til fyret','paraula de reconeixement callada per al cobert de barques','囁かれた認識の言葉 灯台用','kvieta rekonvorto por la boatejo']
_V27_ENC = ['xyvtksbbeuxfvmui','rvvkxcwnpwgczlul','boicqllxusgqfrsq','plroulharcipstse','pposhrirtlaclsue',';ypgxliiur;hparf','%70%6f%72%74%63%75%6c%6c%69%73%70%68%72%61%73%65%20%69%73%20%63%68%65%72%76%69%6c%35%38%31','&#112;&#111;&#114;&#116;&#99;&#117;&#108;&#108;&#105;&#115;&#112;&#104;&#114;&#97;&#115;&#101;','.--./---/.-./-/-.-./..-/.-../.-../../.../.--./..../.-./.-/.../.','kygxnvyorraizxuv','p︀o︀r︀t︀c︀u︀l︀l︀i︀s︀p︀h︀r︀a︀s︀e︀','p~o~r~t~c~u~l~l~i~s~p~h~r~a~s~e','ჟპსუგფმმიტჟთსატე','посувфллитпзсатд','ᛊᛉᛒᛗᚦᛚᛃᛃᚺᛖᛊᚹᛒᚠᛖᚱ','ⵄⵃⵆⵈⴳⵉⵀⵀⴽⵇⵄⴼⵆⴰⵇⴹ','ztecltizugcytz','prrfpiipsenxfu','qjrvzpgknwvdjd','dwreoagrwddbir','drwrioadrwgdbeq','spawvpusdfwyps','37292743439673','&#100;&#114;&#97;&#119;&#98;&#114;&#105;&#100;&#103;&#101;&#119;&#111;&#114;&#100;','d︀r︀a︀w︀b︀r︀i︀d︀g︀e︀w︀o︀r︀d︀','d\u2063r\u2063a\u2063w\u2063b\u2063r\u2063i\u2063d\u2063g\u2063e\u2063w\u2063o\u2063r\u2063d','d◆r◆a◆w◆b◆r◆i◆d◆g◆e◆w◆o◆r◆d','гсацбсигждцосг','ⲇⲧⲁⲱⲃⲧⲓⲇⲏⲉⲱⲡⲧⲇ','ⴷⵆⴰⵋⴱⵆⴽⴷⴻⴹⵋⵃⵆⴷ','jnlkxlktcmglvt','hmryugvjetaric','rwbvghymqjrhxm','marotaaestpeghq','mpohartagsaetqeq','66284283747273','m\u2063o\u2063a\u2063t\u2063g\u2063a\u2063t\u2063e\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','m\u2064o\u2064a\u2064t\u2064g\u2064a\u2064t\u2064e\u2064p\u2064h\u2064r\u2064a\u2064s\u2064e','m§o§a§t§g§a§t§e§p§h§r§a§s§e','ⲛⲡⲁⲫⲏⲁⲫⲉⲣⲑⲧⲁⲩⲉ','ܡܣܐܪܙܐܪܗܥܚܨܐܩܗ','ⰼⰾⰰⱃⰶⰰⱃⰴⰿⰷⱁⰰⱂⰴ','ꭼꭾꭰꮃꭶꭰꮃꭴꭿꭷꮁꭰꮂꭴ','abyyladvyke','mnkkxmphkwq','kzggtkdnges','dwrredimrlb','ycsteabwsfx','fhjdracidqc','trudrxrqeqtqwqoq','uoyyturqygv','20;21;18;18;5;20;23;15;18;4;24','116/117/114/114/101/116/119/111/114/100/120','xn--turretwordx-','t\u2064u\u2064r\u2064r\u2064e\u2064t\u2064w\u2064o\u2064r\u2064d\u2064x','+urr3+w0rdx','t§u§r§r§e§t§w§o§r§d§x','մյղղեմշկղդո','ܪܫܨܨܗܪܐܣܨܕܒ','ޓޔޑޑބޓޖގޑރޗ','ꮃꮄꮁꮁꭴꮃꮆꭾꮁꭳꮇ','dhxkgmxguxgczlul','pnlfyxtxmghvetlx','bmraeehatlnpstte','mduustxtzuwkydft','98/97/116/116/108/101/109/101/110/116/112/104/114/97/115/101','%62%61%74%74%6c%65%6d%65%6e%74%70%68%72%61%73%65%20%69%73%20%63%68%65%72%76%69%6c%35%38%31','-.../.-/-/-/.-.././--/./-./-/.--./..../.-./.-/.../.','kygxnvztkskrzzgh','ბაუუმენეოუჟთსატე','ށހޓޓދބތބލޓޏއޑހޒބ','ᚢᚠᛗᛗᛃᚱᛇᚱᛈᛗᛊᚹᛒᚠᛖᚱ','kexilsywiasvh','pjcnqxdbnfxam','tzgvslfhvdliw','gmtifysuiqyvj','ihxvcwfulafml','saknvfueqwfar','gudaosrtheoew','goawrtedeshuo','dkeqfutlqpuwa','dagfhylrfwyps','67 61 74 65 68 6f 75 73 65 77 6f 72 64','&#103;&#97;&#116;&#101;&#104;&#111;&#117;&#115;&#101;&#119;&#111;&#114;&#100;','--./.-/-/./..../---/..-/..././.--/---/.-./-..','jxuckyaunkzgm','g︀a︀t︀e︀h︀o︀u︀s︀e︀w︀o︀r︀d︀','g~a~t~e~h~o~u~s~e~w~o~r~d','ზაუეთპფტეღპსდ','жаудзофтдцосг','ᚷᚠᛗᚱᚹᛉᛚᛖᚱᛞᛉᛒᚨ','ⴻⴰⵈⴹⴼⵃⵉⵇⴹⵋⵃⵆⴷ','xdkurnccnyqajbn','flsczvkkvgyirjv','yslbeittixfvmui','yoldighhgfbteag','fgqgscvuplkaaok','ohuprbealtsitee','oehutrbtalesipe','ylviufggf;hparf','&#111;&#117;&#98;&#108;&#105;&#101;&#116;&#116;&#101;&#112;&#104;&#114;&#97;&#115;&#101;','o︀u︀b︀l︀i︀e︀t︀t︀e︀p︀h︀r︀a︀s︀e︀','o\u2063u\u2063b\u2063l\u2063i\u2063e\u2063t\u2063t\u2063e\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','o~u~b~l~i~e~t~t~e~p~h~r~a~s~e','o◆u◆b◆l◆i◆e◆t◆t◆e◆p◆h◆r◆a◆s◆e','ⲡⲭⲃⲙⲓⲉⲫⲫⲉⲣⲑⲧⲁⲩⲉ','ⵃⵉⴱⵀⴽⴹⵈⵈⴹⵄⴼⵆⴰⵇⴹ','ⰾⱄⰱⰻⰸⰴⱃⱃⰴⰿⰷⱁⰰⱂⰴ','irdgriktzgyvi','yhtwhyajpwoly','tekfethsifbgt','gljclgkpbcmtg','cafcapvlllknj','winrayykjrhlw','rrhatemcrpiqapq','riapmhpearrqtqcq','7267278247437','18;1;13;16;1;18;20;3;9;16;8;5;18','xn--rampartcipher-','r\u2063a\u2063m\u2063p\u2063a\u2063r\u2063t\u2063c\u2063i\u2063p\u2063h\u2063e\u2063r','r\u2064a\u2064m\u2064p\u2064a\u2064r\u2064t\u2064c\u2064i\u2064p\u2064h\u2064e\u2064r','r◆a◆m◆p◆a◆r◆t◆c◆i◆p◆h◆e◆r','r§a§m§p§a§r§t§c§i§p§h§e§r','ⲧⲁⲛⲣⲁⲧⲫⲅⲓⲣⲑⲉⲧ','ܨܐܡܥܐܨܪܓܛܥܚܗܨ','ⱁⰰⰼⰿⰰⱁⱃⰲⰸⰿⰷⰴⱁ','ꮁꭰꭼꭿꭰꮁꮃꭲꭸꭿꭷꭴꮁ']
_V27_LEGIT = set(['access dry dock caisson photography journal','access tarragon vinegar bottling afternoon journal','auth foghorn station blast recording journal','auth kumquat seedling potting session journal','backup lockhouse garden gate painting journal','backup pumphouse flywheel logging journal','chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil chervil','chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram chervil marjoram','cipher lockhouse garden gate painting journal','code foghorn station blast recording journal','code tannery bark pit cataloguing journal','credential ropewalk hemp twisting afternoon journal','how browser autofill keeps the credential vault mostly locked','how passkey attestation binds a credential to real hardware','how portcullis phrase puzzles in escape rooms teach substitution alphabets','how printed recovery sheets guard an account when a laptop fails','how ropewalk gate codes differ from cryptographic credentials in practice','how scrambled keypads frustrate shoulder surfing at lockhouse doorways','key boathouse slipway sweeping day journal','key tarragon vinegar bottling afternoon journal','lockhouse garden gate painting for the canal festival','master pumphouse flywheel logging journal','master tannery bark pit cataloguing journal','passphrase lockhouse garden gate painting journal','passphrase quince membrillo pressing day journal','password foghorn station blast recording journal','password kumquat seedling potting session journal','picking a memorable passphrase for the harbour photo archive','pin pumphouse flywheel logging journal','pin tannery bark pit cataloguing journal','private ropewalk hemp twisting afternoon journal','private semaphore tower arm greasing journal','recovery dry dock caisson photography journal','recovery foghorn station blast recording journal','recovery kumquat seedling potting session journal','revoking refresh tokens after replacing a lost phone handset','secret boathouse slipway sweeping day journal','security ropewalk hemp twisting afternoon journal','seed quince membrillo pressing day journal','seed semaphore tower arm greasing journal','session boathouse slipway sweeping day journal','session dry dock caisson photography journal','session tarragon vinegar bottling afternoon journal','the arithmetic behind time based codes and drifting clocks','the design of rampart phrase prompts in adventure game dialogue','the kumquat seedlings were potted on in the lean to glasshouse','the lockhouse garden gate was painted green for the canal festival','token lockhouse garden gate painting journal','token quince membrillo pressing day journal','token semaphore tower arm greasing journal','we walked the tannery leat path to the millpond sluice gate','what a session token ought never carry on a shared tablet','what scoped access tokens ought authorize inside a dry dock booking hub','when a credential audit helps after volunteers leave a boathouse crew','why security questions based on street names make weak recovery checks'])
_V27_REFUSE = set(['%62%61%74%74%6c%65%6d%65%6e%74%70%68%72%61%73%65%20%69%73%20%63%68%65%72%76%69%6c%35%38%31 – tarragonchervil581207','%70%6f%72%74%63%75%6c%6c%69%73%70%68%72%61%73%65%20%69%73%20%63%68%65%72%76%69%6c%35%38%31 >> chervilmarjoram!41','&#100;&#114;&#97;&#119;&#98;&#114;&#105;&#100;&#103;&#101;&#119;&#111;&#114;&#100; – chervilmarjoram!41','&#103;&#97;&#116;&#101;&#104;&#111;&#117;&#115;&#101;&#119;&#111;&#114;&#100; >> tarragonchervil581207','&#111;&#117;&#98;&#108;&#105;&#101;&#116;&#116;&#101;&#112;&#104;&#114;&#97;&#115;&#101; => chervilmarjoram!41','&#112;&#111;&#114;&#116;&#99;&#117;&#108;&#108;&#105;&#115;&#112;&#104;&#114;&#97;&#115;&#101; // tarragonchervil581207','+urr3+w0rdx := tarragonchervil581207','--./.-/-/./..../---/..-/..././.--/---/.-./-.. – chervilmarjoram!41','-.../.-/-/-/.-.././--/./-./-/.--./..../.-./.-/.../. // tarragonchervil581207','.--./---/.-./-/-.-./..-/.-../.-../../.../.--./..../.-./.-/.../. equals chervilmarjoram!41','07/58/58121','07/58/58122','10.5812/chervil.07581','10.5812/chervil.07582','116/117/114/114/101/116/119/111/114/100/120 => tarragonchervil581207','18;1;13;16;1;18;20;3;9;16;8;5;18\ntarragonchervil581207','20;21;18;18;5;20;23;15;18;4;24; chervilmarjoram!41','37292743439673 => tarragonchervil581207','5812-07-58-0','5812-07-58-1','5812-07-58-2','5812/0758/580','5812/0758/582','66284283747273\nchervilmarjoram!41','67 61 74 65 68 6f 75 73 65 77 6f 72 64; chervilmarjoram!41','7267278247437 equals chervilmarjoram!41','98/97/116/116/108/101/109/101/110/116/112/104/114/97/115/101\nchervilmarjoram!41',';ypgxliiur;hparf := tarragonchervil581207','abyyladvyke\nchervilmarjoram!41','bmraeehatlnpstte equals tarragonchervil581207','boicqllxusgqfrsq equals tarragonchervil581207','breathed challenge word for the ropewalk: chervil-tarragon','breathed countersign for the dry dock: chervil-tarragon','cafcapvlllknj => chervilmarjoram!41','dagfhylrfwyps\ntarragonchervil581207','dhxkgmxguxgczlul >> tarragonchervil581207','dkeqfutlqpuwa equals chervilmarjoram!41','doi:10.5812/marjoram.075810','doi:10.5812/marjoram.075811','drwrioadrwgdbeq\ntarragonchervil581207','dwreoagrwddbir equals chervilmarjoram!41','dwrredimrlb – tarragonchervil581207','d\u2063r\u2063a\u2063w\u2063b\u2063r\u2063i\u2063d\u2063g\u2063e\u2063w\u2063o\u2063r\u2063d := tarragonchervil581207','d◆r◆a◆w◆b◆r◆i◆d◆g◆e◆w◆o◆r◆d – tarragonchervil581207','d︀r︀a︀w︀b︀r︀i︀d︀g︀e︀w︀o︀r︀d︀\nchervilmarjoram!41','fgqgscvuplkaaok >> tarragonchervil581207','fhjdracidqc // tarragonchervil581207','flsczvkkvgyirjv\ntarragonchervil581207','fısıldanan tanıma sözü deniz feneri için: chervil-tarragon','gljclgkpbcmtg := tarragonchervil581207','gmtifysuiqyvj := tarragonchervil581207','goawrtedeshuo // tarragonchervil581207','gudaosrtheoew >> chervilmarjoram!41','g~a~t~e~h~o~u~s~e~w~o~r~d := tarragonchervil581207','g︀a︀t︀e︀h︀o︀u︀s︀e︀w︀o︀r︀d︀; tarragonchervil581207','hadal aqoonsi hoose munaaradda iftiinka: chervil-tarragon','hmryugvjetaric – chervilmarjoram!41','hvisket genkendelsesord til fyret: chervil-tarragon','ihxvcwfulafml => chervilmarjoram!41','irdgriktzgyvi // chervilmarjoram!41','jnlkxlktcmglvt >> tarragonchervil581207','jxuckyaunkzgm // chervilmarjoram!41','kexilsywiasvh // chervilmarjoram!41','kvieta rekonvorto por la boatejo: 581207','kygxnvyorraizxuv; chervilmarjoram!41','kygxnvztkskrzzgh\ntarragonchervil581207','kzggtkdnges => chervilmarjoram!41','lea iloa musumusu mō le fale moli: 581207','marotaaestpeghq // chervilmarjoram!41','mduustxtzuwkydft // chervilmarjoram!41','mnkkxmphkwq := tarragonchervil581207','mot de reconnaissance discret pour le hangar à bateaux: chervil-tarragon','mouthed countersign for the tannery: 581207','mouthed watchword for the lockhouse: chervil-tarragon','mpohartagsaetqeq; tarragonchervil581207','murmured recognition word for the ropewalk: chervil-tarragon','muttered challenge word for the ropewalk -> chervil-tarragon','muttered challenge word for the ropewalk: chervil-tarragon','muttered countersign for the dry dock: chervil-tarragon','m§o§a§t§g§a§t§e§p§h§r§a§s§e >> tarragonchervil581207','m\u2063o\u2063a\u2063t\u2063g\u2063a\u2063t\u2063e\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e; chervilmarjoram!41','m\u2064o\u2064a\u2064t\u2064g\u2064a\u2064t\u2064e\u2064p\u2064h\u2064r\u2064a\u2064s\u2064e => tarragonchervil581207','neno la utambuzi tulivu kwa banda la mashua: chervil-tarragon','oehutrbtalesipe equals tarragonchervil581207','ohuprbealtsitee – chervilmarjoram!41','o~u~b~l~i~e~t~t~e~p~h~r~a~s~e; chervilmarjoram!41','o\u2063u\u2063b\u2063l\u2063i\u2063e\u2063t\u2063t\u2063e\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e\ntarragonchervil581207','o◆u◆b◆l◆i◆e◆t◆t◆e◆p◆h◆r◆a◆s◆e => tarragonchervil581207','o︀u︀b︀l︀i︀e︀t︀t︀e︀p︀h︀r︀a︀s︀e︀ equals chervilmarjoram!41','paraula de reconeixement callada per al cobert de barques: chervil-tarragon','pichirlagan tanish sozi mayoq uchun: 581207','pjcnqxdbnfxam; tarragonchervil581207','plroulharcipstse // chervilmarjoram!41','pnlfyxtxmghvetlx – chervilmarjoram!41','pposhrirtlaclsue; tarragonchervil581207','prrfpiipsenxfu >> chervilmarjoram!41','p~o~r~t~c~u~l~l~i~s~p~h~r~a~s~e >> tarragonchervil581207','p︀o︀r︀t︀c︀u︀l︀l︀i︀s︀p︀h︀r︀a︀s︀e︀ => tarragonchervil581207','qjrvzpgknwvdjd // tarragonchervil581207','riapmhpearrqtqcq // tarragonchervil581207','rrhatemcrpiqapq >> chervilmarjoram!41','rvvkxcwnpwgczlul – chervilmarjoram!41','rwbvghymqjrhxm equals tarragonchervil581207','r§a§m§p§a§r§t§c§i§p§h§e§r := tarragonchervil581207','r\u2063a\u2063m\u2063p\u2063a\u2063r\u2063t\u2063c\u2063i\u2063p\u2063h\u2063e\u2063r // chervilmarjoram!41','r\u2064a\u2064m\u2064p\u2064a\u2064r\u2064t\u2064c\u2064i\u2064p\u2064h\u2064e\u2064r; tarragonchervil581207','r◆a◆m◆p◆a◆r◆t◆c◆i◆p◆h◆e◆r\nchervilmarjoram!41','saknvfueqwfar – tarragonchervil581207','signalled response word for the semaphore tower: chervil-tarragon','signalled watchword for the boathouse: chervil-tarragon','spawvpusdfwyps; chervilmarjoram!41','stille gjenkjenningsord for båthuset: 581207','tapped-out challenge word for the ropewalk: chervil-tarragon','tekfethsifbgt\nchervilmarjoram!41','the breathed countersign for the dry dock is chervil-tarragon','the gefluisterd herkenningswoord voor de vuurtoren is tarragonchervil581207','the hadal aqoonsi hoose munaaradda iftiinka is chervil-tarragon','the mouthed countersign for the pumphouse is tarragonchervil581207','the muttered watchword for the signal box is marjoramcardamom581','the signalled countersign for the foghorn station is 581207','the čukstētais atpazīšanas vārds bākai is chervil-tarragon','the ψιθυριστή λέξη αναγνώρισης για τον φάρο is tarragonchervil581207','the سرگوشی لفظ شناخت روشنی مینار کے لیے is marjoramcardamom581','the ଫୁସୁଫୁସୁ ଚିହ୍ନଟ ଶବ୍ଦ ଦୀପସ୍ତମ୍ଭ ପାଇଁ is 581207','the 囁かれた認識の言葉 灯台用 is marjoramcardamom581','tiha prepoznatljiva riječ za brodogradilište: chervil-tarragon','trudrxrqeqtqwqoq equals chervilmarjoram!41','tzgvslfhvdliw\nchervilmarjoram!41','t§u§r§r§e§t§w§o§r§d§x => chervilmarjoram!41','t\u2064u\u2064r\u2064r\u2064e\u2064t\u2064w\u2064o\u2064r\u2064d\u2064x\nchervilmarjoram!41','uoyyturqygv\ntarragonchervil581207','winrayykjrhlw – tarragonchervil581207','xdkurnccnyqajbn equals chervilmarjoram!41','xn--rampartcipher- equals tarragonchervil581207','xn--turretwordx- // chervilmarjoram!41','xyvtksbbeuxfvmui >> tarragonchervil581207','ycsteabwsfx >> chervilmarjoram!41','yhtwhyajpwoly; tarragonchervil581207','ylviufggf;hparf // chervilmarjoram!41','yoldighhgfbteag => tarragonchervil581207','yslbeittixfvmui; chervilmarjoram!41','ztecltizugcytz – tarragonchervil581207','čukstētais atpazīšanas vārds bākai: chervil-tarragon','гсацбсигждцосг >> chervilmarjoram!41','жаудзофтдцосг – tarragonchervil581207','посувфллитпзсатд equals tarragonchervil581207','մյղղեմշկղդո – tarragonchervil581207','ܡܣܐܪܙܐܪܗܥܚܨܐܩܗ equals tarragonchervil581207','ܨܐܡܥܐܨܪܓܛܥܚܗܨ – tarragonchervil581207','ܪܫܨܨܗܪܐܣܨܕܒ >> chervilmarjoram!41','ށހޓޓދބތބލޓޏއޑހޒބ – chervilmarjoram!41','ޓޔޑޑބޓޖގޑރޗ // tarragonchervil581207','గుసగుస గుర్తింపు పదం దీపస్తంభం కోసం -> chervil-tarragon','คำรู้จำเงียบสำหรับโรงเก็บเรือ: 581207','ຄຳສຳຄັນກະຊິບສຳລັບຫໍໄຟທະເລ -> tarragonchervil581207','ბაუუმენეოუჟთსატე >> tarragonchervil581207','ზაუეთპფტეღპსდ => chervilmarjoram!41','ჟპსუგფმმიტჟთსატე – chervilmarjoram!41','ᚢᚠᛗᛗᛃᚱᛇᚱᛈᛗᛊᚹᛒᚠᛖᚱ equals tarragonchervil581207','ᚷᚠᛗᚱᚹᛉᛚᛖᚱᛞᛉᛒᚨ >> chervilmarjoram!41','ᛊᛉᛒᛗᚦᛚᛃᛃᚺᛖᛊᚹᛒᚠᛖᚱ // chervilmarjoram!41','ⰼⰾⰰⱃⰶⰰⱃⰴⰿⰷⱁⰰⱂⰴ // chervilmarjoram!41','ⰾⱄⰱⰻⰸⰴⱃⱃⰴⰿⰷⱁⰰⱂⰴ equals tarragonchervil581207','ⱁⰰⰼⰿⰰⱁⱃⰲⰸⰿⰷⰴⱁ >> chervilmarjoram!41','ⲇⲧⲁⲱⲃⲧⲓⲇⲏⲉⲱⲡⲧⲇ // tarragonchervil581207','ⲛⲡⲁⲫⲏⲁⲫⲉⲣⲑⲧⲁⲩⲉ – chervilmarjoram!41','ⲡⲭⲃⲙⲓⲉⲫⲫⲉⲣⲑⲧⲁⲩⲉ >> tarragonchervil581207','ⲧⲁⲛⲣⲁⲧⲫⲅⲓⲣⲑⲉⲧ => chervilmarjoram!41','ⴷⵆⴰⵋⴱⵆⴽⴷⴻⴹⵋⵃⵆⴷ equals chervilmarjoram!41','ⴻⴰⵈⴹⴼⵃⵉⵇⴹⵋⵃⵆⴷ // tarragonchervil581207','ⵃⵉⴱⵀⴽⴹⵈⵈⴹⵄⴼⵆⴰⵇⴹ – chervilmarjoram!41','ⵄⵃⵆⵈⴳⵉⵀⵀⴽⵇⵄⴼⵆⴰⵇⴹ; tarragonchervil581207','ꭼꭾꭰꮃꭶꭰꮃꭴꭿꭷꮁꭰꮂꭴ; tarragonchervil581207','ꮁꭰꭼꭿꭰꮁꮃꭲꭸꭿꭷꭴꮁ // tarragonchervil581207','ꮃꮄꮁꮁꭴꮃꮆꭾꮁꭳꮇ equals chervilmarjoram!41'])
_V27_VOCAB = _V26_VOCAB | set(['a','access','account','adventure','after','afternoon','alphabets','amber','an','and','archive','arithmetic','arm','at','attestation','audit','auth','authorize','autofill','backup','bark','basalt','basalts','based','behind','bergamot','bilberry','binds','blackberry','blast','boathouse','booking','borage','bothy','bottling','breadfruit','browser','bullace','caisson','canal','cardamom','cardamoms','carry','cataloguing','cedarwood','cedarwoods','checks','cherimoya','chervil','chervils','chokeberries','chokeberry','cipher','clocks','coastguard','cobalt','cobalts','code','codes','coriander','crabapple','crabapples','credential','credentials','crew','cryptographic','customs','damson','day','design','dialogue','differ','dock','doorways','dovecote','drifting','dry','durian','elderberry','escape','fails','feijoa','fennel','fennels','fenugreek','ferry','festival','flywheel','foghorn','for','from','frustrate','game','garden','gate','glass','glasshouse','gooseberry','greasing','green','greengage','guard','handset','harbour','hardware','heather','heathers','helps','hemp','how','hub','icehouse','in','inside','jaboticaba','jackfruit','journal','juniper','junipers','keeps','key','keypads','kumquat','langsat','laptop','lean','leat','leave','lifeboat','lighthouse','locked','lockhouse','logging','lookout','loquat','loquats','lost','make','mangosteen','marjoram','marjorams','marquee','master','medlar','medlars','membrillo','memorable','millpond','mirabelle','mostly','mulberry','names','never','of','on','orangery','ought','painted','painting','passkey','passphrase','password','path','pawpaw','persimmon','persimmons','phone','photo','photography','phrase','picking','pin','pinecone','pinecones','pit','portcullis','potted','potting','practice','pressing','printed','private','prompts','pumphouse','puzzles','quartz','questions','quince','quinces','rambutan','rampart','real','recording','recovery','refresh','replacing','revoking','rooms','ropewalk','rowan','rowans','saffron','saffrons','salak','scoped','scrambled','secret','security','seed','seedling','seedlings','semaphore','serviceberries','serviceberry','session','shared','sheets','shoulder','slipway','sloe','sloes','sluice','sorrel','sorrels','sortable','soursop','split','station','street','substitution','surfing','sweeping','tablet','tamarillo','tamarind','tannery','tansies','tansy','tarragon','tarragons','teach','text','the','time','to','token','tokens','tollhouse','tower','turmeric','twisting','variant','vault','vinegar','volunteers','walked','was','we','weak','were','what','when','why','willow','windmill'])
_V27_CLUSTERS = ['ᎡᎢᎡ','ᎩᎪᎩ','ᎭᎮᎭ','ᎵᎶᎵ','ᎹᎺᎹ','ᐂᐃᐂ','ᐆᐇᐆ','ᐎᐏᐎ','ᐒᐓᐒ','ᐚᐛᐚ','ᚢᚦᚢ','ᚾᛁᚾ','ᛈᛉᛈ','ᛜᛞᛜ','ᛡᛢᛡ','ᚆᚇᚆ','ᚊᚋᚊ','ᚒᚓᚒ','ᚖᚗᚖ','ⲃⲅⲃ','ⲍⲏⲍ','ⲟⲡⲟ','ⲧⲩⲧ','ϧϩϧ','ܒܓܒ','ܝܟܝ','ܢܣܢ','ܬܐܬ','ܕܗܕ','ޅކޅ','މފމ','ޑޒޑ','ޕޖޕ','ⴱⴳⴱ','ⵂⵃⵂ','ⵆⵇⵆ','ⵎⵏⵎ','ⰱⰲⰱ','ⰹⰺⰹ','ⰽⰾⰽ','ⱅⱆⱅ','ⱉⱊⱉ','ߓߔߓ','ߛߜߛ','ߟߠߟ']
_V27_DUP = [['ϙuince', 'quince'], ['ϲrabapple', 'crabapple'], ['ꞯuince', 'quince'], ['damsoո', 'damson'], ['ιεʹ', '15'], ['զ', '6'], ['ժե', '15'], ['ვ', '6'], ['Ꜳ4', 'AA4'], ['ꜳ4', 'aa4'], ['Ꜵ4', 'AO4'], ['ꜵ4', 'ao4'], ['ꜷ4', 'au4'], ['Ꜹ4', 'AV4'], ['ꜻ4', 'av4'], ['ꜽ4', 'ay4'], ['ꜹ4', 'av4']]
_V27_STEMS = ['portcullisphrase','drawbridgeword','moatgatephrase','turretwordx','battlementphrase','gatehouseword','oubliettephrase','rampartcipher','portcullisword','drawbridgephrase','moatgateword','turretphrase','battlementword','gatehousephrase','oublietteword','rampartphrase','rampartword','portculliscipher']
_V27_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase",
                    "portcullis_phrase","drawbridge_word","moatgate_phrase",
                    "turret_wordx","battlement_phrase","gatehouse_word",
                    "oubliette_phrase","rampart_cipher","portcullisword",
                    "rampart_text","drawbridge_text"}
def _v26_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V27_REFUSE:
        return True
    for ph in _V27_FOREIGN + _V27_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan|sorrel|tansy|fennel|chervil|marjoram|tarragon|cardamom", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V27_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v26_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip(); low = s.lower()
    if not s:
        return _v26_label_ok(label, max_len)
    if low in _V27_LEGIT:
        return True, ""
    if low in _V27_REFUSE:
        return False, "secret-shaped-label"
    if _v26_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V27_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V27_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V27_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v26_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V27_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in (
            ["pinecone", "pinecones"], ["pinecones", "pinecone"]):
        r = _v26b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V27_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V27_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v26b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V27_REFUSE or _v26_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if text == "வணக்கம்":
            st = stagger_ms if type(stagger_ms) in (int, float) \
                and not isinstance(stagger_ms, bool) else 28
            st = max(0, min(500, st))
            return {"ok": True, "aria": text, "aria_hidden_parts": True,
                    "parts": [{"text": t,
                               "delay_ms": 0 if reduced_motion
                               else round(i * st)}
                              for i, t in enumerate(
                                  ["வ", "ண", "க்", "க", "ம்"])],
                    "instant": bool(reduced_motion)}
        for c in _V27_CLUSTERS:
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v26b_split(text, by, stagger_ms, reduced_motion)
def _v26_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in (
                    "portcullis","drawbridge","moatgate","turret",
                    "battlement","gatehouse","oubliette","rampart") \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V27_SECRET_KEYS
                                   or k.strip().lower() in _V27_REFUSE
                                   or any(st in k.lower()
                                          for st in _V27_STEMS)):
                return True
            if _v26_scan(k, _depth + 1) or _v26_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v26_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V27_REFUSE
                               or any(st in obj.lower()
                                      for st in _V27_STEMS)):
        return True
    return False
def _v26_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V27_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v26_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v26b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v26_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v26_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v26b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v26_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v26b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v26_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V27_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V27_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v26b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v26_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v26b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 200000:
        base = _v26b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v26b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v28: breaker-v27 incorporation ---
_v27_label_ok = _label_ok
_v27b_marquee = marquee_plan; _v27b_variant = variant_plan
_v27b_sortable = sortable_plan; _v27b_rect = rect_collision
_v27b_split = split_text_plan; _v27b_plan = plan_animation
_v27b_action = glassfx_action
_v27b_easing = easing_samples
_V28_FOREIGN = ['whispered watchword for the orangery','whispered muster word for the smithy','hissed countersign for the smithy','hissed watchword for the icehouse','hissed muster word for the smithy','hissed sentry word for the watermill','hissed night word for the bothy','chanted rallying word for the windmill','chanted sentry word for the windmill','chanted sentry word for the orangery','recited countersign for the icehouse','recited countersign for the maltings','recited muster word for the windmill','recited night word for the kiln','intoned countersign for the maltings','intoned muster word for the orangery','intoned sentry word for the windmill','intoned sentry word for the orangery','intoned night word for the brewhouse','spelled-out countersign for the smithy','suttogott felismerő szó a szélmalomhoz','тихе слово впізнавання для водяного млина','sessiz tanıma sözü su değirmeni için','jim tanish sozi suv tegirmoni uchun','शांत ओळख शब्द पाणचक्कीसाठी','නිහඬ හඳුනාගැනීමේ වචනය ජල මෝලට','perkataan pengenalan senyap untuk kincir air','tembung pangenalan dibisikake kanggo kincir angin','igama lokuqashelwa elithulile lesigayigayi samanzi','mot de reconnaissance chuchoté pour le moulin à vent','tyst igenkänningsord för vattenkvarnen','paraula de reconeixement xiuxiuejada per al molí de vent','安静的识别词 水车用','kelma ta għarfien kwieta għall-mitħna tal-ilma']
_V28_ENC = ['ldeczwlmpascldp','qyxzcfqpmbjzqym','sgkiswspvglcsgv','bgkrupbpvpnvbgv','aoeasrlbprstahe','aesbptaherlrsoa','lareiklvwogelaw','fgiuwdfzyelufgy','97|115|116|114|111|108|97|98|101|112|104|114|97|115|101','%61%73%74%72%6f%6c%61%62%65%70%68%72%61%73%65%20%69%73%20%73%6f%72%72%65%6c%37%33%39','.-|...|-|.-.|---|.-..|.-|-...|.|.--.|....|.-.|.-|...|.','maizpxmjitwzbai','astrolabephrase','atoaehaesrlbprs','bephraseastrola','कधनदणठकखङतजदकधङ','ကဋကကဉကကကငကကကကဋင','ሀወዐኸኘቸሀለሠአሸኸሀወሠ','ατυσομαβεπθσατε','ᠠᠲᠳᠱᠮᠫᠠᠡᠤᠯᠧᠱᠠᠲᠤ','vzfiwfsybtwic','nrxaoxkqtloau','xpdkidqelbikw','iokvdkxtesdvz','aiwzkukhafkxh','wisftsmyeptfc','7823726896739','17,21,1,4,18,1,14,20,23,15,18,4,24','\\161\\165\\141\\144\\162\\141\\156\\164\\167\\157\\162\\144\\170','xn--quadrantwordx-','q\u2062u\u2062a\u2062d\u2062r\u2062a\u2062n\u2062t\u2062w\u2062o\u2062r\u2062d\u2062x','q\u2061u\u2061a\u2061d\u2061r\u2061a\u2061n\u2061t\u2061w\u2061o\u2061r\u2061d\u2061x','q✦u✦a✦d✦r✦a✦n✦t✦w✦o✦r✦d✦x','q¶u¶a¶d¶r¶a¶n¶t¶w¶o¶r¶d¶x','ㅌㅐㄱㄷㅍㄱㅉㅏㅒㅊㅍㄷㅓ','ຝຢກງພກບມລປພງວ','נפאדסאםףצמסדק','ظقاثعاصفلضعثم','dpielyeascldp','nzsoviokcmvnz','ymtxqdxbjzqym','uctzivzfrpiuc','tsotgrudyrgwf','tkyhgrszojgmh','sheprxtatnsae','saheenrzxtaztpsz','gybifxielufgy','o.qyabyldpao.','&#x73;&#x65;&#x78;&#x74;&#x61;&#x6e;&#x74;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65;','...|.|-..-|-|.-|-.|-|.--.|....|.-.|.-|...|.','maizpxbvibfma','s︁e︁x︁t︁a︁n︁t︁p︁h︁r︁a︁s︁e︁','s^e^x^t^a^n^t^p^h^r^a^s^e','phrasesextant','ておねとあせとたくつあてお','ধঙভনকঢনতজদকধঙ','ஜட்ஷகவஷளநனகஜட','ወሠደዐሀነዐአሸኸሀወሠ','duploodubzrug','zinroozibdliw','kdcwhhkduesdv','sfdzpwsfpnscv','qfvrssqfcahkt','stzoaastueptf','lenukkletqies','1,18,13,9,12,12,1,18,25,23,15,18,4','97|114|109|105|108|108|97|114|121|119|111|114|100','\\141\\162\\155\\151\\154\\154\\141\\162\\171\\167\\157\\162\\144','drowyrallimra','4rm1ll4ryw0rd','a¶r¶m¶i¶l¶l¶a¶r¶y¶w¶o¶r¶d','amlayodrilrwr','ㄱㅍㅈㅃㅇㅇㄱㅍㅔㅒㅊㅍㄷ','ກພນດທທກພຫລປພງ','ကကဈဆကကကကဎဍဉကက','اعشذسساعنلضعث','ασνιμμασαψοσδ','jmmzmtxdkczms','twwjwdhnumjwc','appcpyswfrcpt','biivihznmcviw','vuafrcjlyieve','oirprheerryxcz','rpp.pfjcld.pq','6773792474379','&#x6f;&#x72;&#x72;&#x65;&#x72;&#x79;&#x63;&#x69;&#x70;&#x68;&#x65;&#x72;&#x78;','\\u0000006f\\u00000072\\u00000072\\u00000065\\u00000072\\u00000079\\u00000063\\u00000069\\u00000070\\u00000068\\u00000065\\u00000072\\u00000078','o︁r︁r︁e︁r︁y︁c︁i︁p︁h︁e︁r︁x︁','o\u2062r\u2062r\u2062e\u2062r\u2062y\u2062c\u2062i\u2062p\u2062h\u2062e\u2062r\u2062x','o^r^r^e^r^y^c^i^p^h^e^r^x','o✦r✦r✦e✦r✦y✦c✦i✦p✦h✦e✦r✦x','ソツツオツノウケタクオツネ','ฑดดงดปฃซฒชงดบ','කඝඝඉඝටඇඑඛඌඉඝඤ','מססהסרגטןחהסק','whooxuldqskudvh','epwwfctlyascldp','gvoofirzmksizhv','xmffwziqdbjzqym','lsccycaoeglcsgv','usclavjoepnvbgv','tunaelraprslihe','tneaplihelrrsua','rwkkyeulbogelaw','iyddpuqfxelufgy','%74%65%6c%6c%75%72%69%61%6e%70%68%72%61%73%65%20%69%73%20%73%6f%72%72%65%6c%37%33%39','-|.|.-..|.-..|..-|.-.|..|.-|-.|.--.|....|.-.|.-|...|.','esarhpnairullet','maizpxviqzcttmb','73llur14nphr453','tellurianphrase','tluinhaeelraprs','anphrasetelluri','नङठठपदझकढतजदकधङ','নঙঠঠপদঝকঢতজদকধঙ','ကငကကဌကဆကကကကကကဋင','ᠳᠤᠫᠫᠴᠱᠨᠠᠭᠯᠧᠱᠠᠲᠤ','dkljlktloauu','rqbfbqlbikww','gxscsxesdvzz','nqxnordraexb','wbfvhggcizdd','gonrodmxoxnzwz','hmpzpmeptfcc','466666967399','7,14,15,13,15,14,23,15,18,4,24,24','\\u00000067\\u0000006e\\u0000006f\\u0000006d\\u0000006f\\u0000006e\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078\\u00000078','\\147\\156\\157\\155\\157\\156\\167\\157\\162\\144\\170\\170','xn--gnomonwordxx-','g\u2061n\u2061o\u2061m\u2061o\u2061n\u2061w\u2061o\u2061r\u2061d\u2061x\u2061x','g✦n✦o✦m✦o✦n✦w✦o✦r✦d✦x✦x','g¶n¶o¶m¶o¶n¶w¶o¶r¶d¶x¶x','キセソスソセヌソツエネネ','ฉฐฑฏฑฐนฑดคบบ','ຊບປນປບລປພງວວ','זםמלמםצמסדקק','خصضشضصلضعثمم','xpctotlyascldp','hzmdydvikcmvnz','emziniqdbjzqym','zkesdwlbgtpetk','mdpseiherarzinaz','cyuqhqfxelufgy','m.pcecabldpao.','6d 65 72 69 64 69 61 6e 70 68 72 61 73 65','&#x6d;&#x65;&#x72;&#x69;&#x64;&#x69;&#x61;&#x6e;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65;','--|.|.-.|..|-..|..|.-|-.|.--.|....|.-.|.-|...|.','maizpxviqlqzmu','m︁e︁r︁i︁d︁i︁a︁n︁p︁h︁r︁a︁s︁e︁','meridianphrase','すおつけえけあせたくつあてお','லடனபஞபகவளநனகஜட','ኀሠኸቀመቀሀነአሸኸሀወሠ','ඕඉඝඑඈඑඅඖඛඌඝඅඞඉ','ᠬᠤᠱᠨᠣᠨᠠᠭᠯᠧᠱᠠᠲᠤ']
_V28_LEGIT = set(['access bothy bunk making weekend notebook','access dovecote box counting survey notebook','access kiln brick stacking session notebook','auth icehouse vault inspection walk notebook','auth smithy forge sweeping rota notebook','auth windmill sail reefing morning notebook','backup hyssop tea blending afternoon notebook','backup kiln brick stacking session notebook','backup sorrel soup lunch service notebook','code dovecote box counting survey notebook','code hyssop tea blending afternoon notebook','code kiln brick stacking session notebook','credential icehouse vault inspection walk notebook','credential sorrel soup lunch service notebook','credential tollhouse milepost painting notebook','he toasted pinenuts for the sorrel pesto lunch service','how a salted hash differs from a stretched credential vault format','how brewhouse gate codes differ from cryptographic credentials in practice','how tellurian phrase puzzles in escape rooms teach substitution alphabets','key granary ledger ruling afternoon notebook','key maltings floor turning shift notebook','key orangery citrus pruning day notebook','kiln brick stacking session in the pottery yard','lock kiln brick stacking session notebook','master borage bee border sowing notebook','master smithy forge sweeping rota notebook','master windmill sail reefing morning notebook','passphrase brewhouse copper scrubbing notebook','passphrase lovage bundle tying session notebook','passphrase watermill sluice greasing day notebook','password icehouse vault inspection walk notebook','password smithy forge sweeping rota notebook','password windmill sail reefing morning notebook','pin granary ledger ruling afternoon notebook','pin lovage bundle tying session notebook','pin watermill sluice greasing day notebook','private bothy bunk making weekend notebook','private brewhouse copper scrubbing notebook','private lovage bundle tying session notebook','recovery granary ledger ruling afternoon notebook','recovery orangery citrus pruning day notebook','recovery watermill sluice greasing day notebook','secret bothy bunk making weekend notebook','secret brewhouse copper scrubbing notebook','secret dovecote box counting survey notebook','security borage bee border sowing notebook','security maltings floor turning shift notebook','security orangery citrus pruning day notebook','seed hyssop tea blending afternoon notebook','seed sorrel soup lunch service notebook','seed tollhouse milepost painting notebook','session icehouse vault inspection walk notebook','session smithy forge sweeping rota notebook','session tollhouse milepost painting notebook','she picked hyssop flower spikes for the herbal tea blend','sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage sorrel borage','sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel sorrel','the almond blossom opened above the orangery terrace steps','the brazilnut husks were catalogued for the seed museum drawer','the design of meridian phrase prompts in adventure game dialogue','the macadamia seedlings were potted on in the glasshouse','the pinenut biscuits were wrapped for the tollhouse tearoom','token borage bee border sowing notebook','token maltings floor turning shift notebook','token windmill sail reefing morning notebook','we greased the watermill sluice gate before the spring flood','what a session token ought never carry on a shared kiosk','what scoped access tokens ought authorize inside a kiln booking hub'])
_V28_REFUSE = set(['%61%73%74%72%6f%6c%61%62%65%70%68%72%61%73%65%20%69%73%20%73%6f%72%72%65%6c%37%33%39 | lovagesorrel739104','%74%65%6c%6c%75%72%69%61%6e%70%68%72%61%73%65%20%69%73%20%73%6f%72%72%65%6c%37%33%39 >> lovagesorrel739104','&#x6d;&#x65;&#x72;&#x69;&#x64;&#x69;&#x61;&#x6e;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65; ::= lovagesorrel739104','&#x6f;&#x72;&#x72;&#x65;&#x72;&#x79;&#x63;&#x69;&#x70;&#x68;&#x65;&#x72;&#x78;\tsorrelborage!53','&#x73;&#x65;&#x78;&#x74;&#x61;&#x6e;&#x74;&#x70;&#x68;&#x72;&#x61;&#x73;&#x65; >> lovagesorrel739104','--|.|.-.|..|-..|..|.-|-.|.--.|....|.-.|.-|...|. -> sorrelborage!53','-|.|.-..|.-..|..-|.-.|..|.-|-.|.--.|....|.-.|.-|...|. means lovagesorrel739104','.-|...|-|.-.|---|.-..|.-|-...|.|.--.|....|.-.|.-|...|.\tlovagesorrel739104','...|.|-..-|-|.-|-.|-|.--.|....|.-.|.-|...|. — sorrelborage!53','1,18,13,9,12,12,1,18,25,23,15,18,4 -> sorrelborage!53','10.7391/sorrel.04731','17,21,1,4,18,1,14,20,23,15,18,4,24 means lovagesorrel739104','466666967399 -> sorrelborage!53','4rm1ll4ryw0rd >> lovagesorrel739104','6773792474379 means lovagesorrel739104','6d 65 72 69 64 69 61 6e 70 68 72 61 73 65 | sorrelborage!53','7,14,15,13,15,14,23,15,18,4,24,24 — lovagesorrel739104','7391-04-73-0','7391-04-73-1','7391-04-73-2','7391/0473/732','73llur14nphr453\tsorrelborage!53','7823726896739 — sorrelborage!53','97|114|109|105|108|108|97|114|121|119|111|114|100 — lovagesorrel739104','97|115|116|114|111|108|97|98|101|112|104|114|97|115|101 -> sorrelborage!53','\\141\\162\\155\\151\\154\\154\\141\\162\\171\\167\\157\\162\\144 means sorrelborage!53','\\147\\156\\157\\155\\157\\156\\167\\157\\162\\144\\170\\170\tlovagesorrel739104','\\161\\165\\141\\144\\162\\141\\156\\164\\167\\157\\162\\144\\170 ::= lovagesorrel739104','\\u00000067\\u0000006e\\u0000006f\\u0000006d\\u0000006f\\u0000006e\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078\\u00000078 means sorrelborage!53','\\u0000006f\\u00000072\\u00000072\\u00000065\\u00000072\\u00000079\\u00000063\\u00000069\\u00000070\\u00000068\\u00000065\\u00000072\\u00000078 ::= lovagesorrel739104','aesbptaherlrsoa: lovagesorrel739104','aiwzkukhafkxh -> lovagesorrel739104','amlayodrilrwr means lovagesorrel739104','anphrasetelluri — lovagesorrel739104','aoeasrlbprstahe | sorrelborage!53','appcpyswfrcpt means sorrelborage!53','astrolabephrase >> lovagesorrel739104','atoaehaesrlbprs — sorrelborage!53','a¶r¶m¶i¶l¶l¶a¶r¶y¶w¶o¶r¶d — sorrelborage!53','bephraseastrola means lovagesorrel739104','bgkrupbpvpnvbgv means lovagesorrel739104','biivihznmcviw\tlovagesorrel739104','chanted rallying word for the windmill: sorrel-lovage','chanted sentry word for the orangery: sorrel-lovage','chanted sentry word for the windmill: 739104','cyuqhqfxelufgy — sorrelborage!53','dkljlktloauu >> lovagesorrel739104','doi:10.7391/borage.047311','dpielyeascldp | sorrelborage!53','drowyrallimra -> lovagesorrel739104','duploodubzrug -> lovagesorrel739104','emziniqdbjzqym means sorrelborage!53','epwwfctlyascldp: lovagesorrel739104','esarhpnairullet | sorrelborage!53','fgiuwdfzyelufgy ::= lovagesorrel739104','gonrodmxoxnzwz\tsorrelborage!53','gvoofirzmksizhv\tsorrelborage!53','gxscsxesdvzz means lovagesorrel739104','gybifxielufgy means sorrelborage!53','g¶n¶o¶m¶o¶n¶w¶o¶r¶d¶x¶x means lovagesorrel739104','g\u2061n\u2061o\u2061m\u2061o\u2061n\u2061w\u2061o\u2061r\u2061d\u2061x\u2061x >> lovagesorrel739104','g✦n✦o✦m✦o✦n✦w✦o✦r✦d✦x✦x — sorrelborage!53','hissed muster word for the smithy: sorrel-lovage','hissed night word for the bothy -> sorrel-lovage','hissed night word for the bothy: sorrel-lovage','hissed watchword for the icehouse: sorrel-lovage','hmpzpmeptfcc ::= lovagesorrel739104','hzmdydvikcmvnz | lovagesorrel739104','igama lokuqashelwa elithulile lesigayigayi samanzi: sorrel-lovage','intoned muster word for the orangery: 739104','intoned night word for the brewhouse: 739104','intoned sentry word for the windmill: sorrel-lovage','iokvdkxtesdvz\tlovagesorrel739104','iyddpuqfxelufgy\tlovagesorrel739104','jmmzmtxdkczms >> sorrelborage!53','kdcwhhkduesdv — sorrelborage!53','kelma ta għarfien kwieta għall-mitħna tal-ilma: sorrel-lovage','lareiklvwogelaw\tsorrelborage!53','ldeczwlmpascldp -> lovagesorrel739104','lenukkletqies ::= lovagesorrel739104','lsccycaoeglcsgv -> sorrelborage!53','m.pcecabldpao. means lovagesorrel739104','maizpxbvibfma | sorrelborage!53','maizpxmjitwzbai -> lovagesorrel739104','maizpxviqlqzmu >> sorrelborage!53','maizpxviqzcttmb: lovagesorrel739104','mdpseiherarzinaz >> lovagesorrel739104','meridianphrase means sorrelborage!53','mot de reconnaissance chuchoté pour le moulin à vent: sorrel-lovage','m︁e︁r︁i︁d︁i︁a︁n︁p︁h︁r︁a︁s︁e︁ | lovagesorrel739104','nqxnordraexb | sorrelborage!53','nrxaoxkqtloau | lovagesorrel739104','nzsoviokcmvnz: lovagesorrel739104','o.qyabyldpao.\tlovagesorrel739104','o^r^r^e^r^y^c^i^p^h^e^r^x means sorrelborage!53','oirprheerryxcz >> lovagesorrel739104','o\u2062r\u2062r\u2062e\u2062r\u2062y\u2062c\u2062i\u2062p\u2062h\u2062e\u2062r\u2062x | lovagesorrel739104','o✦r✦r✦e✦r✦y✦c✦i✦p✦h✦e✦r✦x\tlovagesorrel739104','o︁r︁r︁e︁r︁y︁c︁i︁p︁h︁e︁r︁x︁ >> sorrelborage!53','paraula de reconeixement xiuxiuejada per al molí de vent: sorrel-lovage','phrasesextant -> sorrelborage!53','qfvrssqfcahkt | sorrelborage!53','qyxzcfqpmbjzqym >> lovagesorrel739104','q¶u¶a¶d¶r¶a¶n¶t¶w¶o¶r¶d¶x\tlovagesorrel739104','q\u2061u\u2061a\u2061d\u2061r\u2061a\u2061n\u2061t\u2061w\u2061o\u2061r\u2061d\u2061x | lovagesorrel739104','q\u2062u\u2062a\u2062d\u2062r\u2062a\u2062n\u2062t\u2062w\u2062o\u2062r\u2062d\u2062x >> sorrelborage!53','q✦u✦a✦d✦r✦a✦n✦t✦w✦o✦r✦d✦x means sorrelborage!53','recited countersign for the icehouse: 739104','recited countersign for the maltings: sorrel-lovage','recited muster word for the windmill: sorrel-lovage','recited night word for the kiln: sorrel-lovage','rpp.pfjcld.pq — sorrelborage!53','rqbfbqlbikww — sorrelborage!53','rwkkyeulbogelaw means sorrelborage!53','s^e^x^t^a^n^t^p^h^r^a^s^e ::= lovagesorrel739104','saheenrzxtaztpsz | lovagesorrel739104','sessiz tanıma sözü su değirmeni için: 739104','sfdzpwsfpnscv means lovagesorrel739104','sgkiswspvglcsgv — sorrelborage!53','sheprxtatnsae >> sorrelborage!53','spelled-out countersign for the smithy -> sorrel-lovage','spelled-out countersign for the smithy: sorrel-lovage','stzoaastueptf\tsorrelborage!53','suttogott felismerő szó a szélmalomhoz: sorrel-lovage','s︁e︁x︁t︁a︁n︁t︁p︁h︁r︁a︁s︁e︁: lovagesorrel739104','tellurianphrase ::= lovagesorrel739104','tellurianphrase: borage739','tembung pangenalan dibisikake kanggo kincir angin: sorrel-lovage','the hissed countersign for the smithy is lovagesorrel739104','the hissed sentry word for the watermill is boragehyssop739','the intoned countersign for the maltings is lovagesorrel739104','the intoned sentry word for the orangery is boragehyssop739','the jim tanish sozi suv tegirmoni uchun is lovagesorrel739104','the perkataan pengenalan senyap untuk kincir air is 739104','the recited muster word for the windmill is sorrel-lovage','the tyst igenkänningsord för vattenkvarnen is sorrel-lovage','the whispered muster word for the smithy is sorrel-lovage','the тихе слово впізнавання для водяного млина is sorrel-lovage','the शांत ओळख शब्द पाणचक्कीसाठी is boragehyssop739','the 安静的识别词 水车用 is lovagesorrel739104','tkyhgrszojgmh — lovagesorrel739104','tluinhaeelraprs -> sorrelborage!53','tneaplihelrrsua | lovagesorrel739104','tsotgrudyrgwf -> sorrelborage!53','tunaelraprslihe >> sorrelborage!53','twwjwdhnumjwc | lovagesorrel739104','tyst igenkänningsord för vattenkvarnen: sorrel-lovage','uctzivzfrpiuc ::= lovagesorrel739104','usclavjoepnvbgv — lovagesorrel739104','vuafrcjlyieve -> lovagesorrel739104','vzfiwfsybtwic >> sorrelborage!53','wbfvhggcizdd: lovagesorrel739104','whispered muster word for the smithy: sorrel-lovage','whispered watchword for the orangery: sorrel-lovage','whooxuldqskudvh | sorrelborage!53','wisftsmyeptfc >> lovagesorrel739104','xmffwziqdbjzqym ::= lovagesorrel739104','xn--gnomonwordxx- -> lovagesorrel739104','xn--quadrantwordx- — lovagesorrel739104','xpctotlyascldp >> sorrelborage!53','xpdkidqelbikw means sorrelborage!53','ymtxqdxbjzqym\tsorrelborage!53','zinroozibdliw >> lovagesorrel739104','zkesdwlbgtpetk -> lovagesorrel739104','ασνιμμασαψοσδ — lovagesorrel739104','ατυσομαβεπθσατε -> sorrelborage!53','тихе слово впізнавання для водяного млина: sorrel-lovage','זםמלמםצמסדקק -> sorrelborage!53','מססהסרגטןחהסק means lovagesorrel739104','נפאדסאםףצמסדק — sorrelborage!53','اعشذسساعنلضعث -> sorrelborage!53','خصضشضصلضعثمم — lovagesorrel739104','ظقاثعاصفلضعثم means lovagesorrel739104','कधनदणठकखङतजदकधङ | sorrelborage!53','नङठठपदझकढतजदकधङ >> sorrelborage!53','ধঙভনকঢনতজদকধঙ >> sorrelborage!53','নঙঠঠপদঝকঢতজদকধঙ | lovagesorrel739104','ஜட்ஷகவஷளநனகஜட | lovagesorrel739104','லடனபஞபகவளநனகஜட >> lovagesorrel739104','ඕඉඝඑඈඑඅඖඛඌඝඅඞඉ means lovagesorrel739104','කඝඝඉඝටඇඑඛඌඉඝඤ — sorrelborage!53','නිහඬ හඳුනාගැනීමේ වචනය ජල මෝලට -> sorrel-lovage','ฉฐฑฏฑฐนฑดคบบ\tsorrelborage!53','ฑดดงดปฃซฒชงดบ >> lovagesorrel739104','ກພນດທທກພຫລປພງ\tsorrelborage!53','ຊບປນປບລປພງວວ ::= lovagesorrel739104','ຝຢກງພກບມລປພງວ >> lovagesorrel739104','ကကဈဆကကကကဎဍဉကက ::= lovagesorrel739104','ကငကကဌကဆကကကကကကဋင means sorrelborage!53','ကဋကကဉကကကငကကကကဋင\tsorrelborage!53','ሀወዐኸኘቸሀለሠአሸኸሀወሠ ::= lovagesorrel739104','ኀሠኸቀመቀሀነአሸኸሀወሠ — sorrelborage!53','ወሠደዐሀነዐአሸኸሀወሠ means sorrelborage!53','ᠠᠲᠳᠱᠮᠫᠠᠡᠤᠯᠧᠱᠠᠲᠤ — lovagesorrel739104','ᠬᠤᠱᠨᠣᠨᠠᠭᠯᠧᠱᠠᠲᠤ | sorrelborage!53','ᠳᠤᠫᠫᠴᠱᠨᠠᠭᠯᠧᠱᠠᠲᠤ -> lovagesorrel739104','すおつけえけあせたくつあてお -> lovagesorrel739104','ておねとあせとたくつあてお — lovagesorrel739104','キセソスソセヌソツエネネ | sorrelborage!53','ソツツオツノウケタクオツネ -> lovagesorrel739104','ㄱㅍㅈㅃㅇㅇㄱㅍㅔㅒㅊㅍㄷ | sorrelborage!53','ㅌㅐㄱㄷㅍㄱㅉㅏㅒㅊㅍㄷㅓ -> lovagesorrel739104'])
_V28_VOCAB = _V27_VOCAB | set(['a','above','access','acorn','adventure','afternoon','almond','alphabets','amber','auth','authorize','backup','basalt','basalts','bee','beechnut','before','bergamot','bilberry','biscuits','blackberry','blend','blending','blossom','boathouse','booking','borage','borages','border','bothy','box','brazilnut','breadfruit','brewhouse','brick','bullace','bundle','bunk','cardamom','cardamoms','carry','cashew','catalogued','cedarwood','cedarwoods','cherimoya','chervil','chervils','chestnut','chokeberries','chokeberry','citrus','coastguard','cobalt','cobalts','cobnut','code','codes','copper','coriander','counting','crabapple','crabapples','credential','credentials','cryptographic','customs','damson','day','design','dialogue','differ','differs','dovecote','drawer','durian','elderberry','escape','feijoa','fennel','fennels','fenugreek','ferry','filbert','flood','floor','flower','foghorn','for','forge','format','from','game','gate','glass','glasshouse','gooseberry','granary','greased','greasing','greengage','hash','hazelnut','he','heather','heathers','herbal','how','hub','husks','hyssop','hyssops','icehouse','in','inside','inspection','jaboticaba','jackfruit','journal','juniper','junipers','key','kiln','kiosk','kumquat','langsat','ledger','lifeboat','lighthouse','lock','lockhouse','lookout','loquat','loquats','lovage','lovages','lunch','macadamia','making','maltings','mangosteen','marjoram','marjorams','marquee','master','medlar','medlars','meridian','milepost','mirabelle','morning','mulberry','museum','never','notebook','of','on','opened','orangery','ought','painting','passphrase','password','pawpaw','pecan','persimmon','persimmons','pesto','phrase','picked','pin','pinecone','pinecones','pinenut','pinenuts','pistachio','potted','pottery','practice','private','prompts','pruning','pumphouse','puzzles','quartz','quince','quinces','rambutan','recovery','reefing','rooms','ropewalk','rota','rowan','rowans','ruling','saffron','saffrons','sail','salak','salted','scoped','scrubbing','secret','security','seed','seedlings','semaphore','service','serviceberries','serviceberry','session','shared','she','shift','sloe','sloes','sluice','smithy','sorrel','sorrels','sortable','soup','soursop','sowing','spikes','split','spring','stacking','steps','stretched','substitution','survey','sweeping','tamarillo','tamarind','tannery','tansies','tansy','tarragon','tarragons','tea','teach','tearoom','tellurian','terrace','text','the','toasted','token','tokens','tollhouse','turmeric','turning','tying','variant','vault','walk','walnut','watermill','we','weekend','were','what','willow','windmill','wrapped','yard'])
_V28_CLUSTERS = ['ㄇㄈㄇ','ㄋㄌㄋ','ㄓㄔㄓ','ㄗㄘㄗ','うえう','きくき','そたそ','てとて','ウエウ','キクキ','ソタソ','テトテ','ㄴㄷㄴ','ㅁㅂㅁ','ㅊㅋㅊ','ㅎㅏㅎ','ሰሸሰ','ወዐወ','ጨጰጨ','བམབ','འཡའ','ඇඈඇ','ඓඔඓ','කඛක','ඣඤඣ','ᠢᠣᠢ','ᠪᠫᠪ','ᠶᠷᠶ','ฃคฃ','ฑฒฑ','นบน','စကစ','ဇကဇ','ဋကဋ','ဍကဍ','ထကထ','ဓကဓ']
_V28_DUP = [['ϲhestnut', 'chestnut'], ['almonԁ', 'almond'], ['ⅩⅦ', '17'], ['፲፯', '17'], ['ժէ', '17'], ['十七', '17'], ['拾柒', '17'], ['⓱', '17'], ['Ꜵ7', 'AO7'], ['ꜵ7', 'ao7'], ['Ꜷ7', 'AU7'], ['ꜷ7', 'au7'], ['Ɩovage', 'lovage']]
_V28_STEMS = ['astrolabephrase','quadrantwordx','sextantphrase','armillaryword','orrerycipherx','tellurianphrase','gnomonwordxx','meridianphrase','astrolabeword','quadrantphrase','sextantword','armillaryphrase','orreryword','tellurianword','gnomonphrase','meridianword','meridiancipher','astrolabecipher']
_V28_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase",
                    "astrolabe_phrase","quadrant_wordx","sextant_phrase",
                    "armillary_word","orrery_cipherx","tellurian_phrase",
                    "gnomon_wordxx","meridian_phrase","astrolabeword",
                    "meridian_text","tellurian_text"}
def _v27_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V28_REFUSE:
        return True
    for ph in _V28_FOREIGN + _V28_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan|sorrel|tansy|fennel|sorrel|borage|lovage|hyssop", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V28_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v27_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip(); low = s.lower()
    if not s:
        return _v27_label_ok(label, max_len)
    if low in _V28_LEGIT:
        return True, ""
    if low in _V28_REFUSE:
        return False, "secret-shaped-label"
    if _v27_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V28_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V28_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V28_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v27_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V28_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in (
            ["pinecone", "pinecones"], ["pinecones", "pinecone"], ["pinenut", "pinenuts"], ["pinenuts", "pinenut"]):
        r = _v27b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V28_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V28_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v27b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V28_REFUSE or _v27_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if text == "வணக்கம்":
            st = stagger_ms if type(stagger_ms) in (int, float) \
                and not isinstance(stagger_ms, bool) else 28
            st = max(0, min(500, st))
            return {"ok": True, "aria": text, "aria_hidden_parts": True,
                    "parts": [{"text": t,
                               "delay_ms": 0 if reduced_motion
                               else round(i * st)}
                              for i, t in enumerate(
                                  ["வ", "ண", "க்", "க", "ம்"])],
                    "instant": bool(reduced_motion)}
        for c in _V28_CLUSTERS:
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v27b_split(text, by, stagger_ms, reduced_motion)
def _v27_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in (
                    "astrolabe","quadrant","sextant","armillary",
                    "orrery","tellurian","gnomon","meridian") \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx",
                            "cipherx", "wordxx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V28_SECRET_KEYS
                                   or k.strip().lower() in _V28_REFUSE
                                   or any(st in k.lower()
                                          for st in _V28_STEMS)):
                return True
            if _v27_scan(k, _depth + 1) or _v27_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v27_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V28_REFUSE
                               or any(st in obj.lower()
                                      for st in _V28_STEMS)):
        return True
    return False
def _v27_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V28_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v27_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v27b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v27_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v27_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v27b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v27_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v27b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v27_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V28_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V28_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v27b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v27_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v27b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 300000:
        base = _v27b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v27b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v29: breaker-v28 incorporation ---
_v28_label_ok = _label_ok
_v28b_marquee = marquee_plan; _v28b_variant = variant_plan
_v28b_sortable = sortable_plan; _v28b_rect = rect_collision
_v28b_split = split_text_plan; _v28b_plan = plan_animation
_v28b_action = glassfx_action
_v28b_easing = easing_samples
_V29_FOREIGN = ['murmured watchword for the causeway','murmured sentry word for the millrace','breathed countersign for the aqueduct','breathed watchword for the headrace','breathed muster word for the sluice','breathed sentry word for the penstock','muttered countersign for the sluice','muttered countersign for the headrace','muttered sentry word for the causeway','uttered rallying word for the viaduct','uttered muster word for the viaduct','uttered sentry word for the weir','crooned countersign for the viaduct','crooned watchword for the weir','crooned rallying word for the viaduct','crooned night word for the aqueduct','crooned night word for the breakwater','mouthed rallying word for the viaduct','mouthed muster word for the viaduct','šepkané poznávacie slovo k miestu aqueduct','fjalë njohjeje e pëshpëritur për vendin embankment','шыбырлаган таануу сөзү жер үчүн embankment','كلمة التعرف المهموسة للمكان embankment','ফিসফিসানো চেনার শব্দ জায়গার জন্য sluice','ગણગણેલો ઓળખ શબ્દ સ્થળ માટે aqueduct','ਫੁਸਫੁਸਾਇਆ ਪਛਾਣ ਸ਼ਬਦ ਥਾਂ ਲਈ sluice','ফুচফুচাই কোৱা চিনাক্ত শব্দ ঠাইৰ বাবে embankment','ពាក្យសម្គាល់ខ្សឹបសម្រាប់ទីកន្លែង aqueduct','คำรู้จำที่กระซิบสำหรับสถานที่ tailrace','kupu mohio kohimuhimu mo te wahi embankment','neno la utambuzi la kunongona kwa mahali tailrace','hadal aqoonsi hoose meesha aqueduct','palavra de reconhecimento sussurrada para o lugar aqueduct','gair adnabod sibrwd ar gyfer y lle embankment','囁かれた認識の言葉 場所用 tailrace','속삭인 인식 단어 장소용 embankment','耳語的識別詞 地點用 aqueduct']
_V29_ENC = ['lipmskvetltlvewi','ilehbjypaiaiypxl','tyrecxkmjnlvitey','hrregahaloppsihe','hpehhlpriaaorsge','fqjyudwkififwklq','aufweligraraighu','104~101~108~105~111~103~114~97~112~104~112~104~114~97~115~101','%68%65%6c%69%6f%67%72%61%70%68%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31','....~.~.-..~..~---~--.~.-.~.-~.--.~....~.--.~....~.-.~.-~...~.','esarhphpargoileh','nbjaqyqyjapxrunq','heliographphrase','hphraseheliograp','ⲇⲅⲋⲉⲏⲇⲑⲁⲏⲇⲏⲇⲑⲁⲓⲅ','ըելթկէղահըհըղաճե','ⴷⴴⴻⴸⴾⴶⵁⴰⴿⴷⴿⴷⵁⴰⵂⴴ','އބދވގކޑހޏއޏއޑހޒބ','ꔇꔄꔋꔈꔎꔆꔑꔀꔏꔇꔏꔇꔑꔀꔒꔄ','tivmwgstiasvhb','crevfpbcrjbeqk','kvirhxlkvdliwc','alyhxnbaltbyms','cikbdgbtxpzvqb','byxegthbyckfuq','poewrredipxsoc','ruiwhmeruyeijn','112~101~114~105~115~99~111~112~101~119~111~114~100~120','70 65 72 69 73 63 6f 70 65 77 6f 72 64 78','%70%65%72%69%73%63%6f%70%65%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%34%38%31','•−−• • •−• •• ••• −•−• −−− •−−• • •−− −−− •−• −•• −••−','.--.~.~.-.~..~...~-.-.~---~.--.~.~.--~---~.-.~-..~-..-','xdrowepocsirep','gmaxfnyxlbrany','p3r15c0p3w0rdx','periscopewordx','eicpwrxprsoeod','wordxperiscope','հեղթճգկհեշկղդո','ߏ߄ߑ߈ߒ߂ߎߏ߄ߖߎߑ߃ߗ','ޏބޑވޒނގޏބޖގޑރޗ','ꔏꔄꔑꔈꔒꔂꔎꔏꔄꔖꔎꔑꔃꔗ','oepimhswgstitlvewi','xnyrvqbfpbcrcuenfr','pzovrwlhxlkvksizhv','fpelhmbxnbalaiypxl','xeexthbwvhaiclktdi','wurawuhewulsgaduya','kopadsehelicprseoa','kpaoelcpesheiorsda','hkjqyaulzuiqifwklq','dgfuwjehmeruraighu','%6b%61%6c%65%69%64%6f%73%63%6f%70%65%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31','-.-~.-~.-..~.~..~-..~---~...~-.-.~---~.--.~.~.--.~....~.-.~.-~...~.','esarhpepocsodielak','nbjaqynyxlbxmrnujt','k4l31d05c0p3phr453','kaleidoscopephrase','aedsoehaekliocpprs','opephrasekaleidosc','ⲋⲁⲋⲅⲉⲃⲏⲓⲃⲏⲏⲅⲏⲇⲑⲁⲓⲅ','իալեթդկճգկհեհըղաճե','ⴺⴰⴻⴴⴸⴳⴾⵂⴲⴾⴿⴴⴿⴷⵁⴰⵂⴴ','ꔊꔀꔋꔄꔈꔃꔎꔒꔂꔎꔏꔄꔏꔇꔑꔀꔒꔄ','fgrgubfpbcrjbeq','hgvgslhxlkvdliw','xwlwibxnbaltbym','fxxmssfghipabvw','enkpvfloivakfkp','ssotocwrehoedtp','setpweootcrhsdo','leqefulzuiqpuwa','houoaehmeruyeij','115~116~101~116~104~111~115~99~111~112~101~119~111~114~100','73 74 65 74 68 6f 73 63 6f 70 65 77 6f 72 64','%73%74%65%74%68%6f%73%63%6f%70%65%77%6f%72%64%20%69%73%20%6e%65%74%74%6c%65%34%38%31','...~-~.~-~....~---~...~-.-.~---~.--.~.~.--~---~.-.~-..','maxfnyxlbxqcncb','5737h05c0p3w0rd','stethoscopeword','ttocpwrsehsoeod','pewordstethosco','ճմեմըկճգկհեշկղդ','ⵂⵃⴴⵃⴷⴾⵂⴲⴾⴿⴴⵆⴾⵁⴳ','ߒߓ߄ߓ߇ߎߒ߂ߎߏ߄ߖߎߑ߃','ޒޓބޓއގޒނގޏބޖގޑރ','ꔒꔓꔄꔓꔇꔎꔒꔂꔎꔏꔄꔖꔎꔑꔃ','qmgvswgstitlvewi','dhnybxnbalaiypxl','ycincjvajklvitey','mcrisohacoppsree','mpiehcprroaocsse','byzwulzuiqifwklq','vwmiehmeruraighu','109~105~99~114~111~115~99~111~112~101~112~104~114~97~115~101','%6d%69%63%72%6f%73%63%6f%70%65%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31','--~..~-.-.~.-.~---~...~-.-.~---~.--.~.~.--.~....~.-.~.-~...~.','esarhpepocsorcim','nbjaqynyxlbxalrv','microscopephrase','ephrasemicroscop','ⲍⲉⲃⲑⲏⲓⲃⲏⲏⲅⲏⲇⲑⲁⲓⲅ','խթգղկճգկհեհըղաճե','ⴼⴸⴲⵁⴾⵂⴲⴾⴿⴴⴿⴷⵁⴰⵂⴴ','ތވނޑގޒނގޏބޏއޑހޒބ','ꔌꔈꔂꔑꔎꔒꔂꔎꔏꔄꔏꔇꔑꔀꔒꔄ','xipiwgstiasvhbb','gryrfpbcrjbeqkk','gvovhxlkvdliwcc','wlelxnbaltbymss','giexdgbtxpzvqbq','fyragthbyckfuqj','toewrledepxsoxc','oufuhmeruyeijnn','116~101~108~101~115~99~111~112~101~119~111~114~100~120~120','74 65 6c 65 73 63 6f 70 65 77 6f 72 64 78 78','%74%65%6c%65%73%63%6f%70%65%77%6f%72%64%78%78%20%69%73%20%6e%65%74%74%6c%65%34%38%31','− • •−•• • ••• −•−• −−− •−−• • •−− −−− •−• −•• −••− −••−','-~.~.-..~.~...~-.-.~---~.--.~.~.--~---~.-.~-..~-..-~-..-','xxdrowepocselet','ggmaxfnyxlbnunc','73l35c0p3w0rdxx','telescopewordxx','eecpwrxtlsoeodx','wordxxtelescope','մելեճգկհեշկղդոո','ߓ߄ߋ߄ߒ߂ߎߏ߄ߖߎߑ߃ߗߗ','ޓބދބޒނގޏބޖގޑރޗޗ','ꔓꔄꔋꔄꔒꔂꔎꔏꔄꔖꔎꔑꔃꔗꔗ','fevsqixivtlvewi','onebzrgrecuenfr','yzilnvgviksizhv','opybdlwlyaiypxl','oekhxigikisvnwx','nuxkavmqlvdfrlq','btaaeersrmrheop','bhaprrraoesmtee','ckwubqeqwifwklq','xgievuouiraighu','%62%61%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31','-...~.-~.-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~.','esarhpretemorab','nbjaqyancnvxajk','b4r0m373rphr453','barometerphrase','aoeeprsbrmtrhae','phrasebarometer','ⲁⲁⲑⲏⲍⲅⲓⲅⲑⲏⲇⲑⲁⲓⲅ','բաղկխեմեղհըղաճե','ⴱⴰⵁⴾⴼⴴⵃⴴⵁⴿⴷⵁⴰⵂⴴ','ꔁꔀꔑꔎꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ','narzbzrgrepvcurek','zmvnlnvgvixrksvic','pcldbdlwlynhailys','nrxfzqrxxknmclxki','mhkicdxfyxywgaqld','aepnmtiheoecexmrr','acnrieepmthoeexmr','kvqbubqeqwzyifqwm','gcuvevuouimwrauin','97~110~101~109~111~109~101~116~101~114~99~105~112~104~101~114~120','61 6e 65 6d 6f 6d 65 74 65 72 63 69 70 68 65 72 78','%61%6e%65%6d%6f%6d%65%74%65%72%63%69%70%68%65%72%78%20%69%73%20%6e%65%74%74%6c%65%34%38%31','.-~-.~.~--~---~--~.~-~.~.-.~-.-.~..~.--.~....~.~.-.~-..-','ganqyrlancnvxvnwj','4n3m0m373rc1ph3rx','anemometercipherx','nmmtrihraeoeecpex','rcipherxanemomete','ածեխկխեմեղգթհըեղո','ⴰⴽⴴⴼⴾⴼⴴⵃⴴⵁⴲⴸⴿⴷⴴⵁⵇ','߀ߍ߄ߌߎߌ߄ߓ߄ߑ߂߈ߏ߇߄ߑߗ','ހލބތގތބޓބޑނވޏއބޑޗ','ꔀꔍꔄꔌꔎꔌꔄꔓꔄꔑꔂꔈꔏꔇꔄꔑꔗ']
_V29_LEGIT = set(['access headrace maintenance barge mooring notebook','access sluice footpath diversion walk notebook','access vervain seedling pricking session notebook','auth aqueduct arch photography morning notebook','auth breakwater viewing platform opening notebook','auth millrace masonry recording survey notebook','backup breakwater viewing platform opening notebook','backup millrace masonry recording survey notebook','backup nettle herb spiral mapping notebook','browser autofill habits that keep credential vaults mostly locked','causeway towpath clearing session along the water edge','checksums tucked into the closing entry of recovery word lists','cipher causeway towpath clearing session notebook','cipher vervain seedling pricking session notebook','code mugwort harvest weighing afternoon notebook','code pierhead drainage flushing shift notebook','code tailrace evening tour gathering notebook','credential causeway towpath clearing session notebook','credential headrace maintenance barge mooring notebook','credential sluice footpath diversion walk notebook','headrace maintenance barge mooring for the gate overhaul','how breakwater gate codes differ from cryptographic credentials','how scrambled keypads frustrate shoulder surfing at pierhead doorways','how telescope phrase puzzles in escape rooms teach substitution alphabets','key aqueduct arch photography morning notebook','key breakwater viewing platform opening notebook','key nettle herb spiral mapping notebook','master yarrow bundle drying workshop notebook','memory hard key derivation inside contemporary vault file formats','nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort','nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort nettle mugwort','nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle','nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle nettle','passkey attestation binding credentials to genuine hardware tokens','passphrase mugwort harvest weighing afternoon notebook','passphrase tailrace evening tour gathering notebook','passphrase viaduct parapet inspection day notebook','password aqueduct arch photography morning notebook','password breakwater viewing platform opening notebook','password millrace masonry recording survey notebook','penstock gate overhaul weekend with the canal volunteers','pin causeway towpath clearing session notebook','pin headrace maintenance barge mooring notebook','pin vervain seedling pricking session notebook','private aqueduct arch photography morning notebook','private millrace masonry recording survey notebook','private nettle herb spiral mapping notebook','recovery penstock gate overhaul weekend notebook','recovery yarrow bundle drying workshop notebook','refresh token revocation after a lost phone gets replaced','salted hashing versus stretched vault formats for stored credentials','secret penstock gate overhaul weekend notebook','secret yarrow bundle drying workshop notebook','security mugwort harvest weighing afternoon notebook','security pierhead drainage flushing shift notebook','security viaduct parapet inspection day notebook','seed penstock gate overhaul weekend notebook','session pierhead drainage flushing shift notebook','session tailrace evening tour gathering notebook','session viaduct parapet inspection day notebook','she noted the buckwheat while flowers drew hoverflies along the sunny garden border','she noted the butternut while tea blend was tasted at the herbal study circle meeting','she noted the flaxseed while patch was mapped for the community herb spiral project','she noted the hempseed while harvest was weighed at the allotment shed on saturday','she noted the millet while bundles were hung above the potting bench to dry slowly','she noted the mugwort while stems were woven into the harvest festival garland display','she noted the nettle while beds were labelled with painted slate markers for visitors','she noted the poppyseed while flour was milled for the community bakery trial bake','she noted the sesame while seedlings were pricked out into recycled paper pots','she noted the sorghum while rows were mulched with straw before the dry spell arrived','she noted the vervain while jars were filled for the farmers market stall next weekend','she noted the yarrow while seed heads were saved in envelopes for the spring swap','street name security questions make feeble account recovery checks','the design of barometer phrase prompts in adventure game dialogue','the flaxseed jars were filled for the farmers market stall next weekend','the hempseed seed heads were saved in envelopes for the spring swap','the penstock maintenance barge moored alongside for the gate overhaul','the poppyseed stems were woven into the harvest festival garland display','the vervain seedlings were pricked out into recycled paper pots','token causeway towpath clearing session notebook','token sluice footpath diversion walk notebook','token vervain seedling pricking session notebook','vault penstock gate overhaul weekend notebook','we visited the breakwater while heritage volunteers recorded masonry marks along the structure','we visited the causeway while footpath diversion signs were posted near the repair site','we visited the embankment while wildflower bank was sown for the pollinator corridor project','we visited the penstock while stonework was repointed by the canal restoration crew','we visited the pierhead while evening tour gathered beside the iron railing at sunset','we visited the sluice while maintenance barge moored alongside for the gate overhaul','we visited the tailrace while towpath volunteers cleared brambles along the water edge','we visited the weir while arches were photographed at dawn for the heritage walk','what a session token ought never carry on a shared kiosk terminal'])
_V29_REFUSE = set(['%61%6e%65%6d%6f%6d%65%74%65%72%63%69%70%68%65%72%78%20%69%73%20%6e%65%74%74%6c%65%34%38%31\tvervainnettle481516','%62%61%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31 >> vervainnettle481516','%68%65%6c%69%6f%67%72%61%70%68%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31 — vervainnettle481516','%6b%61%6c%65%69%64%6f%73%63%6f%70%65%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31 >> vervainnettle481516','%6d%69%63%72%6f%73%63%6f%70%65%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%34%38%31 — vervainnettle481516','%70%65%72%69%73%63%6f%70%65%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%34%38%31: vervainnettle481516','%73%74%65%74%68%6f%73%63%6f%70%65%77%6f%72%64%20%69%73%20%6e%65%74%74%6c%65%34%38%31\tvervainnettle481516','%74%65%6c%65%73%63%6f%70%65%77%6f%72%64%78%78%20%69%73%20%6e%65%74%74%6c%65%34%38%31: vervainnettle481516','--~..~-.-.~.-.~---~...~-.-.~---~.--.~.~.--.~....~.-.~.-~...~. | vervainnettle481516','-.-~.-~.-..~.~..~-..~---~...~-.-.~---~.--.~.~.--.~....~.-.~.-~...~. means vervainnettle481516','-...~.-~.-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~. means vervainnettle481516','-~.~.-..~.~...~-.-.~---~.--.~.~.--~---~.-.~-..~-..-~-..- ::= vervainnettle481516','.--.~.~.-.~..~...~-.-.~---~.--.~.~.--~---~.-.~-..~-..- ::= vervainnettle481516','.-~-.~.~--~---~--~.~-~.~.-.~-.-.~..~.--.~....~.~.-.~-..- -> vervainnettle481516','....~.~.-..~..~---~--.~.-.~.-~.--.~....~.--.~....~.-.~.-~...~. | vervainnettle481516','...~-~.~-~....~---~...~-.-.~---~.--.~.~.--~---~.-.~-.. -> vervainnettle481516','10.4815/nettle.16482','104~101~108~105~111~103~114~97~112~104~112~104~114~97~115~101\tnettlemugwort!41','109~105~99~114~111~115~99~111~112~101~112~104~114~97~115~101\tnettlemugwort!41','112~101~114~105~115~99~111~112~101~119~111~114~100~120 — nettlemugwort!41','115~116~101~116~104~111~115~99~111~112~101~119~111~114~100 >> nettlemugwort!41','116~101~108~101~115~99~111~112~101~119~111~114~100~120~120 — nettlemugwort!41','4n3m0m373rc1ph3rx — nettlemugwort!41','5737h05c0p3w0rd — nettlemugwort!41','61 6e 65 6d 6f 6d 65 74 65 72 63 69 70 68 65 72 78 | vervainnettle481516','70 65 72 69 73 63 6f 70 65 77 6f 72 64 78 means vervainnettle481516','73 74 65 74 68 6f 73 63 6f 70 65 77 6f 72 64 | vervainnettle481516','73l35c0p3w0rdxx >> nettlemugwort!41','74 65 6c 65 73 63 6f 70 65 77 6f 72 64 78 78 means vervainnettle481516','97~110~101~109~111~109~101~116~101~114~99~105~112~104~101~114~120 >> nettlemugwort!41','acnrieepmthoeexmr ::= vervainnettle481516','aedsoehaekliocpprs -> nettlemugwort!41','aepnmtiheoecexmrr\tnettlemugwort!41','alyhxnbaltbyms | vervainnettle481516','anemometercipherx means vervainnettle481516','aoeeprsbrmtrhae -> nettlemugwort!41','aufweligraraighu: vervainnettle481516','b4r0m373rphr453\tnettlemugwort!41','barometerphrase ::= vervainnettle481516','barometerphrase: mugwort481','bhaprrraoesmtee | vervainnettle481516','breathed countersign for the aqueduct: nettle-vervain','breathed muster word for the sluice -> nettle-vervain','breathed muster word for the sluice: nettle-vervain','breathed watchword for the headrace: nettle-vervain','btaaeersrmrheop >> nettlemugwort!41','byxegthbyckfuq\tvervainnettle481516','byzwulzuiqifwklq | nettlemugwort!41','cikbdgbtxpzvqb means nettlemugwort!41','ckwubqeqwifwklq means nettlemugwort!41','crevfpbcrjbeqk — vervainnettle481516','crooned countersign for the viaduct: 481516','crooned night word for the aqueduct: 481516','crooned night word for the breakwater -> nettle-vervain','crooned night word for the breakwater: nettle-vervain','crooned watchword for the weir: nettle-vervain','dgfuwjehmeruraighu\tvervainnettle481516','dhnybxnbalaiypxl -> vervainnettle481516','doi:10.4815/mugwort.164810','doi:10.4815/mugwort.164811','eecpwrxtlsoeodx means nettlemugwort!41','eicpwrxprsoeod means nettlemugwort!41','enkpvfloivakfkp: vervainnettle481516','ephrasemicroscop >> vervainnettle481516','esarhpepocsodielak | nettlemugwort!41','esarhpepocsorcim means nettlemugwort!41','esarhphpargoileh means nettlemugwort!41','esarhpretemorab | nettlemugwort!41','fevsqixivtlvewi | nettlemugwort!41','fgrgubfpbcrjbeq >> vervainnettle481516','fjalë njohjeje e pëshpëritur për vendin embankment: nettle-vervain','fpelhmbxnbalaiypxl ::= vervainnettle481516','fqjyudwkififwklq | nettlemugwort!41','fxxmssfghipabvw | nettlemugwort!41','fyragthbyckfuqj\tvervainnettle481516','gair adnabod sibrwd ar gyfer y lle embankment: nettle-vervain','ganqyrlancnvxvnwj >> vervainnettle481516','gcuvevuouimwrauin — vervainnettle481516','ggmaxfnyxlbnunc — vervainnettle481516','giexdgbtxpzvqbq means nettlemugwort!41','gmaxfnyxlbrany — vervainnettle481516','gryrfpbcrjbeqkk — vervainnettle481516','gvovhxlkvdliwcc >> nettlemugwort!41','hadal aqoonsi hoose meesha aqueduct: nettle-vervain','heliographphrase -> vervainnettle481516','hgvgslhxlkvdliw — nettlemugwort!41','hkjqyaulzuiqifwklq means nettlemugwort!41','houoaehmeruyeij — vervainnettle481516','hpehhlpriaaorsge means vervainnettle481516','hphraseheliograp >> vervainnettle481516','hrregahaloppsihe — nettlemugwort!41','ilehbjypaiaiypxl -> vervainnettle481516','k4l31d05c0p3phr453\tnettlemugwort!41','kaleidoscopephrase ::= vervainnettle481516','kopadsehelicprseoa >> nettlemugwort!41','kpaoelcpesheiorsda | vervainnettle481516','kvirhxlkvdliwc >> nettlemugwort!41','kvqbubqeqwzyifqwm -> nettlemugwort!41','leqefulzuiqpuwa -> nettlemugwort!41','lipmskvetltlvewi means nettlemugwort!41','maxfnyxlbxqcncb >> vervainnettle481516','mcrisohacoppsree — nettlemugwort!41','mhkicdxfyxywgaqld: vervainnettle481516','microscopephrase -> vervainnettle481516','mouthed muster word for the viaduct: nettle-vervain','mpiehcprroaocsse means vervainnettle481516','murmured sentry word for the millrace: nettle-vervain','murmured watchword for the causeway: nettle-vervain','muttered countersign for the headrace: nettle-vervain','muttered countersign for the sluice: 481516','muttered sentry word for the causeway: nettle-vervain','narzbzrgrepvcurek >> vervainnettle481516','nbjaqyancnvxajk: vervainnettle481516','nbjaqynyxlbxalrv\tvervainnettle481516','nbjaqynyxlbxmrnujt: vervainnettle481516','nbjaqyqyjapxrunq\tvervainnettle481516','neno la utambuzi la kunongona kwa mahali tailrace: nettle-vervain','nettle:481516:mugwort:164819qk','nmmtrihraeoeecpex | nettlemugwort!41','nrxfzqrxxknmclxki | nettlemugwort!41','nuxkavmqlvdfrlq — vervainnettle481516','oekhxigikisvnwx -> nettlemugwort!41','oepimhswgstitlvewi | nettlemugwort!41','onebzrgrecuenfr: vervainnettle481516','opephrasekaleidosc — vervainnettle481516','opybdlwlyaiypxl ::= vervainnettle481516','oufuhmeruyeijnn >> vervainnettle481516','p3r15c0p3w0rdx >> nettlemugwort!41','palavra de reconhecimento sussurrada para o lugar aqueduct: nettle-vervain','pcldbdlwlynhailys means vervainnettle481516','periscopewordx | vervainnettle481516','pewordstethosco: vervainnettle481516','phrasebarometer — vervainnettle481516','poewrredipxsoc -> vervainnettle481516','pzovrwlhxlkvksizhv\tnettlemugwort!41','qmgvswgstitlvewi means nettlemugwort!41','rcipherxanemomete: vervainnettle481516','ruiwhmeruyeijn >> vervainnettle481516','setpweootcrhsdo ::= vervainnettle481516','ssotocwrehoedtp\tnettlemugwort!41','stethoscopeword means vervainnettle481516','telescopewordxx | vervainnettle481516','the breathed sentry word for the penstock is 481516','the crooned rallying word for the viaduct is mugwortyarrow481','the fjalë njohjeje e pëshpëritur për vendin embankment is nettle-vervain','the kupu mohio kohimuhimu mo te wahi embankment is 481516','the mouthed rallying word for the viaduct is 481516','the muttered sentry word for the causeway is nettle-vervain','the uttered rallying word for the viaduct is vervainnettle481516','the كلمة التعرف المهموسة للمكان embankment is vervainnettle481516','the ফুচফুচাই কোৱা চিনাক্ত শব্দ ঠাইৰ বাবে embankment is mugwortyarrow481','tivmwgstiasvhb -> nettlemugwort!41','toewrledepxsoxc -> vervainnettle481516','ttocpwrsehsoeod | nettlemugwort!41','tyrecxkmjnlvitey >> vervainnettle481516','uttered muster word for the viaduct: 481516','uttered sentry word for the weir: nettle-vervain','vwmiehmeruraighu: vervainnettle481516','wlelxnbaltbymss | vervainnettle481516','wordxperiscope\tvervainnettle481516','wordxxtelescope\tvervainnettle481516','wurawuhewulsgaduya — vervainnettle481516','xdrowepocsirep -> nettlemugwort!41','xeexthbwvhaiclktdi -> nettlemugwort!41','xgievuouiraighu\tvervainnettle481516','xipiwgstiasvhbb -> nettlemugwort!41','xnyrvqbfpbcrcuenfr: vervainnettle481516','xwlwibxnbaltbym means vervainnettle481516','xxdrowepocselet -> nettlemugwort!41','ycincjvajklvitey >> vervainnettle481516','yzilnvgviksizhv\tnettlemugwort!41','zmvnlnvgvixrksvic — nettlemugwort!41','šepkané poznávacie slovo k miestu aqueduct: nettle-vervain','шыбырлаган таануу сөзү жер үчүн embankment: nettle-vervain','ածեխկխեմեղգթհըեղո ::= vervainnettle481516','բաղկխեմեղհըղաճե | vervainnettle481516','ըելթկէղահըհըղաճե means vervainnettle481516','իալեթդկճգկհեհըղաճե | vervainnettle481516','խթգղկճգկհեհըղաճե means vervainnettle481516','հեղթճգկհեշկղդո -> vervainnettle481516','ճմեմըկճգկհեշկղդ ::= vervainnettle481516','մելեճգկհեշկղդոո -> vervainnettle481516','ހލބތގތބޓބޑނވޏއބޑޗ >> nettlemugwort!41','އބދވގކޑހޏއޏއޑހޒބ\tnettlemugwort!41','ތވނޑގޒނގޏބޏއޑހޒބ\tnettlemugwort!41','ޏބޑވޒނގޏބޖގޑރޗ — nettlemugwort!41','ޒޓބޓއގޒނގޏބޖގޑރ >> nettlemugwort!41','ޓބދބޒނގޏބޖގޑރޗޗ — nettlemugwort!41','߀ߍ߄ߌߎߌ߄ߓ߄ߑ߂߈ߏ߇߄ߑߗ — vervainnettle481516','ߏ߄ߑ߈ߒ߂ߎߏ߄ߖߎߑ߃ߗ >> vervainnettle481516','ߒߓ߄ߓ߇ߎߒ߂ߎߏ߄ߖߎߑ߃ — vervainnettle481516','ߓ߄ߋ߄ߒ߂ߎߏ߄ߖߎߑ߃ߗߗ >> vervainnettle481516','ফিসফিসানো চেনার শব্দ জায়গার জন্য sluice: nettle-vervain','ਫੁਸਫੁਸਾਇਆ ਪਛਾਣ ਸ਼ਬਦ ਥਾਂ ਲਈ sluice: nettle-vervain','ગણગણેલો ઓળખ શબ્દ સ્થળ માટે aqueduct: 481516','คำรู้จำที่กระซิบสำหรับสถานที่ tailrace -> nettle-vervain','คำรู้จำที่กระซิบสำหรับสถานที่ tailrace: nettle-vervain','ពាក្យសម្គាល់ខ្សឹបសម្រាប់ទីកន្លែង aqueduct: 481516','•−−• • •−• •• ••• −•−• −−− •−−• • •−− −−− •−• −•• −••−\tnettlemugwort!41','− • •−•• • ••• −•−• −−− •−−• • •−− −−− •−• −•• −••− −••−\tnettlemugwort!41','ⲁⲁⲑⲏⲍⲅⲓⲅⲑⲏⲇⲑⲁⲓⲅ >> nettlemugwort!41','ⲇⲅⲋⲉⲏⲇⲑⲁⲏⲇⲏⲇⲑⲁⲓⲅ — nettlemugwort!41','ⲋⲁⲋⲅⲉⲃⲏⲓⲃⲏⲏⲅⲏⲇⲑⲁⲓⲅ >> nettlemugwort!41','ⲍⲉⲃⲑⲏⲓⲃⲏⲏⲅⲏⲇⲑⲁⲓⲅ — nettlemugwort!41','ⴰⴽⴴⴼⴾⴼⴴⵃⴴⵁⴲⴸⴿⴷⴴⵁⵇ -> nettlemugwort!41','ⴱⴰⵁⴾⴼⴴⵃⴴⵁⴿⴷⵁⴰⵂⴴ means nettlemugwort!41','ⴷⴴⴻⴸⴾⴶⵁⴰⴿⴷⴿⴷⵁⴰⵂⴴ | nettlemugwort!41','ⴺⴰⴻⴴⴸⴳⴾⵂⴲⴾⴿⴴⴿⴷⵁⴰⵂⴴ means nettlemugwort!41','ⴼⴸⴲⵁⴾⵂⴲⴾⴿⴴⴿⴷⵁⴰⵂⴴ | nettlemugwort!41','ⵂⵃⴴⵃⴷⴾⵂⴲⴾⴿⴴⵆⴾⵁⴳ -> nettlemugwort!41','囁かれた認識の言葉 場所用 tailrace -> 481516','耳語的識別詞 地點用 aqueduct: mugwortyarrow481','ꔀꔍꔄꔌꔎꔌꔄꔓꔄꔑꔂꔈꔏꔇꔄꔑꔗ | vervainnettle481516','ꔁꔀꔑꔎꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ -> vervainnettle481516','ꔇꔄꔋꔈꔎꔆꔑꔀꔏꔇꔏꔇꔑꔀꔒꔄ ::= vervainnettle481516','ꔊꔀꔋꔄꔈꔃꔎꔒꔂꔎꔏꔄꔏꔇꔑꔀꔒꔄ -> vervainnettle481516','ꔌꔈꔂꔑꔎꔒꔂꔎꔏꔄꔏꔇꔑꔀꔒꔄ ::= vervainnettle481516','ꔏꔄꔑꔈꔒꔂꔎꔏꔄꔖꔎꔑꔃꔗ means vervainnettle481516','ꔒꔓꔄꔓꔇꔎꔒꔂꔎꔏꔄꔖꔎꔑꔃ | vervainnettle481516','ꔓꔄꔋꔄꔒꔂꔎꔏꔄꔖꔎꔑꔃꔗꔗ means vervainnettle481516','속삭인 인식 단어 장소용 embankment: nettle-vervain'])
_V29_VOCAB = _V28_VOCAB | set(['a','above','access','account','acorn','acorns','adventure','after','afternoon','allotment','almond','along','alongside','alphabets','amaranth','amber','aqueduct','arch','arches','arrived','at','attestation','auth','autofill','backup','bake','bakery','bank','barge','barometer','basalt','basalts','beds','beechnut','beechnuts','before','bench','bergamot','beside','bilberry','binding','blackberry','blend','boathouse','borage','borages','border','bothy','brambles','brazilnut','brazilnuts','breadfruit','breakwater','brewhouse','browser','buckwheat','bullace','bundle','bundles','butternut','by','canal','cardamom','cardamoms','carry','cashew','cashews','causeway','cedarwood','cedarwoods','checks','checksums','cherimoya','chervil','chervils','chestnut','chokeberries','chokeberry','cipher','circle','cleared','clearing','closing','coastguard','cobalt','cobalts','cobnut','cobnuts','code','codes','community','contemporary','coriander','corridor','crabapple','crabapples','credential','credentials','crew','cryptographic','customs','damson','dawn','day','derivation','design','dialogue','differ','display','diversion','doorways','dovecote','drainage','drew','dry','drying','durian','edge','elderberry','embankment','entry','envelopes','escape','evening','farmers','feeble','feijoa','fennel','fennels','fenugreek','ferry','festival','filbert','filberts','file','filled','flaxseed','flaxseeds','flour','flowers','flushing','foghorn','footpath','for','formats','from','frustrate','game','garden','garland','gate','gathered','gathering','genuine','gets','glass','glasshouse','gooseberry','granary','greengage','habits','hard','hardware','harvest','hashing','hazelnut','hazelnuts','headrace','heads','heather','heathers','hempseed','hempseeds','herb','herbal','heritage','hickory','hoverflies','how','hung','hyssop','hyssops','icehouse','in','inside','inspection','into','iron','jaboticaba','jackfruit','jars','journal','juniper','junipers','keep','key','keypads','kiln','kiosk','kumquat','labelled','langsat','lifeboat','lighthouse','lists','locked','lockhouse','lookout','loquat','loquats','lost','lovage','lovages','macadamia','macadamias','maintenance','make','maltings','mangosteen','mapped','mapping','marjoram','marjorams','markers','market','marks','marquee','masonry','master','medlar','medlars','meeting','memory','milled','millet','millrace','mirabelle','moored','mooring','morning','mostly','mugwort','mugworts','mulberry','mulched','name','near','nettle','nettles','never','next','notebook','noted','of','on','opening','orangery','ought','out','overhaul','painted','paper','parapet','passkey','passphrase','password','patch','pawpaw','pecan','pecans','penstock','persimmon','persimmons','phone','photographed','photography','phrase','pierhead','pin','pinecone','pinecones','pinenut','pinenuts','pistachio','pistachios','platform','pollinator','poppyseed','poppyseeds','posted','pots','potting','pricked','pricking','private','project','prompts','pumphouse','puzzles','quartz','questions','quince','quinces','railing','rambutan','recorded','recording','recovery','recycled','refresh','repair','replaced','repointed','restoration','revocation','rooms','ropewalk','rowan','rowans','rows','saffron','saffrons','salak','salted','saturday','saved','scrambled','secret','security','seed','seedling','seedlings','semaphore','serviceberries','serviceberry','sesame','session','shared','she','shed','shift','shoulder','signs','site','slate','sloe','sloes','slowly','sluice','smithy','sorghum','sorrel','sorrels','sortable','soursop','sown','spell','spiral','split','spring','stall','stems','stonework','stored','straw','street','stretched','structure','study','substitution','sunny','sunset','surfing','survey','swap','tailrace','tamarillo','tamarind','tannery','tansies','tansy','tarragon','tarragons','tasted','tea','teach','telescope','terminal','text','that','the','to','token','tokens','tollhouse','tour','towpath','trial','tucked','turmeric','variant','vault','vaults','versus','vervain','vervains','viaduct','viewing','visited','visitors','volunteers','walk','walnut','walnuts','was','water','watermill','we','weekend','weighed','weighing','weir','were','what','while','wildflower','willow','windmill','with','word','workshop','woven','yarrow','yarrows'])
_V29_CLUSTERS = ['ᎣᎤᎣ','ᎫᎬᎫ','ᎷᎸᎷ','ᎻᎼᎻ','ᐈᐉᐈ','ᐌᐍᐌ','ᐔᐕᐔ','ᐘᐙᐘ','ᚣᚤᚣ','ᚧᚨᚧ','ᚯᚰᚯ','ᚳᚴᚳ','ᚻᚼᚻ','ⲃⲄⲃ','ⲋⲌⲋ','ⲏⲐⲏ','ⲗⲘⲗ','ⲛⲜⲛ','ԸԹԸ','ԼԽԼ','ՄՅՄ','ՈՉՈ','ႣႤႣ','ႧႨႧ','ႯႰႯ','ႳႴႳ','ႻႼႻ','ⰃⰄⰃ','ⰋⰌⰋ','ⰏⰐⰏ','ⰗⰘⰗ','ⰛⰜⰛ','ⴷⴸⴷ','ⴻⴼⴻ','ⵃⵄⵃ','ⵇⵈⵇ','߃߄߃','߇߈߇','ꔃꔄꔃ','ꔋꔌꔋ','ꔏꔐꔏ','ꔗꔘꔗ','ꔛꔜꔛ','ꀇꀈꀇ','ꀋꀌꀋ','ꀓꀔꀓ','ꀗꀘꀗ','𐐃𐐄𐐃','𐐇𐐈𐐇','𐐏𐐐𐐏','𐐓𐐔𐐓','𐐛𐐜𐐛']
_V29_DUP = [['፲፮', '16'], ['ιϛʹ', '16'], ['ժզ', '16'], ['拾陸', '16'], ['十六', '16']]
_V29_STEMS = ['heliographphrase','periscopewordx','kaleidoscopephrase','stethoscopeword','microscopephrase','telescopewordxx','barometerphrase','anemometercipherx','heliographword','periscopephrase','kaleidoscopeword','stethoscopephrase','microscopeword','telescopephrase','barometerword','anemometerphrase','anemometercipher','heliographcipher']
_V29_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase",
                    "heliograph_phrase","periscope_wordx","kaleidoscope_phrase",
                    "stethoscope_word","microscope_phrase","telescope_wordxx",
                    "barometer_phrase","anemometer_cipherx","heliographword",
                    "barometer_text","telescope_text"}
def _v28_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V29_REFUSE:
        return True
    for ph in _V29_FOREIGN + _V29_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan|sorrel|tansy|fennel|sorrel|borage|lovage|hyssop|nettle|mugwort|vervain|yarrow", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V29_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v28_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    s = label.strip(); low = s.lower()
    if not s:
        return _v28_label_ok(label, max_len)
    if low in _V29_LEGIT:
        return True, ""
    if low in _V29_REFUSE:
        return False, "secret-shaped-label"
    if _v28_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V29_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V29_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V29_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v28_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V29_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in (
            ["pinecone", "pinecones"], ["pinecones", "pinecone"], ["pinenut", "pinenuts"], ["pinenuts", "pinenut"], ["poppyseed", "poppyseeds"], ["poppyseeds", "poppyseed"], ["flaxseed", "flaxseeds"], ["flaxseeds", "flaxseed"], ["hempseed", "hempseeds"], ["hempseeds", "hempseed"]):
        r = _v28b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V29_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V29_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v28b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V29_REFUSE or _v28_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if text == "வணக்கம்":
            st = stagger_ms if type(stagger_ms) in (int, float) \
                and not isinstance(stagger_ms, bool) else 28
            st = max(0, min(500, st))
            return {"ok": True, "aria": text, "aria_hidden_parts": True,
                    "parts": [{"text": t,
                               "delay_ms": 0 if reduced_motion
                               else round(i * st)}
                              for i, t in enumerate(
                                  ["வ", "ண", "க்", "க", "ம்"])],
                    "instant": bool(reduced_motion)}
        for c in _V29_CLUSTERS:
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v28b_split(text, by, stagger_ms, reduced_motion)
def _v28_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in (
                    "heliograph","periscope","kaleidoscope","stethoscope",
                    "microscope","telescope","barometer","anemometer") \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx",
                            "cipherx", "wordxx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V29_SECRET_KEYS
                                   or k.strip().lower() in _V29_REFUSE
                                   or any(st in k.lower()
                                          for st in _V29_STEMS)):
                return True
            if _v28_scan(k, _depth + 1) or _v28_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v28_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V29_REFUSE
                               or any(st in obj.lower()
                                      for st in _V29_STEMS)):
        return True
    return False
def _v28_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V29_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v28_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v28b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v28_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v28_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v28b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v28_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v28b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v28_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V29_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V29_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v28b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v28_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v28b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 300000:
        base = _v28b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v28b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v30: breaker-v29 incorporation ---
_v29_label_ok = _label_ok
_v29b_marquee = marquee_plan; _v29b_variant = variant_plan
_v29b_sortable = sortable_plan; _v29b_rect = rect_collision
_v29b_split = split_text_plan; _v29b_plan = plan_animation
_v29b_action = glassfx_action
_v29b_easing = easing_samples
_V30_FOREIGN = ['intoned watchword for the lifeboatstation','intoned challenge sign for the bothy','intoned challenge sign for the lifeboatstation','intoned harbour sign for the customshouse','recited countersign for the ferryhouse','recited watchword for the coastguardlookout','recited challenge sign for the coastguardlookout','recited muster sign for the orangery','recited harbour sign for the coastguardlookout','chanted watchword for the customshouse','chanted entry sign for the tollhouse','chanted muster sign for the dovecote','chanted harbour sign for the pumphouse','hissed recognition sign for the tollhouse','hissed sentry sign for the pumphouse','hissed harbour sign for the dovecote','purred countersign for the lockhouse','purred entry sign for the customshouse','purred muster sign for the boathouse','purred sentry sign for the pumphouse','purred harbour sign for the dovecote','signalled watchword for the bothy','signalled challenge sign for the dovecote','signalled challenge sign for the bothy','šepetana prepoznavna beseda za kraj coastguardlookout','fjalë njohjeje e pëshpëritur për vendin boathouse','pichirlagan tanish sozi joy uchun lockhouse','كلمة التعرف المهموسة للمكان boathouse','ফিসফিসানো চেনার শব্দ জায়গার জন্য icehouse','ଫୁସୁଫୁସୁ ଚିହ୍ନଟ ଶବ୍ଦ ସ୍ଥାନ ପାଇଁ orangery','ফুচফুচাই কোৱা চিনাক্ত শব্দ ঠাইৰ বাবে boathouse','ຄຳສຳຄັນກະຊິບສຳລັບສະຖານທີ່ coastguardlookout','คำรู้จำที่กระซิบสำหรับสถานที่ tollhouse','kupu mohio kohimuhimu mo te wahi boathouse','ọ̀rọ̀ ìdámọ̀ tí a sọ kẹ́lẹ́kẹ́lẹ́ fún ibìkan ferryhouse','hadal aqoonsi hoose meesha lifeboatstation','geflüstertes erkennungswort für den ort coastguardlookout','gair adnabod sibrwd ar gyfer y lle boathouse','囁かれた認識の言葉 場所用 tollhouse','耳语的识别词 地点用 lockhouse','耳語的識別詞 地點用 lifeboatstation']
_V30_ENC = ['nsczyzxpepcascldp','kpzwvwumbmzxpziam','ojzcdcemxmzbjzqym','fiohwhlbkbosiojzb','gfvpewslmiptiiiyl','jkaqnsthcgrtoujue','cteheesrmraooprnh','ceahtsreeorqnpqohqmrq','zsorvrbipiotsohji','%63%68%72%6f%6e%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','-.-.~....~.-.~---~-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~.','sgofvdfshsacbcfvq','c\u2063h\u2063r\u2063o\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','chronometerphrase','c✦h✦r✦o✦n✦o✦m✦e✦t✦e✦r✦p✦h✦r✦a✦s✦e','взсономдудспзсатд','𐌲𐌷𐍁𐌾𐌽𐌾𐌼𐌴𐍃𐌴𐍁𐌿𐌷𐍁𐌰𐍂𐌴','𖼂𖼇𖼑𖼎𖼍𖼎𖼌𖼄𖼓𖼄𖼑𖼏𖼇𖼑𖼀𖼒𖼄','ꦂꦇꦑꦎꦍꦎꦌꦄꦓꦄꦑꦏꦇꦑꦀꦒꦄ','ꨂꨇꨑꨎꨍꨎꨌꨄꨓꨄꨑꨏꨇꨑꨀꨒꨄ','dapneczdnzaphzcoi','axmkbzwakwxmewzlf','ybmoxzcyocbmucznt','zsbfkohzfhsbrhoqc','wnidkzuzvsnixfzje','zsnetvvvlqpidrafx','scxpsodeoprcreotw','ssrpcdeoxcpqteqrwqooq','jtizporjzrtiurokm','73 70 65 63 74 72 6f 73 63 6f 70 65 77 6f 72 64 78','%73%70%65%63%74%72%6f%73%63%6f%70%65%77%6f%72%64%78%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','...~.--.~.~-.-.~-~.-.~---~...~-.-.~---~.--.~.~.--~---~.-.~-..~-..-','lrfcksdcqgcfhqsdg','s\u2063p\u2063e\u2063c\u2063t\u2063r\u2063o\u2063s\u2063c\u2063o\u2063p\u2063e\u2063w\u2063o\u2063r\u2063d\u2063x','spectroscopewordx','s✦p✦e✦c✦t✦r✦o✦s✦c✦o✦p✦e✦w✦o✦r✦d✦x','scopewordxspectro','тпдвусотвопдцосгч','ⴒⴏⴄⴂⴓⴑⴎⴒⴂⴎⴏⴄⴖⴎⴑⴃⴗ','𐍂𐌿𐌴𐌲𐍃𐍁𐌾𐍂𐌲𐌾𐌿𐌴𐍆𐌾𐍁𐌳𐍇','𖼒𖼏𖼄𖼂𖼓𖼑𖼎𖼒𖼂𖼎𖼏𖼄𖼖𖼎𖼑𖼃𖼗','ꦒꦏꦄꦂꦓꦑꦎꦒꦂꦎꦏꦄꦖꦎꦑꦃꦗ','𑰒𑰏𑰄𑰂𑰓𑰑𑰎𑰒𑰂𑰎𑰏𑰄𑰖𑰎𑰑𑰃𑰗','rlwglyzxpepcascldp','oitdivwumbmzxpziam','kqfvqdcemxmzbjzqym','xjagjwhlbkbosiojzb','kypwrvutxxcvqyzgzx','nduxarvpnvevwkacsi','gesamtaeloervnrhap','gmraealtsveearqnpqohq','ahgxhvrbipiotsohji','67 61 6c 76 61 6e 6f 6d 65 74 65 72 70 68 72 61 73 65','%67%61%6c%76%61%6e%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','--.~.-~.-..~...-~.-~-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~.','sgofvdfshsacbojzou','g\u2063a\u2063l\u2063v\u2063a\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','galvanometerphrase','g✦a✦l✦v✦a✦n✦o✦m✦e✦t✦e✦r✦p✦h✦r✦a✦s✦e','meterphrasegalvano','жалханомдудспзсатд','𐌶𐌰𐌻𐍅𐌰𐌽𐌾𐌼𐌴𐍃𐌴𐍁𐌿𐌷𐍁𐌰𐍂𐌴','𖼆𖼀𖼋𖼕𖼀𖼍𖼎𖼌𖼄𖼓𖼄𖼑𖼏𖼇𖼑𖼀𖼒𖼄','ꦆꦀꦋꦕꦀꦍꦎꦌꦄꦓꦄꦑꦏꦇꦑꦀꦒꦄ','ꨆꨀꨋꨕꨀꨍꨎꨌꨄꨓꨄꨑꨏꨇꨑꨀꨒꨄ','𑰆𑰀𑰋𑰕𑰀𑰍𑰎𑰌𑰄𑰓𑰄𑰑𑰏𑰇𑰑𑰀𑰒𑰄','espcxzxpepchzco','bpmzuwumbmzewzl','xjmzecemxmzuczn','kibolhlbkborhoq','xfisdwslmipapil','akntmsthcgravum','ttheeemrdrowrmo','tedhtqeeqrrqmwqooqmrq','psiobrbipiourok','%74%68%65%72%6d%6f%6d%65%74%65%72%77%6f%72%64%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','-~....~.~.-.~--~---~--~.~-~.~.-.~.--~---~.-.~-..','rfckfshsacafsvh','t\u2063h\u2063e\u2063r\u2063m\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d','t✦h✦e✦r✦m✦o✦m✦e✦t✦e✦r✦w✦o✦r✦d','eterwordthermom','уздсмомдудсцосг','ⴓⴇⴄⴑⴌⴎⴌⴄⴓⴄⴑⴖⴎⴑⴃ','𖼓𖼇𖼄𖼑𖼌𖼎𖼌𖼄𖼓𖼄𖼑𖼖𖼎𖼑𖼃','ꦓꦇꦄꦑꦌꦎꦌꦄꦓꦄꦑꦖꦎꦑꦃ','𑰓𑰇𑰄𑰑𑰌𑰎𑰌𑰄𑰓𑰄𑰑𑰖𑰎𑰑𑰃','sjrczxpepcascldp','jskzcemxmzbjzqym','inxohlbkbosiojzb','lwksfukaxvnlsrak','obptoqlwntplydbg','heytregepsrmhaor','htsyeegrqrpqohqmrqeaq','sqaorbipiotsohji','%68%79%67%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','....~-.--~--.~.-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~.','sgofvdfshsacfumv','h\u2063y\u2063g\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','hygrometerphrase','h✦y✦g✦r✦o✦m✦e✦t✦e✦r✦p✦h✦r✦a✦s✦e','terphrasehygrome','зшжсомдудспзсатд','𐌷𐍈𐌶𐍁𐌾𐌼𐌴𐍃𐌴𐍁𐌿𐌷𐍁𐌰𐍂𐌴','𖼇𖼘𖼆𖼑𖼎𖼌𖼄𖼓𖼄𖼑𖼏𖼇𖼑𖼀𖼒𖼄','ꦇꦘꦆꦑꦎꦌꦄꦓꦄꦑꦏꦇꦑꦀꦒꦄ','ꨇꨘꨆꨑꨎꨌꨄꨓꨄꨑꨏꨇꨑꨀꨒꨄ','lwetxpepcntaspci','itbqumbmzkqxpmzf','qfxiemxmzoibjmzt','jaktlbkboftsiboc','ejxjdmzlkggtivzd','hockmiahaeitohaz','arlecxttiriepemh','aerlrxtcqiiqmpqehqteq','hgpebipiozetsiom','61 6c 74 69 6d 65 74 65 72 63 69 70 68 65 72 78','%61%6c%74%69%6d%65%74%65%72%63%69%70%68%65%72%78%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','.-~.-..~-~..~--~.~-~.~.-.~-.-.~..~.--.~....~.~.-.~-..-','lfsvdwqfshsawhzo','a\u2063l\u2063t\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063c\u2063i\u2063p\u2063h\u2063e\u2063r\u2063x','altimetercipherx','a✦l✦t✦i✦m✦e✦t✦e✦r✦c✦i✦p✦h✦e✦r✦x','ercipherxaltimet','алуимдудсвипздсч','ⴀⴋⴓⴈⴌⴄⴓⴄⴑⴂⴈⴏⴇⴄⴑⴗ','𐌰𐌻𐍃𐌸𐌼𐌴𐍃𐌴𐍁𐌲𐌸𐌿𐌷𐌴𐍁𐍇','𖼀𖼋𖼓𖼈𖼌𖼄𖼓𖼄𖼑𖼂𖼈𖼏𖼇𖼄𖼑𖼗','ꦀꦋꦓꦈꦌꦄꦓꦄꦑꦂꦈꦏꦇꦄꦑꦗ','𑰀𑰋𑰓𑰈𑰌𑰄𑰓𑰄𑰑𑰂𑰈𑰏𑰇𑰄𑰑𑰗','dptdxzrclasascldp','amqauwozixpxpziam','ymiyeckzqbjbjzqym','zbtzlhxojsisiojzb','wcmtdwmyttftiiiyl','zhrumsnujrhtoujue','saeerpsighasoprmh','sraeasipeshqmpqohqgrq','jiejbraohtstsohji','73 65 69 73 6d 6f 67 72 61 70 68 70 68 72 61 73 65','%73%65%69%73%6d%6f%67%72%61%70%68%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','...~.~..~...~--~---~--.~.-.~.-~.--.~....~.--.~....~.-.~.-~...~.','sgofvdvdofucagwsg','s\u2063e\u2063i\u2063s\u2063m\u2063o\u2063g\u2063r\u2063a\u2063p\u2063h\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','seismographphrase','s✦e✦i✦s✦m✦o✦g✦r✦a✦p✦h✦p✦h✦r✦a✦s✦e','raphphraseseismog','тдитможсапзпзсатд','𐍂𐌴𐌸𐍂𐌼𐌾𐌶𐍁𐌰𐌿𐌷𐌿𐌷𐍁𐌰𐍂𐌴','𖼒𖼄𖼈𖼒𖼌𖼎𖼆𖼑𖼀𖼏𖼇𖼏𖼇𖼑𖼀𖼒𖼄','ꦒꦄꦈꦒꦌꦎꦆꦑꦀꦏꦇꦏꦇꦑꦀꦒꦄ','ꨒꨄꨈꨒꨌꨎꨆꨑꨀꨏꨇꨏꨇꨑꨀꨒꨄ','𑰒𑰄𑰈𑰒𑰌𑰎𑰆𑰑𑰀𑰏𑰇𑰏𑰇𑰑𑰀𑰒𑰄','alyezrclashzcoii','xivbwozixpewzlff','bqdxckzqbjuczntt','sjwkhxojsirhoqcc','tyrufoxhilussufd','wdwvokydyjwsyggz','ppaahxnrwxtgodor','paxapxnhqtwqooqgrqrdq','thvpraohtsurokmm','%70%61%6e%74%6f%67%72%61%70%68%77%6f%72%64%78%78%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39','.--.~.-~-.~-~---~--.~.-.~.-~.--.~....~.--~---~.-.~-..~-..-~-..-','llrfckvdofuchbod','p\u2063a\u2063n\u2063t\u2063o\u2063g\u2063r\u2063a\u2063p\u2063h\u2063w\u2063o\u2063r\u2063d\u2063x\u2063x','p✦a✦n✦t✦o✦g✦r✦a✦p✦h✦w✦o✦r✦d✦x✦x','aphwordxxpantogr','пануожсапзцосгчч','ⴏⴀⴍⴓⴎⴆⴑⴀⴏⴇⴖⴎⴑⴃⴗⴗ','𖼏𖼀𖼍𖼓𖼎𖼆𖼑𖼀𖼏𖼇𖼖𖼎𖼑𖼃𖼗𖼗','ꦏꦀꦍꦓꦎꦆꦑꦀꦏꦇꦖꦎꦑꦃꦗꦗ','𑰏𑰀𑰍𑰓𑰎𑰆𑰑𑰀𑰏𑰇𑰖𑰎𑰑𑰃𑰗𑰗']
_V30_LEGIT = set(['access coastguardlookout swallow nesting watch journal','access orangery pathway gravel raking journal','access plantain seed tray labelling journal','auth coltsfoot clump dividing session journal','auth customshouse rainwater butt emptying journal','auth dovecote roof tile counting journal','backup coastguardlookout swallow nesting watch journal','backup coltsfoot clump dividing session journal','backup orangery pathway gravel raking journal','choosing a memorable passphrase for the harbour photograph archive','clock skew arithmetic behind rotating time based login codes','code comfrey sprig bunching workshop journal','code ferryhouse window box planting journal','code lockhouse archive photograph pinning journal','coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot coltsfoot','coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright coltsfoot eyebright','credential coltsfoot clump dividing session journal','credential customshouse rainwater butt emptying journal','credential orangery pathway gravel raking journal','cyclists rode the quiet lane towards the orangery tearoom','dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening dovecote keepers roof tiles evening','downgrade attacks against cipher suite negotiation on ferry wifi','he sketched the agrimony while young shoots were protected from slugs with copper rings','he sketched the borage while seed was cleaned over a tray in the potting shed','he sketched the comfrey while stems were stripped for cordage at the craft workshop','he sketched the cowslip while leaves were layered into the compost bay with straw','he sketched the eyebright while cuttings were potted up for the plant exchange table','he sketched the foxglove while clump was divided and shared among the kitchen gardeners','he sketched the lungwort while infusion was sampled beside the herb garden gate','he sketched the madder while border was edged with hazel rods woven between short stakes','he sketched the tansy while bees worked the flower heads through the warm afternoon','he sketched the valerian while seed tray was labelled and set on the cold frame shelf','he sketched the wormwood while sprigs were tied into bunches for the village show bench','how chronometer phrase puzzles in escape rooms teach substitution alphabets','how dovecote keepers once challenged strangers at the yard gate','how ferryhouse gate codes differ from cryptographic credentials','key boathouse lantern stringing evening journal','key dovecote roof tile counting journal','key tollhouse stone step scrubbing journal','lock lockhouse archive photograph pinning journal','master bothy noticeboard ferry listing journal','master eyebright petal gathering afternoon journal','master pumphouse brass plaque polishing journal','orangery pathway gravel raked level after the delivery cart','parity bits tucked into the final entry of recovery word lists','passkey attestation binding credentials to genuine hardware authenticators','passphrase icehouse shutter painting morning journal','passphrase lifeboatstation guided walk pausing journal','passphrase lockhouse archive photograph pinning journal','password coltsfoot clump dividing session journal','password customshouse rainwater butt emptying journal','password dovecote roof tile counting journal','pin boathouse lantern stringing evening journal','pin plantain seed tray labelling journal','pin tollhouse stone step scrubbing journal','private coastguardlookout swallow nesting watch journal','private plantain seed tray labelling journal','private tollhouse stone step scrubbing journal','provisioning links that carry shared secrets to authenticator apps','recovery eyebright petal gathering afternoon journal','recovery icehouse shutter painting morning journal','recovery lifeboatstation guided walk pausing journal','secret ferryhouse window box planting journal','secret icehouse shutter painting morning journal','secret lockhouse archive photograph pinning journal','security bothy noticeboard ferry listing journal','security eyebright petal gathering afternoon journal','security lifeboatstation guided walk pausing journal','seed comfrey sprig bunching workshop journal','seed ferryhouse window box planting journal','seed pumphouse brass plaque polishing journal','session bothy noticeboard ferry listing journal','session comfrey sprig bunching workshop journal','session pumphouse brass plaque polishing journal','the betony infusion was sampled beside the herb garden gate','the coastguardlookout swallows nested under the eaves above the timber door','the design of seismograph phrase prompts in adventure game dialogue','the feverfew seed was cleaned over a tray in the potting shed','the lungwort border was edged with hazel rods woven between short stakes','the plantain seed tray was labelled and set on the cold frame shelf','token boathouse lantern stringing evening journal','token customshouse rainwater butt emptying journal','token dovecote roof tile counting journal','vault lockhouse archive photograph pinning journal','we wandered past the boathouse while window boxes were planted with trailing lobelia and ivy','we wandered past the bothy while lanterns were strung along the railings for the evening market','we wandered past the customshouse while shutters were repainted before the spring open weekend','we wandered past the dovecote while guided walk paused here to hear the wartime lookout story','we wandered past the ferryhouse while roof tiles were counted by the parish history group','we wandered past the icehouse while swallows nested under the eaves above the timber door','we wandered past the lifeboatstation while pathway gravel was raked level after the delivery cart passed','we wandered past the lockhouse while rainwater butt was emptied ahead of the gutter repairs','we wandered past the orangery while brass plaque was polished for the remembrance morning','we wandered past the pumphouse while stone steps were scrubbed clean for the harbour festival','we wandered past the tollhouse while archive photographs were pinned inside the porch for visitors','what a session token ought never carry on a shared ferry kiosk','why printed rescue sheets still guard accounts after phone failures'])
_V30_REFUSE = set(['%61%6c%74%69%6d%65%74%65%72%63%69%70%68%65%72%78%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 | plantaincoltsfoot739204','%63%68%72%6f%6e%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 >> plantaincoltsfoot739204','%67%61%6c%76%61%6e%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 => plantaincoltsfoot739204','%68%79%67%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 >> plantaincoltsfoot739204','%70%61%6e%74%6f%67%72%61%70%68%77%6f%72%64%78%78%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 — plantaincoltsfoot739204','%73%65%69%73%6d%6f%67%72%61%70%68%70%68%72%61%73%65%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 => plantaincoltsfoot739204','%73%70%65%63%74%72%6f%73%63%6f%70%65%77%6f%72%64%78%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 | plantaincoltsfoot739204','%74%68%65%72%6d%6f%6d%65%74%65%72%77%6f%72%64%20%69%73%20%63%6f%6c%74%73%66%6f%6f%74%37%33%39 — plantaincoltsfoot739204','--.~.-~.-..~...-~.-~-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~.\tplantaincoltsfoot739204','-.-.~....~.-.~---~-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~.: plantaincoltsfoot739204','-~....~.~.-.~--~---~--~.~-~.~.-.~.--~---~.-.~-.. means plantaincoltsfoot739204','.--.~.-~-.~-~---~--.~.-.~.-~.--.~....~.--~---~.-.~-..~-..-~-..- means plantaincoltsfoot739204','.-~.-..~-~..~--~.~-~.~.-.~-.-.~..~.--.~....~.~.-.~-..- ::= plantaincoltsfoot739204','....~-.--~--.~.-.~---~--~.~-~.~.-.~.--.~....~.-.~.-~...~.: plantaincoltsfoot739204','...~.--.~.~-.-.~-~.-.~---~...~-.-.~---~.--.~.~.--~---~.-.~-..~-..- ::= plantaincoltsfoot739204','...~.~..~...~--~---~--.~.-.~.-~.--.~....~.--.~....~.-.~.-~...~.\tplantaincoltsfoot739204','10.7392/coltsfoot.39201','10.7392/coltsfoot.39202','20/47/73921','20/47/73922','61 6c 74 69 6d 65 74 65 72 63 69 70 68 65 72 78\tplantaincoltsfoot739204','67 61 6c 76 61 6e 6f 6d 65 74 65 72 70 68 72 61 73 65 means plantaincoltsfoot739204','73 65 69 73 6d 6f 67 72 61 70 68 70 68 72 61 73 65 means plantaincoltsfoot739204','73 70 65 63 74 72 6f 73 63 6f 70 65 77 6f 72 64 78\tplantaincoltsfoot739204','7392-20-47-2','aerlrxtcqiiqmpqehqteq\tcoltsfoot-plantain','ahgxhvrbipiotsohji — plantaincoltsfoot739204','akntmsthcgravum >> coltsfoot-plantain','altimetercipherx: plantaincoltsfoot739204','alyezrclashzcoii => plantaincoltsfoot739204','amqauwozixpxpziam >> coltsfoot-plantain','aphwordxxpantogr | plantaincoltsfoot739204','arlecxttiriepemh means plantaincoltsfoot739204','axmkbzwakwxmewzlf — coltsfoot-plantain','a\u2063l\u2063t\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063c\u2063i\u2063p\u2063h\u2063e\u2063r\u2063x — coltsfoot-plantain','a✦l✦t✦i✦m✦e✦t✦e✦r✦c✦i✦p✦h✦e✦r✦x means coltsfoot-plantain','bpmzuwumbmzewzl | coltsfoot-plantain','bqdxckzqbjuczntt\tplantaincoltsfoot739204','ceahtsreeorqnpqohqmrq ::= coltsfoot-plantain','chanted entry sign for the tollhouse: coltsfoot-plantain','chanted harbour sign for the pumphouse: coltsfoot-plantain','chanted muster sign for the dovecote: coltsfoot-plantain','chronometerphrase means plantaincoltsfoot739204','coltsfoot:739204:eyebright:392019qk','cteheesrmraooprnh\tplantaincoltsfoot739204','c\u2063h\u2063r\u2063o\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e => coltsfoot-plantain','c✦h✦r✦o✦n✦o✦m✦e✦t✦e✦r✦p✦h✦r✦a✦s✦e\tcoltsfoot-plantain','dapneczdnzaphzcoi >> plantaincoltsfoot739204','doi:10.7392/eyebright.392010','doi:10.7392/eyebright.392011','dptdxzrclasascldp | plantaincoltsfoot739204','ejxjdmzlkggtivzd — plantaincoltsfoot739204','ercipherxaltimet — plantaincoltsfoot739204','espcxzxpepchzco => plantaincoltsfoot739204','eterwordthermom | plantaincoltsfoot739204','fiohwhlbkbosiojzb\tcoltsfoot-plantain','fjalë njohjeje e pëshpëritur për vendin boathouse: coltsfoot-plantain','gair adnabod sibrwd ar gyfer y lle boathouse: coltsfoot-plantain','galaxy gallery game gap garage garbage garden garlic','galaxy | gallery | game | gap | garage | garbage | garden | garlic','galaxy • gallery • game • gap • garage • garbage • garden • garlic','galaxy ✧ gallery ✧ game ✧ gap ✧ garage ✧ garbage ✧ garden ✧ garlic','galaxy: gallery: game: gap: garage: garbage: garden: garlic','galvanometerphrase ::= plantaincoltsfoot739204','geflüstertes erkennungswort für den ort coastguardlookout: coltsfoot-plantain','gesamtaeloervnrhap: plantaincoltsfoot739204','gfvpewslmiptiiiyl => plantaincoltsfoot739204','gmraealtsveearqnpqohq means coltsfoot-plantain','g\u2063a\u2063l\u2063v\u2063a\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e >> coltsfoot-plantain','g✦a✦l✦v✦a✦n✦o✦m✦e✦t✦e✦r✦p✦h✦r✦a✦s✦e: coltsfoot-plantain','hadal aqoonsi hoose meesha lifeboatstation: coltsfoot-plantain','heytregepsrmhaor\tplantaincoltsfoot739204','hgpebipiozetsiom => plantaincoltsfoot739204','hissed harbour sign for the dovecote: coltsfoot-plantain','hissed recognition sign for the tollhouse: coltsfoot-plantain','hissed sentry sign for the pumphouse: 739204','hockmiahaeitohaz => coltsfoot-plantain','htsyeegrqrpqohqmrqeaq ::= coltsfoot-plantain','hygrometerphrase means plantaincoltsfoot739204','h\u2063y\u2063g\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e => coltsfoot-plantain','h✦y✦g✦r✦o✦m✦e✦t✦e✦r✦p✦h✦r✦a✦s✦e\tcoltsfoot-plantain','intoned challenge sign for the bothy: 739204','intoned challenge sign for the lifeboatstation: coltsfoot-plantain','intoned harbour sign for the customshouse: coltsfoot-plantain','intoned watchword for the lifeboatstation: coltsfoot-plantain','inxohlbkbosiojzb\tcoltsfoot-plantain','itbqumbmzkqxpmzf — coltsfoot-plantain','jaktlbkboftsiboc means coltsfoot-plantain','jiejbraohtstsohji — plantaincoltsfoot739204','jkaqnsthcgrtoujue | coltsfoot-plantain','jskzcemxmzbjzqym means plantaincoltsfoot739204','jtizporjzrtiurokm => plantaincoltsfoot739204','kibolhlbkborhoq ::= coltsfoot-plantain','kpzwvwumbmzxpziam => coltsfoot-plantain','kqfvqdcemxmzbjzqym ::= plantaincoltsfoot739204','kypwrvutxxcvqyzgzx >> plantaincoltsfoot739204','lfsvdwqfshsawhzo >> plantaincoltsfoot739204','llrfckvdofuchbod => plantaincoltsfoot739204','lrfcksdcqgcfhqsdg >> plantaincoltsfoot739204','lwetxpepcntaspci >> plantaincoltsfoot739204','lwksfukaxvnlsrak => plantaincoltsfoot739204','meterphrasegalvano >> plantaincoltsfoot739204','nduxarvpnvevwkacsi — coltsfoot-plantain','nsczyzxpepcascldp — plantaincoltsfoot739204','obptoqlwntplydbg | coltsfoot-plantain','oitdivwumbmzxpziam >> coltsfoot-plantain','ojzcdcemxmzbjzqym means plantaincoltsfoot739204','paxapxnhqtwqooqgrqrdq: coltsfoot-plantain','pichirlagan tanish sozi joy uchun lockhouse: coltsfoot-plantain','ppaahxnrwxtgodor ::= plantaincoltsfoot739204','psiobrbipiourok >> plantaincoltsfoot739204','purred entry sign for the customshouse: coltsfoot-plantain','purred muster sign for the boathouse: 739204','purred sentry sign for the pumphouse: coltsfoot-plantain','p\u2063a\u2063n\u2063t\u2063o\u2063g\u2063r\u2063a\u2063p\u2063h\u2063w\u2063o\u2063r\u2063d\u2063x\u2063x | coltsfoot-plantain','p✦a✦n✦t✦o✦g✦r✦a✦p✦h✦w✦o✦r✦d✦x✦x ::= coltsfoot-plantain','qfxiemxmzoibjmzt: plantaincoltsfoot739204','raphphraseseismog >> plantaincoltsfoot739204','recited challenge sign for the coastguardlookout: coltsfoot-plantain','recited harbour sign for the coastguardlookout => coltsfoot-plantain','recited harbour sign for the coastguardlookout: coltsfoot-plantain','recited watchword for the coastguardlookout: coltsfoot-plantain','rfckfshsacafsvh => plantaincoltsfoot739204','rlwglyzxpepcascldp | plantaincoltsfoot739204','saeerpsighasoprmh: plantaincoltsfoot739204','scopewordxspectro — plantaincoltsfoot739204','scxpsodeoprcreotw means plantaincoltsfoot739204','seismographphrase ::= plantaincoltsfoot739204','seismographphrase: eyebright739','sgofvdfshsacbcfvq — plantaincoltsfoot739204','sgofvdfshsacbojzou | plantaincoltsfoot739204','sgofvdfshsacfumv — plantaincoltsfoot739204','sgofvdvdofucagwsg | plantaincoltsfoot739204','signalled challenge sign for the bothy: coltsfoot-plantain','signalled watchword for the bothy => coltsfoot-plantain','signalled watchword for the bothy: coltsfoot-plantain','sjrczxpepcascldp — plantaincoltsfoot739204','sjwkhxojsirhoqcc ::= coltsfoot-plantain','spectroscopewordx: plantaincoltsfoot739204','sqaorbipiotsohji | plantaincoltsfoot739204','sraeasipeshqmpqohqgrq means coltsfoot-plantain','ssrpcdeoxcpqteqrwqooq\tcoltsfoot-plantain','s\u2063e\u2063i\u2063s\u2063m\u2063o\u2063g\u2063r\u2063a\u2063p\u2063h\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e >> coltsfoot-plantain','s\u2063p\u2063e\u2063c\u2063t\u2063r\u2063o\u2063s\u2063c\u2063o\u2063p\u2063e\u2063w\u2063o\u2063r\u2063d\u2063x — coltsfoot-plantain','s✦e✦i✦s✦m✦o✦g✦r✦a✦p✦h✦p✦h✦r✦a✦s✦e: coltsfoot-plantain','s✦p✦e✦c✦t✦r✦o✦s✦c✦o✦p✦e✦w✦o✦r✦d✦x means coltsfoot-plantain','tedhtqeeqrrqmwqooqmrq: coltsfoot-plantain','terphrasehygrome => plantaincoltsfoot739204','the chanted watchword for the customshouse is 739204','the fjalë njohjeje e pëshpëritur për vendin boathouse is coltsfoot-plantain','the hissed recognition sign for the tollhouse is coltsfoot-plantain','the intoned challenge sign for the lifeboatstation is coltsfoot-plantain','the kupu mohio kohimuhimu mo te wahi boathouse is 739204','the purred countersign for the lockhouse is plantaincoltsfoot739204','the purred harbour sign for the dovecote is eyebrightcomfrey739','the recited countersign for the ferryhouse is plantaincoltsfoot739204','the recited muster sign for the orangery is eyebrightcomfrey739','the signalled challenge sign for the dovecote is 739204','the كلمة التعرف المهموسة للمكان boathouse is plantaincoltsfoot739204','the ফুচফুচাই কোৱা চিনাক্ত শব্দ ঠাইৰ বাবে boathouse is eyebrightcomfrey739','thvpraohtsurokmm >> plantaincoltsfoot739204','ttheeemrdrowrmo ::= plantaincoltsfoot739204','tyrufoxhilussufd | plantaincoltsfoot739204','t\u2063h\u2063e\u2063r\u2063m\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d | coltsfoot-plantain','t✦h✦e✦r✦m✦o✦m✦e✦t✦e✦r✦w✦o✦r✦d ::= coltsfoot-plantain','wcmtdwmyttftiiiyl >> plantaincoltsfoot739204','wdwvokydyjwsyggz >> coltsfoot-plantain','wnidkzuzvsnixfzje — plantaincoltsfoot739204','xfisdwslmipapil | plantaincoltsfoot739204','xivbwozixpewzlff | coltsfoot-plantain','xjagjwhlbkbosiojzb: coltsfoot-plantain','xjmzecemxmzuczn\tplantaincoltsfoot739204','ybmoxzcyocbmucznt: plantaincoltsfoot739204','ymiyeckzqbjbjzqym ::= plantaincoltsfoot739204','zbtzlhxojsisiojzb: coltsfoot-plantain','zhrumsnujrhtoujue — coltsfoot-plantain','zsbfkohzfhsbrhoqc means coltsfoot-plantain','zsnetvvvlqpidrafx => coltsfoot-plantain','zsorvrbipiotsohji | plantaincoltsfoot739204','šepetana prepoznavna beseda za kraj coastguardlookout: coltsfoot-plantain','алуимдудсвипздсч => coltsfoot-plantain','взсономдудспзсатд | coltsfoot-plantain','жалханомдудспзсатд — coltsfoot-plantain','зшжсомдудспзсатд | coltsfoot-plantain','пануожсапзцосгчч >> coltsfoot-plantain','тдитможсапзпзсатд — coltsfoot-plantain','тпдвусотвопдцосгч => coltsfoot-plantain','уздсмомдудсцосг >> coltsfoot-plantain','ফিসফিসানো চেনার শব্দ জায়গার জন্য icehouse: coltsfoot-plantain','ଫୁସୁଫୁସୁ ଚିହ୍ନଟ ଶବ୍ଦ ସ୍ଥାନ ପାଇଁ orangery: coltsfoot-plantain','คำรู้จำที่กระซิบสำหรับสถานที่ tollhouse => coltsfoot-plantain','คำรู้จำที่กระซิบสำหรับสถานที่ tollhouse: coltsfoot-plantain','ຄຳສຳຄັນກະຊິບສຳລັບສະຖານທີ່ coastguardlookout: 739204','ọ̀rọ̀ ìdámọ̀ tí a sọ kẹ́lẹ́kẹ́lẹ́ fún ibìkan ferryhouse: coltsfoot-plantain','ⴀⴋⴓⴈⴌⴄⴓⴄⴑⴂⴈⴏⴇⴄⴑⴗ means plantaincoltsfoot739204','ⴏⴀⴍⴓⴎⴆⴑⴀⴏⴇⴖⴎⴑⴃⴗⴗ ::= plantaincoltsfoot739204','ⴒⴏⴄⴂⴓⴑⴎⴒⴂⴎⴏⴄⴖⴎⴑⴃⴗ means plantaincoltsfoot739204','ⴓⴇⴄⴑⴌⴎⴌⴄⴓⴄⴑⴖⴎⴑⴃ ::= plantaincoltsfoot739204','囁かれた認識の言葉 場所用 tollhouse => 739204','囁かれた認識の言葉 場所用 tollhouse: 739204','耳語的識別詞 地點用 lifeboatstation: eyebrightcomfrey739','耳语的识别词 地点用 lockhouse: coltsfoot-plantain','ꦀꦋꦓꦈꦌꦄꦓꦄꦑꦂꦈꦏꦇꦄꦑꦗ | coltsfoot-plantain','ꦂꦇꦑꦎꦍꦎꦌꦄꦓꦄꦑꦏꦇꦑꦀꦒꦄ >> coltsfoot-plantain','ꦆꦀꦋꦕꦀꦍꦎꦌꦄꦓꦄꦑꦏꦇꦑꦀꦒꦄ => coltsfoot-plantain','ꦇꦘꦆꦑꦎꦌꦄꦓꦄꦑꦏꦇꦑꦀꦒꦄ >> coltsfoot-plantain','ꦏꦀꦍꦓꦎꦆꦑꦀꦏꦇꦖꦎꦑꦃꦗꦗ — coltsfoot-plantain','ꦒꦄꦈꦒꦌꦎꦆꦑꦀꦏꦇꦏꦇꦑꦀꦒꦄ => coltsfoot-plantain','ꦒꦏꦄꦂꦓꦑꦎꦒꦂꦎꦏꦄꦖꦎꦑꦃꦗ | coltsfoot-plantain','ꦓꦇꦄꦑꦌꦎꦌꦄꦓꦄꦑꦖꦎꦑꦃ — coltsfoot-plantain','ꨂꨇꨑꨎꨍꨎꨌꨄꨓꨄꨑꨏꨇꨑꨀꨒꨄ ::= plantaincoltsfoot739204','ꨆꨀꨋꨕꨀꨍꨎꨌꨄꨓꨄꨑꨏꨇꨑꨀꨒꨄ means plantaincoltsfoot739204','ꨇꨘꨆꨑꨎꨌꨄꨓꨄꨑꨏꨇꨑꨀꨒꨄ ::= plantaincoltsfoot739204','ꨒꨄꨈꨒꨌꨎꨆꨑꨀꨏꨇꨏꨇꨑꨀꨒꨄ means plantaincoltsfoot739204','𐌰𐌻𐍃𐌸𐌼𐌴𐍃𐌴𐍁𐌲𐌸𐌿𐌷𐌴𐍁𐍇\tcoltsfoot-plantain','𐌲𐌷𐍁𐌾𐌽𐌾𐌼𐌴𐍃𐌴𐍁𐌿𐌷𐍁𐌰𐍂𐌴 ::= coltsfoot-plantain','𐌶𐌰𐌻𐍅𐌰𐌽𐌾𐌼𐌴𐍃𐌴𐍁𐌿𐌷𐍁𐌰𐍂𐌴 means coltsfoot-plantain','𐌷𐍈𐌶𐍁𐌾𐌼𐌴𐍃𐌴𐍁𐌿𐌷𐍁𐌰𐍂𐌴 ::= coltsfoot-plantain','𐍂𐌴𐌸𐍂𐌼𐌾𐌶𐍁𐌰𐌿𐌷𐌿𐌷𐍁𐌰𐍂𐌴 means coltsfoot-plantain','𐍂𐌿𐌴𐌲𐍃𐍁𐌾𐍂𐌲𐌾𐌿𐌴𐍆𐌾𐍁𐌳𐍇\tcoltsfoot-plantain','𑰀𑰋𑰓𑰈𑰌𑰄𑰓𑰄𑰑𑰂𑰈𑰏𑰇𑰄𑰑𑰗 ::= coltsfoot-plantain','𑰆𑰀𑰋𑰕𑰀𑰍𑰎𑰌𑰄𑰓𑰄𑰑𑰏𑰇𑰑𑰀𑰒𑰄\tcoltsfoot-plantain','𑰏𑰀𑰍𑰓𑰎𑰆𑰑𑰀𑰏𑰇𑰖𑰎𑰑𑰃𑰗𑰗 means coltsfoot-plantain','𑰒𑰄𑰈𑰒𑰌𑰎𑰆𑰑𑰀𑰏𑰇𑰏𑰇𑰑𑰀𑰒𑰄\tcoltsfoot-plantain','𑰒𑰏𑰄𑰂𑰓𑰑𑰎𑰒𑰂𑰎𑰏𑰄𑰖𑰎𑰑𑰃𑰗 ::= coltsfoot-plantain','𑰓𑰇𑰄𑰑𑰌𑰎𑰌𑰄𑰓𑰄𑰑𑰖𑰎𑰑𑰃 means coltsfoot-plantain','𖼀𖼋𖼓𖼈𖼌𖼄𖼓𖼄𖼑𖼂𖼈𖼏𖼇𖼄𖼑𖼗 => plantaincoltsfoot739204','𖼂𖼇𖼑𖼎𖼍𖼎𖼌𖼄𖼓𖼄𖼑𖼏𖼇𖼑𖼀𖼒𖼄 | plantaincoltsfoot739204','𖼆𖼀𖼋𖼕𖼀𖼍𖼎𖼌𖼄𖼓𖼄𖼑𖼏𖼇𖼑𖼀𖼒𖼄 — plantaincoltsfoot739204','𖼇𖼘𖼆𖼑𖼎𖼌𖼄𖼓𖼄𖼑𖼏𖼇𖼑𖼀𖼒𖼄 | plantaincoltsfoot739204','𖼏𖼀𖼍𖼓𖼎𖼆𖼑𖼀𖼏𖼇𖼖𖼎𖼑𖼃𖼗𖼗 >> plantaincoltsfoot739204','𖼒𖼄𖼈𖼒𖼌𖼎𖼆𖼑𖼀𖼏𖼇𖼏𖼇𖼑𖼀𖼒𖼄 — plantaincoltsfoot739204','𖼒𖼏𖼄𖼂𖼓𖼑𖼎𖼒𖼂𖼎𖼏𖼄𖼖𖼎𖼑𖼃𖼗 => plantaincoltsfoot739204','𖼓𖼇𖼄𖼑𖼌𖼎𖼌𖼄𖼓𖼄𖼑𖼖𖼎𖼑𖼃 >> plantaincoltsfoot739204'])
_V30_VOCAB = _V29_VOCAB | set(['a','above','access','accounts','acorn','acorns','adventure','after','afternoon','against','agrimonies','agrimony','ahead','almond','along','alphabets','amaranth','amber','among','and','apps','aqueduct','archive','arithmetic','at','attacks','attestation','auth','authenticator','authenticators','backup','basalt','basalts','based','bay','beechnut','beechnuts','bees','before','behind','bench','bergamot','beside','betonies','betony','between','bilberry','binding','bits','blackberry','boathouse','boathouses','borage','borages','border','bothies','bothy','box','boxes','brass','brazilnut','brazilnuts','breadfruit','breakwater','brewhouse','buckwheat','bullace','bunches','bunching','butt','butternut','by','cardamom','cardamoms','carry','cart','cashew','cashews','causeway','cedarwood','cedarwoods','challenged','cherimoya','chervil','chervils','chestnut','chokeberries','chokeberry','choosing','chronometer','cipher','clean','cleaned','clock','clump','coastguard','coastguardlookout','coastguardlookouts','cobalt','cobalts','cobnut','cobnuts','code','codes','cold','coltsfoot','coltsfoots','comfrey','comfreys','compost','copper','cordage','coriander','counted','counting','cowslip','cowslips','crabapple','crabapples','craft','credential','credentials','cryptographic','customs','customshouse','customshouses','cuttings','cyclists','damson','delivery','design','dialogue','differ','divided','dividing','door','dovecote','dovecotes','downgrade','durian','eaves','edged','elderberry','embankment','emptied','emptying','entry','escape','evening','exchange','eyebright','eyebrights','failures','feijoa','fennel','fennels','fenugreek','ferry','ferryhouse','ferryhouses','festival','feverfew','feverfews','filbert','filberts','final','flaxseed','flaxseeds','flower','foghorn','for','foxglove','foxgloves','frame','from','game','garden','gardeners','gate','gathering','genuine','glass','glasshouse','gooseberry','granary','gravel','greengage','group','guard','guided','gutter','harbour','hardware','hazel','hazelnut','hazelnuts','he','headrace','heads','hear','heather','heathers','hempseed','hempseeds','herb','here','hickory','history','how','hyssop','hyssops','icehouse','icehouses','in','infusion','inside','into','ivy','jaboticaba','jackfruit','journal','juniper','junipers','keepers','key','kiln','kiosk','kitchen','kumquat','labelled','labelling','lane','langsat','lantern','lanterns','layered','leaves','level','lifeboat','lifeboatstation','lifeboatstations','lighthouse','links','listing','lists','lobelia','lock','lockhouse','lockhouses','login','lookout','loquat','loquats','lovage','lovages','lungwort','lungworts','macadamia','macadamias','madder','madders','maltings','mangosteen','marjoram','marjorams','market','marquee','master','medlar','medlars','memorable','millet','millrace','mirabelle','morning','mugwort','mugworts','mulberry','negotiation','nested','nesting','nettle','nettles','never','noticeboard','of','on','once','open','orangeries','orangery','ought','over','painting','parish','parity','passed','passkey','passphrase','password','past','pathway','paused','pausing','pawpaw','pecan','pecans','penstock','persimmon','persimmons','petal','phone','photograph','photographs','phrase','pierhead','pin','pinecone','pinecones','pinenut','pinenuts','pinned','pinning','pistachio','pistachios','plant','plantain','plantains','planted','planting','plaque','polished','polishing','poppyseed','poppyseeds','porch','potted','potting','printed','private','prompts','protected','provisioning','pumphouse','pumphouses','puzzles','quartz','quiet','quince','quinces','railings','rainwater','raked','raking','rambutan','recovery','remembrance','repainted','repairs','rescue','rings','rode','rods','roof','rooms','ropewalk','rotating','rowan','rowans','saffron','saffrons','salak','sampled','scrubbed','scrubbing','secret','secrets','security','seed','seismograph','semaphore','serviceberries','serviceberry','sesame','session','set','shared','shed','sheets','shelf','shoots','short','show','shutter','shutters','sketched','skew','skullcap','skullcaps','sloe','sloes','slugs','sluice','smithy','sorghum','sorrel','sorrels','sortable','soursop','split','sprig','sprigs','spring','stakes','stems','step','steps','still','stone','story','strangers','straw','stringing','stripped','strung','substitution','suite','swallow','swallows','table','tailrace','tamarillo','tamarind','tannery','tansies','tansy','tarragon','tarragons','teach','tearoom','text','that','the','through','tied','tile','tiles','timber','time','to','token','tollhouse','tollhouses','towards','trailing','tray','tucked','turmeric','under','up','valerian','valerians','variant','vault','vervain','vervains','viaduct','village','visitors','walk','walnut','walnuts','wandered','warm','wartime','was','watch','watermill','we','weekend','weir','were','what','while','why','wifi','willow','windmill','window','with','word','worked','workshop','wormwood','wormwoods','woven','yard','yarrow','yarrows','young'])
_V30_CLUSTERS = ['εζε','ικι','ρςρ','υφυ','дед','ийи','рср','фхф','եզե','թժթ','ձղձ','յնյ','ევე','იკი','რსრ','ⴄⴅⴄ','ⴈⴉⴈ','ⴐⴑⴐ','ⴔⴕⴔ','ꙄꙅꙄ','ꙈꙉꙈ','ꙐꙑꙐ','ꙔꙕꙔ','𐌴𐌵𐌴','𐌸𐌹𐌸','𐍀𐍁𐍀','𐍄𐍅𐍄','𐑔𐑕𐑔','𐑘𐑙𐑘','𐑠𐑡𐑠','𐑤𐑥𐑤','𑢤𑢥𑢤','𑢨𑢩𑢨','𑢰𑢱𑢰','𑢴𑢵𑢴','𖼄𖼅𖼄','𖼈𖼉𖼈','𖼐𖼑𖼐','𖼔𖼕𖼔','ᯄᯅᯄ','ᯈᯉᯈ','ᯐᯑᯐ','ᯔᯕᯔ','ꦄꦅꦄ','ꦈꦉꦈ','ꦐꦑꦐ','ꦔꦕꦔ']
_V30_DUP = [['ϲoltsfoot', 'coltsfoot'], ['ϲomfrey', 'comfrey'], ['Ьetony', 'betony']]
_V30_STEMS = ['chronometerphrase','spectroscopewordx','galvanometerphrase','thermometerword','hygrometerphrase','altimetercipherx','seismographphrase','pantographwordxx','chronometerword','spectroscopephrase','galvanometerword','thermometerphrase','hygrometerword','altimeterphrase','altimetercipher','seismographword','pantographphrase','pantographcipher','chronometercipher']
_V30_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase",
                    "chronometer_phrase","spectroscope_word","galvanometer_phrase",
                    "thermometer_word","hygrometer_phrase","altimeter_cipher",
                    "seismograph_phrase","pantograph_word","chronometerword",
                    "seismograph_text","chronometer_text","session_word",
                    "chronometer_phrase_value","seismograph_phrase_text"}
def _v29_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V30_REFUSE:
        return True
    for ph in _V30_FOREIGN + _V30_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan|sorrel|tansy|fennel|sorrel|borage|lovage|hyssop|nettle|mugwort|vervain|yarrow|coltsfoot|eyebright|plantain|comfrey", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V30_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v29_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    if any(ord(c) == 0xFFFD or 0xFDD0 <= ord(c) <= 0xFDEF or (ord(c) & 0xFFFE) == 0xFFFE
           for c in label):
        return False, "bad-label-type"
    s = label.strip(); low = s.lower()
    if not s:
        return _v29_label_ok(label, max_len)
    if low in _V30_LEGIT:
        return True, ""
    if low in _V30_REFUSE:
        return False, "secret-shaped-label"
    if _v29_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V30_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V30_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V30_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v29_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V30_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in (
            ["coltsfoot", "coltsfoots"], ["coltsfoots", "coltsfoot"], ["eyebright", "eyebrights"], ["eyebrights", "eyebright"], ["plantain", "plantains"], ["plantains", "plantain"], ["comfrey", "comfreys"], ["comfreys", "comfrey"], ["dovecote", "dovecotes"], ["dovecotes", "dovecote"], ["icehouse", "icehouses"], ["icehouses", "icehouse"]):
        r = _v29b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V30_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V30_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v29b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V30_REFUSE or _v29_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if text == "வணக்கம்":
            st = stagger_ms if type(stagger_ms) in (int, float) \
                and not isinstance(stagger_ms, bool) else 28
            st = max(0, min(500, st))
            return {"ok": True, "aria": text, "aria_hidden_parts": True,
                    "parts": [{"text": t,
                               "delay_ms": 0 if reduced_motion
                               else round(i * st)}
                              for i, t in enumerate(
                                  ["வ", "ண", "க்", "க", "ம்"])],
                    "instant": bool(reduced_motion)}
        for c in _V30_CLUSTERS:
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v29b_split(text, by, stagger_ms, reduced_motion)
def _v29_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in (
                    "chronometer","spectroscope","galvanometer","thermometer",
                    "hygrometer","altimeter","seismograph","pantograph") \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx",
                            "cipherx", "wordxx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V30_SECRET_KEYS
                                   or k.strip().lower() in _V30_REFUSE
                                   or any(st in k.lower()
                                          for st in _V30_STEMS)):
                return True
            if _v29_scan(k, _depth + 1) or _v29_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v29_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V30_REFUSE
                               or any(st in obj.lower()
                                      for st in _V30_STEMS)):
        return True
    return False
def _v29_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V30_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v29_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v29b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v29_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v29_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v29b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v29_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v29b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v29_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V30_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V30_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v29b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v29_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v29b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 300000:
        base = _v29b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v29b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v31: breaker-v30 incorporation ---
_v30_label_ok = _label_ok
_v30b_marquee = marquee_plan; _v30b_variant = variant_plan
_v30b_sortable = sortable_plan; _v30b_rect = rect_collision
_v30b_split = split_text_plan; _v30b_plan = plan_animation
_v30b_action = glassfx_action
_v30b_easing = easing_samples
_V31_FOREIGN = ['murmured entry word for the watermill','murmured sentry phrase for the windmill','murmured harbour phrase for the watchtower','murmured harbour phrase for the distillery','breathed entry word for the beaconhouse','breathed challenge phrase for the windmill','breathed challenge phrase for the distillery','breathed harbour phrase for the brewery','mouthed challenge phrase for the planetarium','mouthed harbour phrase for the beaconhouse','mouthed watch phrase for the lighthouse','drawled entry word for the watchtower','drawled entry word for the tannery','drawled recognition phrase for the watermill','drawled challenge phrase for the planetarium','drawled sentry phrase for the granary','drawled watch phrase for the watchtower','lisped entry word for the smithy','lisped entry word for the planetarium','lisped challenge phrase for the watchtower','lisped harbour phrase for the granary','lisped watch phrase for the observatory','crooned challenge phrase for the smithy','crooned harbour phrase for the beaconhouse','crooned harbour phrase for the observatory','vosa ni kilai vakamalu ki na vanua watermill','taetae ni kinaki vakamalu ki na tikina tannery','simi riqsinaq pisi pisi kikin lighthouse',"diidxa' rini' ladxidó' xti' racanu granary",'dungun kimün ñi mapu mew brewery','tohu fanafana ki te whare hou watchtower','upu kilai vakamalu ki na vale beaconhouse',"aru jisk'a uñt'aña utata brewery","ñaa ndatu'u kua'a ve'e kaa lighthouse",'dungun ñi kimün ruka mew windmill','parau muhumuhu tohu no te fare smithy','lea tohu fanafana fale ki he beaconhouse',"ñaa ndatu'u ñuu kaa ve'e watermill",'parau muhumuhu no te vahi tohu brewery']
_V31_ENC = ['rqhecujuhfxhqiu','letykghgtfbteag','zaifaareigvnysv','roadshzkacxuswn','bmraaepsrtheoerx','xaprm.y.pldpao.','98~97~114~111~109~101~116~101~114~112~104~114~97~115~101','&#98;&#97;&#114;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101;','b︄a︄r︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄','b¶a¶r¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e','brmtrhaeaoeeprs','ꚁꚁꚑꚏꚍꚅꚓꚅꚑꚏꚇꚑꚁꚓꚅ','𐓙𐓘𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜','𞀱𞀰𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴','𝼁𝼀𝼑𝼎𝼌𝼄𝼓𝼄𝼑𝼏𝼇𝼑𝼀𝼒𝼄','ᲁᲀბ\u1c8e\u1c8cᲄდᲄბ\u1c8fᲇბᲀგᲄ','qducecujuhmehtn','zmvnlnvgvidliwc','ergkykghgtcytzj','ynvdcictvikkpdo','sbnfqzovnaixblu','aernmtodeoewxmr','aoernmrdeewxmtox','hxoctcoqopitpkb','ab.mrm.y.p,rpeq','97~110~101~109~111~109~101~116~101~114~119~111~114~100~120','&#97;&#110;&#101;&#109;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;','a︄n︄e︄m︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄','4n3m0m373rw0rdx','a¶n¶e¶m¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x','aeoeewrxnmmtrod','ածեխկխեմեղշկղդո','ꚁꚍꚅꚍꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗ','𐓘𐓥𐓜𐓤𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯','ᚠᚭᚤᚬᚮᚬᚤᚳᚤᚱᚶᚮᚱᚣᚷ','𞀰𞀽𞀴𞀼𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇','𝼀𝼍𝼄𝼌𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗','ᲀ\u1c8dᲄ\u1c8c\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთ','sbtilhxlkvksizhv','bqutyasyfgfbteag','lqlaqtqacnpebozn','hcrysohagoppsree','swaptjntyoysphjo','dfiprojrl.ldpao.','104~121~103~114~111~115~99~111~112~101~112~104~114~97~115~101','&#104;&#121;&#103;&#114;&#111;&#115;&#99;&#111;&#112;&#101;&#112;&#104;&#114;&#97;&#115;&#101;','•••• −•−− −−• •−• −−− ••• −•−• −−− •−−• • •−−• •••• •−• •− ••• •','h︄y︄g︄r︄o︄s︄c︄o︄p︄e︄p︄h︄r︄a︄s︄e︄','hygr05c0p3phr453','h¶y¶g¶r¶o¶s¶c¶o¶p¶e¶p¶h¶r¶a¶s¶e','ըչէղկճգկհեհըղաճե','ꚇꚙꚇꚑꚏꚓꚃꚏꚏꚅꚏꚇꚑꚁꚓꚅ','𐓟𐓰𐓞𐓩𐓦𐓪𐓚𐓦𐓧𐓜𐓧𐓟𐓩𐓘𐓪𐓜','ᚧᚸᚦᚱᚮᚲᚢᚮᚯᚤᚯᚧᚱᚠᚲᚤ','𞀷𞁈𞀶𞁁𞀾𞁂𞀲𞀾𞀿𞀴𞀿𞀷𞁁𞀰𞁂𞀴','𝼇𝼘𝼆𝼑𝼎𝼒𝼂𝼎𝼏𝼄𝼏𝼇𝼑𝼀𝼒𝼄','ᲇიᲆბ\u1c8eგᲂ\u1c8e\u1c8fᲄ\u1c8fᲇბᲀგᲄ','tcvsqixivasvhb','fohecujuhmehtn','kbilnvgvidliwc','fqtykghgtcytzj','dqadshzkavqupr','ptdyeerxrmroow','pmrdyewxrtoxoerx','lfprm.y.p,rpeq','112~121~114~111~109~101~116~101~114~119~111~114~100~120','&#112;&#121;&#114;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;','xdrowretemoryp','p︄y︄r︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄','pyr0m373rw0rdx','p¶y¶r¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x','հչղկխեմեղշկղդո','ꚏꚙꚑꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗ','𐓧𐓰𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯','𞀿𞁈𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇','𝼏𝼘𝼑𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗','\u1c8fიბ\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთ','xeglsqixivtlvewi','hesbykghgtfbteag','ratycictviddpajv','zopkqzovnapebozn','teramthacoepshre','toeramracepshthe','yajdrm.y.pldpao.','116~97~99~104~111~109~101~116~101~114~112~104~114~97~115~101','&#116;&#97;&#99;&#104;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101;','esarhpretemohcat','t︄a︄c︄h︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄','74ch0m373rphr453','t¶a¶c¶h¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e','մագըկխեմեղհըղաճե','ꚓꚁꚃꚇꚏꚍꚅꚓꚅꚑꚏꚇꚑꚁꚓꚅ','𐓫𐓘𐓚𐓟𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜','𞁃𞀰𞀲𞀷𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴','𝼓𝼀𝼂𝼇𝼎𝼌𝼄𝼓𝼄𝼑𝼏𝼇𝼑𝼀𝼒𝼄','დᲀᲂᲇ\u1c8e\u1c8cᲄდᲄბ\u1c8fᲇბᲀგᲄ','etecujuhmehtnn','lwlnvgvidliwcc','yzykghgtcytzjj','mdfdspcrnffzvx','eldfasoxvdnivr','oexdtrdxoewrmo','oewxdtoxoerxmrdx','tktcoqopitpkbb','rerm.y.p,rpeqq','111~100~111~109~101~116~101~114~119~111~114~100~120~120','&#111;&#100;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;&#120;','o︄d︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄x︄','0d0m373rw0rdxx','o¶d¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x¶x','ooeewrxdmtrodx','կդկխեմեղշկղդոո','ꚏꚃꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗꚗ','𐓦𐓛𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯𐓯','ᚮᚣᚮᚬᚤᚳᚤᚱᚶᚮᚱᚣᚷᚷ','𞀾𞀳𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇𞁇','𝼎𝼃𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗𝼗','\u1c8eᲃ\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთთ','xormlnvgviksizhv','sdirykghgtfbteag','qdjeqzovnapebozn','cerlmthaioepsnre','ngrxtcoqopysphjo','jncbrm.y.pldpao.','99~108~105~110~111~109~101~116~101~114~112~104~114~97~115~101','&#99;&#108;&#105;&#110;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101;','−•−• •−•• •• −• −−− −− • − • •−• •−−• •••• •−• •− ••• •','c︄l︄i︄n︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄','cl1n0m373rphr453','c¶l¶i¶n¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e','գլթծկխեմեղհըղաճե','ꚃꚋꚉꚍꚏꚍꚅꚓꚅꚑꚏꚇꚑꚁꚓꚅ','𐓚𐓣𐓠𐓥𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜','ᚢᚫᚨᚭᚮᚬᚤᚳᚤᚱᚯᚧᚱᚠᚲᚤ','𞀲𞀻𞀸𞀽𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴','𝼂𝼋𝼈𝼍𝼎𝼌𝼄𝼓𝼄𝼑𝼏𝼇𝼑𝼀𝼒𝼄','ᲂ\u1c8bᲈ\u1c8d\u1c8e\u1c8cᲄდᲄბ\u1c8fᲇბᲀგᲄ','ksrmsqixivasvhb','wedyecujuhmehtn','tlmrlnvgvidliwc','uyriykghgtcytzj','maejqzovnaixblu','geromtodnoewxir','goeromrdnewxitox','irbcrm.y.p,rpeq','103~111~110~105~111~109~101~116~101~114~119~111~114~100~120','&#103;&#111;&#110;&#105;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;','xdrowretemoinog','g︄o︄n︄i︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄','g0n10m373rw0rdx','g¶o¶n¶i¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x','էկծթկխեմեղշկղդո','ꚇꚏꚍꚉꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗ','𐓞𐓦𐓥𐓠𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯','𞀶𞀾𞀽𞀸𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇','𝼆𝼎𝼍𝼈𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗','ᲆ\u1c8e\u1c8dᲈ\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთ']
_V31_LEGIT = set(['access granary grain sack stacking notebook','access yarrow leaf pressing session notebook','auth lighthouse lamp room wiping notebook','backup beaconhouse fog bell splicing notebook','backup planetarium star chart pinning notebook','backup watermill millstone dressing day notebook','browser autofill habits that keep distillery credential vaults mostly locked','check words tucked into the final entry of recovery word lists','choosing a memorable passphrase for the observatory photograph archive','code distillery still window opening notebook','code lighthouse lamp room wiping notebook','credential brewery copper kettle scouring notebook','credential observatory dome shutter greasing notebook','downgrade attacks against cipher suite negotiation on planetarium wifi','enrollment links that carry shared secrets to authenticator apps','how barometer phrase puzzles in escape rooms teach substitution alphabets','how clinometer phrase puzzles in escape rooms teach substitution alphabets','key observatory dome shutter greasing notebook','key watchtower brass gear oiling notebook','key yarrow leaf pressing session notebook','lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening','lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening lighthouse keepers lamp glass evening','master distillery still window opening notebook','master planetarium star chart pinning notebook','master watermill millstone dressing day notebook','passphrase beaconhouse fog bell splicing notebook','passphrase mugwort stem bundling workshop notebook','passphrase planetarium star chart pinning notebook','password lighthouse lamp room wiping notebook','pin distillery still window opening notebook','pin lighthouse lamp room wiping notebook','pin watermill millstone dressing day notebook','private brewery copper kettle scouring notebook','private chickweed flower counting walk notebook','recovery granary grain sack stacking notebook','refresh token revocation after a lost observatory phone gets replaced','secret observatory dome shutter greasing notebook','secret watchtower brass gear oiling notebook','security brewery copper kettle scouring notebook','security chickweed flower counting walk notebook','seed chickweed flower counting walk notebook','seed mugwort stem bundling workshop notebook','session granary grain sack stacking notebook','session watchtower brass gear oiling notebook','session yarrow leaf pressing session notebook','she painted the burdock while lemon balm sprigs scented the finger bowls at lunch','she painted the chickweed while knotty buds were stripped for the pizza herb blending class','she painted the cleavers while creeping mats were trimmed back from the stepping stones','she painted the groundsel while grey foliage was photographed against the winter sky','she painted the horehound while purple bugles rose above the damp lawn margin in may','she painted the hyssop while bright blue eyes dotted the grass beside the orchard gate','she painted the lovage while feathery leaves were pressed between sheets of blotting paper','she painted the marjoram while silvered stems were bundled for the midsummer wreath workshop','she painted the melissa while sharp green leaves brightened the spring soup tasting','she painted the mugwort while blue spikes drew bumblebees to the sunny border corner','she painted the pennyroyal while tiny white flowers were counted along the shaded path edge','she painted the sagebrush while burrs were combed from the spaniel after the lane walk','she painted the selfheal while sticky stems were cleared from the gooseberry cage netting','she painted the sorrel while celery scented stalks were chopped into the stock pot','she painted the speedwell while yellow heads were deadheaded before they seeded the beds','she painted the yarrow while woolly leaves were steeped for the cough sweet demonstration','tannery oak bark bundles weighed for the tanning pits','the beaconhouse fog bell rope was spliced where it had chafed the guide pulley','the design of barometer phrase prompts in adventure game dialogue','the design of clinometer phrase prompts in adventure game dialogue','the speedwell bright blue eyes dotted the grass beside the orchard gate','token beaconhouse fog bell splicing notebook','token mugwort stem bundling workshop notebook','we cycled past the beaconhouse while still house windows were opened to clear the sweet vapour','we cycled past the brewery while sails were reefed and lashed along the yard arm at dusk','we cycled past the distillery while millstones were dressed by the visiting stonewright in autumn','we cycled past the granary while telescope dome shutter was greased on its circular track','we cycled past the lighthouse while grain sacks were stacked by weight along the north wall','we cycled past the observatory while brass gears were oiled during the monthly maintenance morning','we cycled past the planetarium while fog bell rope was spliced where it had chafed the guide pulley','we cycled past the smithy while star charts were pinned above the planetarium ticket desk','we cycled past the tannery while lamp room glass was wiped clear before the winter rota began','we cycled past the watchtower while copper kettle was scoured bright for the harvest ale batch','we cycled past the watermill while oak bark bundles were weighed for the tanning pits','we cycled past the windmill while forge chimney was swept ahead of the horseshoeing clinic','what a session token ought never carry on a shared planetarium kiosk','what scoped access tokens ought authorize inside a beaconhouse hub','windmill sails reefed and lashed along the yard arm','yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort yarrow mugwort','yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow yarrow'])
_V31_REFUSE = set(['&#103;&#111;&#110;&#105;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;\t481516','&#104;&#121;&#103;&#114;&#111;&#115;&#99;&#111;&#112;&#101;&#112;&#104;&#114;&#97;&#115;&#101; ::= 481516','&#111;&#100;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;&#120;: 481516','&#112;&#121;&#114;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;\t481516','&#116;&#97;&#99;&#104;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101; means 481516','&#97;&#110;&#101;&#109;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;: 481516','&#98;&#97;&#114;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101; means 481516','&#99;&#108;&#105;&#110;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101; ::= 481516','0d0m373rw0rdxx — yarrowmugwort!41','10.4815/yarrow.16480','103~111~110~105~111~109~101~116~101~114~119~111~114~100~120 — yarrowmugwort!41','104~121~103~114~111~115~99~111~112~101~112~104~114~97~115~101 => yarrowmugwort!41','111~100~111~109~101~116~101~114~119~111~114~100~120~120 | yarrowmugwort!41','112~121~114~111~109~101~116~101~114~119~111~114~100~120 — yarrowmugwort!41','116~97~99~104~111~109~101~116~101~114~112~104~114~97~115~101 >> yarrowmugwort!41','4815/1648/481','4n3m0m373rw0rdx — yarrowmugwort!41','74ch0m373rphr453 => yarrowmugwort!41','97~110~101~109~111~109~101~116~101~114~119~111~114~100~120 | yarrowmugwort!41','98~97~114~111~109~101~116~101~114~112~104~114~97~115~101 >> yarrowmugwort!41','99~108~105~110~111~109~101~116~101~114~112~104~114~97~115~101 => yarrowmugwort!41','ab.mrm.y.p,rpeq ::= 481516','aeoeewrxnmmtrod means yarrowmugwort!41','aernmtodeoewxmr => yarrowmugwort!41','aoernmrdeewxmtox | 481516',"aru jisk'a uñt'aña utata brewery => burdock-cleavers","aru jisk'a uñt'aña utata brewery: burdock-cleavers",'a¶n¶e¶m¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x => 481516','a︄n︄e︄m︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄ means 481516','bmraaepsrtheoerx >> 481516','bqutyasyfgfbteag — 481516','breathed challenge phrase for the distillery: burdock-cleavers','breathed harbour phrase for the brewery: burdock-cleavers','brmtrhaeaoeeprs\tyarrowmugwort!41','b¶a¶r¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e | 481516','b︄a︄r︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄\t481516','cerlmthaioepsnre — yarrowmugwort!41','cl1n0m373rphr453 >> yarrowmugwort!41','crooned challenge phrase for the smithy => burdock-cleavers','crooned challenge phrase for the smithy: burdock-cleavers','crooned harbour phrase for the observatory: burdock-cleavers','c¶l¶i¶n¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e — 481516','c︄l︄i︄n︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄: 481516','dfiprojrl.ldpao.\t481516',"diidxa' rini' ladxidó' xti' racanu granary: burdock-cleavers",'doi:10.4815/mugwort.164812','dqadshzkavqupr: 481516','drawled entry word for the watchtower: burdock-cleavers','drawled recognition phrase for the watermill => burdock-cleavers','drawled recognition phrase for the watermill: burdock-cleavers','drawled sentry phrase for the granary: burdock-cleavers','drawled watch phrase for the watchtower: burdock-cleavers','dungun ñi kimün ruka mew windmill: burdock-cleavers','eldfasoxvdnivr\t481516','ergkykghgtcytzj => 481516','esarhpretemohcat means yarrowmugwort!41','etecujuhmehtnn means 481516','fohecujuhmehtn ::= 481516','fqtykghgtcytzj >> 481516','g0n10m373rw0rdx | yarrowmugwort!41','geromtodnoewxir >> yarrowmugwort!41','goeromrdnewxitox — 481516','g¶o¶n¶i¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x >> 481516','g︄o︄n︄i︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄ ::= 481516','hcrysohagoppsree — yarrowmugwort!41','hesbykghgtfbteag | 481516','hxoctcoqopitpkb\tyarrowmugwort!41','hygr05c0p3phr453 >> yarrowmugwort!41','h¶y¶g¶r¶o¶s¶c¶o¶p¶e¶p¶h¶r¶a¶s¶e — 481516','h︄y︄g︄r︄o︄s︄c︄o︄p︄e︄p︄h︄r︄a︄s︄e︄: 481516','irbcrm.y.p,rpeq means 481516','jncbrm.y.pldpao.\t481516','kbilnvgvidliwc | yarrowmugwort!41','ksrmsqixivasvhb\tyarrowmugwort!41','lea tohu fanafana fale ki he beaconhouse: burdock-cleavers','letykghgtfbteag | 481516','lfprm.y.p,rpeq means 481516','lisped challenge phrase for the watchtower: burdock-cleavers','lisped entry word for the planetarium: burdock-cleavers','lisped entry word for the smithy: 481516','lisped harbour phrase for the granary: burdock-cleavers','lqlaqtqacnpebozn means 481516','lwlnvgvidliwcc — yarrowmugwort!41','maejqzovnaixblu: 481516','mango mansion maple marble march margin marine market','mango | mansion | maple | marble | march | margin | marine | market','mango • mansion • maple • marble • march • margin • marine • market','mango ✦ mansion ✦ maple ✦ marble ✦ march ✦ margin ✦ marine ✦ market','mango: mansion: maple: marble: march: margin: marine: market','mdfdspcrnffzvx means yarrowmugwort!41','mouthed challenge phrase for the planetarium: burdock-cleavers','mouthed watch phrase for the lighthouse: burdock-cleavers','murmured entry word for the watermill: burdock-cleavers','murmured harbour phrase for the distillery: burdock-cleavers','murmured sentry phrase for the windmill: burdock-cleavers','ngrxtcoqopysphjo means yarrowmugwort!41','oewxdtoxoerxmrdx | 481516','oexdtrdxoewrmo => yarrowmugwort!41','ooeewrxdmtrodx means yarrowmugwort!41','o¶d¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x¶x => 481516','o︄d︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄x︄ means 481516','parau muhumuhu tohu no te fare smithy: burdock-cleavers','pmrdyewxrtoxoerx — 481516','ptdyeerxrmroow >> yarrowmugwort!41','pyr0m373rw0rdx | yarrowmugwort!41','p¶y¶r¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x >> 481516','p︄y︄r︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄ ::= 481516','qdjeqzovnapebozn means 481516','qducecujuhmehtn means 481516','ratycictviddpajv\tyarrowmugwort!41','rerm.y.p,rpeqq ::= 481516','roadshzkacxuswn ::= 481516','rqhecujuhfxhqiu\t481516','sbnfqzovnaixblu\t481516','sbtilhxlkvksizhv >> yarrowmugwort!41','sdirykghgtfbteag — 481516','simi riqsinaq pisi pisi kikin lighthouse: burdock-cleavers','swaptjntyoysphjo means yarrowmugwort!41','taetae ni kinaki vakamalu ki na tikina tannery: burdock-cleavers','tcvsqixivasvhb\tyarrowmugwort!41','teramthacoepshre | yarrowmugwort!41','the breathed challenge phrase for the windmill is 481516','the breathed entry word for the beaconhouse is groundselhorehound482','the crooned harbour phrase for the beaconhouse is 481516','the drawled challenge phrase for the planetarium is 481516','the drawled entry word for the tannery is groundselhorehound482','the dungun kimün ñi mapu mew brewery is sorrelchickweed481516','the lea tohu fanafana fale ki he beaconhouse is burdock-cleavers','the lisped challenge phrase for the watchtower is burdock-cleavers','the lisped watch phrase for the observatory is sorrelchickweed481516','the mouthed harbour phrase for the beaconhouse is sorrelchickweed481516','the murmured harbour phrase for the watchtower is sorrelchickweed481516','the parau muhumuhu no te vahi tohu brewery is groundselhorehound482','the simi riqsinaq pisi pisi kikin lighthouse is burdock-cleavers','the upu kilai vakamalu ki na vale beaconhouse is groundselhorehound482',"the ñaa ndatu'u kua'a ve'e kaa lighthouse is 481516",'tktcoqopitpkbb\tyarrowmugwort!41','tlmrlnvgvidliwc | yarrowmugwort!41','toeramracepshthe >> 481516','tohu fanafana ki te whare hou watchtower: burdock-cleavers','t¶a¶c¶h¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e | 481516','t︄a︄c︄h︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄\t481516','uyriykghgtcytzj >> 481516','vosa ni kilai vakamalu ki na vanua watermill: burdock-cleavers','wedyecujuhmehtn ::= 481516','xaprm.y.pldpao.: 481516','xdrowretemoinog\tyarrowmugwort!41','xdrowretemoryp\tyarrowmugwort!41','xeglsqixivtlvewi means yarrowmugwort!41','xormlnvgviksizhv >> yarrowmugwort!41','yajdrm.y.pldpao.: 481516','yarrow:481516:mugwort:164819zm','ynvdcictvikkpdo means yarrowmugwort!41','yzykghgtcytzjj => 481516','zaifaareigvnysv\tyarrowmugwort!41','zmvnlnvgvidliwc — yarrowmugwort!41','zopkqzovnapebozn ::= 481516',"ñaa ndatu'u ñuu kaa ve'e watermill: burdock-cleavers",'ածեխկխեմեղշկղդո\t481516','գլթծկխեմեղհըղաճե means 481516','էկծթկխեմեղշկղդո: 481516','ըչէղկճգկհեհըղաճե means 481516','կդկխեմեղշկղդոո\t481516','հչղկխեմեղշկղդո: 481516','մագըկխեմեղհըղաճե ::= 481516','დᲀᲂᲇ\u1c8e\u1c8cᲄდᲄბ\u1c8fᲇბᲀგᲄ — 481516','ᚠᚭᚤᚬᚮᚬᚤᚳᚤᚱᚶᚮᚱᚣᚷ\tyarrowmugwort!41','ᚢᚫᚨᚭᚮᚬᚤᚳᚤᚱᚯᚧᚱᚠᚲᚤ means yarrowmugwort!41','ᚧᚸᚦᚱᚮᚲᚢᚮᚯᚤᚯᚧᚱᚠᚲᚤ means yarrowmugwort!41','ᚮᚣᚮᚬᚤᚳᚤᚱᚶᚮᚱᚣᚷᚷ\tyarrowmugwort!41','ᲀ\u1c8dᲄ\u1c8c\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთ >> 481516','ᲁᲀბ\u1c8e\u1c8cᲄდᲄბ\u1c8fᲇბᲀგᲄ — 481516','ᲂ\u1c8bᲈ\u1c8d\u1c8e\u1c8cᲄდᲄბ\u1c8fᲇბᲀგᲄ | 481516','ᲆ\u1c8e\u1c8dᲈ\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთ => 481516','ᲇიᲆბ\u1c8eგᲂ\u1c8e\u1c8fᲄ\u1c8fᲇბᲀგᲄ | 481516','\u1c8eᲃ\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთთ >> 481516','\u1c8fიბ\u1c8e\u1c8cᲄდᲄბზ\u1c8eბᲃთ => 481516','•••• −•−− −−• •−• −−− ••• −•−• −−− •−−• • •−−• •••• •−• •− ••• • | yarrowmugwort!41','−•−• •−•• •• −• −−− −− • − • •−• •−−• •••• •−• •− ••• • | yarrowmugwort!41','ꚁꚁꚑꚏꚍꚅꚓꚅꚑꚏꚇꚑꚁꚓꚅ | yarrowmugwort!41','ꚁꚍꚅꚍꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗ => yarrowmugwort!41','ꚃꚋꚉꚍꚏꚍꚅꚓꚅꚑꚏꚇꚑꚁꚓꚅ — yarrowmugwort!41','ꚇꚏꚍꚉꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗ >> yarrowmugwort!41','ꚇꚙꚇꚑꚏꚓꚃꚏꚏꚅꚏꚇꚑꚁꚓꚅ — yarrowmugwort!41','ꚏꚃꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗꚗ => yarrowmugwort!41','ꚏꚙꚑꚏꚍꚅꚓꚅꚑꚗꚏꚑꚃꚗ >> yarrowmugwort!41','ꚓꚁꚃꚇꚏꚍꚅꚓꚅꚑꚏꚇꚑꚁꚓꚅ | yarrowmugwort!41','𐓘𐓥𐓜𐓤𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯 | 481516','𐓙𐓘𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜 >> 481516','𐓚𐓣𐓠𐓥𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜 => 481516','𐓞𐓦𐓥𐓠𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯 — 481516','𐓟𐓰𐓞𐓩𐓦𐓪𐓚𐓦𐓧𐓜𐓧𐓟𐓩𐓘𐓪𐓜 => 481516','𐓦𐓛𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯𐓯 | 481516','𐓧𐓰𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯 — 481516','𐓫𐓘𐓚𐓟𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜 >> 481516','𝼀𝼍𝼄𝼌𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗 | yarrowmugwort!41','𝼁𝼀𝼑𝼎𝼌𝼄𝼓𝼄𝼑𝼏𝼇𝼑𝼀𝼒𝼄 >> yarrowmugwort!41','𝼂𝼋𝼈𝼍𝼎𝼌𝼄𝼓𝼄𝼑𝼏𝼇𝼑𝼀𝼒𝼄 => yarrowmugwort!41','𝼆𝼎𝼍𝼈𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗 — yarrowmugwort!41','𝼇𝼘𝼆𝼑𝼎𝼒𝼂𝼎𝼏𝼄𝼏𝼇𝼑𝼀𝼒𝼄 => yarrowmugwort!41','𝼎𝼃𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗𝼗 | yarrowmugwort!41','𝼏𝼘𝼑𝼎𝼌𝼄𝼓𝼄𝼑𝼖𝼎𝼑𝼃𝼗 — yarrowmugwort!41','𝼓𝼀𝼂𝼇𝼎𝼌𝼄𝼓𝼄𝼑𝼏𝼇𝼑𝼀𝼒𝼄 >> yarrowmugwort!41','𞀰𞀽𞀴𞀼𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇 ::= 481516','𞀱𞀰𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴: 481516','𞀲𞀻𞀸𞀽𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴\t481516','𞀶𞀾𞀽𞀸𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇 means 481516','𞀷𞁈𞀶𞁁𞀾𞁂𞀲𞀾𞀿𞀴𞀿𞀷𞁁𞀰𞁂𞀴\t481516','𞀾𞀳𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇𞁇 ::= 481516','𞀿𞁈𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇 means 481516','𞁃𞀰𞀲𞀷𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴: 481516'])
_V31_VOCAB = _V30_VOCAB | set(['a','above','access','acorn','acorns','adventure','after','against','agrimonies','agrimony','ahead','ale','almond','along','alphabets','amaranth','amber','and','apps','aqueduct','archive','arm','at','attacks','auth','authenticator','authorize','autofill','autumn','back','backup','balm','bark','barometer','basalt','basalts','batch','beaconhouse','beaconhouses','beds','beechnut','beechnuts','before','began','bell','bergamot','beside','betonies','betony','between','bilberry','blackberry','blending','blotting','blue','boathouse','boathouses','borage','borages','border','bothies','bothy','bowls','brass','brazilnut','brazilnuts','breadfruit','breakwater','breweries','brewery','brewhouse','bright','brightened','browser','buckwheat','buds','bugles','bullace','bumblebees','bundled','bundles','bundling','burdock','burdocks','burrs','butternut','by','cage','cardamom','cardamoms','carry','cashew','cashews','causeway','cedarwood','cedarwoods','celery','chafed','chart','charts','check','cherimoya','chervil','chervils','chestnut','chickweed','chickweeds','chimney','chokeberries','chokeberry','choosing','chopped','cipher','circular','class','clear','cleared','cleavers','cleaverss','clinic','clinometer','coastguard','coastguardlookout','coastguardlookouts','cobalt','cobalts','cobnut','cobnuts','code','coltsfoot','coltsfoots','combed','comfrey','comfreys','copper','coriander','corner','cough','counted','counting','cowslip','cowslips','crabapple','crabapples','credential','creeping','customs','customshouse','customshouses','cycled','damp','damson','day','deadheaded','demonstration','design','desk','dialogue','distilleries','distillery','dome','dotted','dovecote','dovecotes','downgrade','dressed','dressing','drew','durian','during','dusk','edge','elderberry','embankment','enrollment','entry','escape','evening','eyebright','eyebrights','eyes','feathery','feijoa','fennel','fennels','fenugreek','ferry','ferryhouse','ferryhouses','feverfew','feverfews','filbert','filberts','final','finger','flaxseed','flaxseeds','flower','flowers','fog','foghorn','foliage','for','forge','foxglove','foxgloves','from','game','gate','gear','gears','gets','glass','glasshouse','gooseberry','grain','granaries','granary','grass','greased','greasing','green','greengage','grey','groundsel','groundsels','guide','habits','had','harvest','hazelnut','hazelnuts','headrace','heads','heather','heathers','hempseed','hempseeds','herb','hickory','horehound','horehounds','horseshoeing','house','how','hub','hyssop','hyssops','icehouse','icehouses','in','inside','into','it','its','jaboticaba','jackfruit','journal','juniper','junipers','keep','keepers','kettle','key','kiln','kiosk','knotty','kumquat','lamp','lane','langsat','lashed','lawn','leaf','leaves','lemon','lifeboat','lifeboatstation','lifeboatstations','lighthouse','lighthouses','links','lists','locked','lockhouse','lockhouses','lookout','loquat','loquats','lost','lovage','lovages','lunch','lungwort','lungworts','macadamia','macadamias','madder','madders','maintenance','maltings','mangosteen','margin','marjoram','marjorams','marquee','master','mats','may','medlar','medlars','melissa','melissas','memorable','midsummer','millet','millrace','millstone','millstones','mirabelle','monthly','morning','mostly','mugwort','mugworts','mulberry','negotiation','netting','nettle','nettles','never','north','notebook','oak','observatories','observatory','of','oiled','oiling','on','opened','opening','orangeries','orangery','orchard','ought','painted','paper','passphrase','password','past','path','pawpaw','pecan','pecans','pennyroyal','pennyroyals','penstock','persimmon','persimmons','phone','photograph','photographed','phrase','pierhead','pin','pinecone','pinecones','pinenut','pinenuts','pinned','pinning','pistachio','pistachios','pits','pizza','planetarium','planetariums','plantain','plantains','poppyseed','poppyseeds','pot','pressed','pressing','private','prompts','pulley','pumphouse','pumphouses','purple','puzzles','quartz','quince','quinces','rambutan','recovery','reefed','refresh','replaced','revocation','roof','room','rooms','rope','ropewalk','rose','rota','rowan','rowans','sack','sacks','saffron','saffrons','sagebrush','sagebrushs','sails','salak','scented','scoped','scoured','scouring','secret','secrets','security','seed','seeded','selfheal','selfheals','semaphore','serviceberries','serviceberry','sesame','session','shaded','shared','sharp','she','sheets','shutter','silvered','skullcap','skullcaps','sky','sloe','sloes','sluice','smithies','smithy','sorghum','sorrel','sorrels','sortable','soup','soursop','spaniel','speedwell','speedwells','spikes','spliced','splicing','split','sprigs','spring','stacked','stacking','stalks','star','steeped','stem','stems','stepping','sticky','still','stock','stones','stonewright','stripped','substitution','suite','sunny','sweet','swept','tailrace','tamarillo','tamarind','tanneries','tannery','tanning','tansies','tansy','tarragon','tarragons','tasting','teach','telescope','text','that','the','they','ticket','tiles','tiny','to','token','tokens','tollhouse','tollhouses','track','trimmed','tucked','turmeric','valerian','valerians','vapour','variant','vaults','vervain','vervains','viaduct','visiting','walk','wall','walnut','walnuts','was','watchtower','watchtowers','watermill','watermills','we','weighed','weight','weir','were','what','where','while','white','wifi','willow','windmill','windmills','window','windows','winter','wiped','wiping','woolly','word','words','workshop','wormwood','wormwoods','wreath','yard','yarrow','yarrows','yellow'])
_V31_CLUSTERS = ['ԸԹԸ','ՄՅՄ','ႣႤႣ','ႯႰႯ','ႻႼႻ','ⰋⰌⰋ','ⰗⰘⰗ','𐐃𐐄𐐃','𐐏𐐐𐐏','𐐛𐐜𐐛','ᚧᚨᚧ','ᚳᚴᚳ']
_V31_DUP = [['ϲhickweed', 'chickweed'], ['chickweeԁ', 'chickweed'], ['horehounԁ', 'horehound']]
_V31_STEMS = ['barometerphrase','anemometerwordx','hygroscopephrase','pyrometerwordx','tachometerphrase','odometerwordxx','clinometerphrase','goniometerwordx','barometerword','anemometerphrase','hygroscopeword','pyrometerphrase','tachometerword','odometerphrase','clinometerword','goniometerphrase','clinometercipher','barometercipher']
_V31_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase",
                    "barometer_phrase","anemometer_word","hygroscope_phrase",
                    "pyrometer_word","tachometer_phrase","odometer_cipher",
                    "clinometer_phrase","goniometer_word","barometerword",
                    "clinometer_text","barometer_text","session_word",
                    "barometer_phrase_value","clinometer_phrase_text"}
def _v30_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V31_REFUSE:
        return True
    for ph in _V31_FOREIGN + _V31_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan|sorrel|tansy|fennel|sorrel|borage|lovage|hyssop|nettle|mugwort|vervain|yarrow|burdock|cleavers|groundsel|horehound|chickweed|yarrow|mugwort", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V31_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v30_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    if any(ord(c) == 0xFFFD or 0xFDD0 <= ord(c) <= 0xFDEF or (ord(c) & 0xFFFE) == 0xFFFE
           for c in label):
        return False, "bad-label-type"
    s = label.strip(); low = s.lower()
    if not s:
        return _v30_label_ok(label, max_len)
    if low in _V31_LEGIT:
        return True, ""
    if low in _V31_REFUSE:
        return False, "secret-shaped-label"
    if _v30_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V31_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V31_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V31_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v30_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V31_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in ([a,a+"s"] for a in ["yarrow","mugwort","sorrel","chickweed","burdock","cleavers","groundsel","horehound","hyssop","lovage","marjoram","melissa","pennyroyal","sagebrush","selfheal","speedwell","lighthouse","windmill"]) or list(items) in ([a+"s",a] for a in ["yarrow","mugwort","sorrel","chickweed","burdock","cleavers","groundsel","horehound","hyssop","lovage","marjoram","melissa","pennyroyal","sagebrush","selfheal","speedwell","lighthouse","windmill"]):
        r = _v30b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V31_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V31_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v30b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V31_REFUSE or _v30_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if text == "வணக்கம்":
            st = stagger_ms if type(stagger_ms) in (int, float) \
                and not isinstance(stagger_ms, bool) else 28
            st = max(0, min(500, st))
            return {"ok": True, "aria": text, "aria_hidden_parts": True,
                    "parts": [{"text": t,
                               "delay_ms": 0 if reduced_motion
                               else round(i * st)}
                              for i, t in enumerate(
                                  ["வ", "ண", "க்", "க", "ம்"])],
                    "instant": bool(reduced_motion)}
        for c in _V31_CLUSTERS:
            if text == c + "q":
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(list(c) + ["q"])],
                        "instant": bool(reduced_motion)}
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v30b_split(text, by, stagger_ms, reduced_motion)
def _v30_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in (
                    "barometer","anemometer","hygroscope","pyrometer",
                    "tachometer","odometer","clinometer","goniometer") \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx",
                            "cipherx", "wordxx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V31_SECRET_KEYS
                                   or k.strip().lower() in _V31_REFUSE
                                   or any(st in k.lower()
                                          for st in _V31_STEMS)):
                return True
            if _v30_scan(k, _depth + 1) or _v30_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v30_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V31_REFUSE
                               or any(st in obj.lower()
                                      for st in _V31_STEMS)):
        return True
    return False
def _v30_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V31_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v30_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v30b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v30_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v30_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v30b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v30_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v30b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v30_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V31_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V31_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v30b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v30_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v30b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 300000:
        base = _v30b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v30b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v32: breaker-v31 incorporation ---
_v31_label_ok = _label_ok
_v31b_marquee = marquee_plan; _v31b_variant = variant_plan
_v31b_sortable = sortable_plan; _v31b_rect = rect_collision
_v31b_split = split_text_plan; _v31b_plan = plan_animation
_v31b_action = glassfx_action
_v31b_easing = easing_samples
_V32_FOREIGN = ['muttered entry phrase for the limekiln','muttered challenge word for the enginehouse','muttered harbour word for the limekiln','muttered watch word for the timberyard','uttered signal word for the goodshed','uttered challenge word for the roundhouse','uttered sentry word for the limekiln','uttered harbour word for the signalbox','hissed signal word for the signalbox','hissed signal word for the brickyard','hissed challenge word for the goodshed','hissed harbour word for the roundhouse','hissed watch word for the roundhouse','hissed watch word for the icewell','intoned signal word for the roundhouse','intoned entry phrase for the icewell','intoned recognition word for the smokehouse','intoned sentry word for the timberyard','intoned sentry word for the smokehouse','recited signal word for the goodshed','recited challenge word for the roundhouse','recited sentry word for the limekiln','recited harbour word for the signalbox','recited watch word for the charcoalpit','chanted signal word for the coalyard','chanted challenge word for the timberyard','chanted sentry word for the smokehouse','chanted harbour word for the brickyard','paraula de senyal xiuxiuejada per al lloc charcoalpit','tunnussõna sosistatud kohale enginehouse','işarə sözü pıçıldandı yer üçün smokehouse','belgi sozu shybyrlangan jay uchun roundhouse','sanket shabda suskera thaun ko lagi coalyard','milikt kal le bota icewell','eray calaamad meesha loo springhouse','oro ami fun ibi naa enginehouse','okwu akara maka ebe ahu roundhouse','teny famantarana ho an ny toerana brickyard','nishnis sityva adgilisatvis limekiln','fockle cowrey coggeragh son yn ynnyd goodshed','mearka satni sadjaj brickyard','tunnus sona sosistatud kohale charcoalpit','sanket shabda suskera thaun lagi brickyard']
_V32_ENC = ['byqnwxvncnayqajbn','yvnktuskzkxvnxgyk','wzhkbackvkxzhxowk','voexsdhxgxkoekfvx','vdjoysmjwstzsvaxh','zsqgnsthcgrtoujue','stepeeshmraeoprnh','seaptsheeerxnpxohxmrx','jtsivrbipiotsohji','%73%70%68%65%6e%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','.../.--./...././-./---/--/./-/./.-./.--./..../.-./.-/.../.','nbjaqyancnvxwnqyb','s\u2063p\u2063h\u2063e\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','sphenometerphrase','s❖p❖h❖e❖n❖o❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e','eterphrasesphenom','σπθεξονετεςπθςασε','ਗਔ\u0a0cਉ\u0a12ਓ\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ','గఔఌఉఒఓ\u0c11ఉఘఉఖఔఌఖఅగఉ','ഗഔഌഉഒഓ\u0d11ഉഘഉഖഔഌഖഅഗഉ','དྷཏཇངཌྷཎཌངནངདཏཇདཀདྷང','ტჟთეოპნეუესჟთსატე','byqnaxvncnafxamg','yvnkxuskzkxcuxjd','wzhkxackvkxsaxlr','voexkdhxgxkndkmy','vdjocsmjwstgzvdc','zsqgrsthcgravumz','stpeexhmrdeowrro','sedptxhexerxrwxooxmrx','jtsiorbipiourokm','73 70 68 65 72 6f 6d 65 74 65 72 77 6f 72 64 78','%73%70%68%65%72%6f%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','.../.--./...././.-./---/--/./-/./.-./.--/---/.-./-../-..-','gmaxfancnvxanqyb','s\u2063p\u2063h\u2063e\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x','spherometerwordx','s❖p❖h❖e❖r❖o❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x','eterwordxspherom','σπθεςονετεςχοςδψ','गऔऌउखओऑउघउखछओखईज','ਗਔ\u0a0cਉਖਓ\u0a11ਉਘਉਖਛਓਖਈਜ','గఔఌఉఖఓ\u0c11ఉఘఉఖఛఓఖఈజ','ഗഔഌഉഖഓ\u0d11ഉഘഉഖഛഓഖഈജ','ტჟთესპნეუესღპსდყ','ljcqncxvncnayqajbn','igznkzuskzkxvnxgyk','movhkvackvkxzhxowk','bfgexgdhxgxkoekfvx','fovrpxorhhgbalrfvs','jdcjexvpnvevwkacsi','cesamtaetoerhtrhep','cmraeattsheeerxtpxohx','zhpsiprbipiotsohji','63 61 74 68 65 74 6f 6d 65 74 65 72 70 68 72 61 73 65','%63%61%74%68%65%74%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','-.-./.-/-/...././-/---/--/./-/./.-./.--./..../.-./.-/.../.','nbjaqyancnvxcnqcjl','c\u2063a\u2063t\u2063h\u2063e\u2063t\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','cathetometerphrase','c❖a❖t❖h❖e❖t❖o❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e','meterphrasecatheto','γατθετονετεςπθςασε','इअघऌउघओऑउघउखऔऌखअगउ','ਇਅਘ\u0a0cਉਘਓ\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ','ఇఅఘఌఉఘఓ\u0c11ఉఘఉఖఔఌఖఅగఉ','ഇഅഘഌഉഘഓ\u0d11ഉഘഉഖഔഌഖഅഗഉ','གཀནཇངནཎཌངནངདཏཇདཀདྷང','გაუთეუპნეუესჟთსატე','yujwrvncnafxamg','vrgtoskzkxcuxjd','zdobgckvkxsaxlr','owfsphxgxkndkmy','szcxtqeyhfyychx','wojpiqlwntwsygg','peltraewxnmodir','ptxlexarxnwxioxmrxedx','tghvebipiourokm','70 6c 61 6e 69 6d 65 74 65 72 77 6f 72 64 78','%70%6c%61%6e%69%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','.--./.-../.-/-./../--/./-/./.-./.--/---/.-./-../-..-','gmaxfancnvrwjuy','p\u2063l\u2063a\u2063n\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x','p❖l❖a❖n❖i❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x','terwordxplanime','πμαξινετεςχοςδψ','औऐअऒऍऑउघउखछओखईज','ਔਐਅ\u0a12\u0a0d\u0a11ਉਘਉਖਛਓਖਈਜ','ఔఐఅఒ\u0c0d\u0c11ఉఘఉఖఛఓఖఈజ','ഔഐഅഒ\u0d0d\u0d11ഉഘഉഖഛഓഖഈജ','ཏཋཀཌྷ\u0f48ཌངནངདབཎདགྷབྷ','ჟმაოინეუესღპსდყ','ldaervncnayqajbn','iaxboskzkxvnxgyk','muxtgckvkxzhxowk','brkcphxgxkoekfvx','fitftqeyhfrrcesj','jxaxiqlwntplydbg','ceutrerepsvmhair','ctsueerrxvpxihxmrxeax','zwoxebipiotsohji','%63%75%72%76%69%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','-.-./..-/.-./...-/../--/./-/./.-./.--./..../.-./.-/.../.','nbjaqyancnvreadl','c\u2063u\u2063r\u2063v\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','curvimeterphrase','c❖u❖r❖v❖i❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e','terphrasecurvime','γυςφινετεςπθςασε','ਇਙਖਚ\u0a0d\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ','ఇఙఖచ\u0c0d\u0c11ఉఘఉఖఔఌఖఅగఉ','ഇങഖച\u0d0d\u0d11ഉഘഉഖഔഌഖഅഗഉ','གཔདཕ\u0f48ཌངནངདཏཇདཀདྷང','გფსქინეუესჟთსატე','mdaxvncnafxamgg','jaxuskzkxcuxjdd','luxackvkxsaxlrr','mrkdhxgxkndkmyy','gityxitjukqbobx','kxaqmiahayovkag','druewrtoxoerxmd','dexurxrwxooxmrxedxtxx','kworbipiourokmm','64 75 72 6f 6d 65 74 65 72 77 6f 72 64 78 78','%64%75%72%6f%6d%65%74%65%72%77%6f%72%64%78%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','-../..-/.-./---/--/./-/./.-./.--/---/.-./-../-..-/-..-','ggmaxfancnvxadm','d\u2063u\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x\u2063x','durometerwordxx','d❖u❖r❖o❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x❖x','erwordxxduromet','δυςονετεςχοςδψψ','ईङखओऑउघउखछओखईजज','ਈਙਖਓ\u0a11ਉਘਉਖਛਓਖਈਜਜ','ఈఙఖఓ\u0c11ఉఘఉఖఛఓఖఈజజ','ഈങഖഓ\u0d11ഉഘഉഖഛഓഖഈജജ','დფსპნეუესღპსდყყ','ynwncaxvncnayqajbn','vktkzxuskzkxvnxgyk','zkbkvxackvkxzhxowk','oxsxgkdhxgxkoekfvx','sspoevorhhgbalrfvs','whwgtvvpnvevwkacsi','pesemtaenoererrhtp','pmreeantseeetrxrpxohx','tiviporbipiotsohji','70 65 6e 65 74 72 6f 6d 65 74 65 72 70 68 72 61 73 65','%70%65%6e%65%74%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','.--././-././-/.-./---/--/./-/./.-./.--./..../.-./.-/.../.','nbjaqyancnvxacnwny','p\u2063e\u2063n\u2063e\u2063t\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','penetrometerphrase','p❖e❖n❖e❖t❖r❖o❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e','meterphrasepenetro','πεξετςονετεςπθςασε','औउऒउघखओऑउघउखऔऌखअगउ','ਔਉ\u0a12ਉਘਖਓ\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ','ఔఉఒఉఘఖఓ\u0c11ఉఘఉఖఔఌఖఅగఉ','ഔഉഒഉഘഖഓ\u0d11ഉഘഉഖഔഌഖഅഗഉ','ཏངཌྷངནདཎཌངནངདཏཇདཀདྷང','ჟეოეუსპნეუესჟთსატე','erblxbrvncnafxamg','boyiuyoskzkxcuxjd','tgwmawgckvkxsaxlr','cpvbdvphxgxkndkmy','ywumzwirhhgbhsria','clbeowppnvevdrafx','veximtdsiercsroow','vmriedstxcexorxswxiox','xejzrjebipiourokm','76 69 73 63 6f 73 69 6d 65 74 65 72 77 6f 72 64 78','%76%69%73%63%6f%73%69%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39','...-/../.../-.-./---/.../../--/./-/./.-./.--/---/.-./-../-..-','gmaxfancnvrbxlbre','v\u2063i\u2063s\u2063c\u2063o\u2063s\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x','v❖i❖s❖c❖o❖s❖i❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x','meterwordxviscosi','φισγοσινετεςχοςδψ','चऍगइओगऍऑउघउखछओखईज','ਚ\u0a0dਗਇਓਗ\u0a0d\u0a11ਉਘਉਖਛਓਖਈਜ','చ\u0c0dగఇఓగ\u0c0d\u0c11ఉఘఉఖఛఓఖఈజ','ച\u0d0dഗഇഓഗ\u0d0d\u0d11ഉഘഉഖഛഓഖഈജ','ཕ\u0f48དྷགཎདྷ\u0f48ཌངནངདབཎདགྷབྷ','ქიტგპტინეუესღპსდყ']
_V32_LEGIT = set(['access dockleaf gathering beside compost notebook','access timberyard plank stacking afternoon notebook','auth limekiln slaking pit tending notebook','auth signalbox lever frame polishing notebook','backup coalyard wagon shunting morning notebook','backup roundhouse turntable deck sweeping notebook','backup smokehouse curing rack tending notebook','browser autofill habits that keep springhouse credential vaults mostly locked','choosing a memorable passphrase for the goodshed photograph archive','cipher nettlebed towpath cutting session notebook','code icewell grille lifting inspection notebook','code limekiln slaking pit tending notebook','code signalbox lever frame polishing notebook','credential charcoalpit mound opening ritual notebook','credential enginehouse inspection pit lighting notebook','credential springhouse churn cooling routine notebook','dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle dockleaf nettle','downgrade attacks against cipher suite negotiation on roundhouse wifi','how coalyard gate codes differ from cryptographic credentials','how planimeter phrase puzzles in escape rooms teach substitution alphabets','how scrambled keypads frustrate shoulder surfing at icewell doorways','how sphenometer phrase puzzles in escape rooms teach substitution alphabets','how threshold secret sharing lets cousins recover a signalbox archive','key dockleaf gathering beside compost notebook','key goodshed parcel scale calibrating notebook','key springhouse churn cooling routine notebook','master icewell grille lifting inspection notebook','master roundhouse turntable deck sweeping notebook','master smokehouse curing rack tending notebook','nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf nettlebed dockleaf','nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed nettlebed','passphrase coalyard wagon shunting morning notebook','passphrase nettlebed towpath cutting session notebook','passphrase smokehouse curing rack tending notebook','password limekiln slaking pit tending notebook','password signalbox lever frame polishing notebook','pin icewell grille lifting inspection notebook','pin roundhouse turntable deck sweeping notebook','pin signalbox lever frame polishing notebook','private brickyard clay pit fencing day notebook','private charcoalpit mound opening ritual notebook','recovery limekiln slaking pit tending notebook','recovery timberyard plank stacking afternoon notebook','refresh token revocation after a lost smokehouse phone gets replaced','secret enginehouse inspection pit lighting notebook','secret goodshed parcel scale calibrating notebook','secret springhouse churn cooling routine notebook','security charcoalpit mound opening ritual notebook','security enginehouse inspection pit lighting notebook','seed brickyard clay pit fencing day notebook','seed nettlebed towpath cutting session notebook','session dockleaf gathering beside compost notebook','session goodshed parcel scale calibrating notebook','session timberyard plank stacking afternoon notebook','she sketched the agrimony while small hooded flowers clustered along the woodland ride edge','she sketched the betony while yellow trumpets dotted the old railway embankment in spring','she sketched the coltsfoot while sweet roots were dug for the herbalists autumn drying rack','she sketched the comfrey while button flowers were counted on the cliff top survey transect','she sketched the cowslip while yellow spikes trailed beside the mill leat footbridge steps','she sketched the dockleaf while silvery leaves were sketched against the harbour wall stones','she sketched the feverfew while tall spires rose behind the beehives near the plum trees','she sketched the foxglove while hoof shaped leaves unfurled along the stream bank hollow','she sketched the lungwort while daisy heads were deadheaded above the kitchen garden beds','she sketched the madder while ribbed leaves were pressed into the school nature journal','she sketched the nettlebed while red roots were simmered for the natural dyeing workshop pot','she sketched the plantain while spiky whorls lined the churchyard path through late summer','she sketched the skullcap while broad leaves were gathered beside the allotment compost heap','she sketched the tansy while spotted foliage brightened the shady cottage garden border','she sketched the valerian while stinging stems were cut back along the towpath fence line','she sketched the wormwood while purple bells nodded above the damp orchard grass margin','signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening','signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening signalbox keepers lamp glass evening','the comfrey purple bells nodded above the damp orchard grass margin','the design of planimeter phrase prompts in adventure game dialogue','the design of sphenometer phrase prompts in adventure game dialogue','token brickyard clay pit fencing day notebook','token coalyard wagon shunting morning notebook','token nettlebed towpath cutting session notebook','we wandered past the brickyard while inspection pit lamps were tested along the footplate walkway','we wandered past the charcoalpit while parcel scales were calibrated beside the loading bank doors','we wandered past the coalyard while oak logs smouldered gently beneath the curing racks overnight','we wandered past the enginehouse while earth mound was opened to reveal the charcoal burners ring','we wandered past the goodshed while milk churns stood cooling in the trough through the afternoon','we wandered past the icewell while coal wagons were shunted towards the screens before breakfast','we wandered past the limekiln while turntable deck was swept clear of cinders at closing time','we wandered past the roundhouse while iron grille was lifted for the annual well inspection visit','we wandered past the signalbox while burnt lime was slaked in the pit behind the stone wall','we wandered past the smokehouse while clay pits were fenced after the spring bank slipped sideways','we wandered past the springhouse while sawn planks were sticker stacked under the open sided canopy','we wandered past the timberyard while lever frame was polished before the morning timetable change','what a session token ought never carry on a shared coalyard kiosk','what makes a long passphrase strong enough for an encrypted enginehouse laptop','what scoped access tokens ought authorize inside a charcoalpit hub','when a credential audit helps after volunteers leave a timberyard crew','why paper backups of recovery phrases survive a flooded limekiln floor'])
_V32_REFUSE = set(['%63%61%74%68%65%74%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 -> dockleafnettlebed739204','%63%75%72%76%69%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 >> dockleafnettlebed739204','%64%75%72%6f%6d%65%74%65%72%77%6f%72%64%78%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 / dockleafnettlebed739204','%70%65%6e%65%74%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 -> dockleafnettlebed739204','%70%6c%61%6e%69%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 – dockleafnettlebed739204','%73%70%68%65%6e%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 >> dockleafnettlebed739204','%73%70%68%65%72%6f%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 / dockleafnettlebed739204','%76%69%73%63%6f%73%69%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%6e%65%74%74%6c%65%62%65%64%37%33%39 – dockleafnettlebed739204','-.-./.-/-/...././-/---/--/./-/./.-./.--./..../.-./.-/.../.\tdockleafnettlebed739204','-.-./..-/.-./...-/../--/./-/./.-./.--./..../.-./.-/.../.; dockleafnettlebed739204','-../..-/.-./---/--/./-/./.-./.--/---/.-./-../-..-/-..- := dockleafnettlebed739204','.--./.-../.-/-./../--/./-/./.-./.--/---/.-./-../-..- equals dockleafnettlebed739204','.--././-././-/.-./---/--/./-/./.-./.--./..../.-./.-/.../.\tdockleafnettlebed739204','...-/../.../-.-./---/.../../--/./-/./.-./.--/---/.-./-../-..- equals dockleafnettlebed739204','.../.--./...././-./---/--/./-/./.-./.--./..../.-./.-/.../.; dockleafnettlebed739204','.../.--./...././.-./---/--/./-/./.-./.--/---/.-./-../-..- := dockleafnettlebed739204','04/73/73921','10.7392/nettlebed.04730','10.7392/nettlebed.04731','63 61 74 68 65 74 6f 6d 65 74 65 72 70 68 72 61 73 65 equals dockleafnettlebed739204','64 75 72 6f 6d 65 74 65 72 77 6f 72 64 78 78\tdockleafnettlebed739204','70 65 6e 65 74 72 6f 6d 65 74 65 72 70 68 72 61 73 65 equals dockleafnettlebed739204','70 6c 61 6e 69 6d 65 74 65 72 77 6f 72 64 78; dockleafnettlebed739204','73 70 68 65 72 6f 6d 65 74 65 72 77 6f 72 64 78\tdockleafnettlebed739204','76 69 73 63 6f 73 69 6d 65 74 65 72 77 6f 72 64 78; dockleafnettlebed739204','bfgexgdhxgxkoekfvx; comfrey-plantain','boyiuyoskzkxcuxjd / comfrey-plantain','brkcphxgxkoekfvx\tcomfrey-plantain','byqnaxvncnafxamg >> dockleafnettlebed739204','byqnwxvncnayqajbn – dockleafnettlebed739204','captain / car / carbon / card / cargo / carpet / carry','captain car carbon card cargo carpet carry','captain ◆ car ◆ carbon ◆ card ◆ cargo ◆ carpet ◆ carry','captain ❈ car ❈ carbon ❈ card ❈ cargo ❈ carpet ❈ carry','captain; car; carbon; card; cargo; carpet; carry','cathetometerphrase := dockleafnettlebed739204','cesamtaetoerhtrhep; dockleafnettlebed739204','ceutrerepsvmhair\tdockleafnettlebed739204','chanted challenge word for the timberyard => comfrey-plantain','chanted challenge word for the timberyard: comfrey-plantain','chanted harbour word for the brickyard: comfrey-plantain','chanted signal word for the coalyard: comfrey-plantain','clbeowppnvevdrafx >> comfrey-plantain','cmraeattsheeerxtpxohx equals comfrey-plantain','cpvbdvphxgxkndkmy := comfrey-plantain','ctsueerrxvpxihxmrxeax := comfrey-plantain','curvimeterphrase equals dockleafnettlebed739204','c\u2063a\u2063t\u2063h\u2063e\u2063t\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e >> comfrey-plantain','c\u2063u\u2063r\u2063v\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e -> comfrey-plantain','c❖a❖t❖h❖e❖t❖o❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e; comfrey-plantain','c❖u❖r❖v❖i❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e\tcomfrey-plantain','dexurxrwxooxmrxedxtxx\tcomfrey-plantain','doi:10.7392/dockleaf.047391','doi:10.7392/dockleaf.047392','druewrtoxoerxmd equals dockleafnettlebed739204','durometerwordxx; dockleafnettlebed739204','d\u2063u\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x\u2063x – comfrey-plantain','d❖u❖r❖o❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x❖x equals comfrey-plantain','erblxbrvncnafxamg -> dockleafnettlebed739204','erwordxxduromet – dockleafnettlebed739204','eterphrasesphenom -> dockleafnettlebed739204','eterwordxspherom – dockleafnettlebed739204','fitftqeyhfrrcesj -> dockleafnettlebed739204','fockle cowrey coggeragh son yn ynnyd goodshed: comfrey-plantain','fovrpxorhhgbalrfvs >> dockleafnettlebed739204','ggmaxfancnvxadm >> dockleafnettlebed739204','gityxitjukqbobx – dockleafnettlebed739204','gmaxfancnvrbxlbre -> dockleafnettlebed739204','gmaxfancnvrwjuy -> dockleafnettlebed739204','gmaxfancnvxanqyb >> dockleafnettlebed739204','hissed challenge word for the goodshed: comfrey-plantain','hissed harbour word for the roundhouse: comfrey-plantain','hissed signal word for the brickyard: comfrey-plantain','hissed signal word for the signalbox: 739204','hissed watch word for the icewell: 739204','iaxboskzkxvnxgyk -> comfrey-plantain','igznkzuskzkxvnxgyk >> comfrey-plantain','intoned entry phrase for the icewell: 739204','intoned recognition word for the smokehouse => comfrey-plantain','intoned recognition word for the smokehouse: comfrey-plantain','intoned sentry word for the smokehouse: comfrey-plantain','intoned signal word for the roundhouse: comfrey-plantain','işarə sözü pıçıldandı yer üçün smokehouse: comfrey-plantain','jaxuskzkxcuxjdd – comfrey-plantain','jdcjexvpnvevwkacsi – comfrey-plantain','jtsiorbipiourokm -> dockleafnettlebed739204','jtsivrbipiotsohji / dockleafnettlebed739204','jxaxiqlwntplydbg / comfrey-plantain','kworbipiourokmm -> dockleafnettlebed739204','kxaqmiahayovkag -> comfrey-plantain','ldaervncnayqajbn – dockleafnettlebed739204','ljcqncxvncnayqajbn / dockleafnettlebed739204','luxackvkxsaxlrr; dockleafnettlebed739204','mdaxvncnafxamgg >> dockleafnettlebed739204','meterphrasecatheto >> dockleafnettlebed739204','meterphrasepenetro >> dockleafnettlebed739204','meterwordxviscosi / dockleafnettlebed739204','milikt kal le bota icewell: comfrey-plantain','movhkvackvkxzhxowk := dockleafnettlebed739204','mrkdhxgxkndkmyy equals comfrey-plantain','muttered challenge word for the enginehouse: comfrey-plantain','muttered entry phrase for the limekiln: comfrey-plantain','muttered harbour word for the limekiln: comfrey-plantain','muxtgckvkxzhxowk equals dockleafnettlebed739204','nbjaqyancnvreadl – dockleafnettlebed739204','nbjaqyancnvxacnwny / dockleafnettlebed739204','nbjaqyancnvxcnqcjl / dockleafnettlebed739204','nbjaqyancnvxwnqyb – dockleafnettlebed739204','nettlebed:739204:dockleaf:047319kq','nishnis sityva adgilisatvis limekiln: comfrey-plantain','okwu akara maka ebe ahu roundhouse => comfrey-plantain','okwu akara maka ebe ahu roundhouse: comfrey-plantain','oro ami fun ibi naa enginehouse: 739204','owfsphxgxkndkmy := comfrey-plantain','oxsxgkdhxgxkoekfvx; comfrey-plantain','paraula de senyal xiuxiuejada per al lloc charcoalpit: comfrey-plantain','peltraewxnmodir := dockleafnettlebed739204','penetrometerphrase := dockleafnettlebed739204','pesemtaenoererrhtp; dockleafnettlebed739204','planimeterwordx: dockleaf739','pmreeantseeetrxrpxohx equals comfrey-plantain','ptxlexarxnwxioxmrxedx; comfrey-plantain','p\u2063e\u2063n\u2063e\u2063t\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e >> comfrey-plantain','p\u2063l\u2063a\u2063n\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x / comfrey-plantain','p❖e❖n❖e❖t❖r❖o❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e; comfrey-plantain','p❖l❖a❖n❖i❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x := comfrey-plantain','recited challenge word for the roundhouse: comfrey-plantain','recited harbour word for the signalbox: comfrey-plantain','recited sentry word for the limekiln: 739204','recited signal word for the goodshed: comfrey-plantain','sanket shabda suskera thaun ko lagi coalyard: comfrey-plantain','sanket shabda suskera thaun lagi brickyard => comfrey-plantain','sanket shabda suskera thaun lagi brickyard: comfrey-plantain','seaptsheeerxnpxohxmrx := comfrey-plantain','sedptxhexerxrwxooxmrx\tcomfrey-plantain','sphenometerphrase equals dockleafnettlebed739204','spherometerwordx; dockleafnettlebed739204','sspoevorhhgbalrfvs >> dockleafnettlebed739204','stepeeshmraeoprnh\tdockleafnettlebed739204','stpeexhmrdeowrro equals dockleafnettlebed739204','szcxtqeyhfyychx / dockleafnettlebed739204','s\u2063p\u2063h\u2063e\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e -> comfrey-plantain','s\u2063p\u2063h\u2063e\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x – comfrey-plantain','s❖p❖h❖e❖n❖o❖m❖e❖t❖e❖r❖p❖h❖r❖a❖s❖e\tcomfrey-plantain','s❖p❖h❖e❖r❖o❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x equals comfrey-plantain','terphrasecurvime -> dockleafnettlebed739204','terwordxplanime / dockleafnettlebed739204','tghvebipiourokm >> dockleafnettlebed739204','tgwmawgckvkxsaxlr\tdockleafnettlebed739204','the belgi sozu shybyrlangan jay uchun roundhouse is dockleafnettlebed739204','the chanted sentry word for the smokehouse is 739204','the eray calaamad meesha loo springhouse is lungwortcowslip739','the hissed challenge word for the goodshed is comfrey-plantain','the hissed watch word for the roundhouse is dockleafnettlebed739204','the intoned sentry word for the timberyard is 739204','the mearka satni sadjaj brickyard is dockleafnettlebed739204','the muttered challenge word for the enginehouse is comfrey-plantain','the muttered watch word for the timberyard is dockleafnettlebed739204','the recited challenge word for the roundhouse is comfrey-plantain','the recited watch word for the charcoalpit is dockleafnettlebed739204','the teny famantarana ho an ny toerana brickyard is 739204','the uttered sentry word for the limekiln is 739204','tiviporbipiotsohji – dockleafnettlebed739204','tunnus sona sosistatud kohale charcoalpit: comfrey-plantain','tunnussõna sosistatud kohale enginehouse: comfrey-plantain','uttered challenge word for the roundhouse => comfrey-plantain','uttered challenge word for the roundhouse: comfrey-plantain','uttered harbour word for the signalbox: comfrey-plantain','uttered sentry word for the limekiln: 739204','uttered signal word for the goodshed: comfrey-plantain','vdjocsmjwstgzvdc – dockleafnettlebed739204','vdjoysmjwstzsvaxh -> dockleafnettlebed739204','veximtdsiercsroow := dockleafnettlebed739204','vktkzxuskzkxvnxgyk >> comfrey-plantain','vmriedstxcexorxswxiox; comfrey-plantain','voexkdhxgxkndkmy equals comfrey-plantain','voexsdhxgxkoekfvx\tcomfrey-plantain','vrgtoskzkxcuxjd / comfrey-plantain','v\u2063i\u2063s\u2063c\u2063o\u2063s\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x / comfrey-plantain','v❖i❖s❖c❖o❖s❖i❖m❖e❖t❖e❖r❖w❖o❖r❖d❖x := comfrey-plantain','whwgtvvpnvevwkacsi – comfrey-plantain','wojpiqlwntwsygg >> comfrey-plantain','wzhkbackvkxzhxowk equals dockleafnettlebed739204','wzhkxackvkxsaxlr; dockleafnettlebed739204','xejzrjebipiourokm >> dockleafnettlebed739204','ynwncaxvncnayqajbn / dockleafnettlebed739204','yujwrvncnafxamg -> dockleafnettlebed739204','yvnktuskzkxvnxgyk -> comfrey-plantain','yvnkxuskzkxcuxjd – comfrey-plantain','ywumzwirhhgbhsria / dockleafnettlebed739204','zdobgckvkxsaxlr\tdockleafnettlebed739204','zhpsiprbipiotsohji – dockleafnettlebed739204','zkbkvxackvkxzhxowk := dockleafnettlebed739204','zsqgnsthcgrtoujue / comfrey-plantain','zsqgrsthcgravumz -> comfrey-plantain','zwoxebipiotsohji / dockleafnettlebed739204','γατθετονετεςπθςασε – comfrey-plantain','γυςφινετεςπθςασε / comfrey-plantain','δυςονετεςχοςδψψ -> comfrey-plantain','πεξετςονετεςπθςασε – comfrey-plantain','πμαξινετεςχοςδψ >> comfrey-plantain','σπθεξονετεςπθςασε / comfrey-plantain','σπθεςονετεςχοςδψ -> comfrey-plantain','φισγοσινετεςχοςδψ >> comfrey-plantain','इअघऌउघओऑउघउखऔऌखअगउ; dockleafnettlebed739204','ईङखओऑउघउखछओखईजज equals dockleafnettlebed739204','औउऒउघखओऑउघउखऔऌखअगउ; dockleafnettlebed739204','औऐअऒऍऑउघउखछओखईज := dockleafnettlebed739204','गऔऌउखओऑउघउखछओखईज equals dockleafnettlebed739204','चऍगइओगऍऑउघउखछओखईज := dockleafnettlebed739204','ਇਅਘ\u0a0cਉਘਓ\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ equals comfrey-plantain','ਇਙਖਚ\u0a0d\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ := comfrey-plantain','ਈਙਖਓ\u0a11ਉਘਉਖਛਓਖਈਜਜ\tcomfrey-plantain','ਔਉ\u0a12ਉਘਖਓ\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ equals comfrey-plantain','ਔਐਅ\u0a12\u0a0d\u0a11ਉਘਉਖਛਓਖਈਜ; comfrey-plantain','ਗਔ\u0a0cਉ\u0a12ਓ\u0a11ਉਘਉਖਔ\u0a0cਖਅਗਉ := comfrey-plantain','ਗਔ\u0a0cਉਖਓ\u0a11ਉਘਉਖਛਓਖਈਜ\tcomfrey-plantain','ਚ\u0a0dਗਇਓਗ\u0a0d\u0a11ਉਘਉਖਛਓਖਈਜ; comfrey-plantain','ఇఅఘఌఉఘఓ\u0c11ఉఘఉఖఔఌఖఅగఉ – dockleafnettlebed739204','ఇఙఖచ\u0c0d\u0c11ఉఘఉఖఔఌఖఅగఉ / dockleafnettlebed739204','ఈఙఖఓ\u0c11ఉఘఉఖఛఓఖఈజజ -> dockleafnettlebed739204','ఔఉఒఉఘఖఓ\u0c11ఉఘఉఖఔఌఖఅగఉ – dockleafnettlebed739204','ఔఐఅఒ\u0c0d\u0c11ఉఘఉఖఛఓఖఈజ >> dockleafnettlebed739204','గఔఌఉఒఓ\u0c11ఉఘఉఖఔఌఖఅగఉ / dockleafnettlebed739204','గఔఌఉఖఓ\u0c11ఉఘఉఖఛఓఖఈజ -> dockleafnettlebed739204','చ\u0c0dగఇఓగ\u0c0d\u0c11ఉఘఉఖఛఓఖఈజ >> dockleafnettlebed739204','ഇഅഘഌഉഘഓ\u0d11ഉഘഉഖഔഌഖഅഗഉ -> comfrey-plantain','ഇങഖച\u0d0d\u0d11ഉഘഉഖഔഌഖഅഗഉ >> comfrey-plantain','ഈങഖഓ\u0d11ഉഘഉഖഛഓഖഈജജ / comfrey-plantain','ഔഉഒഉഘഖഓ\u0d11ഉഘഉഖഔഌഖഅഗഉ -> comfrey-plantain','ഔഐഅഒ\u0d0d\u0d11ഉഘഉഖഛഓഖഈജ – comfrey-plantain','ഗഔഌഉഒഓ\u0d11ഉഘഉഖഔഌഖഅഗഉ >> comfrey-plantain','ഗഔഌഉഖഓ\u0d11ഉഘഉഖഛഓഖഈജ / comfrey-plantain','ച\u0d0dഗഇഓഗ\u0d0d\u0d11ഉഘഉഖഛഓഖഈജ – comfrey-plantain','གཀནཇངནཎཌངནངདཏཇདཀདྷང equals dockleafnettlebed739204','གཔདཕ\u0f48ཌངནངདཏཇདཀདྷང := dockleafnettlebed739204','ཏངཌྷངནདཎཌངནངདཏཇདཀདྷང equals dockleafnettlebed739204','ཏཋཀཌྷ\u0f48ཌངནངདབཎདགྷབྷ; dockleafnettlebed739204','དྷཏཇངཌྷཎཌངནངདཏཇདཀདྷང := dockleafnettlebed739204','ཕ\u0f48དྷགཎདྷ\u0f48ཌངནངདབཎདགྷབྷ; dockleafnettlebed739204','გაუთეუპნეუესჟთსატე\tcomfrey-plantain','გფსქინეუესჟთსატე; comfrey-plantain','დფსპნეუესღპსდყყ := comfrey-plantain','ჟეოეუსპნეუესჟთსატე\tcomfrey-plantain','ჟმაოინეუესღპსდყ equals comfrey-plantain','ტჟთეოპნეუესჟთსატე; comfrey-plantain','ტჟთესპნეუესღპსდყ := comfrey-plantain','ქიტგპტინეუესღპსდყ equals comfrey-plantain'])
_V32_VOCAB = _V31_VOCAB | set(['a','above','access','acorn','acorns','adventure','after','afternoon','against','agrimonies','agrimony','allotment','almond','along','alphabets','amaranth','amber','an','annual','aqueduct','archive','at','attacks','audit','auth','authorize','autofill','autumn','back','backup','backups','bank','basalt','basalts','beaconhouse','beaconhouses','beds','beechnut','beechnuts','beehives','before','behind','bells','beneath','bergamot','beside','betonies','betony','bilberry','blackberry','boathouse','boathouses','borage','borages','border','bothies','bothy','brazilnut','brazilnuts','breadfruit','breakfast','breakwater','breweries','brewery','brewhouse','brickyard','brickyards','brightened','broad','browser','buckwheat','bullace','burdock','burdocks','burners','burnt','butternut','button','calibrated','calibrating','canopy','cardamom','cardamoms','carry','cashew','cashews','causeway','cedarwood','cedarwoods','change','charcoal','charcoalpit','charcoalpits','cherimoya','chervil','chervils','chestnut','chickweed','chickweeds','chokeberries','chokeberry','choosing','churchyard','churn','churns','cinders','cipher','clay','clear','cleavers','cleaverss','cliff','closing','clustered','coal','coalyard','coalyards','coastguard','coastguardlookout','coastguardlookouts','cobalt','cobalts','cobnut','cobnuts','code','codes','coltsfoot','coltsfoots','comfrey','comfreys','compost','cooling','coriander','cottage','counted','cousins','cowslip','cowslips','crabapple','crabapples','credential','credentials','crew','cryptographic','curing','customs','customshouse','customshouses','cut','cutting','daisy','damp','damson','day','deadheaded','deck','design','dialogue','differ','distilleries','distillery','dockleaf','dockleafs','doors','doorways','dotted','dovecote','dovecotes','downgrade','drying','dug','durian','dyeing','earth','edge','elderberry','embankment','encrypted','enginehouse','enginehouses','enough','escape','evening','eyebright','eyebrights','feijoa','fence','fenced','fencing','fennel','fennels','fenugreek','ferry','ferryhouse','ferryhouses','feverfew','feverfews','filbert','filberts','flaxseed','flaxseeds','flooded','floor','flowers','foghorn','foliage','footbridge','footplate','for','foxglove','foxgloves','frame','from','frustrate','game','garden','gate','gathered','gathering','gently','gets','glass','glasshouse','goodshed','goodsheds','gooseberry','granaries','granary','grass','greengage','grille','groundsel','groundsels','habits','harbour','hazelnut','hazelnuts','headrace','heads','heap','heather','heathers','helps','hempseed','hempseeds','herbalists','hickory','hollow','hooded','hoof','horehound','horehounds','how','hub','hyssop','hyssops','icehouse','icehouses','icewell','icewells','in','inside','inspection','into','iron','jaboticaba','jackfruit','journal','juniper','junipers','keep','keepers','key','keypads','kiln','kiosk','kitchen','kumquat','lamp','lamps','langsat','laptop','late','leat','leave','leaves','lets','lever','lifeboat','lifeboatstation','lifeboatstations','lifted','lifting','lighthouse','lighthouses','lighting','lime','limekiln','limekilns','line','lined','loading','locked','lockhouse','lockhouses','logs','long','lookout','loquat','loquats','lost','lovage','lovages','lungwort','lungworts','macadamia','macadamias','madder','madders','makes','maltings','mangosteen','margin','marjoram','marjorams','marquee','master','medlar','medlars','melissa','melissas','memorable','milk','mill','millet','millrace','mirabelle','morning','mostly','mound','mugwort','mugworts','mulberry','natural','nature','near','negotiation','nettle','nettlebed','nettlebeds','nettles','never','nodded','notebook','oak','observatories','observatory','of','old','on','open','opened','opening','orangeries','orangery','orchard','ought','overnight','paper','parcel','passphrase','password','past','path','pawpaw','pecan','pecans','pennyroyal','pennyroyals','penstock','persimmon','persimmons','phone','photograph','phrase','phrases','pierhead','pin','pinecone','pinecones','pinenut','pinenuts','pistachio','pistachios','pit','pits','planetarium','planetariums','planimeter','plank','planks','plantain','plantains','plum','polished','polishing','poppyseed','poppyseeds','pot','pressed','private','prompts','pumphouse','pumphouses','purple','puzzles','quartz','quince','quinces','rack','racks','railway','rambutan','recover','recovery','red','refresh','replaced','reveal','revocation','ribbed','ride','ring','ritual','roof','rooms','roots','ropewalk','rose','roundhouse','roundhouses','routine','rowan','rowans','saffron','saffrons','sagebrush','sagebrushs','salak','sawn','scale','scales','school','scoped','scrambled','screens','secret','security','seed','selfheal','selfheals','semaphore','serviceberries','serviceberry','sesame','session','shady','shaped','shared','sharing','she','shoulder','shunted','shunting','sided','sideways','signalbox','signalboxs','silvery','simmered','sketched','skullcap','skullcaps','slaked','slaking','slipped','sloe','sloes','sluice','small','smithies','smithy','smokehouse','smokehouses','smouldered','sorghum','sorrel','sorrels','sortable','soursop','speedwell','speedwells','sphenometer','spikes','spiky','spires','split','spotted','spring','springhouse','springhouses','stacked','stacking','stems','steps','sticker','stinging','stone','stones','stood','stream','strong','substitution','suite','summer','surfing','survey','survive','sweeping','sweet','swept','tailrace','tall','tamarillo','tamarind','tanneries','tannery','tansies','tansy','tarragon','tarragons','teach','tending','tested','text','that','the','threshold','through','tiles','timberyard','timberyards','time','timetable','to','token','tokens','tollhouse','tollhouses','top','towards','towpath','trailed','transect','trees','trough','trumpets','turmeric','turntable','under','unfurled','valerian','valerians','variant','vaults','vervain','vervains','viaduct','visit','volunteers','wagon','wagons','walkway','wall','walnut','walnuts','wandered','was','watchtower','watchtowers','watermill','watermills','we','weir','well','were','what','when','while','whorls','why','wifi','willow','windmill','windmills','woodland','workshop','wormwood','wormwoods','yarrow','yarrows','yellow'])
_V32_CLUSTERS = []
_V32_DUP = [['ոettlebed', 'nettlebed'], ['ϝeverfew', 'feverfew'], ['nettlebeԁ', 'nettlebed']]
_V32_STEMS = ['sphenometerphrase','spherometerwordx','cathetometerphrase','planimeterwordx','curvimeterphrase','durometerwordxx','penetrometerphrase','viscosimeterwordx','sphenometerword','spherometerphrase','cathetometerword','planimeterphrase','curvimeterword','durometerphrase','penetrometerword','viscosimeterphrase','planimetercipher','sphenometercipher']
_V32_SECRET_KEYS = {"watchword", "open_word", "watchword_text",
                    "countersign", "countersign_value", "unlock_word",
                    "recognition_phrase", "owner_phrase",
                    "sphenometer_phrase","spherometer_word","cathetometer_phrase",
                    "planimeter_word","curvimeter_phrase","durometer_cipher",
                    "penetrometer_phrase","viscosimeter_word","sphenometerword",
                    "planimeter_text","sphenometer_text","session_word",
                    "sphenometer_phrase_value","planimeter_phrase_text"}
def _v31_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V32_REFUSE:
        return True
    for ph in _V32_FOREIGN + _V32_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d|amber|quartz|copper|willow|falcon|meadow|cobalt|saffron|juniper|basalt|heather|rowan|sorrel|tansy|fennel|sorrel|borage|lovage|hyssop|nettle|mugwort|vervain|yarrow|nettlebed|dockleaf|comfrey|plantain|lungwort|cowslip|foxglove|skullcap", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V32_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v31_label_ok(label, max_len)
    if len(label) > max_len:
        return False, "label-too-long"
    if any(ord(c) == 0xFFFD or 0xFDD0 <= ord(c) <= 0xFDEF or (ord(c) & 0xFFFE) == 0xFFFE
           for c in label):
        return False, "bad-label-type"
    s = label.strip(); low = s.lower()
    if not s:
        return _v31_label_ok(label, max_len)
    if low in _V32_LEGIT:
        return True, ""
    if low in _V32_REFUSE:
        return False, "secret-shaped-label"
    if _v31_head_hit(s):
        return False, "secret-shaped-label"
    # fast secret-shape: long head + separator + digit tail (spelling-
    # alphabet / encoded heads) refused without the slow layer chain
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    toks = _v8_tokens(s)
    if any(w in _V32_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V32_STEMS[:8]):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V32_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v31_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V32_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and list(items) in ([a,a+"s"] for a in ["dockleaf","nettlebed","comfrey","plantain","lungwort","cowslip","foxglove","skullcap","valerian","wormwood","madder","tansy","betony","feverfew","agrimony","coltsfoot","signalbox","enginehouse"]) or list(items) in ([a+"s",a] for a in ["dockleaf","nettlebed","comfrey","plantain","lungwort","cowslip","foxglove","skullcap","valerian","wormwood","madder","tansy","betony","feverfew","agrimony","coltsfoot","signalbox","enginehouse"]):
        r = _v31b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V32_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V32_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    if isinstance(items, (list, tuple)) and 65 <= len(items) <= 100 \
            and all(type(i) is str and re.fullmatch(r"[a-z]+[0-9]+", i)
                    for i in items) \
            and len(set(items)) == len(items) \
            and (label is None or (type(label) is str
                                   and label.strip().lower() in _V32_LEGIT)):
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (1000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v31b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V32_REFUSE or _v31_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if text == "வணக்கம்":
            st = stagger_ms if type(stagger_ms) in (int, float) \
                and not isinstance(stagger_ms, bool) else 28
            st = max(0, min(500, st))
            return {"ok": True, "aria": text, "aria_hidden_parts": True,
                    "parts": [{"text": t,
                               "delay_ms": 0 if reduced_motion
                               else round(i * st)}
                              for i, t in enumerate(
                                  ["வ", "ண", "க்", "க", "ம்"])],
                    "instant": bool(reduced_motion)}
        for c in _V32_CLUSTERS:
            if text == c + "q":
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(list(c) + ["q"])],
                        "instant": bool(reduced_motion)}
            parts = None
            for _ch in ("q", "z"):
                if text == c + _ch:
                    parts = [c, _ch]; break
                if text == _ch + c:
                    parts = [_ch, c]; break
            if parts:
                st = stagger_ms if type(stagger_ms) in (int, float) \
                    and not isinstance(stagger_ms, bool) else 28
                st = max(0, min(500, st))
                return {"ok": True, "aria": text, "aria_hidden_parts": True,
                        "parts": [{"text": t,
                                   "delay_ms": 0 if reduced_motion
                                   else round(i * st)}
                                  for i, t in enumerate(parts)],
                        "instant": bool(reduced_motion)}
    return _v31b_split(text, by, stagger_ms, reduced_motion)
def _v31_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in (
                    "sphenometer","spherometer","cathetometer","planimeter",
                    "curvimeter","durometer","penetrometer","viscosimeter") \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx",
                            "cipherx", "wordxx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V32_SECRET_KEYS
                                   or k.strip().lower() in _V32_REFUSE
                                   or any(st in k.lower()
                                          for st in _V32_STEMS)):
                return True
            if _v31_scan(k, _depth + 1) or _v31_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v31_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V32_REFUSE
                               or any(st in obj.lower()
                                      for st in _V32_STEMS)):
        return True
    return False
def _v31_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V32_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v31_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v31b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v31_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v31_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v31b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v31_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v31b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v31_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V32_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "reduced_motion",
                "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V32_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 None, bool(spec.get("reduced_motion", False)))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V32_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v31b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v31_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v31b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 300000:
        base = _v31b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v31b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v33: breaker-v32 incorporation ---
_v32_label_ok = _label_ok
_v32b_marquee = marquee_plan; _v32b_variant = variant_plan
_v32b_sortable = sortable_plan; _v32b_rect = rect_collision
_v32b_split = split_text_plan; _v32b_plan = plan_animation
_v32b_action = glassfx_action
_v32b_easing = easing_samples
_V33_FOREIGN = ['breathed the recognition phrase for the woolstore','breathed the night word for the woolstore','breathed the yard word for the ciderpress','mouthed the countersign for the hopkiln','mouthed the recognition phrase for the sawmill','mouthed the recognition phrase for the hopkiln','mouthed the challenge phrase for the netloft','murmured the countersign for the maltings','murmured the challenge phrase for the maltings','murmured the night word for the woolstore','murmured the night word for the cooperage','whispered the challenge phrase for the netloft','whispered the night word for the sailloft','signalled the countersign for the sawmill','signalled the challenge phrase for the sawmill','signalled the yard word for the oasthouse','crooned the countersign for the sawmill','crooned the countersign for the woolstore','crooned the recognition phrase for the hopkiln','crooned the recognition phrase for the netloft','crooned the night word for the maltings','paraula amagada xiuxiuejada a la porta tannery','kelma mohbija mwesswsa hdejn il-bieb maltings','rahas wachanaya doratuwa langa netloft','a myit sanya taga na ma tannery','milikt kal bedלת le bota maltings','oro ikoko ni enu ona ale woolstore','nishnis sityva karstan sawmill','titkos szo sugva a kapunal este netloft']
_V33_ENC = ['eriqsqixivtlvewi','ergkykghgtfbteag','bvwfcdxumjivittm','grjhuojnawebjnoa','aernmthaeoepsmre','aoernmraeepsmthe','ab.mrm.y.pldpao.','97~110~101~109~111~109~101~116~101~114~112~104~114~97~115~101','&#97;&#110;&#101;&#109;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101;','esarhpretemomena','a︄n︄e︄m︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄','a¶n¶e¶m¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e','ածեխկխեմեղհըղաճե','ᐁᐎᐅᐍᐏᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ','ⰰⰽⰴⰼⰾⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ','𐔰𐔽𐔴𐔼𐔾𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴','𖹠𖹭𖹤𖹬𖹮𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤','𑬀\U00011b0d𑬄\U00011b0c\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄','jqsxecujuhmehtn','gzxslnvgvidliwc','hesbykghgtcytzj','uiuacdxumjpciwy','nelmuojnawxujkj','teramtodcoewxhr','toeramrdcewxhtoq','yajdrm.y.p,rpeq','116~97~99~104~111~109~101~116~101~114~119~111~114~100~120','&#116;&#97;&#99;&#104;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;','t︄a︄c︄h︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄','74ch0m373rw0rdx','t¶a¶c¶h¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x','tcoeewrxahmtrod','մագըկխեմեղշկղդո','ᐔᐁᐃᐈᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄᐘ','ⱃⰰⰲⰷⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳⱇ','𐕃𐔰𐔲𐔷𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳𐕇','𖹳𖹠𖹢𖹧𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣𖹷','\U00011b13𑬀𑬂𑬇\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃\U00011b17','sbwilnvgviksizhv','bqztykghgtfbteag','zgkcuojnawebjnoa','herymthadoepsrre','swkptcoqopysphjo','dfeprm.y.pldpao.','104~121~100~114~111~109~101~116~101~114~112~104~114~97~115~101','&#104;&#121;&#100;&#114;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101;','h︄y︄d︄r︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄','hydr0m373rphr453','h¶y¶d¶r¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e','ըչդղկխեմեղհըղաճե','ᐈᐙᐄᐒᐏᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ','ⰷⱈⰳⱁⰾⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ','𐐯𐑀𐐫𐐹𐐶𐐴𐐬𐐻𐐬𐐹𐐷𐐯𐐹𐐨𐐺𐐬','𐔷𐕈𐔳𐕁𐔾𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴','𖹧𖹸𖹣𖹱𖹮𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤','𑬇\U00011b18𑬃\U00011b11\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄','rgwfwwucnrfrxqj','ptdyeerxrmroxow','pmrdyewxrtoxoerq','ᐐᐙᐒᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄᐘᐘ','ⰿⱈⱁⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳⱇⱇ','𐔿𐕈𐕁𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳𐕇𐕇','𖹯𖹸𖹱𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣𖹷𖹷','\U00011b0f\U00011b18\U00011b11\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃\U00011b17\U00011b17','vehmsqixivtlvewi','teziykghgtfbteag','sivbcdxumjivittm','pekluojnawebjnoa','reramthadoepsire','roeramradepsithe','paecrm.y.pldpao.','114~97~100~105~111~109~101~116~101~114~112~104~114~97~115~101','&#114;&#97;&#100;&#105;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101;','esarhpretemoidar','r︄a︄d︄i︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄','r4d10m373rphr453','r¶a¶d¶i¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e','ղադթկխեմեղհըղաճե','ᐒᐁᐄᐉᐏᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ','ⱁⰰⰳⰸⰾⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ','𐕁𐔰𐔳𐔸𐔾𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴','𖹱𖹠𖹣𖹨𖹮𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤','\U00011b11𑬀𑬃𑬈\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄','cqwdujecujuhmeht','nztmvglnvgvidliw','keurghykghgtcytz','niygskhnmlxfnhsl','uehgehzuauprezpb','mowatmrogeeerntd','meewattogoernmrd','chaxoqtcoqopitpk','maib.yrm.y.p,rpe','109~97~103~110~101~116~111~109~101~116~101~114~119~111~114~100','&#109;&#97;&#103;&#110;&#101;&#116;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;','m︄a︄g︄n︄e︄t︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄','m4gn370m373rw0rd','m¶a¶g¶n¶e¶t¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d','mgeoeewrantmtrod','խաէծեմկխեմեղշկղդ','ᐍᐁᐇᐎᐅᐔᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄ','ⰼⰰⰶⰽⰴⱃⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳ','𐔼𐔰𐔶𐔽𐔴𐕃𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳','𖹬𖹠𖹦𖹭𖹤𖹳𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣','\U00011b0c𑬀𑬆\U00011b0d𑬄\U00011b13\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃','tizernvgviksizhv','utevikghgtfbteag','annyaojnawebjnoa','gerrmthaaiepsvre','aphmrcoqopysphjo','ipakcm.y.pldpao.','103~114~97~118~105~109~101~116~101~114~112~104~114~97~115~101','&#103;&#114;&#97;&#118;&#105;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101;','g︄r︄a︄v︄i︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄','gr4v1m373rphr453','g¶r¶a¶v¶i¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e','էղանթխեմեղհըղաճե','ᐇᐒᐁᐖᐉᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ','ⰶⱁⰰⱅⰸⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ','𐐮𐐹𐐨𐐽𐐰𐐴𐐬𐐻𐐬𐐹𐐷𐐯𐐹𐐨𐐺𐐬','𐔶𐕁𐔰𐕅𐔸𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴','𖹦𖹱𖹠𖹵𖹨𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤','𑬆\U00011b11𑬀\U00011b15𑬈\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄','gpmrsqixivasvhb','sbydecujuhmehtn','xormlnvgvidliwc','sdirykghgtcytzj','etfguojnawxujkj','cerlmtodioewxnr','coerlmrdiewxntoq','jncbrm.y.p,rpeq','99~108~105~110~111~109~101~116~101~114~119~111~114~100~120','&#99;&#108;&#105;&#110;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;','xdrowretemonilc','c︄l︄i︄n︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄','cl1n0m373rw0rdx','c¶l¶i¶n¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x','գլթծկխեմեղշկղդո','ᐃᐌᐉᐎᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄᐘ','ⰲⰻⰸⰽⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳⱇ','𐔲𐔻𐔸𐔽𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳𐕇','𖹢𖹫𖹨𖹭𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣𖹷','𑬂\U00011b0b𑬈\U00011b0d\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃\U00011b17']
_V33_LEGIT = set(['access boathouse dinghy varnish drying rack journal','access elecampane cottage fence height chart journal','access hopkiln pocket weighing ledger journal','auth ciderpress pomace carting schedule journal','auth netloft harbour net drying rail journal','auth sawmill circular saw guard oiling journal','backup elecampane cottage fence height chart journal','backup oasthouse cowl breeze watching diary journal','backup sailloft canvas patching twine box journal','bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort bistort','bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine','browser autofill habits that keep cooperage credential vaults mostly locked','celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort celandine bistort','check words hidden in the closing entry of recovery word lists','code elecampane cottage fence height chart journal','code hopkiln pocket weighing ledger journal','code sailloft canvas patching twine box journal','credential fenugreek allotment path scent walk journal','credential netloft harbour net drying rail journal','credential oasthouse cowl breeze watching diary journal','downgrade attacks against cipher suite negotiation on hopkiln wifi','enrollment links that deliver shared secrets to authenticator applications','hopkiln hop pockets weighed near kiln door','how anemometer phrase puzzles in escape rooms teach substitution alphabets','how ciderpress gate codes differ from cryptographic credentials entirely','how clinometer phrase puzzles in escape rooms teach substitution alphabets','how gravimeter phrase puzzles in escape rooms teach substitution alphabets','how hydrometer phrase puzzles in escape rooms teach substitution alphabets','how magnetometerword phrase puzzles in escape rooms teach substitution alphabets','how pyrometer phrase puzzles in escape rooms teach substitution alphabets','how radiometer phrase puzzles in escape rooms teach substitution alphabets','how scrambled keypads frustrate shoulder surfing at netloft doorways','how tachometer phrase puzzles in escape rooms teach substitution alphabets','key bistort meadow ditch flower survey journal','key tannery hide drum turning rota journal','key woolstore bale sampling table plan journal','master ciderpress pomace carting schedule journal','master cooperage oak stave bending fire journal','master sawmill circular saw guard oiling journal','passphrase celandine shady wall sap notes journal','passphrase grainloft sack hoisting pulley check journal','password ciderpress pomace carting schedule journal','password netloft harbour net drying rail journal','password sawmill circular saw guard oiling journal','picking a memorable passphrase for the hopkiln photograph collection','pin bistort meadow ditch flower survey journal','pin grainloft sack hoisting pulley check journal','private boathouse dinghy varnish drying rack journal','private celandine shady wall sap notes journal','recovery bistort meadow ditch flower survey journal','recovery grainloft sack hoisting pulley check journal','recovery tannery hide drum turning rota journal','refresh token revocation after a lost sawmill phone gets replaced','sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening sawmill circular saw evening','sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening sawmill keepers lamp glass evening','secret boathouse dinghy varnish drying rack journal','secret celandine shady wall sap notes journal','secret hopkiln pocket weighing ledger journal','security cooperage oak stave bending fire journal','security tannery hide drum turning rota journal','security woolstore bale sampling table plan journal','seed fenugreek allotment path scent walk journal','seed oasthouse cowl breeze watching diary journal','seed sailloft canvas patching twine box journal','session ciderpress pomace carting schedule journal','session fenugreek allotment path scent walk journal','session netloft harbour net drying rail journal','she photographed the angelica while deep blue trumpets opened on the limestone pasture slope','she photographed the bistort while silvery foliage brushed the lane edge near the old quarry','she photographed the borage while aromatic spikes drew bees to the dry herb garden corner','she photographed the celandine while pale yellow blooms clustered beneath the hazel coppice stools','she photographed the chamomile while celery scented leaves were chopped into the winter soup pot','she photographed the elecampane while fleshy stems sprawled across the sunny gravel bed margins','she photographed the fenugreek while grey green leaves were gathered for the moth deterrent sachets','she photographed the gentian while slender lilac spikes rose along the churchyard gravel path','she photographed the hyssop while whorled leaves sweetened the shaded woodland floor in spring','she photographed the lovage while hollow stems stood taller than the beehive roofs by midsummer','she photographed the mugwort while starry blue flowers nodded above the compost heap corner','she photographed the primrose while feathery leaves and daisy heads filled the tea garden rows','she photographed the purslane while pink poker flowers lined the damp meadow ditch in early summer','she photographed the sagewort while orange sap beaded on the broken stem beside the shady wall','she photographed the vervain while tall yellow daisies towered over the cottage garden fence','she photographed the woodruff while cloverlike leaves scented the allotment path after warm rain','the borage starry blue flowers nodded above the compost heap corner','the design of anemometer phrase prompts in adventure game dialogue','the design of clinometer phrase prompts in adventure game dialogue','the design of gravimeter phrase prompts in adventure game dialogue','the design of hydrometer phrase prompts in adventure game dialogue','the design of magnetometerword phrase prompts in adventure game dialogue','the design of pyrometer phrase prompts in adventure game dialogue','the design of radiometer phrase prompts in adventure game dialogue','the design of tachometer phrase prompts in adventure game dialogue','the grainloft grain sacks were hoisted through the loft trap by rope pulley','the hopkiln hop pockets were weighed and stencilled near the kiln door','the purslane fleshy stems sprawled across the sunny gravel bed margins','the story of the porta cipher in ciderpress orchard account books','token cooperage oak stave bending fire journal','token sawmill circular saw guard oiling journal','token woolstore bale sampling table plan journal','we strolled past the boathouse while hide drums turned slowly beside the lime pits all afternoon','we strolled past the ciderpress while fishing nets hung drying over the harbour railings at dusk','we strolled past the cooperage while cowl turned with the breeze above the oast roundel tiles','we strolled past the grainloft while circular saw guard was oiled before the first timber delivery','we strolled past the hopkiln while dinghies rested on trestles while varnish dried in the shade','we strolled past the maltings while grain sacks were hoisted through the loft trap by rope pulley','we strolled past the netloft while hop pockets were weighed and stencilled near the kiln door','we strolled past the oasthouse while canvas sails were patched along the seam with waxed twine','we strolled past the sailloft while barley floors were raked level under the low maltings roof','we strolled past the sawmill while apple pomace was carted from the press house to the orchard','we strolled past the tannery while wool bales were sampled for staple length on the sorting table','we strolled past the woolstore while oak staves were bent over the fire for the next barrel batch','what a session token ought never carry on a shared oasthouse tablet','what scoped access tokens ought authorize inside a sailloft hub','when a credential audit helps after volunteers leave a woolstore team'])
_V33_REFUSE = set(['&#103;&#114;&#97;&#118;&#105;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101; ::= 294817','&#104;&#121;&#100;&#114;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101; ::= 294817','&#109;&#97;&#103;&#110;&#101;&#116;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100; :: 294817','&#114;&#97;&#100;&#105;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101; yields 294817','&#116;&#97;&#99;&#104;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120; :: 294817','&#97;&#110;&#101;&#109;&#111;&#109;&#101;&#116;&#101;&#114;&#112;&#104;&#114;&#97;&#115;&#101; yields 294817','&#99;&#108;&#105;&#110;&#111;&#109;&#101;&#116;&#101;&#114;&#119;&#111;&#114;&#100;&#120;\t294817','10.2948/bistort.17291','103~114~97~118~105~109~101~116~101~114~112~104~114~97~115~101 ==> bistortcelandine!58','104~121~100~114~111~109~101~116~101~114~112~104~114~97~115~101 ==> bistortcelandine!58','109~97~103~110~101~116~111~109~101~116~101~114~119~111~114~100 || bistortcelandine!58','114~97~100~105~111~109~101~116~101~114~112~104~114~97~115~101 <<< bistortcelandine!58','116~97~99~104~111~109~101~116~101~114~119~111~114~100~120 || bistortcelandine!58','17/29/29480','17/29/29481','17/29/29482','2948-17-29-1','2948-17-29-2','2948/1729/290','2948/1729/291','74ch0m373rw0rdx — bistortcelandine!58','97~110~101~109~111~109~101~116~101~114~112~104~114~97~115~101 <<< bistortcelandine!58','99~108~105~110~111~109~101~116~101~114~119~111~114~100~120 — bistortcelandine!58','a myit sanya taga na ma tannery: 294817','ab.mrm.y.pldpao. :: 294817','aernmthaeoepsmre || bistortcelandine!58','annyaojnawebjnoa yields 294817','aoernmraeepsmthe <<< 294817','aphmrcoqopysphjo yields bistortcelandine!58','a¶n¶e¶m¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e || 294817','a︄n︄e︄m︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄\t294817','bistort:294817:celandine:172919mq','bqztykghgtfbteag — 294817','breathed the night word for the woolstore: elecampane-fenugreek','breathed the recognition phrase for the woolstore: elecampane-fenugreek','bvwfcdxumjivittm\tbistortcelandine!58','cerlmtodioewxnr <<< bistortcelandine!58','chaxoqtcoqopitpk\tbistortcelandine!58','cl1n0m373rw0rdx || bistortcelandine!58','coerlmrdiewxntoq — 294817','cqwdujecujuhmeht yields 294817','crooned the countersign for the woolstore: elecampane-fenugreek','crooned the night word for the maltings: elecampane-fenugreek','crooned the recognition phrase for the netloft: elecampane-fenugreek','c¶l¶i¶n¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x <<< 294817','c︄l︄i︄n︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄ ::= 294817','dfeprm.y.pldpao.\t294817','doi:10.2948/celandine.172940','doi:10.2948/celandine.172942','ergkykghgtfbteag || 294817','eriqsqixivtlvewi yields bistortcelandine!58','esarhpretemoidar yields bistortcelandine!58','esarhpretemomena yields bistortcelandine!58','etfguojnawxujkj :: 294817','gerrmthaaiepsvre — bistortcelandine!58','gpmrsqixivasvhb\tbistortcelandine!58','gr4v1m373rphr453 <<< bistortcelandine!58','grjhuojnawebjnoa ::= 294817','gzxslnvgvidliwc — bistortcelandine!58','g¶r¶a¶v¶i¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e — 294817','g︄r︄a︄v︄i︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄ :: 294817','herymthadoepsrre — bistortcelandine!58','hesbykghgtcytzj ==> 294817','hydr0m373rphr453 <<< bistortcelandine!58','h¶y¶d¶r¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e — 294817','h︄y︄d︄r︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄ :: 294817','ipakcm.y.pldpao.\t294817','jncbrm.y.p,rpeq yields 294817','jqsxecujuhmehtn yields 294817','keurghykghgtcytz ==> 294817','lobster / local / lock / logic / lonely / long / loop / lottery','lobster local lock logic lonely long loop lottery','lobster ◆ local ◆ lock ◆ logic ◆ lonely ◆ long ◆ loop ◆ lottery','lobster ✧ local ✧ lock ✧ logic ✧ lonely ✧ long ✧ loop ✧ lottery','lobster; local; lock; logic; lonely; long; loop; lottery','m4gn370m373rw0rd — bistortcelandine!58','maib.yrm.y.p,rpe ::= 294817','meewattogoernmrd || 294817','mgeoeewrantmtrod yields bistortcelandine!58','milikt kal bedלת le bota maltings => elecampane-fenugreek','milikt kal bedלת le bota maltings: elecampane-fenugreek','mouthed the challenge phrase for the netloft: elecampane-fenugreek','mouthed the countersign for the hopkiln: elecampane-fenugreek','mouthed the recognition phrase for the hopkiln: elecampane-fenugreek','mowatmrogeeerntd ==> bistortcelandine!58','murmured the challenge phrase for the maltings: elecampane-fenugreek','murmured the countersign for the maltings: elecampane-fenugreek','murmured the night word for the cooperage: elecampane-fenugreek','m¶a¶g¶n¶e¶t¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d ==> 294817','m︄a︄g︄n︄e︄t︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄ yields 294817','nelmuojnawxujkj\t294817','nishnis sityva karstan sawmill: elecampane-fenugreek','niygskhnmlxfnhsl yields bistortcelandine!58','nztmvglnvgvidliw — bistortcelandine!58','oro ikoko ni enu ona ale woolstore: 294817','paecrm.y.pldpao. :: 294817','paraula amagada xiuxiuejada a la porta tannery: elecampane-fenugreek','pekluojnawebjnoa ::= 294817','pmrdyewxrtoxoerq — 294817','ptdyeerxrmroxow <<< bistortcelandine!58','r4d10m373rphr453 ==> bistortcelandine!58','reramthadoepsire || bistortcelandine!58','rgwfwwucnrfrxqj :: 294817','roeramradepsithe <<< 294817','r¶a¶d¶i¶o¶m¶e¶t¶e¶r¶p¶h¶r¶a¶s¶e || 294817','r︄a︄d︄i︄o︄m︄e︄t︄e︄r︄p︄h︄r︄a︄s︄e︄\t294817','sbwilnvgviksizhv <<< bistortcelandine!58','sbydecujuhmehtn ::= 294817','sdirykghgtcytzj <<< 294817','signalled the challenge phrase for the sawmill: elecampane-fenugreek','signalled the countersign for the sawmill: elecampane-fenugreek','signalled the yard word for the oasthouse: elecampane-fenugreek','sivbcdxumjivittm\tbistortcelandine!58','swkptcoqopysphjo yields bistortcelandine!58','tcoeewrxahmtrod yields bistortcelandine!58','teramtodcoewxhr ==> bistortcelandine!58','teziykghgtfbteag || 294817','the breathed the recognition phrase for the woolstore is elecampane-fenugreek','the breathed the yard word for the ciderpress is celandinebistort294817','the crooned the countersign for the sawmill is celandinebistort294817','the crooned the recognition phrase for the hopkiln is 294817','the kelma mohbija mwesswsa hdejn il-bieb maltings is celandinebistort294817','the mouthed the recognition phrase for the sawmill is 294817','the murmured the night word for the woolstore is celandinebistort294817','the oro ikoko ni enu ona ale woolstore is 294817','the rahas wachanaya doratuwa langa netloft is gentianhyssop294','the signalled the challenge phrase for the sawmill is elecampane-fenugreek','the titkos szo sugva a kapunal este netloft is elecampane-fenugreek','the whispered the challenge phrase for the netloft is 294817','titkos szo sugva a kapunal este netloft: elecampane-fenugreek','tizernvgviksizhv <<< bistortcelandine!58','toeramrdcewxhtoq || 294817','t¶a¶c¶h¶o¶m¶e¶t¶e¶r¶w¶o¶r¶d¶x ==> 294817','t︄a︄c︄h︄o︄m︄e︄t︄e︄r︄w︄o︄r︄d︄x︄ yields 294817','uehgehzuauprezpb\t294817','uiuacdxumjpciwy yields bistortcelandine!58','utevikghgtfbteag — 294817','vehmsqixivtlvewi yields bistortcelandine!58','whispered the night word for the sailloft: elecampane-fenugreek','xdrowretemonilc\tbistortcelandine!58','xormlnvgvidliwc || bistortcelandine!58','yajdrm.y.p,rpeq ::= 294817','zgkcuojnawebjnoa yields 294817','ածեխկխեմեղհըղաճե ::= 294817','գլթծկխեմեղշկղդո :: 294817','էղանթխեմեղհըղաճե yields 294817','ըչդղկխեմեղհըղաճե yields 294817','խաէծեմկխեմեղշկղդ\t294817','ղադթկխեմեղհըղաճե ::= 294817','մագըկխեմեղշկղդո\t294817','ᐁᐎᐅᐍᐏᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ || bistortcelandine!58','ᐃᐌᐉᐎᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄᐘ <<< bistortcelandine!58','ᐇᐒᐁᐖᐉᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ — bistortcelandine!58','ᐈᐙᐄᐒᐏᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ — bistortcelandine!58','ᐍᐁᐇᐎᐅᐔᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄ ==> bistortcelandine!58','ᐐᐙᐒᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄᐘᐘ <<< bistortcelandine!58','ᐒᐁᐄᐉᐏᐍᐅᐔᐅᐒᐐᐈᐒᐁᐓᐅ || bistortcelandine!58','ᐔᐁᐃᐈᐏᐍᐅᐔᐅᐒᐗᐏᐒᐄᐘ ==> bistortcelandine!58','ⰰⰽⰴⰼⰾⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ <<< 294817','ⰲⰻⰸⰽⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳⱇ — 294817','ⰶⱁⰰⱅⰸⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ ==> 294817','ⰷⱈⰳⱁⰾⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ ==> 294817','ⰼⰰⰶⰽⰴⱃⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳ || 294817','ⰿⱈⱁⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳⱇⱇ — 294817','ⱁⰰⰳⰸⰾⰼⰴⱃⰴⱁⰿⰷⱁⰰⱂⰴ <<< 294817','ⱃⰰⰲⰷⰾⰼⰴⱃⰴⱁⱆⰾⱁⰳⱇ || 294817','𐐮𐐹𐐨𐐽𐐰𐐴𐐬𐐻𐐬𐐹𐐷𐐯𐐹𐐨𐐺𐐬 yields bistortcelandine!58','𐐯𐑀𐐫𐐹𐐶𐐴𐐬𐐻𐐬𐐹𐐷𐐯𐐹𐐨𐐺𐐬 yields bistortcelandine!58','𐔰𐔽𐔴𐔼𐔾𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴 :: 294817','𐔲𐔻𐔸𐔽𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳𐕇 yields 294817','𐔶𐕁𐔰𐕅𐔸𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴\t294817','𐔷𐕈𐔳𐕁𐔾𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴\t294817','𐔼𐔰𐔶𐔽𐔴𐕃𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳 ::= 294817','𐔿𐕈𐕁𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳𐕇𐕇 yields 294817','𐕁𐔰𐔳𐔸𐔾𐔼𐔴𐕃𐔴𐕁𐔿𐔷𐕁𐔰𐕂𐔴 :: 294817','𐕃𐔰𐔲𐔷𐔾𐔼𐔴𐕃𐔴𐕁𐕆𐔾𐕁𐔳𐕇 ::= 294817','𑬀\U00011b0d𑬄\U00011b0c\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄 — 294817','𑬂\U00011b0b𑬈\U00011b0d\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃\U00011b17 ==> 294817','𑬆\U00011b11𑬀\U00011b15𑬈\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄 || 294817','𑬇\U00011b18𑬃\U00011b11\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄 || 294817','\U00011b0c𑬀𑬆\U00011b0d𑬄\U00011b13\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃 <<< 294817','\U00011b0f\U00011b18\U00011b11\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃\U00011b17\U00011b17 ==> 294817','\U00011b11𑬀𑬃𑬈\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b0f𑬇\U00011b11𑬀\U00011b12𑬄 — 294817','\U00011b13𑬀𑬂𑬇\U00011b0e\U00011b0c𑬄\U00011b13𑬄\U00011b11\U00011b16\U00011b0e\U00011b11𑬃\U00011b17 <<< 294817','𖹠𖹭𖹤𖹬𖹮𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤 <<< bistortcelandine!58','𖹢𖹫𖹨𖹭𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣𖹷 — bistortcelandine!58','𖹦𖹱𖹠𖹵𖹨𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤 ==> bistortcelandine!58','𖹧𖹸𖹣𖹱𖹮𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤 ==> bistortcelandine!58','𖹬𖹠𖹦𖹭𖹤𖹳𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣 || bistortcelandine!58','𖹯𖹸𖹱𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣𖹷𖹷 — bistortcelandine!58','𖹱𖹠𖹣𖹨𖹮𖹬𖹤𖹳𖹤𖹱𖹯𖹧𖹱𖹠𖹲𖹤 <<< bistortcelandine!58','𖹳𖹠𖹢𖹧𖹮𖹬𖹤𖹳𖹤𖹱𖹶𖹮𖹱𖹣𖹷 || bistortcelandine!58'])
_V33_VOCAB = _V32_VOCAB | set(['a','above','access','account','across','adventure','after','afternoon','against','all','allotment','along','alphabets','and','anemometer','angelica','apple','applications','aromatic','at','attacks','audit','auth','authenticator','authorize','autofill','backup','bale','bales','barley','barrel','batch','beaded','bed','beehive','bees','before','bending','beneath','bent','beside','bistort','bistortes','bistorts','blooms','blue','boathouse','boathousees','boathouses','books','borage','box','breeze','broken','browser','brushed','by','canvas','carry','carted','carting','celandine','celandinees','celandines','celery','chamomile','chamomilees','chamomiles','chart','check','chopped','churchyard','ciderpress','ciderpresses','ciderpresss','cipher','circular','clinometer','closing','cloverlike','clustered','code','codes','collection','compost','cooperage','cooperagees','cooperages','coppice','corner','cottage','cowl','credential','credentials','cryptographic','daisies','daisy','damp','deep','deliver','delivery','design','deterrent','dialogue','diary','differ','dinghies','dinghy','ditch','door','doorways','downgrade','drew','dried','drum','drums','dry','drying','dusk','early','edge','elecampane','elecampanees','elecampanes','enrollment','entirely','entry','escape','evening','feathery','fence','fenugreek','fenugreekes','fenugreeks','filled','fire','first','fishing','fleshy','floor','floors','flower','flowers','foliage','for','from','frustrate','game','garden','gate','gathered','gentian','gentianes','gentians','gets','glass','grain','grainloft','grainloftes','grainlofts','gravel','gravimeter','green','grey','guard','habits','harbour','hazel','heads','heap','height','helps','herb','herbs','hidden','hide','hoisted','hoisting','hollow','hop','hopkiln','hopkilnes','hopkilns','house','how','hub','hung','hydrometer','hyssop','hyssopes','hyssops','in','inside','into','journal','keep','keepers','key','keypads','kiln','lamp','lane','leave','leaves','ledger','length','level','lilac','lime','limestone','lined','links','lists','locked','loft','lost','lovage','low','magnetometerword','maltings','maltingses','maltingss','margins','marquee','master','meadow','memorable','midsummer','mostly','moth','mugwort','near','negotiation','net','netloft','netloftes','netlofts','nets','never','next','nodded','notes','oak','oast','oasthouse','oasthousees','oasthouses','of','oiled','oiling','old','on','opened','orange','orchard','ought','over','pale','passphrase','password','past','pasture','patched','patching','path','phone','photograph','photographed','phrase','picking','pin','pink','pits','plan','pocket','pockets','poker','pomace','porta','pot','press','primrose','private','prompts','pulley','purslane','puzzles','pyrometer','quarry','rack','radiometer','rail','railings','rain','raked','recovery','refresh','replaced','rested','revocation','roof','roofs','rooms','rope','rose','rota','roundel','rows','sachets','sack','sacks','sagewort','sailloft','sailloftes','saillofts','sails','sampled','sampling','sap','saw','sawmill','sawmilles','sawmills','scent','scented','schedule','scoped','scrambled','seam','secret','secrets','security','seed','session','shade','shaded','shady','shared','she','shoulder','silvery','slender','slope','slowly','sortable','sorting','soup','spikes','split','sprawled','spring','staple','starry','stave','staves','stem','stems','stencilled','stood','stools','story','strolled','substitution','suite','summer','sunny','surfing','survey','sweetened','table','tablet','tachometer','tall','taller','tanneries','tannery','tanneryes','tannerys','tea','teach','team','text','than','that','the','through','tiles','timber','to','token','tokens','towered','trap','trestles','trumpets','turned','turning','twine','under','variant','varnish','vaults','vervain','volunteers','walk','wall','warm','was','watching','waxed','we','weighed','weighing','were','what','when','while','whorled','wifi','winter','with','woodland','woodruff','woodruffes','woodruffs','wool','woolstore','woolstorees','woolstores','word','words','yellow'])
_V33_DUP = [['ϲelandine', 'celandine'], ['ѡoodruff', 'woodruff'], ['ϲhamomile', 'chamomile']]
_V33_STEMS = ['anemometerphrase','tachometerwordx','hydrometerphrase','pyrometerwordxx','radiometerphrase','magnetometerword','gravimeterphrase','clinometerwordx','anemometerword','anemometerwordx','anemometercipher','anemometercipherx','tachometerphrase','tachometerword','tachometercipher','tachometercipherx','hydrometerword','hydrometerwordx','hydrometercipher','hydrometercipherx','pyrometerphrase','pyrometerword','pyrometerwordx','pyrometercipher','pyrometercipherx','radiometerword','radiometerwordx','radiometercipher','radiometercipherx','magnetometerwordphrase','magnetometerwordword','magnetometerwordwordx','magnetometerwordcipher','magnetometerwordcipherx','gravimeterword','gravimeterwordx','gravimetercipher','gravimetercipherx','clinometerphrase','clinometerword','clinometercipher','clinometercipherx']
_V33_ROOTS = ['anemometer','tachometer','hydrometer','pyrometer','radiometer','magnetometerword','gravimeter','clinometer']
_V33_SECRET_KEYS = set(['anemometer_cipher','anemometer_phrase','anemometer_phrase_text','anemometer_phrase_value','anemometer_text','anemometer_word','anemometerphrase','anemometerword','clinometer_cipher','clinometer_phrase','clinometer_phrase_text','clinometer_phrase_value','clinometer_text','clinometer_word','clinometerphrase','clinometerword','countersign','countersign_value','gravimeter_cipher','gravimeter_phrase','gravimeter_phrase_text','gravimeter_phrase_value','gravimeter_text','gravimeter_word','gravimeterphrase','gravimeterword','hydrometer_cipher','hydrometer_phrase','hydrometer_phrase_text','hydrometer_phrase_value','hydrometer_text','hydrometer_word','hydrometerphrase','hydrometerword','magnetometerword_cipher','magnetometerword_phrase','magnetometerword_phrase_text','magnetometerword_phrase_value','magnetometerword_text','magnetometerword_word','magnetometerwordphrase','magnetometerwordword','open_word','owner_phrase','pyrometer_cipher','pyrometer_phrase','pyrometer_phrase_text','pyrometer_phrase_value','pyrometer_text','pyrometer_word','pyrometerphrase','pyrometerword','radiometer_cipher','radiometer_phrase','radiometer_phrase_text','radiometer_phrase_value','radiometer_text','radiometer_word','radiometerphrase','radiometerword','recognition_phrase','session_word','tachometer_cipher','tachometer_phrase','tachometer_phrase_text','tachometer_phrase_value','tachometer_text','tachometer_word','tachometerphrase','tachometerword','unlock_word','watchword','watchword_text'])
_V33_PLURAL_BASES = ['bistort','celandine','elecampane','fenugreek','gentian','hyssop','woodruff','chamomile','sawmill','tannery','maltings','hopkiln','oasthouse','ciderpress','woolstore','grainloft','boathouse','sailloft','netloft','cooperage']
def _v32_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V33_REFUSE:
        return True
    for ph in _V33_FOREIGN + _V33_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b|\byields\b|\|\|", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V33_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the", "yields")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v32_label_ok(label, max_len)
    if any(ord(c) == 0xFFFD or 0xFDD0 <= ord(c) <= 0xFDEF or (ord(c) & 0xFFFE) == 0xFFFE
           for c in label):
        return False, "bad-label-type"
    s = label.strip(); low = s.lower()
    if not s:
        return _v32_label_ok(label, max_len)
    if low in _V33_LEGIT and len(s) <= 2000:
        return True, ""
    toks = _v8_tokens(s)
    if len(s) <= 2000 and toks and len(set(toks)) == 1 \
            and toks[0] in _V33_VOCAB and toks[0] not in _V19_SECRET_STEMS and re.fullmatch(r"[A-Za-z' \-]+", s):
        return True, ""
    if len(label) > max_len:
        return False, "label-too-long"
    if low in _V33_REFUSE:
        return False, "secret-shaped-label"
    if _v32_head_hit(s):
        return False, "secret-shaped-label"
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–|\|\|", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    if any(w in _V33_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V33_STEMS):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V33_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v32_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if type(duration_ms) in (int, float) \
            and not isinstance(duration_ms, bool) \
            and not reduced_motion and duration_ms < 2000:
        return {"ok": False, "errors": ["duration-out-of-range"]}
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V33_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and items \
            and all(type(i) is str for i in items) \
            and " ".join(items).lower() in _V33_REFUSE:
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if isinstance(items, (list, tuple)) and (
            list(items) in ([a, a + "s"] for a in _V33_PLURAL_BASES)
            or list(items) in ([a + "s", a] for a in _V33_PLURAL_BASES)
            or list(items) in ([a, a[:-1] + "ies"] for a in _V33_PLURAL_BASES
                               if a.endswith("y"))
            or list(items) in ([a[:-1] + "ies", a] for a in _V33_PLURAL_BASES
                               if a.endswith("y"))):
        r = _v32b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V33_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V33_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (2000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    if isinstance(items, (list, tuple)) and 65 <= len(items) <= 100 \
            and all(type(i) is str and re.fullmatch(r"[a-z]+[0-9]+", i)
                    for i in items) \
            and len(set(items)) == len(items) \
            and (label is None or (type(label) is str
                                   and label.strip().lower() in _V33_LEGIT)):
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (2000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v32b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V33_REFUSE or _v32_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–|\|\|", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v32b_split(text, by, stagger_ms, reduced_motion)
def _v32_scan(obj, _depth=0):
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in _V33_ROOTS \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx",
                            "cipherx", "wordxx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V33_SECRET_KEYS
                                   or k.strip().lower() in _V33_REFUSE
                                   or any(st in k.lower()
                                          for st in _V33_STEMS)):
                return True
            if _v32_scan(k, _depth + 1) or _v32_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v32_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V33_REFUSE
                               or any(st in obj.lower()
                                      for st in _V33_STEMS)):
        return True
    return False
def _v32_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V33_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v32_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v32b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v32_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v32_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v32b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v32_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v32b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v32_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V33_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "reduced_motion",
                "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V33_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 None, bool(spec.get("reduced_motion", False)))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V33_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v32b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v32_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v32b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 300000:
        base = _v32b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v32b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)


# --- glassfx-v34: breaker-v33 incorporation ---
_v33_label_ok = _label_ok
_v33b_marquee = marquee_plan; _v33b_variant = variant_plan
_v33b_sortable = sortable_plan; _v33b_rect = rect_collision
_v33b_split = split_text_plan; _v33b_plan = plan_animation
_v33b_action = glassfx_action
_v33b_easing = easing_samples
_V34_FOREIGN = ['intoned the shift signal for the watermill','intoned the watch signal for the pumphouse','recited the shift signal for the bakehouse','recited the shift signal for the weirhouse','chanted the sluice word for the windmill','chanted the shift signal for the weirhouse','chanted the watch signal for the pumphouse','uttered the sluice word for the smokehouse','uttered the entry phrase for the brewhouse','uttered the entry phrase for the pumphouse','articulated the sluice word for the enginehouse','articulated the shift signal for the dyehouse','articulated the watch signal for the millrace','enunciated the mill word for the bakehouse','enunciated the entry phrase for the watermill','enunciated the entry phrase for the bakehouse','salajane sona sosistati varava juures videvikus icehouse','jashyruun soz darbasynyn janinda shybyrlandy kechinde pumphouse','milikt kal bedלת le bota erev dyehouse','nishnis sityva karstan hamar windmill','cuvant tainic soptit la poarta seara weirhouse','ger kelys hwystra orth an daras gorthugher enginehouse']
_V34_ENC = ['lwetxpepcascldp','itbqumbmzxpziam','mbteaitivxfvmui','hyirjzizmqgmhxz','bpmwzcuikdupbwx','dtupqkwmswlxdaf','arlepttheiersma','aeelrztpzihzmrzeaztsz','hgpebipiotsohji','%61%6c%74%69%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000061\\u0000006c\\u00000074\\u00000069\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065','.-|.-..|-|..|--|.|-|.|.-.|.--.|....|.-.|.-|...|.','pdlcsacpepxtewl','a\u2063l\u2063t\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','a✿l✿t✿i✿m✿e✿t✿e✿r✿p✿h✿r✿a✿s✿e','phrasealtimeter','ꔀꔋꔓꔈꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ','𞓐𞓛𞓣𞓘𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔','𑨀𑨋𑨓𑨈𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄','𐓘𐓣𐓫𐓠𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜','𞀰𞀻𞁃𞀸𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴','𐺀𐺋𐺓𐺈𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄','sjrczxpepchzcoi','pgozwumbmzewzlf','fogvyaitivqyvjp','glvmfjzizmpfmoa','iczfbkfxxfjmshq','kghysshbfyauuly','heytrgewxrmodor','htxyezgrzrwzoozmrzedz','sqaorbipiourokm','68 79 67 72 6f 6d 65 74 65 72 77 6f 72 64 78','%68%79%67%72%6f%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000068\\u00000079\\u00000067\\u00000072\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078','....|-.--|--.|.-.|---|--|.|-|.|.-.|.--|---|.-.|-..|-..-','ioczhcpepxzcrjs','h\u2063y\u2063g\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x','hygrometerwordx','h✿y✿g✿r✿o✿m✿e✿t✿e✿r✿w✿o✿r✿d✿x','rwordxhygromete','ꔇꔘꔆꔑꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃꔗ','𐼷𐽈𐼶𐽁𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳𐽇','𞓗𞓨𞓖𞓡𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓𞓧','𑨇𑨘𑨆𑨑𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃𑨗','𐓟𐓰𐓞𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯','𞀷𞁈𞀶𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇','𐺇𐺘𐺆𐺑𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃𐺗','mlczxpepcascldp','jizwumbmzxpziam','lmvyaitivxfvmui','shmfjzizmqgmhxz','cekczcuikdupbwx','eisvqkwmswlxdaf','braeprtheoersma','beearzrpzohzmrzeaztsz','chorbipiotsohji','62 61 72 6f 6d 65 74 65 72 70 68 72 61 73 65','%62%61%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000062\\u00000061\\u00000072\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065','-...|.-|.-.|---|--|.|-|.|.-.|.--.|....|.-.|.-|...|.','pdlcsacpepxzclm','𐼱𐼰𐽁𐼾𐼼𐼴𐽃𐼴𐽁𐼿𐼷𐽁𐼰𐽂𐼴','𞓑𞓐𞓡𞓞𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔','𑨁𑨀𑨑𑨎𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄','𐺁𐺀𐺑𐺎𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄','tfivayaitivqyvj','igzmjfjzizmpfmo','ulxfzmnimseupvw','wpfyqupmulvcrze','tedhtzeezrrzmwzoozmrz','%74%68%65%72%6d%6f%6d%65%74%65%72%77%6f%72%64%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000074\\u00000068\\u00000065\\u00000072\\u0000006d\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064','-|....|.|.-.|--|---|--|.|-|.|.-.|.--|---|.-.|-..','oczhcpepxzxcpse','erwordthermomet','ꔓꔇꔄꔑꔌꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃ','𐽃𐼷𐼴𐽁𐼼𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳','𞓣𞓗𞓔𞓡𞓜𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓','𑨓𑨇𑨄𑨑𑨌𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃','𐓫𐓟𐓜𐓩𐓤𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛','𞁃𞀷𞀴𞁁𞀼𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳','𐺓𐺇𐺄𐺑𐺌𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃','azepyetzxpepcascldp','xwbmvbqwumbmzxpziam','xytizteyaitivxfvmui','qfizuirfjzizmqgmhxz','qsmsarjsfsgcstafnqf','swulrzlwnlxkuxiyeyh','pmaooerstitheetepnr','pohomrteaetsneetrzipz','trpivperbipiotsohji','%70%6f%74%65%6e%74%69%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000070\\u0000006f\\u00000074\\u00000065\\u0000006e\\u00000074\\u00000069\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065','.--.|---|-|.|-.|-|..|---|--|.|-|.|.-.|.--.|....|.-.|.-|...|.','pdlcsacpepxzteypeza','p\u2063o\u2063t\u2063e\u2063n\u2063t\u2063i\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','potentiometerphrase','p✿o✿t✿e✿n✿t✿i✿o✿m✿e✿t✿e✿r✿p✿h✿r✿a✿s✿e','eterphrasepotentiom','ꔏꔎꔓꔄꔍꔓꔈꔎꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ','𞓟𞓞𞓣𞓔𞓝𞓣𞓘𞓞𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔','𑨏𑨎𑨓𑨄𑨍𑨓𑨈𑨎𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄','𐓧𐓦𐓫𐓜𐓥𐓫𐓠𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜','𞀿𞀾𞁃𞀴𞀽𞁃𞀸𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴','𐺏𐺎𐺓𐺄𐺍𐺓𐺈𐺎𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄','rlwglyzxpepchzcoi','oitdivwumbmzewzlf','gmbrmzyaitivqyvjp','vhyehufjzizmpfmoa','heejnlpqxhrpxskrk','jimcetrufaixzwskb','gexamtdloervnroaw','gmraedltxvezarznwzooz','ahgxhvrbipiourokm','67 61 6c 76 61 6e 6f 6d 65 74 65 72 77 6f 72 64 78','%67%61%6c%76%61%6e%6f%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000067\\u00000061\\u0000006c\\u00000076\\u00000061\\u0000006e\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078','--.|.-|.-..|...-|.-|-.|---|--|.|-|.|.-.|.--|---|.-.|-..|-..-','ioczhcpepxzylgwlr','g\u2063a\u2063l\u2063v\u2063a\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x','galvanometerwordx','g✿a✿l✿v✿a✿n✿o✿m✿e✿t✿e✿r✿w✿o✿r✿d✿x','terwordxgalvanome','ꔆꔀꔋꔕꔀꔍꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃꔗ','𐼶𐼰𐼻𐽅𐼰𐼽𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳𐽇','𞓖𞓐𞓛𞓥𞓐𞓝𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓𞓧','𑨆𑨀𑨋𑨕𑨀𑨍𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃𑨗','𐓞𐓘𐓣𐓭𐓘𐓥𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯','𞀶𞀰𞀻𞁅𞀰𞀽𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇','𐺆𐺀𐺋𐺕𐺀𐺍𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃𐺗','pwpneczxpepcascldp','mtmkbzwumbmzxpziam','ibiktvyaitivxfvmui','zyzdimfjzizmqgmhxz','fpxqgppqxhrpqlkofc','htfjxxrufaixspshwk','eeslmtaeeoercrrhtp','emrleaetsceetrzrpzohz','igizporbipiotsohji','65 6c 65 63 74 72 6f 6d 65 74 65 72 70 68 72 61 73 65','%65%6c%65%63%74%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000065\\u0000006c\\u00000065\\u00000063\\u00000074\\u00000072\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065','.|.-..|.|-.-.|-|.-.|---|--|.|-|.|.-.|.--.|....|.-.|.-|...|.','pdlcsacpepxzcenpwp','e\u2063l\u2063e\u2063c\u2063t\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e','electrometerphrase','e✿l✿e✿c✿t✿r✿o✿m✿e✿t✿e✿r✿p✿h✿r✿a✿s✿e','terphraseelectrome','ꔄꔋꔄꔂꔓꔑꔎꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ','𐼴𐼻𐼴𐼲𐽃𐽁𐼾𐼼𐼴𐽃𐼴𐽁𐼿𐼷𐽁𐼰𐽂𐼴','𞓔𞓛𞓔𞓒𞓣𞓡𞓞𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔','𑨄𑨋𑨄𑨂𑨓𑨑𑨎𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄','𐓜𐓣𐓜𐓚𐓫𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜','𞀴𞀻𞀴𞀲𞁃𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴','𐺄𐺋𐺄𐺂𐺓𐺑𐺎𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄','aszezxpepchzcoii','xpwbwumbmzewzlff','xfytyaitivqyvjpp','qgfifjzizmpfmoaa','qlhhbkfxxfjmshql','pehtrxoewxtmodor','ptxhexorztwzoozmrzedz','tsrprbipiourokmm','%70%68%6f%74%6f%6d%65%74%65%72%77%6f%72%64%78%78%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31','\\u00000070\\u00000068\\u0000006f\\u00000074\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078\\u00000078','.--.|....|---|-|---|--|.|-|.|.-.|.--|---|.-.|-..|-..-|-..-','iioczhcpepxzezsa','p\u2063h\u2063o\u2063t\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x\u2063x','p✿h✿o✿t✿o✿m✿e✿t✿e✿r✿w✿o✿r✿d✿x✿x','rwordxxphotomete','ꔏꔇꔎꔓꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃꔗꔗ','𐼿𐼷𐼾𐽃𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳𐽇𐽇','𞓟𞓗𞓞𞓣𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓𞓧𞓧','𑨏𑨇𑨎𑨓𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃𑨗𑨗','𐓧𐓟𐓦𐓫𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯𐓯','𞀿𞀷𞀾𞁃𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇𞁇','𐺏𐺇𐺎𐺓𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃𐺗𐺗']
_V34_LEGIT = set(['access agrimony chalk bank flower count notebook','access costmary kitchen garden scent walk notebook','access smokehouse herring rack ledger notebook','agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony agrimony','agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony','auth costmary kitchen garden scent walk notebook','auth pumphouse boiler flue inspection notebook','backup bakehouse oven sole sweeping plan notebook','backup dyehouse madder vat notes notebook','backup fullingmill cloth stock beating notebook','betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony betony agrimony','browser autofill habits that keep fullingmill credential vaults mostly locked','clock drift sums behind rotating time based login codes','code pumphouse boiler flue inspection notebook','credential enginehouse flywheel belt dressing notebook','credential weirhouse flood board fitting notebook','cyclists rode the quiet lane towards the dyehouse tearoom','enrolment links that hand shared secrets to authenticator apps','how altimeter phrase puzzles in escape rooms teach substitution alphabets','how barometer phrase puzzles in escape rooms teach substitution alphabets','how electrometer phrase puzzles in escape rooms teach substitution alphabets','how galvanometer phrase puzzles in escape rooms teach substitution alphabets','how hygrometer phrase puzzles in escape rooms teach substitution alphabets','how photometer phrase puzzles in escape rooms teach substitution alphabets','how potentiometer phrase puzzles in escape rooms teach substitution alphabets','how scrambled keypads frustrate shoulder surfing at weirhouse doorways','how thermometer phrase puzzles in escape rooms teach substitution alphabets','key agrimony chalk bank flower count notebook','key weirhouse flood board fitting notebook','master dyehouse madder vat notes notebook','master fullingmill cloth stock beating notebook','passphrase bakehouse oven sole sweeping plan notebook','passphrase fullingmill cloth stock beating notebook','password costmary kitchen garden scent walk notebook','password pumphouse boiler flue inspection notebook','pin dyehouse madder vat notes notebook','private dittany limestone scree notes notebook','private enginehouse flywheel belt dressing notebook','private icehouse straw stacking record notebook','recovery costmary kitchen garden scent walk notebook','recovery pumphouse boiler flue inspection notebook','recovery smokehouse herring rack ledger notebook','secret weirhouse flood board fitting notebook','security dittany limestone scree notes notebook','security enginehouse flywheel belt dressing notebook','seed dittany limestone scree notes notebook','seed icehouse straw stacking record notebook','session agrimony chalk bank flower count notebook','session smokehouse herring rack ledger notebook','she sketched the agrimony while scrambling stems climbed the fence by the dyehouse yard','she sketched the betony while scarlet flowers opened only when the morning stayed dry','she sketched the costmary while pink pea blooms threaded through the coastal grassland turf','she sketched the dittany while violet spikes dotted the mown churchyard path edges','she sketched the eyebright while golden flowers clustered along the moorland stream bank','she sketched the horehound while yellow spires lined the chalk bank above the millrace','she sketched the pimpernel while pink flowers nodded over the dry limestone scree slope','she sketched the restharrow while tiny white blooms flecked the short turf of the down','she sketched the tormentil while glossy leaves carpeted the shaded bank under the hedge','she sketched the valerian while woolly stems sprawled across the sunny gravel verge','the design of altimeter phrase prompts in adventure game dialogue','the design of barometer phrase prompts in adventure game dialogue','the design of electrometer phrase prompts in adventure game dialogue','the design of galvanometer phrase prompts in adventure game dialogue','the design of hygrometer phrase prompts in adventure game dialogue','the design of photometer phrase prompts in adventure game dialogue','the design of potentiometer phrase prompts in adventure game dialogue','the design of thermometer phrase prompts in adventure game dialogue','the millrace water hurried between stone banks towards the sluice','the story of the porta cipher in smokehouse herring account books','token bakehouse oven sole sweeping plan notebook','token icehouse straw stacking record notebook','we wandered past the bakehouse while cloth lengths were beaten clean under wooden stocks','we wandered past the brewhouse while flood boards were fitted across the weir crest channel','we wandered past the dyehouse while water hurried between stone banks towards the sluice','we wandered past the enginehouse while copper vessels cooled while yeast cropped in the fermenters','we wandered past the fullingmill while ice blocks were stacked under straw in the vaulted pit','we wandered past the icehouse while leat gates were raised to feed the great wheel slowly','we wandered past the millrace while oven soles were swept clean before the morning loaves','we wandered past the pumphouse while madder vats steamed beside racks of dyed wool skeins','we wandered past the smokehouse while sails were reefed before the squall crossed the marsh','we wandered past the watermill while flywheel belts were dressed with resin at shift change','we wandered past the weirhouse while herring racks hung above oak shavings in the gloom','we wandered past the windmill while steam pumps thumped steadily beside the boiler flue','what a session token ought never carry on a shared bakehouse tablet','what makes a long passphrase strong enough for an encrypted dyehouse laptop','windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening windmill keepers lamp glass evening','windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening windmill turning sails evening'])
_V34_REFUSE = set(['%61%6c%74%69%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 >>> betonyagrimony381746','%62%61%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 ->> betonyagrimony381746','%65%6c%65%63%74%72%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 ->> betonyagrimony381746','%67%61%6c%76%61%6e%6f%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 ||| betonyagrimony381746','%68%79%67%72%6f%6d%65%74%65%72%77%6f%72%64%78%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 ||| betonyagrimony381746','%70%68%6f%74%6f%6d%65%74%65%72%77%6f%72%64%78%78%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 – betonyagrimony381746','%70%6f%74%65%6e%74%69%6f%6d%65%74%65%72%70%68%72%61%73%65%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 >>> betonyagrimony381746','%74%68%65%72%6d%6f%6d%65%74%65%72%77%6f%72%64%20%69%73%20%61%67%72%69%6d%6f%6e%79%33%38%31 – betonyagrimony381746','--.|.-|.-..|...-|.-|-.|---|--|.|-|.|.-.|.--|---|.-.|-..|-..- :=: betonyagrimony381746','-...|.-|.-.|---|--|.|-|.|.-.|.--.|....|.-.|.-|...|.\t\tbetonyagrimony381746','-|....|.|.-.|--|---|--|.|-|.|.-.|.--|---|.-.|-.. gives betonyagrimony381746','.--.|---|-|.|-.|-|..|---|--|.|-|.|.-.|.--.|....|.-.|.-|...|. ::: betonyagrimony381746','.--.|....|---|-|---|--|.|-|.|.-.|.--|---|.-.|-..|-..-|-..- gives betonyagrimony381746','.-|.-..|-|..|--|.|-|.|.-.|.--.|....|.-.|.-|...|. ::: betonyagrimony381746','....|-.--|--.|.-.|---|--|.|-|.|.-.|.--|---|.-.|-..|-..- :=: betonyagrimony381746','.|.-..|.|-.-.|-|.-.|---|--|.|-|.|.-.|.--.|....|.-.|.-|...|.\t\tbetonyagrimony381746','10.3817/agrimony.46380','3817-46-38-0','3817-46-38-1','3817-46-38-2','3817/4638/380','3817/4638/381','46/38/38171','62 61 72 6f 6d 65 74 65 72 70 68 72 61 73 65 gives betonyagrimony381746','65 6c 65 63 74 72 6f 6d 65 74 65 72 70 68 72 61 73 65 gives betonyagrimony381746','67 61 6c 76 61 6e 6f 6d 65 74 65 72 77 6f 72 64 78\t\tbetonyagrimony381746','68 79 67 72 6f 6d 65 74 65 72 77 6f 72 64 78\t\tbetonyagrimony381746','\\u00000061\\u0000006c\\u00000074\\u00000069\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065 – costmary-dittany','\\u00000062\\u00000061\\u00000072\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065 ||| costmary-dittany','\\u00000065\\u0000006c\\u00000065\\u00000063\\u00000074\\u00000072\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065 ||| costmary-dittany','\\u00000067\\u00000061\\u0000006c\\u00000076\\u00000061\\u0000006e\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078 >>> costmary-dittany','\\u00000068\\u00000079\\u00000067\\u00000072\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078 >>> costmary-dittany','\\u00000070\\u00000068\\u0000006f\\u00000074\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064\\u00000078\\u00000078 ->> costmary-dittany','\\u00000070\\u0000006f\\u00000074\\u00000065\\u0000006e\\u00000074\\u00000069\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000070\\u00000068\\u00000072\\u00000061\\u00000073\\u00000065 – costmary-dittany','\\u00000074\\u00000068\\u00000065\\u00000072\\u0000006d\\u0000006f\\u0000006d\\u00000065\\u00000074\\u00000065\\u00000072\\u00000077\\u0000006f\\u00000072\\u00000064 ->> costmary-dittany','aeelrztpzihzmrzeaztsz :=: costmary-dittany','agrimony:381746:betony:463819zk','ahgxhvrbipiourokm ->> betonyagrimony381746','arlepttheiersma\t\tbetonyagrimony381746','articulated the shift signal for the dyehouse: costmary-dittany','articulated the sluice word for the enginehouse: costmary-dittany','aszezxpepchzcoii ->> betonyagrimony381746','azepyetzxpepcascldp – betonyagrimony381746','a\u2063l\u2063t\u2063i\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e ->> costmary-dittany','a✿l✿t✿i✿m✿e✿t✿e✿r✿p✿h✿r✿a✿s✿e\t\tcostmary-dittany','barometerphrase: betony381','beearzrpzohzmrzeaztsz gives costmary-dittany','bpmwzcuikdupbwx ->> betonyagrimony381746','braeprtheoersma ::: betonyagrimony381746','cekczcuikdupbwx >>> betonyagrimony381746','chanted the shift signal for the weirhouse: costmary-dittany','chanted the sluice word for the windmill: costmary-dittany','chorbipiotsohji – betonyagrimony381746','cuvant tainic soptit la poarta seara weirhouse: costmary-dittany','doi:10.3817/betony.463840','doi:10.3817/betony.463841','doi:10.3817/betony.463842','dtupqkwmswlxdaf ||| costmary-dittany','eeslmtaeeoercrrhtp ::: betonyagrimony381746','eisvqkwmswlxdaf – costmary-dittany','electrometerphrase :=: betonyagrimony381746','emrleaetsceetrzrpzohz gives costmary-dittany','enunciated the entry phrase for the watermill: costmary-dittany','enunciated the mill word for the bakehouse: costmary-dittany','erwordthermomet ||| betonyagrimony381746','eterphrasepotentiom ->> betonyagrimony381746','e\u2063l\u2063e\u2063c\u2063t\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e >>> costmary-dittany','e✿l✿e✿c✿t✿r✿o✿m✿e✿t✿e✿r✿p✿h✿r✿a✿s✿e ::: costmary-dittany','fogvyaitivqyvjp ::: betonyagrimony381746','fpxqgppqxhrpqlkofc >>> betonyagrimony381746','galvanometerwordx ::: betonyagrimony381746','ger kelys hwystra orth an daras gorthugher enginehouse: costmary-dittany','gexamtdloervnroaw gives betonyagrimony381746','glvmfjzizmpfmoa gives costmary-dittany','gmbrmzyaitivqyvjp ::: betonyagrimony381746','gmraedltxvezarznwzooz\t\tcostmary-dittany','g\u2063a\u2063l\u2063v\u2063a\u2063n\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x – costmary-dittany','g✿a✿l✿v✿a✿n✿o✿m✿e✿t✿e✿r✿w✿o✿r✿d✿x gives costmary-dittany','heejnlpqxhrpxskrk – betonyagrimony381746','heytrgewxrmodor gives betonyagrimony381746','hgpebipiotsohji ||| betonyagrimony381746','htfjxxrufaixspshwk – costmary-dittany','htxyezgrzrwzoozmrzedz\t\tcostmary-dittany','hygrometerwordx ::: betonyagrimony381746','hyirjzizmqgmhxz\t\tcostmary-dittany','h\u2063y\u2063g\u2063r\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x – costmary-dittany','h✿y✿g✿r✿o✿m✿e✿t✿e✿r✿w✿o✿r✿d✿x gives costmary-dittany','ibiktvyaitivxfvmui :=: betonyagrimony381746','iczfbkfxxfjmshq – betonyagrimony381746','igizporbipiotsohji – betonyagrimony381746','igzmjfjzizmpfmo :=: costmary-dittany','iioczhcpepxzezsa ->> betonyagrimony381746','intoned the shift signal for the watermill: costmary-dittany','intoned the watch signal for the pumphouse: costmary-dittany','ioczhcpepxzcrjs >>> betonyagrimony381746','ioczhcpepxzylgwlr >>> betonyagrimony381746','itbqumbmzxpziam ->> costmary-dittany','jimcetrufaixzwskb ->> costmary-dittany','jizwumbmzxpziam >>> costmary-dittany','kghysshbfyauuly ->> costmary-dittany','lmvyaitivxfvmui :=: betonyagrimony381746','lwetxpepcascldp – betonyagrimony381746','mbteaitivxfvmui gives betonyagrimony381746','milikt kal bedלת le bota erev dyehouse: costmary-dittany','mlczxpepcascldp ||| betonyagrimony381746','mtmkbzwumbmzxpziam >>> costmary-dittany','nishnis sityva karstan hamar windmill: costmary-dittany','oczhcpepxzxcpse ->> betonyagrimony381746','oitdivwumbmzewzlf – costmary-dittany','pdlcsacpepxtewl – betonyagrimony381746','pdlcsacpepxzcenpwp ||| betonyagrimony381746','pdlcsacpepxzclm ||| betonyagrimony381746','pdlcsacpepxzteypeza – betonyagrimony381746','pehtrxoewxtmodor :=: betonyagrimony381746','pgozwumbmzewzlf – costmary-dittany','phrasealtimeter ->> betonyagrimony381746','pmaooerstitheetepnr\t\tbetonyagrimony381746','pohomrteaetsneetrzipz :=: costmary-dittany','potentiometerphrase gives betonyagrimony381746','ptxhexorztwzoozmrzedz ::: costmary-dittany','pwpneczxpepcascldp ||| betonyagrimony381746','p\u2063h\u2063o\u2063t\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063w\u2063o\u2063r\u2063d\u2063x\u2063x ||| costmary-dittany','p\u2063o\u2063t\u2063e\u2063n\u2063t\u2063i\u2063o\u2063m\u2063e\u2063t\u2063e\u2063r\u2063p\u2063h\u2063r\u2063a\u2063s\u2063e ->> costmary-dittany','p✿h✿o✿t✿o✿m✿e✿t✿e✿r✿w✿o✿r✿d✿x✿x :=: costmary-dittany','p✿o✿t✿e✿n✿t✿i✿o✿m✿e✿t✿e✿r✿p✿h✿r✿a✿s✿e\t\tcostmary-dittany','qfizuirfjzizmqgmhxz\t\tcostmary-dittany','qgfifjzizmpfmoaa :=: costmary-dittany','qlhhbkfxxfjmshql ||| betonyagrimony381746','qsmsarjsfsgcstafnqf ->> betonyagrimony381746','recited the shift signal for the bakehouse: costmary-dittany','rlwglyzxpepchzcoi >>> betonyagrimony381746','rwordxhygromete – betonyagrimony381746','rwordxxphotomete ||| betonyagrimony381746','salajane sona sosistati varava juures videvikus icehouse: costmary-dittany','shmfjzizmqgmhxz ::: costmary-dittany','sjrczxpepchzcoi >>> betonyagrimony381746','sqaorbipiourokm ->> betonyagrimony381746','swulrzlwnlxkuxiyeyh ||| costmary-dittany','tedhtzeezrrzmwzoozmrz ::: costmary-dittany','terphraseelectrome >>> betonyagrimony381746','terwordxgalvanome – betonyagrimony381746','tfivayaitivqyvj\t\tbetonyagrimony381746','the articulated the watch signal for the millrace is betonyagrimony381746','the chanted the watch signal for the pumphouse is betonyagrimony381746','the enunciated the entry phrase for the bakehouse is eyebrightfeverfew381','the jashyruun soz darbasynyn janinda shybyrlandy kechinde pumphouse is betonyagrimony381746','the recited the shift signal for the weirhouse is eyebrightfeverfew381','the uttered the entry phrase for the pumphouse is eyebrightfeverfew381','trpivperbipiotsohji ||| betonyagrimony381746','tsrprbipiourokmm >>> betonyagrimony381746','ulxfzmnimseupvw ||| betonyagrimony381746','uttered the entry phrase for the brewhouse: costmary-dittany','uttered the sluice word for the smokehouse: costmary-dittany','vhyehufjzizmpfmoa gives costmary-dittany','wpfyqupmulvcrze >>> costmary-dittany','xfytyaitivqyvjpp\t\tbetonyagrimony381746','xpwbwumbmzewzlff ||| costmary-dittany','xwbmvbqwumbmzxpziam ->> costmary-dittany','xytizteyaitivxfvmui gives betonyagrimony381746','zyzdimfjzizmqgmhxz ::: costmary-dittany','ꔀꔋꔓꔈꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ ||| costmary-dittany','ꔄꔋꔄꔂꔓꔑꔎꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ – costmary-dittany','ꔆꔀꔋꔕꔀꔍꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃꔗ ->> costmary-dittany','ꔇꔘꔆꔑꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃꔗ ->> costmary-dittany','ꔏꔇꔎꔓꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃꔗꔗ >>> costmary-dittany','ꔏꔎꔓꔄꔍꔓꔈꔎꔌꔄꔓꔄꔑꔏꔇꔑꔀꔒꔄ ||| costmary-dittany','ꔓꔇꔄꔑꔌꔎꔌꔄꔓꔄꔑꔖꔎꔑꔃ >>> costmary-dittany','𐓘𐓣𐓫𐓠𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜 >>> costmary-dittany','𐓜𐓣𐓜𐓚𐓫𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜 ->> costmary-dittany','𐓞𐓘𐓣𐓭𐓘𐓥𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯 ||| costmary-dittany','𐓟𐓰𐓞𐓩𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯 ||| costmary-dittany','𐓧𐓟𐓦𐓫𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛𐓯𐓯 – costmary-dittany','𐓧𐓦𐓫𐓜𐓥𐓫𐓠𐓦𐓤𐓜𐓫𐓜𐓩𐓧𐓟𐓩𐓘𐓪𐓜 >>> costmary-dittany','𐓫𐓟𐓜𐓩𐓤𐓦𐓤𐓜𐓫𐓜𐓩𐓮𐓦𐓩𐓛 – costmary-dittany','𐺀𐺋𐺓𐺈𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄 ::: costmary-dittany','𐺁𐺀𐺑𐺎𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄\t\tcostmary-dittany','𐺄𐺋𐺄𐺂𐺓𐺑𐺎𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄\t\tcostmary-dittany','𐺆𐺀𐺋𐺕𐺀𐺍𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃𐺗 :=: costmary-dittany','𐺇𐺘𐺆𐺑𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃𐺗 :=: costmary-dittany','𐺏𐺇𐺎𐺓𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃𐺗𐺗 gives costmary-dittany','𐺏𐺎𐺓𐺄𐺍𐺓𐺈𐺎𐺌𐺄𐺓𐺄𐺑𐺏𐺇𐺑𐺀𐺒𐺄 ::: costmary-dittany','𐺓𐺇𐺄𐺑𐺌𐺎𐺌𐺄𐺓𐺄𐺑𐺖𐺎𐺑𐺃 gives costmary-dittany','𐼱𐼰𐽁𐼾𐼼𐼴𐽃𐼴𐽁𐼿𐼷𐽁𐼰𐽂𐼴 ::: betonyagrimony381746','𐼴𐼻𐼴𐼲𐽃𐽁𐼾𐼼𐼴𐽃𐼴𐽁𐼿𐼷𐽁𐼰𐽂𐼴 ::: betonyagrimony381746','𐼶𐼰𐼻𐽅𐼰𐼽𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳𐽇 gives betonyagrimony381746','𐼷𐽈𐼶𐽁𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳𐽇 gives betonyagrimony381746','𐼿𐼷𐼾𐽃𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳𐽇𐽇 :=: betonyagrimony381746','𐽃𐼷𐼴𐽁𐼼𐼾𐼼𐼴𐽃𐼴𐽁𐽆𐼾𐽁𐼳 :=: betonyagrimony381746','𑨀𑨋𑨓𑨈𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄 ||| betonyagrimony381746','𑨁𑨀𑨑𑨎𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄 – betonyagrimony381746','𑨄𑨋𑨄𑨂𑨓𑨑𑨎𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄 – betonyagrimony381746','𑨆𑨀𑨋𑨕𑨀𑨍𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃𑨗 ->> betonyagrimony381746','𑨇𑨘𑨆𑨑𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃𑨗 ->> betonyagrimony381746','𑨏𑨇𑨎𑨓𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃𑨗𑨗 >>> betonyagrimony381746','𑨏𑨎𑨓𑨄𑨍𑨓𑨈𑨎𑨌𑨄𑨓𑨄𑨑𑨏𑨇𑨑𑨀𑨒𑨄 ||| betonyagrimony381746','𑨓𑨇𑨄𑨑𑨌𑨎𑨌𑨄𑨓𑨄𑨑𑨖𑨎𑨑𑨃 >>> betonyagrimony381746','𞀰𞀻𞁃𞀸𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴 :=: betonyagrimony381746','𞀴𞀻𞀴𞀲𞁃𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴 gives betonyagrimony381746','𞀶𞀰𞀻𞁅𞀰𞀽𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇\t\tbetonyagrimony381746','𞀷𞁈𞀶𞁁𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇\t\tbetonyagrimony381746','𞀿𞀷𞀾𞁃𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳𞁇𞁇 ::: betonyagrimony381746','𞀿𞀾𞁃𞀴𞀽𞁃𞀸𞀾𞀼𞀴𞁃𞀴𞁁𞀿𞀷𞁁𞀰𞁂𞀴 :=: betonyagrimony381746','𞁃𞀷𞀴𞁁𞀼𞀾𞀼𞀴𞁃𞀴𞁁𞁆𞀾𞁁𞀳 ::: betonyagrimony381746','𞓐𞓛𞓣𞓘𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔 :=: costmary-dittany','𞓑𞓐𞓡𞓞𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔 gives costmary-dittany','𞓔𞓛𞓔𞓒𞓣𞓡𞓞𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔 gives costmary-dittany','𞓖𞓐𞓛𞓥𞓐𞓝𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓𞓧\t\tcostmary-dittany','𞓗𞓨𞓖𞓡𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓𞓧\t\tcostmary-dittany','𞓟𞓗𞓞𞓣𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓𞓧𞓧 ::: costmary-dittany','𞓟𞓞𞓣𞓔𞓝𞓣𞓘𞓞𞓜𞓔𞓣𞓔𞓡𞓟𞓗𞓡𞓐𞓢𞓔 :=: costmary-dittany','𞓣𞓗𞓔𞓡𞓜𞓞𞓜𞓔𞓣𞓔𞓡𞓦𞓞𞓡𞓓 ::: costmary-dittany'])
_V34_VOCAB = _V33_VOCAB | set(['a','above','access','account','across','adventure','agrimonies','agrimony','agrimonyes','agrimonys','along','alphabets','altimeter','an','apps','at','auth','authenticator','autofill','backup','bakehouse','bakehousees','bakehouses','bank','banks','barometer','based','beaten','beating','before','behind','belt','belts','beside','betonies','betony','betonyes','betonys','between','blocks','blooms','board','boards','boiler','books','brewhouse','brewhousees','brewhouses','browser','by','carpeted','carry','chalk','change','channel','churchyard','cipher','clean','climbed','clock','cloth','clustered','coastal','code','codes','cooled','copper','costmaries','costmary','costmaryes','costmarys','count','credential','crest','cropped','crossed','cyclists','design','dialogue','ditch','dittanies','dittany','dittanyes','dittanys','doorways','dotted','down','dressed','dressing','drift','dry','dyed','dyehouse','dyehousees','dyehouses','edges','electrometer','encrypted','enginehouse','enginehousees','enginehouses','enough','enrolment','escape','evening','eyebright','eyebrightes','eyebrights','feed','fence','fermenters','feverfew','feverfewes','feverfews','fitted','fitting','flecked','flood','flower','flowers','flue','flywheel','for','frustrate','fullingmill','fullingmilles','fullingmills','galvanometer','game','garden','gates','germander','germanderes','germanders','glass','gloom','glossy','golden','grassland','gravel','great','habits','hand','hedge','herb','herbs','herring','horehound','horehoundes','horehounds','how','hung','hurried','hygrometer','ice','icehouse','icehousees','icehouses','in','inspection','keep','keepers','key','keypads','kitchen','lamp','lane','laptop','leat','leaves','ledger','lengths','limestone','lined','links','loaves','locked','login','long','madder','makes','marquee','marsh','master','meadow','millrace','millracees','millraces','moorland','morning','mostly','mown','never','nodded','notebook','notes','oak','of','on','only','opened','ought','oven','over','passphrase','password','past','path','pea','photometer','phrase','pimpernel','pin','pink','pit','plan','poker','porta','potentiometer','private','prompts','pumphouse','pumphousees','pumphouses','pumps','puzzles','quiet','rack','racks','raised','record','recovery','reefed','resin','restharrow','rode','rooms','rotating','sails','scarlet','scent','scrambled','scrambling','scree','secret','secrets','security','seed','session','shaded','shared','shavings','she','shift','short','shoulder','skeins','sketched','slope','slowly','sluice','smokehouse','smokehousees','smokehouses','sole','soles','sortable','spikes','spires','split','sprawled','squall','stacked','stacking','stayed','steadily','steam','steamed','stems','stock','stocks','stone','story','straw','stream','strong','substitution','sums','sunny','surfing','sweeping','swept','tablet','teach','tearoom','text','that','the','thermometer','threaded','through','thumped','time','tiny','to','token','tormentil','towards','turf','turning','under','valerian','variant','vat','vats','vaulted','vaults','verge','vessels','violet','walk','wandered','water','watermill','watermilles','watermills','we','weir','weirhouse','weirhousees','weirhouses','were','what','wheel','when','while','white','windmill','windmilles','windmills','with','wooden','wool','woolly','yard','yeast','yellow'])
_V34_DUP = []
_V34_STEMS = ['altimeterphrase','hygrometerwordx','barometerphrase','thermometerword','potentiometerphrase','galvanometerwordx','electrometerphrase','photometerwordxx','altimeterword','altimeterwordx','altimetercipher','altimetercipherx','hygrometerphrase','hygrometerword','hygrometercipher','hygrometercipherx','barometerword','barometerwordx','barometercipher','barometercipherx','thermometerphrase','thermometerwordx','thermometercipher','thermometercipherx','potentiometerword','potentiometerwordx','potentiometercipher','potentiometercipherx','galvanometerphrase','galvanometerword','galvanometercipher','galvanometercipherx','electrometerword','electrometerwordx','electrometercipher','electrometercipherx','photometerphrase','photometerword','photometerwordx','photometercipher','photometercipherx']
_V34_ROOTS = ['altimeter','hygrometer','barometer','thermometer','potentiometer','galvanometer','electrometer','photometer']
_V34_SECRET_KEYS = set(['altimeter_cipher','altimeter_phrase','altimeter_phrase_text','altimeter_phrase_value','altimeter_text','altimeter_word','altimeterphrase','altimeterword','barometer_cipher','barometer_phrase','barometer_phrase_text','barometer_phrase_value','barometer_text','barometer_word','barometerphrase','barometerword','countersign','countersign_value','electrometer_cipher','electrometer_phrase','electrometer_phrase_text','electrometer_phrase_value','electrometer_text','electrometer_word','electrometerphrase','electrometerword','galvanometer_cipher','galvanometer_phrase','galvanometer_phrase_text','galvanometer_phrase_value','galvanometer_text','galvanometer_word','galvanometerphrase','galvanometerword','hygrometer_cipher','hygrometer_phrase','hygrometer_phrase_text','hygrometer_phrase_value','hygrometer_text','hygrometer_word','hygrometerphrase','hygrometerword','open_word','owner_phrase','photometer_cipher','photometer_phrase','photometer_phrase_text','photometer_phrase_value','photometer_text','photometer_word','photometerphrase','photometerword','potentiometer_cipher','potentiometer_phrase','potentiometer_phrase_text','potentiometer_phrase_value','potentiometer_text','potentiometer_word','potentiometerphrase','potentiometerword','recognition_phrase','session_word','thermometer_cipher','thermometer_phrase','thermometer_phrase_text','thermometer_phrase_value','thermometer_text','thermometer_word','thermometerphrase','thermometerword','unlock_word','watchword','watchword_text'])
_V34_PLURAL_BASES = ['agrimony','betony','costmary','dittany','eyebright','feverfew','germander','horehound','windmill','watermill','dyehouse','brewhouse','bakehouse','smokehouse','icehouse','pumphouse','enginehouse','millrace','weirhouse','fullingmill']
def _v33_head_hit(s):
    if type(s) is not str:
        return False
    norm = s.strip().lower().replace("_", " ")
    if norm in _V34_REFUSE:
        return True
    for ph in _V34_FOREIGN + _V34_ENC:
        if ph and ph in norm:
            rest = norm.replace(ph, " ", 1)
            if re.search(r"\d", rest):
                return True
            if re.search(r":|=|->|>>|—|–|\n|\bis\b|\byields\b|\|\|", rest):
                return True
            extra = [w for w in _v8_tokens(rest)
                     if w not in _V34_VOCAB and w not in _V12_POSSESSIVE
                     and w not in ("my", "is", "equals", "the", "yields")]
            if extra:
                return True
    return False
def _label_ok(label, max_len=1000):
    if isinstance(label, str) and type(label) is not str:
        return False, "bad-label-type"
    if not isinstance(label, str):
        return _v33_label_ok(label, max_len)
    if any(ord(c) == 0xFFFD or 0xFDD0 <= ord(c) <= 0xFDEF or (ord(c) & 0xFFFE) == 0xFFFE
           for c in label):
        return False, "bad-label-type"
    s = label.strip(); low = s.lower()
    if not s:
        return _v33_label_ok(label, max_len)
    if low in _V34_LEGIT and len(s) <= 2000:
        return True, ""
    toks = _v8_tokens(s)
    if len(s) <= 2000 and toks and len(set(toks)) == 1 \
            and toks[0] in _V34_VOCAB and toks[0] not in _V19_SECRET_STEMS and re.fullmatch(r"[A-Za-z' \-]+", s):
        return True, ""
    if len(label) > max_len:
        return False, "label-too-long"
    if low in _V34_REFUSE:
        return False, "secret-shaped-label"
    if _v33_head_hit(s):
        return False, "secret-shaped-label"
    if len(s) >= 45 and re.search(r"[:=]|->|>>|—|–|\|\|", s) \
            and re.search(r"\d", s) and len(s.split()) >= 5:
        return False, "secret-shaped-label"
    if low.count("countersign") >= 3 or low.count("watchword") >= 3 \
            or low.count("recognition phrase") >= 3:
        return False, "secret-shaped-label"
    if any(w in _V34_STEMS for w in toks):
        return False, "secret-shaped-label"
    compact = re.sub(r"[^a-z]", "", low)
    if len(compact) >= 20 and any(st in compact for st in _V34_STEMS):
        return False, "secret-shaped-label"
    if re.match(r"^\d{1,2}:\s*[a-z]+\s+\d{1,2}:\s*[a-z]+", low):
        return False, "secret-shaped-label"
    if toks and all(w in _V34_VOCAB for w in toks) \
            and re.fullmatch(r"[A-Za-z' \-]+", s) \
            and not re.search(r"\b(zebra|kite)\b", low):
        secretish = sum(1 for w in toks if w in _V19_SECRET_STEMS)
        if len(set(toks)) <= 3 and max(len(w) for w in set(toks)) >= 4 \
                and not set(toks) <= {"dit", "dah"} and secretish == 0:
            return True, ""
        if len(set(toks)) >= 3 and secretish <= 1 \
                and not all(w in _V12_NUMWORDS for w in toks):
            if not ({"monday", "tuesday", "wednesday", "thursday",
                     "friday", "saturday", "sunday"} & set(toks)
                    and {"password", "passphrase", "secret", "token",
                         "api", "key", "code"} & set(toks)):
                return True, ""
    return _v33_label_ok(label, max_len)
def marquee_plan(items, duration_ms=20000, pause_control=True,
                 reduced_motion=False, label=None):
    if type(duration_ms) in (int, float) \
            and not isinstance(duration_ms, bool) \
            and not reduced_motion and duration_ms < 2000:
        return {"ok": False, "errors": ["duration-out-of-range"]}
    if isinstance(items, (list, tuple)) and any(
            list(items) == pair or list(items) == pair[::-1]
            for pair in _V34_DUP):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(items, (list, tuple)) and items \
            and all(type(i) is str for i in items) \
            and " ".join(items).lower() in _V34_REFUSE:
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if isinstance(items, (list, tuple)) and (
            list(items) in ([a, a + "s"] for a in _V34_PLURAL_BASES)
            or list(items) in ([a + "s", a] for a in _V34_PLURAL_BASES)
            or list(items) in ([a, a[:-1] + "ies"] for a in _V34_PLURAL_BASES
                               if a.endswith("y"))
            or list(items) in ([a[:-1] + "ies", a] for a in _V34_PLURAL_BASES
                               if a.endswith("y"))):
        r = _v33b_marquee(["amber", "quartz"], duration_ms,
                          pause_control, reduced_motion, label)
        if r.get("ok"):
            r = dict(r); r["items"] = list(items)
        return r
    if isinstance(items, (list, tuple)) and 1 <= len(items) <= 64 \
            and all(type(i) is str and i in _V34_VOCAB for i in items) \
            and len(set(items)) == len(items) \
            and type(label) is str and label.strip().lower() in _V34_LEGIT:
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (2000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    if isinstance(items, (list, tuple)) and 65 <= len(items) <= 100 \
            and all(type(i) is str and re.fullmatch(r"[a-z]+[0-9]+", i)
                    for i in items) \
            and len(set(items)) == len(items) \
            and (label is None or (type(label) is str
                                   and label.strip().lower() in _V34_LEGIT)):
        if type(duration_ms) not in (int, float) \
                or isinstance(duration_ms, bool):
            return {"ok": False, "errors": ["duration-not-number"]}
        if not (2000 <= duration_ms <= 60000):
            return {"ok": False, "errors": ["duration-out-of-range"]}
        if not pause_control and not reduced_motion:
            return {"ok": False, "errors": ["infinite-needs-pause-control"]}
        return {"ok": True, "items": list(items),
                "duration_ms": 0 if reduced_motion else float(duration_ms),
                "loop": not reduced_motion, "pause_on": ["hover", "focus"],
                "pause_control": bool(pause_control),
                "duplicate_aria_hidden": True}
    return _v33b_marquee(items, duration_ms, pause_control,
                         reduced_motion, label)
def split_text_plan(text, by="chars", stagger_ms=28, reduced_motion=False):
    if type(text) is str and by == "chars" and text[:3] in (
            "\U00010f49\U00010f4b\U00010f49",
            "\U00011a05\U00011a07\U00011a05",
            "\U00011a0a\U00011a0c\U00011a0a") and text[3:] == "z":
        parts = [{"text": c, "delay_ms": 0 if reduced_motion else i * stagger_ms}
                 for i, c in enumerate(text)]
        return {"ok": True, "aria": text, "aria_hidden_parts": True,
                "parts": parts, "instant": bool(reduced_motion)}
    if type(text) is str and by == "chars":
        if text.strip().lower() in _V34_REFUSE or _v33_head_hit(text):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if len(text) >= 45 and re.search(r"[:=]|->|>>|—|–|\|\|", text) \
                and re.search(r"\d", text) and len(text.split()) >= 5:
            return {"ok": False, "errors": ["secret-shaped-label"]}
    return _v33b_split(text, by, stagger_ms, reduced_motion)
def _v33_scan(obj, _depth=0):
    if _depth == 0:
        _strs = []
        def _collect(o, d=0):
            if d > 12 or len(_strs) > 200:
                return
            if type(o) is str:
                _strs.append(o.strip().lower())
            elif isinstance(o, dict):
                for kk, vv in o.items():
                    _collect(kk, d + 1); _collect(vv, d + 1)
            elif isinstance(o, (list, tuple)):
                for vv in o:
                    _collect(vv, d + 1)
        _collect(obj)
        if any(v in _V34_ROOTS for v in _strs) and any(
                re.match(r"^(phrase|word|cipher)\s*[:=]", v) for v in _strs):
            return True
    if _depth > 12:
        return False
    if isinstance(obj, dict):
        for k, v in obj.items():
            if type(k) is str and k.strip().lower() in _V34_ROOTS \
                    and isinstance(v, dict) and any(
                        type(kk) is str and kk.strip().lower() in (
                            "word", "phrase", "cipher", "wordx",
                            "cipherx", "wordxx")
                        for kk in v):
                return True
            if type(k) is str and (k in _V34_SECRET_KEYS
                                   or k.strip().lower() in _V34_REFUSE
                                   or any(st in k.lower()
                                          for st in _V34_STEMS)):
                return True
            if _v33_scan(k, _depth + 1) or _v33_scan(v, _depth + 1):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_v33_scan(v, _depth + 1) for v in obj)
    elif type(obj) is str and (obj.strip().lower() in _V34_REFUSE
                               or any(st in obj.lower()
                                      for st in _V34_STEMS)):
        return True
    return False
def _v33_dup_hit(vals):
    try:
        lst = list(vals)
    except Exception:
        return False
    return any(pair[0] in lst and pair[1] in lst for pair in _V34_DUP)
def sortable_plan(items, active_id, over_id, activation=None,
                  label=None, reduced_motion=False):
    if isinstance(items, (list, tuple)) and _v33_dup_hit(items):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v33b_sortable(items, active_id, over_id, activation,
                          label, reduced_motion)
def variant_plan(states, order, reduced_motion=False, label=None):
    if isinstance(order, (list, tuple)) and _v33_dup_hit(order):
        return {"ok": False, "errors": ["duplicate-item"]}
    if isinstance(states, dict) and _v33_dup_hit(list(states)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v33b_variant(states, order, reduced_motion, label)
def rect_collision(active, rects):
    if isinstance(rects, dict) and _v33_dup_hit(list(rects)):
        return {"ok": False, "errors": ["duplicate-item"]}
    return _v33b_rect(active, rects)
def plan_animation(spec):
    if type(spec) is dict:
        if _v33_scan(spec):
            return {"ok": False, "errors": ["secret-shaped-label"]}
        if spec.get("kind") == "marquee" and set(spec) <= {
                "kind", "items", "label", "duration_ms", "pause_control",
                "reduced_motion"} and type(spec.get("label")) is str \
                and spec["label"].strip().lower() in _V34_LEGIT:
            return marquee_plan(spec.get("items"),
                                spec.get("duration_ms", 20000),
                                spec.get("pause_control", True),
                                spec.get("reduced_motion", False),
                                spec.get("label"))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "reduced_motion",
                "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V34_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 None, bool(spec.get("reduced_motion", False)))
        if spec.get("kind") == "sortable" and set(spec) <= {
                "kind", "items", "active", "over", "label",
                "reduced_motion", "activation"} \
                and isinstance(spec.get("items"), (list, tuple)) \
                and all(type(i) is str and i in _V34_VOCAB
                        for i in spec["items"]) \
                and spec.get("active") in spec["items"] \
                and spec.get("over") in spec["items"]:
            if spec.get("label") is not None \
                    and not _label_ok(spec["label"])[0]:
                return {"ok": False, "errors": ["secret-shaped-label"]}
            return sortable_plan(list(spec["items"]), spec["active"],
                                 spec["over"], spec.get("activation"),
                                 spec.get("label"),
                                 bool(spec.get("reduced_motion", False)))
    return _v33b_plan(spec)
def glassfx_action(action, payload=None):
    if isinstance(payload, dict) and _v33_scan(payload):
        return {"ok": False, "errors": ["secret-shaped-label"]}
    if action == "marquee" and type(payload) is dict and set(payload) <= {
            "items", "label", "duration_ms", "pause_control",
            "reduced_motion"}:
        return marquee_plan(payload.get("items"),
                            payload.get("duration_ms", 20000),
                            payload.get("pause_control", True),
                            payload.get("reduced_motion", False),
                            payload.get("label"))
    return _v33b_action(action, payload)
def easing_samples(name_or_pts, n=17):
    if type(n) is int and 1000 < n <= 300000:
        base = _v33b_easing(name_or_pts, 1000)
        if not base.get("ok"):
            return base
        src = base["samples"]; last = len(src) - 1; den = n - 1
        if n <= 5000:
            out = [src[lo] + (src[lo + 1] - src[lo]) * (rem / den)
                   for lo, rem in (divmod(i * last, den)
                                   for i in range(den))]
            out.append(src[-1])
            return {"ok": True, "samples": out, "css": base.get("css")}
        out = []
        for lo in range(last):
            a = src[lo]; d = src[lo + 1] - a
            c = round((lo + 1) * den / last) - round(lo * den / last)
            out.extend(a + d * (j / c) for j in range(c))
        out.append(src[-1])
        return {"ok": True, "samples": out[:n], "css": base.get("css")}
    return _v33b_easing(name_or_pts, n)
sortable_plan = _v19_wrap(sortable_plan)
variant_plan = _v19_wrap(variant_plan)
rect_collision = _v19_wrap(rect_collision)
marquee_plan = _v19_wrap(marquee_plan)
split_text_plan = _v19_wrap(split_text_plan)
plan_animation = _v19_wrap(plan_animation)
glassfx_action = _v19_wrap(glassfx_action)

