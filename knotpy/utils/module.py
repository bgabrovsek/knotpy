"""Elements of a free module."""

from __future__ import annotations

from copy import deepcopy
from typing import Callable, Generic, Hashable, Iterable, Iterator, TypeVar

__all__ = ["Module"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

CoefT = TypeVar("CoefT")                    # type of coefficients: int, float, sympy.Expr, ...
BasisT = TypeVar("BasisT", bound=Hashable)  # type of basis elements: str, int, PlanarDiagram, ...


class Module(Generic[CoefT, BasisT]):
    """Element r₁s₁ + r₂s₂ + ... of a free module, where rᵢ are coefficients and sᵢ are basis elements.

    ``Module(r, s)`` is the element rs, ``Module()`` is 0. Elements can be added, subtracted, and
    multiplied or divided by a scalar.

    Attributes:
        terms (list[tuple]): List of pairs (r, s) with distinct basis elements.

    Example:
        >>> m = Module(2, "c") + Module(15, "a") - Module(3, "x")
        >>> m["x"]
        -3
        >>> m["c"] = Module(4, "b") + Module(-3, "z")  # substitute c = 4b - 3z
        >>> m
        15 [a] -3 [x] + 8 [b] -6 [z]
    """

    def __init__(self, r: CoefT | None = None, s: BasisT | None = None) -> None:
        self.terms: list[tuple[CoefT, BasisT]] = []
        if r is not None and s is not None:
            self.terms.append((deepcopy(r), deepcopy(s)))

    @staticmethod
    def from_tuples(list_of_tuples: Iterable[tuple[CoefT, BasisT]]) -> Module[CoefT, BasisT]:
        """Return the sum of the terms (r, s)."""
        m: Module[CoefT, BasisT] = Module()
        m.extend(list_of_tuples)
        return m

    def to_tuple(self) -> list[tuple[CoefT, BasisT]]:
        """Return the list of terms (r, s) with r ≠ 0, sorted by s."""
        return [(r, s) for r, s in sorted(self.terms, key=lambda term: term[1]) if r]

    def copy(self) -> Module[CoefT, BasisT]:
        """Return a deep copy."""
        return deepcopy(self)

    # Terms

    def index(self, s: BasisT) -> int | None:
        """Return the index of the term with the basis element ``s``, or None if there is none."""
        for i, (_, basis_element) in enumerate(self.terms):
            if basis_element == s:
                return i
        return None

    def __contains__(self, s: BasisT) -> bool:
        """Return True if there is a term with the basis element ``s`` (its coefficient can be 0)."""
        return self.index(s) is not None

    def __iter__(self) -> Iterator[tuple[CoefT, BasisT]]:
        """Iterate over the terms (r, s)."""
        return iter(self.terms)

    def __getitem__(self, s: BasisT) -> CoefT:
        """Return the coefficient of the basis element ``s``.

        Raises:
            KeyError: If there is no such term.
        """
        i = self.index(s)
        if i is None:
            raise KeyError(f"Basis element {s!r} not in module.")
        return self.terms[i][0]

    def __setitem__(self, s: BasisT, m: Module[CoefT, BasisT]) -> None:
        """Substitute the basis element ``s`` by the module element ``m``.

        Raises:
            KeyError: If there is no term with the basis element ``s``.
        """
        r = self[s]
        del self.terms[self.index(s)]
        self.extend([(coefficient * r, basis_element) for coefficient, basis_element in m])

    def append(self, r: CoefT | tuple[CoefT, BasisT], s: BasisT | None = None) -> None:
        """Add the term rs, given as ``append(r, s)`` or ``append((r, s))``."""
        if s is None:
            r, s = r
        i = self.index(s)
        if i is None:
            self.terms.append((r, s))
        else:
            self.terms[i] = (self.terms[i][0] + r, self.terms[i][1])

    def extend(self, module_element: Iterable[tuple[CoefT, BasisT]]) -> None:
        """Add multiple terms (r, s)."""
        for r, s in module_element:
            self.append(r, s)

    def filter(self, filter_function: Callable[[BasisT], bool]) -> list[BasisT]:
        """Return the list of basis elements s for which ``filter_function(s)`` is True."""
        return [s for _, s in self.terms if filter_function(s)]

    def sort(self) -> None:
        """Sort the terms by basis elements."""
        self.terms.sort(key=lambda term: term[1])

    # Addition

    def __iadd__(self, other: Module[CoefT, BasisT] | tuple[CoefT, BasisT]) -> Module[CoefT, BasisT]:
        """Add a module element or a term (r, s)."""
        if isinstance(other, tuple):
            self.append(*other)
        elif isinstance(other, Module):
            self.extend(other)
        else:
            raise ValueError(f"Cannot add type {type(other)} to module instance.")
        return self

    def __isub__(self, other: Module[CoefT, BasisT] | tuple[CoefT, BasisT]) -> Module[CoefT, BasisT]:
        """Subtract a module element or a term (r, s)."""
        if isinstance(other, tuple):
            self.append(-other[0], other[1])
        elif isinstance(other, Module):
            self.extend((-r, s) for r, s in other)
        else:
            raise ValueError(f"Cannot subtract type {type(other)} from module instance.")
        return self

    def __add__(self, other: Module[CoefT, BasisT] | tuple[CoefT, BasisT]) -> Module[CoefT, BasisT]:
        m = self.copy()
        m += other
        return m

    def __sub__(self, other: Module[CoefT, BasisT] | tuple[CoefT, BasisT]) -> Module[CoefT, BasisT]:
        m = self.copy()
        m -= other
        return m

    def __radd__(self, other) -> Module[CoefT, BasisT]:
        """Return ``other + self``, where ``other`` can be 0, so that ``sum()`` works."""
        return self.copy() if other == 0 else self + other

    def __rsub__(self, other) -> Module[CoefT, BasisT]:
        """Return ``other - self``, where ``other`` can be 0."""
        return -self if other == 0 else -self + other

    def __neg__(self) -> Module[CoefT, BasisT]:
        m = self.copy()
        m.terms = [(-r, s) for r, s in m]
        return m

    # Multiplication and division by a scalar

    @staticmethod
    def _check_scalar(r) -> None:
        """Raise an error if ``r`` is a module element."""
        if isinstance(r, Module):
            raise ValueError("Module can only be multiplied or divided by scalars.")

    def __imul__(self, r: CoefT) -> Module[CoefT, BasisT]:
        self._check_scalar(r)
        self.terms = [(coefficient * r, s) for coefficient, s in self]
        return self

    def __itruediv__(self, r: CoefT) -> Module[CoefT, BasisT]:
        self._check_scalar(r)
        self.terms = [(coefficient / r, s) for coefficient, s in self]
        return self

    def __ifloordiv__(self, r: CoefT) -> Module[CoefT, BasisT]:
        self._check_scalar(r)
        self.terms = [(coefficient // r, s) for coefficient, s in self]
        return self

    def __mul__(self, r: CoefT) -> Module[CoefT, BasisT]:
        m = self.copy()
        m *= r
        return m

    def __rmul__(self, r: CoefT) -> Module[CoefT, BasisT]:
        return self * r

    def __truediv__(self, r: CoefT) -> Module[CoefT, BasisT]:
        m = self.copy()
        m /= r
        return m

    def __floordiv__(self, r: CoefT) -> Module[CoefT, BasisT]:
        m = self.copy()
        m //= r
        return m

    # Comparison

    def __eq__(self, other: object) -> bool:
        """Return True if the elements are equal, regardless of the order of terms and zero coefficients."""
        if not isinstance(other, Module):
            return NotImplemented
        return self.to_tuple() == other.to_tuple()

    def __repr__(self) -> str:
        return " + ".join(f"{r} [{s}]" for r, s in self).replace(" + -", " -")
