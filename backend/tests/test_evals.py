"""The eval scorer, and the proof that every eval case is achievable.

The reference tests are the point of the cad-marked half: each case ships a
script that must satisfy that case's own expectations on the real kernel. If one
fails, either the case asks for something impossible or the scorer is wrong, and
a live run's failures could not be trusted.
"""

import pytest

from evals.cases import BY_ID, CASES
from evals.check import evaluate


def measured(size=(100, 60, 8), volume=47000.0, holes=(), valid=True):
    return {
        "size": list(size),
        "volume": volume,
        "valid": valid,
        "holes": [
            {"kind": "hole", "diameter": d, "axis": [0.0, 0.0, 1.0], "at": [x, y, 0.0], "height": 8.0}
            for d, x, y in holes
        ],
    }


# --- the scorer -------------------------------------------------------------


def test_a_part_matching_every_expectation_passes():
    out = evaluate({"size": (100, 60, 8), "holes": [{"diameter": 6, "count": 1}]}, measured(holes=[(6.0, 0, 0)]))
    assert out.passed and out.failures == []


def test_a_part_lying_on_its_side_still_passes():
    # The prompt never said which way is up.
    assert evaluate({"size": (100, 60, 8)}, measured(size=(8, 100, 60))).passed


def test_a_wrong_size_fails_and_says_what_was_measured():
    out = evaluate({"size": (100, 60, 8)}, measured(size=(100, 60, 12)))
    assert not out.passed
    assert "12.0" in out.failures[0]


def test_size_tolerance_matches_the_apps_own_self_check():
    # 0.5 mm, or 1% of the dimension, whichever is more.
    assert evaluate({"size": (100, 60, 8)}, measured(size=(100.9, 60, 8))).passed
    assert not evaluate({"size": (100, 60, 8)}, measured(size=(101.2, 60, 8))).passed


def test_hole_count_and_diameter_are_both_required():
    two = measured(holes=[(6.0, 0, 0), (6.0, 10, 0)])
    assert evaluate({"holes": [{"diameter": 6, "count": 2}]}, two).passed
    assert not evaluate({"holes": [{"diameter": 6, "count": 4}]}, two).passed
    assert not evaluate({"holes": [{"diameter": 8, "count": 2}]}, two).passed


def test_a_boss_is_not_counted_as_a_hole():
    m = measured()
    m["holes"] = [{"kind": "boss", "diameter": 6.0, "axis": [0, 0, 1], "at": [0, 0, 0], "height": 5}]
    assert not evaluate({"holes": [{"diameter": 6, "count": 1}]}, m).passed


def test_a_hole_pattern_is_checked_by_its_spacing():
    corners = [(6.0, 40, 20), (6.0, -40, 20), (6.0, 40, -20), (6.0, -40, -20)]
    assert evaluate({"pattern": {"diameter": 6, "spacing": (80, 40)}}, measured(holes=corners)).passed
    # The right holes in the wrong places must not pass on count alone.
    wrong = [(6.0, 30, 20), (6.0, -30, 20), (6.0, 30, -20), (6.0, -30, -20)]
    assert not evaluate({"pattern": {"diameter": 6, "spacing": (80, 40)}}, measured(holes=wrong)).passed


def test_a_pattern_is_found_whichever_way_the_holes_point():
    sideways = measured()
    sideways["holes"] = [
        {"kind": "hole", "diameter": 5.0, "axis": [1.0, 0.0, 0.0], "at": [0.0, y, z], "height": 4.0}
        for y in (-10, 10)
        for z in (20, 40)
    ]
    assert evaluate({"pattern": {"diameter": 5, "spacing": (20, 20)}}, sideways).passed


def test_volume_tells_solid_from_hollow():
    assert evaluate({"volume": (46000, 48000)}, measured(volume=47000)).passed
    assert not evaluate({"volume": (46000, 48000)}, measured(volume=12000)).passed


def test_size_at_least_allows_a_bigger_part_but_not_a_smaller_one():
    expect = {"size_at_least": (93, 64, 7)}
    assert evaluate(expect, measured(size=(95, 70, 30))).passed
    assert not evaluate(expect, measured(size=(85, 60, 30))).passed


def test_an_assembly_must_come_as_separate_parts():
    expect = {"parts_at_least": 2}
    assert evaluate(expect, measured(), {"parts": ["base", "arm"]}).passed
    one = evaluate(expect, measured(), {"parts": []})
    assert not one.passed and "single solid" in one.failures[0]
    assert not evaluate(expect, measured(), {"parts": ["only"]}).passed
    assert not evaluate(expect, measured()).passed, "no extra information at all is a failure, not a pass"


def test_a_mechanism_must_say_how_it_moves():
    expect = {"motion": {"joints_at_least": 1}}
    moves = {"motion": {"joints": [{"parts": ["base", "arm"], "pivot": [0, 0, 0]}]}}
    assert evaluate(expect, measured(), moves).passed
    for missing in (None, {}, {"motion": None}, {"motion": {"joints": []}}):
        out = evaluate(expect, measured(), missing)
        assert not out.passed and "how it moves" in out.failures[0], missing


def test_a_lever_that_is_one_fused_solid_fails_its_case():
    case = BY_ID["lever"]
    fused = measured(size=(80, 30, 9.5))
    out = evaluate(case.expect, fused, {"parts": [], "motion": None})
    assert not out.passed and len(out.failures) == 2


def test_the_lever_case_is_the_one_that_brings_the_mechanism_rules():
    # What the case exists for: its prompt must bring the sections the diet moved.
    from app.cad.prompts import sections_for

    assert {"mechanisms", "clamp example"} <= set(sections_for(BY_ID["lever"].prompt))


def test_an_invalid_solid_always_fails():
    assert not evaluate({}, measured(valid=False)).passed


def test_nothing_measured_means_it_did_not_build():
    out = evaluate({"size": (1, 1, 1)}, None)
    assert not out.passed and "did not build" in out.failures[0]


# --- the cases themselves -----------------------------------------------------


def test_every_case_is_well_formed():
    assert len({c.id for c in CASES}) == len(CASES)
    for c in CASES:
        assert c.tier in {"easy", "medium", "hard"}, c.id
        assert c.prompt.strip() and c.reference.strip(), c.id
        assert set(c.expect) <= {"size", "size_at_least", "holes", "pattern", "volume", "parts_at_least", "motion"}, c.id
        assert c.expect, f"{c.id} expects nothing, so it could never fail"


def test_there_is_a_spread_of_difficulty():
    tiers = {c.tier for c in CASES}
    assert tiers == {"easy", "medium", "hard"}


@pytest.mark.cad
@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_the_reference_satisfies_its_own_case(case):
    from app.cad.executor import run_build123d_code

    result = run_build123d_code(case.reference)
    assert result.ok, f"the reference for {case.id} did not build:\n{result.error}"
    extra = {"parts": result.stats.get("assembly"), "motion": result.stats.get("motion")}
    outcome = evaluate(case.expect, result.stats["measured"], extra)
    assert outcome.passed, f"{case.id}: " + "; ".join(outcome.failures)


def test_lookup_by_id():
    assert BY_ID["plate-4-holes"].tier == "easy"
