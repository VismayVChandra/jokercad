"""What each model call actually cost, as the provider reported it.

The free tiers are metered in tokens, per model, per minute and per day, and until
now the only figure the app had was a guess (characters divided by four). Every
provider's API reports the real counts with its answer, so providers record them
here as they go, and a request collects what its calls cost: where the quota went,
which model it came out of, and how much of it was input.

Recording is per request, through a context variable, so concurrent requests
don't mix their counts, and calls made outside a request (a test, a script) are
simply not recorded. Nothing here can fail a call: a count that can't be read is
estimated and marked as an estimate.
"""

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class Call:
    provider: str
    model: str
    kind: str = "generate"  # "generate", or "review" for the post-build check
    prompt: int = 0
    # Everything the model wrote, reasoning included: that is how both Groq and
    # Gemini meter it, and so what the quota actually loses.
    output: int = 0
    thinking: int = 0  # the part of `output` spent reasoning, when the provider says
    seconds: float = 0.0
    ok: bool = True  # False for a refused or failed call; it still counted as a request
    estimated: bool = False  # True when the provider gave no count and this is characters / 4

    @property
    def total(self) -> int:
        return self.prompt + self.output


_current: ContextVar[list | None] = ContextVar("llm_usage", default=None)


def start() -> list:
    """Begins collecting for the current request and returns the list it fills."""
    calls: list = []
    _current.set(calls)
    return calls


def record(call: Call) -> None:
    calls = _current.get()
    if calls is not None:
        calls.append(call)


def estimate(*texts: str) -> int:
    """Characters over four: only for a call whose provider reported nothing."""
    return sum(len(str(t)) for t in texts) // 4


def count(value) -> int:
    """A token count from whatever the API sent, which may be missing, None or odd."""
    try:
        return max(int(value), 0)
    except (TypeError, ValueError):
        return 0


def _bucket() -> dict:
    return {"calls": 0, "failed": 0, "prompt": 0, "output": 0, "thinking": 0, "total": 0}


def _add(bucket: dict, call: Call) -> None:
    bucket["calls"] += 1
    bucket["failed"] += 0 if call.ok else 1
    bucket["prompt"] += call.prompt
    bucket["output"] += call.output
    bucket["thinking"] += call.thinking
    bucket["total"] += call.total


def summarize(calls: list) -> dict | None:
    """Totals for a request's calls, overall and by provider, model and kind.

    By model matters most: both free tiers meter each model separately, so "Gemini
    used 40k tokens" is less useful than which Gemini model, and review calls run
    on a different model from generation on purpose.
    """
    if not calls:
        return None
    overall, by_provider, by_model, by_kind = _bucket(), {}, {}, {}
    for call in calls:
        _add(overall, call)
        _add(by_provider.setdefault(call.provider, _bucket()), call)
        _add(by_model.setdefault(f"{call.provider}/{call.model}", _bucket()), call)
        _add(by_kind.setdefault(call.kind, _bucket()), call)
    return {
        **overall,
        "estimated": any(c.estimated for c in calls),
        "by_provider": by_provider,
        "by_model": by_model,
        "by_kind": by_kind,
    }


def describe(summary: dict | None) -> str:
    """One log line: what the request cost and where."""
    if not summary:
        return "usage: no model calls"
    parts = ", ".join(
        f"{name} {b['calls']} call(s) {b['prompt']:,} in + {b['output']:,} out"
        for name, b in summary["by_model"].items()
    )
    note = " (some estimated)" if summary["estimated"] else ""
    return f"usage: {summary['total']:,} tokens over {summary['calls']} call(s){note}: {parts}"
