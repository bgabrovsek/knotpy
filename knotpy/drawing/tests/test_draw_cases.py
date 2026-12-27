import matplotlib.pyplot as plt
import pytest

import knotpy as kp

show_drawing = False


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def test_oriented():
    a = kp.knot("+3_1")
    kp.draw(a, show=show_drawing)

def test_connected_sum():
    a = kp.knot("3_1")
    b = kp.knot("4_1")
    c = kp.connected_sum(a, b)
    kp.draw(c, show=show_drawing)

def test_disjoint_union():
    a = kp.knot("3_1")
    b = kp.knot("4_1")
    c = kp.disjoint_union(a, b)
    kp.draw(c, show=show_drawing)

def test_trivial():
    a = kp.knot("unknot")
    kp.draw(a, show=show_drawing)

def test_trivial_oriented():
    a = kp.knot("unknot")
    a = kp.orient(a)
    kp.draw(a, show=show_drawing)

def test_trivial_disjoint_union():
    a = kp.knot("unknot")
    b = kp.knot("unknot")
    c = kp.disjoint_union(a, b)
    kp.draw(c, show=show_drawing)

    a = kp.knot("unknot")
    b = kp.knot("trefoil")
    c = kp.disjoint_union(a, b)
    kp.draw(c, show=show_drawing)


def test_knot():
    a = kp.knot("6_2")
    kp.draw(a, show=show_drawing, label_endpoints=True, label_nodes=True)


def _add_kinks(k, endpoints):
    for endpoint in endpoints:
        k = kp.reidemeister_1_add_kink(k, (k.endpoint_from_pair(endpoint), 1))
    return k

def test_kinks():
    a = _add_kinks(kp.knot("6_2"), [("f", 3), ("d", 0), ("a", 0), ("f", 1), ("a", 2), ("d", 1)])
    kp.draw(a, show=show_drawing, label_endpoints=True, label_nodes=True)

def test_kinks_same_arc():
    a = _add_kinks(kp.knot("6_2"), [("f", 3), ("g", 3)])
    kp.draw(a, show=show_drawing, label_endpoints=True, label_nodes=True)

def test_one_kink():
    a = _add_kinks(kp.knot("6_2"), [("f", 3)])
    kp.draw(a, show=show_drawing, label_endpoints=True, label_nodes=True)

def test_draw_knotoid_simple():
    k = kp.from_pd_notation("V[1],X[3,2,4,1],X[2,5,3,4],V[5]")
    assert kp.sanity_check(k)
    kp.draw(k, show=show_drawing, show_circle_packing=True)

if __name__ == '__main__':
    test_oriented()
    test_disjoint_union()
    test_connected_sum()
    test_trivial()
    test_trivial_oriented()
    test_trivial_disjoint_union()
    test_knot()
    test_kinks()
    test_kinks_same_arc()
    test_one_kink()
    test_draw_knotoid_simple()
