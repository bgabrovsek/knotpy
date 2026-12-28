"""Tests for the bugs that were found when the module was cleaned."""

import subprocess
import sys
import os
from math import comb
from pathlib import Path

import pytest

import knotpy as kp
from knotpy.tables.name import clean_name, diagram_from_name, safe_clean_and_parse_name
from knotpy.tables.tests._helper import _safe_delete_file, _unique


def _color(k, color="red"):
    for ep in k.endpoints:
        ep.attr["color"] = color
    return k


# families

def _number_of_rootings(g):
    """Return the number of different choices of an oriented arc, i.e. 2 * arcs / automorphisms."""
    darts = [(v, i) for v in g.nodes for i in range(g.degree(v))]
    codes = set()
    for root in darts:
        index, queue, code = {root: 0}, [root], []
        for v, i in queue:
            for other in ((v, (i + 1) % g.degree(v)), tuple(g.twin((v, i)))[:2]):
                if other not in index:
                    index[other] = len(index)
                    queue.append(other)
                code.append(index[other])
        codes.add(tuple(code))
    return len(codes)


def test_generate_four_valent_graphs():
    """The number of rooted 4-valent plane graphs with n vertices is 2 * 3^n * C(2n, n) / ((n + 1)(n + 2))."""
    for n in range(1, 5):
        graphs = [kp.canonical(g) for g in kp.generate_planar_graphs(
            n + 2, "general_quadrangulation", dual=True, orientation_preserving=True)]
        assert len(set(graphs)) == len(graphs)
        rooted = sum(_number_of_rootings(g) for g in graphs)
        assert rooted == 2 * 3 ** n * comb(2 * n, n) // ((n + 1) * (n + 2))

    # K_4 is the only simple cubic plane graph with 4 vertices
    g, = kp.generate_planar_graphs(4, dual=True)
    assert kp.canonical(g) == kp.canonical(kp.wheel_graph(4))


def _number_of_diagram_rootings(k):
    """Return the same number as _number_of_rootings, but for diagrams with crossings."""
    darts = [(v, i) for v in k.nodes for i in range(k.degree(v))]
    codes = set()
    for root in darts:
        index, queue, code = {root: 0}, [root], []
        for v, i in queue:
            code.append((v in k.crossings, v in k.crossings and i % 2))
            for other in ((v, (i + 1) % k.degree(v)), tuple(k.twin((v, i)))[:2]):
                if other not in index:
                    index[other] = len(index)
                    queue.append(other)
                code.append(index[other])
        codes.add(tuple(code))
    return len(codes)


@pytest.mark.parametrize("vertex_degrees,counts", [
    ((), (2, 4, 20)), ((1,), (1, 0, 9)), ((3,), (1, 2, 20)), ((4,), (2, 6, 55)),
    ((3, 4), (3, 9, 93)),
])
def test_generate_knotted_diagrams(vertex_degrees, counts):
    for n, count in zip((2, 3, 4), counts):
        diagrams = list(kp.generate_knotted_diagrams(n, vertex_degrees))
        assert len(diagrams) == len(set(diagrams)) == count
        for k in diagrams:
            assert len(k) == n and kp.sanity_check(k)
            assert {k.degree(v) for v in k.vertices} <= set(vertex_degrees)
            assert bool(k.vertices) == bool(vertex_degrees)

        # a rooted graph has no symmetries, so each choice for its 4-valent vertices gives a different rooted diagram
        rooted = 0
        for g in kp.generate_planar_graphs(n, "polytope", degrees={*vertex_degrees, 4}, parallel_edges=True,
                                           orientation_preserving=True):
            four_valent = sum(g.degree(v) == 4 for v in g.vertices)
            choices = (3 if 4 in vertex_degrees else 2) ** four_valent
            if vertex_degrees and four_valent == n:
                choices -= 2 ** n
            rooted += choices * _number_of_rootings(g)
        assert sum(map(_number_of_diagram_rootings, diagrams)) == rooted


def test_generate_knotted_diagrams_of_knots():
    diagrams = list(kp.generate_knotted_diagrams([4, 1, 2, 3]))
    assert [len(k) for k in diagrams] == sorted(len(k) for k in diagrams)
    knots = [k for k in diagrams if kp.number_of_link_components(k) == 1]
    assert len(knots) == 11
    assert {kp.identify(k) for k in knots} == {"0_1", "3_1", "3_1*", "4_1"}
    for no_vertices in (None, [], set(), ()):
        assert list(kp.generate_knotted_diagrams(range(1, 5), no_vertices)) == diagrams
    assert list(kp.generate_knotted_diagrams({3, 4}, [3])) == [
        *kp.generate_knotted_diagrams(3, 3), *kp.generate_knotted_diagrams(4, 3)]

    for n, vertex_degrees in ((0, 3), ([2, -1], 3), (3, 0), (3, (-1, 3))):
        with pytest.raises(ValueError):
            kp.generate_knotted_diagrams(n, vertex_degrees)


def test_vertices_to_crossings():
    g = kp.wheel_graph(5)
    assert len(kp.vertices_to_crossings(g, "a").crossings) == 1
    assert len(kp.vertices_to_crossings(g, "a", all_crossing_signs=True)) == 2
    for vertices in ("z", ["a", "z"], ["b"]):
        with pytest.raises(ValueError):
            kp.vertices_to_crossings(g, vertices)


def test_large_graphs_and_oriented_unlink():
    assert len(kp.path_graph(60)) == 60  # more than the number of letters
    k = kp.unlink(3, oriented=True)
    assert k.is_oriented() and kp.sanity_check(k) and kp.number_of_link_components(k) == 3


# names

def test_names():
    for name in ("3_1a", "3_an", "a", "3_1#4_1"):
        with pytest.raises(ValueError):
            clean_name(name)
        assert safe_clean_and_parse_name(name) is None
    # the names returned by identify are valid
    for name in ("-T3_1", "+T3_1", "3_1*", "+3_1*", "L5a_1*", "T3_1*", "culprit"):
        assert diagram_from_name(name).name == name
        assert kp.PlanarDiagram(name) is not None


def test_not_in_the_table():
    assert kp.symmetry_type("13a_1") is None
    assert kp.theta_precomputed_yamada("T3_1+-") is None


# identify

def test_identify_disjoint_union():
    trefoil, eight, theta = kp.knot("3_1"), kp.knot("4_1"), kp.theta("T3_1")
    assert set(kp.identify(kp.disjoint_union(trefoil, eight)).split(" ⊔ ")) == {"3_1", "4_1"}
    assert kp.identify(kp.unlink(2)) == "0_1 ⊔ 0_1"
    assert set(kp.identify(kp.disjoint_union(eight, theta)).split(" ⊔ ")) == {"4_1", "T3_1"}
    assert kp.symmetry_type(kp.disjoint_union(trefoil, eight)) is None

    colored = _color(kp.disjoint_union(eight, theta))
    assert "red" not in kp.identify(colored, with_color=False)
    assert kp.identify(colored).count("(red)") == 2


def test_identify_disjoint_union_with_unknown_part(capsys):
    k = kp.connected_sum(kp.knot("3_1"), kp.link("L2a_1"))
    assert kp.identify(k) is None
    assert kp.identify(kp.disjoint_union(k, kp.theta("T3_1"))) is None
    assert capsys.readouterr().out == ""


def test_identify_ignores_attributes():
    """10_132 and 5_1* have the same polynomial, so the diagram must be found in the table."""
    for name in ("10_132", "+10_132"):
        assert kp.identify(_color(kp.knot(name))) == name + "(red)"
        k = kp.knot(name)
        k.framing = 3
        assert kp.identify(k) == name


# files

@pytest.mark.parametrize("notation", ["native", "em", "condensed em", "pd", "condensed pd", "cpd", "dt", "plantri"])
def test_save_and_load_in_all_notations(notation):
    diagrams = [kp.knot("3_1"), kp.knot("4_1")]
    if notation == "plantri":
        diagrams = [kp.project(k) for k in diagrams]
    diagrams = [kp.canonical(k) for k in diagrams]
    filename = _unique + "_notation.txt"

    kp.save_diagrams(filename, diagrams, notation=notation)
    loaded = [kp.canonical(k) for k in kp.load_diagrams(filename)]
    if notation == "dt":  # the mirror image is not determined
        assert [kp.identify(k).rstrip("*") for k in loaded] == ["3_1", "4_1"]
    else:
        assert loaded == diagrams

    kp.save_diagram_sets(filename, [diagrams], notation=notation)
    assert [len(diagram_set) for diagram_set in kp.load_diagram_sets(filename)] == [2]

    kp.save_invariant_table(filename, [{"diagram": k, "n": 1} for k in diagrams], notation=notation)
    assert list(kp.load_invariant_table(filename).values()) == [{"n": 1}, {"n": 1}]
    _safe_delete_file(filename)


def test_names_with_a_hash_and_non_ascii_letters():
    k = kp.connected_sum(kp.knot("3_1"), kp.knot("4_1"))
    k.name = "3_1#4_1 Gabrovšek"
    filename = _unique + "_hash.txt"

    kp.save_diagrams(filename, [k], comment="A comment # with č")
    with open(filename, "a", encoding="utf-8") as f:
        f.write("# comment\n\na=V(b0) b=V(a0)  # comment\n")
    loaded = kp.load_diagrams(filename)
    assert len(loaded) == 2 and loaded[0].name == k.name

    table = {"3_1#4_1": {"diagram": k, "n": 1}}
    kp.save_invariant_table(filename, table)
    assert kp.load_invariant_table(filename) == table
    assert kp.load_invariant_table(filename)["3_1#4_1"]["diagram"].name == k.name
    _safe_delete_file(filename)


def test_table_is_not_overwritten_after_an_error():
    filename = _unique + "_table.csv"
    kp.save_invariant_table(filename, {"3_1": {"n": 1}})
    with pytest.raises(ValueError):
        kp.save_invariant_table(filename, {"3_1": {"n": 2}}, notation="unknown")
    with pytest.raises(ValueError):
        kp.save_invariant_table(filename, [{"n": 2}])
    with pytest.raises(TypeError):
        kp.save_invariant_table(filename, "table")
    assert kp.load_invariant_table(filename) == {"3_1": {"n": 1}}
    _safe_delete_file(filename)


def test_count_lines():
    filename = _unique + "_lines.txt"
    Path(filename).write_text("")
    assert kp.count_lines(filename) == 0
    _safe_delete_file(filename)

    for filename in (_unique + "_lines.txt", _unique + "_lines.txt.gz"):
        kp.save_diagrams(filename, kp.knots(5), comment="comment")
        assert kp.count_lines(filename) == 3  # the header and two knots
        _safe_delete_file(filename)


# parallel computation

_SCRIPT = """
import sys
import knotpy as kp
from knotpy.tables.parallel_writer import save_invariants_parallel

def failing(k):
    raise ValueError("no value")

if __name__ == "__main__":
    folder = sys.argv[1]
    filename = folder + "/table.csv"
    unnamed = kp.knot("5_1")
    del unnamed.attr["name"]
    knots = [kp.knot("3_1"), kp.knot("4_1"), unnamed]

    errors = save_invariants_parallel(filename, knots, {"writhe": kp.writhe, "failing": failing}, workers=2)
    assert len(errors) == 3 and len(errors["3_1"]) == 1, errors
    table = kp.load_invariant_table(filename)
    assert table["3_1"]["writhe"] == kp.writhe(knots[0]) and table["3_1"]["failing"] is None, table
    assert table["3_1"]["diagram"] == knots[0] and len(table) == 3

    # the rows of other invariants are not used
    try:
        save_invariants_parallel(filename, knots, {"jones": kp.jones}, workers=2)
    except ValueError as error:
        assert "scratch_dir" in str(error)
    else:
        raise AssertionError("old rows were used")

    # the rows of other diagrams with the same names are not used
    mirrored = kp.mirror(knots[0])
    mirrored.name = "3_1"
    save_invariants_parallel(filename, [mirrored], {"writhe": kp.writhe, "failing": failing}, workers=2)
    assert kp.load_invariant_table(filename)["3_1"]["writhe"] == kp.writhe(mirrored)
"""


def test_save_invariants_parallel(tmp_path):
    script = tmp_path / "script.py"
    script.write_text(_SCRIPT, encoding="utf-8")
    environment = {
        **os.environ,
        "PYTHONPATH": str(Path(kp.__file__).parents[1]),
        "PYTHONIOENCODING": "utf-8",
    }
    result = subprocess.run(
        [sys.executable, str(script), str(tmp_path)],
        capture_output=True, encoding="utf-8", env=environment, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
