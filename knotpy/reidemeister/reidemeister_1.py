"""Reidemeister move 1 (R1): add or remove a kink.

The crossing of the kink can also be virtual.
"""

from __future__ import annotations

__all__ = [
    "find_reidemeister_1_remove_kink",
    "find_reidemeister_1_add_kink",
    "choose_reidemeister_1_remove_kink",
    "choose_reidemeister_1_add_kink",
    "reidemeister_1_remove_kink",
    "reidemeister_1_add_kink",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterator

from knotpy._settings import settings
from knotpy.algorithms.naming import unique_new_node_name
from knotpy.algorithms.topology import is_kink
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import _choose, _insert_crossing, _is_virtual, _prepare, _remove_crossing, _trace


def find_reidemeister_1_remove_kink(k: Diagram) -> Iterator[Endpoint]:
    """Iterate over the endpoints that define a kink, i.e. a face of length 1."""
    if "R1" in settings.allowed_moves:
        yield from (ep for ep in k.endpoints if is_kink(k, ep))


def find_reidemeister_1_add_kink(k: Diagram) -> Iterator[tuple[Endpoint, int | type[VirtualCrossing]]]:
    """Iterate over all pairs (endpoint, sign), where a kink with sign ±1 can be added.

    If the diagram has virtual crossings, the pairs (endpoint, ``VirtualCrossing``) for virtual kinks are also given.
    """
    if "R1" in settings.allowed_moves:
        signs = (1, -1, VirtualCrossing) if k.virtual_crossings else (1, -1)
        yield from ((ep, sign) for ep in k.endpoints for sign in signs)


def choose_reidemeister_1_remove_kink(k: Diagram, random: bool = False) -> Endpoint | None:
    """Return the first (or a random) endpoint that defines a kink, or None if there are no kinks."""
    return _choose(find_reidemeister_1_remove_kink(k), random)


def choose_reidemeister_1_add_kink(
    k: Diagram, random: bool = False
) -> tuple[Endpoint, int | type[VirtualCrossing]] | None:
    """Return the first (or a random) pair (endpoint, sign), where a kink can be added, or None if it does not exist."""
    return _choose(find_reidemeister_1_add_kink(k), random)


def reidemeister_1_remove_kink(k: Diagram, endpoint: Endpoint, inplace: bool = False) -> Diagram:
    """Remove a kink.

    If the crossing has two kinks (an unknot with one crossing), it is replaced by a disjoint unknot. If the diagram
    is framed, the framing decreases by the sign of the kink. A virtual kink does not change the framing.

    Args:
        k: Diagram.
        endpoint: Endpoint that defines the kink, see :func:`find_reidemeister_1_remove_kink`.
        inplace: If True, change ``k``, otherwise return a copy.
    """
    k = _prepare(k, "R1", inplace)
    crossing, position = endpoint
    is_virtual = _is_virtual(k, crossing)
    _remove_crossing(k, crossing)
    if k.is_framed() and not is_virtual:
        k.framing += -1 if position % 2 else 1
    _trace(k, "R1-")
    return k


def reidemeister_1_add_kink(
    k: Diagram, endpoint_sign_pair: tuple[Endpoint, int | type[VirtualCrossing]], inplace: bool = False
) -> Diagram:
    """Add a kink to the arc at an endpoint. The kink lies in the face of the endpoint.

    If the diagram is framed, the framing increases by the sign of the kink. A virtual kink does not change the framing.

    Args:
        k: Diagram.
        endpoint_sign_pair: Pair (endpoint, sign), where the sign is ±1, or ``VirtualCrossing`` for a virtual kink.
        inplace: If True, change ``k``, otherwise return a copy.

    Raises:
        ValueError: If the sign is not ±1 or ``VirtualCrossing``.

    Example:
        >>> import knotpy as kp
        >>> kp.reidemeister_1_add_kink(kp.knot("0_1"), (("a", 0), 1))
        Diagram named 0_1 a → V(b3 b2), b → X(b1 b0 a1 a0)
    """
    endpoint, sign = endpoint_sign_pair
    is_virtual = sign is VirtualCrossing
    if not is_virtual and sign not in (1, -1):
        raise ValueError(f"The sign of a kink must be 1, -1 or VirtualCrossing, got {sign}.")

    k = _prepare(k, "R1", inplace)
    crossing = unique_new_node_name(k)
    if is_virtual:
        k.add_virtual_crossing(crossing)
    else:
        k.add_crossing(crossing)
    if is_virtual or sign > 0:
        _insert_crossing(k, tuple(endpoint), crossing, 3)
        _insert_crossing(k, (crossing, 1), crossing, 0)
    else:
        _insert_crossing(k, tuple(endpoint), crossing, 0)
        _insert_crossing(k, (crossing, 2), crossing, 1)

    if k.is_framed() and not is_virtual:
        k.framing += sign
    _trace(k, "R1+")
    return k
