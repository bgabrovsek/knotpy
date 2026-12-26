import knotpy as kp
from knotpy.classes.endpoint import Endpoint


def test_twin():
    k = kp.knot("3_1")
    ep = k.nodes["a"][0]
    assert k.twin(ep) == k.nodes[ep.node][ep.position] == k.nodes[ep] == Endpoint("a", 0)
    assert k.twin(tuple(ep)) == k.twin(ep)
    assert k.twin(k.twin(ep)) == ep


def test_endpoint_from_pair():
    k = kp.knot("3_1")
    assert k.endpoint_from_pair(("c", 3)) == Endpoint("c", 3)
    ep = k.nodes["a"][0]
    assert k.endpoint_from_pair(ep) is ep


def test_iteration_and_attributes():
    ep = Endpoint("a", 2, color="red")
    node, position = ep
    assert (node, position) == ("a", 2)
    assert "color" in ep and ep["color"] == "red"
    assert ep["width"] is None and ep.get("width", 1) == 1
