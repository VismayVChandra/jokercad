"""Builds the showcase: ready-made parts a visitor can open without the password.

    cd backend && python ../scripts/build_showcase.py [id ...]

Each example (scripts/showcase_examples.py) is real build123d code, run through the
same executor, measured and self-checked the same way as anything a user generates,
then saved as a response the page can show with no server work at all
(frontend/showcase/*.json, plus index.json for the gallery). That is the point: a
visitor who hasn't entered the password costs nothing, no model quota and no CPU,
yet sees the real viewer, parameters, geometry inspector, print check, drawing and
exports working on real parts.

Nothing here calls a model. An example is refused, not saved, if it doesn't build,
disagrees with its own declared intent, or has parts that overlap. Every failure is
reported at once, so a run fixes several examples, not one. Thumbnails for the
gallery are made separately by build_showcase_thumbs.py, because they need a browser.
Re-run after changing an example or the engine; tests/test_showcase.py rebuilds
every example's code and fails if one stops building or no longer matches its spec.
"""

import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.cad.executor import run_build123d_code  # noqa: E402
from app.cad.selfcheck import check_part  # noqa: E402
from showcase_examples import EXAMPLES, TIERS  # noqa: E402

OUT = ROOT / "frontend" / "showcase"
MAX_BYTES = 1_500_000  # the page fetches a whole example at once; a live response is capped at 3 MB


def build(example: dict) -> dict:
    result = run_build123d_code(example["code"])
    if not result.ok:
        raise ValueError(f"did not build:\n{result.error}")
    stats = result.stats or {}
    report = check_part(example["spec"], stats)
    if report is not None and report.failures:
        raise ValueError(
            "disagrees with its own declared intent: "
            + "; ".join(f"{c.name} (wanted {c.expected}, built {c.actual})" for c in report.failures)
        )
    if stats.get("overlaps"):
        raise ValueError(f"parts overlap: {stats['overlaps']}")
    return {
        "ok": True,
        "provider_used": "showcase",
        "code": example["code"],
        "glb_base64": base64.b64encode(result.glb_bytes).decode("ascii"),
        "attempts": 1,
        "parts": stats.get("assembly"),
        "motion": stats.get("motion"),
        "spec": example["spec"],
        "check": report.as_dict() if report is not None else None,
        "measured": stats.get("measured"),
    }


def main(only: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    assert {e["tier"] for e in EXAMPLES} <= set(TIERS)
    failures = []
    for example in EXAMPLES:
        if only and example["id"] not in only:
            continue
        try:
            response = build(example)
        except Exception as e:  # report every failing example, not just the first
            failures.append(example["id"])
            print(f"{example['id']:<16} FAILED {e}")
            continue
        path = OUT / f"{example['id']}.json"
        path.write_text(json.dumps(response), encoding="utf-8")
        size = path.stat().st_size
        flag = "  TOO BIG" if size > MAX_BYTES else ""
        if flag:
            failures.append(example["id"])
        print(f"{example['id']:<16} {example['tier']:<8} {size / 1024:6.0f} KB  "
              f"checks {(response['check'] or {}).get('checked', '-')}  "
              f"parts {len(response['parts'] or []) or 1}{'  moves' if response['motion'] else ''}{flag}")

    if failures:
        print(f"\n{len(failures)} failed: {', '.join(failures)}")
        return 1

    # The gallery's index covers every example, so it is only written from a full run.
    if not only:
        index = []
        for example in EXAMPLES:
            saved = json.loads((OUT / f"{example['id']}.json").read_text(encoding="utf-8"))
            entry = {k: example[k] for k in ("id", "title", "blurb", "prompt", "tier", "shows")}
            entry["parts"] = len(saved["parts"] or []) or 1
            entry["moves"] = bool(saved["motion"])
            entry["thumb"] = f"showcase/thumbs/{example['id']}.webp"
            index.append(entry)
        (OUT / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
        print(f"\nwrote {len(index)} examples to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
