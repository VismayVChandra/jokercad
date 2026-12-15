"""Pinning the router to one provider, for measurement.

A baseline that asked for Gemini and was quietly answered by Groq would be
attributed to the wrong model and would spend the wrong quota, so the pin has to
mean exactly one provider and an error when it can't be honoured.
"""

import pytest

from app.llm.base import LLMProvider, ProviderError
from app.llm.router import LLMRouter


class Stub(LLMProvider):
    def __init__(self, name, configured=True, fail=False):
        self.name = name
        self._configured = configured
        self._fail = fail
        self.calls = 0

    def is_configured(self):
        return self._configured

    def generate(self, system_prompt, messages, review=False, **kw):
        self.calls += 1
        if self._fail:
            raise ProviderError(f"{self.name} is rate limited")
        return f"answer from {self.name}"


def router_of(*providers):
    r = LLMRouter.__new__(LLMRouter)
    r.providers = list(providers)
    r.review_providers = list(providers)
    r.vision_providers = list(providers)
    return r


def test_only_removes_every_other_provider_from_every_list():
    a, b = Stub("gemini"), Stub("groq")
    r = router_of(a, b)
    r.only("gemini")
    assert r.providers == r.review_providers == r.vision_providers == [a]


def test_a_pinned_provider_that_fails_is_not_rescued_by_another():
    gemini, groq = Stub("gemini", fail=True), Stub("groq")
    r = router_of(gemini, groq)
    r.only("gemini")
    with pytest.raises(Exception):
        r.generate("system", [{"role": "user", "content": "hi"}])
    assert groq.calls == 0, "the pin must not spend another provider's quota"


def test_without_the_pin_the_fallback_still_works():
    # The other half: serving is unchanged.
    gemini, groq = Stub("gemini", fail=True), Stub("groq")
    text, used = router_of(gemini, groq).generate("system", [{"role": "user", "content": "hi"}])
    assert (text, used) == ("answer from groq", "groq")


def test_an_unknown_provider_is_refused():
    with pytest.raises(ValueError, match="No provider called"):
        router_of(Stub("gemini")).only("claude")


def test_an_unconfigured_provider_is_refused_rather_than_run_empty():
    with pytest.raises(ValueError, match="not configured"):
        router_of(Stub("groq", configured=False)).only("groq")
