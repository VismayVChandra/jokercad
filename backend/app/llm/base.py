import re
import time
from abc import ABC, abstractmethod


class ProviderError(Exception):
    """Raised when a provider fails or is unavailable, so the router can fall through."""


def model_chain(primary: str, fallbacks: str) -> list[str]:
    """The primary model followed by the comma-separated fallbacks, without repeats."""
    names = [primary, *fallbacks.split(",")]
    return list(dict.fromkeys(n.strip() for n in names if n.strip()))


def is_rate_limit(error: Exception) -> bool:
    text = str(error).lower()
    return any(s in text for s in ("429", "rate limit", "rate_limit", "resource_exhausted"))


class ChainTimeUp(ProviderError):
    """The time set aside for trying models is spent; stop trying more."""


_UNITS = {"h": 3600.0, "m": 60.0, "s": 1.0}

# How long to leave a model alone after it fails in a way that says it will keep
# failing for a while. Errors that belong to one request (a bad key, a prompt
# that is too large) are not here: another request may well succeed.
_TIMEOUT_COOLDOWN = 300.0
_OVERLOAD_COOLDOWN = 30.0
_MINUTE_LIMIT_COOLDOWN = 60.0
_GONE_COOLDOWN = 3600.0
_LONGEST_COOLDOWN = 6 * 3600.0


def parse_wait(text: str) -> float | None:
    """Seconds a provider says to wait ('retry in 19m49.7s', 'try again in ~4h'), if it says."""
    match = re.search(r"(?:try again|retry)(?:Delay\W+|\s+in\s+~?)([0-9hms.]+)", text, re.IGNORECASE)
    if not match:
        return None
    parts = re.findall(r"([0-9.]+)([hms])", match.group(1).lower())
    seconds = sum(float(n) * _UNITS[u] for n, u in parts if n.replace(".", "", 1).isdigit())
    return seconds or None


def cooldown_for(error: Exception) -> float:
    """How long a model should be skipped after this error; 0 when it should not be."""
    text = str(error).lower()
    if "per day" in text or "perday" in text:
        return min(parse_wait(text) or 3600.0, _LONGEST_COOLDOWN)
    if is_rate_limit(error):
        return min(max(parse_wait(text) or _MINUTE_LIMIT_COOLDOWN, 10.0), _LONGEST_COOLDOWN)
    if "timed out" in text or "timeout" in text:
        return _TIMEOUT_COOLDOWN
    if re.search(r"\b(500|502|503|504)\b", text) or "overloaded" in text or "unavailable" in text:
        return _OVERLOAD_COOLDOWN
    if re.search(r"\b404\b", text) or "not_found" in text or "no longer available" in text:
        return _GONE_COOLDOWN
    return 0.0


class ModelHealth:
    """Remembers which models just failed, so the next request doesn't pay for it again.

    The fallback chain used to rediscover a dead model on every request: with the
    primary out of its daily allowance, two models after it each hung for the
    full timeout before a third answered, about two minutes of a user waiting,
    every time. A model that has just timed out or said "try again in 4h" is left
    alone until then. State lives in the process, so on a serverless host each warm
    instance learns for itself, which still removes the repeat waits.
    """

    def __init__(self, clock=time.time):
        self._clock = clock
        self._until: dict[str, tuple[float, ProviderError]] = {}

    def note(self, model: str, error: ProviderError) -> None:
        seconds = cooldown_for(error)
        if seconds > 0:
            self._until[model] = (self._clock() + seconds, error)

    def recovered(self, model: str) -> None:
        self._until.pop(model, None)

    def resting(self, model: str) -> ProviderError | None:
        """The error that put the model aside, while it is still aside."""
        entry = self._until.get(model)
        if entry and entry[0] > self._clock():
            return entry[1]
        self._until.pop(model, None)
        return None


HEALTH = ModelHealth()


def first_answer(models: list[str], ask, health: ModelHealth | None = None) -> str:
    """Calls ask(model, is_last) for each model until one answers.

    Free tiers limit each model separately, so when one model's allowance runs
    out, the next takes over. The main model's other errors (a bad key, a
    request that's too large) are raised at once: another model won't help.
    If every model fails, the main model's error is the one reported.

    A model that recently failed in a way that will last (out of allowance, timed
    out, gone) is skipped, not asked again, until the cooldown ends; if every
    model is resting, the first one's error is raised without waiting for anything.
    """
    health = HEALTH if health is None else health
    first_error = None
    for i, model in enumerate(models):
        resting = health.resting(model)
        if resting is not None:
            first_error = first_error or resting
            continue
        try:
            answer = ask(model, i == len(models) - 1)
        except ChainTimeUp as e:
            first_error = first_error or e
            break
        except ProviderError as e:
            health.note(model, e)
            if i == 0 and not is_rate_limit(e):
                raise
            first_error = first_error or e
            continue
        health.recovered(model)
        return answer
    raise first_error


def approx_tokens(*texts: str) -> int:
    """Rough token count: fine for deciding what to drop, never for billing."""
    return sum(len(str(t)) for t in texts) // 4


def fit_messages(system_prompt: str, messages: list[dict], budget: int) -> list[dict]:
    """Drops the oldest exchanges until the request fits one provider's budget.

    Budgets differ by an order of magnitude between free tiers, so this is
    applied per provider rather than once for everyone: trimming a request to
    the smallest provider's size and then sending it to a larger one throws
    away context that provider would happily have read. The latest exchange is
    always kept, even when it alone is over budget — a request that big is
    better sent and refused (the router then falls through to a provider with
    room) than silently emptied.
    """
    if budget <= 0:
        return messages
    kept = list(messages)
    while len(kept) > 2 and approx_tokens(system_prompt, *(m["content"] for m in kept)) > budget:
        kept = kept[2:]
    return kept


class LLMProvider(ABC):
    name: str
    # Roughly how many tokens of prompt this provider will take in one request.
    # Overridden per provider, because the free tiers are nothing like each
    # other: Groq refuses anything over 8k outright, Gemini reads a whole file.
    input_budget: int = 8000

    @abstractmethod
    def is_configured(self) -> bool:
        """Whether this provider has what it needs (API key, reachable host) to attempt a call."""

    @abstractmethod
    def generate(self, system_prompt: str, messages: list[dict], review: bool = False) -> str:
        """messages is a list of {"role": "user"|"assistant", "content": str}. Returns raw text.

        review=True marks a quick, optional check of a built part: a provider may use a
        smaller model for it and shouldn't spend time waiting out rate limits.
        """
