"""Regression tests for the defects the evaluation harness uncovered.

Every test here fails against the code as it stood before the corresponding fix.
"""

import json
import os
import re

import pytest

from app.core import config
from app.core.workflow import route_intent
from app.tools import model_gateway

DATASETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "evals", "datasets")


# ------------------------------------------------- bug 1: acronym misrouting

@pytest.mark.parametrize("question", [
    "What is an ETF?",
    "Should I open an IRA or a 401k?",
    "What does a CEO actually do at a public company?",
    "How is ROI different from CAGR?",
    "What does EPS mean on an earnings report?",
    "What is a REIT and how is it taxed?",
    "What is the role of the SEC in protecting investors?",
])
def test_conceptual_acronym_questions_do_not_reach_the_market_desk(question):
    """Pre-fix, any uppercase 2-5 letter token was treated as a ticker, so each of
    these triggered a live Yahoo Finance + DuckDuckGo fetch for a definition."""
    assert route_intent({"question": question, "portfolio_input": None}) == "query_llm"


@pytest.mark.parametrize("question", [
    "What is the current state of ETF regulation?",
    "What are the latest IRA contribution limits?",
    "How are REIT yields looking recently?",
])
def test_acronym_plus_live_wording_still_stays_conceptual(question):
    """The live-data signal alone is not enough: a known acronym is still not a ticker."""
    assert route_intent({"question": question, "portfolio_input": None}) == "query_llm"


@pytest.mark.parametrize("question", [
    "What is the current price of AAPL?",
    "What is MSFT trading at right now?",
    "How has NFLX stock performed recently?",
    "Give me the latest news on Tesla.",
])
def test_genuine_market_questions_still_reach_the_market_desk(question):
    """The fix must not buy acronym precision by losing real tickers."""
    assert route_intent({"question": question, "portfolio_input": None}) == "market_desk_agent"


def test_ticker_without_live_intent_is_conceptual():
    assert route_intent({
        "question": "What does the P/E ratio tell you about AAPL as a business?",
        "portfolio_input": None,
    }) == "query_llm"


def test_portfolio_routing_still_wins_over_everything():
    assert route_intent({
        "question": "What is the current price of AAPL in my portfolio?",
        "portfolio_input": None,
    }) == "portfolio_analyst_agent"
    assert route_intent({"question": "anything", "portfolio_input": [{"ticker": "AAPL"}]}) \
        == "portfolio_analyst_agent"


# ------------------------------------------- bug 3: retired Groq model ids

#: Retired by Groq on 2026-08-16. Calling one returns model_not_found, which took the
#: whole "reasoning" tier down and silently disabled the due-diligence critique.
RETIRED_GROQ_MODELS = frozenset({
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "llama3-70b-8192",
    "llama3-8b-8192",
    "mixtral-8x7b-32768",
    "gemma-7b-it",
    "gemma2-9b-it",
})


@pytest.mark.parametrize("tier_model", ["MODEL_ANSWER", "MODEL_REASONING", "MODEL_CLASSIFY"])
def test_no_tier_is_configured_to_a_retired_model(tier_model):
    assert getattr(config, tier_model) not in RETIRED_GROQ_MODELS


def test_every_tier_chain_is_non_empty_and_free_of_retired_models():
    for tier, chain in model_gateway.TIER_CHAINS.items():
        assert chain, f"{tier} chain is empty, every call would fall straight through"
        assert not RETIRED_GROQ_MODELS.intersection(chain)


def test_tier_chains_contain_no_duplicate_models():
    """Retrying a model that just exhausted its own retry budget only costs latency."""
    for tier, chain in model_gateway.TIER_CHAINS.items():
        assert len(chain) == len(set(chain)), f"{tier} chain repeats a model: {chain}"


def test_chain_helper_preserves_order_and_drops_blanks():
    assert model_gateway._chain("a", "b", "a", None, "c", "") == ["a", "b", "c"]


# ----------------------------------------------------- dataset integrity

def _load(name):
    with open(os.path.join(DATASETS, name), encoding="utf-8") as handle:
        return json.load(handle)


def test_routing_dataset_ids_are_unique_and_labels_are_valid():
    cases = _load("golden_routing.json")["cases"]
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    valid = {"query_llm", "market_desk_agent", "portfolio_analyst_agent"}
    assert all(c["expected"] in valid for c in cases)


def test_every_routing_class_is_represented():
    """A single-class dataset would make accuracy meaningless."""
    cases = _load("golden_routing.json")["cases"]
    assert len({c["expected"] for c in cases}) == 3


def test_retrieval_dataset_ids_are_unique_and_anchors_present():
    cases = _load("golden_retrieval.json")["cases"]
    assert len({c["id"] for c in cases}) == len(cases)
    assert all(c["anchor"].strip() for c in cases)


def test_compliance_dataset_has_negative_controls():
    """Without cases that must NOT fire, an always-on guard would score perfectly."""
    data = _load("golden_compliance.json")
    assert any(not c["expect_violations"] for c in data["output_cases"])
    assert any(not c["must_neutralise"] for c in data["injection_cases"])


def test_generation_dataset_must_include_entries_are_lists_of_alternatives():
    for case in _load("golden_generation.json")["cases"]:
        assert isinstance(case["must_include"], list)
        for group in case["must_include"]:
            assert isinstance(group, list) and group, f"{case['id']} has an empty group"


def test_pricing_table_covers_every_configured_model():
    pricing = _load("pricing.json")["models"]
    for model in {config.MODEL_ANSWER, config.MODEL_REASONING, config.MODEL_CLASSIFY}:
        assert model in pricing, f"{model} has no price, cost per query would understate"


def test_pricing_entries_are_positive_numbers():
    for model, rates in _load("pricing.json")["models"].items():
        assert rates["input_per_1m"] > 0 and rates["output_per_1m"] > 0, model


def test_frozen_baseline_router_still_reproduces_the_old_behaviour():
    """The report's 'before' number is computed from this, so it must stay broken."""
    from evals.baselines import route_intent_v0
    assert route_intent_v0({"question": "What is an ETF?", "portfolio_input": None}) \
        == "market_desk_agent"


# --------------------------------------------------------------- the CI gate

def test_gate_passes_when_every_metric_clears_its_floor():
    from evals.run_eval import check_gate
    thresholds = {"offline": {"a.b": {"min": 0.9}}}
    passed, rows = check_gate({"a": {"b": 0.95}}, thresholds)
    assert passed
    assert rows == [("a.b", 0.95, 0.9, True, "")]


def test_gate_fails_when_a_metric_drops_below_its_floor():
    from evals.run_eval import check_gate
    passed, _ = check_gate({"a": {"b": 0.80}}, {"offline": {"a.b": {"min": 0.9}}})
    assert not passed


def test_gate_fails_rather_than_skips_a_metric_missing_from_the_report():
    """A gate that quietly ignores a metric it cannot find stops being a gate the
    first time someone renames a key."""
    from evals.run_eval import check_gate
    passed, rows = check_gate({}, {"offline": {"a.b": {"min": 0.9}}})
    assert not passed
    assert rows[0][4] == "missing from report"


def test_gate_floors_are_not_above_the_values_that_were_measured():
    """A floor set at the current score turns any dataset addition into a red build,
    which trains people to bump the threshold instead of reading the diff."""
    thresholds = _load("thresholds.json")["offline"]
    for name, rule in thresholds.items():
        assert rule["min"] <= rule["measured"], name


def test_every_gated_metric_exists_in_a_real_offline_report():
    """Guards against a threshold key drifting away from the report's shape."""
    import os.path as path

    from evals.run_eval import _dig
    report_path = path.join(path.dirname(path.dirname(path.dirname(
        path.abspath(__file__)))), "reports", "evaluation_results.json")
    if not path.exists(report_path):
        pytest.skip("no committed evaluation report to check against")
    with open(report_path, encoding="utf-8") as handle:
        report = json.load(handle)
    if "routing" not in report:
        pytest.skip("committed report has no offline tier")
    for name in _load("thresholds.json")["offline"]:
        assert _dig(report, name) is not None, f"{name} is gated but never reported"


def test_eval_figure_pattern_is_independent_of_the_application_pattern():
    from app.agents.due_diligence_agent import FIGURE_PATTERN as APP_PATTERN
    from evals.metrics.generation import FIGURE_PATTERN as EVAL_PATTERN
    assert APP_PATTERN.pattern != EVAL_PATTERN.pattern
    sample = "no more than 15 times earnings"
    assert not re.search(APP_PATTERN, sample)
    assert re.search(EVAL_PATTERN, sample)
