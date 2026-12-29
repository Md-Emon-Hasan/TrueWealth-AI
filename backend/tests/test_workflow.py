import pytest

from app.core.workflow import decide_next_step, route_intent


def test_decide_next_step_success():
    state = {"llm_attempted": True, "generation": "I can help with that."}
    assert decide_next_step(state) == "due_diligence_agent"


def test_decide_next_step_rag():
    state = {"llm_attempted": True, "generation": "I don't know"}
    assert decide_next_step(state) == "retrieve_docs"


@pytest.mark.parametrize("generation", [
    "I don't know",
    "I do not know the exact figure.",
    "I'm not sure what Graham wrote there.",
    "I am not certain about that passage.",
    "I cannot confirm that number from the text.",
])
def test_decide_next_step_treats_hedged_refusals_as_uncertainty(generation):
    """The retriever is only reachable through this branch, so it must catch the
    phrasings the model actually produces, not only the exact sentinel."""
    assert decide_next_step({"llm_attempted": True, "generation": generation}) \
        == "retrieve_docs"


def test_decide_next_step_does_not_fire_on_confident_answers():
    state = {"llm_attempted": True,
             "generation": "Diversification spreads risk across uncorrelated assets."}
    assert decide_next_step(state) == "due_diligence_agent"


def test_decide_next_step_initial():
    state = {"llm_attempted": False}
    assert decide_next_step(state) == "retrieve_docs"


def test_decide_next_step_no_longer_depends_on_retry_count():
    """retry_count was never incremented in the compiled graph: its only writer,
    agents/executor.py, was never registered as a node. Branching on it made the
    yfinance and duckduckgo paths unreachable and left the RAG index unused."""
    confident = "Diversification spreads risk across uncorrelated assets."
    for retry_count in (0, 1, 2, 3):
        assert decide_next_step({"llm_attempted": True, "generation": confident,
                                 "retry_count": retry_count}) == "due_diligence_agent"
        assert decide_next_step({"llm_attempted": True, "generation": "I don't know",
                                 "retry_count": retry_count}) == "retrieve_docs"


def test_workflow_no_longer_wires_the_unreachable_retrieval_agents():
    """langgraph is mocked in this suite, so the compiled graph cannot be inspected.
    The imports are the next best proxy: the module only imports what it registers,
    and both of these were registered as permanently unreachable nodes."""
    import app.core.workflow as workflow_module
    assert hasattr(workflow_module, "retrieve_docs")
    assert not hasattr(workflow_module, "retrieve_yfinance")
    assert not hasattr(workflow_module, "retrieve_duckduckgo")


def test_decide_next_step_only_returns_registered_nodes():
    """Every value this returns must be a key in the conditional-edge map in
    get_workflow_app, or langgraph raises at compile time."""
    reachable = {"due_diligence_agent", "retrieve_docs"}
    for state in ({"llm_attempted": False},
                  {"llm_attempted": True, "generation": "I don't know"},
                  {"llm_attempted": True, "generation": "A confident answer."}):
        assert decide_next_step(state) in reachable


def test_route_intent_portfolio_keyword():
    state = {"question": "what's my portfolio allocation looking like"}
    assert route_intent(state) == "portfolio_analyst_agent"


def test_route_intent_structured_portfolio_input():
    state = {"question": "how am I doing", "portfolio_input": [{"ticker": "AAPL", "shares": 1}]}
    assert route_intent(state) == "portfolio_analyst_agent"


def test_route_intent_market_keyword():
    state = {"question": "what's the current price of gold"}
    assert route_intent(state) == "market_desk_agent"


def test_route_intent_ticker_with_live_intent():
    state = {"question": "any updates on TSLA right now"}
    assert route_intent(state) == "market_desk_agent"


def test_route_intent_ticker_without_live_intent_stays_conceptual():
    """A ticker-shaped token alone no longer buys a 15s live market fetch."""
    state = {"question": "how should I think about TSLA as a long term holding"}
    assert route_intent(state) == "query_llm"


def test_route_intent_general_question():
    state = {"question": "what is diversification"}
    assert route_intent(state) == "query_llm"
