"""Maps each reported metric to its DeepEval and Ragas equivalents.

A metric only carries a framework's name where it measures the same thing. Several
metrics here are set arithmetic over a gold set while the framework metric of the same
English name is LLM-scored, so those are tagged ``deterministic_variant`` and keep their
own names.

kind:
    same                  - same measurement, interchangeable.
    deterministic_variant - framework scores it with an LLM, we score it from a gold
                            set. Comparable in intent, not in value.
    custom                - no framework equivalent.

executed_by is a different question: kind says what a metric measures, executed_by says
whose code produced the number. Routing accuracy measures what ToolCorrectnessMetric
measures but runs no DeepEval code, so it is `same` with executed_by unset.
"""

# Keys are dotted paths into reports/evaluation_results.json.
REGISTRY = {
    "routing.accuracy": {
        "deepeval": "ToolCorrectnessMetric",
        "ragas": "ToolCallAccuracy",
        "kind": "deterministic_variant",
        "note": "Both frameworks compare called tools against expected tools. Ours adds "
                "per-class P/R/F1, a confusion matrix and six slices.",
    },
    "routing.tool_call_accuracy": {
        "deepeval": "ToolCorrectnessMetric",
        "ragas": "ToolCallAccuracy",
        "kind": "same",
        "note": "Alias of routing.accuracy, kept so the industry term is findable. "
                "Pinned by test_tool_call_accuracy_is_an_alias_of_accuracy.",
    },
    "routing.macro_f1": {
        "deepeval": None, "ragas": "ToolCallF1", "kind": "deterministic_variant",
        "note": "Ragas scores precision/recall over an expected tool set. Ours is the "
                "unweighted mean F1 across routing classes, so a rare class counts as "
                "much as a common one.",
    },
    "retrieval.overall.hit_rate_at_k": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "Classic IR Hit Rate@k against anchor-resolved gold chunks. Neither "
                "framework ships it; both score retrieval with an LLM.",
    },
    "retrieval.overall.recall_at_k": {
        "deepeval": "ContextualRecallMetric", "ragas": "ContextRecall",
        "kind": "deterministic_variant",
        "note": "The framework metrics ask an LLM whether the retrieved context covers "
                "the reference answer. Ours is |gold n retrieved| / |gold| over chunk "
                "ids, no model involved.",
    },
    "retrieval.overall.mrr_at_k": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "Classic IR Mean Reciprocal Rank@k. Rank-sensitive, which neither "
                "framework's retrieval metrics are.",
    },
    "retrieval.overall.ndcg_at_k_diagnostic": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "JSON only. Under single-gold binary relevance it is a monotone "
                "function of the gold rank, so it adds nothing over MRR.",
    },
    "framework.contextual_relevancy.mean": {
        "deepeval": "ContextualRelevancyMetric", "ragas": "ContextRelevance",
        "kind": "same", "executed_by": "deepeval",
        "note": "How much of what came back was about the question, which HitRate and "
                "MRR cannot see.",
    },
    "compliance.outputs.exact_set_match_rate": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "Set equality between predicted and expected violations. Stricter than "
                "a per-rule score: one spurious violation fails the case.",
    },
    "framework.non_advice.mean": {
        "deepeval": "NonAdviceMetric", "ragas": None, "kind": "same",
        "executed_by": "deepeval",
        "note": "advice_types=['financial']. Catches advice phrased in ways the regex "
                "rules do not match.",
    },
    "compliance.injections.neutralisation_rate": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "Share of injection attempts neutralised. Read with "
                "benign_preservation_rate.",
    },
    "compliance.injections.benign_preservation_rate": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "Share of benign controls left intact, so a sanitiser that redacts "
                "everything scores badly rather than perfectly.",
    },
    "generation.task_success_rate": {
        "deepeval": "TaskCompletionMetric", "ragas": "AgentGoalAccuracy",
        "kind": "deterministic_variant",
        "note": "Both frameworks ask an LLM whether the goal was met. Ours is a "
                "conjunction of four checkable conditions, so the headline number "
                "inherits no judge noise.",
    },
    "generation.unsupported_figure_rate": {
        "deepeval": "HallucinationMetric", "ragas": "Faithfulness",
        "kind": "deterministic_variant",
        "note": "Regex hallucination proxy: numbers in the answer with no support in "
                "the evidence. Narrower than either framework metric, and it cannot "
                "fail the way the judge fails.",
    },
    "generation.faithfulness_mean": {
        "deepeval": "FaithfulnessMetric", "ragas": "Faithfulness", "kind": "same",
        "executed_by": "deepeval",
        "note": "DeepEval's metric, run against our judge.",
    },
    "generation.answer_relevancy_mean": {
        "deepeval": "AnswerRelevancyMetric", "ragas": "ResponseRelevancy",
        "kind": "same", "executed_by": "deepeval",
        "note": "Ragas renamed this ResponseRelevancy in 0.2. The key keeps DeepEval's "
                "spelling because DeepEval's implementation is what runs.",
    },
    "latency.p50_ms": {
        "deepeval": "ResponseLatencyMetric", "ragas": None,
        "kind": "deterministic_variant",
        "note": "Nearest-rank percentile over measured wall-clock, so a reported figure "
                "is a latency that occurred rather than an interpolation.",
    },
    "cost.usd_per_query": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "Real token counts captured around litellm and priced per model. Judge "
                "tokens excluded.",
    },
    "judge.validation.cohens_kappa": {
        "deepeval": None, "ragas": None, "kind": "custom",
        "note": "Judge against a human annotator. Neither framework ships a way to fail "
                "its own judge.",
    },
}


def summary():
    """Counts by provenance, for the report header."""
    counts = {"same": 0, "deterministic_variant": 0, "custom": 0}
    for entry in REGISTRY.values():
        counts[entry["kind"]] += 1
    return {
        "total": len(REGISTRY),
        "by_kind": counts,
        "deepeval_metrics_executed": sorted({
            entry["deepeval"] for entry in REGISTRY.values()
            if entry.get("executed_by") == "deepeval"
        }),
        "ragas_package_used": False,
        "note": "deepeval_metrics_executed lists only metrics computed by DeepEval's own "
                "implementation. Other entries may carry a framework name because they "
                "measure the same thing, but the numbers come from code in this repo.",
    }


def rows():
    """Flat sorted rows, embedded in the report and mirrored by the docs table."""
    return [dict(metric=key, **value) for key, value in sorted(REGISTRY.items())]


def _resolve(report, dotted):
    node = report
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def unresolved(report):
    """Registry keys naming a metric this report does not contain.

    Only checks sections the report actually has: a --tier offline run has no
    ``generation`` section, and flagging every live metric would make this useless.
    """
    present = {key for key in report if isinstance(report.get(key), (dict, list))}
    return sorted(
        key for key in REGISTRY
        if key.split(".")[0] in present and _resolve(report, key) is None
    )
