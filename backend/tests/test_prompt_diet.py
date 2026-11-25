"""The prompt diet: most requests no longer carry rules they can't use.

About 2,100 of the old 5,100 input tokens were guidance for mechanisms, organic
shapes, gears and four worked examples. These tests pin both halves of the trade:
a request that can use a section gets it (a miss means a worse answer, and nothing
here can see that), and one that can't doesn't pay for it. They run no model, so
they can say the sections arrive, not that the model uses them well; that is what
the eval comparison with PROMPT_DIET=0 is for.
"""

import pytest

from app.cad import prompts
from app.cad.prompts import (
    FULL_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    diet_on,
    helper_docs_for,
    sections_for,
    system_prompt_for,
)
from evals.cases import CASES

MECH = "pivoting arms"  # text unique to the mechanism rules
ORGANIC = "Shape the form with curves"
GEARS = "Call, outside any `with BuildPart()` block:"
CLAMP = "Example (two-arm clamp"
FLANGE = "Example (flanged bearing housing"
PULLEY = "Example (V-groove pulley"
GEAR_EX = "Example (spur gear)"
MARKERS = {
    "mechanisms": "Mechanisms and assemblies",
    "organic": ORGANIC,
    "gears": GEARS,
    "clamp example": CLAMP,
    "flange example": FLANGE,
    "pulley example": PULLEY,
    "gear example": GEAR_EX,
}


def test_the_pieces_put_back_together_are_the_whole_prompt():
    # Nothing was lost in the split: every marker is in the full prompt, in the
    # order the original had them (rules before the cheat-sheet, examples last).
    positions = [FULL_SYSTEM_PROMPT.index(m) for m in (
        "Output rules:", GEARS, "Standard parts", "Mechanisms and assemblies", ORGANIC,
        "build123d cheat-sheet", "Example (box with a hole", FLANGE, PULLEY, GEAR_EX, CLAMP)]
    assert positions == sorted(positions)


def test_what_every_request_gets_has_none_of_the_optional_sections():
    for key, marker in MARKERS.items():
        assert marker not in SYSTEM_PROMPT, key
        assert marker in FULL_SYSTEM_PROMPT, key


def test_the_diet_is_a_real_saving():
    base, full = len(SYSTEM_PROMPT) // 4, len(FULL_SYSTEM_PROMPT) // 4
    assert full - base > 1900, "the optional sections should be about 2,100 tokens"
    assert base < 3200


def test_the_base_keeps_what_everything_depends_on():
    for needed in ("Output rules:", "Design intent", "Parameters", "Reliability rules", "Standard parts",
                   "Engineering terms", "cheat-sheet", "Revolved parts", "soften(result, fillet_radius)"):
        assert needed in SYSTEM_PROMPT, needed


def test_the_base_never_points_at_a_section_it_may_not_contain():
    # "see above" / "see the clamp example" in the always-sent text would send the
    # model looking for something that isn't there.
    for phrase in ("clamp example", "see above", "(see below)", "at the end"):
        assert phrase not in SYSTEM_PROMPT, phrase


PLAIN = [
    "a rectangular plate 100 by 60 by 8 mm with four 6 mm holes",
    "a 20 mm round spacer with an 8 mm bore, 12 mm long",
    "an L-bracket 50 mm each side with two holes in each leg",
    "a block 40 x 30 x 20 mm with a 10 mm hole through the middle",
    "a hexagonal standoff, 6 mm across flats, 20 mm tall",
    "a stepped shaft: 10 mm for 30 mm, then 6 mm for 20 mm",
    "a plate with rounded corners and a slot in the middle",
    "a wall hook with a screw hole",
    "a phone stand angled at 60 degrees",
]


@pytest.mark.parametrize("text", PLAIN)
def test_a_plain_request_pays_for_nothing_it_cannot_use(text):
    assert sections_for(text) == [], text
    assert system_prompt_for(text).startswith(SYSTEM_PROMPT)  # a helper doc may follow; no section does


@pytest.mark.parametrize(
    "text, section",
    [
        ("a two-finger gripper with a servo mount", "mechanisms"),
        ("a hinge with two leaves and a pin", "mechanisms"),
        ("a four-bar linkage", "mechanisms"),
        ("a scissor lift mechanism", "mechanisms"),
        ("a clamp that closes on a 20 mm tube", "mechanisms"),
        ("a robot arm with two joints", "mechanisms"),
        ("a latch for a toolbox lid", "mechanisms"),
        ("a turntable that rotates", "mechanisms"),
        ("a toy car with wheels that spin", "mechanisms"),
        ("an assembly of a base, a lever and a pin", "mechanisms"),
        ("an ergonomic mouse shell", "organic"),
        ("a smooth, sculpted handle for a drawer", "organic"),
        ("an organic looking planter", "organic"),
        ("a flowing vase", "organic"),
        ("a spur gear with 24 teeth", "gears"),
        ("a pinion and a rack", "gears"),
        ("a sprocket for a chain", "gears"),
        ("a pair of meshing cogs", "gears"),
        ("a flanged bearing housing with four bolt holes", "flange example"),
        ("a pillow block for a 608 bearing", "flange example"),
        ("a pipe coupling with a flange", "flange example"),
        ("a V-groove pulley", "pulley example"),
        ("a spool for 3D printer filament", "pulley example"),
        ("a knob with a knurled rim", "pulley example"),
    ],
)
def test_a_request_that_can_use_a_section_gets_it(text, section):
    assert section in sections_for(text), text
    assert MARKERS[section] in system_prompt_for(text), text


def test_an_example_comes_with_the_rules_it_illustrates():
    assert "clamp example" in sections_for("a gripper")
    assert CLAMP in system_prompt_for("a gripper")
    assert "gear example" in sections_for("a spur gear")
    assert GEAR_EX in system_prompt_for("a spur gear")
    # and the mechanism rules, which say "see the clamp example", never arrive without it
    for text in ("a hinge", "a lever", "a robot arm", "a latch", "a plain plate"):
        prompt = system_prompt_for(text)
        assert (CLAMP in prompt) == (MARKERS["mechanisms"] in prompt), text


def test_a_follow_up_keeps_the_sections_the_part_was_built_with():
    # main.py passes every request so far as the wording, so "make it longer"
    # still brings the mechanism rules along.
    assert "mechanisms" in sections_for("a hinge make it longer")
    assert sections_for("make it longer") == []


@pytest.mark.parametrize(
    "code, section",
    [
        ("result = Compound(label='x', children=[a, b])", "mechanisms"),
        ("motion = {'ground': 'base'}", "mechanisms"),
        ("part.label = 'base'", "mechanisms"),
        ("result = soften(result, 1.5)", "organic"),
        ("Spline(*pts, periodic=True)", "organic"),
        ("gear = spur_gear(2, 24, 10)", "gears"),
        ("flange_diameter = 80.0  # mm", "flange example"),
        ("revolve(axis=Axis.Z)", "pulley example"),
    ],
)
def test_code_that_already_uses_something_keeps_its_guidance_for_the_repair(code, section):
    assert section in sections_for("fix the error", code)


def test_a_section_arrives_once_however_many_things_match():
    prompt = system_prompt_for("a robot arm gripper hinge linkage", "Compound(")
    assert prompt.count(CLAMP) == 1 and prompt.count("Mechanisms and assemblies") == 1


def test_sections_stay_in_the_original_order_whatever_matched():
    prompt = system_prompt_for("a spur gear pulley with a flange on a hinge, organic")
    marks = [prompt.index(m) for m in (GEARS, "Mechanisms and assemblies", ORGANIC, "cheat-sheet", FLANGE, PULLEY, GEAR_EX, CLAMP)]
    assert marks == sorted(marks)


def test_everything_asked_for_at_once_is_the_whole_prompt():
    text = "gear hinge organic flange pulley"
    assert system_prompt_for(text).startswith(FULL_SYSTEM_PROMPT)


def test_the_helper_docs_still_ride_along():
    prompt = system_prompt_for("a vase")
    assert prompt.endswith(helper_docs_for("a vase")) and "lathe(" in prompt


def test_the_escape_hatch_sends_everything(monkeypatch):
    monkeypatch.setenv("PROMPT_DIET", "0")
    assert not diet_on()
    assert system_prompt_for("a plain plate") == FULL_SYSTEM_PROMPT
    # helper docs are unaffected: they are not part of the diet
    assert system_prompt_for("a vase") == f"{FULL_SYSTEM_PROMPT}\n\n{helper_docs_for('a vase')}"


@pytest.mark.parametrize("value", ["1", "yes", ""])
def test_the_diet_is_on_by_default_and_by_any_other_value(monkeypatch, value):
    monkeypatch.setenv("PROMPT_DIET", value)
    assert diet_on()
    monkeypatch.delenv("PROMPT_DIET")
    assert diet_on()


@pytest.mark.parametrize("value", ["0", "off", "False", "no"])
def test_the_diet_can_be_switched_off(monkeypatch, value):
    monkeypatch.setenv("PROMPT_DIET", value)
    assert not diet_on()


def test_the_eval_cases_get_the_guidance_their_reference_solutions_rely_on():
    # A reference that calls spur_gear, writes a flange or revolves a profile is
    # what a good answer looks like; the prompt that case sends must bring that
    # guidance. (The suite has no assembly case yet; that gap is on the roadmap.)
    needs = {"spur_gear(": "gears", "flange_": "flange example", "revolve(": "pulley example"}
    missed = []
    for c in CASES:
        for call, section in needs.items():
            by_lathe = call == "revolve(" and "lathe(" in c.reference  # the lathe helper's docs cover these
            if call in c.reference and not by_lathe and section not in sections_for(c.prompt):
                missed.append(f"{c.id}: {call} but its prompt brings no {section}")
    assert not missed, "; ".join(missed)


def test_the_diet_changes_nothing_but_the_prompt():
    # The optional pieces are plain strings the router sends; nothing else reads them.
    assert prompts.sections_for("") == []
    assert system_prompt_for("") == SYSTEM_PROMPT
