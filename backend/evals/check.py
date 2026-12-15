"""Scoring a built part against what the person actually asked for.

The expectations are written by a human from the prompt alone, never taken from
the model's own declared spec: a model that misreads a request and then
faithfully builds its misreading would pass its own spec. They are compared with
measurements taken off the solid by the kernel (`measured`), so this is pure
arithmetic with no model and no CAD engine in it. Nothing here can drift.

Everything is orientation-agnostic. A prompt that says "a 100 x 60 x 8 plate"
doesn't say which axis is up, and a correct part shouldn't fail for lying on its
side, so sizes are compared sorted and hole patterns by their spacing.

Expectation keys (all optional; `valid` is always required):

    size     (a, b, c)            overall bounding box, mm, any orientation
    holes    [{"diameter": d, "count": n, "tol": t}]   holes (not bosses) found
    pattern  {"diameter": d, "spacing": (dx, dy), "tol": t}
                                  holes of that diameter form a rectangle of
                                  that spacing, mm (4 corners, or a grid's extent)
    volume   (low, high)          mm^3: tells a solid block from a hollow one
    size_at_least  (a, b, c)      each sorted dimension is at least this
    parts_at_least n              built as at least n separate parts (an assembly)
    motion   {"joints_at_least": n}   the code's `motion` dict names at least n joints
"""

from dataclasses import dataclass, field

# The same tolerances the app's own self-check uses, so a case can't be harder
# on the model than the product is on itself.
SIZE_TOLERANCE_MM = 0.5
SIZE_TOLERANCE_FRACTION = 0.01
DEFAULT_DIAMETER_TOLERANCE_MM = 0.15
DEFAULT_SPACING_TOLERANCE_MM = 0.3


@dataclass
class Outcome:
    passed: bool
    failures: list[str] = field(default_factory=list)
    checked: int = 0


def _size_ok(want: float, got: float) -> bool:
    return abs(want - got) <= max(SIZE_TOLERANCE_MM, SIZE_TOLERANCE_FRACTION * want)


def _holes(measured: dict) -> list[dict]:
    return [h for h in (measured.get("holes") or []) if h.get("kind") == "hole"]


def _vertical_hole_positions(holes: list[dict], diameter: float, tol: float) -> list[tuple[float, float]]:
    """Where holes of this diameter sit, for holes drilled along any one axis.

    `at` is the axis' closest point to the origin, so for a hole along Z it is
    (x, y, 0). The two coordinates that vary are the ones that locate it.
    """
    found = []
    for h in holes:
        if abs(h["diameter"] - diameter) > tol:
            continue
        axis = [abs(v) for v in h["axis"]]
        drop = axis.index(max(axis))  # the coordinate along the hole carries no position
        found.append(tuple(v for i, v in enumerate(h["at"]) if i != drop))
    return found


def _distinct(values: list[float], gap: float = 0.1) -> list[float]:
    out: list[float] = []
    for v in sorted(values):
        if not out or v - out[-1] > gap:
            out.append(v)
    return out


def evaluate(expect: dict, measured: dict | None, extra: dict | None = None) -> Outcome:
    """Compares a case's expectations with a part's measurements.

    `extra` carries what the build reported beyond the solid's geometry: "parts"
    (the labels of an assembly's pieces) and "motion" (the animation setup), for
    the cases that are mechanisms.
    """
    if not measured:
        return Outcome(False, ["nothing was measured, so the part did not build"], 0)

    failures: list[str] = []
    checked = 0
    extra = extra or {}

    if "parts_at_least" in expect:
        checked += 1
        found = len(extra.get("parts") or [])
        if found < expect["parts_at_least"]:
            failures.append(
                f"should be built as at least {expect['parts_at_least']} separate parts, "
                f"found {found if found else 'a single solid'}"
            )

    if "motion" in expect:
        checked += 1
        joints = len(((extra.get("motion") or {}).get("joints")) or [])
        need = expect["motion"].get("joints_at_least", 1)
        if joints < need:
            failures.append(f"should say how it moves (at least {need} joint(s) in `motion`), found {joints}")

    checked += 1
    if not measured.get("valid", False):
        failures.append("the solid is not valid")

    if "size" in expect:
        checked += 1
        want = sorted(expect["size"])
        got = sorted(measured.get("size") or [])
        if len(got) != 3 or not all(_size_ok(w, g) for w, g in zip(want, got)):
            failures.append(
                "size should be " + " x ".join(f"{v:g}" for v in want) + " mm (any orientation), "
                "measured " + " x ".join(f"{v:.1f}" for v in got)
            )

    if "size_at_least" in expect:
        checked += 1
        want = sorted(expect["size_at_least"])
        got = sorted(measured.get("size") or [])
        if len(got) != 3 or any(g + SIZE_TOLERANCE_MM < w for w, g in zip(want, got)):
            failures.append(
                "every dimension should be at least " + " x ".join(f"{v:g}" for v in want)
                + " mm, measured " + " x ".join(f"{v:.1f}" for v in got)
            )

    for spec in expect.get("holes", []):
        checked += 1
        tol = spec.get("tol", DEFAULT_DIAMETER_TOLERANCE_MM)
        n = sum(1 for h in _holes(measured) if abs(h["diameter"] - spec["diameter"]) <= tol)
        if n != spec["count"]:
            failures.append(f"expected {spec['count']} hole(s) of diameter {spec['diameter']:g} mm, found {n}")

    if "pattern" in expect:
        checked += 1
        spec = expect["pattern"]
        tol = spec.get("tol", DEFAULT_SPACING_TOLERANCE_MM)
        points = _vertical_hole_positions(
            _holes(measured), spec["diameter"], spec.get("diameter_tol", DEFAULT_DIAMETER_TOLERANCE_MM)
        )
        xs, ys = _distinct([p[0] for p in points]), _distinct([p[1] for p in points])
        got = sorted([xs[-1] - xs[0] if len(xs) > 1 else 0.0, ys[-1] - ys[0] if len(ys) > 1 else 0.0])
        want = sorted(spec["spacing"])
        if not points or any(abs(g - w) > tol for g, w in zip(got, want)):
            failures.append(
                f"holes of diameter {spec['diameter']:g} mm should span {want[0]:g} x {want[1]:g} mm, "
                f"found {len(points)} with a span of {got[0]:.1f} x {got[1]:.1f} mm"
            )

    if "volume" in expect:
        checked += 1
        low, high = expect["volume"]
        got = measured.get("volume")
        if got is None or not (low <= got <= high):
            failures.append(f"volume should be {low:,.0f}-{high:,.0f} mm^3, measured {got if got is None else format(got, ',.0f')}")

    return Outcome(not failures, failures, checked)
