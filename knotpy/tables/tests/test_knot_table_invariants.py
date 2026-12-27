"""Save and load a table of invariants, where the keys are names or diagrams."""

from functools import partial

from sympy import sympify

import knotpy as kp
from knotpy.notation.em import from_condensed_em_notation
from knotpy.tables.invariant_reader import _evaluate_dictionary, load_invariant_table
from knotpy.tables.invariant_writer import save_invariant_table
from knotpy.tables.tests._helper import _safe_delete_file, _unique


def _table():
    table = {
        "3_1": {
            "diagram": from_condensed_em_notation("b1c0c3b2,c1a0a3c2,a1b0b3a2"),
            "alexander": sympify("t**2 - t + 1"),
            "jones": sympify("-t**4 + t**3 + t"),
            "unknotting": 1,
            "symmetry": "reversible",
        },
        "4_1": {
            "diagram": from_condensed_em_notation("c3d0b3b2,d3c0a3a2,b1d2d1a0,a1c2c1b0"),
            "alexander": sympify("t**2 - 3*t + 1"),
            "jones": sympify("t**2 - t + 1 - 1/t + t**(-2)"),
            "unknotting": 1,
            "symmetry": "fully amphicheiral",
        },
        "5_1": {
            "diagram": from_condensed_em_notation("c1d0d3c2,d1e0e3d2,e1a0a3e2,a1b0b3a2,b1c0c3b2"),
            "alexander": sympify("t**4 - t**3 + t**2 - t + 1"),
            "jones": sympify("-t**7 + t**6 - t**5 + t**4 + t**2"),
            "unknotting": 2,
            "symmetry": "reversible",
        },
    }
    for name, row in table.items():
        row["diagram"].name = name
    return table


def _check(table, filename):
    save_invariant_table(filename, table, comment="This is a comment\nin two lines")
    assert load_invariant_table(filename) == table

    lazy = kp.LazyDict(partial(load_invariant_table, filename=filename, evaluate=False), _evaluate_dictionary)
    assert dict(lazy.items()) == table

    first_key = next(iter(table))
    assert load_invariant_table(filename, only_field_name="jones")[first_key] == table[first_key]["jones"]
    _safe_delete_file(filename)


def test_keys_are_names():
    _check(_table(), _unique + "_knot_table.csv")


def test_keys_are_diagrams():
    table = {row.pop("diagram"): row for row in _table().values()}
    _check(table, _unique + "_knot_table2.csv.gz")
