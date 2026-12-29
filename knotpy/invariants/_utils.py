"""Helper functions for the invariants."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from knotpy._settings import settings
from knotpy.classes.endpoint import OutgoingEndpoint
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram


@contextmanager
def _temporary_settings(**values: Any) -> Iterator[None]:
    """Change the settings and restore them at the end, also if there is an error."""
    old_settings = settings.dump()
    try:
        settings.update(values)
        yield
    finally:
        settings.load(old_settings)


def _outgoing_terminals(k: OrientedPlanarDiagram) -> list[OutgoingEndpoint]:
    """Return the outgoing endpoints at vertices of degree 1, i.e. the starting points of knotoid components."""
    return [ep for ep in k.endpoints if isinstance(ep, OutgoingEndpoint) and k.degree(ep.node) == 1]


def _check_no_virtual_crossings(k: Diagram, name: str) -> None:
    """Raise a ValueError if the diagram has virtual crossings."""
    if k.virtual_crossings:
        raise ValueError(f"The {name} is not implemented for diagrams with virtual crossings.")


def _check_is_link(k: Diagram, name: str) -> None:
    """Raise a ValueError if the diagram has virtual crossings or vertices of degree different from 2."""
    _check_no_virtual_crossings(k, f"{name} polynomial")
    if any(k.degree(v) != 2 for v in k.vertices):
        raise ValueError(f"The {name} polynomial is only defined for knots and links.")
