"""Generators of all Reidemeister moves and random moves.

The generators accept a diagram or a collection of diagrams and yield a new diagram for each move. Only the moves
from ``settings.allowed_moves`` are made.
"""

from __future__ import annotations

__all__ = [
    "r1_remove_kink_generator",
    "r1_add_kink_generator",
    "r2_unpoke_generator",
    "r2_poke_generator",
    "r3_generator",
    "r4_generator",
    "r5_untwist_generator",
    "r5_twist_generator",
    "detour_generator",
    "flype_generator",
    "pass_move_generator",
    "reidemeister_moves_generator",
    "reidemeister_decreasing_moves_generator",
    "reidemeister_increasing_moves_generator",
    "reidemeister_preserving_moves_generator",
    "all_reidemeister_moves",
    "random_reidemeister_move",
    "randomize_diagram",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Callable, Iterable, Iterator
from random import shuffle

from knotpy._settings import settings
from knotpy.classes.planardiagram import Diagram, PlanarDiagram
from knotpy.reidemeister.detour import detour_move, find_detour_moves
from knotpy.reidemeister.flype import find_flypes, flype
from knotpy.reidemeister.pass_move import find_pass_moves, pass_move
from knotpy.reidemeister.reidemeister_1 import (
    choose_reidemeister_1_add_kink,
    choose_reidemeister_1_remove_kink,
    find_reidemeister_1_add_kink,
    find_reidemeister_1_remove_kink,
    reidemeister_1_add_kink,
    reidemeister_1_remove_kink,
)
from knotpy.reidemeister.reidemeister_2 import (
    choose_reidemeister_2_poke,
    choose_reidemeister_2_unpoke,
    find_reidemeister_2_poke,
    find_reidemeister_2_unpoke,
    reidemeister_2_poke,
    reidemeister_2_unpoke,
)
from knotpy.reidemeister.reidemeister_3 import (
    choose_reidemeister_3_triangle,
    find_reidemeister_3_triangle,
    reidemeister_3,
)
from knotpy.reidemeister.reidemeister_4 import (
    choose_reidemeister_4_slide,
    find_reidemeister_4_slide,
    reidemeister_4_slide,
)
from knotpy.reidemeister.reidemeister_5 import (
    choose_reidemeister_5_twist,
    choose_reidemeister_5_untwist,
    find_reidemeister_5_twists,
    find_reidemeister_5_untwists,
    reidemeister_5_twist,
    reidemeister_5_untwist,
)
from knotpy.utils.set_utils import LeveledSet

Diagrams = Diagram | Iterable[Diagram]


def _as_iterable(diagrams: Diagrams) -> Iterable[Diagram]:
    """Return a single diagram as a tuple."""
    return (diagrams,) if isinstance(diagrams, PlanarDiagram) else diagrams


def _moves(diagrams: Diagrams, find: Callable, move: Callable, **find_options) -> Iterator[Diagram]:
    """Yield the diagrams obtained by making the move at all locations given by ``find``."""
    for k in _as_iterable(diagrams):
        for location in find(k, **find_options):
            yield move(k, location, inplace=False)


def r1_remove_kink_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by removing a kink."""
    return _moves(diagrams, find_reidemeister_1_remove_kink, reidemeister_1_remove_kink)


def r1_add_kink_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by adding a kink."""
    return _moves(diagrams, find_reidemeister_1_add_kink, reidemeister_1_add_kink)


def r2_unpoke_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by an R2 unpoke."""
    return _moves(diagrams, find_reidemeister_2_unpoke, reidemeister_2_unpoke)


def r2_poke_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by an R2 poke."""
    return _moves(diagrams, find_reidemeister_2_poke, reidemeister_2_poke)


def r3_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by an R3 move."""
    return _moves(diagrams, find_reidemeister_3_triangle, reidemeister_3)


def r4_generator(diagrams: Diagrams, change: str = "any") -> Iterator[Diagram]:
    """Yield all diagrams obtained by an R4 slide. For ``change``, see :func:`find_reidemeister_4_slide`."""
    return _moves(diagrams, find_reidemeister_4_slide, reidemeister_4_slide, change=change)


def r5_untwist_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by an R5 untwist."""
    return _moves(diagrams, find_reidemeister_5_untwists, reidemeister_5_untwist)


def r5_twist_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by an R5 twist."""
    return _moves(diagrams, find_reidemeister_5_twists, reidemeister_5_twist)


def detour_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by a detour move, see :func:`find_detour_moves`."""
    return _moves(diagrams, find_detour_moves, detour_move)


def flype_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by a flype."""
    return _moves(diagrams, find_flypes, flype)


def pass_move_generator(diagrams: Diagrams, change: str = "decrease") -> Iterator[Diagram]:
    """Yield all diagrams obtained by a pass move. For ``change``, see :func:`find_pass_moves`."""
    return _moves(diagrams, find_pass_moves, pass_move, change=change)


def reidemeister_moves_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by one Reidemeister move (flypes and pass moves are not included)."""
    for k in _as_iterable(diagrams):
        yield from r1_remove_kink_generator(k)
        yield from r1_add_kink_generator(k)
        yield from r2_unpoke_generator(k)
        yield from r2_poke_generator(k)
        yield from r3_generator(k)
        yield from r4_generator(k)
        yield from r5_untwist_generator(k)
        yield from r5_twist_generator(k)


def reidemeister_decreasing_moves_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by one Reidemeister move that decreases the number of crossings.

    Pass moves are included if they are allowed in the settings.
    """
    for k in _as_iterable(diagrams):
        yield from r1_remove_kink_generator(k)
        yield from r2_unpoke_generator(k)
        yield from r4_generator(k, change="decrease")
        yield from r5_untwist_generator(k)
        yield from pass_move_generator(k, change="decrease")


def reidemeister_increasing_moves_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by one Reidemeister move that increases the number of crossings."""
    for k in _as_iterable(diagrams):
        yield from r1_add_kink_generator(k)
        yield from r2_poke_generator(k)
        yield from r4_generator(k, change="increase")
        yield from r5_twist_generator(k)


def reidemeister_preserving_moves_generator(diagrams: Diagrams) -> Iterator[Diagram]:
    """Yield all diagrams obtained by one Reidemeister move that preserves the number of crossings (R3 or R4).

    Pass moves are included if they are allowed in the settings.
    """
    for k in _as_iterable(diagrams):
        yield from r3_generator(k)
        yield from r4_generator(k, change="preserve")
        yield from pass_move_generator(k, change="preserve")


def all_reidemeister_moves(diagrams: Diagrams, depth: int = 1) -> set[Diagram]:
    """Return the set of given diagrams and all diagrams obtained by at most ``depth`` Reidemeister moves.

    The diagrams are not put into canonical form, see also :func:`all_reidemeister_moves_space`.
    """
    ls = LeveledSet(_as_iterable(diagrams))
    for _ in range(depth):
        ls.new_level(reidemeister_moves_generator(ls.iter_level(-1)))
    return set(ls)


# move: list of (choose function, move function) that decrease or preserve and that increase the number of crossings
_RANDOM_MOVES = {
    "R1": (
        [(choose_reidemeister_1_remove_kink, reidemeister_1_remove_kink)],
        [(choose_reidemeister_1_add_kink, reidemeister_1_add_kink)],
    ),
    "R2": (
        [(choose_reidemeister_2_unpoke, reidemeister_2_unpoke)],
        [(choose_reidemeister_2_poke, reidemeister_2_poke)],
    ),
    "R3": ([(choose_reidemeister_3_triangle, reidemeister_3)], []),
    "R4": ([(choose_reidemeister_4_slide, reidemeister_4_slide)], []),
    "R5": (
        [(choose_reidemeister_5_untwist, reidemeister_5_untwist)],
        [(choose_reidemeister_5_twist, reidemeister_5_twist)],
    ),
}


def random_reidemeister_move(k: Diagram, allow_increase: bool = True, inplace: bool = False) -> Diagram | None:
    """Make a random Reidemeister move. Return None if there are no moves.

    The type of the move is chosen first (e.g. R2 poke), then the location.

    Args:
        k: Diagram.
        allow_increase: If False, the number of crossings does not increase.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    moves = []
    for name, (non_increasing, increasing) in _RANDOM_MOVES.items():
        if name in settings.allowed_moves:
            moves += non_increasing + increasing if allow_increase else non_increasing
    shuffle(moves)

    for choose, move in moves:
        options = {}
        if move is reidemeister_4_slide and not allow_increase:
            options["change"] = "nonincrease"
        if location := choose(k, random=True, **options):
            return move(k, location, inplace=inplace)
    return None


def randomize_diagram(k: Diagram, number_of_moves: int = 5, max_crossings_increase: int = 2) -> Diagram:
    """Return a diagram obtained by random Reidemeister moves.

    Args:
        k: Diagram.
        number_of_moves: Number of moves.
        max_crossings_increase: Moves that add crossings are made only while fewer than this many crossings have been
            added, so there can be one crossing more at the end (an R2 poke adds two), or more after an R4 slide.
    """
    max_nodes = len(k) + max_crossings_increase
    k = k.copy()
    for _ in range(number_of_moves):
        random_reidemeister_move(k, allow_increase=len(k) < max_nodes, inplace=True)
    return k
