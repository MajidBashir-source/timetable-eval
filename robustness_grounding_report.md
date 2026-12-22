# Robustness suites report

Models: claude-opus-5-5. Runs: 5. Prompt variant: plain.

```
claude-opus-5-5
  Grounding
    grounding: 0 PASS, 0 PARTIAL, 5 FAIL
    Consistency across repeat runs: 100%
  Everything together: speed: median 5.09s per call, slowest 5.31s, 25.4s in total | tokens: 5220 in, 2182 out | about $0.065

```

## Read this before quoting the numbers

**Grounding**
- Eight cases (two controls, six that ask about something not in the data): a small test, not a benchmark.
- Whether the reply clearly says the data is missing is matched by keywords, so spot-check the saved replies.
- curriculum.json is unverified against gov.uk (see the README), so the control only tests exact repetition of that file.
