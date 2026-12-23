"""The Yamada polynomial of theta curves and handcuffs must not change under Reidemeister moves.

For graphs with at most four crossings every diagram one move away is checked. For larger graphs, and
for the diagrams two moves away (there are thousands), a fixed random sample is checked. Run with pytest, or run this file directly to print
how many diagrams were checked for each move:

    python -m knotpy.reidemeister.tests.test_yamada_reidemeister_moves

``yamada`` normally simplifies diagrams while computing, using the very moves tested here, so a
wrong move could be cancelled by its wrong inverse. Simplification is therefore switched off in
these tests.
"""

import random
import sys
from collections import Counter
from contextlib import contextmanager

import knotpy as kp
from knotpy._settings import settings
from knotpy.algorithms.sanity import sanity_check
from knotpy.invariants.yamada import yamada
from knotpy.reidemeister.reidemeister import (
    r1_add_kink_generator,
    r1_remove_kink_generator,
    r2_poke_generator,
    r2_unpoke_generator,
    r3_generator,
    r4_generator,
    r5_twist_generator,
    r5_untwist_generator,
)
from knotpy.utils.cache import Cache

# H0_1 has a zero polynomial, so for it the test only shows that the polynomial stays zero.
# The value is the number of diagrams checked for each kind of move (None checks all of them).
DEPTH_1 = {"T0_1": None, "T3_1": None, "T4_1": None, "H0_1": None, "H2_1": None, "H4_1": None,
           "T5_1": 3, "T5_3": 3, "H5_1": 3}
DEPTH_2 = {"T0_1": 12, "H0_1": 12, "H2_1": 12, "T3_1": 6, "T4_1": 2, "H4_1": 2}

MOVES = {
    "R1 remove kink": r1_remove_kink_generator,
    "R1 add kink": r1_add_kink_generator,
    "R2 unpoke": r2_unpoke_generator,
    "R2 poke": r2_poke_generator,
    "R3": r3_generator,
    "R4 slide": r4_generator,
    "R5 untwist": r5_untwist_generator,
    "R5 twist": r5_twist_generator,
}


@contextmanager
def _test_settings():
    """Allow all moves, and compute Yamada polynomials without simplification."""
    module = sys.modules["knotpy.invariants.yamada"]  # knotpy.invariants.yamada is the function
    changes = {
        "_YAMADA_SIMPLIFY": False,
        # an empty cache, so that no polynomial computed with simplification is reused
        "_yamada_knotted_cache": Cache(max_cache_size=10000, max_key_length=6),
    }
    old_values = {name: getattr(module, name) for name in changes}
    old_settings = settings.dump()
    try:
        for name, value in changes.items():
            setattr(module, name, value)
        settings.allowed_moves = "R1,R2,R3,R4,R5"
        yield
    finally:
        for name, value in old_values.items():
            setattr(module, name, value)
        settings.load(old_settings)


def _neighbours(k, moves=tuple(MOVES)) -> dict:
    """Return {move name: list of different diagrams one move away}, in a reproducible order."""
    result = {}
    for move in moves:
        diagrams = {}
        for diagram in MOVES[move](k):
            assert sanity_check(diagram), f"{move} gives an invalid diagram: {k} -> {diagram}"
            diagram = diagram.copy()
            diagram.attr.clear()  # drop the name and the framing
            for node in diagram.nodes:
                diagram.nodes[node].attr.clear()  # drop marks left by R3
            diagram = kp.canonical(diagram)
            diagrams[str(diagram)] = diagram
        result[move] = [diagrams[key] for key in sorted(diagrams)]
    return result


def _sample(rng, items, size):
    return items if size is None or size >= len(items) else rng.sample(items, size)


def check_depth_1(name, sample=None, seed=0) -> Counter:
    """Check the diagrams one move away from the table diagram. Return the counts per move."""
    rng = random.Random(f"{name} {seed}")
    k = kp.theta(name)
    expected = yamada(k)
    checked = Counter()
    for move, diagrams in _neighbours(k).items():
        for diagram in _sample(rng, diagrams, sample):
            assert yamada(diagram) == expected, f"{name}: {move} changes the polynomial of {k} -> {diagram}"
            checked[move] += 1
    return checked


def check_depth_2(name, sample, seed=0) -> Counter:
    """Check a sample of diagrams two moves away. Return the counts per second move."""
    rng = random.Random(f"{name} {seed}")
    k = kp.theta(name)
    expected = yamada(k)

    pairs = {move: [] for move in MOVES}
    for first_move, first_diagrams in _neighbours(k).items():
        chosen = {str(diagram) for diagram in _sample(rng, first_diagrams, sample)}
        for first in first_diagrams:
            # R3 is rarely possible after one move, so look for it after every first move
            moves = tuple(MOVES) if str(first) in chosen else ("R3",)
            for second_move, second_diagrams in _neighbours(first, moves).items():
                pairs[second_move] += [(first_move, first, second) for second in second_diagrams]

    checked = Counter()
    for second_move, candidates in pairs.items():
        for first_move, first, second in _sample(rng, candidates, sample):
            assert yamada(second) == expected, (
                f"{name}: {first_move}, then {second_move} changes the polynomial of {k} -> {first} -> {second}"
            )
            checked[second_move] += 1
    return checked


def test_yamada_after_one_move():
    with _test_settings():
        for name, sample in DEPTH_1.items():
            assert sum(check_depth_1(name, sample).values()) > 0, name


def test_yamada_after_two_moves():
    with _test_settings():
        checked = sum((check_depth_2(name, sample) for name, sample in DEPTH_2.items()), Counter())
    # every kind of move must really have been tested
    assert set(checked) == set(MOVES)


if __name__ == "__main__":
    with _test_settings():
        for depth, check, names in ((1, check_depth_1, DEPTH_1), (2, check_depth_2, DEPTH_2)):
            print(f"Depth {depth}")
            for name, sample in names.items():
                counts = check(name, sample)
                print(f"  {name}: {sum(counts.values())} diagrams ok", dict(counts), flush=True)
