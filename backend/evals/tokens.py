"""Where the input tokens go, without calling a model.

    python -m evals.tokens                         the prompt by section, and each eval case's input
    python -m evals.tokens --calibrate FILE        also compare the estimate with a live run's real counts

Every request begins with the same instructions, and on Groq's free tier (8,000
tokens a minute) their size decides how much of a minute one generation takes.
These figures are estimates, characters over four, which costs nothing; the real
counts arrive with each live run (see llm/usage.py), and --calibrate says how far
off the estimate is so the free view can be trusted, or corrected.
"""

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROQ_TOKENS_PER_MINUTE = 8000


def estimate(text: str) -> int:
    return len(text) // 4


_HEADING = re.compile(r"^(?:[A-Z][^\n]{3,90}:|[A-Z][A-Za-z ,'/&()\-—]{3,70}—.*:)\s*$")


def prompt_sections(text: str) -> list[tuple[str, int]]:
    """The prompt cut at its headings, as (title, estimated tokens), biggest first."""
    parts: list[tuple[str, list[str]]] = [("(opening)", [])]
    for line in text.split("\n"):
        if _HEADING.match(line):
            parts.append((line.strip()[:64], [line]))  # a heading is part of its own section
        else:
            parts[-1][1].append(line)
    sized = [(title, estimate("\n".join(body))) for title, body in parts]
    return sorted((p for p in sized if p[1] > 0), key=lambda p: -p[1])


def calibration(rows: list[dict], estimates: dict[str, int]) -> dict | None:
    """Estimated against reported input tokens, from runs with exactly one model call.

    A request with a repair carries the earlier code in its input, which the
    estimate here doesn't include, so only single-call rows are comparable.
    """
    pairs = []
    for r in rows:
        u = r.get("usage")
        if not u or u.get("estimated") or u.get("calls") != 1 or r["id"] not in estimates:
            continue
        if set(u.get("by_kind", {})) - {"generate"}:
            continue
        pairs.append((estimates[r["id"]], u["prompt"]))
    if not pairs:
        return None
    guessed, real = sum(g for g, _ in pairs), sum(a for _, a in pairs)
    return {"cases": len(pairs), "estimated": guessed, "reported": real, "ratio": real / guessed if guessed else 0.0}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="evals.tokens", description=__doc__.split("\n\n")[0])
    p.add_argument("--calibrate", metavar="FILE", help="a saved live run, to compare its real counts with the estimate")
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # the prompt's headings contain em dashes

    sys.path.insert(0, str(HERE.parent))
    from app.cad.prompts import FULL_SYSTEM_PROMPT, SYSTEM_PROMPT, system_prompt_for
    from evals.cases import CASES

    base, full = estimate(SYSTEM_PROMPT), estimate(FULL_SYSTEM_PROMPT)
    print(f"The instructions sent with every request: about {base:,} tokens "
          f"({full:,} with every optional section; PROMPT_DIET=0 sends all of them)")
    print("The whole prompt, by section:")
    for title, tokens in prompt_sections(FULL_SYSTEM_PROMPT)[:12]:
        print(f"  {tokens:>5,}  {100 * tokens / full:>3.0f}%  {title}")

    per_case = {c.id: estimate(system_prompt_for(c.prompt)) + estimate(c.prompt) for c in CASES}
    extra = [estimate(system_prompt_for(c.prompt)) - base for c in CASES]
    print(f"\nAn eval prompt's input: {min(per_case.values()):,} to {max(per_case.values()):,} tokens "
          f"(mean {sum(per_case.values()) // len(per_case):,}); "
          f"{sum(1 for e in extra if e == 0)} of {len(CASES)} pay for nothing beyond the basics")
    room = GROQ_TOKENS_PER_MINUTE - sum(per_case.values()) // len(per_case)
    print(f"On Groq's {GROQ_TOKENS_PER_MINUTE:,} a minute that leaves about {room:,} tokens for the reply, and for "
          f"anything else in the same minute; a second request inside that minute is rate-limited and has to wait.")

    if args.calibrate:
        rows = json.loads(Path(args.calibrate).read_text(encoding="utf-8"))["results"]
        c = calibration(rows, per_case)
        if not c:
            print("\nNo single-call rows with reported counts in that file, so there is nothing to calibrate against yet.")
        else:
            off = 100 * (c["ratio"] - 1)
            print(f"\nCalibration over {c['cases']} single-call case(s): estimated {c['estimated']:,}, "
                  f"the providers reported {c['reported']:,}: the real input is {abs(off):.0f}% "
                  f"{'higher' if off > 0 else 'lower'} than characters / 4 says.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
