"""Names of nodes.

The nodes are named by the sequence a, b, ..., z, A, ..., Z, aa, ab, ... If all nodes of a diagram are integers, the
next integers are used for the new nodes.
"""

from __future__ import annotations

__all__ = ["unique_new_node_name", "multiple_unique_new_node_names", "generate_node_names", "number_to_alpha"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from string import ascii_letters

from knotpy.classes.planardiagram import Diagram

_BASE = len(ascii_letters)


def number_to_alpha(n: int) -> str:
    """Return the n-th name in the sequence of node names.

    Example:
        >>> [number_to_alpha(n) for n in (0, 51, 52, 53)]
        ['a', 'Z', 'aa', 'ab']
    """
    if n < 0:
        raise ValueError("n must be non-negative.")

    name = ""
    n += 1
    while n > 0:
        n, remainder = divmod(n - 1, _BASE)
        name = ascii_letters[remainder] + name
    return name


def _alpha_to_number(name: str) -> int:
    """Return the index of a name, the inverse of :func:`number_to_alpha`."""
    n = 0
    for letter in name:
        n = n * _BASE + ascii_letters.index(letter) + 1
    return n - 1


def generate_node_names(number_of_nodes: int) -> list[str]:
    """Return the first names in the sequence of node names."""
    if number_of_nodes < 0:
        raise ValueError("number_of_nodes must be non-negative.")
    return [number_to_alpha(n) for n in range(number_of_nodes)]


def multiple_unique_new_node_names(k: Diagram, count: int) -> list[str] | list[int]:
    """Return names of new nodes, the ones that follow the largest name of the nodes of ``k``."""
    if count < 0:
        raise ValueError("count must be non-negative.")

    if len(k.nodes) and all(isinstance(node, int) for node in k.nodes):
        start = max(k.nodes) + 1
        return list(range(start, start + count))

    names = [node for node in k.nodes if isinstance(node, str) and node.isascii() and node.isalpha()]
    start = max(map(_alpha_to_number, names), default=-1) + 1
    return [number_to_alpha(n) for n in range(start, start + count)]


def unique_new_node_name(k: Diagram) -> str | int:
    """Return the name of a new node, the one that follows the largest name of the nodes of ``k``."""
    return multiple_unique_new_node_names(k, 1)[0]
