"""When the app insists on a flange, and when it must not.

The guard stops the model calling a cylinder "the flange" on a flanged housing. It
used to also fire when the flange was the whole part, where there is no body for it
to be wider than, and sent the model off to invent one. Both halves are pinned:
the cases it must keep catching matter as much as the one it now lets through.
"""

import pytest

from app.main import _wants_flange


@pytest.mark.parametrize(
    "prompt",
    [
        "A round flange 80 mm in diameter and 10 mm thick, with a 30 mm centre bore",
        "a pipe flange with six bolt holes",
        "Make a round flange 100 mm across",
        "Design a flat 80 mm flange",
        "I need a flange for a pump",
        "please build a blind flange",
        "A flange",
    ],
)
def test_a_flange_that_is_the_whole_part_is_not_held_to_the_wider_than_the_body_rule(prompt):
    assert not _wants_flange(prompt)


@pytest.mark.parametrize(
    "prompt",
    [
        "A flanged bearing housing, 40 mm diameter body on a 70 mm flange",
        "A bearing housing with a flange and four bolt holes",
        "A cylinder 40 mm in diameter with a flange at the bottom",
        "A spool with a 60 mm flange on each end",
        "Add a flange to this housing",
        "Attach a flange to the pipe",
        "Give the tube a flange at one end",
        "A pipe and a flange",
        "a motor mount with a mounting flange",
    ],
)
def test_a_flange_added_to_something_else_still_needs_its_own_size(prompt):
    assert _wants_flange(prompt)


@pytest.mark.parametrize("prompt", ["a housing with no flange", "a bracket without a flange", "remove the flange"])
def test_removing_a_flange_never_triggers_it(prompt):
    assert not _wants_flange(prompt)


def test_a_prompt_that_never_mentions_a_flange_is_unaffected():
    assert not _wants_flange("a plate 100 by 60 by 8 mm with four holes")


def test_an_edit_that_names_the_flange_is_not_mistaken_for_a_new_flange_part():
    # "make the flange thicker" opens with the flange, so the guard stands aside;
    # the existing code already has its flange variables, so nothing is lost.
    assert not _wants_flange("make the flange thicker")
