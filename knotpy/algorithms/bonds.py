from itertools import combinations
from knotpy.algorithms.topology import edges as _edges
from knotpy.classes.planardiagram import Diagram
from knotpy.classes.node import Crossing, Vertex


def _validate_bonded_knot_candidate(bonded_knot: Diagram, edges: list[list]) -> None:
    """Validate the structural assumptions used by :func:`bond_colorings`."""
    unsupported_nodes = [
        node
        for node in bonded_knot.nodes
        if not isinstance(bonded_knot.nodes[node], (Vertex, Crossing))
    ]
    if unsupported_nodes:
        raise ValueError(
            "Bond colorings support only vertices and classical crossings; "
            f"unsupported nodes: {unsupported_nodes}."
        )

    non_trivalent_vertices = [
        (vertex, bonded_knot.degree(vertex))
        for vertex in bonded_knot.vertices
        if bonded_knot.degree(vertex) != 3
    ]
    if non_trivalent_vertices:
        raise ValueError(
            "Every graph vertex must be trivalent; "
            f"invalid vertex degrees: {non_trivalent_vertices}."
        )

    if not bonded_knot.vertices:
        raise ValueError("A bonded-knot candidate must contain trivalent vertices.")

    vertex_names = set(bonded_knot.vertices)
    closed_edges = [
        edge
        for edge in edges
        if not edge
        or edge[0].node not in vertex_names
        or edge[-1].node not in vertex_names
    ]
    if closed_edges:
        raise ValueError(
            "A bonded-knot candidate cannot contain closed components that do not "
            "start and end at graph vertices."
        )

    if len(edges) % 3 != 0:
        raise ValueError(
            "The number of graph edges must be divisible by 3 for a trivalent "
            f"bonded knot; got {len(edges)} edges."
        )

    number_of_bonds = len(edges) // 3
    if len(vertex_names) != 2 * number_of_bonds:
        raise ValueError(
            "A trivalent bonded knot must have twice as many vertices as bonds; "
            f"got {len(vertex_names)} vertices and {number_of_bonds} inferred bonds."
        )


def is_colored_bonded_knot(k: Diagram):
    """ Checks if the knot is properly colored as a bonded knot (every colored edge has only non-colored adjacent edges)."""
    for edge in _edges(k):
        # check that the edge only has one color
        edge_colors = {ep.attr.get("color", None) for ep in edge}
        if len(edge_colors) != 1:
            return False
    # check that every vertex has exactly one color
    for v in k.vertices:
        number_of_colors = sum("color" in k.endpoint_from_pair((v, pos)).attr for pos in range(k.degree(v)))
        if number_of_colors != 1:
            return False
    return True


def bond_colorings(bonded_knot: Diagram, bond_color, non_bonded_color):
    """Return all valid bond colorings of a trivalent bonded-knot candidate.

    Selected bond edges receive ``bond_color``. Every other endpoint receives
    ``non_bonded_color``; if it is ``None``, any existing ``"color"`` attribute
    is removed instead. The input diagram is not modified.

    Raises:
        ValueError: If ``bond_color`` is ``None`` or the diagram does not satisfy
            the structural assumptions of a trivalent bonded knot.
    """
    if bond_color is None:
        raise ValueError("bond_color cannot be None.")

    colored_bonded_knots = []

    edges = _edges(bonded_knot)
    _validate_bonded_knot_candidate(bonded_knot, edges)
    number_of_bonds = len(edges) // 3  # number of bonds

    # color all possible bonds
    for bonds in combinations(edges, number_of_bonds):
        # set of first and last vertices of every bond
        vertices = {b[0].node for b in bonds} | {b[-1].node for b in bonds}

        # bonds do not touch
        if len(vertices) == 2 * number_of_bonds:
            knot_copy = bonded_knot.copy()

            # Normalize every non-bond endpoint, including any pre-existing colors.
            for ep in knot_copy.endpoints:
                if non_bonded_color is None:
                    ep.attr.pop("color", None)
                else:
                    ep.attr["color"] = non_bonded_color

            # Color all endpoints of the selected bond edges.
            for b in bonds:
                for ep in b:
                    copy_ep = knot_copy.endpoint_from_pair((ep.node, ep.position))
                    copy_ep.attr["color"] = bond_color

            colored_bonded_knots.append(knot_copy)

    return colored_bonded_knots
