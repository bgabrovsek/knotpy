"""Pass move: lift a strand and lay it down along another path, with fewer crossings if possible.

A strand that is over everything it crosses is replaced by another strand with the same ends, which is also over
everything it crosses, and similarly for a strand that is under everything. One pass move replaces a sequence of moves
R1 - R4, including those that first add crossings. If R5 is allowed and the strand ends at a vertex, its end can also be
moved around the vertex, over (or under) the other arcs at this vertex. The move is also called a strand pickup (in
SnapPy) or a strand flip.

This is not the move with the same name in which two parallel strands pass through two other parallel strands. That one
can change the knot, this one cannot.

A strand that has only virtual crossings can also be moved, the new crossings are then virtual (this is the detour move
of virtual knots).
"""

from __future__ import annotations

__all__ = ["find_pass_moves", "choose_pass_move", "pass_move"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from collections import deque
from collections.abc import Hashable, Iterable, Iterator, Sequence
from fractions import Fraction
from itertools import product
from typing import NamedTuple

from knotpy._settings import settings
from knotpy.algorithms.remove import remove_bivalent_vertex
from knotpy.algorithms.subdivide import subdivide_endpoint, subdivide_endpoint_by_crossing
from knotpy.classes.endpoint import Endpoint
from knotpy.classes.node import Crossing, Vertex, VirtualCrossing
from knotpy.classes.planardiagram import Diagram
from knotpy.reidemeister._utils import (
    _choose,
    _insert_crossing,
    _is_allowed_change,
    _is_virtual,
    _prepare,
    _remove_crossing,
    _trace,
)
from knotpy.utils.dict_utils import common_dict

# In this module, an endpoint is mostly given as a pair (node, position). A strand is a list of the endpoints at which
# it enters its crossings. A path is a list of endpoints: the arc at each of them is crossed in the CCW direction around
# the node of the endpoint. The face of an endpoint is on its CW side, so the path goes from the face of the endpoint to
# the face of its twin. The turns tell over how many arcs both ends of the strand move around their vertices.
Pair = tuple[Hashable, int]
PassMove = tuple[list[Endpoint], list[Endpoint], tuple[int, int]]
Word = tuple[int, ...]

_MAX_TURNS = 2  # how many times the new strand can turn around its own end, compared to the old one


# Strands

def _level(k: Diagram, ep: Pair) -> str | None:
    """Return "over", "under", or "virtual" for an endpoint of a crossing, None for an endpoint of a vertex."""
    node, position = ep
    if isinstance(k.nodes[node], Crossing):
        return "over" if position % 2 else "under"
    return "virtual" if _is_virtual(k, node) else None


def _opposite(ep: Pair) -> Pair:
    """Return the endpoint on the other side of a crossing."""
    return ep[0], (ep[1] + 2) % 4


def _follow(k: Diagram, start: Pair) -> list[Pair]:
    """Return the endpoints at which a strand enters the crossings, from the given one until the level changes."""
    level = _level(k, start)
    strand = [start]
    while _level(k, ep := tuple(k.twin(_opposite(strand[-1])))) == level and ep != start:
        strand.append(ep)
    return strand


def _maximal_strands(k: Diagram) -> Iterator[tuple[list[Pair], bool]]:
    """Iterate over all maximal strands of one level. The second value is True if the strand is a closed component."""
    visited = set()
    for node, node_inst in k.nodes.items():
        if isinstance(node_inst, Vertex):
            continue
        for position in (0, 1):
            if (node, position) in visited:
                continue
            strand = _follow(k, (node, position))
            is_closed = tuple(k.twin(_opposite(strand[-1]))) == strand[0]
            if not is_closed:  # go to the other end and then back along the whole strand
                strand = _follow(k, _opposite(_follow(k, _opposite(strand[0]))[-1]))
            visited.update((crossing, i % 2) for crossing, i in strand)
            yield strand, is_closed


# Words. If the strand must not be moved across some nodes (obstacles), the new path must be homotopic to the old one in
# the sphere without the obstacles. The fundamental group is free. Every arc gets a word, so that the product of words
# of the arcs that a curve crosses is its homotopy class.

def _multiply(*words: Word) -> Word:
    """Return the reduced product of words in a free group, where -i is the inverse of the generator i."""
    result = []
    for word in words:
        for letter in word:
            if result and result[-1] == -letter:
                result.pop()
            else:
                result.append(letter)
    return tuple(result)


def _inverse(word: Word) -> Word:
    return tuple(-letter for letter in reversed(word))


def _connected_nodes(k: Diagram, start: Hashable) -> dict[Hashable, Pair | None]:
    """Return the nodes connected to a node in BFS order, together with the endpoints that lead back to the start."""
    parents = {start: None}
    queue = deque([start])
    while queue:
        for ep in k.nodes[queue.popleft()]:
            if ep.node not in parents:
                parents[ep.node] = tuple(ep)
                queue.append(ep.node)
    return parents


def _arc_words(k: Diagram, root: Hashable, obstacles: set[Hashable]) -> dict[Pair, Word]:
    """Return the words of all endpoints connected to the root, which must be an obstacle.

    The word of an endpoint belongs to a curve that crosses the arc in the CCW direction around the node.

    The arcs outside a spanning tree have trivial words (their duals form a spanning tree of the faces). The word of an
    arc of the tree is a new generator if it leads to an obstacle, otherwise it is given by the other arcs at the node,
    since a curve around the node must have a trivial word.
    """
    parents = _connected_nodes(k, root)
    words = {(node, position): () for node in parents for position in range(k.degree(node))}
    for generator, (node, parent) in enumerate(reversed(list(parents.items())), start=1):
        if parent is None:
            continue
        degree = k.degree(node)
        if node in obstacles:
            word = (generator,)
        else:
            word = _inverse(_multiply(*(words[node, (parent[1] + i) % degree] for i in range(1, degree))))
        words[parent] = word
        words[tuple(k.twin(parent))] = _inverse(word)
    return words


# Paths

class _PathEnds(NamedTuple):
    """First and last face of a path, the allowed words of the path, and the turns of both ends around the vertices."""
    face1: int
    face2: int
    words: Iterable[Word]
    turns: tuple[int, int]


class _Regions:
    """Regions of the diagram without a strand, i.e. faces joined along the arcs of the strand.

    Args:
        k: Diagram.
        faces: Dictionary {endpoint: index of its face}.
        strand: Strand that is removed.
        strand_arcs: Endpoints, one for each arc of the strand.
        words: Words of the endpoints, or None if there are no obstacles.
    """

    def __init__(self, k: Diagram, faces: dict[Pair, int], strand: Sequence[Pair], strand_arcs: Iterable[Pair],
                 words: dict[Pair, Word] | None) -> None:
        self.k, self.faces, self.words = k, faces, words
        strand_arcs = set(strand_arcs)
        strand_arcs |= {tuple(k.twin(ep)) for ep in strand_arcs}

        # join the faces, the word of a face belongs to a curve from the first face of the region to this face
        neighbours = {face: [] for face in faces.values()}
        for ep in strand_arcs:
            neighbours[faces[ep]].append(ep)
        self.region = {}
        self.face_word = {}
        self.not_simple = set()  # regions with obstacles in more than one boundary component
        for start in neighbours:
            if start in self.region:
                continue
            self.region[start], self.face_word[start] = start, ()
            queue = deque([start])
            while queue:
                face = queue.popleft()
                for ep in neighbours[face]:
                    new_face = faces[tuple(k.twin(ep))]
                    word = _multiply(self.face_word[face], words[ep]) if words else ()
                    if new_face not in self.region:
                        self.region[new_face], self.face_word[new_face] = start, word
                        queue.append(new_face)
                    elif word != self.face_word[new_face]:
                        self.not_simple.add(start)

        # when the strand is removed, the two arcs that it crosses at a crossing become one arc
        self._joined = {}
        for node, position in strand:
            arms = [(node, (position + i) % 4) for i in (1, 3)]
            if strand_arcs.isdisjoint(arms):
                arc1, arc2 = self.arc(arms[0]), self.arc(arms[1])
                if arc1 != arc2:
                    self._joined[arc1] = arc2

        # exits of each region: (endpoint, new region, word)
        self.exits = {region: [] for region in self.region.values()}
        visited = set()
        for ep in faces:
            if ep in strand_arcs or (arc := self.arc(ep)) in visited:
                continue
            visited.add(arc)
            twin = tuple(k.twin(ep))
            for ep1, ep2 in ((ep, twin), (twin, ep)):
                face1, face2 = faces[ep1], faces[ep2]
                region1, region2 = self.region[face1], self.region[face2]
                if region1 != region2:
                    word = ()
                    if words:
                        word = _multiply(self.face_word[face1], words[ep1], _inverse(self.face_word[face2]))
                    self.exits[region1].append((ep1, region2, word))

    def arc(self, ep: Pair) -> frozenset[Pair]:
        """Return the arc at an endpoint. Of the arcs that become one arc without the strand, always return the same."""
        arc = frozenset((ep, tuple(self.k.twin(ep))))
        while arc in self._joined:
            arc = self._joined[arc]
        return arc

    def shortest_paths(
        self, ends: Sequence[_PathEnds], max_length: int
    ) -> Iterator[tuple[list[Pair], tuple[int, int]]]:
        """Iterate over the shortest paths that visit each region at most once, together with the turns of the ends.

        Args:
            ends: Possible ends of the path. The shortest paths between any of these ends are given.
            max_length: Maximal number of crossed arcs.
        """
        searches = []
        distances = {}
        for face1, face2, words, turns in ends:
            start, end = self.region[face1], self.region[face2]
            if start in self.not_simple or end in self.not_simple:
                continue
            if end not in distances:
                distances[end] = self._distances(end)
            if distances[end].get(start, max_length + 1) <= max_length:
                words = {_multiply(self.face_word[face1], w, _inverse(self.face_word[face2])) for w in words}
                searches.append((start, end, words, turns))

        def paths(region: int, end: int, length: int, words: set[Word], word: Word, visited: tuple[int, ...]
                  ) -> Iterator[list[Pair]]:
            """Iterate over the paths of the given length from a region to the end."""
            if length == 0:
                if region == end and word in words:
                    yield []
                return
            for ep, new_region, arc_word in self.exits[region]:
                if new_region not in visited and distances[end].get(new_region, length) < length:
                    new_word = _multiply(word, arc_word) if arc_word else word
                    for path in paths(new_region, end, length - 1, words, new_word, (*visited, new_region)):
                        yield [ep, *path]

        is_found = False
        for length in range(max_length + 1):
            for start, end, words, turns in searches:
                if distances[end][start] <= length:
                    for path in paths(start, end, length, words, (), (start,)):
                        is_found = True
                        yield path, turns
            if is_found:
                return

    def _distances(self, end: int) -> dict[int, int]:
        """Return the distances of regions from the given one."""
        distances = {end: 0}
        queue = deque([end])
        while queue:
            region = queue.popleft()
            for _, new_region, _ in self.exits[region]:
                if new_region not in distances and new_region not in self.not_simple:
                    distances[new_region] = distances[region] + 1
                    queue.append(new_region)
        return distances


def _face_indices(k: Diagram) -> dict[Pair, int]:
    """Return the dictionary {endpoint: index of its face}."""
    return {tuple(ep): i for i, face in enumerate(k.faces) for ep in face}


def _is_leaf(k: Diagram, node: Hashable) -> bool:
    """Return True if the node is a vertex of degree 1."""
    return k.degree(node) == 1


def _strand_arcs(strand: Sequence[Pair]) -> list[Pair]:
    """Return one endpoint for each arc of the strand, including the first and the last one."""
    return [*strand, _opposite(strand[-1])]


def _can_turn(k: Diagram, strand: Sequence[Pair], node: Hashable) -> bool:
    """Return True if the end of the strand can be moved around the node by R5 moves."""
    return (
        "R5" in settings.allowed_moves
        and isinstance(k.nodes[node], Vertex)
        and k.degree(node) > 2
        and (k.degree(node) == 3 or not settings.r5_only_trivalent)
        and not _is_virtual(k, strand[0][0])
    )


def _turning_ends(k: Diagram, strand: Sequence[Pair]) -> list[tuple[bool, bool]]:
    """Return the possible pairs (can the beginning of the strand turn, can its end turn).

    If both ends of the strand are at the same vertex, only one of them turns at a time.
    """
    node1, node2 = k.twin(strand[0]).node, k.twin(_opposite(strand[-1])).node
    can_turn1, can_turn2 = _can_turn(k, strand, node1), _can_turn(k, strand, node2)
    if node1 == node2 and can_turn1:
        return [(True, False), (False, True)]
    return [(can_turn1, can_turn2)]


def _paths_without_obstacles(
    k: Diagram, faces: dict[Pair, int], strand: list[Pair], is_closed: bool
) -> Iterator[tuple[list[Pair], tuple[int, int]]]:
    """Iterate over the shortest paths that replace a maximal strand, together with the turns of the ends."""
    if is_closed:
        yield [], (0, 0)
        return
    regions = _Regions(k, faces, strand, _strand_arcs(strand), None)
    (node1, position1), (node2, position2) = k.twin(strand[0]), k.twin(_opposite(strand[-1]))
    degree1, degree2 = k.degree(node1), k.degree(node2)
    ends = {}
    for can_turn1, can_turn2 in _turning_ends(k, strand):
        for turns in product(range(degree1 - 1 if can_turn1 else 1), range(degree2 - 1 if can_turn2 else 1)):
            face1 = faces[node1, (position1 + turns[0] + 1) % degree1]
            face2 = faces[node2, (position2 + turns[1] + 1) % degree2]
            ends[turns] = _PathEnds(face1, face2, [()], turns)

    old_arcs = [regions.arc((node, (position + 1) % 4)) for node, position in strand]
    number_of_crossings = len({node for node, _ in strand})
    for path, turns in regions.shortest_paths(list(ends.values()), number_of_crossings):
        if turns != (0, 0) or [regions.arc(ep) for ep in path] != old_arcs:  # otherwise, nothing changes
            yield path, turns


def _old_word(strand: Sequence[Pair], words: dict[Pair, Word]) -> Word:
    """Return the word of the curve that goes along the strand on its left side."""
    return _multiply(*(_inverse(words[node, (position + 3) % 4]) for node, position in strand))


def _paths_with_obstacles(
    k: Diagram, strand: list[Pair], obstacles: set[Hashable]
) -> Iterator[tuple[list[Pair], tuple[int, int]]]:
    """Iterate over the shortest paths that replace a strand (not a closed component), without crossing the obstacles.

    If an end of the strand is not at a terminus or at a vertex around which it can turn, it is marked by a new vertex.

    The strand can be moved over one of its own ends (this is a kink), but not over both: the strand is raised from one
    end to the other, so only one of the ends is below the whole strand. Virtual strands do not have this limitation.
    """
    is_virtual = _is_virtual(k, strand[0][0])
    first, last = strand[0], _opposite(strand[-1])
    number_of_crossings = len({node for node, _ in strand})
    yielded = []

    for can_turn in _turning_ends(k, strand):
        marked = k.copy()
        ends = []  # endpoints at both ends of the strand
        original = {}
        for ep, can_turn_ in zip((first, last), can_turn):
            if can_turn_ or _is_leaf(k, k.twin(ep).node):
                ends.append(tuple(marked.twin(ep)))
            else:
                marker = subdivide_endpoint(marked, ep)
                ends.append((marker, 0))
                original[marker, 1] = ep
        (node1, position1), (node2, position2) = ends
        degree1, degree2 = marked.degree(node1), marked.degree(node2)
        # the arc at a terminus does not separate two faces, turning around the terminus is considered below
        strand_arcs = [ep for ep in _strand_arcs(strand) if not _is_leaf(marked, marked.twin(ep).node)]
        all_faces = _face_indices(marked)

        choices = [set()] if is_virtual or not obstacles.isdisjoint((node1, node2)) else [{node1}, {node2}]
        for fixed_ends in choices:
            punctures = obstacles | fixed_ends
            words = _arc_words(marked, next(iter(punctures)), punctures)
            faces = {ep: face for ep, face in all_faces.items() if ep in words}  # without other components
            regions = _Regions(marked, faces, strand, strand_arcs, words)

            # words of curves around the ends, they start on the left side of the strand
            around1 = [words[node1, (position1 + i) % degree1] for i in range(1, degree1 + 1)]
            around2 = [words[node2, (position2 + i) % degree2] for i in range(degree2)]
            powers1, powers2 = (
                {_multiply(*[w] * i) for w in (turn, _inverse(turn)) for i in range(_MAX_TURNS + 1)}
                for turn in (_multiply(*around1), _multiply(*around2))
            )
            old_word = _old_word(strand, words)
            path_ends = []
            for turns in product(range(degree1 - 1 if can_turn[0] else 1), range(degree2 - 1 if can_turn[1] else 1)):
                turn1, turn2 = turns
                path_ends.append(_PathEnds(
                    faces[node1, (position1 + turn1 + 1) % degree1],
                    faces[node2, (position2 + turn2 + 1) % degree2],
                    [_multiply(_inverse(_multiply(*around1[:turn1])), w1, old_word, w2, *around2[:turn2 + 1])
                     for w1, w2 in product(powers1, powers2)],
                    turns,
                ))

            arms = [regions.arc((node, (position + 1) % 4)) for node, position in (strand[0], strand[-1])]
            for path, turns in regions.shortest_paths(path_ends, number_of_crossings):
                # if the first or the last crossing stays the same, the move is found for a shorter strand
                if path and any(regions.arc(path[i]) == arms[i] and turns[i] == 0 for i in (0, -1)):
                    continue
                path = [original.get(ep, ep) for ep in path]
                if (path, turns) not in yielded:
                    yielded.append((path, turns))
                    yield path, turns


def _obstacles(k: Diagram, is_virtual: bool) -> set[Hashable]:
    """Return the nodes across which a strand cannot be moved (termini, some vertices and virtual crossings)."""
    only_leaves = "R4" in settings.allowed_moves and not settings.pass_crossings_only
    obstacles = {v for v in k.vertices if _is_leaf(k, v) or not only_leaves}
    return obstacles if is_virtual else obstacles | set(k.virtual_crossings)


# Framing

def _framing_change(
    k: Diagram, strand: Sequence[Pair], path: Sequence[Pair], turns: tuple[int, int]
) -> int | Fraction | None:
    """Return the change of the framing, or None if it is not defined.

    The strand is closed by a walk along other arcs, from its end to its beginning. The change is the difference of the
    signs of crossings between the strand and this walk. If such a walk does not exist, the strand is a bridge of the
    graph and None is returned. Every arc over which an end turns contributes ±1/2, as an R5 move.
    """
    level = _level(k, strand[0])
    first, last = strand[0], _opposite(strand[-1])
    if level == "virtual" or tuple(k.twin(first)) == last:
        return 0

    # find the walk, i.e. the endpoints at which it enters the nodes
    start = tuple(k.twin(last))
    own = {ep for entry in strand for ep in (entry, _opposite(entry))}
    previous = {start: None}
    queue = deque([start])
    end = None
    while queue and end is None:
        ep = queue.popleft()
        node, position = ep
        if isinstance(k.nodes[node], Vertex):
            exits = [(node, i) for i in range(k.degree(node)) if i != position]
        else:
            exits = [_opposite(ep)]
        for exit_ep in exits:
            new_ep = tuple(k.twin(exit_ep))
            if new_ep == first:
                end = ep
                break
            if new_ep not in previous and new_ep not in own:
                previous[new_ep] = ep
                queue.append(new_ep)
    if end is None:
        return None
    walk = []
    while end is not None:
        walk.append(end)
        end = previous[end]

    # instead of turning the ends, let the path cross the arcs at the vertices, R5 moves then remove these crossings
    (node1, position1), (node2, position2) = k.twin(first), k.twin(last)
    path = [
        *((node1, (position1 + i) % k.degree(node1)) for i in range(1, turns[0] + 1)),
        *path,
        *(tuple(k.twin((node2, (position2 + i) % k.degree(node2)))) for i in range(turns[1], 0, -1)),
    ]
    over_sign = 1 if level == "over" else -1
    change = -over_sign * Fraction(sum(turns), 2) if sum(turns) else 0
    entries = dict(strand)
    for node, position in walk:  # old crossings
        if node in entries:
            change -= over_sign * (-1 if (entries[node] - position) % 4 == 1 else 1)
    # an arc is directed towards its endpoint in the walk; the last arc of the walk ends at the strand
    directed_arcs = [*walk, first]
    for ep in path:  # new crossings
        twin = tuple(k.twin(ep))
        change += over_sign * (directed_arcs.count(ep) - directed_arcs.count(twin))
    return change


# Move

def find_pass_moves(k: Diagram, change: str = "decrease") -> Iterator[PassMove]:
    """Iterate over pass moves that do not increase the number of crossings.

    A move is given by a triple (strand, path, turns). The strand is the list of endpoints at which the strand
    enters its crossings, it is over, under, or virtual at all of them. The path is the list of endpoints whose arcs
    are crossed by the new strand, in the CCW direction around the node. The turns are two numbers, one for each end
    of the strand: if the end is at a vertex, it moves over (or under) this many arcs in the CCW direction around
    the vertex. They are 0 if R5 is not in ``settings.allowed_moves``. Only shortest paths are given.

    The strand is never moved across a vertex of degree 1 (a terminus of a knotoid), and a strand that is not virtual is
    never moved across a virtual crossing. If ``settings.pass_crossings_only`` is True, or if R4 is not in
    ``settings.allowed_moves``, the strand is not moved across any vertex.

    If the diagram is framed, strands that are bridges of the graph are skipped.

    Args:
        k: Diagram.
        change: How the number of crossings changes: "decrease" (or "reduce"), "preserve" (or "constant"), or
            "nonincrease". It never increases.

    Raises:
        ValueError: If ``change`` is not one of the options.
    """
    if "PASS" not in settings.allowed_moves:
        return
    is_allowed = _is_allowed_change(change)

    faces = _face_indices(k)
    all_obstacles = {}
    for strand, is_closed in _maximal_strands(k):
        is_virtual = _is_virtual(k, strand[0][0])
        if is_virtual not in all_obstacles:
            all_obstacles[is_virtual] = _obstacles(k, is_virtual)
        obstacles = all_obstacles[is_virtual]
        if len(obstacles) > 1:
            obstacles = obstacles.intersection(_connected_nodes(k, strand[0][0]))

        if len(obstacles) <= 1:  # the sphere without one point is simply connected
            moves = ((strand, *move) for move in _paths_without_obstacles(k, faces, strand, is_closed))
        elif is_closed and not _old_word(strand, _arc_words(k, next(iter(obstacles)), obstacles)):
            moves = [(strand, [], (0, 0))]
        else:
            n = len(strand)
            if is_closed:
                parts = [(2 * strand)[i:i + length] for length in range(n - 1, 0, -1) for i in range(n)]
            else:
                parts = [strand[i:i + length] for length in range(n, 0, -1) for i in range(n - length + 1)]
            moves = ((part, *move) for part in parts for move in _paths_with_obstacles(k, part, obstacles))

        for old, path, turns in moves:
            if not is_allowed(len(path) - len({node for node, _ in old})):
                continue
            if k.is_framed() and _framing_change(k, old, path, turns) is None:
                continue
            yield [k.endpoint_from_pair(ep) for ep in old], [k.endpoint_from_pair(ep) for ep in path], turns


def choose_pass_move(k: Diagram, change: str = "decrease", random: bool = False) -> PassMove | None:
    """Return the first (or a random) pass move, or None if it does not exist, see :func:`find_pass_moves`."""
    return _choose(find_pass_moves(k, change), random)


def pass_move(k: Diagram, location: PassMove, inplace: bool = False) -> Diagram:
    """Make a pass move, i.e. remove a strand and connect its ends along another path.

    If the diagram is framed, the framing changes as with R1 and R5 moves.

    Args:
        k: Diagram.
        location: Triple (strand, path, turns), see :func:`find_pass_moves`.
        inplace: If True, change ``k``, otherwise return a copy.

    Raises:
        ValueError: If the diagram is framed and the change of the framing is not defined.
    """
    strand, path = ([tuple(ep) for ep in endpoints] for endpoints in location[:2])
    turns = location[2]
    k = _prepare(k, "PASS", inplace)
    if k.is_framed():
        framing_change = _framing_change(k, strand, path, turns)
        if framing_change is None:
            raise ValueError("The change of the framing is not defined, since the strand is a bridge of the graph.")
        k.framing += framing_change

    level = _level(k, strand[0])
    old_crossings = dict.fromkeys(node for node, _ in strand)
    attr = common_dict(*(k.nodes[crossing].attr for crossing in old_crossings))

    # the new crossings are first inserted into the arcs that will be crossed, since these arcs change later
    arc_position = 1 if level == "under" else 0
    new_crossings = [subdivide_endpoint_by_crossing(k, ep, arc_position, **attr) for ep in path]
    if level == "virtual":
        k.convert_nodes(new_crossings, VirtualCrossing)

    # mark the ends of the strand by temporary vertices
    ends = [tuple(k.twin(ep)) for ep in (strand[0], _opposite(strand[-1]))]
    markers = [subdivide_endpoint(k, ep) for ep in (strand[0], _opposite(strand[-1]))]
    for crossing in old_crossings:
        _remove_crossing(k, crossing)

    ep = (markers[0], 0)
    for crossing in new_crossings:
        _insert_crossing(k, ep, crossing, arc_position + 1)
        ep = (crossing, (arc_position + 3) % 4)
    for marker in markers:
        remove_bivalent_vertex(k, marker)
    for (node, position), turn in zip(ends, turns):
        if turn:
            degree = k.degree(node)
            permutation = list(range(degree))
            permutation[position] = (position + turn) % degree
            for i in range(1, turn + 1):
                permutation[(position + i) % degree] = (position + i - 1) % degree
            k.permute_node(node, permutation)

    _trace(k, "PASS ")
    return k
