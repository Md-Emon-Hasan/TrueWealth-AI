"""Retrieval metrics at the retriever's configured k.

Reported: HitRate@k, Recall@k, MRR@k.

Deliberately NOT reported as a headline column: nDCG@k. It is implemented here and
kept in the JSON artifact as a diagnostic, because on this dataset it carries no
per-query information that MRR does not. With binary relevance and the gold passage at
1-indexed rank r, reciprocal rank is 1/r and nDCG is 1/log2(1+r); both are strictly
decreasing in r, so they order any two retrievals identically on a single query. Their
aggregate means differ only by that fixed transform. ``test_evals_retrieval.py`` pins
the per-query equivalence so this claim cannot silently rot.

HitRate@k and Recall@k coincide only where a case has exactly one gold chunk. This
corpus chunks a whole book, so broad concepts legitimately span many chunks and the two
numbers separate. They are therefore reported as two columns, not aliased.
"""

import math


def _safe_div(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def hit_rate_at_k(retrieved, gold, k):
    return 1.0 if set(retrieved[:k]) & set(gold) else 0.0


def recall_at_k(retrieved, gold, k):
    gold = set(gold)
    return _safe_div(len(set(retrieved[:k]) & gold), len(gold))


def reciprocal_rank_at_k(retrieved, gold, k):
    gold = set(gold)
    for position, key in enumerate(retrieved[:k], start=1):
        if key in gold:
            return 1.0 / position
    return 0.0


def ndcg_at_k(retrieved, gold, k):
    """Binary-relevance nDCG. Diagnostic only - see the module docstring."""
    gold = set(gold)
    dcg = sum(
        1.0 / math.log2(position + 1)
        for position, key in enumerate(retrieved[:k], start=1)
        if key in gold
    )
    ideal = sum(1.0 / math.log2(position + 1) for position in range(1, min(len(gold), k) + 1))
    return _safe_div(dcg, ideal)


def evaluate(results, k):
    """``results``: iterable of {id, question, retrieved: [chunk_key], gold: [chunk_key]}."""
    results = list(results)
    if not results:
        return {"n": 0, "k": k}

    per_case = []
    for r in results:
        retrieved, gold = r["retrieved"], r["gold"]
        per_case.append({
            "id": r["id"],
            "question": r["question"],
            "gold_size": len(gold),
            "hit": hit_rate_at_k(retrieved, gold, k),
            "recall": recall_at_k(retrieved, gold, k),
            "rr": reciprocal_rank_at_k(retrieved, gold, k),
            "ndcg": ndcg_at_k(retrieved, gold, k),
        })

    n = len(per_case)
    single_gold = [c for c in per_case if c["gold_size"] == 1]
    return {
        "n": n,
        "k": k,
        "hit_rate_at_k": sum(c["hit"] for c in per_case) / n,
        "recall_at_k": sum(c["recall"] for c in per_case) / n,
        "mrr_at_k": sum(c["rr"] for c in per_case) / n,
        "ndcg_at_k_diagnostic": sum(c["ndcg"] for c in per_case) / n,
        "single_gold_cases": len(single_gold),
        "misses": [
            {"id": c["id"], "question": c["question"], "gold_size": c["gold_size"]}
            for c in per_case if c["hit"] == 0.0
        ],
        "per_case": per_case,
    }
