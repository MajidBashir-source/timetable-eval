# Robustness suites report

Models: claude-opus-5-5. Runs: 1. Prompt variant: plain.

```
claude-opus-5-5
  Ambiguity handling
    ambiguous: 4 PASS, 0 PARTIAL, 0 FAIL
    control: 2 PASS, 0 PARTIAL, 0 FAIL
    Consistency across repeat runs: n/a (use --runs 2 or more)
  Everything together: speed: median 3.93s per call, slowest 4.71s, 22.7s in total | tokens: 5127 in, 2062 out | about $0.062

```

## Read this before quoting the numbers

**Ambiguity handling**
- Six cases (two controls, four ambiguous): a small test, not a benchmark. Sample data only.
- 'Asks a question' needs the action to be answer or propose and a question mark in the message, nothing more.
