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

VERSION = "glassfx-v3"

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
