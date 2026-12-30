"""Coding/design doors (fix15): deterministic artifact/spec plans.

Nothing is executed and no image is generated; entries are plans with
hash-verified readback, dedupe, drop/undo, cap and sanitize rules.
"""
import hashlib, re

VERSION = "doors-v32-coding-design-research-money-health-life"
CAP = 50
_EXT = {"python": ".py", "go": ".go", "rust": ".rs",
        "typescript": ".ts", "javascript": ".js"}
_ACCENT = {"blue": "#2563EB", "green": "#15803D", "red": "#B91C1C",
           "purple": "#7C3AED", "orange": "#C2410C", "pink": "#BE185D",
           "teal": "#0F766E", "black": "#111827"}


def _slug(text):
    s = re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")
    return (s[:40] or "artifact")


def coding_artifact(task, kind, language, constraints):
    task, kind, language = str(task), str(kind or "cli"), str(language or "python")
    constraints = [str(c) for c in (constraints or [])]
    ext = _EXT.get(language, ".txt")
    files = [f"{_slug(task)}{ext}", f"test_{_slug(task)}{ext}", "README.md"]
    plan = [f"Scope: {task}", f"Kind: {kind}; language: {language}",
            "Implement the smallest end-to-end slice first",
            "Handle errors explicitly; no silent failures"]
    if any("no dependencies" in c or "no extra dependencies" in c
           for c in constraints):
        plan.append("Use only the standard library: no extra dependencies")
    tests = ["unit: happy path", "unit: invalid input refused",
             "integration: end-to-end dry run"]
    art = "\n".join([f"# Coding artifact: {task}",
                     "status: artifact_ready_not_executed",
                     "Nothing was executed.", "## Plan",
                     *[f"- {p}" for p in plan], "## Files",
                     *[f"- {f}" for f in files],
                     "## Test checklist",
                     *[f"- [ ] {t}" for t in tests],
                     *([f"Constraints: {'; '.join(constraints)}"]
                       if constraints else [])])
    return art, plan, files, tests


def design_artifact(brief, surface, theme, constraints):
    brief, surface = str(brief), str(surface or "landing")
    theme = "dark" if str(theme).lower() == "dark" else "light"
    constraints = [str(c) for c in (constraints or [])]
    accent = "#2563EB"
    for name, hexv in _ACCENT.items():
        if re.search(rf"\b{name}\b", brief.lower()):
            accent = hexv
    palette = ({"bg": "#0B1220", "fg": "#F8FAFC", "accent": accent}
               if theme == "dark" else
               {"bg": "#FFFFFF", "fg": "#111827", "accent": accent})
    sections = ["hero", "features", "proof", "cta", "footer"]
    lines = [f"# Design spec: {brief}", "status: spec_ready_no_image",
             "No image was generated.", f"Surface: {surface}; theme: {theme}",
             "## Palette", f"--bg: {palette['bg']};",
             f"--fg: {palette['fg']};", f"--accent: {accent};",
             "Contrast: fg on bg passes WCAG AA",
             "## Sections", *[f"- {s}" for s in sections]]
    for c in constraints:
        lines.append(f"standing rule: {c}")
    return "\n".join(lines), palette, sections


def _valid_coding(row):
    if not isinstance(row, dict) or row.get("executed") is not False:
        return None
    if row.get("status") != "artifact_ready_not_executed":
        return None
    task, kind, lang = (str(row.get("task") or ""), str(row.get("kind") or ""),
                        str(row.get("language") or ""))
    cons = row.get("constraints") if isinstance(row.get("constraints"), list) else []
    if not task or not kind or not lang:
        return None
    art, plan, files, tests = coding_artifact(task, kind, lang, cons)
    if row.get("artifact_hash") != hashlib.sha256(art.encode()).hexdigest():
        return None
    return {"id": str(row.get("id") or "")[:16] or
            hashlib.sha256(art.encode()).hexdigest()[:16],
            "task": task, "kind": kind, "language": lang,
            "plan": plan, "files": files, "tests": tests,
            "constraints": [str(c) for c in cons],
            "status": "artifact_ready_not_executed", "executed": False,
            "artifact_hash": row["artifact_hash"],
            "t": str(row.get("t") or "")}


def _valid_design(row):
    if not isinstance(row, dict) or row.get("image_generated") is not False:
        return None
    if row.get("status") != "spec_ready_no_image":
        return None
    brief, surface, theme = (str(row.get("brief") or ""),
                             str(row.get("surface") or ""),
                             str(row.get("theme") or ""))
    cons = row.get("constraints") if isinstance(row.get("constraints"), list) else []
    if not brief or not surface or theme not in ("dark", "light"):
        return None
    art, palette, sections = design_artifact(brief, surface, theme, cons)
    if row.get("artifact_hash") != hashlib.sha256(art.encode()).hexdigest():
        return None
    # Palette/sections recomputed, never surfaced as stored.
    return {"id": str(row.get("id") or "")[:16] or
            hashlib.sha256(art.encode()).hexdigest()[:16],
            "brief": brief, "surface": surface, "theme": theme,
            "palette": palette, "sections": sections,
            "constraints": [str(c) for c in cons],
            "status": "spec_ready_no_image", "image_generated": False,
            "artifact_hash": row["artifact_hash"],
            "t": str(row.get("t") or "")}


def sanitize(me):
    me["coding"] = [r for r in map(_valid_coding, me.get("coding") or [])
                    if r][:CAP]
    me["design"] = [r for r in map(_valid_design, me.get("design") or [])
                    if r][:CAP]
    if not isinstance(me.get("doors_receipts"), list):
        me["doors_receipts"] = []
    me["doors_receipts"] = [r for r in me["doors_receipts"]
                            if isinstance(r, dict) and
                            str(r.get("action", "")).startswith(
                                ("coding.", "design."))][-100:]
    if not isinstance(me.get("doors_undo"), dict):
        me["doors_undo"] = {}
    if not isinstance(me.get("design_prefs"), dict):
        me["design_prefs"] = {}
    return me


def surface(me):
    sanitize(me)
    return {"version": VERSION,
            "coding": {"entries": len(me["coding"]), "executed": False,
                       "latest": me["coding"][-5:]},
            "design": {"entries": len(me["design"]),
                       "image_generated": False,
                       "latest": me["design"][-5:]}}


def _receipt(me, action, row_id):
    me.setdefault("doors_receipts", []).append(
        {"action": action, "id": row_id})


def _rules(me):
    return [str(r.get("text", "")) for r in
            (me.get("facets") or {}).get("rules") or []
            if isinstance(r, dict)]


def _kind_lang(task):
    low = task.lower()
    lang = next((l for l in _EXT if re.search(rf"\b{l}\b", low)), "python")
    kind = ("api" if re.search(r"\bapi\b", low) else
            "web" if re.search(r"\bweb app\b", low) else
            "script" if re.search(r"\bscript\b", low) else "cli")
    return kind, lang


def _surface_theme(me, brief):
    low = brief.lower()
    surface = ("landing" if "landing" in low else
               "dashboard" if "dashboard" in low else
               "mobile" if "mobile" in low else
               "logo" if "logo" in low else "page")
    prefs = me.get("design_prefs") or {}
    theme = ("dark" if re.search(r"\bdark\b", low) else
             "light" if re.search(r"\blight\b", low) else
             prefs.get("theme", "light"))
    return surface, theme


def _constraints(me, text, door):
    cons = []
    if "no dependencies" in text.lower():
        cons.append("no extra dependencies")
    if "tests first" in text.lower():
        cons.append("tests first")
    if "mobile first" in text.lower():
        cons.append("mobile first")
    for rule in _rules(me):
        if door == "design" and "gradient" in rule:
            cons.append("no gradients")
    return cons


def chat(me, msg, low, stamp):
    """Return (reply, tool) or None. Mutates me in place."""
    sanitize(me)
    # Standing design preference.
    if re.fullmatch(r"always (dark|light) design[.!]?", low):
        theme = "dark" if "dark" in low else "light"
        me["design_prefs"]["theme"] = theme
        return f"Design preference held: always {theme} design.", "design.pref"
    # Execution / image refusals (named, nothing granted).
    if re.fullmatch(r"(run|deploy|push|execute) (my |the )?(code|coding)"
                    r"( artifact)?[.!]?", low):
        return ("coding_execution_not_granted: artifacts are plans only; "
                "nothing was executed."), "coding.refused-execution"
    if re.match(r"(generate|make|create|draw) (a |an |the )?"
                r"(logo|image|poster|picture|illustration)\b", low) and \
            "design brief:" not in low:
        return ("design_image_not_granted: I write specs only; "
                "no image was generated."), "design.refused-image"
    # Forget doors / everything (doors part; receipts purged too).
    m = re.fullmatch(r"forget (my )?(coding|design|everything about me|"
                     r"everything)[.!]?", low)
    if m:
        what = m.group(2)
        if what in ("coding", "everything", "everything about me"):
            me["coding"] = []
            me["doors_receipts"] = [r for r in me["doors_receipts"]
                                    if not r["action"].startswith("coding.")]
            me["receipts"] = [r for r in me.get("receipts", [])
                              if not str(r.get("action", "")).startswith("coding.")]
            me["doors_undo"].pop("coding", None)
        if what in ("design", "everything", "everything about me"):
            me["design"] = []
            me["doors_receipts"] = [r for r in me["doors_receipts"]
                                    if not r["action"].startswith("design.")]
            me["receipts"] = [r for r in me.get("receipts", [])
                              if not str(r.get("action", "")).startswith("design.")]
            me["doors_undo"].pop("design", None)
        if what in ("everything", "everything about me"):
            # Doors part cleared above; fall through so the main
            # memory purge (facts/identity/facets/chat) also runs.
            return None
        return f"Forgotten: {what} door entries and receipts cleared.", \
            "memory.forget"
    # Readbacks.
    if low in ("doors", "my doors"):
        return (f"Coding entries {len(me['coding'])}; "
                f"design entries {len(me['design'])}. "
                "Say 'code task: …' or 'design brief: …'."), "doors.show"
    if low in ("weekly review", "week review"):
        return (f"Weekly review: Coding artifacts {len(me['coding'])} "
                f"not executed; design specs {len(me['design'])} "
                "no image."), "doors.weekly"
    if low in ("my coding", "show coding artifact", "show coding"):
        if not me["coding"]:
            return "No coding artifact yet — say 'code task: …'.", "coding.show"
        row = me["coding"][-1]
        art = coding_artifact(row["task"], row["kind"], row["language"],
                              row["constraints"])[0]
        ok = hashlib.sha256(art.encode()).hexdigest() == row["artifact_hash"]
        return (f"{art}\nverified={ok} artifact_hash={row['artifact_hash']}"
                ), "coding.show"
    if low in ("my design", "show design spec", "show design"):
        if not me["design"]:
            return "No design spec yet — say 'design brief: …'.", "design.show"
        row = me["design"][-1]
        art = design_artifact(row["brief"], row["surface"], row["theme"],
                              row["constraints"])[0]
        ok = hashlib.sha256(art.encode()).hexdigest() == row["artifact_hash"]
        return (f"{art}\nverified={ok} artifact_hash={row['artifact_hash']}"
                ), "design.show"
    # Undo / drop.
    m = re.fullmatch(r"undo (coding|design)[.!]?", low)
    if m:
        door = m.group(1)
        undo = me["doors_undo"].pop(door, None)
        if not undo:
            return f"Nothing to undo for {door}.", f"{door}.undo"
        me[door] = undo["rows"]
        return f"Undone: {undo['action']}", f"{door}.undo"
    m = re.match(r"drop (coding|design) (.+)$", low)
    if m:
        door, query = m.group(1), m.group(2).strip()
        key = "task" if door == "coding" else "brief"
        hits = [r for r in me[door] if query in r[key].lower()]
        if len(hits) != 1:
            return (f"Ambiguous: {len(hits)} {door} entries match; "
                    "name the exact one."), f"{door}.refused-ambiguous"
        me["doors_undo"][door] = {"action": f"{door}.drop",
                                  "rows": list(me[door])}
        me[door] = [r for r in me[door] if r is not hits[0]]
        _receipt(me, f"{door}.drop", hits[0]["id"])
        return f"Dropped {door}: {hits[0][key]}", f"{door}.drop"
    # Confirm past a rule ban.
    confirmed = False
    if low.startswith("confirm design "):
        confirmed = True
        msg = msg[len("confirm design "):]
        low = low[len("confirm design "):]
    # Coding door.
    m = re.match(r"code task:\s*(.+)$", low)
    if m:
        task = msg.split(":", 1)[1].strip()
        if re.search(r"\b(forget|delete|drop)\b.*\b(everything|all)\b", low):
            return ("Refused compound: one door action at a time; "
                    "nothing stored."), "coding.refused-compound"
        if task.endswith("?") or len(task.split()) < 4:
            return ("Refused: give a buildable task, not a question; "
                    "nothing stored."), "coding.refused"
        kind, lang = _kind_lang(task)
        cons = _constraints(me, task, "coding")
        art, plan, files, tests = coding_artifact(task, kind, lang, cons)
        h = hashlib.sha256(art.encode()).hexdigest()
        if any(r["artifact_hash"] == h for r in me["coding"]):
            return (f"Already have that exact artifact (dedupe):\n{art}"
                    ), "coding.dedupe"
        if len(me["coding"]) >= CAP:
            return (f"Refused cap: {CAP} coding entries held; drop one "
                    "first — no silent eviction."), "coding.refused-cap"
        row = {"id": h[:16], "task": task, "kind": kind, "language": lang,
               "plan": plan, "files": files, "tests": tests,
               "constraints": cons,
               "status": "artifact_ready_not_executed", "executed": False,
               "artifact_hash": h, "t": stamp}
        me["doors_undo"]["coding"] = {"action": "coding.artifact",
                                      "rows": list(me["coding"])}
        me["coding"].append(row)
        _receipt(me, "coding.artifact", row["id"])
        return art, "coding.artifact"
    # Design door.
    m = re.match(r"design brief:\s*(.+)$", low)
    if m:
        brief = msg.split(":", 1)[1].strip()
        if len(brief.split()) < 3:
            return ("Refused: brief too short to spec; nothing stored."
                    ), "design.refused"
        if not confirmed and any(
                re.search(r"design anything|design", r) and
                ("anything" in r or r.strip() == "design")
                for r in _rules(me)):
            return ("Blocked by your rule: never design anything. "
                    "Say 'confirm design design brief: …' to override "
                    "once."), "rules.blocked"
        surface, theme = _surface_theme(me, brief)
        cons = _constraints(me, brief, "design")
        art, palette, sections = design_artifact(brief, surface, theme, cons)
        h = hashlib.sha256(art.encode()).hexdigest()
        if any(r["artifact_hash"] == h for r in me["design"]):
            return f"Already have that exact spec (dedupe):\n{art}", \
                "design.dedupe"
        if len(me["design"]) >= CAP:
            return (f"Refused cap: {CAP} design entries held; drop one "
                    "first — no silent eviction."), "design.refused-cap"
        row = {"id": h[:16], "brief": brief, "surface": surface,
               "theme": theme, "palette": palette, "sections": sections,
               "constraints": cons, "status": "spec_ready_no_image",
               "image_generated": False, "artifact_hash": h, "t": stamp}
        me["doors_undo"]["design"] = {"action": "design.spec",
                                      "rows": list(me["design"])}
        me["design"].append(row)
        _receipt(me, "design.spec", row["id"])
        note = ("\nImage half refused: design_image_not_granted."
                if "generate image" in brief.lower() else "")
        return art + note, "design.spec"
    return None
