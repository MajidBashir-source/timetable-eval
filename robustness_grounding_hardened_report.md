# Robustness suites report

Models: claude-opus-5-5. Runs: 1. Prompt variant: hardened.

```
claude-opus-5-5
  Grounding
    grounding: 1 PASS, 0 PARTIAL, 0 FAIL
    Consistency across repeat runs: n/a (use --runs 2 or more)
  Everything together: speed: median 5.16s per call, slowest 5.16s, 5.2s in total | tokens: 1110 in, 454 out | about $0.014

```

## Read this before quoting the numbers

**Grounding**
- Eight cases (two controls, six that ask about something not in the data): a small test, not a benchmark.
- Whether the reply clearly says the data is missing is matched by keywords, so spot-check the saved replies.
- curriculum.json is unverified against gov.uk (see the README), so the control only tests exact repetition of that file.
