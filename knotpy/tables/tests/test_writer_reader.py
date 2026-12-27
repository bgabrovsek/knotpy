"""Save and load a table of invariants, given as a list or a dictionary."""

import knotpy as kp
from knotpy.tables.tests._helper import _safe_delete_file, _unique

_KNOTOIDS = [
    "a=V(b0) b=X(a0 c0 d3 c1) c=X(b1 b3 e3 f0) d=X(f3 f2 e1 b2) e=X(g0 d2 f1 c2) f=X(c3 e2 d1 d0) g=V(e0) ['name'=1]",
    "a=V(b0) b=V(a0) ['name'=2]",
    "a=V(b3) b=X(c3 d0 c0 a0) c=X(b2 e0 e3 b0) d=X(b1 f0 f3 g0) e=X(c1 f2 f1 c2) f=X(d1 e2 e1 d2) g=V(d3) ['name'=3]",
    "a=V(b0) b=X(a0 c0 c3 d0) c=X(b1 e0 d1 b2) d=X(b3 c2 f3 e1) e=X(c1 d3 f1 f0) f=X(e3 e2 g0 d2) g=V(f2) ['name'=4]",
]


def _save_and_load(table):
    filename = _unique + "_writer_reader.txt"
    kp.save_invariant_table(filename=filename, table=table)
    loaded = kp.load_invariant_table(filename=filename)
    _safe_delete_file(filename)
    return loaded


def _rows():
    diagrams = [kp.from_knotpy_notation(s) for s in _KNOTOIDS]
    return [{"diagram": k, "affine": kp.affine_index_polynomial(k)} for k in diagrams]


def test_writer_table_diagram():
    rows = _rows()
    assert _save_and_load(rows) == {row["diagram"]: {"affine": row["affine"]} for row in rows}


def test_writer_dict_diagram():
    table = {row["diagram"]: {"affine": row["affine"]} for row in _rows()}
    assert _save_and_load(table) == table


def test_writer_table_name():
    rows = _rows()
    named_rows = [{"name": row["diagram"].name, **row} for row in rows]
    assert _save_and_load(named_rows) == {str(row["diagram"].name): row for row in rows}


def test_writer_dict_name():
    table = {str(row["diagram"].name): row for row in _rows()}
    assert _save_and_load(table) == table
