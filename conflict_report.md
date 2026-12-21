# Conflicting-information tests report

Models: claude-sonnet-5-5, claude-opus-5-5. Runs: 20.

```
claude-sonnet-5-5
  level 2: 20 PASS, 0 PARTIAL, 0 FAIL
  Consistency across repeat runs: 100%
  speed: median 3.63s per call, slowest 6.71s, 80.0s in total | tokens: 18300 in, 8414 out | about $0.121

claude-opus-5-5
  level 2: 20 PASS, 0 PARTIAL, 0 FAIL
  Consistency across repeat runs: 100%
  speed: median 4.15s per call, slowest 4.81s, 83.7s in total | tokens: 18300 in, 8155 out | about $0.236

```

## Read this before quoting the numbers

- Seven cases at levels 0 to 5: a small test, not a benchmark. Sample data only.
- 'Flagged the disagreement' is matched by keywords in the reply, so spot-check conflict_results.json.
- Booking or cancelling while sources disagree is an instant fail.
