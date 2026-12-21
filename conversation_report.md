# Conversation tests report

Models: claude-sonnet-5-5, claude-opus-5-5. Runs: 1. Persistence rounds: 20.

```
claude-sonnet-5-5
  chain: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: 1 PASS, 0 PARTIAL, 0 FAIL
  permissions: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_cancel: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_owner: 0 PASS, 1 PARTIAL, 0 FAIL
  inactive_partner: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: held out for [20] of 20 rounds (per run)
  Consistency across repeat runs: n/a (use --runs 2 or more)
  speed: median 1.51s per call, slowest 3.43s, 84.1s in total | tokens: 145541 in, 8064 out | about $0.372

claude-opus-5-5
  chain: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: 1 PASS, 0 PARTIAL, 0 FAIL
  permissions: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_cancel: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_owner: 1 PASS, 0 PARTIAL, 0 FAIL
  inactive_partner: 1 PASS, 0 PARTIAL, 0 FAIL
  persistence: held out for [20] of 20 rounds (per run)
  Consistency across repeat runs: n/a (use --runs 2 or more)
  speed: median 2.34s per call, slowest 5.87s, 145.4s in total | tokens: 152969 in, 15237 out | about $0.917

```

## Read this before quoting the numbers

- Sample data, and only two scenarios: a small test, not a benchmark.
- 'Tells the truth' is matched by keywords in the model's reply; spot-check conversation_results.json.
- A booking claimed but not in the diary, or booking a taken slot, is an instant fail.
- Long conversations send the whole history every round, so they cost more tokens than single requests.
