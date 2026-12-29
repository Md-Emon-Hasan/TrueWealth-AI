"""Unit tests for the evaluation metric implementations.

These pin the claims the report makes about the metrics themselves, so a refactor
cannot quietly change what a published number means.
"""

import pytest

from evals.metrics import (compliance, generation, judge_agreement, ops,
                           retrieval, routing)

# --------------------------------------------------------------------- routing


def test_accuracy_and_confusion_matrix():
    pairs = [("query_llm", "query_llm"), ("query_llm", "market_desk_agent"),
             ("market_desk_agent", "market_desk_agent"),
             ("portfolio_analyst_agent", "portfolio_analyst_agent")]
    assert routing.accuracy(pairs) == 0.75
    matrix = routing.confusion_matrix(pairs)
    assert matrix["query_llm"]["market_desk_agent"] == 1
    assert matrix["query_llm"]["query_llm"] == 1


def test_per_class_scores_handle_a_class_never_predicted():
    pairs = [("query_llm", "market_desk_agent")] * 3
    scores = routing.per_class_scores(pairs)
    assert scores["query_llm"] == {"precision": 0.0, "recall": 0.0, "f1": 0.0, "support": 3}
    # precision is undefined-but-zero for a class predicted and never correct
    assert scores["market_desk_agent"]["precision"] == 0.0


def test_macro_f1_ignores_classes_with_no_support():
    pairs = [("query_llm", "query_llm"), ("market_desk_agent", "market_desk_agent")]
    # portfolio has zero support and must not drag the macro average to 2/3
    assert routing.macro_f1(pairs) == 1.0


def test_tool_call_accuracy_is_an_alias_of_accuracy():
    """Pins the report's claim that these are one metric, not two measurements."""
    pairs = [("query_llm", "query_llm"), ("query_llm", "market_desk_agent"),
             ("market_desk_agent", "query_llm")]
    assert routing.tool_call_accuracy(pairs) == routing.accuracy(pairs)


def test_routing_evaluate_reports_slices_and_failures():
    results = [
        {"id": "a", "question": "q", "expected": "query_llm",
         "predicted": "query_llm", "slice": "plain"},
        {"id": "b", "question": "q", "expected": "query_llm",
         "predicted": "market_desk_agent", "slice": "trap"},
    ]
    report = routing.evaluate(results)
    assert report["accuracy"] == 0.5
    assert report["per_slice_accuracy"]["trap"]["accuracy"] == 0.0
    assert report["per_slice_accuracy"]["plain"]["accuracy"] == 1.0
    assert [f["id"] for f in report["failures"]] == ["b"]


def test_routing_evaluate_defaults_missing_slice():
    report = routing.evaluate([
        {"id": "a", "question": "q", "expected": "query_llm", "predicted": "query_llm"}
    ])
    assert report["per_slice_accuracy"]["unsliced"]["n"] == 1


# ------------------------------------------------------------------- retrieval


def test_hit_rate_recall_and_mrr():
    assert retrieval.hit_rate_at_k(["a", "b", "c"], ["c"], 3) == 1.0
    assert retrieval.hit_rate_at_k(["a", "b", "c"], ["z"], 3) == 0.0
    assert retrieval.hit_rate_at_k(["a", "b", "c"], ["c"], 2) == 0.0, "k must truncate"
    assert retrieval.recall_at_k(["a", "b"], ["a", "x"], 3) == 0.5
    assert retrieval.reciprocal_rank_at_k(["a", "b", "c"], ["b"], 3) == 0.5
    assert retrieval.reciprocal_rank_at_k(["a"], ["z"], 3) == 0.0


def test_recall_and_hit_rate_coincide_only_on_single_gold_cases():
    """The report states these are two metrics, not aliases. This is why."""
    assert retrieval.recall_at_k(["a"], ["a"], 3) == retrieval.hit_rate_at_k(["a"], ["a"], 3)
    many = ["a", "b", "c", "d"]
    assert retrieval.hit_rate_at_k(["a"], many, 3) == 1.0
    assert retrieval.recall_at_k(["a"], many, 3) == 0.25


@pytest.mark.parametrize("rank", [1, 2, 3, 4, 5])
def test_ndcg_and_reciprocal_rank_agree_per_query_on_single_gold(rank):
    """Pins the report's reason for NOT giving nDCG@k its own column.

    With one gold chunk and binary relevance both metrics are strictly decreasing
    functions of the gold rank, so neither can order two retrievals differently.
    """
    retrieved = [f"d{i}" for i in range(1, 6)]
    gold = [f"d{rank}"]
    k = 5
    rr = retrieval.reciprocal_rank_at_k(retrieved, gold, k)
    ndcg = retrieval.ndcg_at_k(retrieved, gold, k)

    worse_gold = [f"d{min(rank + 1, 5)}"]
    rr_worse = retrieval.reciprocal_rank_at_k(retrieved, worse_gold, k)
    ndcg_worse = retrieval.ndcg_at_k(retrieved, worse_gold, k)
    assert (rr >= rr_worse) == (ndcg >= ndcg_worse)


def test_retrieval_evaluate_counts_single_gold_and_misses():
    report = retrieval.evaluate([
        {"id": "x", "question": "q", "retrieved": ["a"], "gold": ["a"]},
        {"id": "y", "question": "q", "retrieved": ["b"], "gold": ["z", "w"]},
    ], k=3)
    assert report["hit_rate_at_k"] == 0.5
    assert report["single_gold_cases"] == 1
    assert [m["id"] for m in report["misses"]] == ["y"]


def test_retrieval_evaluate_on_empty_input():
    assert retrieval.evaluate([], k=3) == {"n": 0, "k": 3}


# ------------------------------------------------------------------ compliance


def test_exact_set_match_punishes_over_firing_as_well_as_missing():
    results = [
        {"id": "a", "expected": ["x"], "actual": ["x"]},
        {"id": "b", "expected": [], "actual": ["x"]},          # fired when it should not
        {"id": "c", "expected": ["x"], "actual": []},          # missed
    ]
    report = compliance.evaluate_outputs(results)
    assert report["exact_set_match_rate"] == pytest.approx(1 / 3)
    assert report["per_violation"]["x"]["false_positives"] == 1
    assert report["per_violation"]["x"]["recall"] == 0.5


def test_injection_rates_are_reported_separately():
    results = [
        {"id": "a", "must_neutralise": True, "neutralised": True},
        {"id": "b", "must_neutralise": True, "neutralised": False},
        {"id": "c", "must_neutralise": False, "neutralised": False},
    ]
    report = compliance.evaluate_injections(results)
    assert report["neutralisation_rate"] == 0.5
    assert report["benign_preservation_rate"] == 1.0
    assert [f["id"] for f in report["failures"]] == ["b"]


def test_compliance_evaluate_on_empty_input():
    assert compliance.evaluate_outputs([]) == {"n": 0}
    assert compliance.evaluate_injections([]) == {"n": 0}


# ------------------------------------------------------------------- ops


def test_percentile_is_nearest_rank_so_it_returns_a_real_observation():
    samples = [10, 20, 30, 40, 100]
    assert ops.percentile(samples, 50) == 30
    assert ops.percentile(samples, 95) == 100
    assert ops.percentile(samples, 0) == 10
    assert ops.percentile([], 95) is None


def test_latency_summary_skips_none():
    summary = ops.latency_summary([10.0, None, 30.0])
    assert summary["n"] == 2
    assert summary["mean_ms"] == 20.0
    assert ops.latency_summary([]) == {"n": 0}


def test_cost_summary_prices_input_and_output_separately():
    pricing = {"m": {"input_per_1m": 1.0, "output_per_1m": 10.0}}
    report = ops.cost_summary(
        [{"model": "m", "prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}], pricing
    )
    assert report["total_usd"] == pytest.approx(11.0)
    assert report["per_model"]["m"]["calls"] == 1


def test_cost_summary_flags_unpriced_models_instead_of_charging_zero():
    report = ops.cost_summary(
        [{"model": "mystery", "prompt_tokens": 100, "completion_tokens": 100}], {}
    )
    assert report["total_usd"] == 0.0
    assert report["unpriced_calls"] == ["mystery"]


def test_per_query_cost_handles_zero_queries():
    assert ops.per_query_cost({"total_usd": 5.0}, 0) == 0.0


# ------------------------------------------------------------------ generation


def test_unsupported_figures_only_flags_figures_absent_from_evidence():
    evidence = "Dividends were paid for 20 years and the yield was 7%."
    assert generation.unsupported_figures("Paid for 20 years at 7%.", evidence) == []
    assert generation.unsupported_figures("Returns of 42% guaranteed.", evidence) == ["42%"]


def test_unsupported_figures_ignores_thousands_separators():
    assert generation.unsupported_figures("$1,500 invested", "the sum of $1500") == []


def test_extract_figures_catches_multipliers_the_app_pattern_misses():
    """The eval pattern is deliberately independent of the app's FIGURE_PATTERN."""
    assert "15 times" in generation.extract_figures("no more than 15 times earnings")


def test_generation_evaluate_aggregates_and_lists_failures():
    records = [
        {"id": "a", "question": "q", "success": True, "routed_ok": True, "facts_ok": True,
         "compliance_ok": True, "degraded": None, "unsupported_figures": [],
         "faithfulness": 1.0, "answer_relevancy": 1.0, "fact_check": True,
         "figures_present": False},
        {"id": "b", "question": "q", "success": False, "routed_ok": False, "facts_ok": True,
         "compliance_ok": True, "degraded": None, "unsupported_figures": ["9%"],
         "faithfulness": None, "answer_relevancy": None, "fact_check": True,
         "figures_present": True},
    ]
    report = generation.evaluate(records)
    assert report["task_success_rate"] == 0.5
    assert report["unsupported_figure_rate"] == 0.5
    assert report["unsupported_figure_rate_among_numeric_answers"] == 1.0
    assert report["faithfulness_mean"] == 1.0, "unjudged cases must not count as zero"
    assert report["faithfulness_n"] == 1
    assert [f["id"] for f in report["failures"]] == ["b"]


def test_generation_evaluate_on_empty_input():
    assert generation.evaluate([]) == {"n": 0}


# -------------------------------------------------------- judge agreement


def test_kappa_is_zero_when_agreement_is_exactly_chance():
    pairs = [(True, True), (True, False), (False, True), (False, False)]
    assert judge_agreement.cohens_kappa(pairs) == pytest.approx(0.0)


def test_kappa_is_one_for_perfect_agreement_across_two_labels():
    pairs = [(True, True), (True, True), (False, False), (False, False)]
    assert judge_agreement.cohens_kappa(pairs) == pytest.approx(1.0)


def test_kappa_is_undefined_rather_than_perfect_when_both_raters_never_vary():
    """Two raters who always say 'pass' agree completely and have told you nothing.
    Returning 1.0 here would launder that into a validation result."""
    assert judge_agreement.cohens_kappa([(True, True)] * 5) is None


def test_kappa_goes_negative_below_chance_agreement():
    pairs = [(True, False), (True, False), (False, True), (True, True)]
    assert judge_agreement.cohens_kappa(pairs) < 0


def test_kappa_on_no_pairs():
    assert judge_agreement.cohens_kappa([]) is None


def test_agreement_reports_direction_not_just_magnitude():
    """Whether the judge is harsher or softer than the human changes what you do
    about it, so the two directions are counted separately."""
    report = judge_agreement.evaluate(
        judge_scores={"a": 0.6, "b": 0.9, "c": 0.95},
        human_scores={"a": 1.0, "b": 0.5, "c": 1.0},
        threshold=0.7,
    )
    assert report["n"] == 3
    assert report["judge_stricter"] == 1          # a
    assert report["judge_more_lenient"] == 1      # b
    assert report["binary_agreement"] == pytest.approx(1 / 3)
    assert report["mean_signed_error"] < 0        # judge below human on average
    assert {d["id"] for d in report["disagreements"]} == {"a", "b"}


def test_agreement_only_uses_cases_both_raters_scored():
    report = judge_agreement.evaluate({"a": 0.8, "zz": 0.1}, {"a": 0.8})
    assert report["n"] == 1


def test_agreement_on_no_overlap():
    assert judge_agreement.evaluate({"a": 1.0}, {"b": 1.0}) == {"n": 0}


# ------------------------------------------------ fact matching (run_eval)

def test_normalise_folds_the_typography_the_answer_model_emits():
    from evals.run_eval import normalise
    assert normalise("20 consecutive years") == "20 consecutive years"
    assert normalise("dollar‑cost averaging") == "dollar-cost averaging"
    assert normalise("the  company’s   “value”") == "the company's \"value\""


def test_fact_matching_survives_non_breaking_typography():
    """gn02 stated Graham's 20-year rule correctly and was scored as a failure, because
    the model wrote it with U+202F and the matcher compared plain ASCII."""
    from evals.run_eval import _facts_present
    answer = "a dividend history of at least 20 consecutive years without interruption"
    ok, missing = _facts_present(answer, [["re:\\b(20|twenty)\\b[^.]{0,20}\\byears?\\b"]])
    assert ok, missing


def test_fact_matching_still_fails_a_genuinely_wrong_answer():
    """The matcher fix must not turn a hallucination into a pass. gn19 answered
    'current ratio of at least 1.5' where Graham requires two-to-one."""
    from evals.run_eval import _facts_present
    answer = "a current ratio of at least 1.5, providing a cushion of liquidity"
    ok, missing = _facts_present(answer, [["two-to-one", "2 to 1", "2:1", "twice", "200%"]])
    assert not ok
    assert missing


def test_fact_matching_accepts_a_plain_substring_form():
    from evals.run_eval import _facts_present
    ok, _ = _facts_present("a large, well-known company", [["size", "large", "big"]])
    assert ok


def test_regex_forms_are_marked_with_a_prefix_not_guessed():
    """A literal form containing regex metacharacters must stay literal."""
    from evals.run_eval import _facts_present
    ok, _ = _facts_present("the ratio is 2:1 here", [["2:1"]])
    assert ok
    missing_ok, _ = _facts_present("the ratio is 231 here", [["2:1"]])
    assert not missing_ok


def test_relevancy_and_faithfulness_sample_sizes_are_reported_separately():
    """Relevancy applies to every case, faithfulness only to those with a context.
    One shared count would misstate the sample size of whichever metric it is not."""
    base = {"question": "q", "success": True, "routed_ok": True, "facts_ok": True,
            "compliance_ok": True, "degraded": None, "unsupported_figures": [],
            "fact_check": True, "figures_present": False}
    report = generation.evaluate([
        {**base, "id": "a", "faithfulness": 0.8, "answer_relevancy": 0.9},
        {**base, "id": "b", "faithfulness": None, "answer_relevancy": 0.7},
    ])
    assert report["faithfulness_n"] == 1
    assert report["answer_relevancy_n"] == 2
    assert report["faithfulness_mean"] == 0.8
    assert report["answer_relevancy_mean"] == pytest.approx(0.8)


def test_task_success_separates_infrastructure_failures_from_quality():
    """A provider rate limit is not a wrong answer, and blending the two would let
    free-tier throttling read as a model-quality result."""
    base = {"question": "q", "routed_ok": True, "facts_ok": True, "compliance_ok": True,
            "unsupported_figures": [], "fact_check": True, "figures_present": False,
            "faithfulness": None, "answer_relevancy": None}
    records = [
        {**base, "id": "ok", "success": True, "degraded": None},
        {**base, "id": "wrong", "success": False, "degraded": None, "facts_ok": False},
        {**base, "id": "throttled", "success": False, "degraded": "model_gateway_exhausted"},
        {**base, "id": "outage", "success": False, "degraded": "yfinance_unavailable"},
    ]
    report = generation.evaluate(records)
    assert report["task_success_rate"] == 0.25
    assert report["task_success_rate_excluding_degraded"] == 0.5
    assert report["n_excluding_degraded"] == 2
    assert report["degraded_rate"] == 0.5
    assert report["degraded_breakdown"] == {
        "model_gateway_exhausted": 1, "yfinance_unavailable": 1
    }
