"""The prompts, what a correct answer to each looks like, and a script that proves it.

Every case carries a `reference`: a build123d script that really does satisfy the
case's own expectations. It is not what the model is shown. It exists so a failing
live run can be trusted to mean the model got it wrong, rather than that the case
asked for something impossible or the scorer is miscounting. The reference tests
run the real kernel and need no LLM, so they cost nothing and run in CI.

Expectations are written from the wording of the prompt alone (see check.py).
Tiers say how hard the request is for a model, not how hard the part is to draw:

    easy    one or two primitives and some holes
    medium  a recognisable product feature, a library helper, or a revolved part
    hard    needs facts about a real-world part, or careful multi-feature layout
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    tier: str
    prompt: str
    expect: dict
    reference: str


def around(volume: float, fraction: float = 0.02) -> tuple[float, float]:
    """A volume range: solid-vs-hollow is the thing being checked, not the last decimal."""
    return (volume * (1 - fraction), volume * (1 + fraction))


def disc(diameter: float, height: float) -> float:
    return math.pi * (diameter / 2) ** 2 * height


H = "from build123d import *\n\n"

CASES: list[Case] = [
    # ------------------------------------------------------------------ easy
    Case(
        id="plate-4-holes",
        tier="easy",
        prompt=(
            "A rectangular mounting plate, 100 mm long, 60 mm wide and 8 mm thick, with a 6 mm hole "
            "near each corner, 10 mm in from each edge."
        ),
        expect={
            "size": (100, 60, 8),
            "holes": [{"diameter": 6, "count": 4}],
            "pattern": {"diameter": 6, "spacing": (80, 40)},
            "volume": around(100 * 60 * 8 - 4 * disc(6, 8)),
        },
        reference=H
        + """with BuildPart() as plate:
    Box(100, 60, 8)
    with Locations((40, 20), (-40, 20), (40, -20), (-40, -20)):
        Hole(radius=3)

result = plate.part
""",
    ),
    Case(
        id="round-spacer",
        tier="easy",
        prompt="A round spacer 20 mm in outside diameter, with an 8 mm bore, 12 mm long.",
        expect={
            "size": (20, 20, 12),
            "holes": [{"diameter": 8, "count": 1}],
            "volume": around(disc(20, 12) - disc(8, 12)),
        },
        reference=H
        + """with BuildPart() as spacer:
    Cylinder(10, 12)
    Cylinder(4, 40, mode=Mode.SUBTRACT)

result = spacer.part
""",
    ),
    Case(
        id="l-bracket",
        tier="easy",
        prompt=(
            "An L-bracket made from 4 mm thick, 30 mm wide plate. One leg lies flat and measures 50 mm "
            "from the outer corner; the other stands up 50 mm tall, also measured on the outside. "
            "Each leg has two 5 mm holes through it."
        ),
        expect={
            "size": (50, 30, 50),
            "holes": [{"diameter": 5, "count": 4}],
            "volume": around(50 * 30 * 4 + 46 * 30 * 4 - 4 * disc(5, 4)),
        },
        reference=H
        + """corner = (Align.MIN, Align.CENTER, Align.MIN)
with BuildPart() as bracket:
    Box(50, 30, 4, align=corner)
    Box(4, 30, 50, align=corner)
    for x in (20, 40):
        with Locations((x, 0, 2)):
            Cylinder(2.5, 20, mode=Mode.SUBTRACT)
    for z in (20, 40):
        with Locations(Location((2, 0, z), (0, 90, 0))):
            Cylinder(2.5, 20, mode=Mode.SUBTRACT)

result = bracket.part
""",
    ),
    Case(
        id="round-flange",
        tier="easy",
        prompt=(
            "A round flange 80 mm in diameter and 10 mm thick, with a 30 mm centre bore and six 6 mm "
            "bolt holes evenly spaced on a 60 mm diameter circle."
        ),
        expect={
            "size": (80, 80, 10),
            "holes": [{"diameter": 30, "count": 1}, {"diameter": 6, "count": 6}],
            "volume": around(disc(80, 10) - disc(30, 10) - 6 * disc(6, 10)),
        },
        # Names its size `flange_diameter`: the app refuses any "flange" prompt whose code
        # has no such variable (see _wants_flange in main.py), so a correct answer has to.
        reference=H
        + """flange_diameter = 80  # mm
flange_thickness = 10  # mm
bore_diameter = 30  # mm
bolt_circle_diameter = 60  # mm
bolt_hole_diameter = 6  # mm

with BuildPart() as flange:
    Cylinder(flange_diameter / 2, flange_thickness)
    Cylinder(bore_diameter / 2, 4 * flange_thickness, mode=Mode.SUBTRACT)
    with Locations(*polar_points(6, bolt_circle_diameter / 2)):
        Cylinder(bolt_hole_diameter / 2, 4 * flange_thickness, mode=Mode.SUBTRACT)

result = flange.part
""",
    ),
    Case(
        id="rounded-block",
        tier="easy",
        prompt="A solid block 40 mm by 30 mm by 20 mm tall, with all four vertical edges rounded to a 5 mm radius.",
        expect={
            "size": (40, 30, 20),
            "volume": around(40 * 30 * 20 - 4 * (1 - math.pi / 4) * 25 * 20),
        },
        reference=H
        + """with BuildPart() as block:
    Box(40, 30, 20)
    fillet(block.edges().filter_by(Axis.Z), radius=5)

result = block.part
""",
    ),
    Case(
        id="stepped-shaft",
        tier="easy",
        prompt=(
            "A stepped shaft in one piece: 20 mm diameter for the first 30 mm, then 12 mm diameter for "
            "the next 40 mm, 70 mm long in total."
        ),
        expect={"size": (20, 20, 70), "volume": around(disc(20, 30) + disc(12, 40))},
        reference=H
        + """base = (Align.CENTER, Align.CENTER, Align.MIN)
with BuildPart() as shaft:
    Cylinder(10, 30, align=base)
    with Locations((0, 0, 30)):
        Cylinder(6, 40, align=base)

result = shaft.part
""",
    ),
    Case(
        id="pen-cup",
        tier="easy",
        prompt=(
            "A pen cup: a cylinder 70 mm in diameter and 100 mm tall, hollow with 4 mm thick walls and a "
            "5 mm thick solid bottom, open at the top."
        ),
        expect={"size": (70, 70, 100), "volume": around(disc(70, 100) - disc(62, 95))},
        reference=H
        + """base = (Align.CENTER, Align.CENTER, Align.MIN)
with BuildPart() as cup:
    Cylinder(35, 100, align=base)
    with Locations((0, 0, 5)):
        Cylinder(31, 100, align=base, mode=Mode.SUBTRACT)

result = cup.part
""",
    ),
    # ---------------------------------------------------------------- medium
    Case(
        id="electronics-box",
        tier="medium",
        prompt=(
            "An open-top electronics box, 90 mm long, 60 mm wide and 30 mm tall on the outside, with "
            "2 mm walls, a 2 mm floor and 3 mm rounded vertical corners."
        ),
        expect={"size": (90, 60, 30), "volume": (26500, 27400)},
        reference=H + "result = enclosure(90, 60, 30, wall=2, corner_radius=3)\n",
    ),
    Case(
        id="box-screw-posts",
        tier="medium",
        prompt=(
            "An open-top box 80 mm by 50 mm by 25 mm on the outside with 2 mm walls, and a screw post in "
            "each inside corner with a pilot hole for an M3 screw."
        ),
        expect={"size": (80, 50, 25), "holes": [{"diameter": 2.5, "count": 4, "tol": 0.4}]},
        reference=H + 'result = enclosure(80, 50, 25, wall=2, corner_radius=3, screw="M3")\n',
    ),
    Case(
        id="spur-gear",
        tier="medium",
        prompt="A spur gear with module 2 and 24 teeth, 10 mm thick, with an 8 mm centre bore.",
        expect={"size": (52, 52, 10), "holes": [{"diameter": 8, "count": 1}]},
        reference=H + "result = spur_gear(2, 24, 10, bore_diameter=8)\n",
    ),
    Case(
        id="bearing-block",
        tier="medium",
        prompt=(
            "A block 40 mm by 40 mm by 14 mm with a centred pocket in the top face for a 608 bearing "
            "(22 mm outside diameter, 7 mm wide), and an 8 mm hole straight through underneath it."
        ),
        expect={
            "size": (40, 40, 14),
            "holes": [{"diameter": 22.2, "count": 1, "tol": 0.4}, {"diameter": 8, "count": 1}],
        },
        reference=H
        + """with BuildPart() as block:
    Box(40, 40, 14)
    with Locations((0, 0, 3.5)):
        Cylinder(11.1, 7, mode=Mode.SUBTRACT)
    Cylinder(4, 40, mode=Mode.SUBTRACT)

result = block.part
""",
    ),
    Case(
        id="v-pulley",
        tier="medium",
        prompt=(
            "A V-groove pulley 60 mm in outside diameter and 10 mm wide with an 8 mm bore. The V-groove "
            "around the rim is 6 mm wide at the top and 4 mm deep."
        ),
        expect={"size": (60, 60, 10), "holes": [{"diameter": 8, "count": 1}], "volume": (24500, 26900)},
        reference=H
        + """result = lathe([(4, -5), (30, -5), (30, -3), (26, 0), (30, 3), (30, 5), (4, 5)])
""",
    ),
    Case(
        id="spool",
        tier="medium",
        prompt=(
            "A spool: a 50 mm diameter core 40 mm long with a 60 mm diameter, 3 mm thick flange on each "
            "end, and an 8 mm hole through the centre."
        ),
        expect={"size": (60, 60, 46), "holes": [{"diameter": 8, "count": 1}]},
        # Names its size `flange_diameter` for the same reason as round-flange above.
        reference=H
        + """flange_diameter = 60  # mm
flange_thickness = 3  # mm
core_diameter = 50  # mm
core_length = 40  # mm
bore_diameter = 8  # mm

fr, cr, br = flange_diameter / 2, core_diameter / 2, bore_diameter / 2
total = core_length + 2 * flange_thickness
result = lathe([
    (br, 0), (fr, 0), (fr, flange_thickness), (cr, flange_thickness),
    (cr, flange_thickness + core_length), (fr, flange_thickness + core_length), (fr, total), (br, total),
])
""",
    ),
    Case(
        id="grid-plate",
        tier="medium",
        prompt=(
            "A 100 mm by 100 mm plate, 3 mm thick, with a 5 by 5 grid of 4 mm holes spaced 15 mm apart, "
            "centred on the plate."
        ),
        expect={
            "size": (100, 100, 3),
            "holes": [{"diameter": 4, "count": 25}],
            "pattern": {"diameter": 4, "spacing": (60, 60)},
        },
        reference=H
        + """with BuildPart() as plate:
    Box(100, 100, 3)
    with Locations(*grid_points(5, 5, 15, 15)):
        Cylinder(2, 10, mode=Mode.SUBTRACT)

result = plate.part
""",
    ),
    Case(
        id="hex-standoff",
        tier="medium",
        prompt="A hex standoff 6 mm across the flats and 20 mm long, with a 2.5 mm hole all the way through.",
        expect={"size": (6, 6 / math.cos(math.radians(30)), 20), "holes": [{"diameter": 2.5, "count": 1}]},
        reference=H
        + """with BuildPart() as standoff:
    with BuildSketch():
        RegularPolygon(3, 6, major_radius=False)
    extrude(amount=20)
    Cylinder(1.25, 60, mode=Mode.SUBTRACT)

result = standoff.part
""",
    ),
    Case(
        id="cable-organizer",
        tier="medium",
        prompt=(
            "A cable organizer block 100 mm long, 20 mm wide and 15 mm thick, with six evenly spaced "
            "8 mm holes in a row, drilled straight through the 15 mm thickness."
        ),
        expect={"size": (100, 20, 15), "holes": [{"diameter": 8, "count": 6}]},
        reference=H
        + """with BuildPart() as block:
    Box(100, 20, 15)
    with Locations(*[((i - 2.5) * 16, 0) for i in range(6)]):
        Cylinder(4, 40, mode=Mode.SUBTRACT)

result = block.part
""",
    ),
    Case(
        id="knob",
        tier="medium",
        prompt="A round knob 40 mm in diameter and 20 mm tall, with a 6 mm hole drilled 12 mm up into the bottom for a shaft.",
        expect={"size": (40, 40, 20), "holes": [{"diameter": 6, "count": 1}]},
        reference=H
        + """base = (Align.CENTER, Align.CENTER, Align.MIN)
with BuildPart() as knob:
    Cylinder(20, 20, align=base)
    Cylinder(3, 12, align=base, mode=Mode.SUBTRACT)

result = knob.part
""",
    ),
    # ------------------------------------------------------------------ hard
    Case(
        id="pi-case",
        tier="hard",
        prompt=(
            "A case for a Raspberry Pi 4: an open-top box with 2 mm walls, big enough to hold the "
            "85 mm by 56 mm board with 2 mm spare on every side, and four 5 mm tall standoffs inside it "
            "matching the Pi's mounting holes (58 mm by 49 mm spacing), each with a 2.5 mm hole for an "
            "M2.5 screw."
        ),
        expect={
            "size_at_least": (93, 64, 7),
            "holes": [{"diameter": 2.5, "count": 4, "tol": 0.3}],
            "pattern": {"diameter": 2.5, "spacing": (58, 49), "diameter_tol": 0.3},
        },
        reference=H
        + """pi = component("raspberry pi 4")
wall, spare, floor, height = 2, 2, 2, 25
inner_l, inner_w = pi["length"] + 2 * spare, pi["width"] + 2 * spare
base = (Align.CENTER, Align.CENTER, Align.MIN)
with BuildPart() as case:
    Box(inner_l + 2 * wall, inner_w + 2 * wall, height, align=base)
    with Locations((0, 0, floor)):
        Box(inner_l, inner_w, height, align=base, mode=Mode.SUBTRACT)
    for x, y in pi["holes"]:
        with Locations((x, y, floor)):
            Cylinder(3, 5, align=base)
        with Locations((x, y, floor + 1)):
            Cylinder(1.25, 5, align=base, mode=Mode.SUBTRACT)

result = case.part
""",
    ),
    Case(
        id="arduino-case",
        tier="hard",
        prompt=(
            "A case for an Arduino Uno: an open-top box with 2 mm walls and 2 mm spare round the "
            "68.6 mm by 53.4 mm board, with four 5 mm tall standoffs inside matching the Uno's mounting "
            "holes, each with a 2.5 mm hole."
        ),
        expect={
            "size_at_least": (72.6, 57.4, 7),
            "holes": [{"diameter": 2.5, "count": 4, "tol": 0.3}],
            "pattern": {"diameter": 2.5, "spacing": (52.07, 48.26), "tol": 0.4, "diameter_tol": 0.3},
        },
        reference=H
        + """uno = component("arduino uno")
wall, spare, floor, height = 2, 2, 2, 25
inner_l, inner_w = uno["length"] + 2 * spare, uno["width"] + 2 * spare
base = (Align.CENTER, Align.CENTER, Align.MIN)
with BuildPart() as case:
    Box(inner_l + 2 * wall, inner_w + 2 * wall, height, align=base)
    with Locations((0, 0, floor)):
        Box(inner_l, inner_w, height, align=base, mode=Mode.SUBTRACT)
    for x, y in uno["holes"]:
        with Locations((x, y, floor)):
            Cylinder(3, 5, align=base)
        with Locations((x, y, floor + 1)):
            Cylinder(1.25, 5, align=base, mode=Mode.SUBTRACT)

result = case.part
""",
    ),
    Case(
        id="nema17-plate",
        tier="hard",
        prompt=(
            "A flat mounting plate for a NEMA 17 stepper motor, 60 mm square and 5 mm thick, with a 22 mm "
            "hole in the centre for the motor's pilot boss and four 3.4 mm holes at the motor's standard "
            "31 mm hole spacing."
        ),
        expect={
            "size": (60, 60, 5),
            "holes": [{"diameter": 22, "count": 1}, {"diameter": 3.4, "count": 4}],
            "pattern": {"diameter": 3.4, "spacing": (31, 31)},
        },
        reference=H
        + """motor = component("nema 17")
half = motor["hole_spacing"] / 2
with BuildPart() as plate:
    Box(60, 60, 5)
    Cylinder(motor["pilot_diameter"] / 2, 20, mode=Mode.SUBTRACT)
    with Locations((half, half), (-half, half), (half, -half), (-half, -half)):
        Cylinder(1.7, 20, mode=Mode.SUBTRACT)

result = plate.part
""",
    ),
    Case(
        id="vase",
        tier="hard",
        prompt=(
            "A vase 120 mm tall and 60 mm across at its widest, narrowing to a 30 mm diameter opening at "
            "the top, hollow with 3 mm walls and a 5 mm thick solid base."
        ),
        expect={"size": (60, 60, 120)},
        reference=H
        + """result = lathe([
    (0, 0), (18, 0), (28, 15), (30, 40), (26, 80), (17, 105), (15, 120),
    (12, 120), (14, 105), (23, 80), (27, 40), (25, 15), (15, 5), (0, 5),
])
""",
    ),
    # The only case that is a mechanism. The prompt-diet sections that matter most
    # (the mechanism rules and the clamp example, ~1,170 tokens) are sent only to
    # requests like this one, so without it the diet's biggest cut would go
    # unmeasured. Expectations are what the words ask for: more than one part,
    # the arm clear of the base's height, and a motion setup the viewer can drive.
    # Nothing here dictates how the model builds it, and the prompt deliberately
    # isn't the clamp example's two arms on two pins.
    Case(
        id="lever",
        tier="hard",
        prompt=(
            "A pivoting lever: a base plate 60 mm long, 30 mm wide and 5 mm thick with a 6 mm pin standing "
            "up from the middle of it, and a lever arm 80 mm long, 12 mm wide and 4 mm thick that turns on "
            "the pin. Make the arm a separate part from the base, with its hole a sliding fit on the pin, "
            "and set it up so I can swing it."
        ),
        expect={
            "size_at_least": (80, 30, 9),  # the arm is the longest thing; it rides on the plate, 5 + 4 mm
            "parts_at_least": 2,
            "motion": {"joints_at_least": 1},
        },
        reference=H
        + """base_length = 60.0  # mm
base_width = 30.0  # mm
base_thickness = 5.0  # mm
pin_diameter = 6.0  # mm
arm_length = 80.0  # mm
arm_width = 12.0  # mm
arm_thickness = 4.0  # mm
clearance = 0.3  # mm, sliding fit

arm_z = base_thickness + clearance
pin_height = arm_z + arm_thickness + 1.0
cut_length = 4 * pin_height

with BuildPart() as base:
    Box(base_length, base_width, base_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cylinder(pin_diameter / 2, pin_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
base_part = base.part
base_part.label = "base"

with BuildPart() as arm:
    with Locations((arm_length / 2 - arm_width / 2, 0, 0)):
        Box(arm_length, arm_width, arm_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cylinder((pin_diameter + clearance) / 2, cut_length, mode=Mode.SUBTRACT)
arm_part = Pos(0, 0, arm_z) * arm.part
arm_part.label = "arm"

result = Compound(label="lever", children=[base_part, arm_part])

motion = {
    "ground": "base",
    "joints": [{"parts": ("base", "arm"), "pivot": (0, 0), "drive": 1}],
    "attached": [],
    "range": (-45, 45),
}
""",
    ),
]

BY_ID = {c.id: c for c in CASES}
assert len(BY_ID) == len(CASES), "case ids must be unique"
