import pickle
import random

import pytest

import knotpy as kp

# braid notation from https://knotinfo.org
KNOTINFO_BRAIDS = {
    "3_1": [1, 1, 1],
    "4_1": [1, -2, 1, -2],
    "5_1": [1, 1, 1, 1, 1],
    "5_2": [1, 1, 1, 2, -1, 2],
    "6_1": [1, 1, 2, -1, -3, 2, -3],
    "6_2": [1, 1, 1, -2, 1, -2],
    "6_3": [1, 1, -2, 1, -2, -2],
}


def free_group_action(braid):
    """Return the images of the generators of the free group under Artin's action, which is faithful."""

    def reduced(word):
        result = []
        for x in word:
            if result and result[-1] == -x:
                result.pop()
            else:
                result.append(x)
        return result

    images = [[x] for x in range(1, braid.strands + 1)]
    for i in braid.word:
        a, b = images[abs(i) - 1], images[abs(i)]
        if i > 0:
            images[abs(i) - 1:abs(i) + 1] = reduced(a + b + [-x for x in reversed(a)]), a
        else:
            images[abs(i) - 1:abs(i) + 1] = b, reduced([-x for x in reversed(b)] + a + b)
    return images


def random_word(strands, length):
    return [random.choice((1, -1)) * random.randrange(1, strands) for _ in range(length)]


def test_word_and_strands():
    b = kp.Braid([1, 1, 1, 2, -1, 2, 3, -2, 3])
    assert b.word == (1, 1, 1, 2, -1, 2, 3, -2, 3)
    assert b.strands == 4
    assert kp.Braid([1], strands=3).strands == 3
    assert kp.Braid().strands == 1


@pytest.mark.parametrize("args, error", [
    (([1, 0],), ValueError), (([3], 3), ValueError), (([], 0), ValueError), (("1,2",), TypeError), (([1.5],), TypeError),
])
def test_invalid_braids(args, error):
    with pytest.raises(error):
        kp.Braid(*args)


def test_repr():
    assert repr(kp.Braid([1, 1, 1, 2, -1, 2, 3, -2, 3])) == "σ₁³σ₂σ₁⁻¹σ₂σ₃σ₂⁻¹σ₃"
    assert repr(kp.Braid([-12] * 10)) == "σ₁₂⁻¹⁰"
    assert repr(kp.Braid([], 3)) == "1"


def test_group_operations():
    s1, s2 = kp.braid_generators(3)
    b = s1 * s2**-1 * s1 * s2**-1
    assert b.word == (1, -2, 1, -2)
    assert (s1 * s2) ** 2 == s1 * s2 * s1 * s2
    assert (s1 * s2) ** -2 == (s2**-1 * s1**-1) ** 2
    assert b * b.inverse() == b**0 == kp.Braid([], 3)
    with pytest.raises(ValueError):
        s1 * kp.Braid([1])
    with pytest.raises(TypeError):
        s1 * 2
    assert kp.braid_generators(1) == ()


def test_equality():
    s1, s2, s3 = kp.braid_generators(4)
    assert s1 * s2 * s1 == s2 * s1 * s2
    assert (s1 * s2 * s1).word != (s2 * s1 * s2).word
    assert s1 * s3 == s3 * s1
    assert s1 != s2
    assert s1 != s1**-1
    assert s1 != kp.Braid([1])  # different numbers of strands
    assert s1 != "σ₁"
    assert len({s1 * s2 * s1, s2 * s1 * s2, s1 * s3, s3 * s1, s1}) == 3
    full_twist = (s1 * s2 * s3) ** 4
    assert all(full_twist * s == s * full_twist for s in (s1, s2, s3))
    # a nontrivial braid with trivial permutation and exponent sum
    assert s1**2 * s2**2 * s1**-2 * s2**-2 != kp.Braid([], 4)


def test_equality_agrees_with_free_group_action():
    """Artin's action on the free group is faithful, so it tells independently if two braids are equal."""
    random.seed(0)
    results = []
    for _ in range(1500):
        strands = random.randint(2, 5)
        a = kp.Braid(random_word(strands, random.randint(0, 7)), strands)
        b = kp.Braid(random_word(strands, random.randint(0, 7)), strands)
        if random.random() < 0.5:  # the same braid by another word: a = (ab)b⁻¹, with the braid relations
            word = list((a * b * b.inverse()).word)
            for _ in range(30):
                i = random.randrange(len(word) - 1) if len(word) > 1 else 0
                x, y, z = (word[i:i + 3] + [0, 0, 0])[:3]
                if y and abs(abs(x) - abs(y)) > 1:
                    word[i:i + 2] = y, x
                elif z and x == z and abs(abs(x) - abs(y)) == 1 and x * y > 0:
                    word[i:i + 3] = y, x, y
            b = kp.Braid(word, strands)
        equal = free_group_action(a) == free_group_action(b)
        assert (a == b) == equal, (a, b)
        assert not equal or hash(a) == hash(b)
        results.append(equal)
    assert 300 < sum(results) < 1200


def test_simplify():
    assert kp.Braid([1, 2, -2, -1, 3]).simplify().word == (3,)
    assert kp.Braid([1, -1]).simplify().strands == 2
    random.seed(1)
    for _ in range(100):
        b = kp.Braid(random_word(4, 12), 4)
        assert b.simplify() == b
        assert len(b.simplify().word) <= len(b.word)


def test_pickle():
    b = kp.Braid([1, -2])
    assert pickle.loads(pickle.dumps(b)) == b


def test_closure():
    k = kp.Braid([1, 1, 1]).closure()
    assert type(k) is kp.PlanarDiagram
    assert kp.sanity_check(k)
    k = kp.Braid([1, 1, -2, 4], strands=6).closure(oriented=True)
    assert type(k) is kp.OrientedPlanarDiagram
    assert kp.sanity_check(k)
    assert kp.writhe(k) == 2
    assert kp.number_of_unknots(k) == 1
    assert kp.is_unknot(kp.Braid().closure())
    assert kp.is_unlink(kp.Braid([], 3).closure())


@pytest.mark.parametrize("name", KNOTINFO_BRAIDS)
def test_closure_agrees_with_knotinfo(name):
    """The closure is the knot from the table and not its mirror image."""
    assert kp.identify(kp.Braid(KNOTINFO_BRAIDS[name]).closure()) == name
