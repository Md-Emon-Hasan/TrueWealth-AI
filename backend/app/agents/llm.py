from app.core.state import AgentState
from app.tools.llm_client import extract_tokens
from app.tools.model_gateway import get_llm


def query_llm(state: AgentState):
    """Initial attempt with LLM knowledge"""
    llm = get_llm("answer")
    ctx = "\n".join(state['conversation_history'])

    # "I don't know" is the only string that routes a question to the retriever, and
    # the old prompt forbade expressing uncertainty, so the RAG index was built,
    # shipped and never queried. The escape hatch below keeps the confident tone for
    # what the model knows and lets the graph reach the book for what it does not.
    prompt = f"""You are a trusted, knowledgeable, and insightful AI-powered financial advisor.

Client's Financial History & Discussion:
{ctx}

Client's Query:
{state['question']}

Respond like an experienced financial advisor in 2-3 sentences. Be professional, concise, and confident. \
Avoid mentioning data sources.

If the query asks about a specific passage, figure or argument from investing literature \
that you cannot state accurately from your own knowledge, do not guess. In that case reply \
with exactly: I don't know"""

    message = llm.invoke(prompt)
    res = message.content

    state['conversation_history'] += [
        f"Client: {state['question']}",
        f"Advisor: {res.strip()}"
    ]

    state.update({
        "generation": res.strip(),
        "source": "llm_knowledge",
        "llm_attempted": True,
        "tokens_used": state.get('tokens_used', 0) + extract_tokens(message),
        "model_used": message.model_used or state.get('model_used', ''),
        "fallback_used": state.get('fallback_used', False) or message.fallback_used,
        "degraded": message.degraded or state.get('degraded', '')
    })

    return state
