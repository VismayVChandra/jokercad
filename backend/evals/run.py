"""Run the eval cases through the real generation pipeline and report how often it gets them right.

Run it from the backend folder:

    python -m evals.run --dry-run                 free: stands the reference solutions in for the
                                                  model, to prove the pipeline and the scorer work
    python -m evals.run --tier easy --limit 5     a few real generations
    python -m evals.run --provider gemini --yes   everything, on one provider
    python -m evals.run --compare results/a.json results/b.json

A live run spends your free-tier quota: every call carries the ~3,000 to 5,100-token
instructions, Groq allows about 200,000 tokens a day (shared with anything else
using the key), and a repair is another call. The run reports what it actually
cost, per case and by model. It asks for --yes before running more than a handful
of cases so a stray command can't use a day's allowance. Review calls are off by
default, because what is being measured is the first answer; --review turns them
on to measure the pipeline as users get it.

Results are written to evals/results/ (not committed), so a change to a prompt or
a model can be compared with what came before.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
LIVE_CASES_WITHOUT_CONFIRMATION = 5


def _git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=HERE, timeout=10
        ).stdout.strip()
    except Exception:
        return ""


def _parse(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="evals.run", description=__doc__.split("\n\n")[0])
    p.add_argument("--tier", choices=["easy", "medium", "hard"], help="only this tier")
    p.add_argument("--ids", help="comma-separated case ids")
    p.add_argument("--limit", type=int, help="stop after this many cases")
    p.add_argument("--provider", help="ask this provider first (gemini, groq, ollama)")
    p.add_argument("--delay", type=float, help="seconds between live cases (default 12, for per-minute limits)")
    p.add_argument(
        "--strict",
        action="store_true",
        help="with --provider: use ONLY that provider, no fallback, so a result belongs to it and "
        "no other provider's quota is spent",
    )
    p.add_argument("--review", action="store_true", help="keep the post-build review on, as users get it")
    p.add_argument("--dry-run", action="store_true", help="use each case's reference solution instead of a model")
    p.add_argument("--yes", action="store_true", help="confirm a live run of more than a few cases")
    p.add_argument("--label", help="name for the results file")
    p.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"), help="compare two saved runs and exit")
    p.add_argument("--resume", metavar="FILE", help="carry on a saved run, skipping the cases it already has")
    p.add_argument("--show", metavar="FILE", help="print a saved run's failures, with the code the model wrote, and exit")
    p.add_argument("--lines", type=int, default=40, help="with --show: how many lines of code to print per failure")
    return p.parse_args(argv)


def _load(path: str) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["results"]


def main(argv: list[str] | None = None) -> int:
    args = _parse(sys.argv[1:] if argv is None else argv)

    from evals.report import compare, format_summary, format_usage, summarise

    if args.compare:
        print("\n".join(compare(_load(args.compare[0]), _load(args.compare[1]))))
        return 0

    if args.show:
        from evals.cases import BY_ID

        rows = _load(args.show)
        bad = [r for r in rows if not r["passed"]]
        print("\n".join(format_summary(summarise(rows))))
        for line in format_usage(rows):
            print(line)
        for r in bad:
            print(f"\n=== {r['id']} ({r['tier']}): tries={r['attempts']} provider={r['provider'] or '-'}")
            print("prompt:  ", BY_ID[r["id"]].prompt if r["id"] in BY_ID else "?")
            for f in r["failures"]:
                print("failed:  ", f)
            m = r.get("measured")
            if m:
                print("measured:", [round(v, 2) for v in m.get("size", [])], f"vol={m.get('volume', 0):,.0f}",
                      "holes=" + str([(h["kind"][0], h["diameter"]) for h in m.get("holes", [])][:12]))
            code = (r.get("code") or "").splitlines()
            if code:
                print(f"code ({len(code)} lines, first {min(len(code), args.lines)}):")
                print("\n".join("    " + line for line in code[: args.lines]))
        if not bad:
            print("\nNo failures.")
        return 0

    from evals.cases import CASES

    cases = [c for c in CASES if (not args.tier or c.tier == args.tier)]
    if args.ids:
        wanted = {i.strip() for i in args.ids.split(",")}
        unknown = wanted - {c.id for c in CASES}
        if unknown:
            print(f"Unknown case id(s): {', '.join(sorted(unknown))}")
            return 2
        cases = [c for c in cases if c.id in wanted]
    if args.limit:
        cases = cases[: args.limit]
    if not cases:
        print("No cases match.")
        return 2

    if args.strict and not args.provider:
        print("--strict needs --provider, to say which one to use.")
        return 2

    live = not args.dry_run
    if live and len(cases) > LIVE_CASES_WITHOUT_CONFIRMATION and not args.yes:
        print(
            f"That is {len(cases)} live generations, each sending the 3,000 to 5,100-token instructions plus the reply,\n"
            f"from your free-tier quota (more when a repair is needed). Add --yes to go ahead, or narrow it "
            f"with --tier / --limit."
        )
        return 2

    # Set before the app is imported, because it reads these once at start-up.
    os.environ["GENERATIONS_PER_HOUR"] = "100000"
    os.environ["REVIEW_PARTS"] = "1" if args.review else "0"
    sys.path.insert(0, str(HERE.parent))

    from fastapi.testclient import TestClient

    from app.main import app, router

    if args.strict and live:
        try:
            router.only(args.provider)
        except ValueError as e:
            print(e)
            return 2

    current = {}
    if args.dry_run:

        def reference_as_model(system_prompt, messages, images=None, prefer=None):
            return f"```python\n{current['case'].reference}\n```", "reference"

        router.generate = reference_as_model
        router.review = lambda *a, **k: ""
        router.review_visual = lambda *a, **k: ""

    from evals.check import evaluate

    client = TestClient(app)
    headers = {"X-App-Password": os.environ["APP_PASSWORD"]} if os.environ.get("APP_PASSWORD") else {}
    delay = args.delay if args.delay is not None else (12.0 if live else 0.0)

    # Saved after every case, not at the end: a live run costs quota and can take
    # a quarter of an hour, so a crash or a timeout at case 19 must not lose 18.
    RESULTS_DIR.mkdir(exist_ok=True)
    meta = {"git": _git_sha(), "dry_run": args.dry_run, "review": args.review, "provider": args.provider}
    if args.resume:
        out = Path(args.resume)
        results = json.loads(out.read_text(encoding="utf-8"))["results"]
        done = {r["id"] for r in results}
        cases = [c for c in cases if c.id not in done]
        print(f"Resuming {out.name}: {len(done)} done, {len(cases)} to go", flush=True)
    else:
        results = []
        label = args.label or ("dry-run" if args.dry_run else (args.provider or "auto"))
        out = RESULTS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{label}.json"

    def save() -> None:
        payload = {"meta": meta, "summary": summarise(results), "results": results}
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"{'case':<18}{'tier':<8}{'result':<8}{'tries':>6}{'secs':>7}{'tokens':>9}  provider / detail", flush=True)
    for n, case in enumerate(cases):
        current["case"] = case
        started = time.time()
        body = {"prompt": case.prompt, "history": []}
        if args.provider:
            body["provider"] = args.provider
        try:
            data = client.post("/api/generate", json=body, headers=headers).json()
        except Exception as e:  # a crash in the pipeline is a result, not the end of the run
            data = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        seconds = time.time() - started

        built = bool(data.get("ok"))
        extra = {"parts": data.get("parts"), "motion": data.get("motion")}
        outcome = evaluate(case.expect, data.get("measured"), extra) if built else None
        passed = bool(outcome and outcome.passed)
        failures = outcome.failures if outcome else [str(data.get("error") or "did not build")[:300]]
        row = {
            "id": case.id,
            "tier": case.tier,
            "built": built,
            "passed": passed,
            "attempts": int(data.get("attempts") or 0),
            "provider": data.get("provider_used") or "",
            "seconds": round(seconds, 1),
            "failures": failures,
            # What the model actually wrote and what it measured as, kept so a
            # failure can be diagnosed without paying to reproduce it.
            "usage": data.get("usage"),
            "code": data.get("code"),
            "measured": data.get("measured"),
            "parts": data.get("parts"),
            "motion": data.get("motion"),
        }
        results.append(row)
        save()
        detail = row["provider"] if passed else "; ".join(failures)[:90]
        spent = (row["usage"] or {}).get("total")
        print(
            f"{case.id:<18}{case.tier:<8}{'PASS' if passed else 'FAIL':<8}{row['attempts']:>6}"
            f"{row['seconds']:>7}{(format(spent, ',') if spent else '-'):>9}  {detail}",
            flush=True,
        )
        if live and delay and n < len(cases) - 1:
            time.sleep(delay)

    print()
    print("\n".join(format_summary(summarise(results))))
    for line in format_usage(results):
        print(line)
    print(f"\nSaved {out}", flush=True)
    return 0 if all(r["passed"] for r in results) or live else 1


if __name__ == "__main__":
    sys.exit(main())
