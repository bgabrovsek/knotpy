"""Reidemeister spaces.

A Reidemeister space is the set of all diagrams that can be obtained by given types of Reidemeister moves, e.g. the
crossing-preserving space contains the diagrams obtained by any number of R3 moves and crossing-preserving R4 moves.
All diagrams in a space are in canonical form. Pass moves are also used if they are allowed in the settings.

The functions accept a diagram or a collection of diagrams. If the diagrams are already in canonical form, use
``assume_canonical=True``, which is faster.
"""

from __future__ import annotations

__all__ = [
    "crossing_decreasing_space",
    "crossing_preserving_space",
    "detour_space",
    "crossing_non_increasing_space",
    "all_reidemeister_moves_space",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterable

from knotpy.algorithms.canonical import canonical, canonical_generator
from knotpy.classes.planardiagram import Diagram, DiagramCollection, PlanarDiagram
from knotpy.reidemeister.pass_move import choose_pass_move, pass_move
from knotpy.reidemeister.reidemeister import (
    detour_generator,
    reidemeister_decreasing_moves_generator,
    reidemeister_moves_generator,
    reidemeister_preserving_moves_generator,
)
from knotpy.reidemeister.reidemeister_1 import choose_reidemeister_1_remove_kink, reidemeister_1_remove_kink
from knotpy.reidemeister.reidemeister_2 import choose_reidemeister_2_unpoke, reidemeister_2_unpoke
from knotpy.reidemeister.reidemeister_4 import choose_reidemeister_4_slide, reidemeister_4_slide
from knotpy.reidemeister.reidemeister_5 import choose_reidemeister_5_untwist, reidemeister_5_untwist
from knotpy.utils.set_utils import LeveledSet


def _as_set(diagrams: Diagram | Iterable[Diagram], assume_canonical: bool) -> set[Diagram]:
    """Return the set of diagrams in canonical form."""
    if isinstance(diagrams, PlanarDiagram):
        diagrams = (diagrams,)
    return set(diagrams) if assume_canonical else set(canonical_generator(diagrams))


def _filter_minimal_diagrams(diagrams: set[Diagram]) -> set[Diagram]:
    """Return the diagrams with the minimal number of nodes."""
    minimum = min((len(k) for k in diagrams), default=0)
    return {k for k in diagrams if len(k) == minimum}


def _simplify_greedy_decreasing(
    k: Diagram | DiagramCollection, to_canonical: bool, inplace: bool = False
) -> Diagram | DiagramCollection:
    """Make crossing-decreasing moves until there are none left. The first move that is found is always made.

    Args:
        k: Diagram or a list, tuple or set of diagrams.
        to_canonical: If True, put the result into canonical form.
        inplace: If True, change the diagram(s).
    """
    if isinstance(k, (set, list, tuple)):
        return type(k)(_simplify_greedy_decreasing(diagram, to_canonical, inplace) for diagram in k)

    if not inplace:
        k = k.copy()

    while True:
        if face := choose_reidemeister_2_unpoke(k):
            reidemeister_2_unpoke(k, face, inplace=True)
        elif ep := choose_reidemeister_1_remove_kink(k):
            reidemeister_1_remove_kink(k, ep, inplace=True)
        elif face := choose_reidemeister_5_untwist(k):
            reidemeister_5_untwist(k, face, inplace=True)
        elif location := choose_reidemeister_4_slide(k, change="decrease"):
            reidemeister_4_slide(k, location, inplace=True)
        elif location := choose_pass_move(k, change="decrease"):
            pass_move(k, location, inplace=True)
        else:
            break

    return canonical(k) if to_canonical else k


def crossing_decreasing_space(diagrams: Diagram | Iterable[Diagram], assume_canonical: bool = False) -> set[Diagram]:
    """Return all diagrams obtained by any number of crossing-decreasing moves, including the given diagrams."""
    ls = LeveledSet(_as_set(diagrams, assume_canonical))
    while not ls.is_level_empty(-1):
        ls.new_level(canonical_generator(reidemeister_decreasing_moves_generator(ls.iter_level(-1))))
    return set(ls)


def crossing_preserving_space(
    diagrams: Diagram | Iterable[Diagram], assume_canonical: bool = False, depth: int | None = None
) -> set[Diagram]:
    """Return all diagrams obtained by crossing-preserving moves (R3 and R4), including the given diagrams.

    Args:
        diagrams: Diagram or a collection of diagrams.
        assume_canonical: Are the diagrams already in canonical form?
        depth: Maximal number of moves. If None, the number of moves is not limited.
    """
    ls = LeveledSet(_as_set(diagrams, assume_canonical))
    while not ls.is_level_empty(-1) and (depth is None or ls.number_of_levels() <= depth):
        ls.new_level(canonical_generator(reidemeister_preserving_moves_generator(ls.iter_level(-1))))
    return set(ls)


def detour_space(diagrams: Diagram | Iterable[Diagram], assume_canonical: bool = False) -> set[Diagram]:
    """Return all diagrams obtained by one detour move, see :func:`find_detour_moves`."""
    return set(canonical_generator(detour_generator(_as_set(diagrams, assume_canonical))))


def crossing_non_increasing_space(
    diagrams: Diagram | Iterable[Diagram], greediness: int = 0, assume_canonical: bool = False
) -> set[Diagram]:
    """Return the diagrams obtained by crossing-preserving and crossing-decreasing moves.

    Args:
        diagrams: Diagram or a collection of diagrams.
        greediness: If 0, return the whole space. If 1, continue only with the diagrams with the minimal number of
            nodes at each step and return the minimal diagrams. This is faster.
        assume_canonical: Are the diagrams already in canonical form?

    Raises:
        ValueError: If the greediness is not 0 or 1.
    """
    if greediness not in (0, 1):
        raise ValueError("Greediness must be 0 or 1.")
    diagrams = _as_set(diagrams, assume_canonical)

    if greediness == 0:
        ls = LeveledSet(crossing_preserving_space(diagrams, assume_canonical=True))
        while not ls.is_level_empty(-1):
            ls.new_level(crossing_decreasing_space(ls.iter_level(-1), assume_canonical=True))
            if not ls.is_level_empty(-1):
                ls.new_level(crossing_preserving_space(ls.iter_level(-1), assume_canonical=True))
        return set(ls)

    ls = LeveledSet(_filter_minimal_diagrams(diagrams))
    while not ls.is_level_empty(-1):
        diagrams = crossing_preserving_space(ls.iter_level(-1), assume_canonical=True)
        ls.new_level(_filter_minimal_diagrams(_simplify_greedy_decreasing(diagrams, to_canonical=True)))
    return _filter_minimal_diagrams(set(ls))


def all_reidemeister_moves_space(
    diagrams: Diagram | Iterable[Diagram], depth: int = 1, assume_canonical: bool = False
) -> set[Diagram]:
    """Return all diagrams obtained by at most ``depth`` Reidemeister moves, including the given diagrams."""
    ls = LeveledSet(_as_set(diagrams, assume_canonical))
    for _ in range(depth):
        ls.new_level(canonical_generator(reidemeister_moves_generator(ls.iter_level(-1))))
    return set(ls)
