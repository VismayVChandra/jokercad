"""Which library documentation reaches which request.

The base prompt is already about 5,000 tokens and Groq's free tier allows 8,000 a
minute, so a helper's documentation is only worth its tokens when the request can
use it. These tests pin both halves: the right help arrives, and a request that
doesn't need it pays nothing.
"""

import pytest

from app.cad.prompts import SYSTEM_PROMPT, helper_docs_for, system_prompt_for
from evals.cases import CASES


def has(text, marker, code=""):
    return marker in helper_docs_for(text, code)


@pytest.mark.parametrize(
    "request_text, marker",
    [
        ("a vase 120 mm tall", "lathe("),
        ("a V-groove pulley", "lathe("),
        ("a chess pawn", "lathe("),
        ("an open-top electronics box", "enclosure("),
        ("a case with a lid for my sensor", "enclosure("),
        ("a flange with six bolt holes on a 60 mm circle", "polar_points("),
        ("a plate with a 5 by 5 grid of holes", "grid_points("),
        ("a case for a Raspberry Pi 4", 'component("raspberry pi 4")'),
        ("a holder for two 18650 cells", 'component("raspberry pi 4")'),
        ("a mount for a NEMA 17 stepper", 'component("raspberry pi 4")'),
    ],
)
def test_a_request_that_can_use_a_helper_is_told_about_it(request_text, marker):
    assert has(request_text, marker)


def test_a_request_that_needs_none_pays_nothing():
    plain = "a rectangular plate 100 by 60 by 8 mm with two holes"
    assert helper_docs_for(plain) == ""
    assert system_prompt_for(plain) == SYSTEM_PROMPT


def test_the_matching_is_case_insensitive():
    assert has("A VASE", "lathe(")
    assert has("raspberry PI", "component(")


@pytest.mark.parametrize(
    "code, marker",
    [
        ("x = lathe([(0, 0), (5, 0), (0, 5)])", "lathe("),
        ("b = enclosure(80, 50, 25)", "enclosure("),
        ("c = enclosure_lid(80, 50)", "enclosure("),
        ("for p in polar_points(6, 30):", "polar_points("),
        ("for p in grid_points(2, 2, 5, 5):", "grid_points("),
        ('pi = component("raspberry pi 4")', "component("),
    ],
)
def test_code_that_already_calls_a_helper_keeps_its_docs_for_the_repair(code, marker):
    # A repair is a new request with different wording; without this the model
    # would be asked to fix a call to a function it had just been told nothing about.
    assert has("fix the error", marker, code=code)


def test_each_helper_is_documented_once_even_when_both_triggers_match():
    docs = helper_docs_for("a vase", "x = lathe([(0, 0)])")
    assert docs.count("profile = [(radius, z)") == 1


def test_the_docs_are_small_next_to_what_they_replace():
    # Each is a few lines, not another few hundred tokens of cheat-sheet.
    everything = helper_docs_for("vase box lid circle raspberry pi")
    assert len(everything) // 4 < 700


def test_every_documented_helper_is_actually_exported():
    import app.cad.parts_library as lib

    for name in ("lathe", "enclosure", "enclosure_lid", "polar_points", "grid_points", "component"):
        assert name in lib.__all__, name


def test_every_helper_a_case_reference_uses_has_its_docs_in_reach_of_that_case():
    # The eval cases are the closest thing to real requests. If a case's own
    # prompt wouldn't have brought the helper's documentation along, the model
    # asked that prompt would never learn the helper exists.
    needed = {
        "lathe(": "lathe(",
        "enclosure(": "enclosure(",
        "polar_points(": "polar_points(",
        "grid_points(": "grid_points(",
        "component(": "component(",
    }
    missed = []
    for case in CASES:
        for call, marker in needed.items():
            if call in case.reference and not has(case.prompt, marker):
                missed.append(f"{case.id} uses {call} but its prompt doesn't bring the docs")
    assert not missed, "\n".join(missed)
