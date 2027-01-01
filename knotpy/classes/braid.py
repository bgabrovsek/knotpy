"""Braids.

The braid group on n strands has the generators σ₁, ..., σₙ₋₁. A braid is given by a list of nonzero integers, where i is
σᵢ and -i is σᵢ⁻¹, as on https://knotinfo.org/descriptions/braid_notation.html.

The strands run downwards and are numbered 1, ..., n from left to right, and the word is read from the top to the bottom.
In σᵢ, the strand from the position i + 1 to i goes over the strand from i to i + 1, so σᵢ is a positive crossing.
"""

from __future__ import annotations

__all__ = ["Braid", "braid_generators"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Iterable
from functools import cached_property
from itertools import groupby
from operator import index

from knotpy.classes.endpoint import IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.planardiagram import OrientedPlanarDiagram, PlanarDiagram

_SUBSCRIPTS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
_SUPERSCRIPTS = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")

# Permutation braid, where the strand that starts at the position i ends at the position p[i]. The positions start with 0.
Permutation = tuple[int, ...]


class Braid:
    """Braid, an element of the braid group on n strands.

    Braids are multiplied by ``*``, where ``a * b`` is the braid ``a`` followed by ``b``. They can be raised to a power,
    e.g. ``a**-1``. A braid cannot be changed, so it can be used in a set or as a key of a dictionary.

    Braids are equal if they are the same element of the braid group, also if they are given by different words. To
    compare the words, use ``a.word == b.word``. Braids with different numbers of strands are not equal.

    Args:
        word: Nonzero integers, where i is the generator σᵢ and -i is its inverse.
        strands: Number of strands. If omitted, it is the smallest possible number.

    Raises:
        TypeError: If the word is not a sequence of integers.
        ValueError: If the word contains 0 or if there are not enough strands.

    Example:
        >>> b = Braid([1, 1, 1, 2, -1, 2, 3, -2, 3])
        >>> b
        σ₁³σ₂σ₁⁻¹σ₂σ₃σ₂⁻¹σ₃
        >>> b.strands
        4
        >>> Braid([1, 2, 1]) == Braid([2, 1, 2])
        True
    """

    def __init__(self, word: Iterable[int] = (), strands: int | None = None) -> None:
        if isinstance(word, str):
            raise TypeError("The braid word must be a list of integers, e.g. [1, -2, 1, -2], not a string.")
        self._word = tuple(index(i) for i in word)
        if 0 in self._word:
            raise ValueError("The braid word must not contain 0, the generators are 1, 2, 3, ...")

        minimal_strands = max(map(abs, self._word), default=0) + 1
        self._strands = minimal_strands if strands is None else index(strands)
        if self._strands < minimal_strands:
            raise ValueError(f"The braid needs at least {minimal_strands} strands, got {self._strands}.")

    @property
    def word(self) -> tuple[int, ...]:
        """Braid word, where i is the generator σᵢ and -i is its inverse."""
        return self._word

    @property
    def strands(self) -> int:
        """Number of strands."""
        return self._strands

    # Group operations

    def __mul__(self, other: Braid) -> Braid:
        if not isinstance(other, Braid):
            return NotImplemented
        if self.strands != other.strands:
            raise ValueError(
                f"Cannot multiply braids with {self.strands} and {other.strands} strands. "
                "Use the same number of strands, e.g. Braid([1], strands=3)."
            )
        return Braid(self.word + other.word, self.strands)

    def __pow__(self, exponent: int) -> Braid:
        if not isinstance(exponent, int):
            return NotImplemented
        base = self.inverse() if exponent < 0 else self
        return Braid(base.word * abs(exponent), self.strands)

    def inverse(self) -> Braid:
        """Return the inverse braid.

        Example:
            >>> Braid([1, 1, -2]).inverse()
            σ₂σ₁⁻²
        """
        return Braid((-i for i in reversed(self.word)), self.strands)

    def simplify(self) -> Braid:
        """Return the same braid, where neighbours σᵢσᵢ⁻¹ and σᵢ⁻¹σᵢ in the word are cancelled.

        The braid relations are not used, so the word is not always the shortest one.

        Example:
            >>> Braid([1, 2, -2, 1]).simplify()
            σ₁²
        """
        word = []
        for i in self.word:
            if word and word[-1] == -i:
                word.pop()
            else:
                word.append(i)
        return Braid(word, self.strands)

    # Comparison

    @cached_property
    def _normal_form(self) -> tuple[int, tuple[Permutation, ...]]:
        """Garside normal form Δᵏ·P₁···Pₘ, given by the pair (k, (P₁, ..., Pₘ)).

        Δ is the half twist and the Pᵢ are permutation braids, different from 1 and Δ. The form is left-weighted, i.e. no
        crossing at the start of Pᵢ₊₁ can be moved to the end of Pᵢ, so it is unique. See [E. A. El-Rifai, H. R. Morton,
        Algorithms for positive braids, Quart. J. Math. 45 (1994)].
        """
        identity = tuple(range(self.strands))
        half_twist = identity[::-1]
        # σᵢ⁻¹ = Δ⁻¹·(Δσᵢ⁻¹), and Δ⁻¹ is moved to the beginning by PΔ⁻¹ = Δ⁻¹τ(P), where τ(σᵢ) = σₙ₋ᵢ
        power = -sum(i < 0 for i in self.word)
        inverses_to_the_right = -power

        factors: list[Permutation] = []
        for i in self.word:
            factor = list(identity if i > 0 else half_twist)
            j = factor.index(abs(i) - 1)
            m = factor.index(abs(i))
            factor[j], factor[m] = factor[m], factor[j]
            inverses_to_the_right -= i < 0
            if inverses_to_the_right % 2:
                factor = [self.strands - 1 - p for p in reversed(factor)]

            factors.append(tuple(factor))
            for j in range(len(factors) - 1, 0, -1):
                pair = _left_weighted(factors[j - 1], factors[j])
                if pair == (factors[j - 1], factors[j]):
                    break
                factors[j - 1:j + 1] = pair
            while factors and factors[-1] == identity:
                factors.pop()

        number_of_half_twists = factors.count(half_twist)  # they are all at the beginning
        return power + number_of_half_twists, tuple(factors[number_of_half_twists:])

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Braid):
            return NotImplemented
        return self.strands == other.strands and self._normal_form == other._normal_form

    def __hash__(self) -> int:
        return hash((self.strands, self._normal_form))

    # Closure

    def closure(self, oriented: bool = False) -> PlanarDiagram | OrientedPlanarDiagram:
        """Return the diagram of the closure, i.e. the knot or link obtained by joining the ends of the strands.

        Each generator in the word gives one crossing. A strand without crossings gives a disjoint unknot.

        Args:
            oriented: If True, the diagram is oriented in the direction of the braid.

        Example:
            >>> import knotpy as kp
            >>> kp.identify(kp.Braid([1, -2, 1, -2]).closure())
            '4_1'
        """
        from knotpy.algorithms.disjoint_union import add_unknot  # avoids a circular import
        from knotpy.algorithms.naming import generate_node_names

        k = OrientedPlanarDiagram()
        nodes = generate_node_names(len(self.word))
        k.add_crossings_from(nodes)

        first, last = {}, {}  # the first ingoing and the last outgoing endpoint at each position
        for node, i in zip(nodes, self.word):
            ingoing, outgoing = _crossing_positions(i)
            for strand in ingoing:
                end = IngoingEndpoint(node, ingoing[strand])
                if strand in last:
                    k.set_arc((last[strand], end))
                else:
                    first[strand] = end
                last[strand] = OutgoingEndpoint(node, outgoing[strand])
        for strand, end in first.items():
            k.set_arc((last[strand], end))

        add_unknot(k, self.strands - len(first))
        return k if oriented else k.copy(copy_using=PlanarDiagram)

    def __repr__(self) -> str:
        """Return the word with the generators σᵢ, or 1 if the word is empty."""
        result = ""
        for i, group in groupby(self.word):
            exponent = len(list(group)) * (1 if i > 0 else -1)
            result += f"σ{abs(i)}".translate(_SUBSCRIPTS)
            if exponent != 1:
                result += str(exponent).translate(_SUPERSCRIPTS)
        return result or "1"


def _crossing_positions(i: int) -> tuple[dict[int, int], dict[int, int]]:
    """Return the positions at the crossing of the generator σᵢ (or its inverse, if i < 0), for both strands.

    The first dictionary has the positions where the strands enter, and the second one where they leave. The positions are
    in CCW order, starting with the incoming under-arc.
    """
    left, right = abs(i), abs(i) + 1
    if i > 0:
        return {left: 0, right: 3}, {left: 1, right: 2}
    return {left: 1, right: 0}, {left: 2, right: 3}


def _left_weighted(a: Permutation, b: Permutation) -> tuple[Permutation, Permutation]:
    """Return permutation braids with the same product, where as many crossings as possible are moved from b to a."""
    a_inverse = sorted(range(len(a)), key=a.__getitem__)
    b = list(b)
    i = 0
    while i < len(b) - 1:
        # b starts with the crossing σ of the strands i and i + 1, and they do not cross in a
        if b[i] > b[i + 1] and a_inverse[i] < a_inverse[i + 1]:
            b[i], b[i + 1] = b[i + 1], b[i]
            a_inverse[i], a_inverse[i + 1] = a_inverse[i + 1], a_inverse[i]
            i = max(i - 1, 0)
        else:
            i += 1
    return tuple(sorted(range(len(a)), key=a_inverse.__getitem__)), tuple(b)


def braid_generators(strands: int) -> tuple[Braid, ...]:
    """Return the generators σ₁, ..., σₙ₋₁ of the braid group on n strands.

    Example:
        >>> s1, s2 = braid_generators(3)
        >>> s1 * s2**-1 * s1 * s2**-1
        σ₁σ₂⁻¹σ₁σ₂⁻¹
        >>> s1 * s2 * s1 == s2 * s1 * s2
        True
    """
    if strands < 1:
        raise ValueError("The number of strands must be positive.")
    return tuple(Braid([i], strands) for i in range(1, strands))
