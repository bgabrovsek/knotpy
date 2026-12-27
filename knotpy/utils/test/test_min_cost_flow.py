import pytest

from knotpy.utils.min_cost_flow import min_cost_flow


def test_flow_and_potentials():
    supply = {"a": 3, "b": 1, "c": 0, "d": -4}
    edges = [("a", "b", 1), ("a", "c", 2), ("b", "c", 5), ("b", "d", 4), ("c", "d", 1), ("d", "a", 0)]
    flow, potential = min_cost_flow(supply, edges)

    assert sum(f * cost for f, (_, _, cost) in zip(flow, edges)) == 3 * 3 + 1 * 4
    for node, value in supply.items():
        balance = sum(f * ((u == node) - (v == node)) for f, (u, v, _) in zip(flow, edges))
        assert balance == value
    for f, (u, v, cost) in zip(flow, edges):
        assert f >= 0
        assert potential[v] - potential[u] <= cost
        assert f == 0 or potential[v] - potential[u] == cost


def test_flow_can_be_redirected():
    """The first shortest path must be changed by the second one."""
    supply = {"a": 1, "b": 1, "c": -1, "d": -1}
    assert min_cost_flow(supply, [("a", "c", 1), ("a", "d", 2), ("b", "c", 1), ("b", "d", 9)])[0] == [0, 1, 1, 0]


def test_negative_costs():
    flow, potential = min_cost_flow({1: 1, 2: 0, 3: -1}, [(1, 2, -5), (2, 3, -5), (1, 3, -7)])
    assert flow == [1, 1, 0]
    assert potential[3] - potential[1] == -10


def test_no_flow():
    with pytest.raises(ValueError, match="no feasible flow"):
        min_cost_flow({1: 1, 2: -1}, [(2, 1, 0)])
    with pytest.raises(ValueError, match="sum of supplies"):
        min_cost_flow({1: 1, 2: 0}, [(1, 2, 0)])
    with pytest.raises(ValueError, match="negative cost"):
        min_cost_flow({1: 0, 2: 0}, [(1, 2, -1), (2, 1, 0)])
