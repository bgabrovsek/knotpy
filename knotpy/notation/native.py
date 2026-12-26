"""Native KnotPy notation, similar to the EM notation, but it stores all information about the diagram.

A diagram is given by its nodes and (optionally) attributes in square brackets::

    a=V(b0 c0) b=X(a0 c1 c3 c2) c=X(a1 b1 b3 b2) ['name'='my diagram'; a:{'color'='red'}; b0:{'color'=1}]

The node type is ``X`` (crossing), ``V`` (vertex), or ``VX`` (virtual crossing), followed by the adjacent endpoints in
CCW order. In oriented diagrams, the endpoints end with ``i`` (ingoing) or ``o`` (outgoing), e.g. ``b0i``. The
attributes are separated by semicolons: first of the diagram, then of the nodes, then of the endpoints.

See also: Ewing, B. & Millett, K. C. in The mathematical heritage of C. F. Gauss, 225-266 (World Scientific, 1991).
"""

import ast
import operator
import re
from typing import Any

import sympy as sp

from knotpy.classes.endpoint import Endpoint, IngoingEndpoint, OutgoingEndpoint
from knotpy.classes.node import Crossing, Node, Vertex, VirtualCrossing
from knotpy.classes.planardiagram import OrientedPlanarDiagram, PlanarDiagram

__all__ = ["to_knotpy_notation", "from_knotpy_notation"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

_NODE_TYPES = {"X": Crossing, "V": Vertex, "VX": VirtualCrossing}
_NODE_ABBREVIATIONS = {node_type: abbreviation for abbreviation, node_type in _NODE_TYPES.items()}

_ENDPOINT_TYPES = {"": Endpoint, "o": OutgoingEndpoint, "i": IngoingEndpoint}
_ENDPOINT_SUFFIXES = {endpoint_type: suffix for suffix, endpoint_type in _ENDPOINT_TYPES.items()}

_NODE_PATTERN = re.compile(r"([a-zA-Z]+)=(VX|X|V)\(([^()]*)\)")
_ENDPOINT_PATTERN = re.compile(r"([a-zA-Z]+)(\d+)([io]?)")
_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_TOKEN_PATTERN = re.compile(r"""'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|\w+|.""", re.DOTALL)  # strings, words, characters


def _attr_to_str(attr: dict) -> str:
    """Return attributes as a string, e.g. ``'color'='red','width'=2``."""
    return ",".join(f"{key!r}={value!r}" for key, value in attr.items())


def _endpoint_to_str(ep: Endpoint) -> str:
    """Return an endpoint without attributes, e.g. ``a2`` or ``a2i``."""
    return f"{ep.node}{ep.position}{_ENDPOINT_SUFFIXES[type(ep)]}"


def _node_to_str(node: Node) -> str:
    """Return the node type and the adjacent endpoints, e.g. ``V(b0 c1)``."""
    return f"{_NODE_ABBREVIATIONS[type(node)]}({' '.join(_endpoint_to_str(ep) for ep in node)})"


def to_knotpy_notation(k: PlanarDiagram) -> str:
    """Return the native notation of a diagram.

    The values of attributes should be Python literals (numbers, strings, tuples, lists, ...) or SymPy expressions with
    arithmetic operations, otherwise the notation cannot be converted back.

    Raises:
        ValueError: If a node identifier is not a string of letters a-z, A-Z, or if an endpoint is not set.

    Example:
        >>> k = PlanarDiagram(name="Hopf link")
        >>> k.add_crossings_from("ab")
        >>> k.set_arcs_from("a0b3,a1b2,a2b1,a3b0")
        >>> to_knotpy_notation(k)
        "a=X(b3 b2 b1 b0) b=X(a3 a2 a1 a0) ['name'='Hopf link']"
    """
    for node in k.nodes:
        if not (isinstance(node, str) and node.isascii() and node.isalpha()):
            raise ValueError(f"The node {node!r} is not a string of letters, relabel the nodes first.")
        if None in list(k.nodes[node]):
            raise ValueError(f"An endpoint of the node {node} is not set.")

    nodes = sorted(k.nodes)
    nodes_str = " ".join(f"{node}={_node_to_str(k.nodes[node])}" for node in nodes)

    attributes = [
        _attr_to_str(k.attr),
        " ".join(f"{node}:{{{_attr_to_str(k.nodes[node].attr)}}}" for node in nodes if k.nodes[node].attr),
        " ".join(f"{_endpoint_to_str(ep)}:{{{_attr_to_str(ep.attr)}}}" for ep in sorted(k.endpoints) if ep.attr),
    ]
    while attributes and not attributes[-1]:
        attributes.pop()

    return f"{nodes_str} [{'; '.join(attributes)}]" if attributes else nodes_str


def _evaluate(expression: ast.expr) -> Any:
    """Return the value of a Python literal or a SymPy expression, e.g. ``t**2 - 1/t``, ``sqrt(t)``, or ``inf``.

    Names are converted to symbols, other code is not evaluated.
    """
    try:
        return ast.literal_eval(expression)
    except ValueError:
        pass

    match expression:
        case ast.Name(id=("inf" | "nan") as name):
            return float(name)
        case ast.Name(id=name):
            return sp.Symbol(name)
        case ast.UnaryOp(op=op, operand=operand) if type(op) in _OPERATORS:
            return _OPERATORS[type(op)](_evaluate(operand))
        case ast.BinOp(left=left, op=op, right=right) if type(op) in _OPERATORS:
            left, right = (sp.sympify(_evaluate(side), strict=True) for side in (left, right))
            return _OPERATORS[type(op)](left, right)
        case ast.Call(func=ast.Name(id="sqrt"), args=[argument], keywords=[]):
            return sp.sqrt(sp.sympify(_evaluate(argument), strict=True))
        case ast.Call(func=ast.Name(id="frozenset"), args=arguments, keywords=[]):
            return frozenset(*map(_evaluate, arguments))
        case ast.Tuple(elts=elements):
            return tuple(map(_evaluate, elements))
        case ast.List(elts=elements):
            return list(map(_evaluate, elements))
        case ast.Set(elts=elements):
            return set(map(_evaluate, elements))
        case ast.Dict(keys=keys, values=values):
            return dict(zip(map(_evaluate, keys), map(_evaluate, values)))
    raise ValueError(f"Cannot evaluate {ast.unparse(expression)}")


def _parse_attributes(text: str) -> list[dict]:
    """Return the attributes of the diagram, nodes, and endpoints.

    Example:
        >>> _parse_attributes("'name'='x','framing'=3; a:{'color'=3} b:{'color'=7}")
        [{'name': 'x', 'framing': 3}, {'a': {'color': 3}, 'b': {'color': 7}}, {}]
    """
    parts = [""]  # each part is converted to a Python dictionary
    depth = 0  # number of open brackets
    tokens = _TOKEN_PATTERN.findall(text)
    for i, token in enumerate(tokens):
        if token in ("(", "[", "{"):
            depth += 1
        elif token in (")", "]", "}"):
            depth -= 1
            if depth == 0 and len(parts) > 1:
                token += ","  # after the attributes of a node or endpoint
        elif token == ";" and depth == 0:
            parts.append("")
            continue
        elif token == "=":
            token = ":"
        elif re.fullmatch(r"\w+", token):
            following = next((t for t in tokens[i + 1 :] if not t.isspace()), "")
            if following == "=" or (following == ":" and depth == 0):
                token = repr(token)
        parts[-1] += token

    if len(parts) > 3:
        raise ValueError(f"Invalid attributes: [{text}]")
    try:
        attributes = [_evaluate(ast.parse("{" + part.strip() + "}", mode="eval").body) for part in parts]
        return attributes + [{}] * (3 - len(parts))
    except (ValueError, SyntaxError, TypeError) as error:
        raise ValueError(f"Invalid attributes: [{text}]") from error


def from_knotpy_notation(notation: str) -> PlanarDiagram | OrientedPlanarDiagram:
    """Return a diagram from the native notation.

    The string representation of a diagram, e.g. ``"a → V(b0), b → V(a0)"``, is also accepted. In this case the
    name, framing, and attributes are ignored. It is not checked if the diagram is planar, see :func:`sanity_check`.

    Raises:
        ValueError: If the notation is not valid.

    Example:
        >>> from_knotpy_notation("a=V(b0) b=V(a0) ['name'='arc']")
        Diagram named arc a → V(b0), b → V(a0)
    """
    is_representation = "→" in notation and not re.match(r"\s*([a-zA-Z]+\s*=|\[)", notation)
    if is_representation:
        nodes_str, attributes_str = re.sub(r"\s*→\s*", "=", notation), ""
    else:
        nodes_str, bracket, attributes_str = notation.partition("[")
        attributes_str = attributes_str.strip()
        if bracket:
            if not attributes_str.endswith("]"):
                raise ValueError(f"Invalid notation, missing ']': {notation}")
            attributes_str = attributes_str[:-1]
        if _NODE_PATTERN.sub("", nodes_str).strip(" ,\t\r\n"):
            raise ValueError(f"Invalid notation: {notation}")

    nodes = {}
    for node, abbreviation, endpoints in _NODE_PATTERN.findall(nodes_str):
        if node in nodes:
            raise ValueError(f"The node {node} appears twice.")
        nodes[node] = abbreviation, [_ENDPOINT_PATTERN.fullmatch(s) for s in endpoints.split()]
        if None in nodes[node][1]:
            raise ValueError(f"Invalid endpoints of the node {node}: ({endpoints})")
    if is_representation and len(nodes) != nodes_str.count("="):
        raise ValueError(f"Cannot parse the nodes of the diagram: {notation}")

    oriented = any(match[3] for _, matches in nodes.values() for match in matches)
    k = OrientedPlanarDiagram() if oriented else PlanarDiagram()

    for node, (abbreviation, matches) in nodes.items():
        k.add_node(node, create_using=_NODE_TYPES[abbreviation], degree=len(matches))
        for position, match in enumerate(matches):
            adjacent_node, adjacent_position, suffix = match.groups()
            k.set_endpoint(
                (node, position), (adjacent_node, int(adjacent_position)), create_using=_ENDPOINT_TYPES[suffix]
            )

    if attributes_str:
        diagram_attr, node_attr, endpoint_attr = _parse_attributes(attributes_str)
        k.attr.update(diagram_attr)
        endpoints = {_endpoint_to_str(ep): ep for ep in k.endpoints} if endpoint_attr else {}
        try:
            for node, attr in node_attr.items():
                k.nodes[node].attr.update(attr)
            for ep, attr in endpoint_attr.items():
                endpoints[ep].attr.update(attr)
        except KeyError as error:
            raise ValueError(f"There is no node or endpoint {error} for the attributes.") from error

    return k
