"""The library helpers that exist because the hand-written version keeps failing.

Refusals and data are pure and run anywhere. What the helpers build runs on the
real kernel (cad marker): an enclosure that merely looks right isn't evidence,
so the fit between box and lid is measured as volume of overlap.
"""

import math

import pytest

from app.cad.parts_library import (
    component,
    component_names,
    enclosure,
    enclosure_lid,
    grid_points,
    lathe,
    polar_points,
)

# --- position helpers ---------------------------------------------------------


def test_polar_points_lie_on_the_circle_and_are_evenly_spaced():
    points = polar_points(6, 30)
    assert len(points) == 6
    assert all(math.isclose(math.hypot(x, y), 30) for x, y in points)
    assert points[0] == pytest.approx((30, 0))
    assert points[3] == pytest.approx((-30, 0), abs=1e-9)


def test_polar_points_start_angle_rotates_the_pattern():
    assert polar_points(4, 10, start_angle=45)[0] == pytest.approx((10 * math.cos(math.pi / 4),) * 2)


def test_grid_points_are_centred_on_the_origin():
    points = grid_points(5, 5, 15, 15)
    assert len(points) == 25
    assert sum(x for x, _ in points) == pytest.approx(0)
    assert max(x for x, _ in points) == 30
    assert min(y for _, y in points) == -30


def test_grid_points_of_one_is_the_origin():
    assert grid_points(1, 1, 99, 99) == [(0.0, 0.0)]


@pytest.mark.parametrize("call", [lambda: polar_points(0, 10), lambda: grid_points(0, 3, 1, 1)])
def test_empty_patterns_are_refused(call):
    with pytest.raises(ValueError):
        call()


# --- lathe refusals: each of these used to become a broken solid ---------------


def test_lathe_refuses_a_negative_radius():
    with pytest.raises(ValueError, match="negative radius"):
        lathe([(0, 0), (10, 0), (-3, 5), (0, 8)])


def test_lathe_refuses_an_outline_that_crosses_itself():
    with pytest.raises(ValueError, match="crosses itself"):
        lathe([(2, 0), (10, 0), (2, 10), (10, 10)])


def test_lathe_refuses_too_few_points():
    with pytest.raises(ValueError, match="at least 3"):
        lathe([(0, 0), (5, 5)])


# --- enclosure refusals ---------------------------------------------------------


@pytest.mark.parametrize(
    "call, message",
    [
        (lambda: enclosure(5, 5, 30, wall=2), "too small"),
        (lambda: enclosure(60, 60, 3, wall=2), "no room"),
        (lambda: enclosure(24, 24, 30, wall=2, screw="M8"), "screw posts"),
        (lambda: enclosure(60, 60, 30, wall=0), "positive"),
        (lambda: enclosure_lid(5, 5), "too small"),
    ],
)
def test_impossible_enclosures_are_refused_with_a_reason(call, message):
    with pytest.raises(ValueError, match=message):
        call()


# --- components -------------------------------------------------------------------


def test_the_pi_holes_make_the_published_58_by_49_pattern():
    holes = component("raspberry pi 4")["holes"]
    xs, ys = sorted({x for x, _ in holes}), sorted({y for _, y in holes})
    assert xs[-1] - xs[0] == pytest.approx(58.0)
    assert ys[-1] - ys[0] == pytest.approx(49.0)


def test_the_pi_holes_are_3_5_mm_in_from_the_board_edges():
    pi = component("raspberry pi 4")
    left = min(x for x, _ in pi["holes"])
    assert left - (-pi["length"] / 2) == pytest.approx(3.5)
    assert pi["width"] / 2 - max(y for _, y in pi["holes"]) == pytest.approx(3.5)


def test_the_nema_17_hole_spacing_is_31_mm():
    assert component("nema 17")["hole_spacing"] == 31.0


def test_every_hole_sits_inside_its_board():
    for name in component_names():
        info = component(name)
        for x, y in info.get("holes", []):
            assert abs(x) < info["length"] / 2 and abs(y) < info["width"] / 2, name


def test_aliases_and_spelling_variants_find_the_same_part():
    assert component("Raspberry Pi 3")["holes"] == component("raspberry-pi-4")["holes"]
    assert component("  ARDUINO ")["name"] == component("arduino uno")["name"]
    assert component("AA")["diameter"] == 14.5


def test_an_unknown_component_lists_what_exists():
    with pytest.raises(ValueError, match="raspberry pi 4"):
        component("flux capacitor")


def test_the_returned_data_is_a_copy():
    component("raspberry pi 4")["holes"].clear()
    assert len(component("raspberry pi 4")["holes"]) == 4


# --- on the real kernel ---------------------------------------------------------------

H = "from build123d import *\n"


def build(code):
    from app.cad.executor import run_build123d_code

    result = run_build123d_code(H + code)
    assert result.ok, result.error
    return result.stats["measured"]


@pytest.mark.cad
def test_lathe_makes_a_cylinder_with_exactly_the_right_volume():
    m = build("result = lathe([(0, 0), (10, 0), (10, 5), (0, 5)])")
    assert m["valid"]
    assert m["volume"] == pytest.approx(math.pi * 100 * 5, rel=1e-4)


@pytest.mark.cad
def test_lathe_makes_a_hollow_cup():
    m = build("result = lathe([(0, 0), (20, 0), (20, 40), (18, 40), (18, 2), (0, 2)])")
    assert m["valid"]
    assert m["volume"] == pytest.approx(math.pi * 400 * 40 - math.pi * 324 * 38, rel=1e-4)


@pytest.mark.cad
def test_lathe_part_revolution_is_proportional():
    full = build("result = lathe([(0, 0), (10, 0), (10, 5), (0, 5)])")["volume"]
    half = build("result = lathe([(0, 0), (10, 0), (10, 5), (0, 5)], angle=180)")["volume"]
    assert half == pytest.approx(full / 2, rel=1e-4)


@pytest.mark.cad
def test_enclosure_has_the_outside_size_asked_for_and_the_volume_hand_calculation_gives():
    m = build("result = enclosure(90, 60, 30, wall=2, corner_radius=3)")
    assert m["valid"]
    assert sorted(m["size"]) == pytest.approx([30, 60, 90])
    # outer 90x60 with r=3 corners, less the 86x56 cavity (r=1) 28 mm deep
    outer = (90 * 60 - (4 - math.pi) * 9) * 30
    inner = (86 * 56 - (4 - math.pi) * 1) * 28
    assert m["volume"] == pytest.approx(outer - inner, rel=2e-3)


@pytest.mark.cad
def test_enclosure_screw_posts_have_the_right_pilot_holes():
    m = build('result = enclosure(80, 50, 25, wall=2, screw="M3")')
    pilots = [h for h in m["holes"] if h["kind"] == "hole" and abs(h["diameter"] - 2.5) < 0.01]
    posts = [h for h in m["holes"] if h["kind"] == "boss" and abs(h["diameter"] - 6.5) < 0.01]
    assert len(pilots) == 4 and len(posts) == 4


@pytest.mark.cad
def test_a_friction_lid_goes_inside_its_box_without_touching_it():
    from build123d import Pos, Rot

    box = enclosure(90, 60, 30, wall=2, corner_radius=3)
    lid = enclosure_lid(90, 60, wall=2, corner_radius=3, thickness=2)
    placed = Pos(0, 0, 32) * (Rot(180, 0, 0) * lid)
    assert (box & placed).volume < 1e-3
    # ... and it really does sit in the opening: its rim reaches below the box's rim.
    assert placed.bounding_box().min.Z == pytest.approx(28.0)


@pytest.mark.cad
def test_a_screwed_lid_has_a_clearance_hole_over_every_post():
    from build123d import GeomType
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    def centres(shape, diameter):
        out = set()
        for face in shape.faces().filter_by(GeomType.CYLINDER):
            cyl = BRepAdaptor_Surface(face.wrapped).Cylinder()
            if abs(cyl.Radius() * 2 - diameter) < 0.05:
                loc = cyl.Axis().Location()
                out.add((round(loc.X(), 1), round(loc.Y(), 1)))
        return out

    box = enclosure(90, 60, 30, wall=2, corner_radius=3, screw="M3")
    lid = enclosure_lid(90, 60, wall=2, corner_radius=3, screw="M3")
    assert centres(box, 2.5) == centres(lid, 3.4)
    assert len(centres(lid, 3.4)) == 4
