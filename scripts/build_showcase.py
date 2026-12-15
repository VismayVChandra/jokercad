"""Builds the showcase: ready-made parts a visitor can open without the password.

    cd backend && python ../scripts/build_showcase.py

Each example is real build123d code, run through the same executor, measured and
self-checked the same way as anything a user generates, then saved as a response
the page can show with no server work at all (frontend/showcase/*.json). That is
the point: a visitor who hasn't entered the password costs nothing, no model quota
and no CPU, yet sees the real viewer, parameters, geometry inspector, print
check, drawing and exports working on real parts.

Nothing here calls a model. Re-run it after changing an example or the engine;
tests/test_showcase.py rebuilds every example's code and fails if one stops
building or no longer matches its own declared intent.
"""

import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.cad.executor import run_build123d_code  # noqa: E402
from app.cad.selfcheck import check_part  # noqa: E402

OUT = ROOT / "frontend" / "showcase"

EXAMPLES = [
    {
        "id": "spur-gear",
        "title": "Spur gear",
        "blurb": "24 teeth, module 2, 8 mm bore",
        "prompt": "a spur gear with module 2, 24 teeth, 10mm face width and an 8mm bore",
        "spec": {
            "part": "spur_gear",
            "units": "mm",
            "dimensions": {"module": 2, "teeth": 24, "face_width": 10, "bore_diameter": 8},
            "features": [{"type": "hole", "diameter": 8, "count": 1}],
            "constraints": [],
            "explicit": ["module 2", "24 teeth", "10 mm face width", "8 mm bore"],
            "assumptions": ["20 degree pressure angle, the standard involute"],
        },
        "code": """module = 2.0  # mm
teeth = 24  # count
face_width = 10.0  # mm
pressure_angle = 20.0  # degrees
bore_diameter = 8.0  # mm

result = spur_gear(module, teeth, face_width, pressure_angle=pressure_angle, bore_diameter=bore_diameter)
""",
    },
    {
        "id": "bearing-housing",
        "title": "Bearing housing",
        "blurb": "Flange with four bolt holes",
        "prompt": "a flanged bearing housing: 40mm body diameter, 30mm tall, a 22mm bore all the way through, and an 8mm thick flange with four 6mm mounting holes",
        "spec": {
            "part": "flanged_bearing_housing",
            "units": "mm",
            "dimensions": {"outer_diameter": 70, "height": 30, "bore_diameter": 22, "flange_thickness": 8},
            "features": [
                {"type": "hole", "diameter": 22, "count": 1},
                {"type": "hole_pattern", "diameter": 6, "count": 4},
            ],
            "constraints": [{"type": "symmetric", "feature": "hole_pattern"}],
            "explicit": ["40 mm body", "30 mm tall", "22 mm bore through", "8 mm flange", "four 6 mm holes"],
            "assumptions": [
                "flange diameter 70 mm, the body plus five hole diameters, since none was given",
                "bolt circle 55 mm, midway between the body and the flange edge",
            ],
        },
        "code": """body_diameter = 40.0  # mm
body_height = 30.0  # mm
bore_diameter = 22.0  # mm
flange_diameter = 70.0  # mm
flange_thickness = 8.0  # mm
bolt_circle_diameter = 55.0  # mm
hole_diameter = 6.0  # mm
hole_count = 4  # count

through_length = 4 * body_height  # longer than the whole part, so every cut goes right through

with BuildPart() as bp:
    with Locations((0, 0, flange_thickness / 2)):
        Cylinder(radius=flange_diameter / 2, height=flange_thickness)
    with Locations((0, 0, body_height / 2)):
        Cylinder(radius=body_diameter / 2, height=body_height)
    Cylinder(radius=bore_diameter / 2, height=through_length, mode=Mode.SUBTRACT)
    # the bolt circle lies outside the body, so these only cut the flange
    with PolarLocations(bolt_circle_diameter / 2, int(hole_count)):
        Cylinder(radius=hole_diameter / 2, height=through_length, mode=Mode.SUBTRACT)
result = bp.part
""",
    },
    {
        "id": "v-pulley",
        "title": "V-groove pulley",
        "blurb": "Revolved from its cross-section",
        "prompt": "a V-groove pulley, 60mm outer diameter, 16mm wide, with an 8mm bore",
        "spec": {
            "part": "v_groove_pulley",
            "units": "mm",
            "dimensions": {"outer_diameter": 60, "thickness": 16, "bore_diameter": 8},
            "features": [{"type": "hole", "diameter": 8, "count": 1}],
            "constraints": [],
            "explicit": ["60 mm outer diameter", "16 mm wide", "8 mm bore"],
            "assumptions": ["V groove 6 mm deep and 10 mm wide at the rim, centred on the width"],
        },
        "code": """outer_diameter = 60.0  # mm
bore_diameter = 8.0  # mm
thickness = 16.0  # mm
groove_depth = 6.0  # mm
groove_width = 10.0  # mm, measured at the rim

r_out = outer_diameter / 2
r_in = bore_diameter / 2
half = thickness / 2
profile_points = [
    (r_in, -half),
    (r_out, -half),
    (r_out, -groove_width / 2),
    (r_out - groove_depth, 0),  # the V's vertex
    (r_out, groove_width / 2),
    (r_out, half),
    (r_in, half),
]

with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon(*profile_points, align=None)
    revolve(axis=Axis.Z)
result = bp.part
""",
    },
    {
        "id": "phone-stand",
        "title": "Phone stand",
        "blurb": "65° back support, front lip",
        "prompt": "a phone stand, 70mm wide, with a back support leaning at 65 degrees and a front lip to hold the phone",
        "spec": {
            "part": "phone_stand",
            "units": "mm",
            "dimensions": {"width": 70, "lean_angle": 65},
            "features": [],
            "constraints": [],
            "explicit": ["70 mm wide", "back support leaning at 65 degrees", "front lip"],
            "assumptions": [
                "6 mm thick throughout",
                "a 12 mm slot between the lip and the support, for a phone in a case",
                "a 14 mm tall lip and a 70 mm long support",
            ],
        },
        "code": """width = 70.0  # mm
thickness = 6.0  # mm
lean_angle = 65.0  # degrees from horizontal
slot_width = 12.0  # mm, between the lip and the support
lip_thickness = 5.0  # mm
lip_height = 14.0  # mm
support_length = 70.0  # mm, along the slope

# Side profile on Plane.XZ: x runs front to back, y is up.
a = math.radians(lean_angle)
slope = (math.cos(a), math.sin(a))  # up and backwards
normal = (-math.sin(a), math.cos(a))  # towards the front of the support
front_of_support_x = lip_thickness + slot_width  # where its front face meets the base top
back_x = front_of_support_x - thickness / math.tan(a) + thickness / math.sin(a)  # base back edge at the floor
top_back = (back_x + support_length * slope[0], support_length * slope[1])
top_front = (top_back[0] + thickness * normal[0], top_back[1] + thickness * normal[1])
side_points = [
    (0, 0),
    (back_x, 0),
    top_back,
    top_front,
    (front_of_support_x, thickness),
    (lip_thickness, thickness),
    (lip_thickness, lip_height),
    (0, lip_height),
]

with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon(*side_points, align=None)
    extrude(amount=width / 2, both=True)
result = bp.part
""",
    },
    {
        "id": "l-bracket",
        "title": "L-bracket",
        "blurb": "50 mm arms, a hole in each",
        "prompt": "an L-bracket with 50mm arms, 5mm thick, with a 6mm mounting hole in each arm",
        "spec": {
            "part": "l_bracket",
            "units": "mm",
            "dimensions": {"arm_length": 50, "material_thickness": 5, "width": 30},
            "features": [{"type": "hole", "diameter": 6, "count": 2}],
            "constraints": [],
            "explicit": ["50 mm arms", "5 mm thick", "6 mm hole in each arm"],
            "assumptions": ["30 mm wide", "each hole centred on its arm", "sharp inside corner, no fillet asked for"],
        },
        "code": """arm_length = 50.0  # mm
material_thickness = 5.0  # mm
width = 30.0  # mm
hole_diameter = 6.0  # mm

hole_offset = arm_length / 2  # each hole sits in the middle of its arm
cut_length = 4 * arm_length

with BuildPart() as bp:
    # the flat arm, lying on z = 0
    with Locations((arm_length / 2, 0, material_thickness / 2)):
        Box(arm_length, width, material_thickness)
    # the upright arm, rising from its left end
    with Locations((material_thickness / 2, 0, arm_length / 2)):
        Box(material_thickness, width, arm_length)
    # a hole through the flat arm, and one through the upright arm
    with Locations((hole_offset + material_thickness / 2, 0, 0)):
        Cylinder(hole_diameter / 2, cut_length, mode=Mode.SUBTRACT)
    with Locations((0, 0, hole_offset + material_thickness / 2)):
        Cylinder(hole_diameter / 2, cut_length, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
result = bp.part
""",
    },
    {
        "id": "gripper",
        "title": "Gripper",
        "blurb": "Moving assembly: drag the Motion slider",
        "prompt": "a two-finger gripper: a base plate with mounting holes, two symmetrical fingers that pivot on 6mm pins, and a pin for each pivot, designed to be 3D printed",
        "spec": {
            "part": "two_finger_gripper",
            "units": "mm",
            "dimensions": {"base_length": 70, "base_width": 40, "pin_diameter": 6},
            "features": [{"type": "hole", "diameter": 6.3, "count": 2}, {"type": "hole", "diameter": 4, "count": 4}],
            "constraints": [{"type": "symmetric", "feature": "fingers"}],
            "explicit": ["base plate with mounting holes", "two symmetrical fingers", "6 mm pivot pins"],
            "assumptions": [
                "sliding fit for printing: holes 0.3 mm wider than the pins",
                "0.3 mm gap between the base and each finger",
                "four 4 mm mounting holes near the corners",
            ],
        },
        "code": """base_length = 70.0  # mm
base_width = 40.0  # mm
base_thickness = 6.0  # mm
pivot_spacing = 30.0  # mm, between the two pivots
pin_diameter = 6.0  # mm
finger_length = 55.0  # mm
finger_width = 12.0  # mm
finger_thickness = 5.0  # mm
mount_hole_diameter = 4.0  # mm
clearance = 0.3  # mm, sliding fit for printing

hole_diameter = pin_diameter + clearance
finger_z = base_thickness + clearance  # fingers sit just above the base without touching it
stack_height = finger_z + finger_thickness
cut_length = 4 * stack_height  # longer than the whole stack, so holes go right through
left_pivot = (-pivot_spacing / 2, 0)
right_pivot = (pivot_spacing / 2, 0)
mount_x = base_length / 2 - 6
mount_y = base_width / 2 - 6

with BuildPart() as base:
    Box(base_length, base_width, base_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
    with Locations((*left_pivot, 0), (*right_pivot, 0)):
        Cylinder(hole_diameter / 2, cut_length, mode=Mode.SUBTRACT)
    with Locations((mount_x, mount_y, 0), (-mount_x, mount_y, 0), (mount_x, -mount_y, 0), (-mount_x, -mount_y, 0)):
        Cylinder(mount_hole_diameter / 2, cut_length, mode=Mode.SUBTRACT)
base_part = base.part
base_part.label = "base"

# One finger, built with its pivot hole on the origin, reaching forward (+y).
with BuildPart() as finger:
    with Locations((0, finger_length / 2 - finger_width / 2, 0)):
        Box(finger_width, finger_length, finger_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cylinder(hole_diameter / 2, cut_length, mode=Mode.SUBTRACT)
# Moving each copy onto its pivot puts its hole exactly over the base's hole.
left_finger = Pos(*left_pivot, finger_z) * finger.part
left_finger.label = "left finger"
right_finger = Pos(*right_pivot, finger_z) * mirror(finger.part, about=Plane.YZ)
right_finger.label = "right finger"

pins = []
for name, pivot in (("left pin", left_pivot), ("right pin", right_pivot)):
    pin = Pos(*pivot, 0) * Cylinder(pin_diameter / 2, stack_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
    pin.label = name
    pins.append(pin)

result = Compound(label="gripper", children=[base_part, left_finger, right_finger, *pins])

# How it moves: each finger turns on its pin, the two mirrored; the pins stay in the base.
motion = {
    "ground": "base",
    "joints": [
        {"parts": ("base", "left finger"), "pivot": left_pivot, "drive": 1},
        {"parts": ("base", "right finger"), "pivot": right_pivot, "drive": -1},
    ],
    "attached": [("left pin", "base"), ("right pin", "base")],
    "range": (-30, 30),
}
""",
    },
]


def build(example: dict) -> dict:
    result = run_build123d_code(example["code"])
    if not result.ok:
        raise SystemExit(f"{example['id']} did not build:\n{result.error}")
    stats = result.stats or {}
    report = check_part(example["spec"], stats)
    if report is not None and report.failures:
        raise SystemExit(
            f"{example['id']} disagrees with its own declared intent: "
            + "; ".join(f"{c.name} (wanted {c.expected}, built {c.actual})" for c in report.failures)
        )
    if stats.get("overlaps"):
        raise SystemExit(f"{example['id']} has overlapping parts: {stats['overlaps']}")
    return {
        "ok": True,
        "provider_used": "showcase",
        "code": example["code"],
        "glb_base64": base64.b64encode(result.glb_bytes).decode("ascii"),
        "attempts": 1,
        "parts": stats.get("assembly"),
        "motion": stats.get("motion"),
        "spec": example["spec"],
        "check": report.as_dict() if report is not None else None,
        "measured": stats.get("measured"),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    index = []
    for example in EXAMPLES:
        response = build(example)
        (OUT / f"{example['id']}.json").write_text(json.dumps(response), encoding="utf-8")
        size = (OUT / f"{example['id']}.json").stat().st_size
        print(f"{example['id']:<16} {size / 1024:7.0f} KB  checks: "
              f"{(response['check'] or {}).get('checked', '-')}  parts: {response['parts'] or 1}")
        index.append({k: example[k] for k in ("id", "title", "blurb", "prompt")})
    (OUT / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    print(f"wrote {len(index)} examples to {OUT}")


if __name__ == "__main__":
    main()
