import pytest

import knotpy as kp


@pytest.mark.parametrize(
    ("name", "number_of_nodes"),
    [
        ("3_1", 3), ("10_136", 10), ("12a_831", 12), ("12n_127", 12), ("0_1", 1), ("unknot", 1), ("trefoil", 3),
        ("L4a1", 4), ("L6a5", 6), ("L8n1", 8), ("L10a174", 10), ("hopf", 2),
        ("t5_6", 7), ("h0_1", 2),
    ],
)
def test_get_diagram_from_name(name, number_of_nodes):
    assert len(kp.knot(name)) == number_of_nodes
