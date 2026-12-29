"""Latency and cost.

Latency uses ``time.perf_counter`` at the call site, and percentiles are computed with
nearest-rank on the sorted sample rather than interpolation, so a reported p95 is always
a latency that actually happened rather than an average of two that did not.

Warm-up runs are discarded by the caller: the first query in a process pays a one-time
SentenceTransformer load that no real user after the first ever pays, and leaving it in
inflates the mean by seconds.
"""

import math


def percentile(values, pct):
    """Nearest-rank percentile. ``pct`` in 0..100."""
    if not values:
        return None
    ordered = sorted(values)
    if pct <= 0:
        return ordered[0]
    rank = math.ceil(pct / 100.0 * len(ordered))
    return ordered[min(rank, len(ordered)) - 1]


def latency_summary(samples_ms):
    samples = [s for s in samples_ms if s is not None]
    if not samples:
        return {"n": 0}
    return {
        "n": len(samples),
        "mean_ms": sum(samples) / len(samples),
        "p50_ms": percentile(samples, 50),
        "p95_ms": percentile(samples, 95),
        "p99_ms": percentile(samples, 99),
        "min_ms": min(samples),
        "max_ms": max(samples),
    }


def cost_summary(records, pricing):
    """``records``: iterable of {model, prompt_tokens, completion_tokens}.

    ``pricing``: {model_id: {"input_per_1m": float, "output_per_1m": float}} in USD.
    A model missing from the table is counted in ``unpriced_calls`` rather than being
    silently charged at zero, because a zero would read as "free" in the report.
    """
    records = list(records)
    total_cost = 0.0
    prompt_tokens = completion_tokens = 0
    unpriced = []
    per_model = {}

    for record in records:
        model = record.get("model")
        p_tok = record.get("prompt_tokens") or 0
        c_tok = record.get("completion_tokens") or 0
        prompt_tokens += p_tok
        completion_tokens += c_tok

        rates = pricing.get(model)
        if rates is None:
            unpriced.append(model)
            continue
        cost = (p_tok / 1_000_000) * rates["input_per_1m"] + \
               (c_tok / 1_000_000) * rates["output_per_1m"]
        total_cost += cost
        bucket = per_model.setdefault(
            model, {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "usd": 0.0}
        )
        bucket["calls"] += 1
        bucket["prompt_tokens"] += p_tok
        bucket["completion_tokens"] += c_tok
        bucket["usd"] += cost

    return {
        "calls": len(records),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "total_usd": total_cost,
        "per_model": per_model,
        "unpriced_calls": sorted(set(unpriced)),
    }


def per_query_cost(cost, query_count):
    return cost["total_usd"] / query_count if query_count else 0.0
