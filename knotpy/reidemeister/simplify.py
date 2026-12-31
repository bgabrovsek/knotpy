"""Simplification of diagrams by Reidemeister moves, and reduction of a list of diagrams to non-equivalent ones."""

from __future__ import annotations

__all__ = ["simplify_decreasing", "simplify", "simplify_non_increasing", "reduce_equivalent_diagrams"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Collection, Iterable, Iterator
from contextlib import contextmanager
from itertools import combinations

from knotpy._settings import settings
from knotpy.algorithms.attributes import clear_endpoint_attributes, clear_node_attributes
from knotpy.algorithms.canonical import canonical, canonical_generator
from knotpy.algorithms.symmetry import flip
from knotpy.classes.node import Crossing
from knotpy.classes.planardiagram import Diagram, DiagramCollection
from knotpy.notation.em import from_condensed_em_notation, to_condensed_em_notation
from knotpy.reidemeister.reidemeister import (
    detour_generator,
    flype_generator,
    r4_generator,
    r5_twist_generator,
    reidemeister_decreasing_moves_generator,
    reidemeister_preserving_moves_generator,
)
from knotpy.reidemeister.space import (
    _filter_minimal_diagrams,
    _simplify_greedy_decreasing,
    crossing_non_increasing_space,
    crossing_preserving_space,
)
from knotpy.utils.disjoint_union_set import DisjointSetUnion
from knotpy.utils.set_utils import LeveledSet

_MAX_EM_NODES = 52  # maximal number of nodes in the condensed EM notation


def simplify_decreasing(k: Diagram, inplace: bool = False) -> Diagram:
    """Make crossing-decreasing moves (R1, R2, R4, R5) until there are none left.

    The first move that is found is always made, so the result does not need to be a minimal diagram. Pass moves are
    also made if they are allowed in the settings (``settings.add_allowed_move("pass")``).

    Args:
        k: Diagram.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    return _simplify_greedy_decreasing(k, to_canonical=False, inplace=inplace)


def simplify_non_increasing(k: Diagram | DiagramCollection, greediness: int = 1) -> Diagram | DiagramCollection:
    """Simplify a diagram by crossing-preserving (R3, R4) and crossing-decreasing moves (R1, R2, R4, R5).

    Args:
        k: Diagram or a list, tuple or set of diagrams.
        greediness: How the space of diagrams is searched:

            - 0: Search the whole space. This is the slowest option.
            - 1: Continue only with the diagrams with the minimal number of nodes at each step.
            - 3: Return the first diagram with fewer nodes than ``k``.

    Returns:
        The minimal diagram, or a collection of minimal diagrams of the same type as ``k``.

    Raises:
        ValueError: If the greediness is not 0, 1 or 3.
    """
    if isinstance(k, (set, tuple, list)):
        return type(k)(simplify_non_increasing(diagram, greediness=greediness) for diagram in k)

    if greediness in (0, 1):
        diagrams = {k, flip(k)} if "FLIP" in settings.allowed_moves else k
        return min(crossing_non_increasing_space(diagrams, greediness=greediness))

    if greediness == 3:
        simplified = simplify_decreasing(k)
        if len(simplified) < len(k):
            return simplified

        start = canonical(simplified)
        ls = LeveledSet(start)
        while not ls.is_level_empty(-1):
            diagrams = reidemeister_preserving_moves_generator(ls.iter_level(-1))
            ls.new_level()
            for diagram in diagrams:
                simplify_decreasing(diagram, inplace=True)
                if len(diagram) < len(k):
                    return diagram
                ls.add(canonical(diagram))
        return start

    raise ValueError(f"Greediness must be 0, 1 or 3, got {greediness}.")


@contextmanager
def _allow_flypes(flype: bool) -> Iterator[None]:
    """Allow flypes in the settings and restore the settings at the end."""
    allowed_moves = list(settings.allowed_moves)
    if flype:
        settings.allowed_moves = {*allowed_moves, "FLYPE"}
    try:
        yield
    finally:
        settings.allowed_moves = allowed_moves


def _has_crossings(k: Diagram) -> bool:
    """Return True if the diagram has classical or virtual crossings."""
    return bool(k.number_of_crossings or k.number_of_virtual_crossings)


def _is_em_lossless(k: Diagram, depth: int) -> bool:
    """Return True if the diagram and all diagrams obtained from it can be stored in the condensed EM notation."""
    max_degree = max((k.degree(node) for node in k.nodes), default=0)
    return (
        not k.is_oriented()
        and not k.is_framed()
        and not settings.trace_moves
        and len(k) + depth * max(2, max_degree) <= _MAX_EM_NODES
        and all(isinstance(inst, Crossing) == (len(inst) == 4) and not inst.attr for inst in k.nodes.values())
        and not any(key != "name" for key in k.attr)
        and not any(ep.attr for ep in k.endpoints)
    )


def _leveled_set(diagrams: Iterable[Diagram], use_em: bool) -> LeveledSet:
    """Return a leveled set. To save memory, the diagrams can be stored in the condensed EM notation."""
    if use_em:
        return LeveledSet(diagrams, to_string=to_condensed_em_notation, from_string=from_condensed_em_notation)
    return LeveledSet(diagrams)


def _starting_diagrams(*diagrams: Diagram) -> set[Diagram]:
    """Return the canonical forms of the diagrams, and also of the flipped diagrams if flips are allowed."""
    starting = {canonical(k) for k in diagrams}
    if "FLIP" in settings.allowed_moves:
        starting |= {canonical(flip(k)) for k in starting}
    return starting


def _add_simplified_detours(ls: LeveledSet, levels: Iterable[int]) -> int:
    """Make crossing-increasing moves on the given levels and add the new diagrams and their simplifications.

    The new diagrams are simplified by crossing-preserving moves, followed by crossing-decreasing moves.

    Args:
        ls: Leveled set of diagrams in canonical form.
        levels: Levels with the diagrams to start with.

    Returns:
        The level with the diagrams obtained by crossing-increasing moves.
    """
    diagrams = [k for level in levels for k in ls.iter_level(level)]
    ls.new_level(canonical_generator(detour_generator(diagrams)))
    ls.extend(canonical_generator(r5_twist_generator(diagrams)))
    ls.extend(canonical_generator(r4_generator(diagrams, change="nonincrease")))  # the others are detour moves
    detour_level = ls.number_of_levels() - 1

    ls.new_level(crossing_preserving_space(ls.iter_level(-1), assume_canonical=True))
    ls.remove_empty_levels()
    while not ls.is_level_empty(-1):
        ls.new_level(canonical_generator(reidemeister_decreasing_moves_generator(ls.iter_level(-1))))
    ls.remove_empty_levels()
    return detour_level


def _add_flypes(ls: LeveledSet, flyped: set[Diagram]) -> None:
    """Make flypes on the diagrams with the minimal number of nodes, as long as new diagrams are found.

    Args:
        ls: Leveled set of diagrams in canonical form.
        flyped: Diagrams on which the flypes were already made. The set is updated.
    """
    while minimal := _filter_minimal_diagrams(set(ls)) - flyped:
        flyped |= minimal
        ls.new_level(crossing_non_increasing_space(flype_generator(minimal), greediness=0))
        ls.remove_empty_levels()


def _search(starting: set[Diagram], depth: int, flype: bool, use_em: bool) -> Iterator[LeveledSet]:
    """Search the space of the starting diagrams and yield the leveled set of all diagrams found so far.

    It is yielded first after the crossing-preserving and crossing-decreasing moves and then after each of the ``depth``
    steps with crossing-increasing moves.
    """
    ls = _leveled_set(crossing_non_increasing_space(starting, greediness=0, assume_canonical=True), use_em)
    flyped = set()
    if flype:
        _add_flypes(ls, flyped)
    yield ls

    levels = list(range(ls.number_of_levels()))  # levels for the crossing-increasing moves
    visited_levels = set()
    for _ in range(depth):
        visited_levels.update(levels)
        last_level = ls.number_of_levels() - 1
        levels = [_add_simplified_detours(ls, levels)]
        if levels[0] >= ls.number_of_levels():  # no new diagrams were found
            levels = []
        if last_level not in visited_levels:
            levels.append(last_level)
        if flype:
            _add_flypes(ls, flyped)
        yield ls


def simplify(
    k: Diagram | DiagramCollection, depth: int = 1, flype: bool = False, keep_attributes: bool = True
) -> Diagram | list[Diagram]:
    """Simplify a diagram and return the minimal diagram that is found, in canonical form.

    First, the space of all diagrams obtained by crossing-preserving and crossing-decreasing moves is computed. Then,
    ``depth`` times, crossing-increasing moves are made (detour moves and R5 twists) and the new diagrams are simplified
    again. The search ends when a diagram without crossings is found.

    Args:
        k: Diagram or a collection of diagrams.
        depth: Number of steps with crossing-increasing moves. The time grows very fast with the depth.
        flype: If True, make also flypes.
        keep_attributes: If False, the attributes of nodes and endpoints (e.g. color) are ignored and removed.

    Returns:
        Simplified diagram, or a list of simplified diagrams if ``k`` is a collection.

    Example:
        >>> import knotpy as kp
        >>> k = kp.from_pd_notation("[8,10,7,1],[7,2,6,1],[5,3,6,2],[4,9,5,10],[4,8,3,9]")
        >>> kp.simplify(k)
        Diagram a → V(a1 a0)
    """
    if isinstance(k, (set, list, tuple)):
        return [simplify(diagram, depth, flype=flype, keep_attributes=keep_attributes) for diagram in k]

    if not keep_attributes:
        k = k.copy()
        clear_node_attributes(k)
        clear_endpoint_attributes(k)

    simplified = starting = _starting_diagrams(k, simplify_decreasing(k))
    if all(map(_has_crossings, starting)):
        with _allow_flypes(flype):
            for ls in _search(starting, depth, flype, use_em=_is_em_lossless(k, depth)):
                simplified = list(ls)
                if not all(map(_has_crossings, simplified)):
                    break
    simplified = min(simplified)

    if k.name:
        simplified.name = k.name
    return simplified


def reduce_equivalent_diagrams(
    diagrams: Collection[Diagram], depth: int = 1, flype: bool = False
) -> dict[Diagram, set[Diagram]]:
    """Group the diagrams that are found to be equivalent by Reidemeister moves.

    The space of each diagram is searched as in :func:`simplify`. Two diagrams are equivalent if their spaces have a
    common diagram. Diagrams in different groups can still be equivalent, if the depth is too small.

    Args:
        diagrams: Collection of diagrams of the same type.
        depth: Number of steps with crossing-increasing moves. The time grows very fast with the depth.
        flype: If True, make also flypes.

    Returns:
        Dictionary {minimal diagram of a group: set of the other diagrams of the group}.

    Example:
        >>> import knotpy as kp
        >>> k = kp.knot("3_1")
        >>> kink = kp.reidemeister_1_add_kink(k, (("a", 0), 1))
        >>> kp.reduce_equivalent_diagrams([k, kink, kp.knot("4_1")]) == {k: {kink}, kp.knot("4_1"): set()}
        True
    """
    # TODO: join the leveled sets of equivalent diagrams, this could speed up the computation for many diagrams.
    diagrams = list(dict.fromkeys(diagrams))
    dsu = DisjointSetUnion(range(len(diagrams)))
    use_em = all(_is_em_lossless(k, depth) for k in diagrams)

    with _allow_flypes(flype):
        searches = [_search(_starting_diagrams(k), depth, flype, use_em) for k in diagrams]
        for leveled_sets in zip(*searches):  # one step of the search for all diagrams
            for i, j in combinations(range(len(diagrams)), 2):
                if not dsu.connected(i, j) and not leveled_sets[i].isdisjoint(leveled_sets[j]):
                    dsu.union(i, j)
            if len(dsu) == 1:
                break

    groups = [[diagrams[i] for i in group] for group in dsu]
    return {(minimal := min(group)): {k for k in group if k is not minimal} for group in groups}
