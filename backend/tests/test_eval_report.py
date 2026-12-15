"""The numbers an eval run reports, and the comparison between two runs."""

from evals.report import compare, format_summary, summarise


def row(id, tier="easy", built=True, passed=True, attempts=1):
    return {"id": id, "tier": tier, "built": built, "passed": passed, "attempts": attempts}


def test_summary_counts_overall_and_by_tier():
    s = summarise(
        [
            row("a"),
            row("b", passed=False),
            row("c", tier="hard", built=False, passed=False, attempts=3),
        ]
    )
    assert s["all"] == {"n": 3, "built": 2, "passed": 1, "first_try": 1, "attempts": 5}
    assert s["easy"]["n"] == 2 and s["hard"]["n"] == 1
    assert "medium" not in s


def test_first_try_excludes_parts_that_needed_a_repair():
    s = summarise([row("a", attempts=1), row("b", attempts=2), row("c", attempts=3)])
    assert s["all"]["passed"] == 3
    assert s["all"]["first_try"] == 1


def test_a_part_that_built_but_was_wrong_is_built_not_passed():
    s = summarise([row("a", built=True, passed=False)])
    assert (s["all"]["built"], s["all"]["passed"]) == (1, 0)


def test_the_summary_formats_without_a_missing_tier_crashing():
    lines = format_summary(summarise([row("a"), row("b", tier="hard", passed=False)]))
    assert lines[0].split()[0] == "cases"
    assert any(line.startswith("hard") for line in lines)
    assert not any(line.startswith("medium") for line in lines)


def test_an_empty_run_reports_zero_rather_than_dividing_by_it():
    assert summarise([])["all"]["n"] == 0
    assert format_summary(summarise([]))


def test_compare_names_what_got_fixed_and_what_broke():
    before = [row("a", passed=False), row("b"), row("c")]
    after = [row("a"), row("b", passed=False), row("c")]
    text = "\n".join(compare(before, after))
    assert "now passing: a" in text
    assert "NO LONGER passing: b" in text


def test_compare_only_counts_the_cases_both_runs_have():
    before = [row("a"), row("only-before")]
    after = [row("a"), row("only-after", passed=False)]
    assert compare(before, after)[0] == "1 cases in common"


def test_compare_says_so_when_nothing_changed():
    same = [row("a"), row("b", passed=False)]
    assert "no case changed result" in "\n".join(compare(same, same))


def test_compare_with_nothing_in_common_does_not_crash():
    assert "nothing to compare" in compare([row("a")], [row("b")])[0]


# --- what a run cost ---------------------------------------------------------------------


def with_usage(r, total=10000, prompt=8000, model="gemini/flash", calls=1, thinking=0):
    out = total - prompt
    r["usage"] = {
        "calls": calls, "failed": 0, "prompt": prompt, "output": out, "thinking": thinking, "total": total,
        "estimated": False,
        "by_model": {model: {"calls": calls, "failed": 0, "prompt": prompt, "output": out, "thinking": thinking, "total": total}},
    }
    return r


def test_usage_adds_up_across_cases_and_models():
    from evals.report import usage_summary

    u = usage_summary([
        with_usage(row("a"), total=10000, prompt=8000),
        with_usage(row("b"), total=6000, prompt=5000, model="groq/big"),
        row("c"),  # a case with no usage is skipped, not counted as zero calls
    ])
    assert (u["total"], u["prompt"], u["calls"]) == (16000, 13000, 2)
    assert set(u["by_model"]) == {"gemini/flash", "groq/big"}


def test_a_run_with_no_usage_has_none_so_old_result_files_still_load():
    from evals.report import format_usage, usage_summary

    assert usage_summary([row("a"), row("b")]) is None
    assert format_usage([row("a")]) == []


def test_the_usage_lines_give_cost_per_case_per_pass_and_the_input_share():
    from evals.report import format_usage

    text = "\n".join(format_usage([
        with_usage(row("a"), total=10000, prompt=8000, thinking=500),
        with_usage(row("b", passed=False), total=6000, prompt=5000),
    ]))
    assert "16,000" in text and "8,000 per case" in text
    assert "16,000 per passing case" in text  # one case passed and the whole run's tokens paid for it
    assert "81% of it was input" in text
    assert "500 of the output was reasoning" in text


def test_the_model_that_cost_the_most_is_listed_first():
    from evals.report import format_usage

    lines = format_usage([
        with_usage(row("a"), total=1000, prompt=800, model="groq/small"),
        with_usage(row("b"), total=9000, prompt=7000, model="gemini/flash"),
    ])
    assert "gemini/flash" in lines[2] and "groq/small" in lines[3]


def test_estimated_figures_are_flagged_in_the_summary():
    from evals.report import format_usage

    r = with_usage(row("a"))
    r["usage"]["estimated"] = True
    assert "estimated" in format_usage([r])[0]


def test_compare_shows_tokens_per_case_when_both_runs_counted_them():
    before = [with_usage(row("a"), total=10000), with_usage(row("b"), total=10000)]
    after = [with_usage(row("a"), total=6000), with_usage(row("b"), total=6000)]
    assert "tokens per case  10,000 -> 6,000" in "\n".join(compare(before, after))


def test_compare_with_an_uncounted_run_just_leaves_tokens_out():
    text = "\n".join(compare([row("a")], [with_usage(row("a"))]))
    assert "tokens per case" not in text and "cases in common" in text
