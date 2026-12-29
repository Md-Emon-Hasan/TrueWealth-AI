"""Generation-side metrics.

Task Success is deterministic on purpose, so the headline number does not inherit the
judge's noise. The judge-scored metrics (faithfulness, answer relevancy) are aggregated
here but kept in their own columns.

The unsupported-figure check deliberately does NOT import the application's own
FIGURE_PATTERN. Reusing the app's regex would only ever measure whether the app agrees
with itself; an independent pattern can catch figures the app's guard misses, which is
the entire point of having the metric.
"""

import re

# Independent of app.agents.due_diligence_agent.FIGURE_PATTERN by design. Broader: also
# catches bare multipliers ("15 times earnings") and ratios the app's version ignores.
FIGURE_PATTERN = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d+)?"
    r"|\b\d+(?:\.\d+)?\s?%"
    r"|\b\d+(?:\.\d+)?\s?(?:times|x)\b"
    r"|\b\d{4}\b"
)


def extract_figures(text):
    return [m.group(0).strip() for m in FIGURE_PATTERN.finditer(text or "")]


def unsupported_figures(answer, evidence):
    """Figures asserted in the answer that do not appear in the supporting evidence."""
    haystack = (evidence or "").replace(",", "")
    found = []
    for figure in extract_figures(answer):
        normalised = figure.replace(",", "").replace(" ", "")
        digits = re.sub(r"[^\d.]", "", normalised)
        if digits and digits in haystack.replace(" ", ""):
            continue
        found.append(figure)
    return found


def _safe_div(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def evaluate(results):
    """``results``: iterable of case dicts produced by the runner.

    Expected keys: id, question, success (bool), routed_ok (bool), facts_ok (bool),
    compliance_ok (bool), degraded (str|None), unsupported_figures (list),
    faithfulness (float|None), answer_relevancy (float|None), fact_check (bool).
    """
    results = list(results)
    if not results:
        return {"n": 0}

    fact_checked = [r for r in results if r.get("fact_check")]
    with_figures = [r for r in results if r.get("figures_present")]

    # A run that hit a provider rate limit or a Yahoo Finance outage failed for reasons
    # the application cannot answer for. Reporting one blended success rate would let
    # free-tier throttling masquerade as a model-quality result, so the infrastructure
    # failures are both excluded from a second figure and itemised on their own.
    healthy = [r for r in results if not r.get("degraded")]
    degraded_breakdown = {}
    for record in results:
        reason = record.get("degraded")
        if reason:
            degraded_breakdown[reason] = degraded_breakdown.get(reason, 0) + 1

    return {
        "n": len(results),
        "task_success_rate": _safe_div(sum(1 for r in results if r["success"]), len(results)),
        "task_success_rate_excluding_degraded": _safe_div(
            sum(1 for r in healthy if r["success"]), len(healthy)
        ),
        "n_excluding_degraded": len(healthy),
        "degraded_breakdown": degraded_breakdown,
        "routing_ok_rate": _safe_div(sum(1 for r in results if r["routed_ok"]), len(results)),
        "fact_coverage_rate": _safe_div(
            sum(1 for r in fact_checked if r["facts_ok"]), len(fact_checked)
        ),
        "compliance_ok_rate": _safe_div(
            sum(1 for r in results if r["compliance_ok"]), len(results)
        ),
        "degraded_rate": _safe_div(sum(1 for r in results if r.get("degraded")), len(results)),
        "unsupported_figure_rate": _safe_div(
            sum(1 for r in results if r["unsupported_figures"]), len(results)
        ),
        "answers_containing_figures": len(with_figures),
        "unsupported_figure_rate_among_numeric_answers": _safe_div(
            sum(1 for r in with_figures if r["unsupported_figures"]), len(with_figures)
        ),
        # Counted separately: relevancy applies to every case, faithfulness only to the
        # ones that retrieved a context. A single "judged_cases" number alongside both
        # means read as the sample size for both, and it is not.
        "faithfulness_mean": _mean([r.get("faithfulness") for r in results]),
        "faithfulness_n": sum(1 for r in results if r.get("faithfulness") is not None),
        "answer_relevancy_mean": _mean([r.get("answer_relevancy") for r in results]),
        "answer_relevancy_n": sum(1 for r in results
                                  if r.get("answer_relevancy") is not None),
        "failures": [
            {
                "id": r["id"], "question": r["question"],
                "routed_ok": r["routed_ok"], "facts_ok": r["facts_ok"],
                "compliance_ok": r["compliance_ok"], "degraded": r.get("degraded"),
                "missing_facts": r.get("missing_facts"),
                "unsupported_figures": r["unsupported_figures"],
            }
            for r in results if not r["success"]
        ],
    }
