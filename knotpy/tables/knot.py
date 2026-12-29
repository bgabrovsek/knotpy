"""Table of knots with up to 12 crossings, their HOMFLYPT polynomials, and identification of diagrams.

The PD codes are from [C. Livingston and A. H. Moore, KnotInfo: Table of Knot Invariants, knotinfo.org, August 4, 2025].
"""

from __future__ import annotations

__all__ = ["knot", "knots", "identify", "knots_generator", "symmetry_type", "knot_precomputed_homflypt"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterable, Iterator
from functools import cache
from itertools import product
from pathlib import Path

import sympy as sp

from knotpy._settings import settings
from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.disjoint_union import disjoint_union_decomposition, is_disjoint_union
from knotpy.algorithms.orientation import orient, reverse, unorient
from knotpy.algorithms.symmetry import mirror as mirror_diagram
from knotpy.algorithms.topology import is_handcuff, is_knot, is_link, is_theta_curve
from knotpy.classes.freezing import unfreeze
from knotpy.classes.planardiagram import Diagram
from knotpy.invariants.homflypt import _homflypt_xyz_mirror, homflypt
from knotpy.notation.native import from_knotpy_notation
from knotpy.reidemeister.simplify import simplify_decreasing
from knotpy.tables._utils import _named, _selected_crossings, _without_attributes
from knotpy.tables.invariant_reader import _eval_diagram_symmetry_dict, _eval_poly, _lazy_table
from knotpy.tables.link import _identify_link, link
from knotpy.tables.name import _base_name, safe_clean_and_parse_name
from knotpy.tables.theta import _identify_theta, theta

_DATA_DIR = Path(__file__).parent / "data"
_KNOT_TABLE_CROSSINGS = (0, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)

# {number of crossings: {name: {"diagram": diagram, "symmetry": symmetry type}}}
_knot_table = {
    n: _lazy_table(_DATA_DIR / f"knots_{n}.csv.gz", _eval_diagram_symmetry_dict) for n in _KNOT_TABLE_CROSSINGS
}
# {number of crossings: {name: HOMFLYPT polynomial in the variables x, y, z}}
_knot_precomputed_homflypt = {
    n: _lazy_table(_DATA_DIR / f"knots_homflypt_{n}.csv.gz", _eval_poly, "homflypt") for n in _KNOT_TABLE_CROSSINGS
}

# diagrams of the unknot that cannot be simplified without increasing the number of crossings
_HARD_UNKNOTS = {
    "culprit":
        "a=X(b3 b2 c3 c2) b=X(d3 e0 a1 a0) c=X(e3 f3 a3 a2) d=X(f2 g0 h3 b0) e=X(b1 i0 i3 c0) f=X(i2 j3 d0 c1) "
        "g=X(d1 j2 j1 h0) h=X(g3 j0 i1 d2) i=X(e1 h2 f0 e2) j=X(h1 g2 g1 f1) ['name'='culprit']",
    "goeritz":
        "a=X(b3 b2 c3 c2) b=X(d0 e0 a1 a0) c=X(e3 d1 a3 a2) d=X(b0 c1 f3 f2) e=X(b1 g0 g3 c0) f=X(h3 i0 d3 d2) "
        "g=X(e1 i3 h0 e2) h=X(g2 j0 j3 f0) i=X(f1 k0 k3 g1) j=X(h1 k2 k1 h2) k=X(i1 j2 j1 i2) ['name'='goeritz']",
}

# The symmetry types of a knot K, where -K is the reverse and K* is the mirror image:
#   chiral                 all of K, K*, -K, -K* are different
#   fully amphicheiral     K = K* = -K = -K*
#   negative amphicheiral  K = -K*, -K = K*
#   positive amphicheiral  K = K*, -K = -K*
#   reversible             K = -K, K* = -K*
# If the orientation is ignored, K = K* for all three amphicheiral types.


def symmetry_type(knot_or_name: str | Diagram) -> str | None:
    """Return the symmetry type of a knot.

    The type is ``"chiral"``, ``"reversible"``, ``"fully amphicheiral"``, ``"negative amphicheiral"``, or
    ``"positive amphicheiral"``. The function returns None if the knot is not in the table, or if the diagram is not
    identified by one name.

    Raises:
        ValueError: If the name is not valid.

    Example:
        >>> symmetry_type("4_1")
        'fully amphicheiral'
    """
    if isinstance(knot_or_name, Diagram):
        knot_or_name = identify(knot_or_name, with_color=False)
        if not isinstance(knot_or_name, str) or " ⊔ " in knot_or_name:
            return None
    elif not isinstance(knot_or_name, str):
        raise TypeError("Input must be a string or a Diagram")

    if (parsed := safe_clean_and_parse_name(knot_or_name)) is None:
        raise ValueError(f"Invalid knot name: {knot_or_name}")
    type_name, crossings, alternating, index, _, _ = parsed
    if type_name != "knot":
        return None
    table, name = _knot_table.get(crossings, {}), _base_name("knot", crossings, alternating, index)
    return table[name]["symmetry"] if name in table else None


def _normalize_knot_name(name: str) -> str | None:
    """Return the standard name of the knot, e.g. "+3_1*" for "-3_1*", or None if the knot is not in the table."""
    if (symmetry := symmetry_type(name)) is None:
        return None
    _, crossings, alternating, index, mirror, sign = safe_clean_and_parse_name(name)
    if sign not in ("", "+", "-"):
        return None

    if symmetry == "fully amphicheiral" or (not sign and "amphicheiral" in symmetry):
        sign, mirror = "+" if sign else "", False
    elif sign and symmetry == "reversible":
        sign = "+"
    elif symmetry == "positive amphicheiral":
        mirror = False
    elif symmetry == "negative amphicheiral" and mirror:
        sign, mirror = "-" if sign == "+" else "+", False
    return sign + _base_name("knot", crossings, alternating, index) + ("*" if mirror else "")


def knot(name: str | int) -> Diagram:
    """Return the diagram of a knot, link, theta curve, or handcuff with the given name.

    The names of knots have the form ``3_1`` or ``11a_17``. The mirror image is ``3_1*``, and the oriented knots are
    ``+3_1`` and ``-3_1``. Some common names, e.g. ``trefoil``, are also allowed, and ``culprit`` and ``goeritz`` are
    unknot diagrams that are hard to simplify.

    Raises:
        ValueError: If the name is not valid or is not in the table.

    Example:
        >>> knot("3_1")
        Diagram named 3_1 a → X(b3 c0 c3 b0), b → X(a3 c2 c1 a0), c → X(a1 b2 b1 a2)
    """
    if isinstance(name, str):
        for unknot_name, notation in _HARD_UNKNOTS.items():
            if unknot_name in name.lower():
                return from_knotpy_notation(notation)

    if (parsed := safe_clean_and_parse_name(name)) is None:
        raise ValueError(f"Invalid knot name: {name}")
    type_name, crossings, alternating, index, mirror, orientation = parsed

    if type_name == "link":
        return link(name)
    if type_name in ("theta", "handcuff"):
        return theta(name)
    if crossings > max(_KNOT_TABLE_CROSSINGS):
        raise ValueError(f"Only knots with up to {max(_KNOT_TABLE_CROSSINGS)} crossings are supported (got: {name})")
    base_name = _base_name("knot", crossings, alternating, index)
    if base_name not in _knot_table.get(crossings, {}):
        raise ValueError(f"Knot {name} not found in the knot table")
    if len(orientation) > 1:
        raise ValueError(f"Invalid orientation: {orientation}")

    entry = _knot_table[crossings][base_name]
    if not orientation:
        if mirror and "amphicheiral" not in entry["symmetry"]:
            k = canonical(mirror_diagram(entry["diagram"], inplace=False))
        else:
            k = unfreeze(entry["diagram"], inplace=False)
    else:
        k = orient(entry["diagram"])
        if mirror:
            k = mirror_diagram(k, inplace=True)
        if orientation == "-":
            k = reverse(k, inplace=True)
        k = canonical(k)
    return _named(k, orientation + base_name + ("*" if mirror else ""))


def knots_generator(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> Iterator[Diagram]:
    """Iterate over the knots with the given number(s) of crossings, see :func:`knots`."""
    for n in _selected_crossings(crossings, _KNOT_TABLE_CROSSINGS, "knots"):
        for name, entry in _knot_table.get(n, {}).items():
            symmetry = entry["symmetry"]
            # the variants that are different knots
            signs = ("",)
            if oriented:
                signs = ("+",) if symmetry in ("reversible", "fully amphicheiral") else ("+", "-")
            suffixes = ("", "*") if mirror and "amphicheiral" not in symmetry else ("",)
            for suffix in suffixes:
                for sign in signs:
                    yield knot(sign + name + suffix)


def knots(crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False) -> list[Diagram]:
    """Return the list of knots with the given number(s) of crossings.

    Args:
        crossings: Number(s) of crossings. If None, all knots from the table (up to 12 crossings) are returned.
        mirror: If True, include the mirror images of chiral knots.
        oriented: If True, return oriented knots, with both orientations if they are different.

    Raises:
        ValueError: If a number of crossings is negative or larger than 12.

    Example:
        >>> [k.name for k in knots([3, 4], mirror=True)]
        ['3_1', '3_1*', '4_1']
        >>> len(knots(range(11)))
        250
    """
    return list(knots_generator(crossings, mirror, oriented))


def knot_precomputed_homflypt(k: Diagram) -> sp.Expr | None:
    """Return the HOMFLYPT polynomial (in the variables x, y, z) of a diagram from the knot table.

    The knot is found by the name of the diagram. The function returns None if the diagram is not equal to the diagram
    in the table, or if ``settings.use_precomputed_invariants`` is False.
    """
    if not settings.use_precomputed_invariants or not k.name:
        return None
    if (parsed := safe_clean_and_parse_name(k.name)) is None:
        return None
    type_name, crossings, alternating, index, mirror, _ = parsed
    if type_name != "knot" or crossings != k.number_of_crossings:
        return None

    try:
        table_diagram = knot(k.name)
    except ValueError:
        return None
    if canonical(k) != table_diagram:
        return None
    polynomial = _knot_precomputed_homflypt[crossings][_base_name("knot", crossings, alternating, index)]
    return _homflypt_xyz_mirror(polynomial) if mirror else polynomial


@cache
def _knot_diagram_index(number_of_crossings: int) -> dict[Diagram, str]:
    """Return the inverse {diagram: name} of the knot table."""
    return {entry["diagram"]: name for name, entry in _knot_table[number_of_crossings].items()}


def _lookup_knot_diagram(k: Diagram) -> str | None:
    """Return the name of a canonical unoriented diagram, or None if it is not in the table."""
    n = k.number_of_crossings
    return _knot_diagram_index(n).get(k) if n in _knot_table else None


def _candidates(k: Diagram) -> Iterator[tuple[Diagram, str]]:
    """Iterate over the diagram, its simplification, and their mirror images (with the suffix "*")."""
    k = canonical(k)
    yield k, ""
    yield canonical(mirror_diagram(k, inplace=False)), "*"
    simplified = canonical(simplify_decreasing(k, inplace=False))
    if simplified != k:
        yield simplified, ""
        yield canonical(mirror_diagram(simplified, inplace=False)), "*"


def _remove_symmetry_duplicates(names: Iterable[str]) -> str | list[str] | None:
    """Return the different standard names of the knots: None, one name, or a list."""
    result = list(dict.fromkeys(name for name in map(_normalize_knot_name, names) if name is not None))
    if not result:
        return None
    return result[0] if len(result) == 1 else result


def _homflypt_candidates(k: Diagram) -> list[str]:
    """Return the names of knots in the table with the same HOMFLYPT polynomial and at most as many crossings."""
    polynomial = homflypt(k, "xyz")
    mirror_polynomial = _homflypt_xyz_mirror(polynomial)
    return [
        name + suffix
        for suffix, p in (("", polynomial), ("*", mirror_polynomial))
        for n in _KNOT_TABLE_CROSSINGS if n <= k.number_of_crossings
        for name, table_polynomial in _knot_precomputed_homflypt[n].items() if table_polynomial == p
    ]


def _identify_knot(k: Diagram) -> str | list[str] | None:
    """Return the standard name(s) of a knot. The attributes are ignored."""
    k = _without_attributes(k)
    signs = ("+", "-") if k.is_oriented() else ("",)

    for candidate, suffix in _candidates(k):
        name = _lookup_knot_diagram(canonical(unorient(candidate)) if k.is_oriented() else candidate)
        if name is not None:
            if k.is_oriented():
                signs = next(((sign,) for sign in signs if knot(sign + name) == candidate), signs)
            return _remove_symmetry_duplicates(sign + name + suffix for sign in signs)

    # the polynomial does not depend on the orientation
    names = _homflypt_candidates(simplify_decreasing(k, inplace=False))
    return _remove_symmetry_duplicates(sign + name for name in names for sign in signs)


def _is_p2_graph(k: Diagram) -> bool:
    """Return True if the diagram has two nodes and one arc between them."""
    return len(k) == 2 and len(k.arcs) == 1 and len({ep.node for ep in k.endpoints}) == 2


def _identify_disjoint_union(k: Diagram, with_color: bool) -> str | list[str] | None:
    """Return the name(s) of a split diagram, e.g. "3_1 ⊔ T3_1", or None if it is not split or a part is unknown."""
    parts = sorted(canonical(part) for part in disjoint_union_decomposition(simplify_decreasing(k, inplace=False)))
    if len(parts) < 2:
        return None

    part_names = []
    for part in parts:
        if (names := identify(part, with_color)) is None:
            return None
        part_names.append([names] if isinstance(names, str) else names)
    result = [" ⊔ ".join(names) for names in product(*part_names)]
    return result[0] if len(result) == 1 else result


def identify(k: Diagram, with_color: bool = True) -> str | list[str] | None:
    """Return the name of a knot, link, theta curve, or handcuff.

    The (simplified) diagram is first searched in the tables. If it is not there, the names with the same HOMFLYPT
    polynomial (or the Yamada polynomial for theta curves and handcuffs) are returned. Such a name is not a proof, since
    different knots can have equal polynomials.

    Args:
        k: Diagram.
        with_color: If True, add the colors of the diagram to the name, e.g. ``3_1(red)``.

    Returns:
        str | list[str] | None: Name, a list of possible names, or None if the diagram is not identified. The mirror
        image of a knot or link is ``3_1*``, the mirror image of a theta curve or handcuff is ``-T3_1``. The names
        of the parts of a split diagram are joined, e.g. ``3_1 ⊔ 4_1``.

    Example:
        >>> import knotpy as kp
        >>> identify(kp.from_pd_notation("X[1,5,2,4],X[3,1,4,6],X[5,3,6,2]"))
        '3_1'
    """
    if k.virtual_crossings:
        k = simplify_decreasing(k, inplace=False)
        if k.virtual_crossings and not is_disjoint_union(k):
            return None  # there are no virtual knots in the tables

    result = None
    if is_knot(k):
        result = _identify_knot(k)
    elif _is_p2_graph(k):
        result = "P2"
    elif is_theta_curve(k) or is_handcuff(k):
        result = _identify_theta(k)
    elif is_link(k) and not is_disjoint_union(k):
        result = _identify_link(k)

    if result is None:
        return _identify_disjoint_union(k, with_color)

    colors = sorted({str(ep.attr["color"]) for ep in k.endpoints if "color" in ep.attr}) if with_color else []
    if not colors:
        return result
    suffix = f"({' '.join(colors)})"
    return result + suffix if isinstance(result, str) else [name + suffix for name in result]
