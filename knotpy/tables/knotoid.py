"""Table of prime spherical knotoids with up to 7 crossings and their polynomial invariants.

The table is from [B. Gabrovšek, P. Cavicchioli, A table of knotoids in S^2 up to seven crossings, arXiv:2603.06335]. Many
names of knotoids with 6 or 7 crossings are different from the names in the first version (2603.06335v1).

The knotoids are not oriented. Of a knotoid K, its mirror image, and its rotation rot(K), i.e. the diagram as seen from
the other side (:func:`flip`), only one is in the table. The mirror image of ``K2_1`` is ``K2_1*``. The rotation can be a
different knotoid, but it has the same invariants.

By default, :func:`simplify` also uses the move R4, which moves an endpoint over or under an arc and unknots every
knotoid. Use ``settings.allowed_moves = "r1,r2,r3"`` for knotoids.
"""

from __future__ import annotations

__all__ = ["knotoid", "knotoids", "knotoids_generator", "knotoid_precomputed_invariants"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import re
from collections.abc import Callable, Iterable, Iterator
from functools import cache
from pathlib import Path

import sympy as sp

from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.topology import is_knotoid, path_from_endpoint
from knotpy.classes.freezing import lock
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.invariants._symbols import _A
from knotpy.tables._utils import _diagram_from_entry, _find_in_table, _index_up_to_symmetry, _selected_crossings
from knotpy.tables.invariant_reader import _eval_diagram_symmetry_dict, _eval_poly, _lazy_table
from knotpy.tables.theta import _plain_diagram, _yamada_of_mirror

_DATA_DIR = Path(__file__).parent / "data"
_KNOTOID_TABLE_CROSSINGS = range(8)


def _eval_invariants(row: dict[str, str]) -> dict[str, sp.Expr]:
    """Return the polynomials from a row of the table."""
    return {name: _eval_poly(value) for name, value in row.items()}


# {name: {"diagram": diagram, "symmetry": "chiral" or "amphicheiral"}}
_knotoid_table = _lazy_table(_DATA_DIR / "knotoids.csv.gz", _eval_diagram_symmetry_dict)
# {name: {name of the invariant: polynomial}}
_knotoid_precomputed_invariants = _lazy_table(_DATA_DIR / "knotoids_invariants.csv.gz", _eval_invariants)


def _parse_knotoid_name(name: str) -> tuple[str, bool]:
    """Return (table name, is mirror).

    Raises:
        ValueError: If the name is not valid or is not in the table.
    """
    match = re.fullmatch(r"[Kk]?(\d+_\d+)(\*?)", name.strip())
    if match is None:
        raise ValueError(f"Invalid name of a knotoid: {name}")
    base_name = "K" + match.group(1)
    if base_name not in _knotoid_table:
        raise ValueError(f"Knotoid {name} not found in the table")
    return base_name, bool(match.group(2))


def _crossing_number(table_name: str) -> int:
    """Return the number of crossings from the name."""
    return int(table_name[1:table_name.index("_")])


def knotoid(name: str) -> PlanarDiagram:
    """Return the diagram of a knotoid with the given name.

    Args:
        name: Name, e.g. ``K2_1`` or ``2_1``, or ``K2_1*`` for the mirror image.

    Raises:
        ValueError: If the name is not valid or is not in the table.

    Example:
        >>> knotoid("K2_1")
        Diagram named K2_1 a → V(b0), b → X(a0 c0 c3 c1), c → X(b1 b3 d0 b2), d → V(c2)
    """
    base_name, mirror = _parse_knotoid_name(name)
    return _diagram_from_entry(_knotoid_table[base_name], base_name + ("*" if mirror else ""), mirror)


def knotoids_generator(crossings: int | Iterable[int] | None = None, mirror: bool = False) -> Iterator[PlanarDiagram]:
    """Iterate over the knotoids with the given number(s) of crossings, see :func:`knotoids`."""
    crossings = set(_selected_crossings(crossings, _KNOTOID_TABLE_CROSSINGS, "knotoids"))
    for name in _knotoid_table:
        if _crossing_number(name) in crossings:
            yield knotoid(name)
            if mirror and _knotoid_table[name]["symmetry"] == "chiral":
                yield knotoid(name + "*")


def knotoids(crossings: int | Iterable[int] | None = None, mirror: bool = False) -> list[PlanarDiagram]:
    """Return the list of prime spherical knotoids with the given number(s) of crossings.

    Args:
        crossings: Number(s) of crossings. If None, all knotoids from the table (up to 7 crossings) are returned.
        mirror: If True, include the mirror images of chiral knotoids. The rotations are not included.

    Raises:
        ValueError: If a number of crossings is negative or larger than 7.

    Example:
        >>> [k.name for k in knotoids([0, 2], mirror=True)]
        ['K0_1', 'K2_1', 'K2_1*']
    """
    return list(knotoids_generator(crossings, mirror))


@cache
def _knotoid_diagram_index(number_of_crossings: int) -> dict[Diagram, tuple[str, bool]]:
    """Return the dictionary {canonical diagram: (table name, is mirror)}."""
    return _index_up_to_symmetry(
        (name, _knotoid_table[name]) for name in _knotoid_table if _crossing_number(name) == number_of_crossings
    )


def _lookup_knotoid_diagram(k: PlanarDiagram) -> tuple[str, bool] | None:
    """Return (table name, is mirror) of a plain diagram, or None if it is not in the table."""
    return _knotoid_diagram_index(len(k.crossings)).get(lock(canonical(k)))


def _bracket_of_mirror(polynomial: sp.Expr) -> sp.Expr:
    """Return the bracket of the mirror image, normalized by a power of -A^3 so that the lowest exponent is 0, 1, or 2."""
    polynomial = sp.expand(polynomial.subs(_A, 1 / _A))
    lowest_exponent = min(term.as_coeff_exponent(_A)[1] for term in sp.Add.make_args(polynomial))
    return sp.expand(polynomial * (-_A ** 3) ** -(lowest_exponent // 3))


_INVARIANT_OF_MIRROR: dict[str, Callable[[sp.Expr], sp.Expr]] = {
    "kauffman_bracket": _bracket_of_mirror,
    "arrow": lambda polynomial: sp.expand(polynomial.subs(_A, 1 / _A)),
    "affine_index": lambda polynomial: sp.expand(-polynomial),
    "mock_alexander": lambda polynomial: sp.expand(polynomial.subs(sp.Symbol("w"), 1 / sp.Symbol("w"))),
    "yamada": _yamada_of_mirror,
}


def knotoid_precomputed_invariants(k: str | Diagram) -> dict[str, sp.Expr] | None:
    """Return the invariants of a knotoid from the table.

    The invariants are

    - ``kauffman_bracket``: Kauffman bracket polynomial, multiplied by the power of -A^3 for which the lowest exponent is
      0, 1, or 2 (see :func:`kauffman_bracket_skein_module`),
    - ``arrow``: :func:`arrow_polynomial`,
    - ``affine_index``: :func:`affine_index_polynomial`,
    - ``mock_alexander``: :func:`mock_alexander_polynomial`,
    - ``yamada``: normalized Yamada polynomial of the theta curve ``closure(k, over=True, under=True)``.

    Args:
        k: Name, e.g. ``K2_1`` or ``K2_1*``, or a diagram. A diagram is found by its canonical form (it is not
            simplified), its name, orientation, and colors are ignored.

    Returns:
        Dictionary {name of the invariant: polynomial}, or None if the knotoid is not in the table.

    Example:
        >>> knotoid_precomputed_invariants("K2_1")["kauffman_bracket"]
        A**8 + A**6 - A**2
    """
    if isinstance(k, str):
        try:
            found = _parse_knotoid_name(k)
        except ValueError:
            return None
    else:
        found = _lookup_knotoid_diagram(_plain_diagram(k))
        if found is None:
            return None
    name, is_mirror = found
    invariants = dict(_knotoid_precomputed_invariants[name])
    if is_mirror:
        invariants = {key: _INVARIANT_OF_MIRROR[key](polynomial) for key, polynomial in invariants.items()}
    return invariants


# Identification

def _compute_invariant(k: PlanarDiagram, name: str) -> sp.Expr:
    """Return an invariant of a knotoid, except the Yamada polynomial, see :func:`knotoid_precomputed_invariants`."""
    # the imports are here to avoid a circular import
    from knotpy import invariants

    if name == "kauffman_bracket":
        return sum(coefficient for coefficient, _ in invariants.kauffman_bracket_skein_module(k, normalize=True))
    return getattr(invariants, name + "_polynomial")(k)


def _identify_knotoid(k: Diagram) -> str | list[str] | None:
    """Return the name(s) of a knotoid, up to rotation. The orientation and the attributes are ignored.

    The moves in the settings should not have R4. The diagram is first searched in the table, and then by the
    invariants, except the Yamada polynomial, which can take minutes. Such a name is not a proof, since a knotoid that is not in the table can have the same invariants.
    """
    k = _plain_diagram(k)
    if not is_knotoid(k):
        return None
    leaf = next(iter(k.vertices))
    if len(path_from_endpoint(k, next(iter(k.endpoints[leaf])))) != len(k.endpoints):
        return None  # there are closed components

    def lookup(diagram: PlanarDiagram) -> str | None:
        found = _lookup_knotoid_diagram(diagram)
        return None if found is None else found[0] + ("*" if found[1] else "")

    name, k = _find_in_table(k, lookup)
    if name is not None:
        return name

    candidates = [
        (name, is_mirror) for name in _knotoid_table if _crossing_number(name) <= len(k.crossings)
        for is_mirror in ((False, True) if _knotoid_table[name]["symmetry"] == "chiral" else (False,))
    ]
    for invariant in ("affine_index", "kauffman_bracket", "arrow", "mock_alexander"):
        if not candidates:
            return None
        value = sp.expand(_compute_invariant(k, invariant))
        values = {False: value, True: sp.expand(_INVARIANT_OF_MIRROR[invariant](value))}  # K* = L if and only if K = L*
        candidates = [
            (name, is_mirror) for name, is_mirror in candidates
            if sp.expand(_knotoid_precomputed_invariants[name][invariant]) == values[is_mirror]
        ]
    names = [name + ("*" if is_mirror else "") for name, is_mirror in candidates]
    if not names:
        return None
    return names[0] if len(names) == 1 else names
