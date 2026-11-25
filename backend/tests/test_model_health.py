"""A model that just failed in a lasting way is skipped, not re-tried by every request.

The live finding: with Gemini's primary model out of its daily allowance, the next
two models each hung for the 60-second timeout before a third answered, on every
request. These pin the fix without calling any model.
"""

import pytest

from app.llm import base
from app.llm.base import ChainTimeUp, ModelHealth, ProviderError, cooldown_for, first_answer, parse_wait


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture(autouse=True)
def fresh_global_health():
    base.HEALTH._until.clear()
    yield
    base.HEALTH._until.clear()


def test_parse_wait_reads_the_ways_providers_say_it():
    assert parse_wait("Please retry in 19m49.727999999s.") == pytest.approx(19 * 60 + 49.728)
    assert parse_wait("rate limit. try again in ~4h") == 4 * 3600
    assert parse_wait('"retryDelay": "58s"') == 58
    assert parse_wait("Try again in 1h2m3s") == 3723
    assert parse_wait("something else entirely") is None


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Gemini returned 429 (m): quota exceeded GenerateRequestsPerDay, retry in 2h", 7200),
        ("Gemini returned 429 (m): RESOURCE_EXHAUSTED", 60),
        ("Gemini returned 429 (m): rate limit, retry in 25s", 25),
        ("Gemini request failed (m): Read timed out. (read timeout=60)", 300),
        ("Gemini returned 503 (m): The model is overloaded", 30),
        ("Gemini returned 404 (m): model not found", 3600),
        ("Gemini returned 400 (m): API key not valid", 0),
        ("Groq call failed (m): Error code: 413 - request too large", 0),
    ],
)
def test_which_failures_earn_a_rest(message, expected):
    assert cooldown_for(ProviderError(message)) == expected


def test_a_cooldown_is_capped():
    assert cooldown_for(ProviderError("429 per day, try again in 400h")) == 6 * 3600


def test_a_short_retry_hint_is_not_trusted_below_ten_seconds():
    assert cooldown_for(ProviderError("429 rate limit, retry in 1s")) == 10


def test_the_second_request_skips_the_model_that_just_hung():
    clock = Clock()
    health = ModelHealth(clock)
    asked = []

    def ask(model, last):
        asked.append(model)
        if model == "dead":
            raise ProviderError("Gemini request failed (dead): Read timed out.")
        return f"answer from {model}"

    assert first_answer(["a", "dead", "c"], ask, health) == "answer from a"  # a answers first
    asked.clear()
    health.note("a", ProviderError("429 RESOURCE_EXHAUSTED per day, retry in 4h"))

    assert first_answer(["a", "dead", "c"], ask, health) == "answer from c"
    assert asked == ["dead", "c"]  # a is resting; dead is tried once and learned
    asked.clear()

    assert first_answer(["a", "dead", "c"], ask, health) == "answer from c"
    assert asked == ["c"], "neither the exhausted model nor the one that hung is asked again"


def test_a_model_is_asked_again_once_its_rest_is_over():
    clock = Clock()
    health = ModelHealth(clock)
    health.note("a", ProviderError("429 rate limit, retry in 60s"))
    asked = []

    def ask(model, last):
        asked.append(model)
        return model

    assert first_answer(["a", "b"], ask, health) == "b"
    clock.now += 61
    assert first_answer(["a", "b"], ask, health) == "a"
    assert asked == ["b", "a"]


def test_a_model_that_answers_is_forgiven():
    clock = Clock()
    health = ModelHealth(clock)
    health.note("a", ProviderError("Read timed out"))
    health.recovered("a")
    assert health.resting("a") is None


def test_when_every_model_is_resting_it_fails_at_once_with_the_first_error():
    health = ModelHealth(Clock())
    health.note("a", ProviderError("Gemini returned 429 (a): per day, retry in 3h"))
    health.note("b", ProviderError("Gemini request failed (b): Read timed out."))

    def ask(model, last):
        raise AssertionError("nothing should be called")

    with pytest.raises(ProviderError, match=r"\(a\)"):
        first_answer(["a", "b"], ask, health)


def test_errors_belonging_to_one_request_are_not_remembered():
    health = ModelHealth(Clock())

    def ask(model, last):
        raise ProviderError("Groq call failed (a): Error code: 413 - request too large")

    with pytest.raises(ProviderError):
        first_answer(["a", "b"], ask, health)
    assert health.resting("a") is None, "a prompt that was too big says nothing about the next prompt"


def test_a_bad_key_on_the_main_model_still_raises_at_once():
    health = ModelHealth(Clock())
    asked = []

    def ask(model, last):
        asked.append(model)
        raise ProviderError("Gemini returned 400 (a): API key not valid")

    with pytest.raises(ProviderError, match="API key"):
        first_answer(["a", "b", "c"], ask, health)
    assert asked == ["a"]


def test_running_out_of_time_stops_the_chain_without_resting_the_model():
    health = ModelHealth(Clock())
    asked = []

    def ask(model, last):
        asked.append(model)
        if model == "b":
            raise ChainTimeUp("Gemini timed out: no time left to try b")
        raise ProviderError("Gemini returned 429 (a): RESOURCE_EXHAUSTED")

    with pytest.raises(ProviderError):
        first_answer(["a", "b", "c"], ask, health)
    assert asked == ["a", "b"], "c is not tried once the time is spent"
    assert health.resting("b") is None, "b was not at fault; it just never got a turn"


def test_the_chain_does_not_exceed_its_time(monkeypatch):
    """Two models that hang for their whole timeout cannot take a user past the budget."""
    from app.llm import gemini_provider
    from app.llm.gemini_provider import GeminiProvider

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("GEMINI_CHAIN_SECONDS", "90")
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", "60")
    provider = GeminiProvider()
    provider.models = ["m1", "m2", "m3", "m4"]

    clock = Clock()
    monkeypatch.setattr(gemini_provider.time, "time", clock)
    calls = []

    def call(model, body, kind="generate", timeout=None):
        calls.append((model, timeout))
        if model == "m1":  # out of allowance: refuses instantly, as in the live incident
            raise ProviderError("Gemini returned 429 (m1): RESOURCE_EXHAUSTED per day, retry in 4h")
        clock.now += timeout  # the others hang for exactly as long as they are allowed
        raise ProviderError(f"Gemini request failed ({model}): Read timed out.")

    monkeypatch.setattr(provider, "_call", call)

    with pytest.raises(ProviderError):
        provider.generate("system", [{"role": "user", "content": "hi"}])

    assert calls == [("m1", 60), ("m2", 60), ("m3", 30)], "m4 gets no turn: under 8 s would be left"
    assert clock.now - 1000.0 <= 90

    # And the next request goes back to none of the three.
    calls.clear()
    with pytest.raises(ProviderError):
        provider.generate("system", [{"role": "user", "content": "hi"}])
    assert [m for m, _ in calls] == ["m4"]
