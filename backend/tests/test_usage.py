"""Counting what the model calls cost.

The free tiers are metered in tokens per model, and the app used to know only a
guess. These tests use each provider's real response shape, with the fields the
APIs actually send, so a count that is wrong here would be wrong in production.
Nothing calls a model.
"""

import os
import threading
from types import SimpleNamespace

import pytest

from app.llm import usage
from app.llm.base import ProviderError
from app.llm.usage import Call


@pytest.fixture(autouse=True)
def fresh_log():
    """Each test starts with its own empty log and leaves none behind."""
    yield usage.start()
    usage._current.set(None)


# --- the arithmetic ---------------------------------------------------------------


def test_a_calls_total_is_what_went_in_plus_what_came_out():
    assert Call("gemini", "m", prompt=5000, output=800).total == 5800


def test_summary_adds_up_overall_and_by_provider_model_and_kind():
    s = usage.summarize(
        [
            Call("gemini", "flash", "generate", prompt=5000, output=1000, thinking=300),
            Call("groq", "big", "generate", prompt=5200, output=2000),
            Call("groq", "small", "review", prompt=900, output=100),
        ]
    )
    assert (s["calls"], s["prompt"], s["output"], s["thinking"], s["total"]) == (3, 11100, 3100, 300, 14200)
    assert s["by_provider"]["groq"]["total"] == 8200
    assert s["by_model"]["groq/small"]["total"] == 1000
    assert s["by_kind"]["review"]["calls"] == 1


def test_models_of_one_provider_are_kept_apart_because_quotas_are_per_model():
    s = usage.summarize([Call("groq", "big", prompt=10, output=1), Call("groq", "small", prompt=20, output=2)])
    assert set(s["by_model"]) == {"groq/big", "groq/small"}


def test_a_refused_call_counts_as_a_request_but_not_as_tokens():
    s = usage.summarize([Call("gemini", "m", prompt=100, output=10), Call("gemini", "m", ok=False)])
    assert (s["calls"], s["failed"], s["total"]) == (2, 1, 110)


def test_no_calls_is_none_not_a_zeroed_summary():
    assert usage.summarize([]) is None
    assert usage.describe(None) == "usage: no model calls"


def test_a_summary_says_when_any_figure_was_only_estimated():
    assert usage.summarize([Call("a", "m", prompt=1, estimated=True)])["estimated"] is True
    assert usage.summarize([Call("a", "m", prompt=1)])["estimated"] is False


def test_the_log_line_names_the_model_and_both_directions():
    line = usage.describe(usage.summarize([Call("gemini", "flash", prompt=5100, output=900)]))
    assert "6,000 tokens" in line and "gemini/flash" in line and "5,100 in + 900 out" in line


@pytest.mark.parametrize("raw, expected", [(12, 12), ("34", 34), (None, 0), ("x", 0), (-5, 0), (3.9, 3)])
def test_a_token_count_from_an_odd_api_value_never_raises(raw, expected):
    assert usage.count(raw) == expected


def test_estimating_is_characters_over_four():
    assert usage.estimate("x" * 400, "y" * 400) == 200


# --- per request, not shared ---------------------------------------------------------


def test_recording_outside_a_request_is_ignored_rather_than_an_error():
    usage._current.set(None)
    usage.record(Call("a", "m"))  # must not raise


def test_concurrent_requests_do_not_mix_their_counts():
    results = {}

    def request(name, tokens):
        calls = usage.start()
        for _ in range(3):
            usage.record(Call(name, "m", prompt=tokens))
        results[name] = usage.summarize(calls)["total"]

    threads = [threading.Thread(target=request, args=(n, t)) for n, t in (("a", 100), ("b", 7))]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results == {"a": 300, "b": 21}


# --- Gemini: the real response shape ----------------------------------------------------


class FakeResponse:
    def __init__(self, payload=None, status=200, text=""):
        self._payload, self.status_code, self.text = payload, status, text

    def json(self):
        return self._payload


def gemini_payload(text="code", **meta):
    out = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    if meta:
        out["usageMetadata"] = meta
    return out


BODY = {"system_instruction": {"parts": [{"text": "s" * 400}]}, "contents": [{"parts": [{"text": "u" * 400}]}]}


def gemini():
    from app.llm.gemini_provider import GeminiProvider

    return GeminiProvider()


def test_gemini_counts_its_hidden_thinking_as_output_because_that_is_what_it_meters(monkeypatch, fresh_log):
    payload = gemini_payload(promptTokenCount=5100, candidatesTokenCount=900, thoughtsTokenCount=2400, totalTokenCount=8400)
    monkeypatch.setattr("requests.post", lambda *a, **k: FakeResponse(payload))
    gemini()._call("gemini-x", BODY)
    (call,) = fresh_log
    assert (call.prompt, call.output, call.thinking) == (5100, 3300, 2400)
    assert call.total == 8400, "must match the totalTokenCount Gemini itself reports"
    assert not call.estimated


def test_gemini_with_no_thinking_reports_just_the_answer(monkeypatch, fresh_log):
    monkeypatch.setattr(
        "requests.post", lambda *a, **k: FakeResponse(gemini_payload(promptTokenCount=100, candidatesTokenCount=40))
    )
    gemini()._call("m", BODY)
    assert (fresh_log[0].output, fresh_log[0].thinking) == (40, 0)


def test_gemini_without_usage_metadata_is_estimated_and_marked(monkeypatch, fresh_log):
    monkeypatch.setattr("requests.post", lambda *a, **k: FakeResponse(gemini_payload(text="y" * 80)))
    gemini()._call("m", BODY)
    call = fresh_log[0]
    assert call.estimated and call.prompt == 200 and call.output == 20


def test_a_refused_gemini_call_is_recorded_with_no_tokens_and_still_raises(monkeypatch, fresh_log):
    monkeypatch.setattr("requests.post", lambda *a, **k: FakeResponse(status=429, text="quota"))
    with pytest.raises(ProviderError):
        gemini()._call("m", BODY)
    assert [(c.ok, c.total) for c in fresh_log] == [(False, 0)]


def test_a_gemini_timeout_is_recorded_too(monkeypatch, fresh_log):
    import requests

    def boom(*a, **k):
        raise requests.Timeout("slow")

    monkeypatch.setattr("requests.post", boom)
    with pytest.raises(ProviderError):
        gemini()._call("m", BODY)
    assert fresh_log[0].ok is False


def test_gemini_marks_a_review_as_a_review(monkeypatch, fresh_log):
    monkeypatch.setattr("requests.post", lambda *a, **k: FakeResponse(gemini_payload(promptTokenCount=1, candidatesTokenCount=1)))
    gemini()._call("m", BODY, "review")
    assert fresh_log[0].kind == "review"


# --- Groq ------------------------------------------------------------------------------------


def groq_response(content="code", usage_obj="default", finish="stop"):
    if usage_obj == "default":
        usage_obj = SimpleNamespace(
            prompt_tokens=5200,
            completion_tokens=2100,
            completion_tokens_details=SimpleNamespace(reasoning_tokens=1500),
        )
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=finish)], usage=usage_obj
    )


class FakeGroqClient:
    def __init__(self, *outcomes):
        self._outcomes = list(outcomes)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


REQUEST = [{"role": "system", "content": "s" * 400}, {"role": "user", "content": "u" * 400}]


def groq():
    from app.llm.groq_provider import GroqProvider

    return GroqProvider()


def test_groq_counts_what_it_reports_and_keeps_reasoning_inside_output(fresh_log):
    groq()._complete(FakeGroqClient(groq_response()), "big", REQUEST, patient=False, low_effort=False)
    (call,) = fresh_log
    assert (call.prompt, call.output, call.thinking) == (5200, 2100, 1500)
    assert call.provider == "groq" and call.model == "big" and not call.estimated


def test_groq_with_no_usage_is_estimated_and_marked(fresh_log):
    groq()._complete(FakeGroqClient(groq_response("y" * 80, usage_obj=None)), "m", REQUEST, patient=False, low_effort=False)
    call = fresh_log[0]
    assert call.estimated and call.prompt == 200 and call.output == 20


def test_groq_without_reasoning_details_still_counts(fresh_log):
    plain = SimpleNamespace(prompt_tokens=100, completion_tokens=50)
    groq()._complete(FakeGroqClient(groq_response(usage_obj=plain)), "m", REQUEST, patient=False, low_effort=False)
    assert (fresh_log[0].output, fresh_log[0].thinking) == (50, 0)


def test_groq_review_is_recorded_as_a_review(fresh_log):
    groq()._complete(FakeGroqClient(groq_response()), "small", REQUEST, patient=False, low_effort=False, kind="review")
    assert fresh_log[0].kind == "review"


def test_a_too_large_request_is_recorded_as_a_failed_call_and_raises(fresh_log):
    with pytest.raises(ProviderError):
        groq()._complete(
            FakeGroqClient(RuntimeError("413 request too large")), "m", REQUEST, patient=False, low_effort=False
        )
    assert [(c.ok, c.total) for c in fresh_log] == [(False, 0)]


def test_each_rate_limited_retry_is_its_own_recorded_request(monkeypatch, fresh_log):
    class FakeRateLimit(Exception):
        pass

    monkeypatch.setattr("groq.RateLimitError", FakeRateLimit)
    monkeypatch.setattr("time.sleep", lambda s: None)
    client = FakeGroqClient(FakeRateLimit("per minute"), FakeRateLimit("per minute"), groq_response())
    groq()._complete(client, "m", REQUEST, patient=True, low_effort=False)
    assert [c.ok for c in fresh_log] == [False, False, True], "three requests were made, and all three count"


def test_a_daily_limit_is_recorded_once_and_not_retried(monkeypatch, fresh_log):
    class FakeRateLimit(Exception):
        pass

    monkeypatch.setattr("groq.RateLimitError", FakeRateLimit)
    monkeypatch.setattr("time.sleep", lambda s: None)
    with pytest.raises(ProviderError):
        groq()._complete(FakeGroqClient(FakeRateLimit("limit per day reached")), "m", REQUEST, patient=True, low_effort=False)
    assert len(fresh_log) == 1


def test_groq_generate_labels_the_review_model_call_as_a_review(monkeypatch, fresh_log):
    import groq as groq_module

    client = FakeGroqClient(groq_response())
    monkeypatch.setattr(groq_module, "Groq", lambda **kw: client)
    provider = groq()
    provider.api_key = "test"
    provider.generate("system", [{"role": "user", "content": "check"}], review=True)
    assert fresh_log[0].kind == "review" and fresh_log[0].model == provider.review_model


# --- Ollama ------------------------------------------------------------------------------------


def test_ollama_counts_from_its_own_field_names(monkeypatch, fresh_log):
    from app.llm.ollama_provider import OllamaProvider

    payload = {"message": {"content": "code"}, "prompt_eval_count": 3000, "eval_count": 700}
    monkeypatch.setattr("requests.post", lambda *a, **k: SimpleNamespace(raise_for_status=lambda: None, json=lambda: payload))
    assert OllamaProvider().generate("s", [{"role": "user", "content": "u"}]) == "code"
    call = fresh_log[0]
    assert (call.provider, call.prompt, call.output, call.estimated) == ("ollama", 3000, 700, False)


def test_an_ollama_failure_is_recorded(monkeypatch, fresh_log):
    from app.llm.ollama_provider import OllamaProvider

    def boom(*a, **k):
        raise ConnectionError("not running")

    monkeypatch.setattr("requests.post", boom)
    with pytest.raises(ProviderError):
        OllamaProvider().generate("s", [{"role": "user", "content": "u"}])
    assert fresh_log[0].ok is False


# --- the request: totals reach the response ---------------------------------------------------


def post_generate(monkeypatch, router_generate, prompt="a plate with two holes"):
    from fastapi.testclient import TestClient

    from app import main
    from app.cad.executor import ExecutionResult

    monkeypatch.setattr(main.router, "generate", router_generate)
    # Stops the request at the CAD step, so no kernel is needed to test the counting.
    monkeypatch.setattr(
        main, "run_build123d_code", lambda *a, **k: ExecutionResult(ok=False, code="", error="stopped", retryable=False)
    )
    headers = {"X-App-Password": os.environ["APP_PASSWORD"]} if os.environ.get("APP_PASSWORD") else {}
    return TestClient(main.app).post("/api/generate", json={"prompt": prompt, "history": []}, headers=headers).json()


def test_a_requests_response_carries_what_its_model_calls_cost(monkeypatch):
    def fake(system_prompt, messages, images=None, prefer=None):
        usage.record(Call("gemini", "flash", "generate", prompt=5100, output=1200, thinking=400))
        return "```python\nresult = Box(1, 1, 1)\n```", "gemini"

    data = post_generate(monkeypatch, fake)
    assert data["usage"]["total"] == 6300
    assert data["usage"]["by_model"]["gemini/flash"]["calls"] == 1


def test_every_attempt_adds_to_the_same_total(monkeypatch):
    # A failed build is retried, and the retry's calls count towards the same request.
    def fake(system_prompt, messages, images=None, prefer=None):
        usage.record(Call("groq", "big", "generate", prompt=5000, output=2000))
        return "```python\nresult = Box(1, 1, 1)\n```", "groq"

    data = post_generate(monkeypatch, fake)
    assert data["usage"]["calls"] >= 1 and data["usage"]["total"] == 7000 * data["usage"]["calls"]


def test_a_request_that_calls_no_model_has_no_usage(monkeypatch):
    data = post_generate(monkeypatch, lambda *a, **k: ("", "x"), prompt="")
    assert data["ok"] is False and data["usage"] is None
