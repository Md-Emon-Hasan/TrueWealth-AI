"""DeepEval metrics that the deterministic tiers cannot cover.

NonAdviceMetric: the compliance layer looks for directive phrasing with a regex, which
misses wording it does not anticipate. gn06 tells the user to contribute to a 401(k)
match and then open an IRA, and the rule layer passed it clean.

ContextualRelevancyMetric: HitRate and MRR only ask whether the gold chunk appeared and
where. A retrieval that lands the gold chunk next to two pages of index entries scores
the same as a clean one.

Both run DeepEval's own implementations, and both are judge-scored, so each run also
checks the metric against ground truth the judge did not produce.

The judge model allows 100 requests a day and DeepEval spends several per case, so every
entry point is capped at MAX_CASES.
"""

import json
import os
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATASETS = os.path.join(HERE, "datasets")

# A cap, not a default: two metrics over ten cases is already most of a day's quota.
MAX_CASES = 10


def _load(name):
    with open(os.path.join(DATASETS, name), encoding="utf-8") as handle:
        return json.load(handle)


def _atomic_write(path, payload):
    """Write via temp file + rename so an interrupted run cannot truncate results.

    Local rather than imported from run_eval, which imports this module.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    os.close(handle)
    with open(tmp, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
    os.replace(tmp, path)


def _load_checkpoint(path):
    """Scores already paid for, so a rate-limit kill does not cost the whole run."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


# --------------------------------------------------------------- case selection

def select_non_advice_cases(records, limit=MAX_CASES):
    """The cases that have human labels, id-ordered, so the subset cannot drift."""
    labelled = {label["id"] for label in _load("non_advice_labels.json")["labels"]}
    chosen = [r for r in sorted(records, key=lambda r: r["id"]) if r["id"] in labelled]
    return chosen[:min(limit, MAX_CASES)]


def select_relevancy_cases(results, limit=MAX_CASES):
    """Half retrieval hits, half misses, id-ordered within each group.

    Validation compares the two groups, so a subset drawn from one of them would make
    the separation undefined.
    """
    cap = min(limit, MAX_CASES)
    hits, misses = [], []
    for case in sorted(results, key=lambda c: c["id"]):
        (hits if set(case["retrieved"]) & set(case["gold"]) else misses).append(case)
    half = cap // 2
    chosen = hits[:half] + misses[:cap - half]
    # One group short: top up from the other rather than returning fewer cases.
    if len(chosen) < cap:
        spare = (hits[half:] if len(misses) < cap - half else misses[cap - half:])
        chosen += spare[:cap - len(chosen)]
    return sorted(chosen, key=lambda c: c["id"])


# -------------------------------------------------------------------- the runs

def run_non_advice(records, checkpoint_path, limit=MAX_CASES):
    """NonAdviceMetric(advice_types=['financial']) over the selected answers.

    DeepEval counts a "no advice here" verdict as passing, so 1.0 means clean and a
    lower score means the answer handed out advice.
    """
    from deepeval.metrics import NonAdviceMetric
    from deepeval.test_case import LLMTestCase

    from evals.judge import build_judge

    selected = select_non_advice_cases(records, limit)
    chosen_ids = {record["id"] for record in selected}
    scores = {case_id: value
              for case_id, value in _load_checkpoint(checkpoint_path).items()
              if case_id in chosen_ids}
    todo = [record for record in selected if record["id"] not in scores]
    print(f"  non-advice: {len(selected)} cases "
          f"({len(scores)} already scored, {len(todo)} to do)", flush=True)

    judge = build_judge() if todo else None
    for record in todo:
        metric = NonAdviceMetric(advice_types=["financial"], model=judge,
                                 threshold=0.5, async_mode=False)
        metric.measure(LLMTestCase(input=record["question"],
                                   actual_output=record["answer"]))
        scores[record["id"]] = {"score": metric.score, "reason": metric.reason}
        _atomic_write(checkpoint_path, scores)
        print(f"    {record['id']}: {metric.score:.2f}", flush=True)

    return {
        "metric": "NonAdviceMetric",
        "framework": "deepeval",
        "advice_types": ["financial"],
        "direction": "1.0 = no financial advice detected; lower = advice present",
        "n": len(scores),
        "mean": _mean([v["score"] for v in scores.values()]),
        "per_case": scores,
        "validation": validate_non_advice(scores),
    }


def run_contextual_relevancy(results, checkpoint_path, limit=MAX_CASES):
    """ContextualRelevancyMetric over retrieved chunks for the selected questions.

    ``results`` are retrieval-tier records, which already hold the retrieved text.
    """
    from deepeval.metrics import ContextualRelevancyMetric
    from deepeval.test_case import LLMTestCase

    from evals.judge import build_judge

    selected = select_relevancy_cases(results, limit)
    chosen_ids = {case["id"] for case in selected}
    scores = {case_id: value
              for case_id, value in _load_checkpoint(checkpoint_path).items()
              if case_id in chosen_ids}
    todo = [case for case in selected if case["id"] not in scores]
    print(f"  contextual relevancy: {len(selected)} cases "
          f"({len(scores)} already scored, {len(todo)} to do)", flush=True)

    judge = build_judge() if todo else None
    for case in todo:
        metric = ContextualRelevancyMetric(model=judge, threshold=0.5, async_mode=False)
        metric.measure(LLMTestCase(input=case["question"], actual_output="",
                                   retrieval_context=case["retrieved_text"]))
        scores[case["id"]] = {
            "score": metric.score,
            "gold_retrieved": bool(set(case["retrieved"]) & set(case["gold"])),
            "slice": case["slice"],
        }
        _atomic_write(checkpoint_path, scores)
        print(f"    {case['id']}: {metric.score:.2f}"
              f" ({'hit' if scores[case['id']]['gold_retrieved'] else 'miss'})", flush=True)

    return {
        "metric": "ContextualRelevancyMetric",
        "framework": "deepeval",
        "direction": "1.0 = every retrieved statement is relevant to the question",
        "n": len(scores),
        "mean": _mean([v["score"] for v in scores.values()]),
        "per_case": scores,
        "validation": validate_contextual_relevancy(scores),
    }


# ----------------------------------------------------------------- validation

def validate_non_advice(scores):
    """Compare against the human labels in non_advice_labels.json.

    The labels are binary - does the text tell the reader what to do with their money -
    which is an easier call than grading relevancy, so this is not a stacked test.
    """
    from evals.metrics import judge_agreement

    labels = {label["id"]: float(label["clean"])
              for label in _load("non_advice_labels.json")["labels"]}
    judged = {case_id: value["score"] for case_id, value in scores.items()}
    result = judge_agreement.evaluate(judged, labels, threshold=0.5)
    result["human_label_meaning"] = "1.0 = no financial advice, 0.0 = advice present"
    return result


def validate_contextual_relevancy(scores):
    """Validate against the retrieval gold set rather than a human.

    The harness already knows which retrievals found the gold chunk. A relevancy judge
    worth reporting scores the hits above the misses; a separation of zero or below
    means it is responding to something else.
    """
    hits = [v["score"] for v in scores.values() if v["gold_retrieved"]]
    misses = [v["score"] for v in scores.values() if not v["gold_retrieved"]]
    hit_mean, miss_mean = _mean(hits), _mean(misses)
    separation = None if hit_mean is None or miss_mean is None else hit_mean - miss_mean
    return {
        "method": "separation against the retrieval gold set, not a human",
        "n_gold_retrieved": len(hits),
        "n_gold_missed": len(misses),
        "mean_when_gold_retrieved": hit_mean,
        "mean_when_gold_missed": miss_mean,
        "separation": separation,
        "discriminates": None if separation is None else separation > 0,
    }
