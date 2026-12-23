"""
Module for accessing the table of theta curves and handcuffs and their precomputed Yamada polynomials.

The table has the prime theta curves and handcuffs with up to seven crossings, together with the
trivial ones (T0_1 and H0_1), as enumerated in
[H. Moriuchi, A table of theta-curves and handcuff graphs with up to seven crossings,
Adv. Stud. Pure Math. 55 (2009), 281-290].

Names: "T3_1" (or "+T3_1") is the diagram in the table and "-T3_1" (or "T3_1*") its mirror image.
"""

__all__ = [
    "theta", "thetas", "theta_generator",
    "handcuff", "handcuffs", "handcuff_generator",
    "thetas_and_handcuffs", "theta_and_handcuff_generator",
    "theta_precomputed_yamada",
]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

from pathlib import Path
from functools import partial

from knotpy.utils.dict_utils import LazyDict
from knotpy.tables.invariant_reader import load_invariant_table
from knotpy.classes.planardiagram import PlanarDiagram, OrientedPlanarDiagram
from knotpy.tables.name import clean_name, parse_name, _named
from knotpy.classes.freezing import lock, unfreeze
from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.symmetry import mirror as mirror_diagram, flip
from knotpy.algorithms.orientation import unorient
from knotpy.algorithms.remove import remove_bivalent_vertices
from knotpy.algorithms.topology import is_handcuff, is_theta_curve
from knotpy.reidemeister.simplify import simplify_decreasing, simplify_non_increasing
from knotpy.tables.invariant_reader import _eval_diagram_symmetry_dict, _eval_poly

_DATA_DIR = Path(__file__).parent / "data"

# Lazily populated storages
_theta_curve_table: LazyDict | dict = {}
_theta_curve_yamada_table: LazyDict | dict = {}
_tables_loaded = False

# Reverse index per crossing number: canonical diagram -> (table name, is mirror), built lazily
_theta_diagram_index: dict[int, dict] = {}


def _load_theta_curve_table() -> None:
    """Load theta/handcuff tables lazily (called once)."""
    global _theta_curve_table, _theta_curve_yamada_table, _tables_loaded
    if _tables_loaded:
        return

    _theta_curve_table = LazyDict(
        load_function=partial(
            load_invariant_table,
            filename=_DATA_DIR / "thetas.csv.gz",
            evaluate=False,
        ),
        eval_function=_eval_diagram_symmetry_dict,
    )

    _theta_curve_yamada_table = LazyDict(
        load_function=partial(
            load_invariant_table,
            filename=_DATA_DIR / "thetas_yamada.csv.gz",
            evaluate=False,
            only_field_name="yamada",
        ),
        eval_function=_eval_poly,
    )

    _tables_loaded = True


def _ensure_loaded() -> None:
    """Guard to ensure tables are available before any public call."""
    if not _tables_loaded:
        _load_theta_curve_table()


def _table_name(name: str) -> str:
    """Return the lowercase key used by the theta/handcuff CSV tables."""
    return name.lower()


def _public_name(name: str) -> str:
    """Return a table key using the public uppercase T/H prefix."""
    return name[0].upper() + name[1:]


def _crossing_number(name: str) -> int:
    """Extract the crossing number from a normalized table key."""
    return int(name[1:name.index("_")])


def _available_crossings(type_letter: str) -> set[int]:
    """Return crossing numbers present for the requested spatial-graph type."""
    return {
        _crossing_number(name)
        for name in _theta_curve_table
        if name[0].upper() == type_letter
    }


def theta(name: str) -> PlanarDiagram | OrientedPlanarDiagram:
    """
    Return a theta (or handcuff) diagram by name.

    Supports names like ``T4_1`` or ``H3_1`` (optionally with mirror/orientation,
    where mirror is supported but oriented is not).
    """
    _ensure_loaded()

    requested_sign = ""
    name = name.strip()
    if name[:1] in "+-":
        requested_sign, name = name[0], name[1:]

    name = clean_name(name)
    type_name, number_of_crossings, alt_type, index, mirror, orientation = parse_name(name)

    # type checks (preserve original behavior/messages)
    if type_name != "theta" and type_name != "handcuff":
        raise ValueError(f"A {type_name} was requested, but only theta curves are supported.")
    if orientation:
        raise NotImplementedError("Oriented theta curves not supported yet")
    if requested_sign and mirror:
        raise ValueError("Use either a leading sign or '*', not both")

    type_letter = {"theta": "T", "handcuff": "H"}[type_name]
    base_name = f"{type_letter}{number_of_crossings}{'' if not alt_type else alt_type}_{index}"
    table_name = _table_name(base_name)

    if table_name not in _theta_curve_table:
        raise ValueError(f"Theta curve {name} not found in the theta table")

    theta_dict = _theta_curve_table[table_name]
    result = unfreeze(theta_dict["diagram"], inplace=False)

    if requested_sign == "-":
        if theta_dict["symmetry"] != "chiral":
            raise ValueError(f"{base_name} is amphicheiral and has no distinct '-' mirror")
        return _named(canonical(mirror_diagram(result, inplace=False)), "-" + base_name)

    if mirror:
        return _named(canonical(mirror_diagram(result, inplace=False)), base_name + "*")

    return _named(result, ("+" if requested_sign == "+" else "") + base_name)


def _spatial_graph_generator(
    type_letter: str,
    crossings=None,
    mirror: bool = False,
    oriented: bool = False,
):
    """Yield theta curves or handcuffs, optionally including distinct mirrors."""
    _ensure_loaded()

    if oriented:
        raise NotImplementedError("Oriented theta curves and handcuffs are not supported yet")

    available_crossings = _available_crossings(type_letter)
    selected_crossings = (
        available_crossings
        if crossings is None
        else ({crossings} if isinstance(crossings, int) else set(crossings))
    )

    if any(n < 0 for n in selected_crossings):
        raise ValueError("Spatial graphs with negative crossing numbers are not supported")

    for table_name in _theta_curve_table:
        if table_name[0].upper() != type_letter:
            continue
        if _crossing_number(table_name) not in selected_crossings:
            continue

        entry = _theta_curve_table[table_name]
        base_name = _public_name(table_name)
        diagram = unfreeze(entry["diagram"], inplace=False)

        if not mirror:
            yield _named(diagram, base_name)
            continue

        yield _named(diagram, "+" + base_name)

        symmetry = entry["symmetry"]
        if symmetry == "chiral":
            mirrored = canonical(mirror_diagram(diagram, inplace=False))
            yield _named(mirrored, "-" + base_name)
        elif symmetry != "amphicheiral":
            raise ValueError(f"Invalid symmetry {symmetry!r} for {base_name}")


def theta_generator(crossings=None, mirror: bool = False, oriented: bool = False):
    """
    Yield theta curves with the given number(s) of crossings.

    Args:
        crossings: int or iterable of int. If None, all supported crossings are used.
        mirror: Include mirrors of chiral theta curves. Base diagrams are named
            ``+T...`` and their mirrors ``-T...``.
        oriented: Not supported.
    """
    yield from _spatial_graph_generator(
        "T", crossings=crossings, mirror=mirror, oriented=oriented
    )


def thetas(crossings=None, mirror: bool = False, oriented: bool = False) -> list:
    """Return a list of theta curves for the requested crossings."""
    return list(theta_generator(crossings=crossings, mirror=mirror, oriented=oriented))


def handcuff(name: str) -> PlanarDiagram | OrientedPlanarDiagram:
    """Alias for theta(name) when the name denotes a handcuff."""
    return theta(name)


def handcuff_generator(crossings=None, mirror: bool = False, oriented: bool = False):
    """
    Yield handcuff links with the given number(s) of crossings.

    Args:
        crossings: int or iterable of int. If None, all supported crossings are used.
        mirror: Include mirrors of chiral handcuffs. Base diagrams are named
            ``+H...`` and their mirrors ``-H...``.
        oriented: Not supported.
    """
    yield from _spatial_graph_generator(
        "H", crossings=crossings, mirror=mirror, oriented=oriented
    )


def handcuffs(crossings=None, mirror: bool = False, oriented: bool = False) -> list:
    """Return a list of handcuff links for the requested crossings."""
    return list(handcuff_generator(crossings=crossings, mirror=mirror, oriented=oriented))


def theta_and_handcuff_generator(crossings=None, mirror: bool = False, oriented: bool = False):
    """Yield theta curves, then handcuffs, with the given number(s) of crossings.

    The arguments are the same as in ``theta_generator`` and ``handcuff_generator``.
    """
    if crossings is not None and not isinstance(crossings, int):
        crossings = set(crossings)  # used twice, so it must not be an exhausted iterator
    yield from theta_generator(crossings=crossings, mirror=mirror, oriented=oriented)
    yield from handcuff_generator(crossings=crossings, mirror=mirror, oriented=oriented)


def thetas_and_handcuffs(crossings=None, mirror: bool = False, oriented: bool = False) -> list:
    """Return a list of theta curves and handcuffs for the requested crossings."""
    return list(theta_and_handcuff_generator(crossings=crossings, mirror=mirror, oriented=oriented))


def _lookup_key(k: PlanarDiagram) -> PlanarDiagram:
    """Return the canonical diagram of ``k`` in the form used as the key of the diagram index."""
    result = canonical(k)
    # Absent and zero framing are equal diagrams but have different hashes.
    result.attr["framing"] = result.framing or 0
    return lock(result)


def _plain_diagram(k: PlanarDiagram | OrientedPlanarDiagram) -> PlanarDiagram:
    """Return an unoriented copy without colors, name, framing and bivalent vertices."""
    k = unorient(k) if k.is_oriented() else k.copy()
    k = unfreeze(k, inplace=False)
    k.attr.clear()
    for node in k.nodes:
        k.nodes[node].attr.clear()
    for endpoint in k.endpoints:
        endpoint.attr.clear()
    remove_bivalent_vertices(k)
    return k


def _load_theta_diagram_index(number_of_crossings: int) -> dict:
    """Index the table diagrams with the given number of crossings, and their mirrors.

    Each diagram is also stored as seen from the other side of the plane (``flip``), which is the
    same spatial graph. A mirror of an amphicheiral entry is indexed as the entry itself.
    """
    _ensure_loaded()
    if number_of_crossings not in _theta_diagram_index:
        index = {}
        for table_name in _theta_curve_table:
            if _crossing_number(table_name) != number_of_crossings:
                continue
            entry = _theta_curve_table[table_name]
            diagram = _plain_diagram(entry["diagram"])
            mirrored = mirror_diagram(diagram, inplace=False)
            chiral = entry["symmetry"] == "chiral"
            for variant, is_mirror in ((diagram, False), (mirrored, chiral)):
                for side in (variant, flip(variant, inplace=False)):
                    index.setdefault(_lookup_key(side), (table_name, is_mirror))
        _theta_diagram_index[number_of_crossings] = index
    return _theta_diagram_index[number_of_crossings]


def _lookup_theta_diagram(k: PlanarDiagram) -> tuple[str, bool] | None:
    """Return (table name, is mirror) if the plain diagram ``k`` is in the table, else None."""
    return _load_theta_diagram_index(k.number_of_crossings).get(_lookup_key(k))


def _yamada_of_mirror(polynomial):
    """Return the normalized Yamada polynomial of the mirror image."""
    from knotpy.invariants.yamada import yamada_mirror
    return yamada_mirror(polynomial) if polynomial != 0 else polynomial


def theta_precomputed_yamada(k: str | PlanarDiagram | OrientedPlanarDiagram):
    """Return the stored (normalized) Yamada polynomial of a theta curve or handcuff.

    Args:
        k: A name, e.g. "T3_1", "-T3_1" or "H4_1*", or a diagram. A diagram is recognized by
            its canonical form, not by its name, and is not simplified.

    Returns:
        The Yamada polynomial, or None if the name or the diagram is not in the table.
    """
    if isinstance(k, str):
        try:
            k = theta(k)
        except ValueError:
            return None

    if not (is_theta_curve(k) or is_handcuff(k)):
        return None
    if (found := _lookup_theta_diagram(_plain_diagram(k))) is None:
        return None
    table_name, is_mirror = found
    polynomial = _theta_curve_yamada_table[table_name]
    return _yamada_of_mirror(polynomial) if is_mirror else polynomial


def _yamada_candidates(k: PlanarDiagram, type_letter: str) -> list[tuple[str, bool]]:
    """Return (table name, is mirror) of the entries of the given type with the same Yamada polynomial."""
    from knotpy.invariants.yamada import yamada

    polynomial = yamada(k)
    if polynomial == 0:
        # Every handcuff whose loops can be separated by a sphere has a zero polynomial,
        # so it says nothing about which one it is.
        return []

    result = []
    for table_name in _theta_curve_table:
        if table_name[0].upper() != type_letter or _crossing_number(table_name) > k.number_of_crossings:
            continue
        stored = _theta_curve_yamada_table[table_name]
        if stored == polynomial:
            result.append((table_name, False))
        elif stored != 0 and _yamada_of_mirror(stored) == polynomial:
            result.append((table_name, True))
    return result


def _identify_theta(k: PlanarDiagram | OrientedPlanarDiagram) -> str | list | None:
    """Identify a theta curve or a handcuff, e.g. "T3_1", or "-T3_1" for the mirror image.

    1. The canonical diagram, and then the simplified one, is looked up in the table.
    2. Otherwise the entries (and mirrors) with the same Yamada polynomial are returned. Such a
       match is not a proof: an untabulated graph (composite, or with more than seven crossings)
       can share its polynomial with a table entry.

    Orientation and colors are ignored. Returns a name, a list of names, or None.
    """
    if is_theta_curve(k):
        type_letter = "T"
    elif is_handcuff(k):
        type_letter = "H"
    else:
        return None

    _ensure_loaded()
    k = _plain_diagram(k)
    found = _lookup_theta_diagram(k)
    if found is None:
        k = simplify_decreasing(k, inplace=False)
        found = _lookup_theta_diagram(k)

    if found is not None:
        candidates = [found]
    else:
        candidates = _yamada_candidates(k, type_letter)
        if not candidates:
            # The polynomial does not help, so also use R3 moves to reach a table diagram.
            found = _lookup_theta_diagram(_plain_diagram(simplify_non_increasing(k)))
            candidates = [found] if found is not None else []

    names = [("-" if is_mirror else "") + _public_name(table_name) for table_name, is_mirror in candidates]
    if not names:
        return None
    return names[0] if len(names) == 1 else names
