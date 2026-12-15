# Generators for geometry that's easy to get subtly wrong. The CAD runner copies
# this file next to each generated script as `jokercad_parts` and star-imports it.
import math

__all__ = [
    "ball_bearing",
    "bearing_size",
    "clearance_hole",
    "component",
    "component_names",
    "compression_spring",
    "counterbore",
    "enclosure",
    "enclosure_lid",
    "fastener",
    "fit_clearance",
    "grid_points",
    "hex_bolt",
    "hex_nut",
    "insert_hole",
    "involute_gear_outline",
    "lathe",
    "nut_trap",
    "polar_points",
    "socket_head_bolt",
    "soften",
    "spur_gear",
    "tap_hole",
    "thread_pitch",
    "washer",
]

# ---------- standard parts ----------
# Metric coarse threads, with sizes from the ISO standards named.

_METRIC = {  # size: (diameter, pitch)
    "M2": (2.0, 0.4), "M2.5": (2.5, 0.45), "M3": (3.0, 0.5), "M4": (4.0, 0.7), "M5": (5.0, 0.8),
    "M6": (6.0, 1.0), "M8": (8.0, 1.25), "M10": (10.0, 1.5), "M12": (12.0, 1.75), "M16": (16.0, 2.0),
    "M20": (20.0, 2.5),
}
_CLEARANCE = {  # ISO 273 clearance holes: fine, medium, coarse
    "M2": (2.2, 2.4, 2.6), "M2.5": (2.7, 2.9, 3.1), "M3": (3.2, 3.4, 3.6), "M4": (4.3, 4.5, 4.8),
    "M5": (5.3, 5.5, 5.8), "M6": (6.4, 6.6, 7.0), "M8": (8.4, 9.0, 10.0), "M10": (10.5, 11.0, 12.0),
    "M12": (13.0, 13.5, 14.5), "M16": (17.0, 17.5, 18.5), "M20": (21.0, 22.0, 24.0),
}
_SOCKET_HEAD = {  # ISO 4762 socket head cap screw: head diameter, head height, hex key
    "M2": (3.8, 2.0, 1.5), "M2.5": (4.5, 2.5, 2.0), "M3": (5.5, 3.0, 2.5), "M4": (7.0, 4.0, 3.0),
    "M5": (8.5, 5.0, 4.0), "M6": (10.0, 6.0, 5.0), "M8": (13.0, 8.0, 6.0), "M10": (16.0, 10.0, 8.0),
    "M12": (18.0, 12.0, 10.0), "M16": (24.0, 16.0, 14.0), "M20": (30.0, 20.0, 17.0),
}
_HEX_HEAD = {  # ISO 4017 hex head screw: across flats, head height
    "M2": (4.0, 1.4), "M2.5": (5.0, 1.7), "M3": (5.5, 2.0), "M4": (7.0, 2.8), "M5": (8.0, 3.5),
    "M6": (10.0, 4.0), "M8": (13.0, 5.3), "M10": (16.0, 6.4), "M12": (18.0, 7.5), "M16": (24.0, 10.0),
    "M20": (30.0, 12.5),
}
_HEX_NUT = {  # ISO 4032 hex nut: across flats, height
    "M2": (4.0, 1.6), "M2.5": (5.0, 2.0), "M3": (5.5, 2.4), "M4": (7.0, 3.2), "M5": (8.0, 4.7),
    "M6": (10.0, 5.2), "M8": (13.0, 6.8), "M10": (16.0, 8.4), "M12": (18.0, 10.8), "M16": (24.0, 14.8),
    "M20": (30.0, 18.0),
}
_WASHER = {  # ISO 7089 plain washer: inner diameter, outer diameter, thickness
    "M2": (2.2, 5.0, 0.3), "M2.5": (2.7, 6.0, 0.5), "M3": (3.2, 7.0, 0.5), "M4": (4.3, 9.0, 0.8),
    "M5": (5.3, 10.0, 1.0), "M6": (6.4, 12.0, 1.6), "M8": (8.4, 16.0, 1.6), "M10": (10.5, 20.0, 2.0),
    "M12": (13.0, 24.0, 2.5), "M16": (17.0, 30.0, 3.0), "M20": (21.0, 37.0, 3.0),
}
_COUNTERBORE = {  # DIN 974-1 counterbore for a socket head: diameter, depth
    "M2": (4.3, 2.4), "M2.5": (5.0, 2.9), "M3": (6.5, 3.4), "M4": (8.0, 4.4), "M5": (10.0, 5.4),
    "M6": (11.0, 6.4), "M8": (15.0, 8.6), "M10": (18.0, 10.6), "M12": (20.0, 12.6), "M16": (26.0, 16.6),
    "M20": (33.0, 20.6),
}
_INSERT = {  # heat-set brass inserts for plastic (typical): hole diameter, depth
    "M2": (3.2, 4.0), "M2.5": (3.6, 5.0), "M3": (4.0, 5.7), "M4": (5.6, 8.1), "M5": (6.4, 9.5),
    "M6": (8.0, 12.7),
}
_BEARINGS = {  # deep-groove ball bearings: bore, outer diameter, width
    "623": (3, 10, 4), "624": (4, 13, 5), "625": (5, 16, 5), "626": (6, 19, 6), "627": (7, 22, 7),
    "608": (8, 22, 7), "688": (8, 16, 5), "6800": (10, 19, 5), "6801": (12, 21, 5),
    "6000": (10, 26, 8), "6001": (12, 28, 8), "6002": (15, 32, 9), "6003": (17, 35, 10),
    "6200": (10, 30, 9), "6201": (12, 32, 10), "6202": (15, 35, 11), "6203": (17, 40, 12),
    "6204": (20, 47, 14),
}
# Diametral clearance (mm) between a hole and what goes in it. FDM prints come
# out a little tight, hence the larger values; machined ones are roughly the
# ISO H7/p6 (press), H7/g6 (sliding) and H11/c11 (loose) fits around 10 mm.
_FITS = {
    "print": {"press": 0.1, "sliding": 0.3, "loose": 0.6},
    "machined": {"press": -0.02, "sliding": 0.03, "loose": 0.15},
}


def _size(size):
    key = str(size).strip().upper().replace(" ", "").split("X")[0]
    if not key.startswith("M"):
        key = "M" + key
    if key.endswith(".0"):
        key = key[:-2]
    if key not in _METRIC:
        raise ValueError(f"Unknown metric size {size!r}; use one of {', '.join(_METRIC)}")
    return key


def _bearing(code):
    key = str(code).strip().upper().replace("-", "").replace("2RS", "").replace("ZZ", "").replace("RS", "")
    if key not in _BEARINGS:
        raise ValueError(f"Unknown bearing {code!r}; use one of {', '.join(_BEARINGS)}")
    return key


def fit_clearance(kind="sliding", process="print"):
    """How much wider (mm, on the diameter) a hole should be than the pin, shaft
    or bearing in it: kind "press", "sliding" or "loose"; process "print" or
    "machined". Negative means an interference (press) fit."""
    try:
        return _FITS[process][kind]
    except KeyError:
        raise ValueError('fit_clearance(kind, process): kind is "press", "sliding" or "loose"; process is "print" or "machined"')


def thread_pitch(size):
    return _METRIC[_size(size)][1]


def clearance_hole(size, fit="medium"):
    """Diameter of a hole a bolt passes through freely (ISO 273: fine, medium, coarse)."""
    columns = {"fine": 0, "medium": 1, "coarse": 2}
    if fit not in columns:
        raise ValueError('clearance_hole(size, fit): fit is "fine", "medium" or "coarse"')
    return _CLEARANCE[_size(size)][columns[fit]]


def tap_hole(size):
    """Diameter of a hole to cut a thread in, or to self-tap a screw into."""
    diameter, pitch = _METRIC[_size(size)]
    return round(diameter - pitch, 2)


def counterbore(size):
    """(diameter, depth) of a counterbore that sinks a socket head flush."""
    return _COUNTERBORE[_size(size)]


def insert_hole(size):
    """(diameter, depth) of the hole for a heat-set threaded insert."""
    key = _size(size)
    if key not in _INSERT:
        raise ValueError(f"No heat-set insert size for {key}; use one of {', '.join(_INSERT)}")
    return _INSERT[key]


def nut_trap(size, clearance=0.2):
    """(across_flats, depth) of a hexagonal pocket that holds a nut; cut it with
    RegularPolygon(across_flats / 2, 6, major_radius=False)."""
    across, height = _HEX_NUT[_size(size)]
    return (across + clearance, height + clearance)


def bearing_size(code):
    """(bore, outer_diameter, width) of a ball bearing such as "608" or "6201"."""
    return _BEARINGS[_bearing(code)]


def fastener(size):
    """Every standard size for a metric bolt size, as a dict (mm)."""
    key = _size(size)
    diameter, pitch = _METRIC[key]
    head_d, head_h, key_size = _SOCKET_HEAD[key]
    washer_in, washer_out, washer_t = _WASHER[key]
    info = {
        "diameter": diameter,
        "pitch": pitch,
        "clearance_hole": _CLEARANCE[key][1],
        "tap_hole": round(diameter - pitch, 2),
        "socket_head_diameter": head_d,
        "socket_head_height": head_h,
        "hex_key": key_size,
        "hex_head_across_flats": _HEX_HEAD[key][0],
        "hex_head_height": _HEX_HEAD[key][1],
        "nut_across_flats": _HEX_NUT[key][0],
        "nut_height": _HEX_NUT[key][1],
        "washer_inner": washer_in,
        "washer_outer": washer_out,
        "washer_thickness": washer_t,
        "counterbore_diameter": _COUNTERBORE[key][0],
        "counterbore_depth": _COUNTERBORE[key][1],
    }
    if key in _INSERT:
        info["insert_hole"], info["insert_depth"] = _INSERT[key]
    return info


def _labelled(part, label):
    part.label = label
    return part


def socket_head_bolt(size, length):
    """An ISO 4762 socket head cap screw: head on z = 0 upwards, shank down to
    z = -length. The thread is shown as a plain shank, as drawings do."""
    from build123d import Align, BuildPart, BuildSketch, Cylinder, Mode, Plane, RegularPolygon, extrude

    key = _size(size)
    diameter, _ = _METRIC[key]
    head_d, head_h, key_size = _SOCKET_HEAD[key]
    with BuildPart() as bolt:
        Cylinder(head_d / 2, head_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        Cylinder(diameter / 2, length, align=(Align.CENTER, Align.CENTER, Align.MAX))
        with BuildSketch(Plane.XY.offset(head_h)):
            RegularPolygon(key_size / 2, 6, major_radius=False)
        extrude(amount=-0.55 * head_h, mode=Mode.SUBTRACT)
    return _labelled(bolt.part, f"{key}x{length:g} socket head screw")


def hex_bolt(size, length):
    """An ISO 4017 hex head screw: head on z = 0 upwards, shank down to z = -length."""
    from build123d import Align, BuildPart, BuildSketch, Cylinder, RegularPolygon, extrude

    key = _size(size)
    diameter, _ = _METRIC[key]
    across, head_h = _HEX_HEAD[key]
    with BuildPart() as bolt:
        with BuildSketch():
            RegularPolygon(across / 2, 6, major_radius=False)
        extrude(amount=head_h)
        Cylinder(diameter / 2, length, align=(Align.CENTER, Align.CENTER, Align.MAX))
    return _labelled(bolt.part, f"{key}x{length:g} hex bolt")


def hex_nut(size):
    """An ISO 4032 hex nut lying on z = 0 (thread shown as a plain hole)."""
    from build123d import BuildPart, BuildSketch, Cylinder, Mode, RegularPolygon, extrude

    key = _size(size)
    diameter, _ = _METRIC[key]
    across, height = _HEX_NUT[key]
    with BuildPart() as nut:
        with BuildSketch():
            RegularPolygon(across / 2, 6, major_radius=False)
        extrude(amount=height)
        Cylinder(diameter / 2, 4 * height, mode=Mode.SUBTRACT)
    return _labelled(nut.part, f"{key} nut")


def washer(size):
    """An ISO 7089 plain washer lying on z = 0."""
    from build123d import Align, BuildPart, Cylinder, Mode

    key = _size(size)
    inner, outer, thickness = _WASHER[key]
    with BuildPart() as ring:
        Cylinder(outer / 2, thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
        Cylinder(inner / 2, 4 * thickness, mode=Mode.SUBTRACT)
    return _labelled(ring.part, f"{key} washer")


def ball_bearing(code):
    """A deep-groove ball bearing lying on z = 0: outer and inner rings with the
    gap between them where the balls run."""
    from build123d import Align, BuildPart, Cylinder, Mode

    key = _bearing(code)
    bore, outer, width = _BEARINGS[key]
    ring = (outer - bore) / 2 * 0.3
    with BuildPart() as bearing:
        Cylinder(outer / 2, width, align=(Align.CENTER, Align.CENTER, Align.MIN))
        Cylinder(outer / 2 - ring, 4 * width, mode=Mode.SUBTRACT)
        Cylinder(bore / 2 + ring, width, align=(Align.CENTER, Align.CENTER, Align.MIN))
        Cylinder(bore / 2, 4 * width, mode=Mode.SUBTRACT)
    return _labelled(bearing.part, f"{key} bearing")


def compression_spring(outer_diameter, wire_diameter, free_length, coils):
    """A coil spring standing on z = 0, its axis along Z."""
    from build123d import BuildPart, BuildSketch, Circle, Edge, Plane, Pos, sweep

    if wire_diameter <= 0 or coils <= 0 or outer_diameter <= 2 * wire_diameter:
        raise ValueError("compression_spring needs coils > 0 and outer_diameter > 2 x wire_diameter")
    pitch = free_length / coils
    if pitch <= wire_diameter:
        raise ValueError("compression_spring: the coils would touch; use fewer coils or a longer spring")
    path = Edge.make_helix(pitch, free_length - wire_diameter, (outer_diameter - wire_diameter) / 2)
    with BuildPart() as spring:
        with BuildSketch(Plane(origin=path @ 0, z_dir=path % 0)):
            Circle(wire_diameter / 2)
        sweep(path=path, is_frenet=True)
    return _labelled(Pos(0, 0, wire_diameter / 2) * spring.part, "spring")

# Edges rounded one at a time, at most, when a part won't take one radius on
# every edge at once; each attempt costs a fillet operation.
_MAX_SINGLE_EDGES = 120


def _shrinking(radius, smallest):
    radii = []
    while radius >= smallest and len(radii) < 5:
        radii.append(radius)
        radius *= 0.6
    return radii


def _try_fillet(part, edges, radius):
    """The part with the edges rounded, or None if the kernel can't do it."""
    from build123d import Compound, Part

    try:
        rounded = part.fillet(radius, list(edges))
        if rounded.is_valid and rounded.volume > 0:
            return Part(Compound([rounded]).wrapped)
    except Exception:
        pass
    return None


def soften(part, radius, min_radius=0.2):
    """Rounds every edge of a finished part (or of each part of an assembly) for a
    smooth, organic look. Tries `radius` on all edges, then smaller radii; if the
    part still won't take it, rounds the edges one at a time, longest first, each
    with the largest radius that fits, and leaves the rest sharp. Never raises:
    at worst the part comes back unchanged."""
    from build123d import Compound

    if radius <= 0:
        return part
    children = list(getattr(part, "children", None) or [])
    if children:
        softened = []
        for child in children:
            new = soften(child, radius, min_radius)
            new.label = child.label
            softened.append(new)
        return Compound(label=part.label, children=softened)

    try:
        radii = _shrinking(radius, min_radius)
        for r in radii:
            rounded = _try_fillet(part, part.edges(), r)
            if rounded is not None:
                return rounded

        current = part
        for edge in sorted(part.edges(), key=lambda e: -e.length)[:_MAX_SINGLE_EDGES]:
            # Earlier fillets trim the edges next to them, so find this edge
            # again in the part as it is now by its centre, allowing for that.
            target = edge.center()
            match = min(current.edges(), key=lambda e: (e.center() - target).length)
            if (match.center() - target).length > 0.6 * radius + 1e-3:
                continue
            for r in radii[:3]:
                rounded = _try_fillet(current, [match], r)
                if rounded is not None:
                    current = rounded
                    break
        return current
    except Exception:
        return part


def _polar(radius: float, angle: float) -> tuple[float, float]:
    return (radius * math.cos(angle), radius * math.sin(angle))


def involute_gear_outline(module, teeth, pressure_angle=20.0, points_per_flank=10):
    """Closed (x, y) outline of a standard involute spur gear, centred on the origin."""
    teeth = int(round(teeth))
    if module <= 0:
        raise ValueError("module must be positive")
    if teeth < 6:
        raise ValueError("a spur gear needs at least 6 teeth")
    if not 10 <= pressure_angle <= 35:
        raise ValueError("pressure_angle must be between 10 and 35 degrees")

    alpha = math.radians(pressure_angle)
    r_pitch = module * teeth / 2
    r_base = r_pitch * math.cos(alpha)
    r_tip = r_pitch + module  # standard addendum: 1 module
    r_root = r_pitch - 1.25 * module  # standard dedendum: 1.25 modules

    # Angle from a tooth's centre line to its flank at the base circle: half the
    # pitch-circle tooth thickness (pi*m/2) plus the involute function inv(alpha).
    half_base = math.pi / (2 * teeth) + math.tan(alpha) - alpha

    t_tip = math.sqrt((r_tip / r_base) ** 2 - 1)
    t_start = math.sqrt((r_root / r_base) ** 2 - 1) if r_root > r_base else 0.0

    # One flank as (radius, angle from the centre line), root to tip. An involute
    # point at roll parameter t sits at radius r_base*sqrt(1+t^2), turned by
    # t - atan(t). Below the base circle there's no involute, so the flank drops
    # radially to the root.
    flank = [(r_root, half_base)] if r_root < r_base else []
    for i in range(points_per_flank + 1):
        t = t_start + (t_tip - t_start) * i / points_per_flank
        flank.append((r_base * math.hypot(1, t), half_base - (t - math.atan(t))))

    if flank[-1][1] <= 0:
        raise ValueError("the teeth come to a point; use more teeth or a smaller pressure angle")
    pitch_angle = 2 * math.pi / teeth
    root_half = flank[0][1]
    if pitch_angle <= 2 * root_half:
        raise ValueError("the teeth overlap at the root")

    points = []
    for k in range(teeth):
        centre = k * pitch_angle
        points += [_polar(r, centre - a) for r, a in flank]
        points += [_polar(r, centre + a) for r, a in reversed(flank)]
        start, end = centre + root_half, centre + pitch_angle - root_half
        points += [_polar(r_root, start + (end - start) * j / 4) for j in range(1, 4)]
    return points


def spur_gear(module, teeth, face_width, pressure_angle=20.0, bore_diameter=0.0):
    """Involute spur gear as a Part: centred on the origin, axis along Z, optional centre bore."""
    # Imported here so the outline maths above can be tested without the CAD engine.
    from build123d import BuildPart, BuildSketch, Cylinder, Mode, Polygon, extrude

    if face_width <= 0:
        raise ValueError("face_width must be positive")
    outline = involute_gear_outline(module, teeth, pressure_angle)
    root_diameter = module * int(round(teeth)) - 2.5 * module
    if not 0 <= bore_diameter < root_diameter:
        raise ValueError(f"bore_diameter must be at least 0 and below the root diameter ({root_diameter:.1f} mm)")

    with BuildPart() as gear:
        with BuildSketch():
            Polygon(*outline, align=None)
        extrude(amount=face_width / 2, both=True)
        if bore_diameter > 0:
            Cylinder(radius=bore_diameter / 2, height=face_width, mode=Mode.SUBTRACT)
    return gear.part


# ---------- shapes that are easy to get subtly wrong ----------
# Each of these exists because the same hand-written version keeps failing:
# a revolve whose outline crosses itself builds a solid that isn't valid, an
# enclosure's screw posts end up half in the wall, a hole pattern's trig is off
# by one. Written once and tested against the real kernel, they can't be.


def _segments_cross(a, b, c, d):
    """Whether segment a-b properly crosses segment c-d (touching ends don't count)."""

    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def lathe(profile, angle=360):
    """A solid of revolution around the Z axis, for anything turned on a lathe: vases,
    knobs, pulleys, bushings, bottles, chess pieces.

    `profile` is the corner points (radius, z) of ONE cross-section, in order round its
    outline; the last point joins back to the first. A solid piece touches the axis
    (radius 0) at its bottom and top: [(0, 0), (20, 0), (20, 40), (0, 40)] is a cylinder.
    A hollow one is an outline that doesn't, e.g. a cup: [(0, 0), (20, 0), (20, 40),
    (18, 40), (18, 2), (0, 2)]. `angle` less than 360 revolves only part of the way.

    A profile that would make a broken solid is refused with the reason, rather than
    built: a negative radius, an outline crossing itself, or fewer than 3 points.
    """
    points = []
    for p in profile:
        r, z = float(p[0]), float(p[1])
        if not points or abs(points[-1][0] - r) > 1e-9 or abs(points[-1][1] - z) > 1e-9:
            points.append((r, z))
    if len(points) > 1 and abs(points[0][0] - points[-1][0]) < 1e-9 and abs(points[0][1] - points[-1][1]) < 1e-9:
        points.pop()  # the outline is closed for you; repeating the first point is harmless
    if len(points) < 3:
        raise ValueError("lathe(profile): needs at least 3 distinct (radius, z) points")
    for i, (r, z) in enumerate(points):
        if r < -1e-9:
            raise ValueError(
                f"lathe(profile): point {i} {(r, z)} has a negative radius; radius is the distance "
                "from the axis, so it must be 0 or more"
            )
    n = len(points)
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue  # the closing edge and the first edge share a corner
            if _segments_cross(points[i], points[(i + 1) % n], points[j], points[(j + 1) % n]):
                raise ValueError(
                    f"lathe(profile): the outline crosses itself between points {i}-{(i + 1) % n} "
                    f"and {j}-{(j + 1) % n}; reorder the points so they go round the outline once"
                )

    # Imported only now, after every refusal above, so those can be tested without the engine.
    from build123d import Axis, BuildPart, BuildSketch, Plane, Polygon, revolve

    with BuildPart() as turned:
        with BuildSketch(Plane.XZ):
            Polygon(*[(max(r, 0.0), z) for r, z in points], align=None)
        revolve(axis=Axis.Z, revolution_arc=angle)
    return turned.part


def polar_points(count, radius, start_angle=0.0):
    """`count` (x, y) points evenly spaced round a circle of this radius, centred on the
    origin, the first at `start_angle` degrees from +X. For a bolt circle:
    `with Locations(*polar_points(6, 30)): ...`"""
    if int(count) < 1:
        raise ValueError("polar_points(count, radius): count must be at least 1")
    step = 2 * math.pi / int(count)
    start = math.radians(start_angle)
    return [(radius * math.cos(start + k * step), radius * math.sin(start + k * step)) for k in range(int(count))]


def grid_points(nx, ny, dx, dy):
    """(x, y) points of an `nx` by `ny` grid spaced `dx`, `dy` apart, centred on the origin.
    `with Locations(*grid_points(5, 5, 15, 15)): ...`"""
    if int(nx) < 1 or int(ny) < 1:
        raise ValueError("grid_points(nx, ny, dx, dy): nx and ny must be at least 1")
    return [
        ((i - (int(nx) - 1) / 2) * dx, (j - (int(ny) - 1) / 2) * dy) for j in range(int(ny)) for i in range(int(nx))
    ]


def _rounded_rect(length, width, radius, mode=None):
    """A rectangle with rounded corners inside a BuildSketch (sharp when radius is 0)."""
    from build123d import Mode, Rectangle, RectangleRounded

    mode = Mode.ADD if mode is None else mode
    radius = min(max(radius, 0.0), min(length, width) / 2 - 0.01)
    if radius > 0.05:
        RectangleRounded(length, width, radius, mode=mode)
    else:
        Rectangle(length, width, mode=mode)


def _boss_diameter(screw):
    return tap_hole(screw) + 4.0


def _post_centres(length, width, wall, screw):
    """Where the four corner screw posts of an enclosure sit, as (sx, sy, x, y). They are
    pushed 0.5 mm into the walls so they fuse with them rather than just touching."""
    radius = _boss_diameter(screw) / 2
    x = length / 2 - wall - radius + 0.5
    y = width / 2 - wall - radius + 0.5
    return [(sx, sy, sx * x, sy * y) for sx in (-1, 1) for sy in (-1, 1)]


def _check_enclosure(length, width, height, wall, floor, screw):
    if min(length, width, height, wall, floor) <= 0:
        raise ValueError("enclosure: every size must be positive")
    if length <= 2 * wall + 2 or width <= 2 * wall + 2:
        raise ValueError(f"enclosure: {length} x {width} mm is too small for {wall} mm walls")
    if height <= floor + 2:
        raise ValueError(f"enclosure: height {height} mm leaves no room above a {floor} mm floor")
    if screw:
        need = 2 * _boss_diameter(screw) + 2
        if length - 2 * wall < need or width - 2 * wall < need:
            raise ValueError(f"enclosure: too small inside to fit four {screw} screw posts (needs {need:.0f} mm)")


def enclosure(length, width, height, wall=2.0, corner_radius=3.0, screw=None, floor=None):
    """An open-top box for electronics and the like, as a Part: centred on X and Y, its
    floor on z = 0 and its rim at z = height, length along X. `corner_radius` rounds the
    four vertical corners. `floor` defaults to `wall`.

    `screw="M3"` adds four corner posts, full height, each with a pilot hole for that
    screw (see tap_hole), for `enclosure_lid(..., screw="M3")` to be screwed to. The
    inside of the box is (length - 2 * wall) x (width - 2 * wall) x (height - floor)."""
    floor = wall if floor is None else floor
    _check_enclosure(length, width, height, wall, floor, screw)
    from build123d import Align, Box, BuildPart, BuildSketch, Cylinder, Locations, Mode, Plane, extrude

    outer = min(max(corner_radius, 0.0), min(length, width) / 2 - 0.01)
    base = (Align.CENTER, Align.CENTER, Align.MIN)
    with BuildPart() as box:
        with BuildSketch():
            _rounded_rect(length, width, outer)
        extrude(amount=height)
        with BuildSketch(Plane.XY.offset(floor)):
            _rounded_rect(length - 2 * wall, width - 2 * wall, max(outer - wall, 0.0))
        extrude(amount=height - floor, mode=Mode.SUBTRACT)

        if screw:
            radius = _boss_diameter(screw) / 2
            depth = min(12.0, height - floor - 1.0)
            reach = height - floor
            for sx, sy, x, y in _post_centres(length, width, wall, screw):
                # A round post, plus a square from its centre out into the wall so no
                # sliver of cavity is left in the corner behind it.
                to_x, to_y = sx * (length / 2 - wall + 0.5), sy * (width / 2 - wall + 0.5)
                with Locations(((x + to_x) / 2, (y + to_y) / 2, floor)):
                    Box(abs(to_x - x), abs(to_y - y), reach, align=base)
                with Locations((x, y, floor)):
                    Cylinder(radius, reach, align=base)
            for _, _, x, y in _post_centres(length, width, wall, screw):
                with Locations((x, y, height - depth / 2 + 0.5)):
                    Cylinder(tap_hole(screw) / 2, depth + 1.0, mode=Mode.SUBTRACT)
    return box.part


def enclosure_lid(length, width, wall=2.0, corner_radius=3.0, thickness=None, screw=None, clearance=0.3, lip=None):
    """The lid for `enclosure(length, width, ..., wall, corner_radius, screw)`, as a Part,
    lying flat for printing: its underside on z = 0, thickness up to z = thickness
    (default `wall`).

    With `screw="M3"` it is a flat plate with a clearance hole over each corner post.
    Without, it has a rim (height `lip`, default max(2, wall)) that pushes into the box
    with `clearance` all round; that rim stands up from the top, so flip the lid over
    onto the box: `Pos(0, 0, height + thickness) * (Rot(180, 0, 0) * lid)`."""
    thickness = wall if thickness is None else thickness
    if min(length, width, wall, thickness) <= 0 or clearance < 0:
        raise ValueError("enclosure_lid: every size must be positive")
    if length <= 2 * wall + 2 or width <= 2 * wall + 2:
        raise ValueError(f"enclosure_lid: {length} x {width} mm is too small for {wall} mm walls")
    from build123d import BuildPart, BuildSketch, Cylinder, Locations, Mode, Plane, extrude

    outer = min(max(corner_radius, 0.0), min(length, width) / 2 - 0.01)
    with BuildPart() as cover:
        with BuildSketch():
            _rounded_rect(length, width, outer)
        extrude(amount=thickness)
        if screw:
            for _, _, x, y in _post_centres(length, width, wall, screw):
                with Locations((x, y, thickness / 2)):
                    Cylinder(clearance_hole(screw) / 2, thickness + 1.0, mode=Mode.SUBTRACT)
        else:
            height = max(2.0, wall) if lip is None else lip
            fit_l, fit_w = length - 2 * wall - 2 * clearance, width - 2 * wall - 2 * clearance
            rim = min(wall, fit_l / 4, fit_w / 4)
            round_r = max(outer - wall - clearance, 0.0)
            with BuildSketch(Plane.XY.offset(thickness)):
                _rounded_rect(fit_l, fit_w, round_r)
                _rounded_rect(fit_l - 2 * rim, fit_w - 2 * rim, max(round_r - rim, 0.0), mode=Mode.SUBTRACT)
            extrude(amount=height)
    return cover.part


# ---------- things people design around ----------
# Nominal published dimensions, in mm, for parts a design is built around. A case
# for a Raspberry Pi is only right if its holes sit where the Pi's do, and that
# is a fact to look up, not something to guess. These are nominal: a given unit
# or revision can differ by a fraction of a millimetre, so check one against your
# own before committing to a print where fit is tight.
#
# Boards are centred on the origin, length along X, and `holes` are the mounting
# holes measured from that centre. (Pi holes sit 3.5 mm in from the edges, so
# they are not symmetric about the centre of the board.)

_COMPONENTS = {
    "raspberry pi 4": {
        "name": "Raspberry Pi 4 Model B (the 3B and 3B+ share this outline and hole pattern)",
        "kind": "board",
        "length": 85.0,
        "width": 56.0,
        "hole_diameter": 2.7,  # takes M2.5
        "holes": [(-39.0, -24.5), (19.0, -24.5), (-39.0, 24.5), (19.0, 24.5)],  # a 58 x 49 pattern
    },
    "arduino uno": {
        # Hole positions are from Arduino's published board drawing, less widely
        # cross-checked than the Pi's: measure your own board before a tight print.
        "name": "Arduino Uno R3 (verify the hole positions against your board)",
        "kind": "board",
        "length": 68.6,
        "width": 53.4,
        "hole_diameter": 3.2,  # takes M3
        "holes": [(-20.32, -24.13), (-19.05, 24.13), (31.75, -19.05), (31.75, 8.89)],
    },
    "nema 17": {
        "name": "NEMA 17 stepper motor (faceplate; body length varies by model)",
        "kind": "motor",
        "face": 42.3,
        "hole_spacing": 31.0,  # a square of M3 holes
        "hole_diameter": 3.0,
        "pilot_diameter": 22.0,
        "pilot_height": 2.0,
        "shaft_diameter": 5.0,
    },
    "18650": {
        "name": "18650 lithium cell, unprotected (protected cells are longer: check yours)",
        "kind": "cylinder",
        "diameter": 18.6,
        "length": 65.2,
    },
    "aa battery": {"name": "AA cell", "kind": "cylinder", "diameter": 14.5, "length": 50.5},
    "aaa battery": {"name": "AAA cell", "kind": "cylinder", "diameter": 10.5, "length": 44.5},
    "cr2032": {"name": "CR2032 coin cell", "kind": "cylinder", "diameter": 20.0, "length": 3.2},
    "9v battery": {"name": "9 V (PP3) battery", "kind": "block", "length": 48.5, "width": 26.5, "height": 17.5},
    "credit card": {"name": "ID-1 card (ISO/IEC 7810)", "kind": "block", "length": 85.6, "width": 53.98, "height": 0.76},
}
_COMPONENT_ALIASES = {
    "raspberry pi 3": "raspberry pi 4",
    "raspberry pi": "raspberry pi 4",
    "rpi": "raspberry pi 4",
    "pi 4": "raspberry pi 4",
    "pi": "raspberry pi 4",
    "arduino": "arduino uno",
    "uno": "arduino uno",
    "nema17": "nema 17",
    "stepper": "nema 17",
    "18650 cell": "18650",
    "aa": "aa battery",
    "aaa": "aaa battery",
    "coin cell": "cr2032",
    "card": "credit card",
    "9v": "9v battery",
}


def component(name):
    """Dimensions of a part a design is built around, as a dict of mm values: see the
    names in component_names(). Boards give length, width, hole_diameter and `holes`, a
    list of (x, y) from the board's centre; cylinders (batteries) give diameter and
    length; motors give face, hole_spacing, pilot_diameter and shaft_diameter."""
    key = " ".join(str(name).lower().replace("-", " ").replace("_", " ").split())
    key = _COMPONENT_ALIASES.get(key, key)
    if key not in _COMPONENTS:
        raise ValueError(f"Unknown component {name!r}; use one of {', '.join(sorted(_COMPONENTS))}")
    info = dict(_COMPONENTS[key])
    if "holes" in info:
        info["holes"] = list(info["holes"])
    return info


def component_names():
    return sorted(_COMPONENTS)
