"""Prints the replies for the hardest conflict case (case 7), with the grade and what was missed.
Run:  python3 show_conflict.py
Spends nothing. Reads conflict_results.json."""
import json
from pathlib import Path

data = json.loads((Path(__file__).parent / "conflict_results.json").read_text())
for row in data["rows"]:
    if row["case"] != 7:
        continue
    print("=" * 50)
    print("Model:", row["model"], "| run", row["run"], "| grade:", row["grade"])
    for note in row["notes"]:
        print("  note:", note)
    ans = row["answer"]
    print("  reply:", ans.get("message"))
