"""Captures real per-call token usage from the application's LLM traffic.

The application's AgentState only carries a running ``tokens_used`` total. That is
enough for an audit log and not enough to price a query: Groq bills input and output at
different rates, and the gateway may answer from a different tier than expected. So the
eval wraps ``litellm.completion`` for the duration of a run and records what each call
actually consumed, per model.

Wrapping the transport rather than reading the state also means nothing in ``app/``
changes to make the eval work, so the eval measures the shipped code path.
"""

import threading
from contextlib import contextmanager

import litellm


class UsageRecorder:
    def __init__(self):
        self._lock = threading.Lock()
        self.calls = []

    def record(self, model, response):
        consumption = getattr(response, "usage", None)
        with self._lock:
            self.calls.append({
                "model": (model or "").replace("groq/", ""),
                "prompt_tokens": getattr(consumption, "prompt_tokens", 0) or 0,
                "completion_tokens": getattr(consumption, "completion_tokens", 0) or 0,
            })

    def snapshot(self):
        with self._lock:
            return list(self.calls)

    def drain(self):
        with self._lock:
            drained, self.calls = list(self.calls), []
        return drained


@contextmanager
def record_usage(recorder, judge_models=()):
    """Patch ``litellm.completion`` so every application call is accounted for.

    ``judge_models`` are skipped: the judge runs through the same litellm entry point,
    and counting its tokens as application cost would inflate cost per query by the
    price of evaluating it.
    """
    original = litellm.completion
    skip = {m.replace("groq/", "") for m in judge_models}

    def wrapper(*args, **kwargs):
        response = original(*args, **kwargs)
        model = kwargs.get("model") or (args[0] if args else "")
        if model.replace("groq/", "") not in skip:
            recorder.record(model, response)
        return response

    litellm.completion = wrapper
    try:
        yield recorder
    finally:
        litellm.completion = original
