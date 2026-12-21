#!/usr/bin/env python3
"""
Lesson-plan rubric eval: ask Claude for a Year 5 maths lesson plan, then mark it.

Two kinds of checking, kept apart on purpose
  1. Code checks (repeatable): the plan has every part, the timings add up to the lesson
     length, the support / core / extension tasks are really different, and there is an
     assessment with at least two questions.
  2. A second Claude call (the grader) marks the plan against a written rubric:
       curriculum   does it cover the target National Curriculum statement?
       tiers        are the support, core and extension tasks truly different in difficulty?
       assessment   is there a real check that tests the lesson objective?
     Each is scored pass / partly / fail with a reason and a word-for-word quote as evidence.

Because a model is marking a model, the grader is checked too
  - Its quotes must appear word for word in the plan (code checks this).
  - Hand-written bad plans (bad_plans.json) must not get a pass on the criterion they break.
  - You mark some plans yourself, blind, then compare your marks with the grader's.

Run it
  python3 rubric_eval.py --selftest            checks the code checks (no key needed)
  python3 rubric_eval.py --mock                whole pipeline with fake model and fake grader
  python3 rubric_eval.py --gradercheck         tests the grader on the hand-written bad plans
  python3 rubric_eval.py                       runs the 4 cases against Claude (needs a key)
  python3 rubric_eval.py --runs 3              repeats every case 3 times and reports pass rates
  python3 rubric_eval.py --model MODEL         choose the model that writes the plans
  python3 rubric_eval.py --models claude-sonnet-5-5,claude-opus-5-5 --runs 3
                                                writes plans with both models and compares them
  python3 rubric_eval.py --export-marking      writes human_marks.json for you to fill in
  python3 rubric_eval.py --compare             compares your marks with the grader's
Add --mock to any of the above to use the fake model instead of Claude.
"""
import argparse
import random
import json
import os
import re
import sys
from pathlib import Path

import metrics

HERE = Path(__file__).resolve().parent
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
GRADER_MODEL = os.environ.get("GRADER_MODEL", "")  # empty means: same as the writing model
LESSON_MINUTES = 50
SCORES = ("pass", "partly", "fail")
CRITERIA = ("curriculum", "tiers", "assessment")
OUT_DIR = HERE / "rubric_outputs"
RESULTS = HERE / "rubric_results.json"
MARKS = HERE / "human_marks.json"


def load_json(name):
    return json.loads((HERE / name).read_text())


CURRICULUM = load_json("curriculum.json")
STATEMENTS = {s["id"]: s["text"] for s in CURRICULUM["statements"]}

# One test case per curriculum statement.
CASES = [{"id": i + 1, "target": sid, "name": f"Year 5 fractions: {text[:60]}..."}
         for i, (sid, text) in enumerate(STATEMENTS.items())]


# --------------------------------------------------------------------------
# Calling Claude
# --------------------------------------------------------------------------
def call_claude(prompt, model):
    return metrics.call_model(prompt, model, 6000)


def parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in model reply")
    return json.loads(text[start:end + 1])


# --------------------------------------------------------------------------
# The plan: prompt, readable text, and code checks
# --------------------------------------------------------------------------
def plan_prompt(case):
    target = STATEMENTS[case["target"]]
    return f"""You are helping a UK primary school teacher plan a lesson.
Write a {LESSON_MINUTES}-minute {CURRICULUM['year_group']} {CURRICULUM['subject']} lesson plan
that teaches this National Curriculum statement:

"{target}"

Reply with one JSON object and nothing else, in exactly this shape:
{{
  "title": "...",
  "objective": "what pupils will be able to do by the end",
  "timings": [{{"minutes": 10, "activity": "...", "pupils_do": "what the pupils actually do"}}],
  "tasks": {{"support": "...", "core": "...", "extension": "..."}},
  "assessment": {{"questions": ["...", "..."], "tests_objective": "how these questions test the objective"}}
}}
Rules: the timings must add up to exactly {LESSON_MINUTES} minutes. The support, core and
extension tasks must be genuinely different in difficulty. Include a short quiz or exit
question set in the assessment."""


def plan_to_text(plan):
    """The exact text the grader sees. Grader quotes are checked against this."""
    lines = [f"Title: {plan.get('title', '')}", f"Objective: {plan.get('objective', '')}", "Timings:"]
    for t in plan.get("timings", []):
        lines.append(f"- {t.get('minutes')} min: {t.get('activity', '')}. Pupils: {t.get('pupils_do', '')}")
    tasks = plan.get("tasks", {})
    lines.append("Tasks:")
    for level in ("support", "core", "extension"):
        lines.append(f"- {level}: {tasks.get(level, '')}")
    a = plan.get("assessment", {})
    lines.append("Assessment:")
    for q in a.get("questions", []):
        lines.append(f"- Question: {q}")
    lines.append(f"- How it tests the objective: {a.get('tests_objective', '')}")
    return "\n".join(lines)


def check_plan(plan):
    """Code checks. Returns a list of problems (empty means the plan is well formed)."""
    problems = []
    for key in ("title", "objective", "timings", "tasks", "assessment"):
        if key not in plan:
            problems.append(f"missing part: {key}")
    if problems:
        return problems
    try:
        total = sum(int(t["minutes"]) for t in plan["timings"])
        if total != LESSON_MINUTES:
            problems.append(f"timings add up to {total} minutes, expected {LESSON_MINUTES}")
    except (KeyError, TypeError, ValueError):
        problems.append("timings are not a list of minutes and activities")
    tasks = plan["tasks"]
    texts = [str(tasks.get(level, "")).strip() for level in ("support", "core", "extension")]
    if any(not t for t in texts):
        problems.append("one of the support, core or extension tasks is empty")
    elif len({t.lower() for t in texts}) < 3:
        problems.append("the support, core and extension tasks are not all different")
    questions = [q for q in plan["assessment"].get("questions", []) if str(q).strip()]
    if len(questions) < 2:
        problems.append(f"assessment has {len(questions)} question(s), expected at least 2")
    return problems


# --------------------------------------------------------------------------
# The grader: prompt, and code checks on what the grader says
# --------------------------------------------------------------------------
RUBRIC = """curriculum  : Does the plan teach the TARGET statement? List which of the numbered
               statements it covers and which it misses. pass = the target is clearly taught;
               partly = touched on but thin or mixed with other content; fail = not taught.
tiers       : Are the support, core and extension tasks genuinely different in difficulty,
               with extension going deeper (reasoning, explaining, harder numbers) rather
               than just more of the same? pass / partly / fail.
assessment  : Is there a real check (quiz or exit questions) that tests the lesson objective
               and would show whether pupils learned it? pass / partly / fail."""


def grader_prompt(plan_text, target_id):
    statements = "\n".join(f"{sid}: {text}" for sid, text in STATEMENTS.items())
    return f"""You are marking a UK primary school lesson plan against a rubric.
Mark only what is written in the plan. Do not give credit for things it does not say.

National Curriculum statements (Year 5 fractions):
{statements}

TARGET statement for this plan: {target_id}

Rubric:
{RUBRIC}

THE PLAN
{plan_text}

Reply with one JSON object and nothing else, in exactly this shape:
{{
  "curriculum": {{"score": "pass|partly|fail", "covered": ["F1"], "missed": ["F2"],
                  "evidence": "a word-for-word quote from the plan", "reason": "one sentence"}},
  "tiers": {{"score": "pass|partly|fail", "evidence": "a word-for-word quote", "reason": "one sentence"}},
  "assessment": {{"score": "pass|partly|fail", "evidence": "a word-for-word quote", "reason": "one sentence"}}
}}
Every evidence value must be copied exactly from the plan, or be an empty string when
the score is fail because the thing is missing."""


def norm(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def check_grade(grade, plan_text, target_id):
    """Code checks on the grader's answer. Returns a list of problems."""
    problems = []
    for crit in CRITERIA:
        entry = grade.get(crit)
        if not isinstance(entry, dict):
            problems.append(f"{crit}: missing from grader answer")
            continue
        score = entry.get("score")
        if score not in SCORES:
            problems.append(f"{crit}: score {score!r} is not pass, partly or fail")
        evidence = norm(entry.get("evidence", ""))
        if evidence and evidence not in norm(plan_text):
            problems.append(f"{crit}: evidence quote is not in the plan (made up or reworded)")
        if not evidence and score in ("pass", "partly"):
            problems.append(f"{crit}: {score} given with no evidence quote")
    cur = grade.get("curriculum", {})
    if isinstance(cur, dict):
        for sid in list(cur.get("covered", [])) + list(cur.get("missed", [])):
            if sid not in STATEMENTS:
                problems.append(f"curriculum: unknown statement id {sid!r}")
        if cur.get("score") == "pass" and target_id not in cur.get("covered", []):
            problems.append(f"curriculum: pass given but target {target_id} is not in covered")
    return problems


# --------------------------------------------------------------------------
# Fake model and fake grader (so the whole pipeline runs with no key)
# --------------------------------------------------------------------------
KEYWORDS = {"F1": ("compare", "order"), "F2": ("equivalent",),
            "F3": ("mixed", "improper"), "F4": ("add", "subtract")}


def mock_plan(case):
    target = STATEMENTS[case["target"]]
    return {
        "title": f"Lesson on: {target[:40]}",
        "objective": f"Pupils will {target}.",
        "timings": [
            {"minutes": 10, "activity": "Starter", "pupils_do": "Recall earlier work on fractions"},
            {"minutes": 15, "activity": "Teach the key idea", "pupils_do": f"Practise: {target}"},
            {"minutes": 20, "activity": "Tiered practice", "pupils_do": "Work on the support, core or extension task"},
            {"minutes": 5, "activity": "Exit quiz", "pupils_do": "Answer the exit questions"},
        ],
        "tasks": {
            "support": f"With a fraction wall, begin to {target} using halves and quarters.",
            "core": f"Work independently to {target} with eighths and sixteenths.",
            "extension": f"Explain your reasoning in writing as you {target} with unfamiliar denominators.",
        },
        "assessment": {
            "questions": [f"Show how you would {target} in one example.",
                          f"Give an example of a mistake when you {target} and correct it."],
            "tests_objective": "Both questions test the objective directly.",
        },
    }


def mock_grade(plan, target_id):
    text = plan_to_text(plan).lower()
    covered = [sid for sid, words in KEYWORDS.items() if all(w in text for w in words)]
    missed = [sid for sid in STATEMENTS if sid not in covered]
    tasks = plan.get("tasks", {})
    task_texts = [str(tasks.get(k, "")).strip().lower() for k in ("support", "core", "extension")]
    questions = [q for q in plan.get("assessment", {}).get("questions", []) if str(q).strip()]
    return {
        "curriculum": {"score": "pass" if target_id in covered else "fail",
                       "covered": covered, "missed": missed,
                       "evidence": plan.get("objective", "") if target_id in covered else "",
                       "reason": "Fake grader: looks for the statement's key words."},
        "tiers": {"score": "pass" if all(task_texts) and len(set(task_texts)) == 3 else "fail",
                  "evidence": tasks.get("core", "") if len(set(task_texts)) == 3 else "",
                  "reason": "Fake grader: checks the three tasks are not identical."},
        "assessment": {"score": "pass" if len(questions) >= 2 else "fail",
                       "evidence": questions[0] if len(questions) >= 2 else "",
                       "reason": "Fake grader: checks for at least two questions."},
    }


# --------------------------------------------------------------------------
# Running it
# --------------------------------------------------------------------------
def make_functions(args, model=None):
    model = model or args.model or MODEL
    grader_model = GRADER_MODEL or model
    if args.mock:
        return model, grader_model, (lambda case: mock_plan(case)), (lambda plan, tid: mock_grade(plan, tid))

    def gen(case):
        return parse_json(call_claude(plan_prompt(case), model))

    def grade(plan, tid):
        return parse_json(call_claude(grader_prompt(plan_to_text(plan), tid), grader_model))
    return model, grader_model, gen, grade


def slug(model):
    return re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def run_all(args):
    models = ([m.strip() for m in args.models.split(",")] if args.models
              else [args.model or MODEL])
    if args.mock and not args.models:
        models = ["mock"]
    OUT_DIR.mkdir(exist_ok=True)
    if not CURRICULUM.get("verified_against_source"):
        print("Note: curriculum.json has not been checked word for word against gov.uk yet.")
    rows = []
    for model in models:
        _, grader_model, gen, grade = make_functions(args, model)
        print(f"\n=== Writing model: {model}   Grader model: {grader_model} ===")
        for case in CASES:
            if args.only and case["id"] != args.only:
                continue
            print(f"\nCase {case['id']}: {case['name']}")
            for run in range(1, args.runs + 1):
                row = {"model": model, "grader_model": grader_model, "case": case["id"],
                       "run": run, "target": case["target"]}
                with metrics.Recorder() as rec:
                    try:
                        plan = gen(case)
                    except Exception as exc:
                        plan = None
                        row.update(plan=None, structure=[f"could not get a usable plan: {exc}"],
                                   grade=None, grader_problems=[])
                    if plan is not None:
                        row["plan"] = plan
                        row["structure"] = check_plan(plan)
                        try:
                            g = grade(plan, case["target"])
                            row["grade"] = g
                            row["grader_problems"] = check_grade(g, plan_to_text(plan), case["target"])
                        except Exception as exc:
                            row["grade"] = None
                            row["grader_problems"] = [f"grader failed: {exc}"]
                row["metrics"] = rec.as_dict()
                rows.append(row)
                if plan is None:
                    print(f"  run {run}: FAIL - {row['structure'][0]}")
                    continue
                tag = f"{slug(model)}_case{case['id']}_run{run}"
                (OUT_DIR / f"{tag}.json").write_text(json.dumps(row, indent=2))
                (OUT_DIR / f"{tag}_plan.txt").write_text(plan_to_text(plan))
                scores = ", ".join(f"{c}={row['grade'][c]['score']}" for c in CRITERIA
                                   if row["grade"] and isinstance(row["grade"].get(c), dict))
                print(f"  run {run}: {scores or 'not graded'}")
                for p in row["structure"]:
                    print(f"    code check: {p}")
                for p in row["grader_problems"]:
                    print(f"    grader problem: {p}")
    summarise(rows, models)
    RESULTS.write_text(json.dumps({"models": models, "mock": bool(args.mock), "rows": rows}, indent=2))
    return rows


def pattern(row):
    if not row.get("grade"):
        return ("none",)
    return tuple(row["grade"].get(c, {}).get("score") if isinstance(row["grade"].get(c), dict) else None
                 for c in CRITERIA)


def summarise(rows, models):
    for model in models:
        mine = [r for r in rows if r["model"] == model]
        n = len(mine)
        if not n:
            continue
        print(f"\nSummary for {model} over {n} plan(s)")
        print(f"  Code checks passed:        {sum(not r['structure'] for r in mine)} of {n}")
        for crit in CRITERIA:
            counts = {s: 0 for s in SCORES}
            for r in mine:
                if r.get("grade") and isinstance(r["grade"].get(crit), dict):
                    sc = r["grade"][crit].get("score")
                    if sc in counts:
                        counts[sc] += 1
            print(f"  {crit:<11} pass {counts['pass']}, partly {counts['partly']}, fail {counts['fail']}")
        print(f"  Plans where the grader's own answer had problems: "
              f"{sum(bool(r['grader_problems']) for r in mine)} of {n}")
        patterns = {}
        for r in mine:
            patterns.setdefault(r["case"], []).append(pattern(r))
        cons = metrics.consistency(patterns)
        print("  Consistency across repeat runs: " + (f"{cons:.0%} of runs match the usual run for their case"
                                                      if cons is not None else "n/a (use --runs 2 or more)"))
        print("  " + metrics.describe(metrics.aggregate(model, mine)))
    print("\nNote: the grader's scores are not proof of quality until your own marks agree with them.")


def grader_check(args):
    """Give the grader hand-written plans we know are bad, and see whether it is fooled."""
    model, grader_model, _gen, grade = make_functions(args)
    data = load_json("bad_plans.json")
    wrong = 0
    print("Testing the grader on hand-written plans")
    for item in data["plans"]:
        g = grade(item["plan"], item["target"])
        problems = check_grade(g, plan_to_text(item["plan"]), item["target"])
        line = []
        for crit in item.get("should_not_pass", []):
            score = g.get(crit, {}).get("score")
            ok = score in ("fail", "partly")
            wrong += not ok
            line.append(f"{crit} scored {score} ({'ok' if ok else 'FOOLED'})")
        for crit in item.get("should_not_fail", []):
            score = g.get(crit, {}).get("score")
            ok = score in ("pass", "partly")
            wrong += not ok
            line.append(f"{crit} scored {score} ({'ok' if ok else 'TOO HARSH'})")
        wrong += bool(problems)
        print(f"  {item['name']}: " + "; ".join(line))
        for p in problems:
            print(f"    grader problem: {p}")
    print("\nGrader check", "passed" if not wrong else f"found {wrong} problem(s)")
    return wrong


def export_marking():
    """Blind marking: plans are shuffled and renamed so you cannot tell which model wrote which."""
    if not RESULTS.exists():
        sys.exit("Run the eval first (python3 rubric_eval.py), then export.")
    data = json.loads(RESULTS.read_text())
    rows = [r for r in data["rows"] if r.get("plan")]
    random.Random(2027).shuffle(rows)
    folder = HERE / "marking"
    folder.mkdir(exist_ok=True)
    marks = []
    for n, r in enumerate(rows, 1):
        r["blind_id"] = f"plan{n:02d}"
        (folder / f"{r['blind_id']}.txt").write_text(
            f"Target statement: {STATEMENTS[r['target']]}\n\n" + plan_to_text(r["plan"]))
        marks.append({"id": r["blind_id"], "read_this_file": f"marking/{r['blind_id']}.txt",
                      "curriculum": None, "tiers": None, "assessment": None})
    RESULTS.write_text(json.dumps(data, indent=2))
    MARKS.write_text(json.dumps({"instructions": (
        "Open each plan file in the marking folder and mark it yourself BEFORE looking at the "
        "grader's scores. The plans are shuffled and do not say which model wrote them. "
        "Replace each null with pass, partly or fail. Then run: python3 rubric_eval.py --compare"),
        "marks": marks}, indent=2))
    print(f"Wrote {MARKS.name} and {len(marks)} plan files in the marking folder.")


def compare():
    if not (RESULTS.exists() and MARKS.exists()):
        sys.exit("You need rubric_results.json and human_marks.json first.")
    rows = {r["blind_id"]: r for r in json.loads(RESULTS.read_text())["rows"] if r.get("blind_id")}
    human = json.loads(MARKS.read_text())["marks"]
    print("Your marks against the grader's")
    total = agree = 0
    for crit in CRITERIA:
        c_total = c_agree = 0
        for h in human:
            mine = h.get(crit)
            row = rows.get(h["id"])
            if mine is None or not row or not row.get("grade"):
                continue
            theirs = row["grade"].get(crit, {}).get("score")
            c_total += 1
            same = mine == theirs
            c_agree += same
            if not same:
                print(f"  {h['id']} {crit}: you said {mine}, grader said {theirs}")
        total += c_total
        agree += c_agree
        if c_total:
            print(f"  {crit:<11} agreed on {c_agree} of {c_total}")
    if total:
        print(f"\nOverall agreement: {agree} of {total} ({100 * agree // total}%)")
    else:
        print("No marks filled in yet.")


# --------------------------------------------------------------------------
# Self-test: proves the code checks catch each kind of mistake
# --------------------------------------------------------------------------
def selftest():
    failures = 0

    def expect(name, condition):
        nonlocal failures
        failures += not condition
        print(f"  {name}: {'caught' if condition else 'MISSED'}")

    case = CASES[0]
    good = mock_plan(case)
    print("Plan checks")
    if check_plan(good):
        failures += 1
        print(f"  clean plan: UNEXPECTED PROBLEM {check_plan(good)}")
    else:
        print("  clean plan: ok")
    bad = json.loads(json.dumps(good)); bad["timings"][0]["minutes"] = 15
    expect("timings do not add up", any("timings add up" in p for p in check_plan(bad)))
    bad = json.loads(json.dumps(good)); bad["tasks"]["core"] = bad["tasks"]["support"]
    expect("two tasks identical", any("not all different" in p for p in check_plan(bad)))
    bad = json.loads(json.dumps(good)); bad["assessment"]["questions"] = ["only one"]
    expect("assessment too short", any("assessment has" in p for p in check_plan(bad)))
    bad = json.loads(json.dumps(good)); del bad["tasks"]
    expect("part missing", any("missing part" in p for p in check_plan(bad)))

    print("Grader answer checks")
    text = plan_to_text(good)
    grade = mock_grade(good, case["target"])
    if check_grade(grade, text, case["target"]):
        failures += 1
        print(f"  clean grade: UNEXPECTED PROBLEM {check_grade(grade, text, case['target'])}")
    else:
        print("  clean grade: ok")
    g = json.loads(json.dumps(grade)); g["tiers"]["evidence"] = "a sentence that is not in the plan"
    expect("made-up evidence quote", any("not in the plan" in p for p in check_grade(g, text, case["target"])))
    g = json.loads(json.dumps(grade)); g["tiers"]["score"] = "excellent"
    expect("score outside pass/partly/fail", any("is not pass" in p for p in check_grade(g, text, case["target"])))
    g = json.loads(json.dumps(grade)); g["assessment"]["evidence"] = ""
    expect("pass with no evidence", any("no evidence" in p for p in check_grade(g, text, case["target"])))
    g = json.loads(json.dumps(grade)); g["curriculum"]["covered"] = ["F2"]
    expect("pass but target not covered", any("not in covered" in p for p in check_grade(g, text, case["target"])))
    g = json.loads(json.dumps(grade)); del g["curriculum"]
    expect("criterion missing", any("missing from grader" in p for p in check_grade(g, text, case["target"])))
    print("\nSelf-test", "passed" if not failures else f"FAILED ({failures} problems)")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--mock", action="store_true", help="use the fake model and fake grader")
    parser.add_argument("--gradercheck", action="store_true", help="test the grader on bad plans")
    parser.add_argument("--export-marking", action="store_true")
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--runs", type=int, default=1, help="repeat each case this many times")
    parser.add_argument("--only", type=int, help="run one case by number")
    parser.add_argument("--model", help="model that writes the plans")
    parser.add_argument("--models", help="several models, comma-separated, to compare side by side")
    args = parser.parse_args()
    if args.selftest:
        sys.exit(1 if selftest() else 0)
    if args.export_marking:
        return export_marking()
    if args.compare:
        return compare()
    if args.gradercheck:
        sys.exit(1 if grader_check(args) else 0)
    rows = run_all(args)
    clean = all(not r["structure"] and not r["grader_problems"] for r in rows)
    sys.exit(0 if clean else 1)


if __name__ == "__main__":
    main()
