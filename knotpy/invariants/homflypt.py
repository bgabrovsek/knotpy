"""HOMFLY-PT polynomial.

The skein relations for different variables are

- xyz: x P(L₊) + y P(L₋) + z P(L₀) = 0,
- vz: v⁻¹ P(L₊) - v P(L₋) - z P(L₀) = 0,
- lm: l P(L₊) + l⁻¹ P(L₋) + m P(L₀) = 0,
- az: a P(L₊) - a⁻¹ P(L₋) - z P(L₀) = 0.

References:
    https://ncatlab.org/nlab/show/HOMFLY-PT+polynomial

    https://en.wikipedia.org/wiki/HOMFLY_polynomial
"""

from __future__ import annotations

__all__ = ["homflypt"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable

import sympy as sp

from knotpy.algorithms.alternating import is_face_alternating
from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.orientation import orient
from knotpy.algorithms.remove import remove_unknots
from knotpy.algorithms.symmetry import mirror
from knotpy.classes.freezing import freeze
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram
from knotpy.invariants._symbols import _a, _HOMFLYPT_SUM_XYZ, _l, _m, _tmp, _v, _x, _y, _z
from knotpy.invariants._utils import _check_is_link, _temporary_settings
from knotpy.invariants.skein import smoothen_crossing
from knotpy.reidemeister.reidemeister_3 import find_reidemeister_3_triangle, reidemeister_3
from knotpy.reidemeister.simplify import simplify_decreasing, simplify_non_increasing
from knotpy.utils.set_utils import LeveledSet

# substitutions for x, y, z
_SUBSTITUTIONS = {
    "vz": {_x: _v ** -1, _y: -_v, _z: -_z},
    "lm": {_x: _l, _y: _l ** -1, _z: _m},
    "az": {_x: _a, _y: -_a ** -1, _z: -_z},
}


def _choose_crossing_for_switching(k: Diagram, sum_coefficient: sp.Expr) -> tuple[Diagram, Hashable | None]:
    """Choose a crossing for the skein relation, so that the diagram simplifies after switching the crossing.

    The crossing lies on a face of length 2, if there is one. Otherwise, such a face is searched for by R3 moves. If
    there is none, the crossing lies on an alternating face of length 3.

    Args:
        k: Diagram without kinks.
        sum_coefficient: Factor for each removed unknot, multiplied to the attribute ``_coefficient``.

    Returns:
        tuple: Diagram (it can differ from ``k`` by Reidemeister moves) and a crossing (None if there are none).

    Raises:
        RuntimeError: If the diagram has a kink or no faces of length 2 or 3.
    """
    if not k.crossings:
        return k, None

    faces = list(k.faces)
    if any(len(face) == 1 for face in faces):
        raise RuntimeError(f"There is a kink after the simplification, which should not happen: {k}.")

    for face in faces:
        if len(face) == 2:
            return k, face[0].node

    triangles = [face for face in faces if len(face) == 3]
    alternating_triangles = [face for face in triangles if is_face_alternating(face)]

    if len(alternating_triangles) < len(triangles):
        ls = LeveledSet(freeze(canonical(k)))
        while not ls.is_level_empty(-1):
            ls.new_level()
            for diagram in ls.iter_level(-2):
                for location in find_reidemeister_3_triangle(diagram):
                    k_r3 = reidemeister_3(diagram, location, inplace=False)
                    simplified = simplify_non_increasing(k_r3, greediness=3)
                    if len(simplified) < len(k_r3) or any(len(face) == 2 for face in simplified.faces):
                        simplified.attr["_coefficient"] *= sum_coefficient ** remove_unknots(simplified)
                        return _choose_crossing_for_switching(simplified, sum_coefficient)
                    ls.add(freeze(canonical(k_r3)))

    if alternating_triangles:
        return k, alternating_triangles[0][0].node

    raise RuntimeError(f"There are no faces of length 2 or 3 in the diagram {k}.")


def _compute_homflypt(k: OrientedPlanarDiagram) -> sp.Expr:
    """Return the (not expanded) HOMFLY-PT polynomial in variables x, y, z."""
    stack = [k.copy(_coefficient=sp.Integer(1))]
    polynomial = sp.Integer(0)

    while stack:
        k = simplify_decreasing(stack.pop(), inplace=True)
        k.attr["_coefficient"] *= _HOMFLYPT_SUM_XYZ ** remove_unknots(k)
        k, crossing = _choose_crossing_for_switching(k, sum_coefficient=_HOMFLYPT_SUM_XYZ)

        if crossing is not None:
            # P(L₊) = -y/x P(L₋) - z/x P(L₀) and P(L₋) = -x/y P(L₊) - z/y P(L₀)
            this, other = (_x, _y) if k.sign(crossing) > 0 else (_y, _x)
            k_switch = mirror(k, [crossing])
            k_smooth = smoothen_crossing(k, crossing, method="O")
            k_switch.attr["_coefficient"] *= -other * this ** -1
            k_smooth.attr["_coefficient"] *= -_z * this ** -1
            stack.append(k_switch)
            stack.append(k_smooth)
        elif len(k) == 0:
            polynomial += k.attr["_coefficient"] / _HOMFLYPT_SUM_XYZ
        else:
            raise ValueError("The HOMFLY-PT polynomial is only defined for knots and links.")

    return polynomial


def _homflypt_xyz(k: Diagram) -> sp.Expr:
    """Return the HOMFLY-PT polynomial in variables x, y, z, without using the tables."""
    _check_is_link(k, "HOMFLY-PT")
    k = k if k.is_oriented() else orient(k)
    with _temporary_settings(trace_moves=False, allowed_moves="R1,R2,R3", framed=False):
        return sp.expand(_compute_homflypt(k))


def homflypt(k: Diagram, variables: str = "vz") -> sp.Expr:
    """Return the HOMFLY-PT polynomial P of a knot or link.

    It is given by P(U) = 1 and v⁻¹ P(L₊) - v P(L₋) = z P(L₀), or by one of the relations

    - l P(L₊) + l⁻¹ P(L₋) + m P(L₀) = 0,
    - a P(L₊) - a⁻¹ P(L₋) = z P(L₀),
    - x P(L₊) + y P(L₋) + z P(L₀) = 0.

    Args:
        k: Diagram of a knot or link. If it is unoriented, an orientation is chosen.
        variables: "vz", "lm", "az" or "xyz".

    Raises:
        ValueError: If the variables are unknown or the diagram has vertices (that are not unknots).

    Example:
        >>> import knotpy as kp
        >>> k = kp.knot("3_1")
        >>> kp.homflypt(k)
        -v**4 + v**2*z**2 + 2*v**2
        >>> kp.homflypt(k, variables="lm")
        m**2/l**2 - 2/l**2 - 1/l**4
        >>> kp.homflypt(k, variables="az")
        z**2/a**2 + 2/a**2 - 1/a**4
        >>> kp.homflypt(k, variables="xyz")
        -2*y/x - y**2/x**2 + z**2/x**2
    """
    from knotpy.tables.knot import knot_precomputed_homflypt  # the tables import the invariants

    names = str(variables).lower()
    key = next((key for key in ("xyz", "vz", "lm", "az") if set(key) <= set(names)), None)
    if key is None:
        raise ValueError(f"Unknown variables {variables!r}, they should be 'vz', 'lm', 'az' or 'xyz'.")

    polynomial = knot_precomputed_homflypt(k)
    if polynomial is None:
        polynomial = _homflypt_xyz(k)
    return polynomial if key == "xyz" else sp.expand(polynomial.subs(_SUBSTITUTIONS[key]))


def _homflypt_xyz_mirror(polynomial: sp.Expr) -> sp.Expr:
    """Return the polynomial of the mirror image, i.e. interchange x and y."""
    return sp.expand(polynomial.xreplace({_x: _tmp, _y: _x}).xreplace({_tmp: _y}))
