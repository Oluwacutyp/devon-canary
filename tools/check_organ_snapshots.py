#!/usr/bin/env python3
"""Guard app.py organ status snapshots against silent drift (fix49).

Health/status serves literal snapshots so a poll never forces lazy
organ loads, but organ version bumps kept landing without refreshing
the literals (avatar/glassfx/jianghu/motion all drifted again after
fix40). This parses organ sources textually (no organ import: last
VERSION assignment wins, last <name>_status definition wins) and
compares against the app.py literals.

  python3 tools/check_organ_snapshots.py --check   # exit 1 on drift
  python3 tools/check_organ_snapshots.py --fix     # refresh literals

No network, no deploy. Mirrors tools/build_pages_mirror.py --check.
"""
import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
STRING_ORGANS = ["callauth", "glassfx", "jianghu", "motion", "gamefx"]


def _read(root, name):
    return (root / name).read_text(encoding="utf-8")


def organ_version(src):
    """Last top-level VERSION assignment wins (organs reassign per slice)."""
    found = re.findall(r'^VERSION\s*=\s*"([^"]+)"', src, re.M)
    return found[-1] if found else None


def organ_status_string(src, name):
    """Evaluate the last <name>_status() return if it is a plain string
    concatenation (optionally VERSION + ...). None if not that shape."""
    defs = [m.start() for m in re.finditer(rf"^def {name}_status\(\):", src, re.M)]
    if not defs:
        return None
    body = src[defs[-1]:defs[-1] + 4000]
    m = re.search(r"return\s+(.+?)(?:\n\s*\n|\n\S|\Z)", body, re.S)
    if not m:
        return None
    expr = m.group(1).strip()
    version = organ_version(src)
    try:
        node = ast.parse(expr, mode="eval").body
    except SyntaxError:
        return None

    def evaluate(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name) and node.id == "VERSION":
            return version
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = evaluate(node.left), evaluate(node.right)
            if left is not None and right is not None:
                return left + right
        return None

    return evaluate(node)


def app_snapshots(src):
    """Literal-eval the three snapshot assignments in app.py."""
    out = {}
    for name in ("_AVATAR_STATUS_SNAPSHOT", "_FYP_STATUS_SNAPSHOT",
                 "_ORGAN_STATUS_SNAPSHOTS"):
        m = re.search(rf"^{name} = (\{{.*?\}})\n(?=\S|_)", src, re.M | re.S)
        if not m:
            # single-line dict (organ snapshots) has no trailing indent
            m = re.search(rf"^{name} = (\{{.*\}})$", src, re.M)
        if not m:
            raise SystemExit(f"{name} not found in app.py")
        out[name] = ast.literal_eval(m.group(1))
    return out


def drift(root=ROOT):
    """Return list of human-readable drift lines; empty means truthful."""
    app_src = _read(root, "app.py")
    snaps = app_snapshots(app_src)
    problems = []

    avatar_v = organ_version(_read(root, "avatar.py"))
    if snaps["_AVATAR_STATUS_SNAPSHOT"].get("version") != avatar_v:
        problems.append(
            f"avatar snapshot {snaps['_AVATAR_STATUS_SNAPSHOT'].get('version')}"
            f" != avatar.VERSION {avatar_v}")

    fyp_v = organ_version(_read(root, "fyp.py"))
    if snaps["_FYP_STATUS_SNAPSHOT"].get("version") != fyp_v:
        problems.append(
            f"fyp snapshot {snaps['_FYP_STATUS_SNAPSHOT'].get('version')}"
            f" != fyp.VERSION {fyp_v}")

    organ_snaps = snaps["_ORGAN_STATUS_SNAPSHOTS"]
    for name in STRING_ORGANS:
        real = organ_status_string(_read(root, f"{name}.py"), name)
        if real is None:
            problems.append(f"{name}: status string not parseable")
        elif organ_snaps.get(name) != real:
            problems.append(
                f"{name} snapshot {str(organ_snaps.get(name))[:40]}..."
                f" != {name}_status() {real[:40]}...")

    silent_src = _read(root, "silenttech.py")
    snap = organ_snaps.get("silenttech") or {}
    if snap.get("version") != organ_version(silent_src):
        problems.append(
            f"silenttech snapshot {snap.get('version')}"
            f" != silenttech.VERSION {organ_version(silent_src)}")
    m = re.search(r"^_ACTIONS = (\([^)]*\))", silent_src, re.M | re.S)
    if m and snap.get("actions") != list(ast.literal_eval(m.group(1))):
        problems.append("silenttech snapshot actions != _ACTIONS")
    m = re.search(r"^_PILLS = \{(.*?)^\}", silent_src, re.M | re.S)
    if m:
        pills = sorted(re.findall(r'^\s*"([^"]+)":', m.group(1), re.M))
        if snap.get("pills") != pills:
            problems.append("silenttech snapshot pills != sorted(_PILLS)")
    return problems


def fix(root=ROOT):
    """Refresh version literals inside the snapshot assignments only."""
    path = root / "app.py"
    src = path.read_text(encoding="utf-8")
    versions = {name: organ_version(_read(root, f"{name}.py"))
                for name in ("avatar", "fyp", "callauth", "silenttech",
                             "glassfx", "jianghu")}
    motion_status = organ_status_string(_read(root, "motion.py"), "motion")
    if motion_status:
        versions["motion"] = motion_status.split(":")[0]

    def refresh(block, name):
        version = versions.get(name)
        if not version:
            return block
        return re.sub(rf"{name}-v\d+", version, block, count=1)

    # avatar + fyp dict blocks
    for assign, name in (("_AVATAR_STATUS_SNAPSHOT", "avatar"),
                         ("_FYP_STATUS_SNAPSHOT", "fyp")):
        m = re.search(rf"^{assign} = \{{.*?\n\}}", src, re.M | re.S)
        if m:
            src = src[:m.start()] + refresh(m.group(0), name) + src[m.end():]
    # organ snapshots single line: refresh each organ's first version token
    m = re.search(r"^_ORGAN_STATUS_SNAPSHOTS = \{.*\}$", src, re.M)
    if m:
        line = m.group(0)
        for name in ("callauth", "silenttech", "glassfx", "jianghu",
                     "motion"):
            line = refresh(line, name)
        src = src[:m.start()] + line + src[m.end():]
    path.write_text(src, encoding="utf-8")


if __name__ == "__main__":
    if "--fix" in sys.argv:
        fix()
        print("refreshed organ snapshot literals")
    problems = drift()
    for problem in problems:
        print("drift:", problem)
    print("stale" if problems else "fresh")
    raise SystemExit(1 if problems else 0)
