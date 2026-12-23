"""Standard names for oriented links (orientation classes by canonical diagram)."""

from contextlib import redirect_stdout
from io import StringIO

import knotpy as kp
from knotpy.tables.link import _normalize_link_name


def _identify(diagram):
    diagram = diagram.copy()
    diagram.attr.pop("name", None)
    with redirect_stdout(StringIO()):
        return kp.identify(diagram, with_color=False)


def test_normalize_link_name():
    assert _normalize_link_name("L2a_1-+") == "L2a_1+-"   # global reversal
    assert _normalize_link_name("L2a_1--") == "L2a_1++"
    assert _normalize_link_name("L5a_1+-") == "L5a_1++"   # two stored rows, same diagram
    assert _normalize_link_name("L6a_4--+") == "L6a_4+++"
    assert _normalize_link_name("L2a_1*++") == "L2a_1+-"  # mirror equals another orientation
    assert _normalize_link_name("L2a_1*") == "L2a_1"      # unoriented amphicheiral diagram
    assert _normalize_link_name("L8n_3*--+") == "L8n_3*--+"
    assert _normalize_link_name("L2a_1+++") is None       # wrong number of components
    assert _normalize_link_name("L2a_99") is None


def test_equivalent_names_give_equal_diagrams():
    for name in ["L2a_1-+", "L5a_1+-", "L6a_4--+", "L2a_1*++"]:
        assert kp.link(name) == kp.link(_normalize_link_name(name))


def test_identify_all_orientations_and_mirrors():
    # every one of the 2^(c+1) names of a link is identified by its standard name
    for base in ["L2a_1", "L6a_4", "L6n_1", "L7a_7", "L8n_3"]:
        diagram = kp.link(base + "+")
        components = len(diagram.name) - len(base)
        for mirror in ("", "*"):
            for i in range(2 ** components):
                signs = "".join("-" if i >> j & 1 else "+" for j in range(components))
                name = base + mirror + signs
                assert _identify(kp.link(name)) == _normalize_link_name(name), name


def test_identify_oriented_links_with_mirrors():
    for diagram in kp.links(crossings=range(9), oriented=True, mirror=True):
        assert _identify(diagram) == diagram.name


def test_links_are_distinct_classes():
    diagrams = kp.links(crossings=range(9), oriented=True, mirror=True)
    canonical = [kp.canonical(d) for d in diagrams]
    assert len(set(canonical)) == len(canonical)


def test_11_crossing_table():
    assert kp.link("L11a_1").name == "L11a_1"
    assert kp.link("L11a_1+-").name == "L11a_1+-"
    assert all(d.number_of_crossings == 11 for d in kp.links(11))
