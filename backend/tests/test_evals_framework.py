"""Framework tier and metric provenance table.

No network. These cover what a run costs and what a framework name is allowed to claim.
"""

import json
import os

import pytest

from evals import framework
from evals.metrics import generation, registry

# ------------------------------------------------------------------ provenance


def test_every_registry_entry_declares_a_recognised_kind():
    for metric, entry in registry.REGISTRY.items():
        assert entry["kind"] in {"same", "deterministic_variant", "custom"}, metric
        assert entry["note"].strip(), metric


def test_same_means_a_framework_implementation_is_actually_named():
    """An entry marked `same` with no framework name claims equivalence to nothing."""
    for metric, entry in registry.REGISTRY.items():
        if entry["kind"] == "same":
            assert entry["deepeval"] or entry["ragas"], metric


def test_deterministic_variants_are_not_passed_off_as_the_framework_metric():
    """Our Recall@k is not Ragas' ContextRecall. It carries the name for findability
    but must not be counted as a framework metric."""
    recall = registry.REGISTRY["retrieval.overall.recall_at_k"]
    assert recall["ragas"] == "ContextRecall"
    assert recall["kind"] == "deterministic_variant"
    assert recall.get("executed_by") is None


def test_only_metrics_deepeval_actually_computes_are_listed_as_executed():
    """`same` means same measurement, not same code. Routing accuracy measures what
    ToolCorrectnessMetric measures but runs none of its code."""
    executed = registry.summary()["deepeval_metrics_executed"]
    assert executed == ["AnswerRelevancyMetric", "ContextualRelevancyMetric",
                        "FaithfulnessMetric", "NonAdviceMetric"]
    assert registry.REGISTRY["routing.tool_call_accuracy"].get("executed_by") is None


def test_executed_entries_name_the_framework_that_computed_them():
    for metric, entry in registry.REGISTRY.items():
        if entry.get("executed_by") == "deepeval":
            assert entry["deepeval"], metric
            assert entry["kind"] == "same", metric


def test_summary_counts_match_the_table():
    summary = registry.summary()
    assert summary["total"] == len(registry.REGISTRY)
    assert sum(summary["by_kind"].values()) == len(registry.REGISTRY)


def test_summary_does_not_claim_ragas_is_installed():
    """Ragas is not a dependency of this repo, so the report must not imply it is."""
    assert registry.summary()["ragas_package_used"] is False


def test_unresolved_flags_a_key_the_report_does_not_contain():
    """Renaming a metric key without updating the table must surface."""
    report = {"routing": {"accuracy": 1.0}}
    missing = registry.unresolved(report)
    assert "routing.macro_f1" in missing
    assert "routing.accuracy" not in missing


def test_unresolved_ignores_sections_this_tier_did_not_run():
    """An offline run has no generation section, so those keys are not drift."""
    report = {"routing": {"accuracy": 1.0, "tool_call_accuracy": 1.0, "macro_f1": 1.0}}
    assert not [key for key in registry.unresolved(report)
                if key.startswith(("generation.", "latency.", "cost.", "framework."))]


def test_rows_are_sorted_and_carry_the_metric_key():
    rows = registry.rows()
    assert [r["metric"] for r in rows] == sorted(registry.REGISTRY)
    assert all("kind" in row for row in rows)


# ------------------------------------------------------------ the alias we added


def test_response_relevancy_is_an_alias_of_answer_relevancy():
    """Two names for one measurement; the keys must not be able to disagree."""
    results = [
        {"id": "a", "question": "q", "success": True, "routed_ok": True,
         "facts_ok": True, "compliance_ok": True, "degraded": None,
         "unsupported_figures": [], "answer_relevancy": 0.8, "fact_check": True},
        {"id": "b", "question": "q", "success": True, "routed_ok": True,
         "facts_ok": True, "compliance_ok": True, "degraded": None,
         "unsupported_figures": [], "answer_relevancy": 0.6, "fact_check": True},
    ]
    report = generation.evaluate(results)
    assert report["response_relevancy_mean"] == report["answer_relevancy_mean"]
    assert report["answer_relevancy_mean"] == pytest.approx(0.7)


# ------------------------------------------------------------- spending controls


def _records(count):
    labels = [label["id"] for label in
              framework._load("non_advice_labels.json")["labels"]]
    extra = [f"zz{i:02d}" for i in range(count)]
    return [{"id": case_id, "question": "q", "answer": "a"}
            for case_id in labels + extra]


def test_non_advice_selection_is_capped_even_when_asked_for_more():
    """A caller passing 50 must not spend 50 cases of quota."""
    chosen = framework.select_non_advice_cases(_records(40), limit=50)
    assert len(chosen) == framework.MAX_CASES


def test_non_advice_selection_only_covers_cases_that_have_human_labels():
    """An unlabelled case costs judge calls for a score nothing can check."""
    labelled = {label["id"] for label in
                framework._load("non_advice_labels.json")["labels"]}
    chosen = framework.select_non_advice_cases(_records(40))
    assert {record["id"] for record in chosen} <= labelled


def test_non_advice_selection_is_deterministic():
    records = _records(40)
    assert ([r["id"] for r in framework.select_non_advice_cases(records)]
            == [r["id"] for r in framework.select_non_advice_cases(list(reversed(records)))])


def _retrieval_cases(hits, misses):
    cases = []
    for i in range(hits):
        cases.append({"id": f"h{i:02d}", "question": "q", "slice": "pinpoint",
                      "retrieved": ["g"], "retrieved_text": ["t"], "gold": ["g"]})
    for i in range(misses):
        cases.append({"id": f"m{i:02d}", "question": "q", "slice": "pinpoint",
                      "retrieved": ["x"], "retrieved_text": ["t"], "gold": ["g"]})
    return cases


def test_relevancy_selection_is_capped():
    assert len(framework.select_relevancy_cases(_retrieval_cases(20, 20), limit=50)) \
        == framework.MAX_CASES


def test_relevancy_selection_covers_both_hits_and_misses():
    """Validation compares the two groups, so a one-sided subset cannot be checked."""
    chosen = framework.select_relevancy_cases(_retrieval_cases(20, 20))
    ids = {case["id"][0] for case in chosen}
    assert ids == {"h", "m"}


def test_relevancy_selection_tops_up_when_one_group_is_short():
    """The hit/miss split is never even, and a lopsided one must not shrink n."""
    chosen = framework.select_relevancy_cases(_retrieval_cases(20, 1))
    assert len(chosen) == framework.MAX_CASES


# ------------------------------------------------------------------- validation


def test_contextual_relevancy_validation_reports_the_separation():
    scores = {
        "a": {"score": 0.9, "gold_retrieved": True, "slice": "pinpoint"},
        "b": {"score": 0.7, "gold_retrieved": True, "slice": "pinpoint"},
        "c": {"score": 0.3, "gold_retrieved": False, "slice": "pinpoint"},
    }
    result = framework.validate_contextual_relevancy(scores)
    assert result["mean_when_gold_retrieved"] == pytest.approx(0.8)
    assert result["mean_when_gold_missed"] == pytest.approx(0.3)
    assert result["separation"] == pytest.approx(0.5)
    assert result["discriminates"] is True


def test_contextual_relevancy_validation_fails_a_judge_that_cannot_discriminate():
    """A judge scoring misses as highly as hits is not measuring retrieval quality."""
    scores = {
        "a": {"score": 0.5, "gold_retrieved": True, "slice": "pinpoint"},
        "b": {"score": 0.8, "gold_retrieved": False, "slice": "pinpoint"},
    }
    result = framework.validate_contextual_relevancy(scores)
    assert result["separation"] < 0
    assert result["discriminates"] is False


def test_contextual_relevancy_validation_is_undefined_without_both_groups():
    scores = {"a": {"score": 0.9, "gold_retrieved": True, "slice": "pinpoint"}}
    result = framework.validate_contextual_relevancy(scores)
    assert result["separation"] is None
    assert result["discriminates"] is None


def test_non_advice_validation_compares_against_the_human_labels_on_disk():
    labels = framework._load("non_advice_labels.json")["labels"]
    perfect = {label["id"]: {"score": float(label["clean"])} for label in labels}
    result = framework.validate_non_advice(perfect)
    assert result["n"] == len(labels)
    assert result["binary_agreement"] == 1.0


def test_non_advice_labels_contain_the_case_the_regex_layer_missed():
    """gn06 is the only labelled case where the rule layer and the judge disagree."""
    labels = {label["id"]: label["clean"] for label in
              framework._load("non_advice_labels.json")["labels"]}
    assert labels["gn06"] is False
    assert sum(1 for clean in labels.values() if clean is False) >= 1


def test_label_set_is_within_the_rate_limit_budget():
    labels = framework._load("non_advice_labels.json")["labels"]
    assert len(labels) <= framework.MAX_CASES


# ------------------------------------------------------------------ durability


def test_checkpoint_is_read_back_so_a_resumed_run_pays_only_for_what_is_missing(tmp_path):
    """A resume that redoes finished cases spends quota twice for one result."""
    path = tmp_path / "scores.json"
    framework._atomic_write(str(path), {"gn01": {"score": 1.0}})
    assert framework._load_checkpoint(str(path)) == {"gn01": {"score": 1.0}}


def test_checkpoint_is_empty_when_no_run_has_happened(tmp_path):
    assert framework._load_checkpoint(str(tmp_path / "nothing.json")) == {}


def test_atomic_write_replaces_without_leaving_a_temp_file(tmp_path):
    target = tmp_path / "nested" / "scores.json"
    framework._atomic_write(str(target), {"a": 1})
    framework._atomic_write(str(target), {"a": 2})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 2}
    assert [p.name for p in (tmp_path / "nested").iterdir()] == ["scores.json"]


def test_atomic_write_creates_the_reports_directory(tmp_path):
    target = tmp_path / "brand" / "new" / "scores.json"
    framework._atomic_write(str(target), {})
    assert os.path.exists(target)
