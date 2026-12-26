"""Normalization of (Laurent) polynomials in SymPy."""

from __future__ import annotations

import re
from itertools import permutations, product
from typing import Iterable, Optional

import sympy as sp

__all__ = [
    "reciprocal",
    "normalize_laurent",
    "extract_variables",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


def reciprocal(expr: sp.Expr, var: sp.Symbol | str) -> sp.Expr:
    """Return f(x⁻¹) for a polynomial f(x), where x is the variable ``var``."""
    if isinstance(var, str):
        var = sp.symbols(var)
    return sp.expand(expr.subs(var, var ** (-1)))


def extract_variables(expr: sp.Expr, prefix: Optional[str] = None) -> list[sp.Symbol]:
    """Return the indexed variables (t1, t2, x10, ...) of an expression, sorted by name and index.

    Args:
        expr: SymPy expression.
        prefix: If given, return only the variables with this name, e.g. ``"t"`` for t1, t2, ...
    """
    extracted = []
    for symbol in expr.free_symbols:
        m = re.fullmatch(r"([A-Za-z_]+)(\d+)", symbol.name)
        if m and prefix in (None, m[1]):
            extracted.append((m[1], int(m[2]), symbol))

    return [symbol for _, _, symbol in sorted(extracted, key=lambda t: t[:2])]


def laurent_to_tuples(
    expr: sp.Expr | sp.Poly,
    variables: Optional[Iterable[sp.Symbol] | sp.Symbol] = None,
) -> tuple[list[tuple[tuple[sp.Rational, ...], sp.Expr]], tuple[sp.Symbol, ...]]:
    """Return the terms of a Laurent polynomial as pairs (exponents, coefficient).

    Args:
        expr: Laurent polynomial. The exponents can also be rational.
        variables: Variables of the polynomial, all symbols by default. Other symbols are part of
            the coefficients.

    Returns:
        tuple: List of terms and the tuple of variables, sorted by name. The exponents follow this order.

    Raises:
        ValueError: If an exponent is not rational.

    Example:
        >>> x, y = sp.symbols("x y")
        >>> laurent_to_tuples(3*x**2/y + 1)
        ([((0, 0), 1), ((2, -1), 3)], (x, y))
    """
    expr = expr.as_expr() if isinstance(expr, sp.Poly) else sp.sympify(expr)
    expr = sp.expand(expr)

    if variables is None:
        variables = expr.free_symbols
    elif isinstance(variables, sp.Symbol):
        variables = (variables,)
    variables = tuple(sorted(variables, key=str))

    if expr.is_number:
        return [((sp.Integer(0),) * len(variables), expr)], variables

    terms: dict[tuple[sp.Rational, ...], sp.Expr] = {}
    for term in sp.Add.make_args(expr):
        powers = term.as_powers_dict()
        exponents = []
        coefficient = term
        for v in variables:
            e = powers.get(v, sp.Integer(0))
            if not e.is_Rational:
                e = sp.nsimplify(e)
            if not e.is_Rational:
                raise ValueError(f"Non-rational exponent {e} for variable {v} in term {term}")
            exponents.append(e)
            coefficient /= v ** e
        exponents = tuple(exponents)
        terms[exponents] = terms.get(exponents, 0) + sp.simplify(coefficient)

    return list(terms.items()), variables


def tuples_to_laurent(
    pairs: Iterable[tuple[tuple[sp.Rational, ...], sp.Expr]],
    variables: Optional[Iterable[sp.Symbol] | sp.Symbol] = None,
) -> sp.Expr:
    """Return the Laurent polynomial with the given terms, the inverse of :func:`laurent_to_tuples`.

    Args:
        pairs: Pairs (exponents, coefficient).
        variables: Variables, in the order of the exponents. Can be omitted for constants.

    Raises:
        ValueError: If the number of exponents differs from the number of variables.
    """
    if variables is None:
        variables = ()
    elif isinstance(variables, sp.Symbol):
        variables = (variables,)
    variables = tuple(variables)

    terms = []
    for exponents, coefficient in pairs:
        if len(exponents) != len(variables):
            raise ValueError(
                f"Exponent length {len(exponents)} does not match number of variables {len(variables)}."
            )
        term = sp.sympify(coefficient)
        for v, e in zip(variables, exponents):
            term *= v ** sp.Rational(e)
        terms.append(term)

    return sp.expand(sp.Add(*terms))


def normalize_laurent(
    expr: sp.Expr | sp.Poly,
    variables: Optional[Iterable[sp.Symbol] | sp.Symbol] = None,
    allow_variable_sign_change: bool = False,
    allow_variable_permutation: bool = False,
    allow_polynomial_sign_change: bool = False,
) -> sp.Expr:
    """Return the canonical form of a Laurent polynomial up to multiplication by a monomial.

    The polynomial is multiplied by the monomial for which the minimal exponent of each variable is 0.
    If any of the options below are used, the canonical form is the polynomial with the
    lexicographically largest sorted list of terms (exponents, coefficient) among all equivalent
    polynomials. In this case, the coefficients must be numbers.

    Args:
        expr: Laurent polynomial f.
        variables: Variables of the polynomial, all symbols by default.
        allow_variable_sign_change: Identify f(..., x, ...) and f(..., -x, ...) for each variable x.
            The exponents must be integers.
        allow_variable_permutation: Identify polynomials that differ by a permutation of variables.
        allow_polynomial_sign_change: Identify f and -f.

    Example:
        >>> x, y = sp.symbols("x y")
        >>> normalize_laurent(1/x - x*y)
        -x**2*y + 1
        >>> normalize_laurent(1/x - x*y, allow_polynomial_sign_change=True)
        x**2*y - 1
    """
    terms, variables = laurent_to_tuples(expr, variables)
    n = len(variables)

    # shift the exponents
    minimum = [min(exponents[i] for exponents, _ in terms) for i in range(n)]
    terms = [(tuple(e - m for e, m in zip(exponents, minimum)), coefficient) for exponents, coefficient in terms]

    if allow_variable_sign_change or allow_variable_permutation or allow_polynomial_sign_change:
        all_permutations = list(permutations(range(n))) if allow_variable_permutation else [range(n)]
        all_signs = list(product((1, -1), repeat=n)) if allow_variable_sign_change else [(1,) * n]
        polynomial_signs = (1, -1) if allow_polynomial_sign_change else (1,)

        terms = max(
            sorted(
                (
                    (tuple(exponents[i] for i in permutation),
                     sign * coefficient * sp.prod(s ** exponents[i] for i, s in zip(permutation, signs)))
                    for exponents, coefficient in terms
                ),
                reverse=True,
            )
            for permutation in all_permutations
            for signs in all_signs
            for sign in polynomial_signs
        )

    return tuples_to_laurent(terms, variables)


def normalize_symmetric(expr: sp.Expr, variable: Optional[sp.Symbol] = None) -> sp.Expr:
    """Return the symmetric form of a Laurent polynomial f(t) up to multiplication by ±tᵃ.

    The exponents are centered at 0 and the coefficient at the largest exponent is positive. If f(t⁻¹) and f(t)
    differ by a factor ±tᵇ, as for the Alexander polynomial, the result g satisfies g(t⁻¹) = ±g(t).
    Otherwise, the centered polynomial g is replaced by (g(t) + g(t⁻¹)) / 2.

    Args:
        expr: Laurent polynomial.
        variable: Variable t. Can be omitted if the polynomial has at most one variable.

    Raises:
        ValueError: If ``variable`` is omitted for a polynomial in several variables.

    Example:
        >>> t = sp.Symbol("t")
        >>> normalize_symmetric(-t**3 + t**2 - t)
        t - 1 + 1/t
    """
    if variable is None:
        symbols = sp.sympify(expr).free_symbols
        if len(symbols) > 1:
            raise ValueError("The variable must be given for a polynomial in several variables.")
        variable = next(iter(symbols), sp.Symbol("t"))

    terms, _ = laurent_to_tuples(expr, variable)
    exponents = [e for (e,), _ in terms]
    center = (min(exponents) + max(exponents)) / 2
    centered = {e - center: coefficient for (e,), coefficient in terms}

    if not any(all(sp.expand(c - sign * centered.get(-e, 0)) == 0 for e, c in centered.items()) for sign in (1, -1)):
        centered = {e: (centered.get(e, 0) + centered.get(-e, 0)) / 2 for f in centered for e in (f, -f)}

    leading = max((e for e, c in centered.items() if c != 0), default=0)
    sign = -1 if centered[leading].could_extract_minus_sign() else 1

    return tuples_to_laurent([((e,), sign * coefficient) for e, coefficient in centered.items()], variable)
