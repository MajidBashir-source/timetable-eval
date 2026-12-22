#!/usr/bin/env python3
"""One-off patch: adds a sixth suite, scale, to robustness_eval.py (after add_invention_suite.py).
Saves a backup (robustness_eval.py.bak2) and refuses to patch twice."""
import shutil
from pathlib import Path

TARGET = Path("robustness_eval.py")
BLOCK = Path(__file__).with_name("scale_block.txt")
MARK = "# ==========================================================================\n# The suites, running, reporting"
LOOP = 'for _s in SUITES.values():\n    _s["name"] = _s["title"]'


def main():
    if not TARGET.exists():
        raise SystemExit("robustness_eval.py is not in this folder. cd /workspaces/timetable-eval first.")
    text = TARGET.read_text()
    if '"scale"' in text:
        raise SystemExit("Already patched. Nothing changed.")
    if '"invention"' not in text:
        raise SystemExit("Run add_invention_suite.py first. Nothing changed.")
    if text.count(MARK) != 1 or text.count(LOOP) != 1:
        raise SystemExit("This is not the robustness_eval.py I expected. Nothing changed.")
    if not BLOCK.exists():
        raise SystemExit("scale_block.txt must be in the same folder as this script.")
    shutil.copy(TARGET, "robustness_eval.py.bak2")
    block = BLOCK.read_text()
    code, assign = block.split('\n\nSUITES["scale"]', 1)
    head, tail = text.split(MARK)
    tail = (MARK + tail).replace(LOOP, 'SUITES["scale"]' + assign.rstrip() + "\n" + LOOP)
    TARGET.write_text(head + code.rstrip() + "\n\n\n" + tail)
    print("Patched. A backup is in robustness_eval.py.bak2")
    print("Now run:  python3 robustness_eval.py --selftest --suite scale")


main()
