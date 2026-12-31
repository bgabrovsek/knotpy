"""Random test of pass moves on knots, links, theta curves, handcuff links, and bonded knots.

Run this file in the IDE, or with pytest. It makes many random Reidemeister moves and pass moves one after another. After
each pass move it checks that:

- the diagram is valid and the number of crossings did not increase,
- the HOMFLYPT polynomial (knots, links) or the Yamada polynomial (graphs) did not change,
- every edge still has its color. In bonded knots, the bonds are red and the other edges are not colored. In the other
  diagrams, every edge or component has a different color. For graphs, one color is removed and the Yamada polynomial of
  the rest is compared, so the colors must also be at the right places.

The polynomials are computed while pass moves are not allowed, so a wrong pass move cannot affect them.
"""

import random
import time
from collections import Counter

import knotpy as kp

# Settings of the test
SEED = 0                  # another number gives other random moves, None gives different ones each time
REPEAT = 5                # how many times each of the starting diagrams is used
STEPS = 25                # number of random moves for each diagram, about a half are pass moves
MAX_EXTRA_CROSSINGS = 4   # Reidemeister moves add crossings only up to this many more than at the beginning

ALL_MOVES = "R1,R2,R3,R4,R5"
KNOTS = ["0_1", "3_1", "4_1", "5_1", "5_2", "6_1", "6_2", "6_3", "7_1", "7_6"]
THETAS = ["T0_1", "T3_1", "T4_1", "T5_1"]
HANDCUFFS = ["H0_1", "H2_1", "H4_1"]
BONDED_KNOTS = ["0_1", "3_1", "4_1", "5_2"]    # one or two bonds are added to these knots at random


# Starting diagrams

def with_different_colors(k):
    """Return a copy of the diagram, where every edge (or component) has a different color."""
    k = k.copy()
    for i, edge in enumerate(kp.edges(k)):
        for ep in edge:
            k.endpoints[ep.node, ep.position].attr["color"] = f"color {i}"
    return k


def with_bonds(k, number_of_bonds):
    """Return a copy of the diagram with red bonds. Each bond connects two random arcs of the same face."""
    k = k.copy()
    k.name = ""
    for _ in range(number_of_bonds):
        places = [(ep1, ep2) for face in k.faces for ep1 in face for ep2 in face
                  if ep1 != ep2 and ep1 != k.twin(ep2)
                  and "color" not in ep1.attr and "color" not in ep2.attr]
        if places:
            v, w = [kp.subdivide_endpoint(k, tuple(ep)) for ep in random.choice(places)]
            kp.insert_arc(k, ((v, 1), (w, 1)), color="red")
        else:    # the unknot, a bivalent vertex with a loop
            w = next(iter(k.vertices))
            v = kp.subdivide_endpoint(k, (w, 0))
            kp.insert_arc(k, ((v, 1), (w, 2)), color="red")
    assert kp.sanity_check(k)
    return k


def starting_diagrams():
    """Yield pairs (type, colored diagram)."""
    for name in KNOTS:
        yield "knot", with_different_colors(kp.knot(name))
    for k in [*kp.links(4), *kp.links(5)][:4]:
        yield "link", with_different_colors(k)
    for name in THETAS:
        yield "theta", with_different_colors(kp.theta(name))
    for name in HANDCUFFS:
        yield "handcuff", with_different_colors(kp.handcuff(name))
    for name in BONDED_KNOTS:
        for number_of_bonds in (1, 2):
            yield f"bonded knot with {number_of_bonds} bond(s)", with_bonds(kp.knot(name), number_of_bonds)


# What is compared

def edge_colors(k):
    """Return the colors of all edges, together with the vertices at both ends of each edge."""
    result = Counter()
    for edge in kp.edges(k):
        ends = sorted(ep.node for ep in (edge[0], edge[-1]) if k.degree(ep.node) == 3)
        colors = {ep.attr.get("color") for ep in edge}
        assert len(colors) == 1, f"An edge has several colors {colors}: {k}"
        result[tuple(ends), colors.pop()] += 1
    return result


def without_color(k, color):
    """Return the diagram without the edges of the given color."""
    k = kp.unorient(k) if k.is_oriented() else k.copy()
    for edge in kp.edges(k):
        if edge[0].attr.get("color") == color:
            crossings = {ep.node for ep in edge if ep.node in k.crossings}
            k_edge = [tuple(ep) for ep in edge]
            break
    else:
        raise ValueError(f"There is no edge with the color {color}: {k}")

    # a crossing on the edge is replaced by a bivalent vertex on the other strand
    ends = [ep for ep in k_edge if ep[0] not in crossings]
    own = Counter(node for node, _ in k_edge)
    for crossing in crossings:
        if own[crossing] == 4:    # the edge crosses itself
            continue
        position = next(position for node, position in k_edge if node == crossing)
        ep1, ep2 = k.nodes[crossing][(position + 1) % 4], k.nodes[crossing][(position + 3) % 4]
        if ep1.node == crossing:    # the other strand is a circle with only this crossing
            kp.add_unknot(k)
        else:
            k.set_arc((ep1, ep2))
    for crossing in crossings:
        k.remove_node(crossing, remove_incident_endpoints=False)
    if ends:
        first, last = ends[0], ends[-1]
        k.set_arc((first, last))
        k.remove_arc((first, last))
    return k


def invariant(kind, k):
    """Return the polynomials that must not change, computed without pass moves."""
    old_settings = kp.settings.dump()
    kp.settings.load({})
    try:
        if kind in ("knot", "link"):
            return kp.homflypt(k)
        color = min(ep.attr["color"] for ep in k.endpoints if "color" in ep.attr)
        return kp.yamada(k), kp.yamada(without_color(k, color))
    finally:
        kp.settings.load(old_settings)


# Test

def uses_bond(endpoints):
    """Return True if any of the endpoints is on a bond."""
    return any(ep.attr.get("color") == "red" for ep in endpoints)


def check_diagram(kind, k, count):
    """Make random moves on one diagram and check it after each move."""
    if kind == "link":
        k = random.choice(kp.orientations(k))
    colors, polynomials = edge_colors(k), invariant(kind, k)
    max_crossings = k.number_of_crossings + MAX_EXTRA_CROSSINGS

    for _ in range(STEPS):
        kp.settings.allowed_moves = ALL_MOVES + ",PASS"
        locations = list(kp.find_pass_moves(k, change="nonincrease")) if random.random() < 0.6 else []
        if not locations:
            kp.settings.allowed_moves = ALL_MOVES
            k = kp.random_reidemeister_move(k, allow_increase=k.number_of_crossings < max_crossings) or k
            assert edge_colors(k) == colors, f"A Reidemeister move changed the colors: {k}"
            count["Reidemeister moves"] += 1
            continue

        # moves of a bond and moves over or under a bond are rare, so choose them more often
        with_bond = [location for location in locations if uses_bond(location[0]) or uses_bond(location[1])]
        location = random.choice(with_bond if with_bond and random.random() < 0.5 else locations)
        strand, path, turns = location
        moved = kp.pass_move(k, location)
        message = f"\ntype: {kind}\nbefore: {k}\nmove: {location}\nafter: {moved}"
        assert kp.sanity_check(moved), "The diagram is not valid." + message
        assert moved.number_of_crossings - k.number_of_crossings == len(path) - len(strand) <= 0, (
            "Wrong number of crossings." + message)
        assert edge_colors(moved) == colors, "The colors changed." + message
        assert invariant(kind, moved) == polynomials, "The polynomial changed." + message

        count["pass moves"] += 1
        count["pass moves with fewer crossings"] += len(path) < len(strand)
        count["pass moves where an end turns around a vertex"] += any(turns)
        count["pass moves of a bond"] += uses_bond(strand[:1])
        count["pass moves over or under a bond"] += uses_bond(path)
        k = moved

    # simplification with pass moves
    kp.settings.allowed_moves = ALL_MOVES + ",PASS"
    simplified = kp.simplify_decreasing(k)
    assert edge_colors(simplified) == colors, f"The simplification changed the colors: {k}"
    assert invariant(kind, simplified) == polynomials, f"The simplification changed the polynomial: {k}"


def run(repeat, show=False):
    """Run the test and return the number of moves of each type."""
    old_settings = kp.settings.dump()
    kp.settings.load({})
    random.seed(SEED)
    total = Counter()
    try:
        for i in range(repeat):
            start, count = time.time(), Counter()
            for kind, k in starting_diagrams():
                check_diagram(kind, k, count)
            total += count
            if show:
                print(f"Round {i + 1}/{repeat}: {count['pass moves']} pass moves and {count['Reidemeister moves']} "
                      f"Reidemeister moves are correct, {time.time() - start:.0f} s", flush=True)
    finally:
        kp.settings.load(old_settings)
    return total


def test_random_pass_moves():
    total = run(repeat=1)
    assert total["pass moves"] > 100


if __name__ == "__main__":
    for name, number in run(REPEAT, show=True).items():
        print(f"{number:6} {name}")
    print("Everything is correct.")
