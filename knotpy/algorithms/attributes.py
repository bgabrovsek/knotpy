"""Clear attributes of diagrams, nodes, and endpoints.

All functions change the diagrams in place and accept a diagram or a (nested) list, set, or tuple of diagrams.
"""

from __future__ import annotations

__all__ = [
    "clear_node_attributes",
    "clear_endpoint_attributes",
    "clear_diagram_attributes",
    "clear_attributes",
    "clear_temporary_node_attributes",
    "clear_temporary_endpoint_attributes",
    "clear_temporary_diagram_attributes",
    "clear_temporary_attributes",
]
__version__ = "0.3"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Callable, Collection, Iterable, Iterator
from typing import Any

from knotpy.classes.planardiagram import Diagram, DiagramCollection, PlanarDiagram


def _iter_diagrams(k: Diagram | DiagramCollection) -> Iterator[Diagram]:
    """Iterate over the diagrams of a (nested) collection."""
    if isinstance(k, (list, set, frozenset, tuple)):
        for element in k:
            yield from _iter_diagrams(element)
    elif isinstance(k, PlanarDiagram):
        yield k
    else:
        raise TypeError(f"k should be a PlanarDiagram, got {type(k)}")


def _node_attributes(k: Diagram | DiagramCollection) -> Iterator[dict]:
    return (diagram.nodes[node].attr for diagram in _iter_diagrams(k) for node in diagram.nodes)


def _endpoint_attributes(k: Diagram | DiagramCollection) -> Iterator[dict]:
    return (ep.attr for diagram in _iter_diagrams(k) for ep in diagram.endpoints)


def _diagram_attributes(k: Diagram | DiagramCollection) -> Iterator[dict]:
    return (diagram.attr for diagram in _iter_diagrams(k))


def _is_temporary(key: object) -> bool:
    """Return True if the name of the attribute starts with an underscore."""
    return isinstance(key, str) and key.startswith("_")


def _clear(
    attributes: Iterable[dict], attr: str | Collection[str] | None, only_if: Callable[[Any], bool] = lambda key: True
) -> None:
    """Remove the keys ``attr`` (all keys if None) that satisfy the condition from every dictionary."""
    if attr is not None and not isinstance(attr, (list, set, frozenset, tuple)):
        attr = (attr,)
    for dictionary in attributes:
        for key in list(dictionary) if attr is None else attr:
            if only_if(key):
                dictionary.pop(key, None)


def clear_node_attributes(k: Diagram | DiagramCollection, attr: str | Collection[str] | None = None) -> None:
    """Remove the attribute(s) ``attr`` from all nodes. If None, remove all attributes."""
    _clear(_node_attributes(k), attr)


def clear_endpoint_attributes(k: Diagram | DiagramCollection, attr: str | Collection[str] | None = None) -> None:
    """Remove the attribute(s) ``attr`` from all endpoints. If None, remove all attributes."""
    _clear(_endpoint_attributes(k), attr)


def clear_diagram_attributes(k: Diagram | DiagramCollection, attr: str | Collection[str] | None = None) -> None:
    """Remove the attribute(s) ``attr`` of the diagram. If None, remove all attributes, also the name and framing."""
    _clear(_diagram_attributes(k), attr)


def clear_attributes(k: Diagram | DiagramCollection, exceptions: str | Collection[str] = ()) -> None:
    """Remove all attributes of the nodes, endpoints, and the diagram.

    Args:
        k: Diagram or a collection of diagrams.
        exceptions: Attributes of the diagram to keep, e.g. ``["name", "framing"]``.
    """
    if isinstance(exceptions, str):
        exceptions = (exceptions,)
    clear_node_attributes(k)
    clear_endpoint_attributes(k)
    _clear(_diagram_attributes(k), None, only_if=lambda key: key not in exceptions)


def clear_temporary_node_attributes(k: Diagram | DiagramCollection, attr: str | Collection[str] | None = None) -> None:
    """Remove temporary attributes (those starting with "_") from all nodes, or only the ones given by ``attr``."""
    _clear(_node_attributes(k), attr, only_if=_is_temporary)


def clear_temporary_endpoint_attributes(
    k: Diagram | DiagramCollection, attr: str | Collection[str] | None = None
) -> None:
    """Remove temporary attributes (those starting with "_") from all endpoints, or only the ones given by ``attr``."""
    _clear(_endpoint_attributes(k), attr, only_if=_is_temporary)


def clear_temporary_diagram_attributes(
    k: Diagram | DiagramCollection, attr: str | Collection[str] | None = None
) -> None:
    """Remove temporary attributes (those starting with "_") of the diagram, or only the ones given by ``attr``."""
    _clear(_diagram_attributes(k), attr, only_if=_is_temporary)


def clear_temporary_attributes(k: Diagram | DiagramCollection) -> None:
    """Remove temporary attributes (those starting with "_") of the nodes, endpoints, and the diagram."""
    clear_temporary_node_attributes(k)
    clear_temporary_endpoint_attributes(k)
    clear_temporary_diagram_attributes(k)
