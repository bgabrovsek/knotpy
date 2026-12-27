"""Fundamental group of the complement and the Fox calculus."""

from __future__ import annotations

__all__ = ["fundamental_group", "fox_derivative", "alexander_fox_matrix"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from math import prod

import sympy as sp
from sympy.combinatorics.fp_groups import FpGroup
from sympy.combinatorics.free_groups import FreeGroupElement, free_group

from knotpy.algorithms.topology import overstrands
from knotpy.classes.endpoint import IngoingEndpoint
from knotpy.classes.planardiagram import OrientedPlanarDiagram


def fundamental_group(k: OrientedPlanarDiagram, return_dict: bool = False) -> FpGroup | tuple[FpGroup, dict]:
    """Return the Wirtinger presentation of the fundamental group of the complement of a knot, link or spatial graph.

    The generators are the overstrands. The relators are

    - xᵢ xⱼ xₖ⁻¹ xⱼ⁻¹ at a positive crossing and xᵢ xⱼ⁻¹ xₖ⁻¹ xⱼ at a negative crossing, where xⱼ is the over-arc, xᵢ is
      the ingoing under-arc, and xₖ is the outgoing under-arc,
    - x₁^s₁ x₂^s₂ ... at a vertex with arcs x₁, x₂, ... in the CCW order, where sᵢ = -1 if the arc is directed into the
      vertex and sᵢ = 1 otherwise.

    Args:
        k: Oriented diagram.
        return_dict: If True, return also the dictionary {endpoint: generator}.

    Raises:
        TypeError: If the diagram is unoriented.

    Example:
        >>> import knotpy as kp
        >>> G = kp.fundamental_group(kp.orient(kp.knot("3_1")))
        >>> len(G.generators), len(G.relators)
        (3, 3)
    """
    if not k.is_oriented():
        raise TypeError("The fundamental group can only be computed for oriented diagrams.")

    strands = overstrands(k)
    F, *generators = free_group(" ".join(f"x{i}" for i in range(len(strands))))
    generator = {ep: x for strand, x in zip(strands, generators) for ep in strand}

    relators = []
    for c in k.crossings:
        ingoing, over, outgoing, _ = k.endpoints[c]
        if not isinstance(ingoing, IngoingEndpoint):
            ingoing, outgoing = outgoing, ingoing
        x = generator[over] ** k.sign(c)
        relators.append(generator[ingoing] * x * generator[outgoing] ** -1 * x ** -1)

    for v in k.vertices:
        if k.degree(v) > 0:
            relators.append(
                prod((generator[ep] ** (-1 if isinstance(ep, IngoingEndpoint) else 1) for ep in k.endpoints[v]),
                     start=F.identity)
            )

    G = FpGroup(F, relators)
    return (G, generator) if return_dict else G


def fox_derivative(relator: FreeGroupElement, variable: FreeGroupElement | sp.Symbol, abelize: bool = True) -> sp.Expr:
    """Return the Fox derivative ∂r/∂x, where the generators commute.

    The derivative is given by ∂xᵢ/∂xⱼ = δᵢⱼ and ∂(uv)/∂x = ∂u/∂x + u ∂v/∂x. It follows that ∂(u⁻¹)/∂x = -u⁻¹ ∂u/∂x.

    Args:
        relator: Element of a free group.
        variable: Generator.
        abelize: Must be True, derivatives in the non-commutative group ring are not implemented.

    Raises:
        NotImplementedError: If ``abelize`` is False.

    Example:
        >>> from sympy.combinatorics.free_groups import free_group
        >>> F, x, y = free_group("x y")
        >>> fox_derivative(x * y * x**-1 * y**-1, x)
        1 - y
    """
    if not abelize:
        raise NotImplementedError("Fox derivatives in the non-commutative group ring are not implemented.")

    if isinstance(variable, FreeGroupElement):
        variable = variable.array_form[0][0]

    derivative = sp.Integer(0)
    prefix = sp.Integer(1)
    for x, exponent in relator.array_form:
        if x == variable:
            # ∂(xⁿ)/∂x = 1 + x + ... + xⁿ⁻¹ and ∂(x⁻ⁿ)/∂x = -x⁻¹ - x⁻² - ... - x⁻ⁿ
            if exponent > 0:
                derivative += prefix * sum(x ** i for i in range(exponent))
            else:
                derivative -= prefix * sum(x ** i for i in range(exponent, 0))
        prefix *= x ** exponent
    return derivative


def alexander_fox_matrix(G: FpGroup) -> sp.Matrix:
    """Return the matrix of Fox derivatives ∂rᵢ/∂xⱼ of the relators rᵢ with respect to the generators xⱼ."""
    return sp.Matrix(
        len(G.relators), len(G.generators), lambda i, j: fox_derivative(G.relators[i], G.generators[j])
    )
