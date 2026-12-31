"""Table of theta curves and handcuffs with up to 7 crossings, their Yamada polynomials, and identification of diagrams.

The table has the prime theta curves and handcuffs, together with the trivial ones (``T0_1`` and ``H0_1``), from
[H. Moriuchi, A table of theta-curves and handcuff graphs with up to seven crossings, Adv. Stud. Pure Math. 55 (2009),
281-290].

The name ``T3_1`` (or ``+T3_1``) is the diagram in the table and ``-T3_1`` (or ``T3_1*``) is its mirror image.
"""

from __future__ import annotations

__all__ = [
    "theta", "thetas", "theta_generator",
    "handcuff", "handcuffs", "handcuff_generator",
    "thetas_and_handcuffs", "theta_and_handcuff_generator",
    "theta_precomputed_yamada",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterable, Iterator
from functools import cache
from pathlib import Path

import sympy as sp

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.orientation import unorient
from knotpy.algorithms.remove import remove_bivalent_vertices
from knotpy.algorithms.symmetry import flip, mirror as mirror_diagram
from knotpy.algorithms.topology import is_handcuff, is_theta_curve
from knotpy.classes.freezing import lock, unfreeze
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.tables._utils import _named, _without_attributes
from knotpy.tables.invariant_reader import _eval_diagram_symmetry_dict, _eval_poly, _lazy_table
from knotpy.tables.name import _base_name, clean_name, parse_name

_DATA_DIR = Path(__file__).parent / "data"

# {name: {"diagram": diagram, "symmetry": "chiral" or "amphicheiral"}}, the names are lowercase, e.g. "t3_1"
_theta_table = _lazy_table(_DATA_DIR / "thetas.csv.gz", _eval_diagram_symmetry_dict)
# {name: normalized Yamada polynomial}
_theta_precomputed_yamada = _lazy_table(_DATA_DIR / "thetas_yamada.csv.gz", _eval_poly, "yamada")


def _public_name(table_name: str) -> str:
    """Return the name with an uppercase prefix, e.g. "T3_1" for "t3_1"."""
    return table_name[0].upper() + table_name[1:]


def _crossing_number(name: str) -> int:
    """Return the number of crossings from the name."""
    return int(name[1:name.index("_")])


# Access to the table

def theta(name: str) -> PlanarDiagram:
    """Return the diagram of a theta curve or handcuff with the given name.

    The mirror image is ``-T3_1`` or ``T3_1*``.

    Raises:
        ValueError: If the name is not valid or is not in the table, or if the graph is equal to its mirror image and
            has the sign ``-``.
        NotImplementedError: If there is an orientation, e.g. ``T3_1+-``.

    Example:
        >>> theta("T3_1")
        Diagram named T3_1 a → V(b0 c0 d3), b → V(a0 d2 e3), c → X(a1 e2 e1 d0), d → X(c3 e0 b1 a2), e → X(d1 c2 c1 b2)
    """
    requested_name = name.strip()
    sign = requested_name[0] if requested_name[:1] in ("+", "-") else ""
    *parts, mirror, orientation = parse_name(clean_name(requested_name[len(sign):]))
    if parts[0] not in ("theta", "handcuff"):
        raise ValueError(f"A {parts[0]} was requested, but only theta curves and handcuffs are supported.")
    if orientation:
        raise NotImplementedError("Oriented theta curves not supported yet")
    if sign and mirror:
        raise ValueError("Use either a leading sign or '*', not both")

    base_name = _base_name(*parts)
    if base_name.lower() not in _theta_table:
        raise ValueError(f"Theta curve {name} not found in the theta table")
    entry = _theta_table[base_name.lower()]
    if sign == "-" and entry["symmetry"] != "chiral":
        raise ValueError(f"{base_name} is amphicheiral and has no distinct '-' mirror")

    k = entry["diagram"]
    k = canonical(mirror_diagram(k, inplace=False)) if mirror or sign == "-" else unfreeze(k, inplace=False)
    return _named(k, sign + base_name + ("*" if mirror else ""))


def _generator(
    prefix: str, crossings: int | Iterable[int] | None, mirror: bool, oriented: bool
) -> Iterator[PlanarDiagram]:
    """Iterate over the diagrams with the given prefix, "T" or "H"."""
    if oriented:
        raise NotImplementedError("Oriented theta curves and handcuffs are not supported yet")
    if crossings is not None:
        crossings = {crossings} if isinstance(crossings, int) else set(crossings)
        if any(n < 0 for n in crossings):
            raise ValueError("Spatial graphs with negative crossing numbers are not supported")

    for name in map(_public_name, _theta_table):
        if name[0] != prefix or (crossings is not None and _crossing_number(name) not in crossings):
            continue
        yield theta(("+" if mirror else "") + name)
        if mirror and _theta_table[name.lower()]["symmetry"] == "chiral":
            yield theta("-" + name)


def theta_generator(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> Iterator[PlanarDiagram]:
    """Iterate over the theta curves with the given number(s) of crossings, see :func:`thetas`."""
    yield from _generator("T", crossings, mirror, oriented)


def thetas(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> list[PlanarDiagram]:
    """Return the list of theta curves with the given number(s) of crossings.

    Args:
        crossings: Number(s) of crossings. If None, all theta curves from the table (up to 7 crossings) are returned.
        mirror: If True, include the mirror images of chiral theta curves. The names are then ``+T3_1`` and ``-T3_1``.
        oriented: Not implemented.

    Example:
        >>> [k.name for k in thetas([0, 3], mirror=True)]
        ['+T0_1', '+T3_1', '-T3_1']
    """
    return list(theta_generator(crossings, mirror, oriented))


def handcuff(name: str) -> PlanarDiagram:
    """Return the diagram of a handcuff with the given name, see :func:`theta`."""
    return theta(name)


def handcuff_generator(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> Iterator[PlanarDiagram]:
    """Iterate over the handcuffs with the given number(s) of crossings, see :func:`thetas`."""
    yield from _generator("H", crossings, mirror, oriented)


def handcuffs(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> list[PlanarDiagram]:
    """Return the list of handcuffs with the given number(s) of crossings, see :func:`thetas`."""
    return list(handcuff_generator(crossings, mirror, oriented))


def theta_and_handcuff_generator(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> Iterator[PlanarDiagram]:
    """Iterate over the theta curves and then the handcuffs, see :func:`thetas`."""
    if crossings is not None and not isinstance(crossings, int):
        crossings = set(crossings)  # used twice, and it can be an iterator
    yield from theta_generator(crossings, mirror, oriented)
    yield from handcuff_generator(crossings, mirror, oriented)


def thetas_and_handcuffs(
    crossings: int | Iterable[int] | None = None, mirror: bool = False, oriented: bool = False
) -> list[PlanarDiagram]:
    """Return the list of theta curves and handcuffs with the given number(s) of crossings, see :func:`thetas`."""
    return list(theta_and_handcuff_generator(crossings, mirror, oriented))


# Identification

def _plain_diagram(k: Diagram) -> PlanarDiagram:
    """Return an unoriented copy without attributes and bivalent vertices."""
    k = _without_attributes(unorient(k) if k.is_oriented() else k)
    remove_bivalent_vertices(k)
    return k


@cache
def _theta_diagram_index(number_of_crossings: int) -> dict[PlanarDiagram, tuple[str, bool]]:
    """Return the dictionary {canonical diagram: (table name, is mirror)}.

    Each diagram is also given as seen from the other side of the plane (:func:`flip`), which is the same spatial
    graph. The mirror image of an amphicheiral graph is the graph itself.
    """
    index: dict[PlanarDiagram, tuple[str, bool]] = {}
    for name in _theta_table:
        if _crossing_number(name) != number_of_crossings:
            continue
        entry = _theta_table[name]
        k = _plain_diagram(entry["diagram"])
        for variant, is_mirror in ((k, False), (mirror_diagram(k, inplace=False), entry["symmetry"] == "chiral")):
            for side in (variant, flip(variant, inplace=False)):
                index.setdefault(lock(canonical(side)), (name, is_mirror))
    return index


def _lookup_theta_diagram(k: PlanarDiagram) -> tuple[str, bool] | None:
    """Return (table name, is mirror) of a plain diagram, or None if it is not in the table."""
    return _theta_diagram_index(k.number_of_crossings).get(lock(canonical(k)))


def _yamada_of_mirror(polynomial: sp.Expr) -> sp.Expr:
    """Return the normalized Yamada polynomial of the mirror image."""
    from knotpy.invariants.yamada import yamada_mirror  # avoids a circular import

    return yamada_mirror(polynomial) if polynomial != 0 else polynomial


def theta_precomputed_yamada(k: str | Diagram) -> sp.Expr | None:
    """Return the normalized Yamada polynomial of a theta curve or handcuff from the table.

    Args:
        k: Name, e.g. ``T3_1`` or ``-T3_1``, or a diagram. A diagram is found by its canonical form (it is not
            simplified), its name is ignored.

    Returns:
        The polynomial, or None if the graph is not in the table.
    """
    if isinstance(k, str):
        try:
            k = theta(k)
        except (ValueError, NotImplementedError):
            return None
    if not (is_theta_curve(k) or is_handcuff(k)) or (found := _lookup_theta_diagram(_plain_diagram(k))) is None:
        return None
    name, is_mirror = found
    polynomial = _theta_precomputed_yamada[name]
    return _yamada_of_mirror(polynomial) if is_mirror else polynomial


def _theta_name(table_name: str, is_mirror: bool) -> str:
    """Return the name of a theta curve or handcuff, e.g. "-T3_1" for the mirror image of "t3_1"."""
    return ("-" if is_mirror else "") + _public_name(table_name)


def _theta_yamada_candidates(polynomial: sp.Expr, prefix: str, max_crossings: int) -> list[str]:
    """Return the names of theta curves ("T") or handcuffs ("H") with the given (non-zero) Yamada polynomial."""
    mirror_polynomial = _yamada_of_mirror(polynomial)
    result = []
    for name in _theta_table:
        if name[0].upper() == prefix and _crossing_number(name) <= max_crossings:
            if _theta_precomputed_yamada[name] == polynomial:
                result.append(_theta_name(name, False))
            elif _theta_precomputed_yamada[name] == mirror_polynomial:
                result.append(_theta_name(name, True))
    return result
