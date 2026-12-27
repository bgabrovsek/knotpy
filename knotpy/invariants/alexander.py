"""Alexander polynomial and multivariable Alexander polynomial."""

from __future__ import annotations

__all__ = ["alexander", "multivariable_alexander", "alexander_multivariable"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections.abc import Hashable, Iterable, Sequence
from itertools import combinations

import sympy as sp
from sympy.polys.matrices import DomainMatrix

from knotpy.algorithms.components_link import link_components_endpoints
from knotpy.algorithms.orientation import orient
from knotpy.algorithms.topology import overstrands
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, Vertex
from knotpy.classes.planardiagram import Diagram, OrientedPlanarDiagram
from knotpy.invariants._symbols import _t, _x, _y, _z
from knotpy.invariants.fundamental_group import alexander_fox_matrix, fundamental_group
from knotpy.invariants.homflypt import homflypt
from knotpy.utils.laurent import normalize_laurent, normalize_symmetric


def alexander(k: Diagram, symmetric: bool = False) -> sp.Expr:
    """Return the Alexander polynomial Δ of a knot or link in the variable t.

    It is computed from the HOMFLY-PT polynomial by the substitution x = 1, y = -1, z = t^(-1/2) - t^(1/2).

    Args:
        k: Diagram of a knot or link. If it is unoriented, an orientation is chosen.
        symmetric: If True, return the symmetric form with Δ(t⁻¹) = ±Δ(t), otherwise the lowest exponent is 0.

    Example:
        >>> import knotpy as kp
        >>> kp.alexander(kp.knot("3_1"))
        t**2 - t + 1
        >>> kp.alexander(kp.knot("3_1"), symmetric=True)
        t - 1 + 1/t
    """
    half = sp.Rational(1, 2)
    polynomial = sp.expand(homflypt(k, variables="xyz").subs({_x: 1, _y: -1, _z: _t ** -half - _t ** half}))
    return normalize_symmetric(polynomial) if symmetric else normalize_laurent(polynomial, variables=[_t])


def collapse_generators_by_components(
    matrix: sp.Matrix,
    generators: dict[Endpoint, Hashable],
    components: Sequence[Iterable[Endpoint]],
) -> tuple[sp.Matrix, list[sp.Symbol]]:
    """Substitute the generators of the i-th component by tᵢ.

    Args:
        matrix: Matrix of Fox derivatives.
        generators: Dictionary {endpoint: generator}.
        components: Endpoints of each component.

    Returns:
        tuple: The new matrix and the list of variables t1, t2, ...
    """
    variables = [sp.Symbol(f"t{i + 1}") for i in range(len(components))]
    substitution = {
        generators[ep].array_form[0][0]: t for t, endpoints in zip(variables, components) for ep in endpoints
    }
    return matrix.applyfunc(lambda e: e.subs(substitution)), variables


def clear_denominators_by_columns(
    matrix: sp.Matrix, variables: Iterable[sp.Symbol]
) -> tuple[sp.Matrix, list[sp.Expr]]:
    """Multiply the columns by monomials, so that Laurent polynomials become polynomials.

    Returns:
        tuple: The new matrix and the list of monomials.
    """
    variables = list(variables)
    monomials = []
    for j in range(matrix.cols):
        denominators = [sp.fraction(sp.together(e))[1].as_powers_dict() for e in matrix.col(j)]
        monomials.append(sp.prod(v ** max((d.get(v, 0) for d in denominators), default=0) for v in variables))
    return sp.Matrix(matrix.rows, matrix.cols, lambda i, j: sp.expand(matrix[i, j] * monomials[j])), monomials


def _is_closed_overstrand(k: OrientedPlanarDiagram, strand: Iterable[Endpoint]) -> bool:
    """Return True if the overstrand is a component without undercrossings."""
    return not any(
        isinstance(k.nodes[ep.node], Vertex) or (isinstance(k.nodes[ep.node], Crossing) and ep.position % 2 == 0)
        for ep in strand
    )


def multivariable_alexander(k: Diagram) -> sp.Expr:
    """Return the multivariable Alexander polynomial of a link in variables t1, t2, ..., one for each component.

    It is the greatest common divisor of the (n-1)×(n-1) minors of the n×n matrix of Fox derivatives of the Wirtinger
    presentation. The polynomial is normalized up to multiplication by monomials ±t1ⁱt2ʲ... and permutations of the
    variables. It is 0 for split links.

    Args:
        k: Diagram of a knot or link. If it is unoriented, an orientation is chosen.

    Example:
        >>> import knotpy as kp
        >>> kp.multivariable_alexander(kp.link("L5a_1"))
        t1*t2 - t1 - t2 + 1
    """
    k = k if k.is_oriented() else orient(k)

    strands = overstrands(k)
    if any(_is_closed_overstrand(k, strand) for strand in strands):
        # the component lies above the others
        return sp.Integer(1 if len(strands) == 1 else 0)

    G, generators = fundamental_group(k, return_dict=True)
    matrix, variables = collapse_generators_by_components(
        alexander_fox_matrix(G), generators, link_components_endpoints(k)
    )
    matrix, _ = clear_denominators_by_columns(matrix, variables)
    ring = sp.ZZ[tuple(variables)]
    matrix = DomainMatrix.from_Matrix(matrix).convert_to(ring)

    n = len(G.relators)
    all_rows = combinations(range(n), n - 1)
    if not k.virtual_crossings:
        # one of the relators follows from the others
        all_rows = [tuple(range(n - 1))]

    gcd = sp.Poly(0, *variables, domain=sp.ZZ)
    for rows in all_rows:
        for columns in combinations(range(matrix.shape[1]), n - 1):
            minor = matrix.extract(rows, columns).det() if n > 1 else 1
            gcd = gcd.gcd(sp.Poly(ring.to_sympy(ring(minor)), *variables, domain=sp.ZZ).terms_gcd()[1])
            if gcd.is_ground and abs(gcd.LC()) == 1:
                return sp.Integer(1)

    return normalize_laurent(
        gcd.as_expr(), variables, allow_variable_permutation=True, allow_polynomial_sign_change=True
    )


alexander_multivariable = multivariable_alexander
