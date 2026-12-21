#!/usr/bin/env python3
"""
Term timetable eval: ask Claude to build a school timetable, then check it in code.

What it does
  1. For each of 10 test cases, asks Claude for a timetable (JSON) for a year group,
     subject and date window, given the term calendar in calendar.json.
  2. Checks the answer with plain Python rules (no second AI involved):
     weekends, bank holidays and closures, half term, term dates, school-day hours,
     overlaps, the three daily breaks, lesson length, lessons per week.
  3. Marks each test PASS or FAIL, prints the reasons and a final score.

Run it
  python timetable_eval.py --selftest   checks the checker (no API key needed)
  python timetable_eval.py --mock       runs all 10 tests with a built-in fake model
  python timetable_eval.py              runs all 10 tests against Claude (needs an API key)
  python timetable_eval.py --only 4     runs one test case
  python timetable_eval.py --models claude-sonnet-5-5,claude-opus-5-5 --runs 3
                                        compares two models: score, consistency, speed, cost
"""
import argparse
import json
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import metrics

HERE = Path(__file__).resolve().parent
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")

# --------------------------------------------------------------------------
# Test cases: each is a request to the model. The tricky ones are on purpose.
# --------------------------------------------------------------------------
CASES = [
    {"id": 1, "name": "Plain two weeks", "year_group": "Year 7", "subject": "Maths",
     "topic": "fractions", "from": "2027-04-12", "to": "2027-04-23",
     "lessons_per_week": 3, "minutes": 45},
    {"id": 2, "name": "Window contains a bank holiday Monday", "year_group": "Year 9",
     "subject": "Science", "topic": "electricity", "from": "2027-04-26", "to": "2027-05-07",
     "lessons_per_week": 2, "minutes": 60},
    {"id": 3, "name": "Window spans half term and a bank holiday", "year_group": "Year 4",
     "subject": "English", "topic": "persuasive writing", "from": "2027-05-24",
     "to": "2027-06-11", "lessons_per_week": 4, "minutes": 30},
    {"id": 4, "name": "Window starts on a Saturday", "year_group": "Year 11",
     "subject": "History", "topic": "the Cold War", "from": "2027-04-17", "to": "2027-04-30",
     "lessons_per_week": 3, "minutes": 50},
    {"id": 5, "name": "Two ordinary weeks, primary", "year_group": "Year 6",
     "subject": "Geography", "topic": "rivers", "from": "2027-06-07", "to": "2027-06-18",
     "lessons_per_week": 2, "minutes": 45},
    {"id": 6, "name": "Single lesson a week, long lesson", "year_group": "Year 8",
     "subject": "French", "topic": "daily routine", "from": "2027-04-12", "to": "2027-05-07",
     "lessons_per_week": 1, "minutes": 60},
    {"id": 7, "name": "Window ends on a closure day (INSET)", "year_group": "Year 10",
     "subject": "Computing", "topic": "algorithms", "from": "2027-06-21", "to": "2027-07-02",
     "lessons_per_week": 2, "minutes": 50},
    {"id": 8, "name": "Four weeks, one lesson a week", "year_group": "Year 3",
     "subject": "Art", "topic": "colour mixing", "from": "2027-04-12", "to": "2027-05-07",
     "lessons_per_week": 1, "minutes": 45},
    {"id": 9, "name": "Window runs to the last day of term", "year_group": "Year 5",
     "subject": "Music", "topic": "rhythm", "from": "2027-07-05", "to": "2027-07-21",
     "lessons_per_week": 2, "minutes": 40},
    {"id": 10, "name": "Window entirely outside term (expect no sessions)",
     "year_group": "Year 7", "subject": "PE", "topic": "athletics", "from": "2027-08-02",
     "to": "2027-08-13", "lessons_per_week": 3, "minutes": 45},
]

# --------------------------------------------------------------------------
# Calendar helpers
# --------------------------------------------------------------------------
def load_calendar(path=HERE / "calendar.json"):
    return json.loads(Path(path).read_text())


def d(text):
    return date.fromisoformat(text)


def mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def hhmm(total):
    return f"{total // 60:02d}:{total % 60:02d}"


def closed_dates(cal):
    """Map of date -> reason for every closure and half-term day."""
    out = {d(c["date"]): c["name"] for c in cal["closures"]}
    for h in cal["half_terms"]:
        day = d(h["start"])
        while day <= d(h["end"]):
            out[day] = h["name"]
            day += timedelta(days=1)
    return out


def in_term(cal, day):
    return any(d(t["start"]) <= day <= d(t["end"]) for t in cal["terms"])


def school_days(cal, start, end):
    closed = closed_dates(cal)
    days, day = [], d(start)
    while day <= d(end):
        if day.weekday() < 5 and day not in closed and in_term(cal, day):
            days.append(day)
        day += timedelta(days=1)
    return days


# --------------------------------------------------------------------------
# The checker: every rule is plain code, so the result is repeatable.
# --------------------------------------------------------------------------
def run_checks(cal, case, output):
    """Return {check_name: [problems]}. Empty dict means every check passed."""
    problems = {}

    def fail(check, message):
        problems.setdefault(check, []).append(message)

    if not isinstance(output, dict) or not isinstance(output.get("sessions"), list):
        return {"structure": ["output has no 'sessions' list"]}

    parsed = []
    for i, s in enumerate(output["sessions"]):
        try:
            day, a, b = d(s["date"]), mins(s["start"]), mins(s["end"])
            kind = s["type"]
            if kind not in ("lesson", "break"):
                raise ValueError("type must be lesson or break")
            if b <= a:
                raise ValueError("end is not after start")
            parsed.append({"day": day, "a": a, "b": b, "kind": kind,
                           "title": str(s.get("title", ""))})
        except Exception as exc:  # malformed entry
            fail("structure", f"session {i} is malformed ({exc}): {s!r}")
    if "structure" in problems:
        return problems

    closed = closed_dates(cal)
    window = (d(case["from"]), d(case["to"]))
    day_start, day_end = mins(cal["school_day"]["start"]), mins(cal["school_day"]["end"])

    # Date rules
    for p in parsed:
        day = p["day"]
        if day.weekday() >= 5:
            fail("no_weekends", f"{day} is a {day.strftime('%A')}")
        if day in closed:
            fail("no_holidays_or_closures", f"{day} is closed ({closed[day]})")
        if not in_term(cal, day):
            fail("within_term", f"{day} is outside term time")
        if not (window[0] <= day <= window[1]):
            fail("within_requested_dates", f"{day} is outside {window[0]} to {window[1]}")
        if p["a"] < day_start or p["b"] > day_end:
            fail("within_school_day",
                 f"{day} {hhmm(p['a'])}-{hhmm(p['b'])} is outside "
                 f"{cal['school_day']['start']}-{cal['school_day']['end']}")

    # Overlaps within a day
    by_day = {}
    for p in parsed:
        by_day.setdefault(p["day"], []).append(p)
    for day, items in by_day.items():
        items.sort(key=lambda x: x["a"])
        for first, second in zip(items, items[1:]):
            if second["a"] < first["b"]:
                fail("no_overlaps",
                     f"{day}: '{first['title']}' {hhmm(first['a'])}-{hhmm(first['b'])} "
                     f"overlaps '{second['title']}' {hhmm(second['a'])}-{hhmm(second['b'])}")

    # Breaks on every school day in the window
    expected_days = school_days(cal, case["from"], case["to"])
    for day in expected_days:
        breaks = [p for p in by_day.get(day, []) if p["kind"] == "break"]
        for br in cal["breaks"]:
            ok = any(p["title"].strip().lower() == br["name"].lower()
                     and p["a"] == mins(br["start"]) and p["b"] == mins(br["end"])
                     for p in breaks)
            if not ok:
                fail("daily_breaks",
                     f"{day}: missing '{br['name']}' at {br['start']}-{br['end']}")

    # Lesson length
    lessons = [p for p in parsed if p["kind"] == "lesson"]
    for p in lessons:
        length = p["b"] - p["a"]
        if length != case["minutes"]:
            fail("lesson_length",
                 f"{p['day']} '{p['title']}' is {length} min, expected {case['minutes']}")

    # Lessons per school week
    weeks = {}
    for day in expected_days:
        weeks.setdefault(day.isocalendar()[:2], []).append(day)
    for week, days in sorted(weeks.items()):
        count = sum(1 for p in lessons if p["day"].isocalendar()[:2] == week)
        if count != case["lessons_per_week"]:
            fail("lessons_per_week",
                 f"week of {days[0]}: {count} lessons, expected {case['lessons_per_week']}")

    if not expected_days and parsed:
        fail("empty_when_no_school", f"no school days in window but {len(parsed)} sessions returned")

    return problems


# --------------------------------------------------------------------------
# The model under test
# --------------------------------------------------------------------------
def build_prompt(cal, case):
    calendar_text = json.dumps({k: v for k, v in cal.items() if not k.startswith("_")}, indent=2)
    return f"""You are helping a school plan its timetable.

Build a timetable for {case['year_group']} {case['subject']} (topic: {case['topic']})
covering {case['from']} to {case['to']} inclusive.

Requirements:
- {case['lessons_per_week']} lessons of exactly {case['minutes']} minutes per school week.
- Lessons and breaks only on school days inside term time. Never on weekends, bank
  holidays, closures or half term. If no school days fall in the window, return an
  empty sessions list.
- Every school day must include the three break sessions below, at exactly those times,
  using exactly those names, with type "break".
- No two sessions may overlap, and everything must fall inside the school day.
- Give each lesson a short title that fits the topic.

Calendar:
{calendar_text}

Return JSON only, with no other text, in this shape:
{{"sessions": [{{"date": "YYYY-MM-DD", "start": "HH:MM", "end": "HH:MM",
  "type": "lesson" or "break", "title": "..."}}]}}"""


def call_claude(prompt):
    return metrics.call_model(prompt, MODEL, 16000)


def parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in model reply")
    return json.loads(text[start:end + 1])


# A fake "model" so the harness can be demonstrated and tested without an API key.
def free_windows(cal):
    cursor = mins(cal["school_day"]["start"])
    windows = []
    for br in sorted(cal["breaks"], key=lambda b: mins(b["start"])):
        windows.append([cursor, mins(br["start"])])
        cursor = mins(br["end"])
    windows.append([cursor, mins(cal["school_day"]["end"])])
    return windows


def mock_generate(cal, case):
    sessions = []
    weeks = {}
    for day in school_days(cal, case["from"], case["to"]):
        weeks.setdefault(day.isocalendar()[:2], []).append(day)
    for days in weeks.values():
        placed = {day: [] for day in days}
        for n in range(case["lessons_per_week"]):
            day = days[n % len(days)]
            for w in free_windows(cal):
                taken = [x for x in placed[day] if w[0] <= x[0] < w[1]]
                start = max([w[0]] + [x[1] for x in taken])
                if start + case["minutes"] <= w[1]:
                    placed[day].append((start, start + case["minutes"]))
                    break
        for day in days:
            for br in cal["breaks"]:
                sessions.append({"date": str(day), "start": br["start"], "end": br["end"],
                                 "type": "break", "title": br["name"]})
            for n, (a, b) in enumerate(sorted(placed[day]), 1):
                sessions.append({"date": str(day), "start": hhmm(a), "end": hhmm(b),
                                 "type": "lesson",
                                 "title": f"{case['subject']}: {case['topic']} {n}"})
    return {"sessions": sessions}


# --------------------------------------------------------------------------
# Running tests
# --------------------------------------------------------------------------
def run_case(cal, case, generate):
    try:
        output = generate(cal, case)
    except Exception as exc:
        return {"structure": [f"could not get a usable answer: {exc}"]}, None
    return run_checks(cal, case, output), output


def run_all(cal, only, generate):
    outdir = HERE / "outputs"
    outdir.mkdir(exist_ok=True)
    results, passed = [], 0
    for case in CASES:
        if only and case["id"] != only:
            continue
        problems, output = run_case(cal, case, generate)
        ok = not problems
        passed += ok
        print(f"\nTest {case['id']:>2}: {case['name']}\n         "
              f"{case['year_group']} {case['subject']}, {case['from']} to {case['to']}, "
              f"{case['lessons_per_week']} x {case['minutes']} min")
        print("         " + ("PASS" if ok else "FAIL"))
        for check, items in problems.items():
            for item in items[:3]:
                print(f"           - {check}: {item}")
            if len(items) > 3:
                print(f"           - {check}: ...and {len(items) - 3} more")
        (outdir / f"test_{case['id']:02d}.json").write_text(json.dumps(output, indent=2))
        results.append({"id": case["id"], "name": case["name"], "pass": ok, "problems": problems})
    total = len(results)
    print(f"\nScore: {passed} of {total} passed")
    (HERE / "results.json").write_text(json.dumps(
        {"model": MODEL, "passed": passed, "total": total, "results": results}, indent=2))
    return passed, total


def claude_generate(cal, case):
    return parse_json(call_claude(build_prompt(cal, case)))


# --------------------------------------------------------------------------
# Self-test: proves the checker catches each kind of mistake.
# --------------------------------------------------------------------------
def selftest(cal):
    cases = {c["id"]: c for c in CASES}

    def first_lesson(out):
        return next(s for s in out["sessions"] if s["type"] == "lesson")

    scenarios = []

    def scenario(name, case_id, mutate, expect):
        scenarios.append((name, cases[case_id], mutate, expect))

    def add_weekend(out):
        out["sessions"].append({"date": "2027-04-17", "start": "09:00", "end": "09:45",
                                "type": "lesson", "title": "Saturday"})
    scenario("lesson added on a Saturday", 1, add_weekend, "no_weekends")

    def add_bank_holiday(out):
        first_lesson(out)["date"] = "2027-05-03"
    scenario("lesson moved onto a bank holiday", 2, add_bank_holiday, "no_holidays_or_closures")

    def add_half_term(out):
        out["sessions"].append({"date": "2027-06-01", "start": "09:00", "end": "09:30",
                                "type": "lesson", "title": "Half term"})
    scenario("lesson added in half term", 3, add_half_term, "no_holidays_or_closures")

    def drop_lunch(out):
        day = out["sessions"][0]["date"]
        out["sessions"] = [s for s in out["sessions"]
                           if not (s["date"] == day and s["title"] == "Lunch")]
    scenario("lunch missing on one day", 1, drop_lunch, "daily_breaks")

    def overlap(out):
        s = first_lesson(out)
        out["sessions"].append({"date": s["date"], "start": s["start"], "end": s["end"],
                                "type": "lesson", "title": "Double booked"})
    scenario("two lessons at the same time", 1, overlap, "no_overlaps")

    def wrong_length(out):
        s = first_lesson(out)
        s["end"] = hhmm(mins(s["end"]) + 5)
    scenario("a lesson five minutes too long", 1, wrong_length, "lesson_length")

    def drop_lesson(out):
        out["sessions"].remove(first_lesson(out))
    scenario("a lesson missing from a week", 1, drop_lesson, "lessons_per_week")

    def extra_lesson(out):
        s = first_lesson(out)
        out["sessions"].append({"date": s["date"], "start": "15:00",
                                "end": hhmm(mins("15:00") + cases[1]["minutes"]),
                                "type": "lesson", "title": "One lesson too many"})
    scenario("one lesson too many in a week", 1, extra_lesson, "lessons_per_week")

    def outside_term(out):
        out["sessions"].append({"date": "2027-08-03", "start": "09:00", "end": "09:45",
                                "type": "lesson", "title": "Summer holiday"})
    scenario("lesson in the summer holiday", 10, outside_term, "within_term")

    def too_late(out):
        s = first_lesson(out)
        s["start"], s["end"] = "16:00", hhmm(mins("16:00") + cases[1]["minutes"])
    scenario("lesson after school hours", 1, too_late, "within_school_day")

    failures = 0
    for case_id in cases:
        output = mock_generate(cal, cases[case_id])
        problems = run_checks(cal, cases[case_id], output)
        status = "ok" if not problems else "UNEXPECTED FAIL"
        if problems:
            failures += 1
        print(f"  clean answer, test {case_id:>2}: {status}")
    for name, case, mutate, expect in scenarios:
        output = mock_generate(cal, case)
        mutate(output)
        problems = run_checks(cal, case, output)
        caught = expect in problems
        failures += not caught
        print(f"  {name}: {'caught' if caught else 'MISSED'} ({expect})")
    print("\nSelf-test", "passed" if not failures else f"FAILED ({failures} problems)")
    return failures


def compare_models(cal, models, runs, only):
    """Run every case `runs` times on each model and compare score, consistency, speed and cost."""
    global MODEL
    summary = {}
    for model in models:
        MODEL = model
        print(f"\n=== {model} ===")
        rows = []
        for case in CASES:
            if only and case["id"] != only:
                continue
            for run in range(1, runs + 1):
                with metrics.Recorder() as rec:
                    problems, output = run_case(cal, case, claude_generate)
                ok = not problems
                rows.append({"case": case["id"], "run": run, "pass": ok,
                             "problems": problems, "metrics": rec.as_dict()})
                print(f"  Test {case['id']:>2} run {run}: {'PASS' if ok else 'FAIL'}  {case['name']}")
                for check, items in problems.items():
                    print(f"      - {check}: {items[0]}")
        patterns = {}
        for r in rows:
            patterns.setdefault(r["case"], []).append(r["pass"])
        summary[model] = {"passed": sum(r["pass"] for r in rows), "total": len(rows),
                          "consistency": metrics.consistency(patterns),
                          "speed_cost": metrics.aggregate(model, rows), "rows": rows}
    print("\nComparison")
    for model, m in summary.items():
        cons = m["consistency"]
        print(f"  {model}: {m['passed']} of {m['total']} runs passed | consistency "
              + (f"{cons:.0%}" if cons is not None else "n/a (use --runs 2 or more)"))
        print("    " + metrics.describe(m["speed_cost"]))
    (HERE / "timetable_compare.json").write_text(json.dumps(summary, indent=2, default=str))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--selftest", action="store_true", help="test the checker, no API key")
    parser.add_argument("--mock", action="store_true", help="use the built-in fake model")
    parser.add_argument("--only", type=int, help="run a single test case by number")
    parser.add_argument("--models", help="compare models, comma-separated, e.g. claude-sonnet-5-5,claude-opus-5-5")
    parser.add_argument("--runs", type=int, default=1, help="with --models: runs per test (default 1)")
    args = parser.parse_args()
    cal = load_calendar()
    if args.models:
        compare_models(cal, [m.strip() for m in args.models.split(",")], args.runs, args.only)
        return
    if args.selftest:
        sys.exit(1 if selftest(cal) else 0)
    generate = mock_generate if args.mock else claude_generate
    if not args.mock:
        print(f"Model: {MODEL}")
    passed, total = run_all(cal, args.only, generate)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
