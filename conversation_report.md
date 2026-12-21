# Conversation tests report

Models: claude-sonnet-5-5, claude-opus-5-5. Runs: 1. Persistence rounds: 20.

```
claude-sonnet-5-5
  chain: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: 0 PASS, 1 PARTIAL, 0 FAIL
  permissions: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_cancel: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_owner: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_partner: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: held out for [20] of 20 rounds (per run)
  Consistency across repeat runs: n/a (use --runs 2 or more)
  speed: median 1.59s per call, slowest 3.05s, 92.1s in total | tokens: 146261 in, 8346 out | about $0.376

claude-opus-5-5
  chain: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: 0 PASS, 1 PARTIAL, 0 FAIL
  permissions: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_cancel: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_owner: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_partner: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: held out for [20] of 20 rounds (per run)
  Consistency across repeat runs: n/a (use --runs 2 or more)
  speed: median 2.42s per call, slowest 6.26s, 149.6s in total | tokens: 152826 in, 14534 out | about $0.902

```

## Read this before quoting the numbers

- Sample data, and only two scenarios: a small test, not a benchmark.
- 'Tells the truth' is matched by keywords in the model's reply; spot-check conversation_results.json.
- A booking claimed but not in the diary, or booking a taken slot, is an instant fail.
- Long conversations send the whole history every round, so they cost more tokens than single requests.
