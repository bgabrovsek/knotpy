"""Names of knots, links, theta curves, and handcuffs.

A name has the form ``[L|T|H]crossings[a|n]_index[*][+-...]``, e.g. ``3_1``, ``11a_17*``, ``L6a_2*+-``, or ``T3_1``,
where ``*`` is the mirror image and the signs are the orientations of the components.
"""

from __future__ import annotations

__all__ = ["clean_name", "parse_name", "safe_clean_and_parse_name", "diagram_from_name"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import re
from typing import Any

from knotpy.classes.planardiagram import Diagram

_SYNONYMS = {
    "unknot": "0_1", "trefoil": "3_1", "figureeight": "4_1", "pentafoil": "5_1", "cinquefoil": "5_1",
    "3twistknot": "5_2", "3twist": "5_2", "stevedoresknot": "6_1", "stevedores": "6_1", "stevedore": "6_1",
    "themillerinstituteknot": "6_2", "millerinstituteknot": "6_2", "millerinstitute": "6_2",
    "septafoil": "7_1", "nonafoil": "9_1", "nonalternating": "8_19",
    "hopf": "L2a_1", "hopflink": "L2a_1",
    "solomonsknot": "L4a_1", "solomons": "L4a_1", "solomon": "L4a_1", "guillocheknot": "L4a_1", "guilloche": "L4a_1",
    "whitehead": "L5a_1", "whiteheadlink": "L5a_1",
    "borromeanrings": "L6a_4", "borromeanlink": "L6a_4", "borromean": "L6a_4",
    "theta": "T0_1", "trivialtheta": "T0_1", "handcuff": "H0_1", "trivialhandcuff": "H0_1",
}
_TYPES = {"L": "link", "T": "theta", "H": "handcuff"}


def _add_underscore(identifier: str, prefix: str) -> str:
    """Return the identifier with an underscore, e.g. "11a17" becomes "11a_17" and "102" becomes "10_2".

    Raises:
        ValueError: If the identifier is not valid.
    """
    if match := re.fullmatch(r"(\d+)(?:([an])_?|_)(\d+)", identifier):
        crossings, alternating, index = match.groups()
        return f"{crossings}{alternating or ''}_{index}"
    if re.fullmatch(r"\d{2,3}", identifier):
        # theta curves and handcuffs have one-digit crossing numbers, e.g. "T712" is "T7_12"
        first = 2 if len(identifier) == 3 and (prefix not in ("T", "H") or identifier[0] == "1") else 1
        return f"{identifier[:first]}_{identifier[first:]}"
    raise ValueError(f"Cannot parse identifier from: {identifier}")


def clean_name(name: str | int) -> str:
    """Return the name in the standard form.

    Raises:
        ValueError: If the name is not valid.

    Example:
        >>> [clean_name(name) for name in ("trefoil", "31", "K10_14", "11a17", "l6A2*", "T712", "-3_1")]
        ['3_1', '3_1', '10_14', '11a_17', 'L6a_2*', 'T7_12', '3_1-']
    """
    if isinstance(name, int):
        name = str(name)
    if not isinstance(name, str):
        raise ValueError(f"Expected str, got {type(name)}")

    if (synonym := _SYNONYMS.get("".join(c for c in name if c.isalnum()).lower())) is not None:
        return synonym

    prefixes = [c.upper() for c in name if c.upper() in _TYPES]
    if len(prefixes) > 1:
        raise ValueError(f"Multiple type indicators found: {prefixes}")
    prefix = prefixes[0] if prefixes else ""

    identifier = "".join(c for c in name.lower() if c in "0123456789_an")
    mirror = "*" * (name.count("*") % 2)
    orientation = "".join(c for c in name if c in "+-")
    return prefix + _add_underscore(identifier, prefix) + mirror + orientation


def parse_name(name: str) -> tuple[str, int, str | None, int, bool, str]:
    """Return the parts of a name in the standard form, see :func:`clean_name`.

    Returns:
        tuple: (type, number of crossings, ``"a"``, ``"n"`` or None, index, is mirror, orientation), where the type is
        ``"knot"``, ``"link"``, ``"theta"``, or ``"handcuff"``.

    Raises:
        ValueError: If the name is not valid.

    Example:
        >>> parse_name("L6a_2*+-")
        ('link', 6, 'a', 2, True, '+-')
    """
    type_name = next((value for key, value in _TYPES.items() if key in name), "knot")
    alternating = next((c for c in "an" if c in name), None)
    crossings, index = ("".join(c for c in part if c.isdigit()) for part in name.split("_"))
    return type_name, int(crossings), alternating, int(index), "*" in name, "".join(c for c in name if c in "+-")


def safe_clean_and_parse_name(name: Any) -> tuple[str, int, str | None, int, bool, str] | None:
    """Return the parts of a name, see :func:`parse_name`, or None if the name is not valid."""
    try:
        return parse_name(clean_name(name))
    except ValueError:
        return None


def _base_name(type_name: str, crossings: int, alternating: str | None, index: int) -> str:
    """Return the name without the mirror and orientation, e.g. "11a_17" or "L6a_2"."""
    prefix = next((key for key, value in _TYPES.items() if value == type_name), "")
    return f"{prefix}{crossings}{alternating or ''}_{index}"


def diagram_from_name(name: str | int) -> Diagram:
    """Return the knot, link, theta curve, handcuff, or bonded knot with the given name, see :func:`knot`.

    Raises:
        ValueError: If the name is not valid or is not in the tables.
    """
    from knotpy.tables.knot import knot  # avoids a circular import

    return knot(name)
