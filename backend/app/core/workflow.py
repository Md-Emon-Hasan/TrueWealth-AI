import re

from app.agents.compliance_officer_agent import compliance_officer_agent
from app.agents.due_diligence_agent import due_diligence_agent
from app.agents.generator import generate_response
from app.agents.llm import query_llm
from app.agents.market_desk_agent import market_desk_agent
from app.agents.memory import recall_memory, store_memory
from app.agents.portfolio_analyst_agent import portfolio_analyst_agent
from app.agents.rag import retrieve_docs
from app.core.state import AgentState
from langgraph.graph import END, StateGraph

# Routing is regex, not an LLM call: it costs nothing, is deterministic, and is therefore
# measurable without a judge. reports/EVALUATION.md scores it on 52 labelled cases.
_PORTFOLIO_PATTERN = re.compile(
    r"\bmy (portfolio|holdings|allocation)\b|\bi (own|hold)\b|\bshares of\b|\brisk exposure\b|\brebalance\b", re.I
)
_MARKET_KEYWORDS = re.compile(
    r"\b(stock price|current price|trading at|share price|quote for|latest news|news (on|about))\b", re.I
)
_TICKER_CANDIDATE = re.compile(r"\b[A-Z]{2,5}\b")

# A bare uppercase token used to be enough to send a question to the market desk, which
# meant "What is an ETF?" fetched live Yahoo Finance news for a ticker named ETF: a ~1.4s
# free answer turned into a ~15s network round trip, and the answer came back built on
# irrelevant market data. Routing now requires evidence of LIVE-DATA INTENT, not merely
# the shape of a ticker. That is the load-bearing rule; the stoplist below is redundancy
# for the acronyms that collide with real tickers most often, and it is a heuristic, not
# a complete list.
_LIVE_DATA_SIGNAL = re.compile(
    r"\b(today|now|latest|current|currently|recent|recently|this (?:week|month)|right now)\b", re.I
)
# Trade-off worth naming: every entry here is also a string some real ticker could use,
# so the stoplist trades a small amount of ticker recall for a large amount of acronym
# precision. That is the right trade here because a missed ticker still gets a sensible
# general answer, while a false ticker burns a 15s live fetch on a definition question.
_COMMON_ACRONYMS = frozenset({
    "ADR", "AI", "AML", "APR", "APY", "AUM", "CAGR", "CD", "CEO", "CFA", "CFO", "COO",
    "CPI", "CTO", "DCF", "DOW", "EBIT", "EPS", "ESG", "ESOP", "ETF", "ETFS", "EU",
    "FAQ", "FDIC", "FIFO", "FOMC", "FSA", "GDP", "HSA", "INC", "IPO", "IRA", "IRR",
    "IRS", "KPI", "KYC", "LIFO", "LLC", "LTD", "LTV", "MBA", "NAV", "NPV", "NYSE",
    "OTC", "PE", "PEG", "PII", "REIT", "RMD", "ROA", "ROE", "ROI", "ROTH", "RSU",
    "SEC", "SIPC", "SSN", "TIPS", "UK", "US", "USA", "WACC", "YTD",
})


def _mentions_ticker(question: str) -> bool:
    return any(token not in _COMMON_ACRONYMS for token in _TICKER_CANDIDATE.findall(question))


def route_intent(state: AgentState) -> str:
    question = state.get('question', '')
    if state.get('portfolio_input') or _PORTFOLIO_PATTERN.search(question):
        return "portfolio_analyst_agent"
    if _MARKET_KEYWORDS.search(question):
        return "market_desk_agent"
    if _mentions_ticker(question) and _LIVE_DATA_SIGNAL.search(question):
        return "market_desk_agent"
    return "query_llm"


# Phrasings that mean the model declined to answer from its own knowledge. The prompt in
# agents/llm.py asks for the first one exactly; the others are what it produces anyway.
_UNCERTAIN = re.compile(
    r"\bi (?:don'?t|do not) know\b"
    r"|\bi(?:'m| am)? ?not (?:sure|certain)\b"
    r"|\b(?:can'?t|cannot) (?:state|confirm|verify)\b",
    re.I,
)


def decide_next_step(state: AgentState) -> str:
    """LLM knowledge first, the book second.

    This used to branch on a retry_count ladder that nothing in the compiled graph ever
    incremented: the only writer, agents/executor.py, was never registered as a node, so
    retry_count was always 0 and the retrieve_yfinance and retrieve_duckduckgo branches
    were unreachable. Those two are gone rather than revived, because market_desk_agent
    already fetches Yahoo Finance and DuckDuckGo in parallel for the questions that want
    them. What remains is the one transition that was always intended: when the model
    says it does not know, go and look it up in the indexed book.
    """
    if not state.get('llm_attempted'):
        return "retrieve_docs"
    if _UNCERTAIN.search(state.get('generation', '')):
        return "retrieve_docs"
    return "due_diligence_agent"


def get_workflow_app():
    workflow = StateGraph(AgentState)

    # Define nodes
    workflow.add_node("recall_memory", recall_memory)
    workflow.add_node("query_llm", query_llm)
    workflow.add_node("retrieve_docs", retrieve_docs)
    workflow.add_node("generate_response", generate_response)
    workflow.add_node("market_desk_agent", market_desk_agent)
    workflow.add_node("portfolio_analyst_agent", portfolio_analyst_agent)
    workflow.add_node("due_diligence_agent", due_diligence_agent)
    workflow.add_node("compliance_officer_agent", compliance_officer_agent)
    workflow.add_node("store_memory", store_memory)

    # Define edges
    workflow.set_entry_point("recall_memory")

    workflow.add_conditional_edges(
        "recall_memory",
        route_intent,
        {
            "portfolio_analyst_agent": "portfolio_analyst_agent",
            "market_desk_agent": "market_desk_agent",
            "query_llm": "query_llm",
        }
    )

    workflow.add_conditional_edges(
        "query_llm",
        decide_next_step,
        {
            "due_diligence_agent": "due_diligence_agent",
            "retrieve_docs": "retrieve_docs",
        }
    )

    # Continue from tools back to Generate
    workflow.add_edge("retrieve_docs", "generate_response")
    workflow.add_edge("market_desk_agent", "generate_response")

    # every path converges through due diligence, then compliance, before anything is stored or returned
    workflow.add_edge("generate_response", "due_diligence_agent")
    workflow.add_edge("portfolio_analyst_agent", "due_diligence_agent")
    workflow.add_edge("due_diligence_agent", "compliance_officer_agent")
    workflow.add_edge("compliance_officer_agent", "store_memory")
    workflow.add_edge("store_memory", END)

    return workflow.compile()
