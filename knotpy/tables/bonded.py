"""Table of prime bonded knots with up to 10 nodes and their Yamada polynomials.

The nodes are the crossings and the two ends of each bond. The bonds are not colored, i.e. the diagrams are 3-valent
spatial graphs, where it is not marked which arcs are bonds. All choices of bonds are given by :func:`bond_colorings`.

A name has the form ``B(c,b)_i``, where c is the number of crossings, b is the number of bonds, and i is an index (the
indices have gaps). The letter is

- ``B`` for a connected graph without loops,
- ``H`` for a connected graph with a loop (bonded handcuff links),
- ``L`` for a graph that is not connected (bonded links).

Sums of order 3 are marked with ``#3``, e.g. ``B(0,3)#3_1``. Of each pair of mirror images only one is in the table. The
mirror image of ``B(3,1)_1`` is ``B(3,1)_1*``.
"""

from __future__ import annotations

__all__ = ["bonded_knot", "bonded_knots", "bonded_knots_generator", "bonded_knot_precomputed_yamada"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import re
from collections.abc import Iterable, Iterator
from functools import cache
from pathlib import Path

import sympy as sp

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.disjoint_union import is_disjoint_union
from knotpy.algorithms.topology import edges, is_bonded_knot
from knotpy.classes.freezing import lock
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.tables._utils import _diagram_from_entry, _find_in_table, _index_up_to_symmetry, _selected_crossings
from knotpy.tables.invariant_reader import _eval_diagram_symmetry_dict, _eval_poly, _lazy_table
from knotpy.tables.theta import (
    _lookup_theta_diagram, _plain_diagram, _theta_name, _theta_yamada_candidates, _yamada_of_mirror
)

_DATA_DIR = Path(__file__).parent / "data"
_MAX_CROSSINGS, _MAX_BONDS = 8, 5
_FAMILIES = "BHL"

# {name: {"diagram": diagram, "symmetry": "chiral" or "amphicheiral"}}
_bonded_table = _lazy_table(_DATA_DIR / "bonded_knots.csv.gz", _eval_diagram_symmetry_dict)
# {name: normalized Yamada polynomial}
_bonded_precomputed_yamada = _lazy_table(_DATA_DIR / "bonded_knots_yamada.csv.gz", _eval_poly, "yamada")

_NAME = re.compile(r"([BHL])\((\d+),(\d+)\)(#3)?_(\d+)(\*?)")


def _parse_bonded_name(name: str) -> tuple[str, bool]:
    """Return (table name, is mirror).

    Raises:
        ValueError: If the name is not valid or is not in the table.
    """
    match = _NAME.fullmatch(re.sub(r"\s", "", name).upper())
    if match is None:
        raise ValueError(f"Invalid name of a bonded knot: {name}")
    base_name = match.group().removesuffix("*")
    if base_name not in _bonded_table:
        raise ValueError(f"Bonded knot {name} not found in the table")
    return base_name, bool(match.group(6))


def _is_bonded_name(name: str) -> bool:
    """Return True if the name has the form of a name of a bonded knot, also if it is not in the table."""
    return _NAME.fullmatch(re.sub(r"\s", "", name).upper()) is not None


def _family_crossings_bonds(table_name: str) -> tuple[str, int, int]:
    """Return the letter, the number of crossings, and the number of bonds, e.g. ("B", 3, 1) for "B(3,1)_1"."""
    family, crossings, bonds = _NAME.fullmatch(table_name).group(1, 2, 3)
    return family, int(crossings), int(bonds)


def bonded_knot(name: str) -> PlanarDiagram:
    """Return the diagram of a bonded knot with the given name. The bonds are not colored.

    Args:
        name: Name, e.g. ``B(3,1)_1``, ``H(2,1)_1``, ``B(0,3)#3_1``, or ``B(3,1)_1*`` for the mirror image.

    Raises:
        ValueError: If the name is not valid or is not in the table.

    Example:
        >>> k = bonded_knot("B(3,1)_1")
        >>> k.name, len(k.crossings), len(k.vertices)
        ('B(3,1)_1', 3, 2)
    """
    base_name, mirror = _parse_bonded_name(name)
    return _diagram_from_entry(_bonded_table[base_name], base_name + ("*" if mirror else ""), mirror)


def bonded_knots_generator(
    crossings: int | Iterable[int] | None = None,
    bonds: int | Iterable[int] | None = None,
    mirror: bool = False,
    family: str = _FAMILIES,
) -> Iterator[PlanarDiagram]:
    """Iterate over the bonded knots with the given numbers of crossings and bonds, see :func:`bonded_knots`."""
    crossings = set(_selected_crossings(crossings, range(_MAX_CROSSINGS + 1), "bonded knots"))
    bonds = set(range(1, _MAX_BONDS + 1) if bonds is None else [bonds] if isinstance(bonds, int) else bonds)
    if not bonds <= set(range(1, _MAX_BONDS + 1)):
        raise ValueError(f"Only bonded knots with 1 to {_MAX_BONDS} bonds are supported (got: {sorted(bonds)})")
    if not set(family) <= set(_FAMILIES):
        raise ValueError(f"The family should have the letters B, H, and L (got: {family})")

    for name in _bonded_table:
        name_family, name_crossings, name_bonds = _family_crossings_bonds(name)
        if name_family in family and name_crossings in crossings and name_bonds in bonds:
            yield bonded_knot(name)
            if mirror and _bonded_table[name]["symmetry"] == "chiral":
                yield bonded_knot(name + "*")


def bonded_knots(
    crossings: int | Iterable[int] | None = None,
    bonds: int | Iterable[int] | None = None,
    mirror: bool = False,
    family: str = _FAMILIES,
) -> list[PlanarDiagram]:
    """Return the list of bonded knots with the given numbers of crossings and bonds.

    The table has the bonded knots with ``crossings + 2 * bonds <= 10``. For larger numbers, e.g. 8 crossings and 2
    bonds, the list is empty.

    Args:
        crossings: Number(s) of crossings, by default all.
        bonds: Number(s) of bonds, by default all.
        mirror: If True, include the mirror images of chiral bonded knots.
        family: Letters of the names, e.g. ``"B"`` for connected graphs without loops, or ``"BH"``.

    Raises:
        ValueError: If a number of crossings is not between 0 and 8, a number of bonds is not between 1 and 5, or the
            family is not valid.

    Example:
        >>> [k.name for k in bonded_knots([2, 3], bonds=1, mirror=True)]
        ['H(2,1)_1', 'B(3,1)_1', 'B(3,1)_1*']
    """
    return list(bonded_knots_generator(crossings, bonds, mirror, family))


@cache
def _bonded_diagram_index(crossings: int, bonds: int) -> dict[Diagram, tuple[str, bool]]:
    """Return the dictionary {canonical diagram: (table name, is mirror)}."""
    return _index_up_to_symmetry(
        (name, _bonded_table[name]) for name in _bonded_table
        if _family_crossings_bonds(name)[1:] == (crossings, bonds)
    )


def _lookup_bonded_diagram(k: PlanarDiagram) -> tuple[str, bool] | None:
    """Return (table name, is mirror) of a plain diagram, or None if it is not in the table."""
    return _bonded_diagram_index(len(k.crossings), len(k.vertices) // 2).get(lock(canonical(k)))


def bonded_knot_precomputed_yamada(k: str | Diagram) -> sp.Expr | None:
    """Return the normalized Yamada polynomial of a bonded knot from the table, see :func:`yamada`.

    Args:
        k: Name, e.g. ``B(3,1)_1`` or ``B(3,1)_1*``, or a diagram. A diagram is found by its canonical form (it is not
            simplified), its name, orientation, and colors are ignored.

    Returns:
        The polynomial, or None if the bonded knot is not in the table.

    Example:
        >>> bonded_knot_precomputed_yamada("B(0,1)_1")
        -A**4 - A**3 - 2*A**2 - A - 1
    """
    if isinstance(k, str):
        try:
            found = _parse_bonded_name(k)
        except ValueError:
            return None
    else:
        found = _lookup_bonded_diagram(_plain_diagram(k))
        if found is None:
            return None
    name, is_mirror = found
    polynomial = _bonded_precomputed_yamada[name]
    return _yamada_of_mirror(polynomial) if is_mirror else polynomial


# Identification

def _graph_type(k: PlanarDiagram) -> tuple[int, list[tuple[int, int, int]]]:
    """Return the number of closed components, and (vertices, loops, pairs of adjacent vertices) of the other ones.

    The type is the same for equivalent graphs, but different graphs can have the same type.
    """
    component = {v: {v} for v in k.vertices}
    pairs = []
    number_of_closed = 0
    for edge in edges(k):
        u, v = edge[0].node, edge[-1].node
        if u not in component:
            number_of_closed += 1
            continue
        pairs.append(frozenset((u, v)))
        if component[u] is not component[v]:
            component[u] |= component[v]
            for node in component[v]:
                component[node] = component[u]
    parts = {id(part): part for part in component.values()}.values()
    return number_of_closed, sorted(
        (len(part), sum(len(pair) == 1 for pair in pairs if pair <= part),
         len({pair for pair in pairs if len(pair) == 2 and pair <= part}))
        for part in parts
    )


def _is_in_theta_table(table_name: str) -> bool:
    """Return True if the bonded knot is also in the table of theta curves and handcuffs.

    The two tables have the same graphs with one bond and up to 7 crossings, without the sums of order 3. All of them,
    except the trivial handcuff, have different Yamada polynomials.
    """
    family, crossings, bonds = _family_crossings_bonds(table_name)
    return family != "L" and crossings <= 7 and bonds == 1 and "#3" not in table_name


def _identified_name(table_name: str, is_mirror: bool) -> str:
    """Return the name for :func:`identify`, e.g. "T3_1" for "B(3,1)_1"."""
    if _is_in_theta_table(table_name):
        polynomial = _bonded_precomputed_yamada[table_name]
        if polynomial == 0:
            return "H0_1"
        prefix = "T" if table_name[0] == "B" else "H"
        name, = _theta_yamada_candidates(_yamada_of_mirror(polynomial) if is_mirror else polynomial, prefix, 7)
        return name
    return table_name + ("*" if is_mirror else "")


def _bonded_yamada_candidates(k: PlanarDiagram, polynomial: sp.Expr) -> list[str]:
    """Return the names with this (non-zero) Yamada polynomial, the same type of graph, and at most as many crossings."""
    bonds, graph_type, mirror_polynomial = len(k.vertices) // 2, _graph_type(k), _yamada_of_mirror(polynomial)
    result = []
    for name in _bonded_table:
        _, name_crossings, name_bonds = _family_crossings_bonds(name)
        if name_bonds != bonds or name_crossings > len(k.crossings):
            continue
        table_polynomial = _bonded_precomputed_yamada[name]
        if table_polynomial in (polynomial, mirror_polynomial) and _graph_type(_bonded_table[name]["diagram"]) == graph_type:
            result.append(_identified_name(name, table_polynomial != polynomial))
    return result


def _identify_bonded(k: Diagram) -> str | list[str] | None:
    """Return the name(s) of a theta curve, handcuff, or bonded knot. The orientation and the attributes are ignored.

    The names of theta curves and handcuffs from their own table are preferred, e.g. "T3_1" and not "B(3,1)_1". The
    diagram is first searched in the tables, and then by the Yamada polynomial. Such a name is not a proof, since a
    graph that is not in the table can have the same polynomial.
    """
    from knotpy.invariants.yamada import yamada  # avoids a circular import

    k = _plain_diagram(k)
    if not k.vertices or is_disjoint_union(k) or not is_bonded_knot(k):
        return None

    def lookup(diagram: PlanarDiagram) -> str | None:
        if len(diagram.vertices) == 2 and (found := _lookup_theta_diagram(diagram)) is not None:
            return _theta_name(*found)
        found = _lookup_bonded_diagram(diagram)
        return None if found is None else _identified_name(*found)

    name, k = _find_in_table(k, lookup)
    if name is not None:
        return name
    if is_disjoint_union(k):
        return None

    polynomial = yamada(k)
    if polynomial == 0:
        return None  # the polynomial of all graphs with a sphere that meets them in one point
    names = _bonded_yamada_candidates(k, polynomial)
    if not names:
        return None
    return names[0] if len(names) == 1 else names
