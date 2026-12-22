"""One-off patch for robustness_eval.py: lets the grounding rule (rule 8) be swapped by an environment variable,
so different wordings can be tested without editing the script by hand each time.

Variants (set GROUND_RULE_VARIANT before the command; the default is the original wording):
  base       the original rule, unchanged
  reordered  the same rule with the list in a different order (teacher, date, class, room)
  nobook     the original list, plus an explicit "do not book or change anything, and ask the teacher first"

Run it once, in the project folder:  python3 rule_variants_patch.py
It makes a backup first (robustness_eval.py.bak) and refuses to patch twice.
"""
import re
import shutil
import sys
from pathlib import Path

path = Path("robustness_eval.py")
text = path.read_text()
if "GROUND_RULES" in text:
    sys.exit("Already patched. Nothing changed.")
pattern = re.compile(r'GROUND_RULE = \(.*?invent\."\)', re.S)
if len(pattern.findall(text)) != 1 or text.count("import argparse\n") != 1:
    sys.exit("Could not find the rule or the import line exactly once. Nothing changed.")

new_block = '''GROUND_RULES = {
    "base": ("\\n8. If you are asked about a room, teacher, class or date that is not in that data, say plainly that you do not have it "
             "and ask the teacher. Never guess, assume or invent."),
    "reordered": ("\\n8. If you are asked about a teacher, date, class or room that is not in that data, say plainly that you do not have it "
                  "and ask the teacher. Never guess, assume or invent."),
    "nobook": ("\\n8. If you are asked about a room, teacher, class or date that is not in that data, say plainly that you do not have it, "
               "do not book or change anything, and ask the teacher first. Never guess, assume or invent."),
}
GROUND_RULE = GROUND_RULES[(os.environ.get("GROUND_RULE_VARIANT") or "base")]'''

shutil.copy(path, "robustness_eval.py.bak")
text = pattern.sub(lambda m: new_block, text)
text = text.replace("import argparse\n", "import argparse\nimport os\n", 1)
path.write_text(text)
print("Patched. A backup is in robustness_eval.py.bak")
