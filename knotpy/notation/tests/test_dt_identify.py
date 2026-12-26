"""Test that diagrams from the DT notation are identified as the correct knots."""

import pytest

import knotpy as kp

# https://knotinfo.org
KNOTS = {
    "3_1": "[4, 6, 2]",
    "4_1": "[4, 6, 8, 2]",
    "5_2": "[4, 8, 10, 2, 6]",
    "6_3": "[4, 8, 10, 2, 12, 6]",
    "7_4": "[6, 10, 12, 14, 4, 2, 8]",
    "8_18": "[6, 8, 10, 12, 14, 16, 2, 4]",
    "8_19": "[4, 8, -12, 2, -14, -16, -6, -10]",  # non-alternating
    "8_20": "[4, 8, -12, 2, -14, -6, -16, -10]",  # non-alternating
}


@pytest.mark.parametrize("name", KNOTS)
def test_identify(name):
    k = kp.from_dt_notation(KNOTS[name])
    # the DT notation does not determine the mirror image, so "3_1*" is also correct
    assert kp.identify(k) in (name, name + "*")
