"""Consistency checks for the theta curve and handcuff tables.

Run with pytest, or run this file directly to print a full report:

    python -m knotpy.tables.tests.test_theta_table_consistency
"""

from collections import defaultdict

import sympy as sp

import knotpy as kp
from knotpy.invariants.yamada import yamada_mirror
from knotpy.tables.invariant_reader import _eval_poly, load_invariant_table
from knotpy.tables.name import clean_name
from knotpy.tables.theta import _DATA_DIR


def _all_graphs():
    """Return all theta curves and handcuffs in the tables."""
    return kp.thetas() + kp.handcuffs()


def _stored_yamadas() -> dict:
    """Return {public name: Yamada polynomial} as stored in the input file."""
    table = load_invariant_table(
        filename=_DATA_DIR / "thetas_yamada.csv.gz",
        evaluate=False,
        only_field_name="yamada",
    )
    return {name.upper(): sp.expand(_eval_poly(value)) for name, value in table.items()}


def yamada_mismatches() -> list[str]:
    """Return names whose computed Yamada polynomial differs from the stored one."""
    stored = _stored_yamadas()
    return [k.name for k in _all_graphs() if sp.expand(kp.yamada(k) - stored[k.name]) != 0]


def shared_yamadas(up_to_mirror: bool = True) -> list[list[str]]:
    """Return groups of names that share a stored Yamada polynomial.

    Thetas and handcuffs are compared together, so a group can be theta/theta,
    handcuff/handcuff or theta/handcuff.
    """
    groups = defaultdict(list)
    for name, polynomial in _stored_yamadas().items():
        key = {polynomial}
        if up_to_mirror and polynomial != 0:
            key.add(sp.expand(yamada_mirror(polynomial)))
        groups[frozenset(key)].append(name)
    return [names for names in groups.values() if len(names) > 1]


def non_minimal_diagrams(depth: int = 1) -> list[tuple[str, int, int]]:
    """Return (name, crossings, simplified crossings) where simplifying removes crossings."""
    result = []
    for k in _all_graphs():
        before = k.number_of_crossings
        after = kp.simplify(k.copy(), depth=depth).number_of_crossings
        if after < before:
            result.append((k.name, before, after))
    return result


def test_names_without_underscore():
    assert clean_name("T712") == "T7_12"
    assert clean_name("h736") == "H7_36"
    assert clean_name("T31") == "T3_1"
    assert clean_name("112") == "11_2"  # knots are unchanged
    for k in _all_graphs():
        assert kp.theta(k.name.replace("_", "")).name == k.name


def test_tables_have_the_same_names():
    assert {k.name for k in _all_graphs()} == set(_stored_yamadas())


def test_names_give_the_number_of_crossings():
    for k in _all_graphs():
        assert k.number_of_crossings == int(k.name[1:].split("_")[0]), k.name


def test_counts_match_moriuchi():
    """Prime graphs with up to 7 crossings: H. Moriuchi, ASPM 55 (2009), Tables 1 and 2."""
    thetas = {3: 1, 4: 1, 5: 7, 6: 16, 7: 65}
    handcuffs = {2: 1, 4: 1, 5: 1, 6: 9, 7: 36}
    for n in range(1, 8):
        assert len(kp.thetas(n)) == thetas.get(n, 0)
        assert len(kp.handcuffs(n)) == handcuffs.get(n, 0)


def test_computed_yamada_equals_stored():
    assert yamada_mismatches() == []


def test_yamada_polynomials_are_unique():
    assert shared_yamadas(up_to_mirror=True) == []


def test_diagrams_are_minimal():
    """Simplifying a table diagram must never give fewer crossings."""
    assert non_minimal_diagrams(depth=1) == []


if __name__ == "__main__":
    print("Thetas:", len(kp.thetas()), " Handcuffs:", len(kp.handcuffs()))
    print("Shared Yamada polynomials:", shared_yamadas() or "none")
    print("Computed Yamada differs from stored:", yamada_mismatches() or "none")
    print("Diagrams that simplify to fewer crossings:", non_minimal_diagrams() or "none")
