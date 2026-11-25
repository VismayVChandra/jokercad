"""The free view of where input tokens go, and the calibration against real counts."""

import pytest

from app.cad.prompts import FULL_SYSTEM_PROMPT as SYSTEM_PROMPT
from evals.tokens import calibration, estimate, prompt_sections


def test_the_sections_account_for_nearly_all_of_the_prompt():
    sections = prompt_sections(SYSTEM_PROMPT)
    # Every line belongs to one section, headings included, so the parts reconcile
    # with the whole; only the newlines between sections and integer rounding are lost.
    assert sum(t for _, t in sections) == pytest.approx(estimate(SYSTEM_PROMPT), rel=0.005)


def test_sections_are_listed_biggest_first():
    sizes = [t for _, t in prompt_sections(SYSTEM_PROMPT)]
    assert sizes == sorted(sizes, reverse=True)


def test_a_known_big_section_is_found_by_name():
    titles = " | ".join(title for title, _ in prompt_sections(SYSTEM_PROMPT))
    assert "Organic" in titles and "Design intent" in titles


def test_a_made_up_prompt_is_cut_at_its_headings():
    text = "intro line\nFirst part:\n" + "x" * 400 + "\nSecond part:\n" + "y" * 800
    sections = dict(prompt_sections(text))
    # each section is its heading line plus its body
    assert sections["Second part:"] == len("Second part:\n" + "y" * 800) // 4
    assert sections["First part:"] == len("First part:\n" + "x" * 400) // 4


def row(id, prompt, calls=1, estimated=False, kinds=("generate",)):
    return {"id": id, "usage": {"prompt": prompt, "calls": calls, "estimated": estimated, "by_kind": {k: {} for k in kinds}}}


def test_calibration_compares_reported_input_with_the_estimate():
    c = calibration([row("a", 6000), row("b", 3000)], {"a": 5000, "b": 3000})
    assert (c["cases"], c["estimated"], c["reported"]) == (2, 8000, 9000)
    assert c["ratio"] == pytest.approx(1.125)


def test_a_repaired_case_is_left_out_because_its_input_includes_earlier_code():
    c = calibration([row("a", 6000), row("b", 9000, calls=3)], {"a": 5000, "b": 5000})
    assert c["cases"] == 1


def test_a_review_call_is_left_out_because_the_estimate_is_for_generation():
    assert calibration([row("a", 6000, kinds=("generate", "review"))], {"a": 5000}) is None


def test_estimated_counts_are_not_used_to_calibrate_an_estimate():
    assert calibration([row("a", 6000, estimated=True)], {"a": 5000}) is None


def test_no_usable_rows_means_nothing_to_report():
    assert calibration([{"id": "a"}], {"a": 5000}) is None
    assert calibration([], {}) is None
