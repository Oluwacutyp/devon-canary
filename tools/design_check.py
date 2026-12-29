#!/usr/bin/env python3
"""Design verification loop: audit tokens/contrast/targets + screenshot list.

Usage: python3 tools/design_check.py [--checklist] [--json]
Exit 1 when any check fails. Static only: reads app.py, imports design_system.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import design_system  # noqa: E402


def main():
    src = (ROOT / "app.py").read_text(encoding="utf-8", errors="ignore")
    css = src[src.find("<style"):src.find("</style>")]
    report = design_system.audit_css(css)
    if "--checklist" in sys.argv:
        for v in design_system.SCREENSHOT_CHECKLIST:
            print(f"[ ] {v['viewport']} {v['theme']} {v['route']}: "
                  + "; ".join(v["checks"]))
    if "--json" in sys.argv:
        print(json.dumps({**report, "status": design_system.design_status()},
                         indent=1))
    else:
        print(design_system.design_status())
        print(f"checks {report['passed']}/{len(report['checks'])} "
              f"contrast_body_fails={report['contrast_body_fails']}")
        for f in report["failed"]:
            print("FAIL", f)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
