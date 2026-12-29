"""Unit tests for the Groq-backed DeepEval judge.

No network: these cover the parsing and pacing that decide whether a judged run
produces real scores or silent zeros.
"""

import pytest

from evals import judge


def test_extract_json_handles_a_bare_object():
    assert judge._extract_json('{"score": 1}') == {"score": 1}


def test_extract_json_strips_a_code_fence():
    assert judge._extract_json('```json\n{"score": 0.5}\n```') == {"score": 0.5}


def test_extract_json_finds_an_object_wrapped_in_prose():
    text = 'Sure! Here is my verdict:\n{"verdict": "yes", "n": 2}\nHope that helps.'
    assert judge._extract_json(text) == {"verdict": "yes", "n": 2}


def test_extract_json_handles_nested_braces():
    text = 'noise {"outer": {"inner": 1}} trailing'
    assert judge._extract_json(text) == {"outer": {"inner": 1}}


def test_extract_json_skips_a_malformed_object_and_takes_the_next():
    text = '{not json at all} then {"ok": true}'
    assert judge._extract_json(text) == {"ok": True}


def test_extract_json_raises_when_there_is_no_object():
    with pytest.raises(ValueError, match="no JSON object"):
        judge._extract_json("the model refused to answer")


@pytest.mark.parametrize("message,expected", [
    ("Rate limit reached. Please try again in 7.2s", 8.2),
    ("Rate limit reached. Please try again in 14m24s", 865.0),
    ("Rate limit reached. Please try again in 0.5s", 1.5),
])
def test_retry_delay_parses_both_hint_formats(message, expected, monkeypatch):
    """Groq writes the short wait as seconds and the long one as minutes+seconds.
    Parsing only the first format made the harness give up on every long window."""
    monkeypatch.setattr(judge, "MAX_BACKOFF_SECONDS", 10_000.0)
    assert judge._retry_delay(Exception(message), 0) == pytest.approx(expected)


def test_retry_delay_is_capped():
    delay = judge._retry_delay(Exception("try again in 99m0s"), 0)
    assert delay <= judge.MAX_BACKOFF_SECONDS


def test_retry_delay_falls_back_to_exponential_without_a_hint():
    assert judge._retry_delay(Exception("boom"), 0) == 1.0
    assert judge._retry_delay(Exception("boom"), 3) == 8.0


def test_wait_turn_paces_calls(monkeypatch):
    """Without proactive pacing the judge spends the run being refused rather than
    answering, because DeepEval issues several calls per case against a 10/min limit."""
    slept = []
    clock = [100.0]
    monkeypatch.setattr(judge.time, "sleep", slept.append)
    monkeypatch.setattr(judge.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(judge, "MIN_SECONDS_BETWEEN_CALLS", 6.0)
    judge._last_call_at[0] = 0.0

    judge._wait_turn()
    assert slept == [], "first call after a long idle must not wait"

    judge._wait_turn()
    assert slept == [6.0], "an immediate second call must wait the full interval"

    clock[0] += 10.0
    judge._wait_turn()
    assert slept == [6.0], "a call after the interval has elapsed must not wait"


def test_judge_usage_accumulates():
    usage = judge.JudgeUsage()
    usage.record(10, 5)
    usage.record(1, 2)
    snapshot = usage.as_dict()
    assert snapshot["calls"] == 2
    assert snapshot["prompt_tokens"] == 11
    assert snapshot["completion_tokens"] == 7


def test_strip_fence_leaves_plain_text_alone():
    assert judge._strip_fence("  plain  ") == "plain"
