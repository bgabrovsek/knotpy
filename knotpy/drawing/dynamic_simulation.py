"""Dynamic simulation of diagrams.

A diagram is converted to a bead-spring network, see :mod:`knotpy.drawing.dynamic_network`, with the circle packing
layout as the initial position.

Example:
    >>> import knotpy as kp
    >>> from knotpy.drawing.dynamic_network import animate_simulation
    >>> network = init_network(kp.knot("6_2"))
    >>> animation = animate_simulation(network)  # doctest: +SKIP
"""

from __future__ import annotations

__all__ = ["init_network"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from math import pi

from knotpy.classes.planardiagram import Diagram
from knotpy.drawing.dynamic_network import Network
from knotpy.drawing.layout_circle_packing import layout_circle_packing
from knotpy.utils.geometry import PolySegment, middle


def init_network(k: Diagram) -> Network:
    """Return the network of a diagram.

    An arc is a chain of beads, from a node, through the middle of the arc, to the other node. The chains tend to be
    straight and the angles between the arcs at a node tend to be equal.

    Args:
        k: Diagram that is suitable for circle packing, see
            :func:`~knotpy.drawing.layout_circle_packing.layout_circle_packing`.
    """
    samples_per_arc = 3  # number of beads of an arc, including both nodes
    network = Network(ideal_bond_length=1.0)
    layout = layout_circle_packing(k)

    # the beads adjacent to a node, in CCW order
    node_neighbours = {node: [None] * k.degree(node) for node in k.nodes}

    for arc in k.arcs:
        ep1, ep2 = arc
        points = PolySegment([layout[ep1.node], middle(layout[arc]), layout[ep2.node]]).sample(samples_per_arc)
        names = [ep1.node] + [(arc, i) for i in range(samples_per_arc - 2)] + [ep2.node]
        beads = list(zip(points, names))

        network.add_connections_from(zip(beads, beads[1:]))
        network.add_stiff_triplets_from(zip(names, names[1:], names[2:]))
        node_neighbours[ep1.node][ep1.position] = names[1]
        node_neighbours[ep2.node][ep2.position] = names[-2]

    for node, neighbours in node_neighbours.items():
        for a, b in zip(neighbours, neighbours[1:] + neighbours[:1]):
            network.add_angled_triplet((a, node, b), angle=2 * pi / k.degree(node))

    return network
