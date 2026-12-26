"""Check named link HOMFLYPT lookups against direct xyz computation."""

import pytest

import knotpy as kp
from knotpy.invariants.homflypt import _homflypt_xyz_mirror
from knotpy.tables.link import (
    _link_table,
    _load_link_table,
    link_precomputed_homflypt,
)


def _computed_xyz(diagram):
    """Compute independently even if link precomputation is enabled later."""
    previous = kp.settings.use_precomputed_invariants
    try:
        kp.settings.use_precomputed_invariants = False
        return kp.homflypt(diagram, variables="xyz")
    finally:
        kp.settings.use_precomputed_invariants = previous


def _flip(signs):
    return "".join("-" if sign == "+" else "+" for sign in signs)


@pytest.mark.parametrize(
    ("base_name", "crossings", "components"),
    [
        ("L2a_1", 2, 2),
        ("L4a_1", 4, 2),
        ("L6a_5", 6, 3),
        ("L8a_21", 8, 4),
        # L10a_174 (5 components, 16 orientations) is left out to keep the test quick
        ("L11a_1", 11, 2),
    ],
)
def test_stored_orientations_reverse_and_mirror(base_name, crossings, components):
    _load_link_table()
    names = [
        name for name in _link_table[crossings]
        if name.rstrip("+-") == base_name
    ]
    assert len(names) == 2 ** (components - 1)

    for name in names:
        diagram = _link_table[crossings][name]
        signs = name[len(base_name):]
        assert len(signs) == components and signs[0] == "+"

        polynomial = link_precomputed_homflypt(diagram)
        assert polynomial is not None
        assert polynomial == _computed_xyz(diagram)

        reversed_diagram = kp.reverse(diagram, inplace=False)
        reversed_diagram.name = base_name + _flip(signs)
        assert link_precomputed_homflypt(reversed_diagram) == polynomial
        assert _computed_xyz(reversed_diagram) == polynomial

        for oriented in (diagram, reversed_diagram):
            mirrored = kp.mirror(oriented, inplace=False)
            expected_mirror = _homflypt_xyz_mirror(polynomial)
            assert link_precomputed_homflypt(mirrored) == expected_mirror
            assert _computed_xyz(mirrored) == expected_mirror


@pytest.mark.parametrize(
    ("base_name", "crossings", "components"),
    [
        ("L4a_1", 4, 2),
        ("L6a_5", 6, 3),
        ("L10a_174", 10, 5),
        ("L11a_1", 11, 2),
    ],
)
def test_unoriented_uses_all_plus_and_its_mirror(base_name, crossings, components):
    _load_link_table()
    all_plus = _link_table[crossings][base_name + "+" * components]
    expected = link_precomputed_homflypt(all_plus)

    unoriented = kp.unorient(all_plus)
    unoriented.name = base_name
    assert link_precomputed_homflypt(unoriented) == expected

    mirrored = kp.mirror(unoriented, inplace=False)
    assert link_precomputed_homflypt(mirrored) == _homflypt_xyz_mirror(expected)


def test_name_and_settings_are_checked():
    diagram = kp.link("L4a_1++")
    expected = link_precomputed_homflypt(diagram)
    assert expected is not None

    wrong_name = diagram.copy()
    wrong_name.name = "L4a_1+-"
    assert link_precomputed_homflypt(wrong_name) is None

    unnamed = diagram.copy()
    unnamed.name = None
    assert link_precomputed_homflypt(unnamed) is None

    previous = kp.settings.use_precomputed_invariants
    try:
        kp.settings.use_precomputed_invariants = False
        assert link_precomputed_homflypt(diagram) is None
    finally:
        kp.settings.use_precomputed_invariants = previous


@pytest.mark.parametrize(
    "name",
    ["L2a_1-+", "L2a_1--", "L8n_3-+-", "L8n_3*--+"],
)
def test_link_preserves_reversed_orientation_name(name):
    diagram = kp.link(name)
    assert diagram.name == name
    assert link_precomputed_homflypt(diagram) == _computed_xyz(diagram)
