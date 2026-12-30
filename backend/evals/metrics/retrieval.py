"""HitRate@k, Recall@k and MRR@k at the retriever's configured k.

nDCG@k is computed but kept out of the headline table. With binary relevance and the
gold passage at 1-indexed rank r, reciprocal rank is 1/r and nDCG is 1/log2(1+r). Both
decrease strictly in r, so they order any two retrievals the same way on a query and
their means differ only by that transform. A test pins the per-query equivalence.

HitRate@k and Recall@k are not aliases: they coincide only when a case has one gold
chunk, and this corpus chunks a whole book, so broad concepts span several.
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
