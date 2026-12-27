"""Arc cut-sets and cut-nodes.

An arc cut-set is a set of arcs whose removal disconnects the diagram, e.g. cut-sets with two arcs detect connected
sums and cut-sets with four arcs detect tangle decompositions and flypes.
"""

from __future__ import annotations

__all__ = ["arc_cut_sets", "cut_nodes", "find_arc_cut_set", "cut_decomposition", "cut_nodes_components"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import warnings
from collections import Counter
from collections.abc import Collection, Hashable, Iterator, Sequence
from itertools import combinations

from knotpy.algorithms.disjoint_union import disjoint_union_decomposition
from knotpy.algorithms.naming import multiple_unique_new_node_names
from knotpy.classes.endpoint import Arc, Endpoint
from knotpy.classes.planardiagram import Diagram
from knotpy.utils.disjoint_union_set import DisjointSetUnion


def _is_arc_cut_set(
    k: Diagram, arcs: Collection[Arc], minimum_partition_nodes: int = 1, return_partition: bool = False
) -> bool | tuple[bool, list[set[Hashable]]]:
    """Return True if the removal of the arcs increases the number of components by one.

    Args:
        k: Diagram.
        arcs: Collection of arcs (frozensets).
        minimum_partition_nodes: Components with fewer nodes are not counted.
        return_partition: If True, return also the list of sets of nodes of the components after the removal.
    """
    before = DisjointSetUnion(k.nodes)
    after = DisjointSetUnion(k.nodes)
    for arc in k.arcs:
        ep1, ep2 = arc
        before[ep1.node] = ep2.node
        if arc not in arcs:
            after[ep1.node] = ep2.node

    partition = after.classes()
    number_before, number_after = (
        sum(len(nodes) >= minimum_partition_nodes for nodes in classes) for classes in (before.classes(), partition)
    )
    is_cut_set = number_after == number_before + 1
    return (is_cut_set, partition) if return_partition else is_cut_set


def _ccw_ordered_endpoints(k: Diagram, arcs: Sequence[Arc], partition: list[set[Hashable]]) -> list[list[Endpoint]]:
    """Return two lists of endpoints of a cut-set, one for each part, in the CCW order around the part."""
    # endpoints in one part mapped to the twins in the other part
    twins = [dict((ep1, ep2) if ep1.node in part else (ep2, ep1) for ep1, ep2 in arcs) for part in partition]
    ccw_next = [{}, {}]

    for face in k.faces:
        endpoints0 = [ep for ep in face if ep in twins[0]]
        endpoints1 = [ep for ep in face if ep in twins[1]]
        if not endpoints0 and not endpoints1:
            continue
        if len(endpoints0) != 1 or len(endpoints1) != 1:
            raise ValueError("Face does not contain exactly one endpoint from each part.")
        (ep0,), (ep1,) = endpoints0, endpoints1
        ccw_next[0][ep0] = twins[1][ep1]
        ccw_next[1][ep1] = twins[0][ep0]

    paths = []
    for next_endpoint in ccw_next:
        path = [next(iter(next_endpoint))]
        while len(path) < len(next_endpoint):
            path.append(next_endpoint[path[-1]])
        paths.append(path)
    return paths


def _arc_cut_set_iterator(
    k: Diagram,
    order: int,
    minimum_partition_nodes: int = 1,
    return_partition: bool = False,
    return_ccw_ordered_endpoints: bool = False,
) -> Iterator:
    """Iterate over arc cut-sets, see :func:`arc_cut_sets`."""
    for arcs in combinations(k.arcs, order):
        is_cut_set, partition = _is_arc_cut_set(k, arcs, minimum_partition_nodes, return_partition=True)
        if not is_cut_set:
            continue

        # skip if a smaller subset is already a cut-set
        if any(_is_arc_cut_set(k, subset, minimum_partition_nodes) for subset in combinations(arcs, order - 1)):
            continue

        if (return_partition or return_ccw_ordered_endpoints) and len(partition) != 2:
            warnings.warn("Arc cut-set yielded more than two partitions, which is not yet supported.")
            continue

        result = [arcs]
        if return_partition:
            result.append(partition)
        if return_ccw_ordered_endpoints:
            result.append(_ccw_ordered_endpoints(k, arcs, partition))
        yield tuple(result) if len(result) > 1 else arcs


def arc_cut_sets(
    k: Diagram,
    order: int,
    minimum_partition_nodes: int = 1,
    return_partition: bool = False,
    return_ccw_ordered_endpoints: bool = False,
) -> list:
    """Return all minimal arc cut-sets with a given number of arcs.

    A cut-set is minimal if no smaller subset of arcs is a cut-set.

    Args:
        k: Diagram.
        order: Number of arcs in a cut-set.
        minimum_partition_nodes: Minimal number of nodes in each of the parts.
        return_partition: If True, return also the list of the two sets of nodes.
        return_ccw_ordered_endpoints: If True, return also two lists of endpoints of the cut-set, one for each part,
            in the CCW order around the part.

    Returns:
        List of cut-sets (tuples of arcs) or, if additional data is returned, a list of tuples
        (cut-set, partition), (cut-set, endpoints) or (cut-set, partition, endpoints).
    """
    return list(
        _arc_cut_set_iterator(k, order, minimum_partition_nodes, return_partition, return_ccw_ordered_endpoints)
    )


def find_arc_cut_set(k: Diagram, order: int, minimum_partition_nodes: int = 1) -> tuple[Arc, ...] | None:
    """Return one minimal arc cut-set with a given number of arcs, or None if it does not exist.

    See :func:`arc_cut_sets` for the arguments.
    """
    return next(_arc_cut_set_iterator(k, order, minimum_partition_nodes), None)


def cut_decomposition(
    k: Diagram, cut_path: Sequence[Endpoint | tuple[Hashable, int]], vertex_marker: str = "cut"
) -> list[Diagram]:
    """Cut the arcs at the given endpoints and return the parts of the diagram.

    The two ends of each cut arc become new leaves. The first part contains the first endpoint of ``cut_path``.

    Args:
        k: Diagram.
        cut_path: Endpoints of an arc cut-set that belong to the same part.
        vertex_marker: Name of the attribute of the new leaves. The leaves at the i-th cut arc have the value i.
    """
    k = k.copy()
    leaves = multiple_unique_new_node_names(k, 2 * len(cut_path))
    k.add_vertices_from(leaves, degree=1)

    for i, pair in enumerate(cut_path):
        ep = k.endpoint_from_pair(pair)
        twin = k.twin(ep)
        leaf, twin_leaf = leaves[2 * i], leaves[2 * i + 1]
        k.set_arc((ep, type(twin)(leaf, 0, **twin.attr)))
        k.set_arc((twin, type(ep)(twin_leaf, 0, **ep.attr)))
        k.nodes[leaf].attr[vertex_marker] = k.nodes[twin_leaf].attr[vertex_marker] = i

    first_node, _ = cut_path[0]
    return sorted(disjoint_union_decomposition(k), key=lambda part: first_node not in part.nodes)


def cut_nodes(k: Diagram) -> set[Hashable]:
    """Return the nodes that appear more than once in a face, i.e. cut-nodes and nodes with a loop or a kink."""
    nodes = set()
    for face in k.faces:
        nodes.update(node for node, count in Counter(ep.node for ep in face).items() if count > 1)
    return nodes


def cut_nodes_components(k: Diagram, node: Hashable | None = None) -> list[set] | dict[Hashable, list[set]]:
    """Return the partition of the other nodes into components after ``node`` is removed.

    If ``node`` is None, return a dictionary with the partitions for all nodes.
    """
    if node is None:
        return {n: cut_nodes_components(k, n) for n in k.nodes}

    dsu = DisjointSetUnion(n for n in k.nodes if n != node)
    for ep1, ep2 in k.arcs:
        if node not in (ep1.node, ep2.node):
            dsu[ep1.node] = ep2.node
    return dsu.classes()
