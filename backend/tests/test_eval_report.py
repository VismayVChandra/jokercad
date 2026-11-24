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
