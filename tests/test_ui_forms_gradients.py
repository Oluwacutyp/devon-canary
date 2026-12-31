"""Owner screenshot (Developer, mobile): API-key input collapsed to a tiny
'k', scope select truncated to 'rea', Create key narrow/wrapped with glow
hiding text; Webhooks same; stats huge and sparse.

Root cause: the chat composer's grid (.bar = 40px icon columns + q/send
areas, grid-proportions-v1) was reused by every other form bar (judge
sabotage, browser URL, support, developer keys/webhooks), so their first
field landed in a 40px column. Fix: .bar is composer-only; every other
form uses .formbar (labelled fields that wrap full-width on phones),
tap targets >=44px everywhere, compact stats, richer aurora gradients
with readable contrast and no washed glow."""
import pathlib, re

SRC = (pathlib.Path(__file__).resolve().parent.parent / "app.py").read_text()

# real22: negative pins must check served shell/SW, not raw app.py
# (real13 factoring can hide a forbidden string from raw source).
try:
 import ast as _ast22,re as _re22
 _t22=_ast22.parse(SRC);_k22=[n for n in _t22.body if (isinstance(n,_ast22.FunctionDef) and n.name=='_cap13e') or (isinstance(n,_ast22.Assign) and isinstance(n.targets[0],_ast22.Name) and (n.targets[0].id in ('SW_JS','_HTML_SHELL','_CAP16','_CAP17','_N','_F','_T') or _re22.match(r'_CAP13_\d+$',n.targets[0].id)))]
 _ns22={};exec(compile(_ast22.Module(body=_k22,type_ignores=[]),'app','exec'),_ns22);SERVED=_ns22.get('_HTML_SHELL','')+'\n'+_ns22.get('SW_JS','')
except Exception:
 SERVED=SRC


def block():
    # real23: check served shell, not raw app.py — real13 factoring
    # splits .setgrid/.devgrid rules across _CAP13 constants in raw
    # source, so raw pins false-failed though served CSS is intact.
    i = SERVED.index("forms-gradients-v1")
    return SERVED[i:SERVED.index("</style>", i)]


def test_composer_bar_is_composer_only_forms_use_formbar():
    # exactly one .bar left in markup/JS: the chat composer
    assert SRC.count('class="bar"') == 1
    assert 'id="q"' in SRC.split('class="bar"')[1][:200]
    # judge, browser, support, dev keys, dev webhooks all on .formbar
    assert SRC.count('class="formbar"') >= 5
    for fid in ("jcontent", "jmode", "browser-url", "browser-go",
                "support-cat", "support-title", "devkeyname", "devkeyscope",
                "devkeymake", "devhookurl", "devhookevent", "devhookmake"):
        assert f'id="{fid}"' in SRC, fid


def test_formbar_fields_wrap_readable_never_collapsed():
    b = block()
    assert ".formbar{display:flex;flex-wrap:wrap" in b
    # labelled field grows, basis wide enough that a phone wraps it
    # full-width instead of crushing it into an icon column
    assert ".formbar .field{flex:2 1 190px" in b
    assert ".formbar .field.narrow{flex:1 1 150px" in b
    assert ".formbar>button{flex:1 1 150px" in b
    assert "white-space:nowrap" in b  # Create key never wraps mid-label
    # visible labels, not placeholder-only
    for label in ("Key name", "Scope", "Webhook URL", "Event",
                  "URL for Devon to open", "Artifact content",
                  "Sabotage mode", "Category", "Title"):
        assert label in SRC, label
    assert SRC.count('class="field') >= 9


def test_controls_min_width_zero_and_tap_targets_44():
    b = block()
    assert "input,select,textarea,button{min-width:0;max-width:100%}" in b
    assert "input,select,textarea{min-height:48px" in b
    for sel in (".mini", ".smallbtn", ".chip", ".betchip", ".presetbtn",
                ".iconbtn", ".speakbtn", ".arc button", "details.think summary",
                ".chatfoot .mini", ".msgactions .mini", "label.mini"):
        m = re.search(re.escape(sel) + r"\{[^}]*min-height:44px", b)
        assert m, sel
    assert ".vbtn{width:44px;height:44px;min-width:44px;min-height:44px}" in b
    assert "#send{min-height:44px" in b
    assert ".navbtn{min-height:44px" in b
    # checkbox tap area 44 with a 24px visual box
    assert "input[type=checkbox]{appearance:none" in b
    assert "width:44px;height:44px" in b


def test_rowbtns_and_setgrid_never_crush_fields():
    b = block()
    assert ".rowbtns>input{flex:1 1 170px;min-width:0}" in b
    assert ".rowbtns>input[type=file]{flex:1 1 210px" in b
    assert ".setgrid{grid-template-columns:repeat(auto-fit,minmax(min(100%,156px),1fr))" in b
    assert ".setgrid label.wide{grid-column:1/-1}" in b
    # long-value fields span the full row on phones
    for fid in ("media-prompt", "conn-base", "conn-value",
                "byok-key", "byok-base", "chart-prompt", "sched-text"):
        i = SRC.index(f'id="{fid}"')
        assert 'class="wide"' in SRC[max(0, i - 60):i], fid
    # no inline flex:1 crush left on form inputs
    assert 'style="flex:1"' not in SERVED
    assert not re.search(r'style="flex:1;(?![^"]*min-width)', SERVED)  # flex+min-width is not the crush


def test_dev_stats_compact_not_huge_sparse():
    b = block()
    assert ".devgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px" in b
    assert ".devstat{padding:10px 12px" in b
    assert ".devstat b{font-size:19px" in b
    # landing proof stats compact too
    assert ".proof button{padding:10px 8px" in b


def test_aurora_gradients_rich_glass_readable_no_black():
    b = block()
    aurora = re.search(r"body \.aurora\{([^}]+)\}", b).group(1)
    assert aurora.count("radial-gradient") >= 5
    assert "linear-gradient" in aurora
    for hue in ("139,92,246", "236,72,153", "59,130,246"):  # purple/pink/blue
        assert hue in aurora, hue
    assert "background:#000" not in b and "background:#0" not in b  # fix26: mask #000 is not a background
    # glass cards over the aurora, readable ink
    assert "body.light .card{background:linear-gradient(160deg,rgba(255,255,255,.94)" in b
    assert "backdrop-filter:blur(16px) saturate(1.4)" in b
    # primary button: deepened gradient (white text readable), glow tamed
    assert "button{background:linear-gradient(135deg,#7c3aed,#db2777)" in b
    assert "box-shadow:0 6px 18px rgba(124,58,237,.32)" in b
    assert "0 10px 34px rgba(236,72,153,.4)" not in b
    # placeholder + label contrast on light
    assert "::placeholder{color:#6d28d9;opacity:.75}" in b
    assert "body.light .herojob label{color:#5b21b6}" in b
    # midnight stays deep violet with its own layered aurora, never black
    mid = re.search(r"body\.midnight \.aurora\{([^}]+)\}", b).group(1)
    assert mid.count("radial-gradient") >= 4 and "#241243" in b


def test_overflow_guards_and_health_marker():
    b = block()
    assert ".page{overflow-x:clip}" in b
    assert "pre.code{max-width:100%}" in b
    assert ".item{overflow-wrap:anywhere}" in b
    assert '"forms": "forms-gradients-v1"' in SRC
    # design-system tap claim now honest
    assert '"tap_targets_min_px": 44' in SRC


def test_mined_motion_and_states_original_no_assets():
    b = block()
    # springs on transform/opacity, focus ring, disabled state, check pop
    assert "transition:transform .16s cubic-bezier(.22,1,.36,1)" in b
    assert "box-shadow:0 0 0 3px rgba(167,139,250,.4)" in b
    assert "button:disabled{opacity:.55" in b
    assert "@keyframes checkpop" in b
    assert "prefers-reduced-motion:reduce" in b
    # provenance recorded, zero third-party assets copied
    assert "mined patterns, original adaptation (no assets copied)" in b
    for src in ("21st.dev", "Mobbin/Refero", "Animate UI", "60fps.design",
                "DesignBookmark Motion", "component.gallery", "Neat Icons"):
        assert src in b, src
