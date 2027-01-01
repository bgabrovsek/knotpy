import random
from fractions import Fraction
from itertools import pairwise

import pytest
import sympy as sp

import knotpy as kp
from knotpy.drawing.draw_tangle import GAP, TangleProduct, TangleSum, integral, to_zigzag


def code(tangle):
    """Rooted code of a tangle, equal for two tangles iff the diagrams are equal up to the names of the nodes."""
    leaves = {
        inst.attr["tangle_endpoint"]: node for node, inst in tangle.nodes.items() if "tangle_endpoint" in inst.attr
    }
    assert sorted(leaves) == [0, 1, 2, 3]
    index, start, result = {}, {}, []
    for i in range(4):
        queue = [(leaves[i], 0)]
        while queue:
            node, position = queue.pop(0)
            if node in index:
                continue
            index[node], degree = len(index), tangle.degree(node)
            # positions are relative to the first visit, the parity tells which arc is under
            start[node] = position
            queue += [tuple(tangle.nodes[node][(position + j) % degree]) for j in range(degree)]
    for node in index:
        inst, degree = tangle.nodes[node], tangle.degree(node)
        twins = [tangle.nodes[node][(start[node] + j) % degree] for j in range(degree)]
        result.append((
            type(inst).__name__,
            start[node] % 2 if degree == 4 else inst.attr.get("tangle_endpoint"),
            [(index[ep.node], (ep.position - start[ep.node]) % tangle.degree(ep.node)) for ep in twins],
        ))
    return result, len(tangle) - len(index)


def tangle_of_expression(expr):
    """Evaluate an expression of the drawing module by the operations on diagrams."""
    if isinstance(expr, int):
        return kp.integer_tangle(expr)
    operation = kp.tangle_product if isinstance(expr, TangleProduct) else kp.tangle_sum
    return operation(*(tangle_of_expression(term) for term in expr))


def tangle_of_drawing(expr):
    """Read the diagram from the polylines of the drawing. The under-arcs have gaps at the crossings."""
    zz = to_zigzag(expr)
    corners = [zz.NW, zz.SW, zz.SE, zz.NE]
    segments = [segment for line in zz.lines for segment in pairwise(line)]
    ends = [z for line in zz.lines for z in (line[0], line[-1])]
    gaps = [z for z in ends if min(abs(z - c) for c in corners) > 1e-6]

    # a gap has two ends, the crossing is between them
    centers = {}
    while gaps:
        z = gaps.pop()
        w = min(gaps, key=lambda w: abs(abs(w - z) - GAP * 2**0.5))
        gaps.remove(w)
        centers[(z + w) / 2] = z, w

    k = kp.PlanarDiagram()
    for i in range(4):
        k.add_vertex(i, degree=1, tangle_endpoint=i)
    under = {}
    for center, (z, w) in centers.items():
        k.add_crossing(center)
        # CCW order of the four directions, which start with an under-arc
        under |= {z: (center, 0), w: (center, 2)}
        # split the over-arc at the crossing
        over = [s for s in segments if abs(s[0] - center) + abs(s[1] - center) - abs(s[1] - s[0]) < 1e-6]
        middle = [s for s in over if center not in s]
        assert len(middle) == 1
        segments.remove(middle[0])
        segments += [(middle[0][0], center), (center, middle[0][1])]

    def end_of(z, previous):
        """Return the endpoint (node, position) at the point z, or None if z is an inner point of an arc."""
        if z in centers:
            direction = (previous - z) / (centers[z][0] - z)
            return z, 1 if direction.imag > 0 else 3
        if z in under:
            return under[z]
        distances = [abs(z - c) for c in corners]
        return (distances.index(min(distances)), 0) if min(distances) < 1e-6 else None

    unused = list(segments)
    while unused:
        start = next(((a, b) for s in unused for a, b in (s, s[::-1]) if end_of(a, b)), None)
        if start is None:
            break  # only closed curves are left
        a, b = start
        first = end_of(a, b)
        while True:
            unused.remove((a, b) if (a, b) in unused else (b, a))
            if last := end_of(b, a):
                break
            a, b = b, next(p if q == b else q for p, q in unused if b in (p, q))
        k.set_arc((first, last))
    return k


def random_expression(depth):
    if depth == 0:
        return integral(random.choice([-2, -1, 1, 2, 3]))
    operation = random.choice([TangleSum, TangleProduct])
    return operation(random_expression(random.randrange(depth)), random_expression(random.randrange(depth)))


def test_agrees_with_drawing():
    random.seed(0)
    expressions = [1, -1, integral(3), TangleProduct(1, 0), integral(3) * 0, integral(3) * 0 + integral(2)]
    expressions += [random_expression(3) for _ in range(60)]
    for expr in expressions:
        drawn = tangle_of_drawing(expr)
        assert kp.sanity_check(drawn)
        assert code(drawn) == code(tangle_of_expression(expr)), expr


def determinant(k):
    """Return the determinant, which is the absolute value of the Jones polynomial at t = -1."""
    polynomial = kp.jones(k)
    (variable,) = polynomial.free_symbols or {sp.Symbol("t")}
    return round(abs(complex(polynomial.subs(variable, -1).evalf())))


def random_fraction():
    return Fraction(random.choice([-1, 1]) * random.randint(1, 12), random.randint(1, 12))


def test_elementary_tangles():
    assert code(kp.integer_tangle(1)) != code(kp.integer_tangle(-1)) == code(kp.mirror(kp.integer_tangle(1)))
    for n in range(-4, 5):
        k = kp.integer_tangle(n)
        assert kp.sanity_check(k)
        assert k.number_of_crossings == abs(n)
        assert kp.is_integer_tangle(k)
        assert code(k) == code(kp.rational_tangle(n))
    zero, infinity = kp.rational_tangle(0), kp.rational_tangle(1, 0)
    assert kp.number_of_link_components(kp.numerator_closure(zero)) == 2
    assert kp.number_of_link_components(kp.denominator_closure(zero)) == 1
    assert kp.number_of_link_components(kp.numerator_closure(infinity)) == 1
    assert kp.number_of_link_components(kp.denominator_closure(infinity)) == 2
    # the sum of two tangles ∞ has a closed component
    assert kp.number_of_disjoint_components(kp.tangle_sum(infinity, infinity)) == 3
    a = kp.rational_tangle(5, 3)
    assert code(a) == code(kp.tangle_sum(zero, a)) == code(kp.tangle_sum(a, zero)) == code(kp.tangle_sum(a))


def test_rational_tangles():
    random.seed(0)
    for _ in range(25):
        p = random_fraction()
        a = kp.rational_tangle(p)
        assert kp.is_alternating(kp.numerator_closure(a))
        assert code(kp.mirror(a)) == code(kp.rational_tangle(-p))
        assert code(kp.tangle_product(a, kp.integer_tangle(0))) == code(kp.rational_tangle(1 / p))
        assert determinant(kp.numerator_closure(a)) == abs(p.numerator)
        assert determinant(kp.denominator_closure(a)) == p.denominator


def test_sum_and_product_of_rational_tangles():
    """The numerator closure of p/q + r/s has the determinant abs(ps + qr)."""
    random.seed(0)
    for _ in range(12):
        p, q = random_fraction(), random_fraction()
        a, b = kp.rational_tangle(p), kp.rational_tangle(q)
        closures = [kp.numerator_closure(kp.tangle_sum(a, b)), kp.numerator_closure(kp.tangle_product(a, b))]
        assert kp.sanity_check(closures)
        assert determinant(closures[0]) == abs((p + q) * p.denominator * q.denominator)
        assert determinant(closures[1]) == abs((1 / p + q) * p.numerator * q.denominator)


def test_invalid_fraction():
    for args, error in (((0, 0), ValueError), ((0.5,), TypeError)):
        with pytest.raises(error):
            kp.rational_tangle(*args)


def test_clockwise_numbering():
    """A flipped tangle is numbered in the other direction."""
    a, b = kp.rational_tangle(7, 3), kp.rational_tangle(5, 2)
    # the flip through the line NW-SE changes the fraction p to -1/p
    assert kp.identify(kp.numerator_closure(kp.flip(a))) == kp.identify(kp.numerator_closure(kp.rational_tangle(-3, 7)))
    assert kp.identify(kp.compose_tangles(a, kp.flip(b))) == kp.identify(kp.numerator_closure(kp.tangle_sum(a, b)))


def test_decompositions():
    for name in ("6_2", "6_3", "8_10", "9_21"):
        for a, b in kp.tangle_decompositions(kp.knot(name)):
            before = str(a), str(b)
            assert kp.sanity_check([kp.tangle_sum(a, b), kp.tangle_product(a, b)])
            # one of the tangles is numbered in the CW order
            k = kp.numerator_closure(kp.tangle_sum(a, kp.flip(b)))
            assert kp.identify(k) == name
            assert (str(a), str(b)) == before


def test_orientation():
    one = kp.integer_tangle(1)
    for a in kp.orientations(one):
        for b in kp.orientations(one):
            directions = [
                {k.nodes[v].attr["tangle_endpoint"]: type(k.nodes[v][0]) for v in k.vertices}
                for k in (a, b)
            ]
            if directions[0][3] is directions[1][0] or directions[0][2] is directions[1][1]:
                with pytest.raises(ValueError):
                    kp.tangle_sum(a, b)
            else:
                assert kp.sanity_check(kp.tangle_sum(a, b))


def test_not_a_tangle():
    a = kp.integer_tangle(1)
    leaves = {inst.attr["tangle_endpoint"]: node for node, inst in a.nodes.items() if "tangle_endpoint" in inst.attr}
    a.nodes[leaves[0]].attr["tangle_endpoint"], a.nodes[leaves[1]].attr["tangle_endpoint"] = 1, 0
    for k in (a, kp.knot("3_1")):
        for function in (kp.tangle_sum, kp.numerator_closure, kp.denominator_closure):
            with pytest.raises(ValueError):
                function(k)


CONWAY_NOTATIONS = {
    "3": "3_1", "2 2": "4_1", "5": "5_1", "3 2": "5_2", "4 2": "6_1", "3 1 2": "6_2", "2 1 1 2": "6_3", "7": "7_1",
    "5 2": "7_2", "4 3": "7_3", "3 1 3": "7_4", "3 2 2": "7_5", "2 2 1 2": "7_6", "2 1 1 1 2": "7_7",
    "3,3,2": "8_5", "3,2 1,2": "8_10", "2 1,2 1,2": "8_15", "3,3,2-": "8_19", "3,2 1,2-": "8_20", "2 1,2 1,2-": "8_21",
    "3,3,2+": "9_16", "2 2,2 1,2": "9_25", "3,3,3": "9_35", "2 2,3,2": "9_36", "3,3,2 1-": "9_46",
    "[4;3;3-]": "10_139", "(3,2)(3,2)": "10_79", "[(3;2) (2 1;2)]": "10_80", "(3,2)-(3,2)": "10_152",
    "(3,2)-(2 1,2)": "10_153", "-(2 1,2) (2 1,2)": "10_154",
    "2": "L2a_1", "4": "L4a_1", "2 1 2": "L5a_1",
}  # fmt: skip


def test_conway_notation():
    for notation, name in CONWAY_NOTATIONS.items():
        k = kp.from_conway_notation(notation)
        assert kp.sanity_check(k)
        assert kp.identify(k).rstrip("*") == name, notation
    assert code(kp.tangle_from_conway_notation("3 2")) == code(kp.rational_tangle(7, 3))
    assert code(kp.tangle_from_conway_notation("-3 -2")) == code(kp.rational_tangle(-7, 3))
    assert code(kp.tangle_from_conway_notation("2 0")) == code(kp.rational_tangle(1, 2))
    assert kp.from_conway_notation("3,2,2++").number_of_crossings == 9


def test_invalid_conway_notation():
    for notation in ("", "3,", ",3", "(3,2", "3)", "3+-", "3,2+,2", "a", "()", "-", ".2.2", "8*", "2:2:20"):
        with pytest.raises(ValueError):
            kp.from_conway_notation(notation)
