"""Identify every link through seven crossings without its stored name.

Run with ``python -m pytest -s knotpy/tables/tests/test_identify_unnamed_links.py``
to see each expected and identified name.
"""

from contextlib import redirect_stdout
from io import StringIO

import knotpy as kp


def _check_unnamed_links(oriented):
    links = kp.links(crossings=range(8), oriented=oriented, mirror=False)
    mismatches = []

    print(f"\n{'Oriented' if oriented else 'Unoriented'} links ({len(links)})")
    for diagram in links:
        expected = diagram.name
        diagram.attr.pop("name", None)
        assert not diagram.name

        # identify currently prints its internal search, especially for oriented links.
        with redirect_stdout(StringIO()):
            try:
                actual = kp.identify(diagram, with_color=False)
            except Exception as exc:
                actual = f"{type(exc).__name__}: {exc}"

        print(f"{expected!r} -> {actual!r}")
        if actual != expected:
            mismatches.append((expected, actual))

    assert not mismatches, (
        f"{len(mismatches)} of {len(links)} links mismatched; "
        f"first ten: {mismatches[:10]!r}"
    )


def test_identify_unnamed_unoriented_links():
    _check_unnamed_links(oriented=False)


def test_identify_unnamed_oriented_links():
    _check_unnamed_links(oriented=True)

if __name__ == "__main__":
    test_identify_unnamed_unoriented_links()
    test_identify_unnamed_oriented_links()
