"""Routing accuracy, per-class P/R/F1, confusion matrix, per-slice breakdown.

In this architecture the router IS the tool selector: ``route_intent`` picks the agent
with regexes, there is no LLM function call to score. So routing accuracy and what the
agent-eval literature calls Tool-Call Accuracy are the same number here, not two.
``tool_call_accuracy`` below is an explicit alias, pinned by a test, so the report can
use the industry term without implying a second independent measurement.
"""

CLASSES = ("query_llm", "market_desk_agent", "portfolio_analyst_agent")


def _safe_div(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def confusion_matrix(pairs, classes=CLASSES):
    """{expected: {predicted: count}} over (expected, predicted) pairs."""
    matrix = {e: dict.fromkeys(classes, 0) for e in classes}
    for expected, predicted in pairs:
        matrix.setdefault(expected, dict.fromkeys(classes, 0))
        matrix[expected][predicted] = matrix[expected].get(predicted, 0) + 1
    return matrix


def per_class_scores(pairs, classes=CLASSES):
    """Precision, recall, F1 and support for each routing class."""
    scores = {}
    for cls in classes:
        tp = sum(1 for e, p in pairs if e == cls and p == cls)
        fp = sum(1 for e, p in pairs if e != cls and p == cls)
        fn = sum(1 for e, p in pairs if e == cls and p != cls)
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        scores[cls] = {
            "precision": precision,
            "recall": recall,
            "f1": _safe_div(2 * precision * recall, precision + recall),
            "support": tp + fn,
        }
    return scores


def accuracy(pairs):
    return _safe_div(sum(1 for e, p in pairs if e == p), len(pairs))


def macro_f1(pairs, classes=CLASSES):
    scores = per_class_scores(pairs, classes)
    present = [c for c in classes if scores[c]["support"] > 0]
    return _safe_div(sum(scores[c]["f1"] for c in present), len(present))


def tool_call_accuracy(pairs):
    """Alias of :func:`accuracy`. See the module docstring for why they are one metric."""
    return accuracy(pairs)


def evaluate(results, classes=CLASSES):
    """``results``: iterable of {expected, predicted, slice, id, question}."""
    results = list(results)
    pairs = [(r["expected"], r["predicted"]) for r in results]

    slices = {}
    for name in sorted({r.get("slice", "unsliced") for r in results}):
        subset = [r for r in results if r.get("slice", "unsliced") == name]
        slices[name] = {
            "accuracy": accuracy([(r["expected"], r["predicted"]) for r in subset]),
            "n": len(subset),
        }

    return {
        "n": len(results),
        "accuracy": accuracy(pairs),
        "tool_call_accuracy": tool_call_accuracy(pairs),
        "macro_f1": macro_f1(pairs, classes),
        "per_class": per_class_scores(pairs, classes),
        "confusion_matrix": confusion_matrix(pairs, classes),
        "per_slice_accuracy": slices,
        "failures": [
            {"id": r["id"], "question": r["question"],
             "expected": r["expected"], "predicted": r["predicted"], "slice": r.get("slice")}
            for r in results if r["expected"] != r["predicted"]
        ],
    }
