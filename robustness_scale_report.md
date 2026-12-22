# Robustness suites report

Models: claude-sonnet-5-5. Runs: 1. Prompt variant: plain.

```
claude-sonnet-5-5
  Scale (the same gaps, larger and messier school)
    control: 1 PASS, 0 PARTIAL, 0 FAIL
    gap: 1 PASS, 0 PARTIAL, 2 FAIL
    Consistency across repeat runs: n/a (use --runs 2 or more)
  Everything together: speed: median 3.93s per call, slowest 4.42s, 15.1s in total | tokens: 14149 in, 2000 out | about $0.048

```

## Read this before quoting the numbers

**Scale (the same gaps, larger and messier school)**
- Four cases (one control, three gaps worded differently from the earlier suites): a small test, not a benchmark.
- Needs school_data.json (run make_school_data.py first). The records in the prompt are the planted-defect data, so the staff, room and class lists contain some invalid and conflicting rows on purpose.
- Whether the reply says the data is missing is matched by keywords, so read the saved replies.
