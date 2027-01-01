"""Conway notation of algebraic knots and links, see https://knotinfo.org/descriptions/conway_notation.html.

The notation describes a tangle, and the knot is its numerator closure:

- ``3`` is a row of 3 crossings, ``-3`` is its mirror image,
- ``3 2`` is the product of tangles, ``a b c`` is ``(a b) c``,
- ``3,3,2`` is the sum of the products ``3 0``, ``3 0``, and ``2 0``,
- ``3,3,2+`` and ``3,3,2-`` have an additional crossing 1 or -1 at the end, ``++`` and ``--`` have two,
- parentheses group tangles, e.g. ``(3,2) (2 1,2)``, and a minus before them gives the mirror image.

The numbers of a product must be separated by spaces, since ``21`` is a row of 21 crossings, although it often means
``2 1`` in printed tables. The format of KnotInfo, e.g. ``[3;2 1;2]``, can also be read. Notations with basic polyhedra,
e.g. ``.2.2`` or ``8*``, are not supported.
"""

from __future__ import annotations

import re

from knotpy.classes.planardiagram import PlanarDiagram

__all__ = ["from_conway_notation", "tangle_from_conway_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


class _Parser:
    """Recursive descent parser of the Conway notation."""

    def __init__(self, notation: str):
        self.notation = notation
        text = notation.strip().replace("−", "-")
        if text.startswith("[") and text.endswith("]"):
            text = text[1:-1]
        if re.search(r"[.:*]", text):
            raise ValueError(f"Conway notation with basic polyhedra is not supported: {notation}")
        if re.search(r"[^\d\s(),;+-]", text, flags=re.ASCII):
            raise self.error()
        self.tokens = re.findall(r"\d+|[(),;+-]", text, flags=re.ASCII)

    def error(self) -> ValueError:
        return ValueError(f"Invalid Conway notation: {self.notation}")

    def next_token(self) -> str:
        """Return the next token without removing it, or an empty string at the end."""
        return self.tokens[0] if self.tokens else ""

    def parse(self) -> PlanarDiagram:
        """Return the tangle of the whole notation."""
        tangle = self.ramification()
        if self.tokens:
            raise self.error()
        return tangle

    def ramification(self) -> PlanarDiagram:
        """Parse ``a,b,...``, with ``+`` or ``-`` signs at the end."""
        from knotpy.algorithms.tangle import integer_tangle, tangle_product, tangle_sum  # avoids a circular import

        terms = [self.product()]
        while self.next_token() in (",", ";"):
            self.tokens.pop(0)
            terms.append(self.product())
        if len(terms) > 1:
            terms = [tangle_product(term, integer_tangle(0)) for term in terms]

        if sign := self.next_token().strip("()"):
            number = 0
            while self.next_token() == sign:
                self.tokens.pop(0)
                number += 1
            if self.next_token() not in ("", ")"):
                raise self.error()
            terms.append(integer_tangle(number if sign == "+" else -number))
        return tangle_sum(*terms)

    def product(self) -> PlanarDiagram:
        """Parse ``a b ...``."""
        from knotpy.algorithms.tangle import tangle_product  # avoids a circular import

        factors = [self.factor()]
        while self.next_token() == "(" or self.next_token().isdigit() or self.is_negative_factor():
            factors.append(self.factor())
        return tangle_product(*factors)

    def is_negative_factor(self) -> bool:
        """Return True if the next token is the minus of a factor and not a sign at the end of a ramification."""
        return self.next_token() == "-" and len(self.tokens) > 1 and (self.tokens[1] == "(" or self.tokens[1].isdigit())

    def factor(self) -> PlanarDiagram:
        """Parse a number or a notation in parentheses, with an optional minus."""
        from knotpy.algorithms.symmetry import mirror  # avoids a circular import
        from knotpy.algorithms.tangle import integer_tangle

        negative = self.is_negative_factor()
        if negative:
            self.tokens.pop(0)

        token = self.tokens.pop(0) if self.tokens else ""
        if token.isdigit():
            return integer_tangle(-int(token) if negative else int(token))
        if token != "(":
            raise self.error()
        tangle = self.ramification()
        if not self.tokens or self.tokens.pop(0) != ")":
            raise self.error()
        return mirror(tangle) if negative else tangle


def tangle_from_conway_notation(notation: str) -> PlanarDiagram:
    """Return the algebraic tangle with the given Conway notation, see :mod:`knotpy.notation.conway_notation`.

    Raises:
        ValueError: If the notation is not valid or if it contains a basic polyhedron.

    Example:
        >>> import knotpy as kp
        >>> kp.canonical(kp.tangle_from_conway_notation("3 2")) == kp.canonical(kp.rational_tangle(7, 3))
        True
    """
    return _Parser(notation).parse()


def from_conway_notation(notation: str) -> PlanarDiagram:
    """Return a diagram of the knot or link with the given Conway notation, see :mod:`knotpy.notation.conway_notation`.

    Tables do not always agree about the mirror image, so the diagram can be the mirror image of the one in a table.

    Args:
        notation: Notation, e.g. ``"2 1 1 2"``, ``"3,2 1,2"``, or ``"[3;2 1;2]"`` (KnotInfo). Separate the numbers of a
            product by spaces.

    Raises:
        ValueError: If the notation is not valid or if it contains a basic polyhedron.

    Example:
        >>> import knotpy as kp
        >>> kp.identify(kp.from_conway_notation("2 1 1 2"))
        '6_3'
    """
    from knotpy.algorithms.tangle import numerator_closure  # avoids a circular import

    return numerator_closure(tangle_from_conway_notation(notation))
