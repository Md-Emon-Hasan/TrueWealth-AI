"""Agreement between the LLM judge and a human annotator.

The point of this module is to make it possible for the judge to fail. A harness that
reports faithfulness and relevancy without ever checking the judge against a human is
reporting one model's opinion as a measurement.

Two views are computed because they answer different questions:

* Mean absolute error says how far apart the two are on the continuous score.
* Agreement and Cohen's kappa at the pass threshold say whether they would make the
  same accept/reject call, which is the decision a threshold-based metric actually
  drives. Raw agreement alone flatters any pair of raters who both mostly say "pass",
  so kappa corrects for the agreement chance would produce on its own.
"""


def _safe_div(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def cohens_kappa(pairs):
    """``pairs``: iterable of (rater_a_label, rater_b_label), labels hashable."""
    pairs = list(pairs)
    total = len(pairs)
    if not total:
        return None

    observed = _safe_div(sum(1 for a, b in pairs if a == b), total)

    labels = {label for pair in pairs for label in pair}
    expected = sum(
        _safe_div(sum(1 for a, _ in pairs if a == label), total)
        * _safe_div(sum(1 for _, b in pairs if b == label), total)
        for label in labels
    )
    if expected == 1.0:
        # Both raters used a single label for everything; kappa is undefined rather
        # than perfect, and returning 1.0 here would be a lie.
        return None
    return (observed - expected) / (1.0 - expected)


def evaluate(judge_scores, human_scores, threshold=0.7):
    """``judge_scores`` / ``human_scores``: {case_id: score}. Only ids in both count."""
    shared = sorted(set(judge_scores) & set(human_scores))
    if not shared:
        return {"n": 0}

    deltas = [judge_scores[i] - human_scores[i] for i in shared]
    decisions = [(judge_scores[i] >= threshold, human_scores[i] >= threshold)
                 for i in shared]
    agreed = sum(1 for j, h in decisions if j == h)

    return {
        "n": len(shared),
        "threshold": threshold,
        "judge_mean": sum(judge_scores[i] for i in shared) / len(shared),
        "human_mean": sum(human_scores[i] for i in shared) / len(shared),
        "mean_absolute_error": sum(abs(d) for d in deltas) / len(deltas),
        "mean_signed_error": sum(deltas) / len(deltas),
        "binary_agreement": _safe_div(agreed, len(shared)),
        "cohens_kappa": cohens_kappa(decisions),
        "judge_stricter": sum(1 for j, h in decisions if not j and h),
        "judge_more_lenient": sum(1 for j, h in decisions if j and not h),
        "disagreements": [
            {"id": i, "judge": judge_scores[i], "human": human_scores[i]}
            for i in shared
            if (judge_scores[i] >= threshold) != (human_scores[i] >= threshold)
        ],
    }
