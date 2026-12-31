"""Global settings of KnotPy.

The settings are attributes of the object ``settings``:

- ``allowed_moves``: moves that may be used, a subset of R1, R2, R3, R4, R5, FLIP, FLYPE, and PASS; by default
  R1 - R5. The value is a string or a collection of strings, e.g. ``"r1,r2,r3"`` or ``["R1", "R2", "R3"]``, or None for
  the default,
- ``trace_moves``: if True, the sequence of moves is stored in the diagram; by default False,
- ``r5_only_trivalent``: if True, R5 moves are made only at vertices of degree 3; by default False,
- ``flype_crossings_only``: if True, only tangles without vertices are flyped; by default True,
- ``pass_crossings_only``: if True, pass moves move a strand only across crossings and not across vertices; by
  default False. Vertices of degree 1 (termini of knotoids) are never crossed, and no vertices if R4 is not allowed,
- ``use_precomputed_invariants``: if True, invariants of knots and links from the tables are not computed, but read from
  the tables; by default True.

Example:
    >>> import knotpy as kp
    >>> kp.settings.allowed_moves = "r1,r2,r3"
    >>> kp.settings.allowed_moves
    ['R1', 'R2', 'R3']
    >>> kp.settings.load({})  # default settings
"""

from __future__ import annotations

__all__ = ["settings"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import re
from collections.abc import Iterable
from typing import Any

_MOVES = ("R1", "R2", "R3", "R4", "R5", "FLIP", "FLYPE", "PASS")

_DEFAULTS = {
    "allowed_moves": ("R1", "R2", "R3", "R4", "R5"),
    "trace_moves": False,
    "r5_only_trivalent": False,
    "flype_crossings_only": True,
    "pass_crossings_only": False,
    "use_precomputed_invariants": True,
}


def _clean_allowed_moves(moves: str | Iterable[str] | None) -> list[str]:
    """Return the sorted list of moves, e.g. ["R1", "R2"] for "r2, r1", or the default moves for None."""
    if moves is None:
        moves = _DEFAULTS["allowed_moves"]
    elif isinstance(moves, str):
        moves = moves.split(",")

    names = {re.sub(r"[^A-Za-z0-9]", "", move).upper() for move in moves} - {""}
    if unknown := names.difference(_MOVES):
        raise ValueError(f"Unknown moves {sorted(unknown)}, the moves are {', '.join(_MOVES)}")
    return [move for move in _MOVES if move in names]


def _clean_value(name: str, value: Any) -> Any:
    """Return the value in the form in which it is stored. Raise an error if the name or the value is not valid."""
    if name not in _DEFAULTS:
        raise AttributeError(f"Unknown setting {name!r}, the settings are {', '.join(_DEFAULTS)}")
    if name == "allowed_moves":
        return _clean_allowed_moves(value)
    if value not in (True, False):
        raise ValueError(f"The value of {name!r} must be True or False, not {value!r}")
    return bool(value)


class Settings:
    """Settings of KnotPy. The values are checked when they are set."""

    allowed_moves: list[str]
    trace_moves: bool
    r5_only_trivalent: bool
    flype_crossings_only: bool
    pass_crossings_only: bool
    use_precomputed_invariants: bool

    def __init__(self):
        self.load({})

    def __setattr__(self, name: str, value: Any) -> None:
        super().__setattr__(name, _clean_value(name, value))

    def __repr__(self) -> str:
        return f"Settings({', '.join(f'{name}={value!r}' for name, value in self.dump().items())})"

    def add_allowed_move(self, move: str | Iterable[str]) -> None:
        """Allow also the given move or moves, e.g. "flype"."""
        self.allowed_moves = [*self.allowed_moves, *_clean_allowed_moves(move)]

    def dump(self) -> dict[str, Any]:
        """Return a dictionary with the current settings, which can be restored with ``load``."""
        return {name: _clean_value(name, getattr(self, name)) for name in _DEFAULTS}

    def update(self, data: dict[str, Any]) -> None:
        """Change the settings in the dictionary and keep the others. If a value is not valid, nothing is changed."""
        self.__dict__.update({name: _clean_value(name, value) for name, value in data.items()})

    def load(self, data: dict[str, Any]) -> None:
        """Set the settings in the dictionary and set the others to the default values."""
        self.update(_DEFAULTS | data)


settings = Settings()
