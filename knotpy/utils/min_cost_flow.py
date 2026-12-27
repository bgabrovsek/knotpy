"""Minimum cost flows in networks with unlimited capacities.

The flow is computed by successive shortest paths. If the costs are integers, all computations are exact.
"""

from __future__ import annotations

__all__ = ["min_cost_flow"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import heapq
from collections.abc import Hashable, Iterable


def _initial_potentials(nodes: list, edges: list[tuple]) -> dict:
    """Return potentials with nonnegative reduced costs (Bellman-Ford)."""
    potential = dict.fromkeys(nodes, 0)
    for _ in range(len(nodes) + 1):
        changed = False
        for u, v, cost in edges:
            if potential[u] + cost < potential[v]:
                potential[v] = potential[u] + cost
                changed = True
        if not changed:
            return potential
    raise ValueError("min_cost_flow: the network has a cycle with negative cost")


def min_cost_flow(
    supply: dict[Hashable, int], edges: Iterable[tuple[Hashable, Hashable, int]]
) -> tuple[list[int], dict[Hashable, int]]:
    """Return a minimum cost flow and optimal potentials.

    Args:
        supply: Dictionary {node: supply}, a negative supply is a demand. The sum must be 0.
        edges: Directed edges (tail, head, cost) with unlimited capacities.

    Returns:
        tuple: List with the flow on each edge, and a dictionary with the potential of each node. For each edge,
            ``potential[head] - potential[tail] <= cost``, with equality if the flow is positive.

    Raises:
        ValueError: If there is no such flow, or if there is a cycle with negative cost.

    Example:
        >>> min_cost_flow({"a": 2, "b": 0, "c": -2}, [("a", "b", 1), ("b", "c", 1), ("a", "c", 3)])[0]
        [2, 2, 0]
    """
    edges = list(edges)
    excess = dict(supply)
    if sum(excess.values()) != 0:
        raise ValueError("min_cost_flow: the sum of supplies is not 0")

    potential = _initial_potentials(list(excess), edges)
    flow = [0] * len(edges)
    outgoing, ingoing = {node: [] for node in excess}, {node: [] for node in excess}
    for i, (u, v, cost) in enumerate(edges):
        outgoing[u].append((i, v, cost))
        ingoing[v].append((i, u, cost))

    while sources := [node for node, value in excess.items() if value > 0]:
        # Dijkstra's algorithm with reduced costs, from all sources to the closest sink
        distance = dict.fromkeys(sources, 0)
        previous = {}
        done = set()
        heap = [(0, i, node) for i, node in enumerate(sources)]
        counter = len(heap)
        sink = None
        while heap:
            d, _, u = heapq.heappop(heap)
            if u in done:
                continue
            done.add(u)
            if excess[u] < 0:
                sink = u
                break
            steps = [(i, v, cost, 1) for i, v, cost in outgoing[u]]
            steps += [(i, v, -cost, -1) for i, v, cost in ingoing[u] if flow[i] > 0]
            for i, v, cost, sign in steps:
                new_distance = d + cost + potential[u] - potential[v]
                if v not in done and (v not in distance or new_distance < distance[v]):
                    distance[v] = new_distance
                    previous[v] = (u, i, sign)
                    heapq.heappush(heap, (new_distance, counter, v))
                    counter += 1
        if sink is None:
            raise ValueError("min_cost_flow: there is no feasible flow")

        for node in potential:
            potential[node] += min(distance.get(node, distance[sink]), distance[sink])

        path = []
        node = sink
        while node in previous:
            node, i, sign = previous[node]
            path.append((i, sign))
        amount = min([excess[node], -excess[sink]] + [flow[i] for i, sign in path if sign < 0])
        for i, sign in path:
            flow[i] += sign * amount
        excess[node] -= amount
        excess[sink] += amount

    return flow, potential
