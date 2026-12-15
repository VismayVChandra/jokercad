"""Turning a list of case results into the numbers worth watching, and comparing two runs.

Pure data in, pure data out, so it is tested without a model or a kernel.
"""

TIERS = ("easy", "medium", "hard")


def _rate(part: int, whole: int) -> float:
    return part / whole if whole else 0.0


def summarise(results: list[dict]) -> dict:
    """Counts overall and per tier.

    built       the pipeline returned a part at all
    passed      it built AND matched what the prompt asked for
    first_try   passed without needing a repair (attempts == 1): the number that
                says how good the first answer is, which is what costs quota
    """

    def tally(rows: list[dict]) -> dict:
        passed = [r for r in rows if r["passed"]]
        return {
            "n": len(rows),
            "built": sum(1 for r in rows if r["built"]),
            "passed": len(passed),
            "first_try": sum(1 for r in passed if r["attempts"] == 1),
            "attempts": sum(r["attempts"] for r in rows),
        }

    out = {"all": tally(results)}
    for tier in TIERS:
        rows = [r for r in results if r["tier"] == tier]
        if rows:
            out[tier] = tally(rows)
    return out


def percent(part: int, whole: int) -> str:
    return f"{100 * _rate(part, whole):.0f}%"


def format_summary(summary: dict) -> list[str]:
    lines = [f"{'':8}{'cases':>6}{'built':>8}{'passed':>9}{'first try':>11}{'LLM calls':>11}"]
    for key in ("all", *TIERS):
        t = summary.get(key)
        if not t:
            continue
        lines.append(
            f"{key:8}{t['n']:>6}{percent(t['built'], t['n']):>8}{percent(t['passed'], t['n']):>9}"
            f"{percent(t['first_try'], t['n']):>11}{t['attempts']:>11}"
        )
    return lines


def compare(before: list[dict], after: list[dict]) -> list[str]:
    """What changed between two runs, by case. Only cases present in both count."""
    a = {r["id"]: r for r in before}
    b = {r["id"]: r for r in after}
    shared = [i for i in a if i in b]
    if not shared:
        return ["The two runs share no cases, so there is nothing to compare."]

    sa = summarise([a[i] for i in shared])["all"]
    sb = summarise([b[i] for i in shared])["all"]
    lines = [
        f"{len(shared)} cases in common",
        f"  passed     {percent(sa['passed'], sa['n'])} -> {percent(sb['passed'], sb['n'])}",
        f"  first try  {percent(sa['first_try'], sa['n'])} -> {percent(sb['first_try'], sb['n'])}",
        f"  LLM calls  {sa['attempts']} -> {sb['attempts']}",
    ]
    ua, ub = usage_summary([a[i] for i in shared]), usage_summary([b[i] for i in shared])
    if ua and ub:
        lines.append(f"  tokens per case  {ua['total'] // len(shared):,} -> {ub['total'] // len(shared):,}")
    fixed = [i for i in shared if not a[i]["passed"] and b[i]["passed"]]
    broke = [i for i in shared if a[i]["passed"] and not b[i]["passed"]]
    if fixed:
        lines.append("  now passing: " + ", ".join(fixed))
    if broke:
        lines.append("  NO LONGER passing: " + ", ".join(broke))
    if not fixed and not broke:
        lines.append("  no case changed result")
    return lines


# --- what a run cost ---------------------------------------------------------------------


def usage_summary(results: list[dict]) -> dict | None:
    """Tokens for a whole run, overall and by model, from the usage each row carries.

    None when no row has any (a dry run, or a file saved before this was counted),
    so old results still load and compare.
    """
    rows = [r["usage"] for r in results if r.get("usage")]
    if not rows:
        return None
    keys = ("calls", "failed", "prompt", "output", "thinking", "total")
    overall = dict.fromkeys(keys, 0)
    by_model: dict[str, dict] = {}
    for u in rows:
        for k in keys:
            overall[k] += u.get(k, 0)
        for name, b in (u.get("by_model") or {}).items():
            agg = by_model.setdefault(name, dict.fromkeys(keys, 0))
            for k in keys:
                agg[k] += b.get(k, 0)
    return {**overall, "by_model": by_model, "estimated": any(u.get("estimated") for u in rows)}


def format_usage(results: list[dict]) -> list[str]:
    u = usage_summary(results)
    if not u:
        return []
    cases = len(results)
    passed = sum(1 for r in results if r["passed"])
    per_pass = f", {u['total'] // passed:,} per passing case" if passed else ""
    note = " (some figures estimated)" if u["estimated"] else ""
    lines = [
        f"tokens{note}: {u['total']:,} over {u['calls']} call(s), {u['failed']} refused "
        f"= {u['total'] // cases:,} per case{per_pass}",
        f"  {percent(u['prompt'], u['total'])} of it was input ({u['prompt']:,} in, {u['output']:,} out, "
        f"{u['thinking']:,} of the output was reasoning)",
    ]
    for name, b in sorted(u["by_model"].items(), key=lambda kv: -kv[1]["total"]):
        lines.append(f"  {name}: {b['calls']} call(s), {b['prompt']:,} in + {b['output']:,} out = {b['total']:,}")
    return lines
