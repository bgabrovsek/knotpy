"""Dowker-Thistlethwaite (DT) notation of knots and links."""

from knotpy.classes.planardiagram import PlanarDiagram

__all__ = ["to_dt_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"


def to_dt_notation(k: PlanarDiagram) -> tuple[int, ...] | tuple[tuple[int, ...], ...]:
    """Return the DT notation of a knot or link diagram.

    Travel along each component and label the passes through crossings by 1, 2, 3, ..., so that every crossing
    gets an odd and an even label. The notation consists of the even labels that are paired with 1, 3, 5, .... An
    even label is negative if it is on the over-arc, so all labels of an alternating knot have the same sign.

    The notation depends on the starting points and does not distinguish a knot from its mirror image.

    Args:
        k: Diagram of a knot or link. An unoriented diagram is first oriented.

    Returns:
        tuple: Even labels, for links a tuple of even labels for each component.

    Raises:
        ValueError: If the diagram contains nodes that are not crossings.

    Example:
        >>> import knotpy as kp
        >>> to_dt_notation(kp.knot("3_1"))
        (4, 6, 2)
    """
    from knotpy.algorithms.orientation import orient  # avoids a circular import
    from knotpy.algorithms.topology import is_link

    if not is_link(k):
        raise ValueError("DT notation is only defined for knots and links.")

    if not k.is_oriented():
        k = orient(k)

    labels = {}  # label of each strand (crossing, 0) (under-arc) or (crossing, 1) (over-arc)
    strands = {}  # inverse of labels
    components = []  # odd labels of each component

    while len(labels) < 2 * len(k):
        # If the next component meets a labeled one, start so that the common crossing has an odd and an even label.
        common = [node for node in k.crossings if ((node, 0) in labels) != ((node, 1) in labels)]
        if common:
            node = min(common)
            over = (node, 0) in labels
            ep = k.endpoint_from_pair((node, "ingoing over" if over else "ingoing under"))
            if labels[node, 1 - over] % 2 == 1:
                ep = k.twin((ep.node, (ep.position + 2) % 4))
        else:
            node = min(node for node in k.crossings if (node, 0) not in labels)
            ep = k.endpoint_from_pair((node, "ingoing over"))

        first = len(labels) + 1
        while (strand := (ep.node, ep.position % 2)) not in labels:
            labels[strand] = len(labels) + 1
            strands[labels[strand]] = strand
            ep = k.twin((ep.node, (ep.position + 2) % 4))  # cross to the next crossing
        components.append(range(first, len(labels) + 1, 2))

    notation = []
    for odd_labels in components:
        notation.append(())
        for label in odd_labels:
            node, over = strands[label]
            notation[-1] += (labels[node, 1 - over] * (1 if over else -1),)

    if not notation:
        return ()
    return notation[0] if len(notation) == 1 else tuple(notation)
