"""Common parts of the Reidemeister moves."""

from __future__ import annotations

import random as _random
import warnings
from collections.abc import Callable, Hashable, Iterable
from typing import Any

from knotpy._settings import settings
from knotpy.algorithms.disjoint_union import add_unknot
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import VirtualCrossing
from knotpy.classes.planardiagram import Diagram


def _choose(locations: Iterable, random: bool) -> Any | None:
    """Return the first or a random location, or None if there are no locations."""
    if random:
        locations = tuple(locations)
        return _random.choice(locations) if locations else None
    return next(iter(locations), None)


def _prepare(k: Diagram, move: str, inplace: bool) -> Diagram:
    """Return the diagram on which a move is made, i.e. ``k`` or its copy. Warn if the move is not allowed."""
    if move not in settings.allowed_moves:
        warnings.warn(f"The move {move} is made, although it is disabled in the KnotPy settings.", stacklevel=3)
    return k if inplace else k.copy()


def _trace(k: Diagram, move: str) -> None:
    """Add the move to the attribute ``_sequence`` of the diagram, if tracing is enabled in the settings."""
    if settings.trace_moves:
        k.attr["_sequence"] = k.attr.get("_sequence", "") + move


def _is_virtual(k: Diagram, node: Hashable) -> bool:
    """Return True if the node is a virtual crossing."""
    return isinstance(k.nodes[node], VirtualCrossing)


def _insert_crossing(k: Diagram, endpoint: Endpoint | tuple[Hashable, int], crossing: Hashable, position: int) -> None:
    """Lead the arc at an endpoint through an existing crossing.

    The endpoint becomes adjacent to the given position (modulo 4) of the crossing, its twin to the opposite position.
    """
    ep = k.endpoint_from_pair(endpoint)
    twin = k.twin(ep)
    k.set_arc((ep, type(twin)(crossing, position % 4, **twin.attr)))
    k.set_arc((twin, type(ep)(crossing, (position + 2) % 4, **ep.attr)))


def _remove_crossing(k: Diagram, crossing: Hashable) -> None:
    """Remove a crossing and join the opposite endpoints. If this closes a strand, it becomes a disjoint unknot."""
    for position in (0, 1):
        ep1, ep2 = k.nodes[crossing][position], k.nodes[crossing][position + 2]
        if ep1.node == crossing and ep1.position == position + 2:
            add_unknot(k, attr=ep1.attr)
        else:
            k.set_arc((ep1, ep2))
    k.remove_node(crossing, remove_incident_endpoints=False)


# conditions for the number of crossings added by a move
_CHANGES = {
    "any": lambda n: True,
    "increase": lambda n: n > 0,
    "decrease": lambda n: n < 0,
    "reduce": lambda n: n < 0,
    "preserve": lambda n: n == 0,
    "constant": lambda n: n == 0,
    "nonincrease": lambda n: n <= 0,
    "nondecrease": lambda n: n >= 0,
}


def _is_allowed_change(change: str | None) -> Callable[[int], bool]:
    """Return the condition for the number of added crossings, e.g. for "decrease" (or "decreasing").

    Raises:
        ValueError: If ``change`` is not one of the options.
    """
    change = (change or "any").lower().strip()
    if change.endswith("ing"):
        change = change[:-3] + "e"
    if change not in _CHANGES:
        raise ValueError(f"Unknown change {change!r}, it must be one of {', '.join(_CHANGES)}.")
    return _CHANGES[change]
