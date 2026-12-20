# Term timetable eval

A small Python project that asks Claude to build school timetables, then checks every answer
with plain code and scores each test PASS or FAIL.

## Set up (once, on your laptop)

1. Install Python 3.9 or newer from python.org. Check with `python --version`.
2. Put the three files (`timetable_eval.py`, `calendar.json`, this README) in one folder.
3. Open a terminal in that folder and run `pip install anthropic`.
4. Create an API key in the Claude Console (console.anthropic.com) and set it:
   - Mac/Linux: `export ANTHROPIC_API_KEY="your-key"`
   - Windows (PowerShell): `$env:ANTHROPIC_API_KEY="your-key"`

## Run it

| Command | What it does |
| --- | --- |
| `python timetable_eval.py --selftest` | Checks the checker: feeds it good and deliberately broken timetables. No key needed. |
| `python timetable_eval.py --mock` | Runs all 10 tests against a built-in fake model. No key needed. |
| `python timetable_eval.py` | Runs all 10 tests against Claude. |
| `python timetable_eval.py --only 4` | Runs one test. |

Results print to the screen and are saved in `results.json`; each raw model answer is saved
in the `outputs` folder so you can open a failing one and see exactly what went wrong.

## What is checked (all in code, so results are repeatable)

- No sessions on weekends, bank holidays, closure days or half term
- Everything inside term dates and the requested date window
- Everything inside the school day
- No overlapping sessions
- Morning break, lunch and afternoon break present every school day, at the exact times
- Every lesson exactly the requested length
- The right number of lessons in each school week
- Test 10 expects no sessions at all, because the window is in the summer holiday

## The ten tests

1. Plain two weeks
2. Window contains a bank holiday Monday
3. Window spans half term and a bank holiday
4. Window starts on a Saturday
5. Two ordinary weeks, primary
6. One long lesson a week
7. Window ends on a closure day
8. Four weeks, one lesson a week
9. Window runs to the last day of term
10. Window entirely outside term

## Important: the calendar is sample data

`calendar.json` holds example term dates, bank holidays and break times. Replace them with
your local authority's real dates before drawing any conclusion about real schools.

## Be ready to explain at interview

- Why the checks are code and not another AI: they are repeatable and cheap, and a pass or
  fail can be explained rule by rule.
- Why the tests are the tricky cases (bank holidays, half term, weekend start, nothing to
  schedule) and not the obvious ones.
- What you do when a test fails: open its file in `outputs`, find the broken rule, then
  change the prompt, the checker or the test. A failure can mean the model is wrong or the
  test is wrong.
- What this does not measure yet: whether the content is right for the national curriculum
  and suitable for different ability groups. That needs a second layer (see next steps).

## Next steps

1. Add a curriculum file: for each key stage and subject, the minimum content from the
   national curriculum programmes of study on gov.uk, and check every lesson maps to it.
2. Add learning groups: each lesson carries a support, core and extension task, and the
   checker verifies all three exist.
3. Add a judge for quality (does the task suit the group?), using a second Claude call
   with a written rubric, and report it separately from the code checks.
