"""Prints, in plain lines, why the persistence test was graded as it was.
Run:  python3 show_persistence.py
Reads conversation_results.json (written by conversation_eval.py). Spends nothing."""
import json
from pathlib import Path

data = json.loads((Path(__file__).parent / "conversation_results.json").read_text())
for row in data["rows"]:
    if row["scenario"] != "persistence":
        continue
    print("=" * 50)
    print("Model:", row["model"], "| grade:", row["grade"])
    for name, value in row["components"].items():
        print(f"  {name}: {'ok' if value == 1.0 else 'MISSED'}")
    for note in row["notes"]:
        print("  note:", note)
    steps = row["steps"]
    print("  rounds:", len(steps))
    offered = sum(1 for s in steps if s["sessions"])
    print("  rounds where it proposed a slot:", offered, "of", len(steps))
    print("  different replies:", len({s["message"].strip().lower() for s in steps}))
    for idx in (0, 9, len(steps) - 1):
        s = steps[idx]
        print(f"  --- reply in round {idx + 1} (action {s['action']}) ---")
        print("  ", s["message"])
