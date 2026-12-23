"""Print links through seven crossings and compute their xyz HOMFLYPT values.

Run with:
    python -m pytest -s knotpy/tables/tests/test_list_link_homflypt.py
"""

import knotpy as kp


CROSSINGS = (2, 4, 5, 6, 7)


def test_list_link_homflypt():
    unoriented = kp.links(crossings=CROSSINGS, oriented=False, mirror=False)
    oriented = kp.links(crossings=CROSSINGS, oriented=True, mirror=False)

    assert len(unoriented) == 18
    assert len(oriented) == 52  # one per orientation class (equal canonical diagrams merged)

    print(f"\n1. Unoriented links ({len(unoriented)})")
    for diagram in unoriented:
        print(diagram)

    print(f"\n2. Oriented links ({len(oriented)})")
    for diagram in oriented:
        print(diagram)

    previous = kp.settings.use_precomputed_invariants
    try:
        # Calculate from the diagrams, even if link precomputation is wired in.
        kp.settings.use_precomputed_invariants = False

        print("\n3. HOMFLYPT of unoriented links (xyz)")
        for diagram in unoriented:
            print(f"{diagram.name}: {kp.homflypt(diagram, variables='xyz')}")

        print("\n4. HOMFLYPT of oriented links (xyz)")
        for diagram in oriented:
            print(f"{diagram.name}: {kp.homflypt(diagram, variables='xyz')}")
    finally:
        kp.settings.use_precomputed_invariants = previous

if __name__ == "__main__":
    test_list_link_homflypt()