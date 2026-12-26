"""Circle packings with prescribed tangencies, used for drawing diagrams.

The radii are computed by the iterative algorithm of C. R. Collins and K. Stephenson, "A circle packing
algorithm", Comput. Geom. 25 (2003). A packing is a dictionary {key: (center, radius)}.
"""

from math import acos, e, pi, sin

__all__ = [
    "circle_pack",
    "invert_packing",
    "normalize_packing",
    "invert_around",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

tolerance = 1 + 1e-12  # convergence threshold


def circle_pack(internal: dict[str, list[str]], external: dict[str, float]) -> dict[str, tuple[complex, float]]:
    """Return the circle packing with given tangencies.

    The neighbors of an internal circle form a closed chain of circles around it, each tangent to the
    internal circle and to the next one. External circles form the boundary of the packing.

    Args:
        internal: Dictionary {circle: cyclic list of its neighbors}.
        external: Dictionary {circle: radius}.

    Returns:
        dict: Packing {circle: (center, radius)}.

    Raises:
        ValueError: If a circle is both internal and external, or if an external radius is not positive.

    Example:
        >>> packing = circle_pack({'A': ['B', 'C', 'D']}, {'B': 1.0, 'C': 1.0, 'D': 1.0})
        >>> round(packing['A'][1], 6)  # 2/√3 - 1
        0.154701
    """
    if min(external.values()) <= 0:
        raise ValueError("circle_pack: external radii must be positive")
    radii = dict(external)

    for k in internal:
        if k in external:
            raise ValueError("circle_pack: keys are not disjoint")
        radii[k] = 1.0  # initial guess

    last_change = 2.0
    while last_change > tolerance:
        last_change = 1.0
        for k in internal:
            theta = flower(radii, k, internal[k])
            n = len(internal[k])
            # new radius from the current sum of angles
            hat = radii[k] / (1 / sin(theta / (2 * n)) - 1)
            new_rad = hat * (1 / (sin(pi / n)) - 1)
            ratio = max(new_rad / radii[k], radii[k] / new_rad)
            last_change = max(last_change, ratio)
            radii[k] = new_rad

    placements: dict[str, complex] = {}
    k1 = next(iter(internal))
    k2 = internal[k1][0]
    placements[k1] = 0j
    placements[k2] = radii[k1] + radii[k2]
    place(placements, radii, internal, k1)
    place(placements, radii, internal, k2)

    return {k: (placements[k], radii[k]) for k in radii}


def invert_packing(packing: dict[str, tuple[complex, float]], center: complex) -> dict[str, tuple[complex, float]]:
    """Return the packing inverted through the unit circle around ``center`` and reflected (z → 1 / (z - center)).

    The point ``center`` must not lie on any of the circles.
    """
    result: dict[str, tuple[complex, float]] = {}
    for k, (z, r) in packing.items():
        z -= center
        offset = z / abs(z) if z != 0 else 1j
        p, q = z - offset * r, z + offset * r
        p, q = 1 / p, 1 / q
        z_new = (p + q) / 2
        r_new = abs((p - q) / 2)
        result[k] = (z_new, r_new)
    return result


def normalize_packing(packing: dict[str, tuple[complex, float]], k: str = None, target: float = 1.0) -> dict[str, tuple[complex, float]]:
    """Return the packing scaled so that the circle ``k`` (the smallest one by default) has radius ``target``."""
    if k is None:
        r = min(r for _, r in packing.values())
    else:
        _, r = packing[k]
    s = target / r
    return {kk: (zz * s, rr * s) for kk, (zz, rr) in packing.items()}


def invert_around(packing: dict[str, tuple[complex, float]], k: str, smallCircles: list[str] | None = None) -> dict[str, tuple[complex, float]]:
    """Return the inverted packing in which the circle ``k`` surrounds all other circles.

    The center of the inversion is chosen by a grid search, so that the smallest circle is as large as
    possible relative to ``k``.

    Args:
        packing: Circle packing.
        k: Circle that becomes the outer circle.
        smallCircles: If given, consider only these circles when looking for the smallest one.
    """
    z, r = packing[k]
    optpack = {kk: packing[kk] for kk in {k, *smallCircles}} if smallCircles else packing
    q, g = z, r * 0.4
    old_rad = None
    ratio = 2.0

    while abs(g) > r * (tolerance - 1) or ratio > tolerance:
        rr, _, _, q = max(test_grid(optpack, k, z, r, q, g))
        if old_rad:
            ratio = rr / old_rad
        old_rad = rr
        g *= 0.53 + 0.1j  # rotate grid step

    return invert_packing(packing, q)


def acxyz(x: float, y: float, z: float) -> float:
    """Return the angle at the center of the circle with radius ``x`` in the triangle formed by the centers of
    three pairwise tangent circles with radii ``x``, ``y``, ``z``."""
    try:
        return acos(((x + y) ** 2 + (x + z) ** 2 - (y + z) ** 2) / (2.0 * (x + y) * (x + z)))
    except (ValueError, ZeroDivisionError):
        return pi / 3 if x else pi


def flower(radius: dict[str, float], center: str, cycle: list[str]) -> float:
    """Return the sum of angles at the circle ``center``, formed by the consecutive circles of ``cycle``.

    The circles close up around ``center`` if the sum is 2π.
    """
    return sum(acxyz(radius[center], radius[cycle[i - 1]], radius[cycle[i]])
               for i in range(len(cycle)))


def place(placements: dict[str, complex], radii: dict[str, float], internal: dict[str, list[str]], center: str) -> None:
    """Compute the centers of the neighbors of ``center`` and, recursively, of their neighbors.

    The centers are added to ``placements``, which must already contain ``center`` and one of its neighbors.
    """
    if center not in internal:
        return
    cycle = internal[center]
    for i in range(-len(cycle), len(cycle) - 1):
        if cycle[i] in placements and cycle[i + 1] not in placements:
            s, t = cycle[i], cycle[i + 1]
            theta = acxyz(radii[center], radii[s], radii[t])
            offset = (placements[s] - placements[center]) / (radii[s] + radii[center])
            offset *= e ** (-1j * theta)
            placements[t] = placements[center] + offset * (radii[t] + radii[center])
            place(placements, radii, internal, t)


def test_grid(packing: dict[str, tuple[complex, float]], k: str, z: complex, r: float, q: complex, g: complex):
    """Yield (smallest radius, i, j, center of inversion) for the points of a 5 × 5 grid around ``q`` with step ``g``.

    Only the points inside the circle ``k``, with center ``z`` and radius ``r``, are used. The inverted packing
    is scaled so that ``k`` has radius 1.
    """
    for i in (-2, -1, 0, 1, 2):
        for j in (-2, -1, 0, 1, 2):
            center = q + i * g + j * 1j * g
            if abs(center - z) < r:
                newpack = invert_packing(packing, center)
                newpack = normalize_packing(newpack, k)
                minrad = min(rr for _, rr in newpack.values())
                yield minrad, i, j, center
