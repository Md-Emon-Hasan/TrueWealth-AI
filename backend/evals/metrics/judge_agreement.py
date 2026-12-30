"""Judge-vs-human agreement, so judge scores can be checked instead of trusted.

Two views, because they answer different questions. Mean absolute error compares the
raw scores. Agreement and Cohen's kappa compare the accept/reject call at the threshold,
which is the decision a threshold-based metric actually drives; kappa corrects for the
agreement two raters would reach by chance, which raw agreement does not.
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
        # Both raters used one label for everything. Kappa is undefined here, and
        # returning 1.0 would claim perfect agreement that was never demonstrated.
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
