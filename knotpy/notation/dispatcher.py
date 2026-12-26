"""Choose the conversion functions by the name of the notation."""

from collections.abc import Callable
from typing import Any

from knotpy.notation.dt import from_dt_notation, to_dt_notation
from knotpy.notation.em import from_condensed_em_notation, from_em_notation, to_condensed_em_notation, to_em_notation
from knotpy.notation.native import from_knotpy_notation, to_knotpy_notation
from knotpy.notation.pd import from_condensed_pd_notation, from_pd_notation, to_condensed_pd_notation, to_pd_notation
from knotpy.notation.plantri import from_plantri_notation, to_plantri_notation

__all__ = ["to_notation_dispatcher", "from_notation_dispatcher"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


# (names, function to the notation, function from the notation)
_NOTATIONS = (
    (("knotpy", "native"), to_knotpy_notation, from_knotpy_notation),
    (("em", "ewingmillett", "ewing", "millett"), to_em_notation, from_em_notation),
    (
        ("cem", "emc", "condensedem", "emcondensed", "condensedewingmillett", "ewingmillettcondensed"),
        to_condensed_em_notation,
        from_condensed_em_notation,
    ),
    (("pd", "planardiagram", "planar"), to_pd_notation, from_pd_notation),
    (("cpd", "pdc", "condensedpd", "pdcondensed"), to_condensed_pd_notation, from_condensed_pd_notation),
    (("plantri", "planarcode", "pl"), to_plantri_notation, from_plantri_notation),
    (("dt", "dowker", "dowkerthistlethwaite"), to_dt_notation, from_dt_notation),
)

_TO_NOTATION = {name: to_function for names, to_function, _ in _NOTATIONS for name in names}
_FROM_NOTATION = {name: from_function for names, _, from_function in _NOTATIONS for name in names}


def _find(functions: dict[str, Callable[..., Any]], notation: str) -> Callable[..., Any]:
    """Return the function with the given name. Only the letters a-z in the name matter."""
    if not isinstance(notation, str):
        raise TypeError(f"The argument notation={notation!r} should be a string")
    name = "".join(c for c in notation.lower() if "a" <= c <= "z")
    if name not in functions:
        raise ValueError(f"Unknown notation '{notation}'.")
    return functions[name]


def to_notation_dispatcher(notation: str) -> Callable[..., Any]:
    """Return the function that converts a diagram to a notation.

    Args:
        notation: Name of the notation: ``"native"``, ``"em"``, ``"condensed em"`` (or ``"cem"``), ``"pd"``,
            ``"condensed pd"`` (or ``"cpd"``), ``"plantri"``, or ``"dt"``. Case and punctuation are ignored.

    Raises:
        ValueError: If the notation is unknown.

    Example:
        >>> to_notation_dispatcher("PD").__name__
        'to_pd_notation'
    """
    return _find(_TO_NOTATION, notation)


def from_notation_dispatcher(notation: str) -> Callable[..., Any]:
    """Return the function that converts a notation to a diagram, see :func:`to_notation_dispatcher`.

    Example:
        >>> from_notation_dispatcher("Ewing-Millett").__name__
        'from_em_notation'
    """
    return _find(_FROM_NOTATION, notation)
