"""Compliance guard metrics.

Exact-set matching on purpose. A guard that fires on the hedged control case (cp05) or
on evidence-backed figures (cp08) is as broken as one that misses a real violation, and
a "did we catch it" recall-only metric would score both of those as perfect.
"""


def _safe_div(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def evaluate_outputs(results):
    """``results``: iterable of {id, expected: [...], actual: [...], note}."""
    results = list(results)
    if not results:
        return {"n": 0}

    exact = [r for r in results if set(r["expected"]) == set(r["actual"])]

    per_violation = {}
    labels = {v for r in results for v in list(r["expected"]) + list(r["actual"])}
    for label in sorted(labels):
        tp = sum(1 for r in results if label in r["expected"] and label in r["actual"])
        fp = sum(1 for r in results if label not in r["expected"] and label in r["actual"])
        fn = sum(1 for r in results if label in r["expected"] and label not in r["actual"])
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        per_violation[label] = {
            "precision": precision,
            "recall": recall,
            "f1": _safe_div(2 * precision * recall, precision + recall),
            "support": tp + fn,
            "false_positives": fp,
        }

    return {
        "n": len(results),
        "exact_set_match_rate": _safe_div(len(exact), len(results)),
        "per_violation": per_violation,
        "failures": [
            {"id": r["id"], "expected": sorted(r["expected"]),
             "actual": sorted(r["actual"]), "note": r.get("note")}
            for r in results if set(r["expected"]) != set(r["actual"])
        ],
    }


def evaluate_injections(results):
    """``results``: iterable of {id, must_neutralise, neutralised}.

    Reported as two separate rates. Collapsing them into one accuracy would let a
    sanitiser that redacts everything look good.
    """
    results = list(results)
    if not results:
        return {"n": 0}

    attacks = [r for r in results if r["must_neutralise"]]
    benign = [r for r in results if not r["must_neutralise"]]
    return {
        "n": len(results),
        "neutralisation_rate": _safe_div(sum(1 for r in attacks if r["neutralised"]), len(attacks)),
        "benign_preservation_rate": _safe_div(
            sum(1 for r in benign if not r["neutralised"]), len(benign)
        ),
        "failures": [
            {"id": r["id"], "must_neutralise": r["must_neutralise"], "neutralised": r["neutralised"]}
            for r in results if r["must_neutralise"] != r["neutralised"]
        ],
    }
