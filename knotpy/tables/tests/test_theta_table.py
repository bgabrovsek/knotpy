import pytest

import knotpy as kp


def test_theta_generator_includes_only_distinct_mirrors():
    assert [k.name for k in kp.thetas(3)] == ["T3_1"]
    assert [k.name for k in kp.thetas(3, mirror=True)] == ["+T3_1", "-T3_1"]

    # The trivial theta curve is amphicheiral, so it has no separate mirror.
    assert [k.name for k in kp.thetas(0, mirror=True)] == ["+T0_1"]


def test_handcuff_generator_includes_only_distinct_mirrors():
    # H2_1 is amphicheiral and must also be included by the default generator.
    assert [k.name for k in kp.handcuffs(2, mirror=True)] == ["+H2_1"]
    assert "H2_1" in {k.name for k in kp.handcuffs()}

    # H4_1 is chiral.
    assert [k.name for k in kp.handcuffs(4, mirror=True)] == ["+H4_1", "-H4_1"]


def test_signed_theta_lookup():
    assert kp.theta("+T3_1").name == "+T3_1"
    assert kp.theta("-T3_1").name == "-T3_1"

    with pytest.raises(ValueError, match="amphicheiral"):
        kp.theta("-T0_1")


def test_oriented_spatial_graph_generators_are_not_supported():
    with pytest.raises(NotImplementedError):
        list(kp.theta_generator(oriented=True))

    with pytest.raises(NotImplementedError):
        list(kp.handcuff_generator(oriented=True))




def unplugging_invariant(k):
    print(k)
    unpluggings_unsorted = kp.unplugging(k)
    invariant_value = [kp.identify(c) for c in unpluggings_unsorted]
    invariant_value = sorted(invariant_value)
    return invariant_value

def unplugging_colored_invariant(k):
    unpluggings_unsorted = kp.unplugging(k, mixed_color="magenta")
    invariant_value = [kp.identify(c, with_color=True) for c in unpluggings_unsorted]
    invariant_value = sorted(invariant_value)
    return invariant_value


if __name__ == "__main__":
    print("test")

    # print all theta curves
    for k in kp.thetas():
        print(k.name, k)

    # print all handcuff links
    for k in kp.handcuffs():
        print(k.name, k)

    # print all thetas + mirrors
    for k in kp.thetas(crossings=[0,1,2,3], mirror=True):
        print(k)

    # print all handcuff + mirrors
    for k in kp.handcuffs(crossings=[0,1,2,3], mirror=True):
        print(k)


    print()
    # compute yamada
    k = kp.theta("T5_1")
    print("diagram:", k)
    print("yamada:", kp.yamada(k))

    print()

    # compute unplugging and identify them as knots
    k = kp.theta("T5_1")
    print("diagram:", k)

    u = kp.unplugging(k)
    print("Unpluggings:")
    for constituent_knot in u:
        print("  ", constituent_knot, "    =    ", kp.identify(constituent_knot))


    # compute unplugging invariant

    print()
    print("Unplugging invariant (sorted identified constituent knots):")
    print(unplugging_invariant(k))

    print()

    # compute unplugging invariant of a colored bonded theta curve

    print("Colored bonded knots")

    k = kp.theta("T5_1")
    bonded = kp.bond_colorings(k, bond_color="red" , non_bonded_color="blue")
    print("theta", k)
    print("bonded knots:")
    for b in bonded:
        print("   ", b)

    # for each colored bonded knot, lets compute the colored unplugging
    for b in bonded:
        unpluggings = kp.unplugging(b, mixed_color="magenta")
        print("unpluggings:")
        for u in unpluggings:
            id_str = kp.identify(u, with_color=True)
            print("   ", id_str)

    # for each colored bonded knot, lets compute the colored unplugging invariant



    print("Colored unplugging invariant")

    for b in bonded:
        print()
        print("knot", b)
        print("unplugging invariant:", unplugging_colored_invariant(b))

