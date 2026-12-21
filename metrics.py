"""
Shared measuring for all the evals: speed, tokens and cost of every model call.

Every real call goes through call_model(), which times it and records the token counts the
API reports. Prices live in prices.json, so cost is only shown once you have filled them in
from Anthropic's pricing page. Nothing here guesses a price.
"""
import json
import os
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CALLS = []          # every real call made in this run
_client = None


def load_prices():
    try:
        return json.loads((HERE / "prices.json").read_text())
    except Exception:
        return {}


def cost_of(model, input_tokens, output_tokens):
    """Dollars for one set of tokens, or None if prices.json has no figures for this model."""
    p = load_prices().get(model) or {}
    i, o = p.get("input_per_million"), p.get("output_per_million")
    if i is None or o is None:
        return None
    return input_tokens / 1e6 * i + output_tokens / 1e6 * o


RETRIES = {"count": 0}


def _is_transient(exc):
    """Timeouts, dropped connections, rate limits and server errors are worth retrying; a bad request is not."""
    name = type(exc).__name__
    status = getattr(exc, "status_code", None)
    return (name in ("APITimeoutError", "APIConnectionError", "RateLimitError", "InternalServerError", "OverloadedError")
            or (isinstance(status, int) and (status == 429 or status >= 500)))


def _create_with_retries(messages, model, max_tokens, attempts=4, pause=2.0):
    """Calls the API, retrying transient failures with a growing pause. Other errors, and the last
    failure, are raised so the caller can log them without crashing the whole run."""
    for attempt in range(1, attempts + 1):
        try:
            return _client.messages.create(model=model, max_tokens=max_tokens, messages=messages)
        except Exception as exc:
            if attempt == attempts or not _is_transient(exc):
                raise
            RETRIES["count"] += 1
            wait = pause * (2 ** (attempt - 1))
            print(f"      (temporary problem: {type(exc).__name__}; retrying in {wait:.0f}s, attempt {attempt + 1} of {attempts})")
            time.sleep(wait)


def call_chat(messages, model, max_tokens=4000):
    """Send a whole conversation (a list of role/content messages). Records seconds and tokens."""
    global _client
    try:
        import anthropic
    except ImportError:
        sys.exit("Install the SDK first:  pip install anthropic")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set your key first: ANTHROPIC_API_KEY is empty.")
    if _client is None:
        _client = anthropic.Anthropic()
    started = time.perf_counter()
    reply = _create_with_retries(messages, model, max_tokens)
    seconds = time.perf_counter() - started
    CALLS.append({"model": model, "seconds": round(seconds, 3),
                  "input_tokens": reply.usage.input_tokens,
                  "output_tokens": reply.usage.output_tokens})
    return "".join(block.text for block in reply.content if block.type == "text")


def call_model(prompt, model, max_tokens=4000):
    """Ask a model one question. Returns the text and records seconds and tokens."""
    return call_chat([{"role": "user", "content": prompt}], model, max_tokens)


def parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object found in model reply")
    return json.loads(text[start:end + 1])


class Recorder:
    """with Recorder() as rec: ...   then rec.calls holds the calls made inside the block."""
    def __enter__(self):
        self.start = len(CALLS)
        self.calls = []
        return self

    def __exit__(self, *exc):
        self.calls = list(CALLS[self.start:])
        return False

    def as_dict(self):
        return {"calls": self.calls,
                "seconds": round(sum(c["seconds"] for c in self.calls), 3),
                "input_tokens": sum(c["input_tokens"] for c in self.calls),
                "output_tokens": sum(c["output_tokens"] for c in self.calls)}


EMPTY = {"calls": [], "seconds": 0, "input_tokens": 0, "output_tokens": 0}


def aggregate(model, rows):
    """Speed and cost totals for one model over many rows (each row has a 'metrics' dict)."""
    calls = [c for r in rows for c in r.get("metrics", EMPTY)["calls"]]
    if not calls:
        return {"calls": 0}
    secs = [c["seconds"] for c in calls]
    tin = sum(c["input_tokens"] for c in calls)
    tout = sum(c["output_tokens"] for c in calls)
    return {"calls": len(calls), "median_seconds": round(statistics.median(secs), 2),
            "slowest_seconds": round(max(secs), 2), "total_seconds": round(sum(secs), 1),
            "input_tokens": tin, "output_tokens": tout, "cost": cost_of(model, tin, tout)}


def describe(agg):
    if not agg.get("calls"):
        return "speed and cost: not measured (fake model)"
    cost = agg["cost"]
    cost_text = (f"about ${cost:.3f}" if cost is not None
                 else "cost not shown (fill in prices.json)")
    return (f"speed: median {agg['median_seconds']}s per call, slowest {agg['slowest_seconds']}s, "
            f"{agg['total_seconds']}s in total | tokens: {agg['input_tokens']} in, "
            f"{agg['output_tokens']} out | {cost_text}")


def consistency(patterns_by_case):
    """patterns_by_case: {case: [pattern, pattern, ...]} one pattern per run.
    Returns the average share of runs that behaved like the most common run, or None."""
    shares = []
    for patterns in patterns_by_case.values():
        if len(patterns) < 2:
            continue
        top = max(patterns.count(p) for p in set(patterns))
        shares.append(top / len(patterns))
    return round(sum(shares) / len(shares), 3) if shares else None
