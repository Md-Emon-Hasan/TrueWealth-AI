"""Frozen pre-fix implementations, so the report's lift stays reproducible.

A "before" number from a deleted code state cannot be re-checked, and it goes stale as
soon as the dataset grows. That happened here: the routing set went from 48 to 52 cases
mid-run. Keeping the old router means before and after are measured on the same cases
in the same run.

Nothing in app/ imports this.
"""

import re

# Exactly as app/core/workflow.py routed before the acronym fix: any uppercase 2-5
# letter token was treated as a ticker, so ETF, CEO and IRA all triggered a live
# market-data fetch.
_PORTFOLIO_PATTERN = re.compile(
    r"\bmy (portfolio|holdings|allocation)\b|\bi (own|hold)\b|\bshares of\b|\brisk exposure\b|\brebalance\b",
    re.I,
)
_MARKET_KEYWORDS = re.compile(
    r"\b(stock price|current price|trading at|share price|quote for|latest news|news (on|about))\b",
    re.I,
)
_TICKER_PATTERN = re.compile(r"\b[A-Z]{2,5}\b")


def route_intent_v0(state):
    question = state.get("question", "")
    if state.get("portfolio_input") or _PORTFOLIO_PATTERN.search(question):
        return "portfolio_analyst_agent"
    if _MARKET_KEYWORDS.search(question) or _TICKER_PATTERN.search(question):
        return "market_desk_agent"
    return "query_llm"
