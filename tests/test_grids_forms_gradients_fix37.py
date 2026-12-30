"""fix37 grids/forms/gradients system-wide closure.

Later CSS blocks silently undid the forms-gradients-v1 / design-v2
44px tap-target law (greeting-p0 32px msg actions + think summary,
36px !important suggests, 36px thread icon buttons), the composer
grid overflows a 360px phone once Stop appears (44px x4 + stop +
send + gaps > card inner width), shotwalk's 200px doors grid
overrides the mobile 2-column rule (equal specificity, later),
design-v1 font:inherit undid the 16px form font so select/password/
number/date inputs zoom on iOS, validation had no :user-invalid /
aria-invalid state and the auth inputs were placeholder-only with
no client validation, the tokens-v3 hover state layer replaced the
primary button gradient, and gradient text vanished in
forced-colors. Merlin fold: _alt_set retained every materialized
alternation string (650MB across D67-D80) via _WORD_SETS + _val
after building the set.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / "app.py").read_text(encoding="utf-8", errors="ignore")
CSS = SRC[SRC.find("<style"):SRC.find("</style>")]


def v2():
    i = CSS.index("grids-forms-gradients-v2")
    return CSS[i:]


class GridsFormsGradientsFix37(unittest.TestCase):
    def test_tap_target_regressions_restored_44(self):
        b = v2()
        for sel in (".msgactions .mini", "details.think summary",
                    ".thread .iconbtn"):
            self.assertRegex(b, re.escape(sel) + r"\{[^}]*min-height:44px",
                             sel)
        self.assertIn(".suggest{min-height:44px!important", b)
        self.assertIn("input[type=file]::file-selector-button{min-height:44px", b)

    def test_composer_grid_fits_phone_with_stop(self):
        b = v2()
        self.assertIn("@media(max-width:600px)", b)
        self.assertIn('#page-chat .bar{grid-template-columns:repeat(4,minmax(44px,1fr))', b)
        self.assertIn('"stop stop send send"', b)

    def test_doors_two_columns_on_phone(self):
        b = v2()
        self.assertRegex(
            b, r"@media\(max-width:760px\)\{\.doors\{grid-template-columns:"
               r"repeat\(2,minmax\(0,1fr\)\)\}")

    def test_form_controls_16px_no_ios_zoom_any_type(self):
        b = v2()
        self.assertIn("input,select,textarea{font-size:16px}", b)

    def test_validation_state_visible(self):
        b = v2()
        self.assertIn(":user-invalid", b)
        self.assertIn('[aria-invalid="true"]', b)
        self.assertIn("var(--danger)", b)

    def test_auth_inputs_labelled_and_validated(self):
        self.assertIn('id="au" placeholder="username" autocomplete="username" '
                      'aria-label="Username" aria-describedby="acctmsg"', SRC)
        self.assertIn('id="ap" type="password" placeholder="password (8+)" '
                      'autocomplete="current-password" aria-label="Password" '
                      'aria-describedby="acctmsg"', SRC)
        self.assertIn('id="acctmsg" role="alert"', SRC)
        # client validation before the roundtrip, invalid marked + focused
        self.assertIn('setAttribute("aria-invalid","true")', SRC)
        self.assertIn("body.password.length<8", SRC)

    def test_gradient_hover_and_forced_colors(self):
        b = v2()
        # hover state layer must not replace the primary gradient
        self.assertIn("button:hover{background-image:linear-gradient(135deg,#6d28d9,#be185d)", b)
        self.assertRegex(b, r"@media\(forced-colors:active\)\{[^}]*\.grad\{"
                            r"background:none;color:CanvasText")
        self.assertRegex(b, r"@media\(prefers-contrast:more\)\{[^}]*\.grad\{")

    def test_alt_set_drops_materialized_string(self):
        import app
        alt = app._D67_ALT_B  # small family
        ws = app._alt_set(alt)
        self.assertGreater(len(ws), 50)
        self.assertIsNone(alt._val)  # string freed, set is the truth
        self.assertTrue(all(w in ws for w in list(ws)[:20]))
        # rematerializes correctly if a caller really needs the string
        self.assertEqual(set(alt._real().split("|")) - {"gala"}, set(ws))
        # _WORD_SETS must not retain the alternation string either
        self.assertFalse(any(v[0] is alt._val for v in app._WORD_SETS.values()))

    def test_audit_css_covers_v2_closure(self):
        import sys
        sys.path.insert(0, str(ROOT))
        import design_system as ds
        rep = ds.audit_css(CSS)
        self.assertTrue(rep["ok"], rep["failed"])
        names = {c["check"] for c in rep["checks"]}
        for name in ("tap-targets-44-final", "composer-grid-phone",
                     "doors-grid-phone", "form-font-16-all",
                     "validation-state", "gradient-forced-colors"):
            self.assertIn(name, names)


if __name__ == "__main__":
    unittest.main()
