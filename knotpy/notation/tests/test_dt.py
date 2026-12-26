"""Tests of the Dowker-Thistlethwaite notation."""

import pytest

import knotpy as kp
from knotpy.algorithms.sanity import sanity_check
from knotpy.classes.planardiagram import OrientedPlanarDiagram, PlanarDiagram

# https://knotinfo.org
KNOTINFO = {
    "3_1": [4, 6, 2],
    "4_1": [4, 6, 8, 2],
    "5_1": [6, 8, 10, 2, 4],
    "5_2": [4, 8, 10, 2, 6],
    "6_1": [4, 8, 12, 10, 2, 6],
    "6_2": [4, 8, 10, 12, 2, 6],
    "6_3": [4, 8, 10, 2, 12, 6],
    "7_1": [8, 10, 12, 14, 2, 4, 6],
    "7_2": [4, 10, 14, 12, 2, 8, 6],
    "7_3": [6, 10, 12, 14, 2, 4, 8],
    "7_4": [6, 10, 12, 14, 4, 2, 8],
    "7_5": [4, 10, 12, 14, 2, 8, 6],
    "7_6": [4, 8, 12, 2, 14, 6, 10],
    "7_7": [4, 8, 10, 12, 2, 14, 6],
    "8_1": [4, 10, 16, 14, 12, 2, 8, 6],
    "8_2": [4, 10, 12, 14, 16, 2, 6, 8],
    "8_3": [6, 12, 10, 16, 14, 4, 2, 8],
    "8_4": [6, 10, 12, 16, 14, 4, 2, 8],
    "8_5": [6, 8, 12, 2, 14, 16, 4, 10],
    "8_6": [4, 10, 14, 16, 12, 2, 8, 6],
    "8_7": [4, 10, 12, 14, 2, 16, 6, 8],
    "8_8": [4, 8, 12, 2, 16, 14, 6, 10],
    "8_9": [6, 10, 12, 14, 16, 4, 2, 8],
    "8_10": [4, 8, 12, 2, 14, 16, 6, 10],
    "8_11": [4, 10, 12, 14, 16, 2, 8, 6],
    "8_12": [4, 8, 14, 10, 2, 16, 6, 12],
    "8_13": [4, 10, 12, 14, 2, 16, 8, 6],
    "8_14": [4, 8, 10, 14, 2, 16, 6, 12],
    "8_15": [4, 8, 12, 2, 14, 6, 16, 10],
    "8_16": [6, 8, 14, 12, 4, 16, 2, 10],
    "8_17": [6, 8, 12, 14, 4, 16, 2, 10],
    "8_18": [6, 8, 10, 12, 14, 16, 2, 4],
    "8_19": [4, 8, -12, 2, -14, -16, -6, -10],
    "8_20": [4, 8, -12, 2, -14, -6, -16, -10],
    "8_21": [4, 8, -12, 2, 14, -6, 16, 10],
}

# https://linkinfo.knotinfo.org
LINKINFO = {
    "L2a1": "[{4}, {2}]",
    "L4a1": "[{6, 8}, {2, 4}]",
    "L6a4": "[{6, 8}, {10, 12}, {2, 4}]",
}


def _same_up_to_mirror(k, q):
    return kp.homflypt(k) in (kp.homflypt(q), kp.homflypt(kp.mirror(q)))


def _homflypts(k):
    """Return the HOMFLY-PT polynomials of all orientations of a link and its mirror image."""
    return {str(kp.homflypt(q)) for o in kp.orientations(k) for q in (o, kp.mirror(o))}


@pytest.mark.parametrize("name", KNOTINFO)
def test_knotinfo(name):
    k = kp.from_dt_notation(KNOTINFO[name])
    assert sanity_check(k)
    assert _same_up_to_mirror(k, kp.knot(name))
    assert kp.to_dt_notation(k) == KNOTINFO[name]
    assert kp.to_dt_notation(kp.knot(name)) == KNOTINFO[name]


@pytest.mark.parametrize("name", LINKINFO)
def test_linkinfo(name):
    k = kp.from_dt_notation(LINKINFO[name])
    assert sanity_check(k)
    assert _homflypts(k) == _homflypts(PlanarDiagram(name))
    assert _homflypts(kp.from_dt_notation(kp.to_dt_notation(k))) == _homflypts(k)


def test_formats():
    k = kp.from_dt_notation([4, 6, 2])
    for notation in ("[4, 6, 2]", "4 6 2", "{4,6,2}", "[(4,6,2)]", (4, 6, 2), [[4, 6, 2]], [-4, -6, -2]):
        assert kp.to_dt_notation(kp.from_dt_notation(notation)) == [4, 6, 2]
    assert kp.from_dt_notation("[4, 6, 2]") == k
    assert kp.from_notation_dispatcher("DT")("4 6 2") == k
    assert kp.to_notation_dispatcher("Dowker-Thistlethwaite")(k) == [4, 6, 2]


def test_empty_diagram():
    assert len(kp.from_dt_notation([])) == len(kp.from_dt_notation("[]")) == 0
    assert kp.to_dt_notation(PlanarDiagram()) == []


def test_kinks():
    k = kp.from_dt_notation([2])
    assert len(k) == 1 and sanity_check(k)
    assert kp.to_dt_notation(k) == [2]


@pytest.mark.parametrize(
    "notation", ([4, 6], [4, 6, 6], [3, 6, 2], [2, 0], [[4, 6, 2], []], "4 a 2", "[4, 6, 2", "[4, 6] 2", [1.5], [None])
)
def test_invalid_notation(notation):
    with pytest.raises(ValueError):
        kp.from_dt_notation(notation)


def test_notation_without_a_planar_diagram():
    with pytest.raises(ValueError, match="planar"):
        kp.from_dt_notation([4, 6, 8, 10, 2])


def test_oriented():
    k = kp.from_dt_notation([4, 8, 10, 14, 2, 16, 6, 12], oriented=True)  # 8_14
    assert isinstance(k, OrientedPlanarDiagram) and sanity_check(k)
    assert kp.to_dt_notation(k) == [4, 8, 10, 14, 2, 16, 6, 12]

    k = kp.from_dt_notation("[{6, 8}, {2, 4}]", oriented=True)
    q = kp.from_dt_notation(kp.to_dt_notation(k), oriented=True)
    assert _same_up_to_mirror(k, q)


def test_does_not_change_the_diagram():
    k = kp.knot("5_2")
    copy = k.copy()
    kp.to_dt_notation(k)
    assert k == copy


@pytest.mark.parametrize("node", ("vertex", "virtual crossing"))
def test_other_nodes(node):
    k = PlanarDiagram()
    if node == "vertex":
        k.add_vertex("a")
        k.set_arc((("a", 0), ("a", 1)))
    else:
        k.add_virtual_crossing("a")
        k.set_arcs_from([(("a", 0), ("a", 1)), (("a", 2), ("a", 3))])
    with pytest.raises(ValueError):
        kp.to_dt_notation(k)
