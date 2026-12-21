# Pairwise tests report

Models: claude-sonnet-5-5, claude-opus-5-5. Runs: 3. Requests per run: 18 (of 108 possible combinations).

```
claude-sonnet-5-5
  pairwise set: 3 PASS, 0 PARTIAL, 0 FAIL; average share right 100%
  Consistency across repeat runs: 100%
  speed: median 2.9s per call, slowest 6.14s, 166.7s in total | tokens: 50244 in, 15276 out | about $0.253

claude-opus-5-5
  pairwise set: 3 PASS, 0 PARTIAL, 0 FAIL; average share right 100%
  Consistency across repeat runs: 100%
  speed: median 4.02s per call, slowest 6.3s, 223.6s in total | tokens: 50244 in, 21555 out | about $0.632

```

## Failing requests

## Read this before quoting the numbers

- Every pair of values appears at least once, but pairwise testing does not cover every combination.
- Sample data only; one request per combination, so use --runs for consistency.
