"""The showcase's parts: real build123d code, a declared intent, and where each sits on the ladder.

Four tiers, by what it takes to get the part right, not by how it looks:

    easy     a primitive or two and some holes
    medium   a profile, a revolve, a library gear, or an angle worked out
    hard     several parts that have to fit each other, standard fasteners,
             bearings and springs, or a curved profile with wall thickness
    hardest  mechanisms: parts that move, or mesh, and must not collide

Each `spec` is what the AI would declare before writing the code. The build
script measures the finished solid and refuses to save an example that disagrees
with its own spec, so what the page shows as "checked" really was.
"""

TIERS = ["easy", "medium", "hard", "hardest"]

EXAMPLES = [
    # ------------------------------------------------------------------ easy
    {
        "id": "mounting-plate",
        "tier": "easy",
        "title": "Mounting plate",
        "blurb": "A plate with a hole in each corner",
        "shows": ["Hole pattern", "Parameters"],
        "prompt": "a rectangular mounting plate, 100 mm long, 60 mm wide and 8 mm thick, with a 6 mm hole near each corner, 10 mm in from each edge",
        "spec": {
            "part": "mounting_plate",
            "units": "mm",
            "dimensions": {"length": 100, "width": 60, "thickness": 8, "hole_inset": 10},
            "features": [{"type": "hole_pattern", "diameter": 6, "count": 4}],
            "constraints": [{"type": "symmetric", "feature": "hole_pattern"}],
            "explicit": ["100 x 60 x 8 mm plate", "a 6 mm hole near each corner", "10 mm in from each edge"],
            "assumptions": ["sharp edges: no fillet was asked for"],
        },
        "code": """length = 100.0  # mm
width = 60.0  # mm
thickness = 8.0  # mm
hole_diameter = 6.0  # mm
hole_inset = 10.0  # mm, from each edge to the hole's centre

x = length / 2 - hole_inset
y = width / 2 - hole_inset

with BuildPart() as bp:
    Box(length, width, thickness)
    with Locations((x, y), (-x, y), (x, -y), (-x, -y)):
        Cylinder(hole_diameter / 2, 2 * thickness, mode=Mode.SUBTRACT)
result = bp.part
""",
    },
    {
        "id": "round-spacer",
        "tier": "easy",
        "title": "Round spacer",
        "blurb": "A cylinder with a bore",
        "shows": ["Bore", "Parameters"],
        "prompt": "a round spacer 20 mm in outside diameter, with an 8 mm bore, 12 mm long",
        "spec": {
            "part": "round_spacer",
            "units": "mm",
            "dimensions": {"outer_diameter": 20, "height": 12, "bore_diameter": 8},
            "features": [{"type": "hole", "diameter": 8, "count": 1}],
            "constraints": [],
            "explicit": ["20 mm outside diameter", "8 mm bore", "12 mm long"],
            "assumptions": ["the bore goes all the way through"],
        },
        "code": """outer_diameter = 20.0  # mm
bore_diameter = 8.0  # mm
length = 12.0  # mm

with BuildPart() as bp:
    Cylinder(outer_diameter / 2, length)
    Cylinder(bore_diameter / 2, 4 * length, mode=Mode.SUBTRACT)
result = bp.part
""",
    },
    {
        "id": "hex-standoff",
        "tier": "easy",
        "title": "Hex standoff",
        "blurb": "M3 tap hole from the standard-parts table",
        "shows": ["Standard parts", "Hexagon"],
        "prompt": "a hex standoff for M3 screws, 5.5 mm across the flats and 20 mm long",
        "spec": {
            "part": "hex_standoff",
            "units": "mm",
            "dimensions": {"height": 20, "across_flats": 5.5},
            "features": [{"type": "hole", "diameter": 2.5, "count": 1}],
            "constraints": [],
            "explicit": ["for M3 screws", "5.5 mm across the flats", "20 mm long"],
            "assumptions": ["a 2.5 mm tap hole, the standard size to thread an M3, all the way through"],
        },
        "code": """across_flats = 5.5  # mm
length = 20.0  # mm
thread = "M3"

hole_diameter = tap_hole(thread)  # the size to cut a thread into
circumradius = across_flats / math.sqrt(3)  # RegularPolygon wants centre-to-corner

with BuildPart() as bp:
    with BuildSketch(Plane.XY):
        RegularPolygon(circumradius, 6)
    extrude(amount=length)
    Cylinder(hole_diameter / 2, 4 * length, mode=Mode.SUBTRACT)
result = bp.part
""",
    },
    {
        "id": "l-bracket",
        "tier": "easy",
        "title": "L-bracket",
        "blurb": "50 mm arms, a hole in each",
        "shows": ["Holes on two faces"],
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
    # ---------------------------------------------------------------- medium
    {
        "id": "pen-cup",
        "tier": "medium",
        "title": "Pen cup",
        "blurb": "Revolved from a cross-section",
        "shows": ["Revolve", "Wall thickness"],
        "prompt": "a pen cup 80 mm across and 100 mm tall, with 3 mm walls and a 5 mm solid base",
        "spec": {
            "part": "pen_cup",
            "units": "mm",
            "dimensions": {"outer_diameter": 80, "height": 100, "wall": 3, "floor_thickness": 5},
            "features": [],
            "constraints": [],
            "explicit": ["80 mm across", "100 mm tall", "3 mm walls", "5 mm solid base"],
            "assumptions": ["open at the top, straight sides"],
        },
        "code": """outer_diameter = 80.0  # mm
height = 100.0  # mm
wall = 3.0  # mm
floor_thickness = 5.0  # mm

r_out = outer_diameter / 2
r_in = r_out - wall
profile_points = [
    (0, 0),
    (r_out, 0),
    (r_out, height),
    (r_in, height),
    (r_in, floor_thickness),
    (0, floor_thickness),
]

with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon(*profile_points, align=None)
    revolve(axis=Axis.Z)
result = bp.part
""",
    },
    {
        "id": "spur-gear",
        "tier": "medium",
        "title": "Spur gear",
        "blurb": "24 teeth, module 2, 8 mm bore",
        "shows": ["Involute teeth", "Gear helper"],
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
        "tier": "medium",
        "title": "Bearing housing",
        "blurb": "Flange with four bolt holes",
        "shows": ["Bolt circle", "Flange"],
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
        "tier": "medium",
        "title": "V-groove pulley",
        "blurb": "Revolved from its cross-section",
        "shows": ["Revolve", "Groove profile"],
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
        "tier": "medium",
        "title": "Phone stand",
        "blurb": "65° back support, front lip",
        "shows": ["Angles worked out", "Side profile"],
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
    # ------------------------------------------------------------------ hard
    {
        "id": "vase",
        "tier": "hard",
        "title": "Vase",
        "blurb": "A curved, hollow, walled profile",
        "shows": ["Curved profile", "Wall thickness"],
        "prompt": "a vase 120 mm tall and 60 mm across at its widest, narrowing to a 30 mm diameter opening at the top, hollow with 3 mm walls and a 5 mm thick solid base",
        "spec": {
            "part": "vase",
            "units": "mm",
            "dimensions": {"height": 120, "outer_diameter": 60, "wall": 3, "base_thickness": 5},
            "features": [],
            "constraints": [],
            "explicit": ["120 mm tall", "60 mm across at its widest", "30 mm opening", "3 mm walls", "5 mm base"],
            "assumptions": [
                "widest 40 mm up from the base",
                "an 18 mm radius foot, so it stands steadily",
                "the walls are offset by 3 mm sideways, which is within a few percent of 3 mm normal to the surface",
            ],
        },
        "code": """height = 120.0  # mm
widest_diameter = 60.0  # mm
widest_height = 40.0  # mm
opening_diameter = 30.0  # mm
foot_diameter = 36.0  # mm
wall = 3.0  # mm
base_thickness = 5.0  # mm

foot_r = foot_diameter / 2
widest_r = widest_diameter / 2
opening_r = opening_diameter / 2
z_low = 0.125 * height
z_high = 0.667 * height
z_neck = 0.875 * height

# The outside from the foot up to the rim, then the inside back down: one
# closed outline, revolved around the axis.
outer = [
    (foot_r, 0),
    (widest_r * 0.93, z_low),
    (widest_r, widest_height),
    (widest_r * 0.87, z_high),
    (opening_r * 1.13, z_neck),
    (opening_r, height),
]
inner = [
    (opening_r - wall, height),
    (opening_r * 1.13 - wall, z_neck),
    (widest_r * 0.87 - wall, z_high),
    (widest_r - wall, widest_height),
    (widest_r * 0.93 - wall, z_low),
    (foot_r - wall, base_thickness),
]
profile_points = [(0, 0)] + outer + inner + [(0, base_thickness)]

with BuildPart() as bp:
    with BuildSketch(Plane.XZ):
        Polygon(*profile_points, align=None)
    revolve(axis=Axis.Z)
result = bp.part
""",
    },
    {
        "id": "enclosure",
        "tier": "hard",
        "title": "Enclosure with lid",
        "blurb": "Box, screw posts and a lid that lines up",
        "shows": ["Two parts", "Screw posts", "Rounded corners"],
        "prompt": "an electronics enclosure 80 x 50 x 25 mm with rounded corners, four screw posts for M3 screws, and a flat lid with matching holes",
        "spec": {
            "part": "enclosure",
            "units": "mm",
            "dimensions": {"length": 80, "width": 50},
            "features": [{"type": "hole_pattern", "diameter": 3.4, "count": 4}],
            "constraints": [{"type": "symmetric", "feature": "hole_pattern"}],
            "explicit": ["80 x 50 x 25 mm", "rounded corners", "four screw posts for M3", "a lid with matching holes"],
            "assumptions": [
                "2 mm walls and floor, 4 mm corner radius",
                "posts 7 mm across with 2.5 mm pilot holes, 10 mm deep",
                "lid 2 mm thick with 3.4 mm clearance holes, shown lifted 12 mm above the box",
            ],
        },
        "code": """length = 80.0  # mm
width = 50.0  # mm
height = 25.0  # mm
wall = 2.0  # mm
corner_radius = 4.0  # mm
post_diameter = 7.0  # mm
pilot_diameter = 2.5  # mm
lid_hole_diameter = 3.4  # mm
lid_thickness = 2.0  # mm
lid_lift = 12.0  # mm, how far the lid is shown above the box

post_x = length / 2 - wall - 4.5
post_y = width / 2 - wall - 4.5
posts = [(post_x, post_y), (-post_x, post_y), (post_x, -post_y), (-post_x, -post_y)]

with BuildPart() as box:
    with BuildSketch():
        RectangleRounded(length, width, corner_radius)
    extrude(amount=height)
    with BuildSketch(Plane.XY.offset(wall)):
        RectangleRounded(length - 2 * wall, width - 2 * wall, corner_radius - wall)
    extrude(amount=height, mode=Mode.SUBTRACT)
    with Locations(*[(x, y, wall) for x, y in posts]):
        Cylinder(post_diameter / 2, height - wall, align=(Align.CENTER, Align.CENTER, Align.MIN))
    with Locations(*[(x, y, height - 10) for x, y in posts]):
        Cylinder(pilot_diameter / 2, 10, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
box_part = box.part
box_part.label = "box"

with BuildPart() as lid:
    with BuildSketch():
        RectangleRounded(length, width, corner_radius)
    extrude(amount=lid_thickness)
    with Locations(*posts):
        Cylinder(lid_hole_diameter / 2, 4 * lid_thickness, mode=Mode.SUBTRACT)
lid_part = Pos(0, 0, height + lid_lift) * lid.part
lid_part.label = "lid"

result = Compound(label="enclosure", children=[box_part, lid_part])
""",
    },
    {
        "id": "bolted-joint",
        "tier": "hard",
        "title": "Bolted joint",
        "blurb": "Two plates, two M6 bolts, washers and nuts",
        "shows": ["Standard fasteners", "8 parts", "No collisions"],
        "prompt": "two 50 x 30 x 6 mm plates bolted together with two M6 socket head bolts, with a washer under each head and a nut on the other side",
        "spec": {
            "part": "bolted_joint",
            "units": "mm",
            "dimensions": {"length": 50, "width": 30},
            "features": [{"type": "hole_pattern", "diameter": 6.6, "count": 2}],
            "constraints": [],
            "explicit": ["two 50 x 30 x 6 mm plates", "two M6 socket head bolts", "a washer under each head", "a nut on the other side"],
            "assumptions": [
                "20 mm bolts, 30 mm apart",
                "two 6.6 mm clearance holes, each running through both plates: the standard medium fit for M6",
                "the plates are stacked face to face",
            ],
        },
        "code": """plate_length = 50.0  # mm
plate_width = 30.0  # mm
plate_thickness = 6.0  # mm
bolt_length = 20.0  # mm
bolt_spacing = 30.0  # mm
size = "M6"

hole_diameter = clearance_hole(size)  # ISO 273 medium clearance for this bolt
bolt_x = bolt_spacing / 2
nut_height = hex_nut(size).bounding_box().size.Z
washer_thickness = washer(size).bounding_box().size.Z
head_z = 2 * plate_thickness + washer_thickness  # the bolt head sits on the washer

parts = []
for name, z in (("lower plate", 0.0), ("upper plate", plate_thickness)):
    with BuildPart() as plate:
        Box(plate_width, plate_length, plate_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((0, bolt_x), (0, -bolt_x)):
            Cylinder(hole_diameter / 2, 4 * plate_thickness, mode=Mode.SUBTRACT)
    piece = Pos(0, 0, z) * plate.part
    piece.label = name
    parts.append(piece)

for n, y in enumerate((bolt_x, -bolt_x), start=1):
    bolt = Pos(0, y, head_z) * socket_head_bolt(size, bolt_length)
    bolt.label = f"bolt {n}"
    washer_part = Pos(0, y, 2 * plate_thickness) * washer(size)
    washer_part.label = f"washer {n}"
    nut = Pos(0, y, -nut_height) * hex_nut(size)
    nut.label = f"nut {n}"
    parts += [bolt, washer_part, nut]

result = Compound(label="bolted joint", children=parts)
""",
    },
    {
        "id": "hinge",
        "tier": "hard",
        "title": "Hinge",
        "blurb": "Interleaved knuckles on a pin: drag Motion",
        "shows": ["Moving assembly", "Interleaved knuckles", "3 parts"],
        "prompt": "a door hinge: two leaves, each 25 mm wide and 40 mm tall, with three interleaved 8 mm knuckles on a 4 mm pin, that I can swing open",
        "spec": {
            "part": "door_hinge",
            "units": "mm",
            "dimensions": {"height": 42, "length": 50},
            "features": [],
            "constraints": [],
            "explicit": ["two leaves 25 mm wide and 40 mm tall", "three interleaved 8 mm knuckles", "a 4 mm pin", "swings open"],
            "assumptions": [
                "3 mm thick leaves",
                "0.3 mm between neighbouring knuckles, and 0.3 mm of clearance round the pin",
                "the pin is fixed to the first leaf and stands 1 mm proud at each end, so the whole is 42 mm tall",
                "the leaves are shown flat, 50 mm across; the slider swings the second leaf",
            ],
        },
        "code": """leaf_width = 25.0  # mm, from the pin to the leaf's edge
leaf_height = 40.0  # mm
leaf_thickness = 3.0  # mm
knuckle_diameter = 8.0  # mm
pin_diameter = 4.0  # mm
clearance = 0.3  # mm, round the pin
gap = 0.3  # mm, between neighbouring knuckles
knuckles = 3  # count, an odd number so the leaves interleave

knuckle_radius = knuckle_diameter / 2
knuckle_height = (leaf_height - (knuckles - 1) * gap) / knuckles
inner_edge = knuckle_radius + gap  # where a leaf's flat plate stops, short of the other's knuckles
cut_length = 4 * leaf_height

leaves = []
for name, side, owns in (("leaf a", -1, (0, 2)), ("leaf b", 1, (1,))):
    with BuildPart() as leaf:
        # the flat plate, full height, from the leaf's edge in to the knuckle zone
        with Locations((side * (leaf_width + inner_edge) / 2, 0, leaf_height / 2)):
            Box(leaf_width - inner_edge, leaf_thickness, leaf_height)
        # for each knuckle this leaf owns: the knuckle itself and a web joining it to the plate
        for k in owns:
            z0 = k * (knuckle_height + gap)
            with Locations((0, 0, z0)):
                Cylinder(knuckle_radius, knuckle_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
            with Locations((side * inner_edge / 2, 0, z0 + knuckle_height / 2)):
                Box(inner_edge, leaf_thickness, knuckle_height)
        Cylinder((pin_diameter + clearance) / 2, cut_length, mode=Mode.SUBTRACT)
    piece = leaf.part
    piece.label = name
    leaves.append(piece)

pin = Pos(0, 0, -1) * Cylinder(pin_diameter / 2, leaf_height + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
pin.label = "pin"

result = Compound(label="hinge", children=[*leaves, pin])

# How it moves: leaf b swings about the pin; leaf a and the pin stay put.
motion = {
    "ground": "leaf a",
    "joints": [{"parts": ("leaf a", "leaf b"), "pivot": (0, 0), "drive": 1}],
    "attached": [("pin", "leaf a")],
    "range": (-120, 120),
}
""",
    },
    {
        "id": "pillow-bearing",
        "tier": "hard",
        "title": "Housing with a bearing",
        "blurb": "A stepped bore that holds a 608 bearing",
        "shows": ["Standard bearing", "Stepped bore", "Revolve"],
        "prompt": "a flanged housing that holds a 608 bearing, with a step in the bore so the bearing stops against it, and four 5.5 mm mounting holes",
        "spec": {
            "part": "bearing_housing_with_bearing",
            "units": "mm",
            "dimensions": {"outer_diameter": 60, "height": 14},
            "features": [{"type": "hole_pattern", "diameter": 5.5, "count": 4}],
            "constraints": [{"type": "symmetric", "feature": "hole_pattern"}],
            "explicit": ["holds a 608 bearing", "a step in the bore for the bearing to stop against", "four 5.5 mm mounting holes"],
            "assumptions": [
                "60 mm flange, 6 mm thick, with a 40 mm body to 14 mm tall",
                "the bearing seat is 0.2 mm wider than the bearing, 7 mm deep",
                "an 18 mm opening beyond the step, so the shaft passes through",
                "mounting holes on a 50 mm circle",
            ],
        },
        "code": """flange_diameter = 60.0  # mm
flange_thickness = 6.0  # mm
body_diameter = 40.0  # mm
height = 14.0  # mm
opening_diameter = 18.0  # mm, beyond the step, for the shaft
seat_clearance = 0.2  # mm, extra width of the bearing seat
mount_hole_diameter = 5.5  # mm
mount_circle_diameter = 50.0  # mm
bearing_code = "608"

bore, bearing_outer, bearing_width = bearing_size(bearing_code)
seat_radius = (bearing_outer + seat_clearance) / 2
profile_points = [
    (seat_radius, 0),
    (flange_diameter / 2, 0),
    (flange_diameter / 2, flange_thickness),
    (body_diameter / 2, flange_thickness),
    (body_diameter / 2, height),
    (opening_diameter / 2, height),
    (opening_diameter / 2, bearing_width),  # the step the bearing stops against
    (seat_radius, bearing_width),
]

with BuildPart() as housing:
    with BuildSketch(Plane.XZ):
        Polygon(*profile_points, align=None)
    revolve(axis=Axis.Z)
    with PolarLocations(mount_circle_diameter / 2, 4):
        Cylinder(mount_hole_diameter / 2, 4 * height, mode=Mode.SUBTRACT)
housing_part = housing.part
housing_part.label = "housing"

bearing = ball_bearing(bearing_code)
bearing.label = "608 bearing"

result = Compound(label="housing with bearing", children=[housing_part, bearing])
""",
    },
    # --------------------------------------------------------------- hardest
    {
        "id": "gear-train",
        "tier": "hardest",
        "title": "Gear train",
        "blurb": "Two gears meshing at the exact centre distance",
        "shows": ["Meshing gears", "3 parts", "No collisions"],
        "prompt": "a gear train: a 24-tooth and a 12-tooth module 2 spur gear meshing, each on its own shaft on a base plate",
        "spec": {
            "part": "gear_train",
            "units": "mm",
            "dimensions": {"length": 100, "width": 60},
            "features": [],
            "constraints": [],
            "explicit": ["a 24-tooth and a 12-tooth gear", "module 2", "meshing", "each on its own shaft", "a base plate"],
            "assumptions": [
                "centre distance 36.1 mm: the pitch radii added, plus 0.1 mm so the teeth don't bind",
                "the small gear is turned half a tooth so its teeth fall between the big gear's",
                "8 mm shafts and 0.3 mm of clearance in each bore",
                "gears 8 mm wide, lifted 0.3 mm off the plate",
            ],
        },
        "code": """module = 2.0  # mm
teeth_a = 24  # count, the big gear
teeth_b = 12  # count, the small gear
face_width = 8.0  # mm
shaft_diameter = 8.0  # mm
clearance = 0.3  # mm, round each shaft and under each gear
backlash = 0.1  # mm, added to the centre distance so the teeth don't bind
base_length = 100.0  # mm
base_width = 60.0  # mm
base_thickness = 5.0  # mm
gear_a_x = -20.0  # mm, where the big gear's shaft is

centre_distance = module * (teeth_a + teeth_b) / 2 + backlash
gear_z = base_thickness + clearance + face_width / 2
shaft_height = base_thickness + clearance + face_width + 2
bore = shaft_diameter + clearance
gear_b_x = gear_a_x + centre_distance
half_tooth = 180.0 / teeth_b  # degrees: turns the small gear's teeth into the big one's gaps

with BuildPart() as base:
    Box(base_length, base_width, base_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
    with Locations((gear_a_x, 0, 0), (gear_b_x, 0, 0)):
        Cylinder(shaft_diameter / 2, shaft_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
base_part = base.part
base_part.label = "base and shafts"

gear_a = Pos(gear_a_x, 0, gear_z) * spur_gear(module, teeth_a, face_width, bore_diameter=bore)
gear_a.label = "big gear"
gear_b = Pos(gear_b_x, 0, gear_z) * Rot(0, 0, half_tooth) * spur_gear(module, teeth_b, face_width, bore_diameter=bore)
gear_b.label = "small gear"

result = Compound(label="gear train", children=[base_part, gear_a, gear_b])
""",
    },
    {
        "id": "four-bar",
        "tier": "hardest",
        "title": "Four-bar linkage",
        "blurb": "Drag the Motion slider: every link follows",
        "shows": ["Moving linkage", "8 parts", "Motion solver"],
        "prompt": "a four-bar linkage: a ground bar 50 mm between pivots, a 20 mm crank, a 45 mm coupler and a 35 mm rocker, each on its own layer, pinned at every joint, that I can animate",
        "spec": {
            "part": "four_bar_linkage",
            "units": "mm",
            "dimensions": {"ground_length": 50, "crank_length": 20, "coupler_length": 45, "rocker_length": 35},
            "features": [],
            "constraints": [],
            "explicit": ["ground bar 50 mm", "20 mm crank", "45 mm coupler", "35 mm rocker", "pinned at every joint", "animated"],
            "assumptions": [
                "10 mm wide, 4 mm thick links, each on its own layer with 0.3 mm between layers",
                "4 mm pins in 4.3 mm holes",
                "the crank is the shortest and the ground the longest, 20 + 50 <= 45 + 35, so the crank can turn all the way round",
                "built with the crank at 60 degrees; the coupler's far end is solved from the two lengths",
            ],
        },
        "code": """crank_length = 20.0  # mm
coupler_length = 45.0  # mm
rocker_length = 35.0  # mm
ground_length = 50.0  # mm
link_width = 10.0  # mm
link_thickness = 4.0  # mm
pin_diameter = 4.0  # mm
clearance = 0.3  # mm, round each pin
layer_gap = 0.3  # mm, between links stacked in z
start_angle = 60.0  # degrees, the crank as built

hole_diameter = pin_diameter + clearance
layer_1 = link_thickness + layer_gap  # the crank and the rocker
layer_2 = layer_1 + link_thickness + layer_gap  # the coupler, above both

# The four pivots. A and D are fixed; B is the crank's end; C is where the
# coupler (length from B) meets the rocker (length from D), found from the lengths.
A = (0.0, 0.0)
D = (ground_length, 0.0)
a = math.radians(start_angle)
B = (crank_length * math.cos(a), crank_length * math.sin(a))
dx, dy = D[0] - B[0], D[1] - B[1]
d = math.hypot(dx, dy)
along = (coupler_length**2 - rocker_length**2 + d**2) / (2 * d)
across = math.sqrt(coupler_length**2 - along**2)
C = (B[0] + (along * dx - across * dy) / d, B[1] + (along * dy + across * dx) / d)

links = []
for name, P, Q, z in (
    ("ground", A, D, 0.0),
    ("crank", A, B, layer_1),
    ("coupler", B, C, layer_2),
    ("rocker", D, C, layer_1),
):
    length = math.hypot(Q[0] - P[0], Q[1] - P[1])
    angle = math.degrees(math.atan2(Q[1] - P[1], Q[0] - P[0]))
    with BuildPart() as bar:
        with BuildSketch():
            SlotCenterToCenter(length, link_width)
        extrude(amount=link_thickness)
        with Locations((-length / 2, 0), (length / 2, 0)):
            Cylinder(hole_diameter / 2, 4 * link_thickness, mode=Mode.SUBTRACT)
    piece = Pos((P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2, z) * Rot(0, 0, angle) * bar.part
    piece.label = name
    links.append(piece)

pins = []
for name, point, z, tall in (
    ("pin a", A, 0.0, layer_1 + link_thickness),
    ("pin d", D, 0.0, layer_1 + link_thickness),
    ("pin b", B, layer_1, link_thickness + layer_gap + link_thickness),
    ("pin c", C, layer_1, link_thickness + layer_gap + link_thickness),
):
    pin = Pos(point[0], point[1], z) * Cylinder(pin_diameter / 2, tall, align=(Align.CENTER, Align.CENTER, Align.MIN))
    pin.label = name
    pins.append(pin)

result = Compound(label="four-bar linkage", children=[*links, *pins])

# How it moves: the crank is driven; the coupler and rocker follow through their pins.
motion = {
    "ground": "ground",
    "joints": [
        {"parts": ("ground", "crank"), "pivot": A, "drive": 1},
        {"parts": ("crank", "coupler"), "pivot": B},
        {"parts": ("coupler", "rocker"), "pivot": C},
        {"parts": ("rocker", "ground"), "pivot": D},
    ],
    "attached": [("pin a", "ground"), ("pin d", "ground"), ("pin b", "crank"), ("pin c", "rocker")],
    "range": (-40, 40),
}
""",
    },
    {
        "id": "gripper",
        "tier": "hardest",
        "title": "Two-finger gripper",
        "blurb": "Moving assembly: drag the Motion slider",
        "shows": ["Moving assembly", "5 parts", "Printable clearances"],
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
