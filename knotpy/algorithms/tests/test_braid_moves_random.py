"""Random test of braids: knot -> braid -> moves of the braid -> closure gives the same knot.

Run this file in the IDE, or with pytest. Each starting diagram is first changed by random Reidemeister moves, so that
its Seifert circles are not nested. Then it is converted to a braid, and many random moves are made on the braid word:

- moves that do not change the braid: insert or cancel σᵢσᵢ⁻¹, the braid relation, and far commutation,
- Markov moves, which change the braid but not its closure: conjugation, stabilization, and destabilization.

The test checks that the closure always has the same HOMFLYPT polynomial and number of components as the starting
diagram, that ``==`` recognizes the moves that do not change the braid, and that the closure can be converted to a braid
again. All diagrams are oriented.
"""

import random
import time
from collections import Counter

import knotpy as kp

# Settings of the test
SEED = 0                # another number gives other random moves, None gives different ones each time
REPEAT = 20             # how many times each of the starting diagrams is used
REIDEMEISTER_MOVES = 6  # random moves of the diagram before it is converted to a braid
BRAID_MOVES = 40        # random moves of each braid
CHECK_EVERY = 10        # the closure is compared after this many braid moves
MAX_EXTRA_LETTERS = 8   # the word gets longer only up to this many more letters than at the beginning
MAX_EXTRA_STRANDS = 2

KNOTS = ["0_1", "3_1", "3_1*", "4_1", "5_1", "5_2", "5_2*", "6_1", "6_2", "6_3", "7_1", "7_6", "8_17", "8_19", "8_20*"]
LINKS = [2, 4, 5, 6]   # all orientations of the links with these numbers of crossings


def starting_diagrams():
    """Yield oriented knots, links, and split links."""
    for name in KNOTS:
        yield kp.orient(kp.knot(name))
    for k in kp.links(LINKS):
        yield random.choice(kp.orientations(k))
    yield kp.orient(kp.disjoint_union(kp.knot("3_1"), kp.knot("4_1")))
    yield kp.orient(kp.disjoint_union(kp.knot("5_2"), kp.knot("0_1")))
    yield kp.unlink(3, oriented=True)


# Moves. Each of them gets a word and the number of strands, and returns the new ones, or None if it cannot be made.

def insert_pair(word, n):
    if n == 1:
        return None
    i, x = random.randint(0, len(word)), random.choice((1, -1)) * random.randrange(1, n)
    return word[:i] + [x, -x] + word[i:], n


def cancel_pair(word, n):
    places = [i for i in range(len(word) - 1) if word[i] == -word[i + 1]]
    if not places:
        return None
    i = random.choice(places)
    return word[:i] + word[i + 2:], n


def braid_relation(word, n):
    """Replace xyx by yxy, or xyz by zyx with the signs of the other forms of the relation, e.g. ab(a⁻¹) = (b⁻¹)ab."""
    results = []
    for i in range(len(word) - 2):
        x, y, z = word[i:i + 3]
        if abs(x) != abs(z) or abs(abs(x) - abs(y)) != 1:
            continue
        a, b = abs(x), abs(y)
        signs = tuple(1 if w > 0 else -1 for w in (x, y, z))
        if signs[0] == signs[1] or signs[1] == signs[2]:  # the signs move in the opposite direction
            results.append(word[:i] + [signs[2] * b, signs[1] * a, signs[0] * b] + word[i + 3:])
    return (random.choice(results), n) if results else None


def far_commutation(word, n):
    places = [i for i in range(len(word) - 1) if abs(abs(word[i]) - abs(word[i + 1])) > 1]
    if not places:
        return None
    i = random.choice(places)
    return word[:i] + [word[i + 1], word[i]] + word[i + 2:], n


def conjugation(word, n):
    if n == 1:
        return None
    if word and random.random() < 0.5:
        i = random.randrange(len(word))
        return word[i:] + word[:i], n
    x = random.choice((1, -1)) * random.randrange(1, n)
    return [x] + word + [-x], n


def stabilization(word, n):
    i = random.randint(0, len(word))
    return word[:i] + [random.choice((1, -1)) * n] + word[i:], n + 1


def destabilization(word, n):
    if n == 1 or sum(abs(x) == n - 1 for x in word) != 1:
        return None
    i = next(i for i, x in enumerate(word) if abs(x) == n - 1)
    return word[:i] + word[i + 1:], n - 1


SAME_BRAID = (insert_pair, cancel_pair, braid_relation, far_commutation)
MARKOV_MOVES = (conjugation, stabilization, destabilization)
LONGER = (insert_pair, conjugation, stabilization)


def invariants(k):
    """Return the invariants that are compared."""
    return kp.homflypt(k, "xyz").expand(), kp.number_of_link_components(k)


def check_diagram(k, count):
    """Convert the diagram to a braid, make random moves, and compare the closures."""
    expected = invariants(k)
    k.name = ""
    for _ in range(REIDEMEISTER_MOVES):
        k = kp.random_reidemeister_move(k, allow_increase=k.number_of_crossings < 12) or k

    braid = kp.to_braid(k)
    assert sum(1 if i > 0 else -1 for i in braid.word) == kp.writhe(k), f"Wrong exponent sum {braid.word}: {k}"
    assert invariants(braid.closure(oriented=True)) == expected, f"Wrong braid {braid.word}: {k}"
    count["braids with additional R2 moves"] += len(braid.word) > k.number_of_crossings
    count["diagrams"] += 1

    max_letters, max_strands = len(braid.word) + MAX_EXTRA_LETTERS, braid.strands + MAX_EXTRA_STRANDS
    history = [(braid.word, braid.strands)]
    for step in range(1, BRAID_MOVES + 1):
        moves = [move for move in SAME_BRAID + MARKOV_MOVES
                 if not (move in LONGER and len(braid.word) + 2 > max_letters)
                 and not (move is stabilization and braid.strands >= max_strands)]
        results = {move: result for move in moves if (result := move(list(braid.word), braid.strands))}
        if results:
            move = random.choice(list(results))
            moved = kp.Braid(*results[move])
            history.append((move.__name__, moved.word, moved.strands))
            if move in SAME_BRAID:
                assert moved == braid and hash(moved) == hash(braid), f"The braid changed: {history}"
            braid = moved
            count[move.__name__.replace("_", " ")] += 1

        if step % CHECK_EVERY == 0:
            closure = braid.closure(oriented=True)
            assert kp.sanity_check(closure)
            assert invariants(closure) == expected, f"The closure changed: {history}"
            assert invariants(braid.simplify().closure(oriented=True)) == expected, f"Wrong simplification: {history}"
            count["compared closures"] += 1

    # the closure is a different diagram, so it is another test of the conversion
    assert invariants(kp.to_braid(closure).closure(oriented=True)) == expected, f"Wrong second braid: {closure}"


def run(repeat, show=False):
    """Run the test and return the number of moves of each type."""
    random.seed(SEED)
    total = Counter()
    for i in range(repeat):
        start, count = time.time(), Counter()
        for k in starting_diagrams():
            check_diagram(k, count)
        total += count
        if show:
            print(f"Round {i + 1}/{repeat}: {count['diagrams']} diagrams are correct, {time.time() - start:.0f} s",
                  flush=True)
    return total


def test_random_braid_moves():
    total = run(repeat=1)
    assert all(total[move.__name__.replace("_", " ")] > 0 for move in SAME_BRAID + MARKOV_MOVES)
    assert total["braids with additional R2 moves"] > 0


if __name__ == "__main__":
    for name, number in run(REPEAT, show=True).items():
        print(f"{number:6} {name}")
    print("Everything is correct.")
