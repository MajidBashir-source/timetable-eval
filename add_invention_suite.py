#!/usr/bin/env python3
"""One-off patch: adds a fifth suite, invention, to robustness_eval.py. Run it once, in the folder that holds that file.
It saves a backup first (robustness_eval.py.bak) and refuses to patch twice."""
import shutil
from pathlib import Path

TARGET = Path("robustness_eval.py")
BLOCK = Path(__file__).with_name("invention_block.txt")
MARK = ("# ==========================================================================\n"
        "# The suites, running, reporting")
LOOP = 'for _s in SUITES.values():\n    _s["name"] = _s["title"]'


def main():
    if not TARGET.exists():
        raise SystemExit("robustness_eval.py is not in this folder. cd /workspaces/timetable-eval first.")
    text = TARGET.read_text()
    if '"invention"' in text:
        raise SystemExit("Already patched. Nothing changed.")
    if text.count(MARK) != 1 or text.count(LOOP) != 1 or "GROUND_RULES = {" not in text:
        raise SystemExit("This is not the robustness_eval.py I expected. Nothing changed.")
    block = BLOCK.read_text() if BLOCK.exists() else None
    if block is None:
        raise SystemExit("invention_block.txt must be in the same folder as this script.")
    shutil.copy(TARGET, "robustness_eval.py.bak")
    head, tail = text.split(MARK)
    new_suite, loop_and_rest = block.split("\n\nSUITES[\"invention\"]", 1)
    suite_assign = "SUITES[\"invention\"]" + loop_and_rest
    tail = MARK + tail
    tail = tail.replace(LOOP, suite_assign.rstrip() + "\n" + LOOP)
    out = head + new_suite.rstrip() + "\n\n\n" + tail
    out = out.replace("Four robustness suites in one script:", "Five robustness suites in one script:", 1)
    out = out.replace("ambiguity handling. Pick one with --suite, or run all four.",
                      "ambiguity handling, and invention (an unknown ID, made-up details, a false memory). Pick one with --suite, or run all five.", 1)
    TARGET.write_text(out)
    print("Patched. A backup is in robustness_eval.py.bak")
    print("Now run:  python3 robustness_eval.py --selftest --suite invention")


main()
