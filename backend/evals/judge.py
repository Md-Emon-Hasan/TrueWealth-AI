"""A DeepEval judge backed by Groq.

DeepEval defaults to OpenAI and this project has only a Groq key, so the judge is wired
to Groq to keep the eval runnable for anyone who can already run the app.

qwen3.8-27b because the application answers with openai/gpt-oss-120b, and judging
gpt-oss output with gpt-oss invites self-preference bias. qwen is the only other family
this key reaches. It is a Groq Preview model, which is acceptable for an offline judge
and not for the serving path - see config.py.

Judge tokens are tracked separately from application cost; folding them together would
overstate what a query costs.
"""

import contextlib
import json
import os
import re
import threading
import time

import litellm

JUDGE_MODEL = os.getenv("EVAL_JUDGE_MODEL", "qwen/qwen3.8-27b")
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class JudgeUsage:
    """Thread-safe running total of what the judge itself spent."""

    def __init__(self):
        self._lock = threading.Lock()
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def record(self, prompt_tokens, completion_tokens):
        with self._lock:
            self.calls += 1
            self.prompt_tokens += prompt_tokens
            self.completion_tokens += completion_tokens

    def as_dict(self):
        with self._lock:
            return {
                "model": JUDGE_MODEL,
                "calls": self.calls,
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
            }


usage = JudgeUsage()


def _strip_fence(text):
    return _FENCE.sub("", (text or "").strip()).strip()


def _extract_json(text):
    """First balanced JSON object in the text.

    Judge models wrap JSON in prose or fences often enough that a bare json.loads is a
    reliable source of spurious failures, and a failed parse becomes a zero.
    """
    cleaned = _strip_fence(text)
    with contextlib.suppress(ValueError, TypeError):
        return json.loads(cleaned)
    depth = 0
    start = None
    for index, char in enumerate(cleaned):
        if char == "{":
            if depth == 0:
                start = index
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    return json.loads(cleaned[start:index + 1])
                except (ValueError, TypeError):
                    start = None
    raise ValueError(f"no JSON object in judge output: {cleaned[:200]!r}")


# Groq phrases its hint as "try again in 7.2s" or "try again in 14m24s".
_RETRY_HINT = re.compile(r"try again in (?:(\d+)m)?([\d.]+)s", re.I)

# Reactive backoff is not enough: DeepEval issues several calls per case against a
# 10/min limit, so a run that only retries after refusal spends most of its time being
# refused. Pace below the limit and keep backoff for the longer windows Groq imposes.
MIN_SECONDS_BETWEEN_CALLS = float(os.getenv("EVAL_JUDGE_MIN_INTERVAL", 6.5))
MAX_BACKOFF_SECONDS = float(os.getenv("EVAL_JUDGE_MAX_BACKOFF", 150.0))

_pace_lock = threading.Lock()
_last_call_at = [0.0]


def _wait_turn():
    with _pace_lock:
        gap = time.monotonic() - _last_call_at[0]
        if gap < MIN_SECONDS_BETWEEN_CALLS:
            time.sleep(MIN_SECONDS_BETWEEN_CALLS - gap)
        _last_call_at[0] = time.monotonic()


def _retry_delay(error, attempt):
    match = _RETRY_HINT.search(str(error))
    if match:
        minutes = int(match.group(1) or 0)
        seconds = float(match.group(2))
        return min(minutes * 60 + seconds + 1.0, MAX_BACKOFF_SECONDS)
    return min(2.0 ** attempt, MAX_BACKOFF_SECONDS)


def _complete(prompt, schema=None, temperature=0.0, retries=6):
    instruction = prompt
    if schema is not None:
        instruction = (
            f"{prompt}\n\nRespond with a single JSON object only, no prose and no code "
            f"fence, matching this JSON schema:\n{json.dumps(schema.model_json_schema())}"
        )

    last_error = None
    for attempt in range(retries + 1):
        try:
            _wait_turn()
            response = litellm.completion(
                model=f"groq/{JUDGE_MODEL}",
                messages=[{"role": "user", "content": instruction}],
                temperature=temperature,
            )
            consumption = getattr(response, "usage", None)
            usage.record(
                getattr(consumption, "prompt_tokens", 0) or 0,
                getattr(consumption, "completion_tokens", 0) or 0,
            )
            content = response.choices[0].message.content
            if schema is None:
                return _strip_fence(content)
            return schema(**_extract_json(content))
        except Exception as error:  # noqa: BLE001 - retried with backoff, then surfaced
            last_error = error
            if attempt < retries:
                time.sleep(_retry_delay(error, attempt))
    raise last_error


class GroqJudge:
    """DeepEval-compatible judge. Subclasses DeepEvalBaseLLM lazily so importing this
    module does not require deepeval for the deterministic tiers."""

    def __init__(self, model_name=None):
        self.model_name = model_name or JUDGE_MODEL

    def load_model(self):
        return self

    def generate(self, prompt, schema=None, **_kwargs):
        return _complete(prompt, schema=schema)

    async def a_generate(self, prompt, schema=None, **_kwargs):
        return _complete(prompt, schema=schema)

    def get_model_name(self):
        return self.model_name


def build_judge():
    """GroqJudge as a real DeepEvalBaseLLM subclass, so DeepEval's isinstance checks pass."""
    from deepeval.models import DeepEvalBaseLLM

    # GroqJudge first in the MRO: with DeepEvalBaseLLM first its abstract stubs shadow
    # the concrete implementations and the class stays uninstantiable.
    class _DeepEvalGroqJudge(GroqJudge, DeepEvalBaseLLM):
        def __init__(self):
            GroqJudge.__init__(self)

    return _DeepEvalGroqJudge()
