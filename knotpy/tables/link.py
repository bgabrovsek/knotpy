"""Table of links with up to 11 crossings, their HOMFLYPT polynomials, and identification of diagrams.

The PD codes are from [C. Livingston and A. H. Moore, KnotInfo: Table of Knot Invariants, knotinfo.org, August 4, 2025].

The table has, for a link with c components, the 2^(c-1) orientations with the first sign "+". Together with the
reversed links and the mirror images, each link has 2^(c+1) names, and some of them are the same oriented link.

A full classification of such symmetries is not known. Two names are in the same class if their canonical diagrams are
equal. So different links are never in the same class, but equal links can be in different classes if they are not
related by a symmetry of the diagram (e.g. only by a flype). The standard name of a class is preferably without a
mirror, then with the first sign "+", and then the first one in the alphabetic order of the signs ("+" < "-").
"""

from __future__ import annotations

__all__ = ["link", "links", "links_generator", "link_precomputed_homflypt"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import re
from collections.abc import Iterable, Iterator
from functools import cache
from pathlib import Path

import sympy as sp

from knotpy._settings import settings
from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.components_link import number_of_link_components
from knotpy.algorithms.orientation import orientations, reverse, unorient
from knotpy.algorithms.symmetry import mirror as mirror_diagram
from knotpy.classes.freezing import lock, unfreeze
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram
from knotpy.invariants.homflypt import _homflypt_xyz_mirror, homflypt
from knotpy.reidemeister.simplify import simplify_decreasing
from knotpy.tables._utils import _named, _selected_crossings, _without_attributes
from knotpy.tables.invariant_reader import _eval_diagram, _eval_poly, _lazy_table
from knotpy.tables.name import _base_name, safe_clean_and_parse_name

_DATA_DIR = Path(__file__).parent / "data"
_LINK_TABLE_CROSSINGS = (2, 4, 5, 6, 7, 8, 9, 10, 11)

# {number of crossings: {oriented name: diagram}}
_link_table = {
    n: _lazy_table(_DATA_DIR / f"links_{n}.csv.gz", _eval_diagram, "native notation") for n in _LINK_TABLE_CROSSINGS
}
# {number of crossings: {oriented name: HOMFLYPT polynomial in the variables x, y, z}}
_link_precomputed_homflypt = {
    n: _lazy_table(_DATA_DIR / f"links_homflypt_{n}.csv.gz", _eval_poly, "homflypt") for n in _LINK_TABLE_CROSSINGS
}


# Names

def _flip(signs: str) -> str:
    """Reverse all components, e.g. "+-+" becomes "-+-"."""
    return signs.translate(str.maketrans("+-", "-+"))


def _split_link_name(name: str) -> tuple[str, bool, str]:
    """Split a standard name, e.g. "L6a_4*+-+" becomes ("L6a_4", True, "+-+")."""
    base_name, star, signs = re.fullmatch(r"(.*?)(\*?)([+-]*)", name).groups()
    return base_name, bool(star), signs


def _crossings_of(name: str) -> int | None:
    """Return the number of crossings from the name, e.g. 6 from "L6a_4"."""
    match = re.match(r"L(\d+)[an]_", name)
    return int(match.group(1)) if match else None


@cache
def _stored_orientations(number_of_crossings: int) -> dict[str, list[str]]:
    """Return the orientations {base name: list of signs} from the table.

    The file for 11 crossings also has the smaller links, which are ignored.
    """
    stored: dict[str, list[str]] = {}
    for name in _link_table[number_of_crossings]:
        base_name, _, signs = _split_link_name(name)
        if _crossings_of(base_name) == number_of_crossings:
            stored.setdefault(base_name, []).append(signs)
    return stored


def _stored_signs(base_name: str) -> list[str] | None:
    """Return the orientations of a link from the table, or None if there is no such link."""
    n = _crossings_of(base_name)
    return _stored_orientations(n).get(base_name) if n in _link_table else None


# Diagrams and classes of names

def _lookup_key(k: Diagram) -> Diagram:
    """Return the canonical diagram as a key of a dictionary."""
    return lock(canonical(_without_attributes(k)))


def _table_diagram(base_name: str, signs: str, mirror: bool = False) -> OrientedPlanarDiagram:
    """Return the oriented diagram (not in the canonical form)."""
    is_reversed = signs.startswith("-")
    k = _link_table[_crossings_of(base_name)][base_name + (_flip(signs) if is_reversed else signs)]
    if is_reversed:
        k = reverse(k, inplace=False)
    return mirror_diagram(k, inplace=False) if mirror else k


@cache
def _orientation_classes(base_name: str) -> tuple[dict[str, str], dict[str, OrientedPlanarDiagram]]:
    """Return the dictionaries {oriented name: standard name} and {standard name: diagram}."""
    groups: dict[OrientedPlanarDiagram, list[str]] = {}
    for signs in _stored_signs(base_name):
        for variant in (signs, _flip(signs)):
            for mirror in (False, True):
                k = _lookup_key(_table_diagram(base_name, variant, mirror))
                groups.setdefault(k, []).append(base_name + ("*" if mirror else "") + variant)

    classes, diagrams = {}, {}
    for k, names in groups.items():
        standard_name = min(names, key=lambda name: ("*" in name, name))  # note that "+" < "-"
        diagrams[standard_name] = k
        classes.update(dict.fromkeys(names, standard_name))
    return classes, diagrams


@cache
def _unoriented_diagram(base_name: str, mirror: bool = False) -> Diagram:
    """Return the canonical unoriented diagram."""
    if mirror:
        return _lookup_key(mirror_diagram(_unoriented_diagram(base_name), inplace=False))
    return _lookup_key(unorient(_table_diagram(base_name, _stored_signs(base_name)[0])))


def _is_unoriented_amphicheiral(base_name: str) -> bool:
    """Return True if the unoriented diagram is equal to its mirror image."""
    return _unoriented_diagram(base_name) == _unoriented_diagram(base_name, mirror=True)


def _normalize_link_name(name: str) -> str | None:
    """Return the standard name of the link, or None if the link is not in the table.

    For example, "L2a_1-+" becomes "L2a_1+-", and "L2a_1*" becomes "L2a_1", since the diagram is equal to its mirror
    image.
    """
    if (parsed := safe_clean_and_parse_name(name)) is None or parsed[0] != "link":
        return None
    *parts, mirror, orientation = parsed
    base_name = _base_name(*parts)
    if not (stored := _stored_signs(base_name)):
        return None

    if not orientation:
        return base_name + ("*" if mirror and not _is_unoriented_amphicheiral(base_name) else "")
    if len(orientation) != len(stored[0]):
        return None
    return _orientation_classes(base_name)[0][base_name + ("*" if mirror else "") + orientation]


# Access to the table

def link(name: str) -> Diagram:
    """Return the diagram of a link with the given name.

    The orientations of the components and the mirror image can be given, e.g. ``L6a_4``, ``L6a_4*``, ``L6a_4-+-``, or
    ``L6a_4*+--``. If there are fewer signs than components, the last sign is repeated. The diagram keeps the
    given name, even if it is not the standard one, see :func:`identify`.

    Raises:
        ValueError: If the name is not valid or is not in the table.

    Example:
        >>> link("L2a_1")
        Diagram named L2a_1 a → X(b3 b2 b1 b0), b → X(a3 a2 a1 a0)
    """
    if (parsed := safe_clean_and_parse_name(name)) is None:
        raise ValueError(f"Invalid link name: {name}")
    *parts, mirror, orientation = parsed
    type_name, crossings, *_ = parts

    if type_name != "link":
        from knotpy.tables.knot import knot  # avoids a circular import

        return knot(name)
    if crossings > max(_LINK_TABLE_CROSSINGS):
        raise ValueError(f"Only links with up to {max(_LINK_TABLE_CROSSINGS)} crossings are supported (got: {name})")
    base_name = _base_name(*parts)
    if not (stored := _stored_signs(base_name)):
        raise ValueError(f"Link {name} not found in the link table")

    if not orientation:
        k = _unoriented_diagram(base_name, mirror=True) if mirror else _unoriented_diagram(base_name)
        k = unfreeze(k, inplace=False)
    else:
        number_of_components = len(stored[0])
        if len(orientation) > number_of_components:
            raise ValueError(f"The link {base_name} has only {number_of_components} components (got: {name})")
        orientation = orientation.ljust(number_of_components, orientation[-1])
        k = canonical(unfreeze(_table_diagram(base_name, orientation, mirror), inplace=False))
    return _named(k, base_name + ("*" if mirror else "") + orientation)


def links_generator(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> Iterator[Diagram]:
    """Iterate over the links with the given number(s) of crossings, see :func:`links`."""
    for n in _selected_crossings(crossings, _LINK_TABLE_CROSSINGS, "links"):
        for base_name, stored in _stored_orientations(n).items() if n in _link_table else ():
            if not oriented:
                yield link(base_name)
                if mirror and not _is_unoriented_amphicheiral(base_name):
                    yield link(base_name + "*")
                continue

            classes, diagrams = _orientation_classes(base_name)
            all_signs = stored + [_flip(signs) for signs in stored]
            names = [classes[base_name + suffix + signs] for suffix in ("", "*") for signs in all_signs]
            for name in dict.fromkeys(names):
                if mirror or "*" not in name:
                    yield _named(unfreeze(diagrams[name], inplace=False), name)


def links(crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False) -> list[Diagram]:
    """Return the list of links with the given number(s) of crossings.

    Args:
        crossings: Number(s) of crossings. If None, all links from the table (up to 11 crossings) are returned.
        mirror: If True, include the mirror images, if their diagrams are different.
        oriented: If True, return oriented links, with all orientations of the components that give different diagrams.

    Raises:
        ValueError: If a number of crossings is negative or larger than 11.

    Example:
        >>> [k.name for k in links([2, 4], oriented=True)]
        ['L2a_1++', 'L2a_1+-', 'L4a_1++', 'L4a_1+-']
    """
    return list(links_generator(crossings, mirror, oriented))


def link_precomputed_homflypt(k: Diagram) -> sp.Expr | None:
    """Return the HOMFLYPT polynomial (in the variables x, y, z) of a diagram from the link table.

    The link is found by the name of the diagram. For an unoriented link, the polynomial of the orientation "++...+" is
    returned. The function returns None if the diagram is not equal to the diagram in the table, or if
    ``settings.use_precomputed_invariants`` is False.
    """
    if not settings.use_precomputed_invariants or not k.name:
        return None
    if (parsed := safe_clean_and_parse_name(k.name)) is None:
        return None
    *parts, mirror, orientation = parsed
    type_name, crossings, *_ = parts
    if type_name != "link" or crossings not in _link_table or crossings != k.number_of_crossings:
        return None

    components = number_of_link_components(k)
    if not k.is_oriented():
        orientation = "+" * components
    elif len(orientation) != components:
        return None

    base_name = _base_name(*parts)
    # the polynomial does not change if all components are reversed
    stored_name = base_name + (_flip(orientation) if orientation.startswith("-") else orientation)
    if stored_name not in _link_table[crossings] or stored_name not in _link_precomputed_homflypt[crossings]:
        return None

    table_diagram = _table_diagram(base_name, orientation, mirror)
    if _lookup_key(k) != _lookup_key(table_diagram if k.is_oriented() else unorient(table_diagram)):
        return None
    polynomial = _link_precomputed_homflypt[crossings][stored_name]
    return _homflypt_xyz_mirror(polynomial) if mirror else polynomial


# Identification

@cache
def _link_diagram_index(number_of_crossings: int, oriented: bool) -> dict[Diagram, str]:
    """Return the dictionary {canonical diagram: standard name} with all orientations and mirror images."""
    index: dict[Diagram, str] = {}
    for base_name in _stored_orientations(number_of_crossings):
        if oriented:
            for name, k in _orientation_classes(base_name)[1].items():
                index.setdefault(k, name)
        else:
            index.setdefault(_unoriented_diagram(base_name), base_name)
            index.setdefault(_unoriented_diagram(base_name, mirror=True), base_name + "*")
    return index


def _homflypt_candidates(k: Diagram) -> str | list[str] | None:
    """Return the name(s) of the links in the table with the same HOMFLYPT polynomial and at most as many crossings.

    An unoriented link is compared by all its orientations.
    """
    components = number_of_link_components(k)
    variants = [k] if k.is_oriented() else orientations(k, up_to_reversal=False)
    polynomials = {homflypt(variant, "xyz") for variant in variants}
    mirror_polynomials = {_homflypt_xyz_mirror(polynomial) for polynomial in polynomials}

    names = set()
    for n in _LINK_TABLE_CROSSINGS:
        if n > k.number_of_crossings:
            break
        for base_name, stored in _stored_orientations(n).items():
            if len(stored[0]) != components:
                continue
            for signs in stored:
                polynomial = _link_precomputed_homflypt[n][base_name + signs]
                for suffix, matches in (("", polynomial in polynomials), ("*", polynomial in mirror_polynomials)):
                    if matches:
                        # the polynomial does not change if all components are reversed
                        variants = (signs, _flip(signs)) if k.is_oriented() else ("",)
                        names.update(_normalize_link_name(base_name + suffix + variant) for variant in variants)
    if not names:
        return None
    return names.pop() if len(names) == 1 else sorted(names)


def _identify_link(k: Diagram) -> str | list[str] | None:
    """Return the standard name(s) of a link. The attributes are ignored."""
    k = _without_attributes(k)
    simplified = simplify_decreasing(k, inplace=False)
    for candidate in (k, simplified):
        n = candidate.number_of_crossings
        if n in _link_table:
            if (name := _link_diagram_index(n, k.is_oriented()).get(_lookup_key(candidate))) is not None:
                return name
    return _homflypt_candidates(simplified)
