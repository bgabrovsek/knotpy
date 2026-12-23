"""
The link table PD codes were obtained in
[C. Livingston and A. H. Moore, KnotInfo: Table of Knot Invariants, knotinfo.org (e.g. August 4, 2025)]
"""

from __future__ import annotations

__all__ = ["link", "links", "links_generator", "link_precomputed_homflypt"]
__version__ = "0.1"
__author__ = "Boštjan Gabrovšek"

import re
from pathlib import Path
from functools import partial

from knotpy.utils.dict_utils import LazyDict
from knotpy.tables.invariant_reader import load_invariant_table
from knotpy.classes.planardiagram import PlanarDiagram, OrientedPlanarDiagram, Diagram
from knotpy.classes.freezing import lock, unfreeze
from knotpy.algorithms.canonical import canonical
from knotpy.algorithms.symmetry import mirror as mirror_diagram
from knotpy.tables.invariant_reader import _eval_diagram, _eval_poly
from knotpy.tables.name import safe_clean_and_parse_name, _named
from knotpy.algorithms.orientation import unorient, reverse, orientations
from knotpy.algorithms.components_link import number_of_link_components
from knotpy.invariants.homflypt import homflypt, _homflypt_xyz_mirror
from knotpy.reidemeister.simplify import simplify_decreasing
from knotpy._settings import settings


_DATA_DIR = Path(__file__).parent / "data"
_LINK_TABLE_CROSSINGS = [2, 4, 5, 6, 7, 8, 9, 10, 11]

# Per-crossing lazy stores
_link_table: list[dict] = [{} for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]
_link_precomputed_homflypt: list[dict] = [{} for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]
_link_precomputed_kauffman: list[dict] = [{} for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]
_link_precomputed_multivariable_alexander: list[dict] = [{} for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]
_link_precomputed_components: list[dict] = [{} for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]
_unoriented_link_table: list[dict | None] = [None for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]
_oriented_link_table: list[dict | None] = [None for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]

_loaded_link_table = False

def _load_link_table() -> None:
    """Populate lazy tables for links and selected invariants."""
    global _loaded_link_table
    if _loaded_link_table:
        return

    for n in _LINK_TABLE_CROSSINGS:
        _link_table[n] = LazyDict(
            load_function=partial(
                load_invariant_table, filename=_DATA_DIR / f"links_{n}.csv.gz", evaluate=False, only_field_name="native notation"
            ),
            eval_function=_eval_diagram,
        )

        _link_precomputed_homflypt[n] = LazyDict(
            load_function=partial(
                load_invariant_table, filename=_DATA_DIR / f"links_homflypt_{n}.csv.gz", evaluate=False, only_field_name="homflypt"
            ),
            eval_function=_eval_poly,
        )

        _link_precomputed_kauffman[n] = LazyDict(
            load_function=partial(
                load_invariant_table, filename=_DATA_DIR / f"links_kauffman_{n}.csv.gz", evaluate=False, only_field_name="kauffman"
            ),
            eval_function=_eval_poly,
        )

        _link_precomputed_multivariable_alexander[n] = LazyDict(
            load_function=partial(
                load_invariant_table,
                filename=_DATA_DIR / f"links_multivariable_alexander_{n}.csv.gz", evaluate=False, only_field_name="alexander"
            ),
            eval_function=_eval_poly,
        )

        _link_precomputed_components[n] = LazyDict(
            load_function=partial(
                load_invariant_table, filename=_DATA_DIR / f"links_components_{n}.csv.gz", evaluate=False, only_field_name="components"
            ),
            eval_function=int  #_eval_components_dict,
        )

    _loaded_link_table = True


def _canonical_unoriented_link(k: Diagram) -> PlanarDiagram:
    """Return an immutable canonical diagram suitable for the lookup index."""
    result = canonical(unorient(k))
    # Diagram equality treats absent framing and zero framing as equal, but
    # Diagram.__hash__ distinguishes them. Normalize both index and query keys.
    result.attr["framing"] = result.framing or 0
    return lock(result)


def _canonical_oriented_link(k: OrientedPlanarDiagram) -> OrientedPlanarDiagram:
    """Return a hashable canonical oriented diagram for exact lookup."""
    result = canonical(k)
    result.attr["framing"] = result.framing or 0
    return lock(result)


def _without_endpoint_colors(k: Diagram) -> Diagram:
    """Ignore display colors when comparing a link with the table."""
    result = k.copy()
    for endpoint in result.endpoints:
        endpoint.attr.pop("color", None)
    return result


# ---------------------------------------------------------------------------
# Orientation classes
#
# The tables store, for a link with c components, the 2^(c-1) orientations whose
# first sign is "+". Full reversals and mirrors are not stored. Together with
# them every link has 2^(c+1) oriented names (signs and an optional "*"), and
# several of these names are often the same oriented link.
#
# A full classification of links up to reversal of components is not known, so
# we make the best guess: two names are put in the same class when their
# canonical oriented diagrams coincide. This never merges different links, but
# it can leave equal links (related only by a non-diagrammatic isotopy, e.g. a
# flype) in different classes. Each class is named by its standard
# representative: preferably unmirrored, then with a leading "+", then the
# lexicographically smallest sign string ("+" < "-").
# ---------------------------------------------------------------------------

_stored_orientations: list[dict | None] = [None for _ in range(max(_LINK_TABLE_CROSSINGS) + 1)]
_orientation_classes: dict[str, dict[str, str]] = {}  # base name -> {oriented name: representative}
_orientation_diagrams: dict[str, dict[str, OrientedPlanarDiagram]] = {}  # base -> {representative: diagram}
_unoriented_amphicheiral: dict[str, bool] = {}  # base name -> L == L* (as unoriented diagrams)


def _flip(signs: str) -> str:
    """Reverse every component, e.g. "+-+" -> "-+-"."""
    return "".join("-" if sign == "+" else "+" for sign in signs)


def _split_link_name(name: str) -> tuple[str, bool, str]:
    """Split a clean link name such as "L6a_4*+-+" into ("L6a_4", True, "+-+")."""
    rest = name.rstrip("+-")
    signs = name[len(rest):]
    mirror = rest.endswith("*")
    return rest.rstrip("*"), mirror, signs


def _crossings_of(name: str) -> int | None:
    match = re.match(r"L(\d+)[an]_", name)
    return int(match.group(1)) if match else None


def _load_stored_orientations(n: int) -> dict:
    """Return {base name: [stored sign strings]} for the links with exactly n crossings.

    Only rows whose name has n crossings are used, since the 11-crossing files also
    contain all smaller links (with different orientations than the per-crossing files).
    """
    _load_link_table()
    if _stored_orientations[n] is not None:
        return _stored_orientations[n]
    stored = {}
    for name in _link_table[n]:
        base_name, _, signs = _split_link_name(name)
        if _crossings_of(base_name) == n:
            stored.setdefault(base_name, []).append(signs)
    _stored_orientations[n] = stored
    return stored


def _stored_signs(base_name: str) -> list[str] | None:
    n = _crossings_of(base_name)
    if n not in _LINK_TABLE_CROSSINGS:
        return None
    return _load_stored_orientations(n).get(base_name)


def _representative_key(name: str):
    _, mirror, signs = _split_link_name(name)
    return mirror, signs.startswith("-"), signs


def _oriented_variant_names(base_name: str) -> list[str]:
    """All 2^(c+1) oriented names of a link, in a fixed order (stored, reversed, then mirrors)."""
    stored = _stored_signs(base_name)
    signs_list = stored + [_flip(signs) for signs in stored]
    return [base_name + signs for signs in signs_list] + [base_name + "*" + signs for signs in signs_list]


def _load_orientation_classes(base_name: str) -> dict[str, str]:
    """Group the oriented names of a link by canonical diagram (lazily, per link)."""
    if base_name in _orientation_classes:
        return _orientation_classes[base_name]

    n = _crossings_of(base_name)
    groups: dict = {}
    for signs in _stored_signs(base_name):
        diagram = _link_table[n][base_name + signs]
        reversed_diagram = reverse(diagram, inplace=False)
        for name, variant in (
            (base_name + signs, diagram),
            (base_name + _flip(signs), reversed_diagram),
            (base_name + "*" + signs, mirror_diagram(diagram, inplace=False)),
            (base_name + "*" + _flip(signs), mirror_diagram(reversed_diagram, inplace=False)),
        ):
            groups.setdefault(_canonical_oriented_link(variant), []).append(name)

    classes, diagrams = {}, {}
    for diagram, names in groups.items():
        representative = min(names, key=_representative_key)
        diagrams[representative] = diagram
        for name in names:
            classes[name] = representative

    _orientation_classes[base_name] = classes
    _orientation_diagrams[base_name] = diagrams
    return classes


def _is_unoriented_amphicheiral(base_name: str) -> bool:
    """Is the unoriented link equal to its mirror (as canonical diagrams)?"""
    if base_name not in _unoriented_amphicheiral:
        n = _crossings_of(base_name)
        signs = _stored_signs(base_name)[0]
        diagram = _canonical_unoriented_link(_link_table[n][base_name + signs])
        mirrored = _canonical_unoriented_link(mirror_diagram(diagram, inplace=False))
        _unoriented_amphicheiral[base_name] = diagram == mirrored
    return _unoriented_amphicheiral[base_name]


def _normalize_link_name(name: str) -> str | None:
    """Return the standard name of the link class ``name`` belongs to, or None if unknown.

    For example "L2a_1-+" -> "L2a_1+-", "L5a_1+-" -> "L5a_1++", and for an unoriented
    link "L*" -> "L" if the link diagram is equal to its mirror.
    """
    parsed = safe_clean_and_parse_name(name)
    if parsed is None:
        return None
    type_name, crossings, alt_type, index, mirror, orientation = parsed
    if type_name != "link":
        return None
    base_name = f"L{crossings}{alt_type or ''}_{index}"
    stored = _stored_signs(base_name)
    if not stored:
        return None

    if not orientation:
        return base_name + ("*" if mirror and not _is_unoriented_amphicheiral(base_name) else "")
    if len(orientation) != len(stored[0]):
        return None
    return _load_orientation_classes(base_name)[base_name + ("*" if mirror else "") + orientation]


def _normalized_result(names) -> str | list | None:
    """Normalize, remove duplicates and return None, a single name, or a sorted list."""
    result = sorted({normalized for name in names if (normalized := _normalize_link_name(name)) is not None})
    if not result:
        return None
    return result[0] if len(result) == 1 else result


def _load_unoriented_link_table(n: int) -> dict:
    """Index canonical unoriented diagrams (and mirrors) of n-crossing links by name."""
    if _unoriented_link_table[n] is not None:
        return _unoriented_link_table[n]

    index = {}
    for base_name, signs_list in _load_stored_orientations(n).items():
        diagram = _canonical_unoriented_link(_link_table[n][base_name + signs_list[0]])
        index.setdefault(diagram, base_name)
        if not _is_unoriented_amphicheiral(base_name):
            mirrored = _canonical_unoriented_link(mirror_diagram(diagram, inplace=False))
            index.setdefault(mirrored, base_name + "*")

    _unoriented_link_table[n] = index
    return index


def _load_oriented_link_table(n: int) -> dict:
    """Index canonical oriented diagrams of all orientations and mirrors by standard name."""
    if _oriented_link_table[n] is not None:
        return _oriented_link_table[n]

    index = {}
    for base_name in _load_stored_orientations(n):
        _load_orientation_classes(base_name)
        for representative, diagram in _orientation_diagrams[base_name].items():
            index.setdefault(diagram, representative)

    _oriented_link_table[n] = index
    return index


def _link_homflypt_candidates(k: Diagram) -> str | list | None:
    """Find all table links whose xyz HOMFLYPT matches an input orientation."""
    _load_link_table()
    k = simplify_decreasing(_without_endpoint_colors(k), inplace=False)
    components = number_of_link_components(k)
    input_orientations = [k] if k.is_oriented() else orientations(k, up_to_reversal=False)
    polynomials = {homflypt(oriented, "xyz") for oriented in input_orientations}

    matches = []
    for n in _LINK_TABLE_CROSSINGS:
        if n > k.number_of_crossings:
            break
        for base_name, signs_list in _load_stored_orientations(n).items():
            if len(signs_list[0]) != components:
                continue
            for signs in signs_list:
                polynomial = _link_precomputed_homflypt[n][base_name + signs]
                for suffix, found in (("", polynomial in polynomials),
                                      ("*", _homflypt_xyz_mirror(polynomial) in polynomials)):
                    if not found:
                        continue
                    if k.is_oriented():
                        # HOMFLYPT does not see a global reversal
                        matches += [base_name + suffix + signs, base_name + suffix + _flip(signs)]
                    else:
                        matches.append(base_name + suffix)

    return _normalized_result(matches)


def link_precomputed_homflypt(k: Diagram):
    """Look up the xyz HOMFLYPT polynomial of a named link diagram.

    The table stores orientations with a leading ``+``. Reversing every
    component leaves HOMFLYPT unchanged, so a leading ``-`` uses the row with
    all signs flipped. An unoriented input uses the all-plus row. In every
    case, verify the actual diagram before trusting its name.
    """
    if not settings.use_precomputed_invariants or not k.name:
        return None

    parsed = safe_clean_and_parse_name(k.name)
    if parsed is None:
        return None
    type_name, crossings, alt_type, index, mirrored, orientation = parsed
    if type_name != "link" or crossings not in _LINK_TABLE_CROSSINGS:
        return None
    if k.number_of_crossings != crossings:
        return None

    components = number_of_link_components(k)
    if k.is_oriented():
        if len(orientation) != components:
            return None
        reverse_all = orientation.startswith("-")
        signs = (
            "".join("-" if sign == "+" else "+" for sign in orientation)
            if reverse_all else orientation
        )
    else:
        reverse_all = False
        signs = "+" * components

    base_name = f"L{crossings}{alt_type or ''}_{index}"
    stored_name = base_name + signs
    _load_link_table()
    if stored_name not in _link_table[crossings]:
        return None
    if stored_name not in _link_precomputed_homflypt[crossings]:
        return None

    candidate = _link_table[crossings][stored_name]
    if reverse_all:
        candidate = reverse(candidate, inplace=False)
    if mirrored:
        candidate = mirror_diagram(candidate, inplace=False)

    if k.is_oriented():
        if canonical(k) != canonical(candidate):
            return None
    elif _canonical_unoriented_link(k) != _canonical_unoriented_link(candidate):
        return None

    polynomial = _link_precomputed_homflypt[crossings][stored_name]
    return _homflypt_xyz_mirror(polynomial) if mirrored else polynomial


def link(name: str) -> PlanarDiagram | OrientedPlanarDiagram:
    """Return the (unfrozen, canonical) diagram for a link by name.

    The name may use any orientation and mirror, e.g. "L6a_4", "L6a_4*", "L6a_4-+-" or
    "L6a_4*+--". Equivalent names give equal diagrams; the returned diagram keeps the
    requested name (use ``identify`` to get the standard name).
    """
    _load_link_table()  # lazy load

    if (res := safe_clean_and_parse_name(name)) is None:
        raise ValueError(f"Invalid link name: {name}")

    type_name, number_of_crossings, alt_type, index, mirror, orientation = res

    # sanity on type
    if type_name == "knot":
        from knotpy.tables.knot import knot
        return knot(name)
    if type_name in {"theta", "handcuff"}:
        from knotpy.tables.theta import theta
        return theta(name)
    if type_name != "link":
        raise ValueError(f"Invalid link type: {name}")

    if number_of_crossings > max(_LINK_TABLE_CROSSINGS):
        raise ValueError(f"Only links with up to {max(_LINK_TABLE_CROSSINGS)} crossings are supported (got: {name})")

    base_name = f"L{number_of_crossings}{'' if not alt_type else alt_type}_{index}"
    stored = _stored_signs(base_name)
    if not stored:
        raise ValueError(f"Link {name} not found in the link table")
    number_of_components = len(stored[0])
    mirror_suffix = "*" if mirror else ""

    if not orientation:
        # unoriented: use the all-plus orientation
        result = canonical(unorient(_link_table[number_of_crossings][base_name + stored[0]]))
        if mirror:
            result = canonical(mirror_diagram(result, inplace=False))
        result.name = base_name + mirror_suffix
        return result

    if len(orientation) > number_of_components:
        raise ValueError(f"Cannot find the link {base_name}{orientation} - the link {base_name} has only {number_of_components} components")
    if len(orientation) < number_of_components:
        orientation += orientation[-1] * (number_of_components - len(orientation))

    is_reversed = orientation.startswith("-")
    stored_signs = _flip(orientation) if is_reversed else orientation
    if stored_signs not in stored:
        raise ValueError(f"Link {name} not found in the link table")

    result = unfreeze(_link_table[number_of_crossings][base_name + stored_signs], inplace=False)
    if is_reversed:
        result = reverse(result, inplace=False)
    if mirror:
        result = mirror_diagram(result, inplace=False)
    result = canonical(result)
    result.name = base_name + mirror_suffix + orientation
    return result


def links_generator(
    crossings: int | list[int] | tuple[int, ...] | None = None,
    mirror: bool = False,
    oriented: bool = False,
):
    """Yield links with the given number(s) of crossings.

    Every link (class) is yielded once, under its standard name. With ``oriented=True``
    the different orientations of the components are yielded; orientations (and mirrors)
    that give the same canonical diagram are yielded once.
    """
    _load_link_table()  # lazy load

    if crossings is None:
        crossings = _LINK_TABLE_CROSSINGS
    crossings = [crossings] if isinstance(crossings, int) else list(crossings)

    if any(n > max(_LINK_TABLE_CROSSINGS) for n in crossings):
        over = min(n for n in crossings if n > max(_LINK_TABLE_CROSSINGS))
        raise ValueError(
            f"Only links with up to {max(_LINK_TABLE_CROSSINGS)} crossings are supported (got: {over})"
        )
    if any(n < 0 for n in crossings):
        raise ValueError("Links with negative number of crossings are not supported")

    for n in crossings:
        if n not in _LINK_TABLE_CROSSINGS:
            continue
        for base_name in _load_stored_orientations(n):
            if not oriented:
                yield link(base_name)
                if mirror and not _is_unoriented_amphicheiral(base_name):
                    yield link(base_name + "*")
            else:
                classes = _load_orientation_classes(base_name)
                yielded = set()
                for name in _oriented_variant_names(base_name):
                    representative = classes[name]
                    if representative in yielded or (not mirror and "*" in representative):
                        continue
                    yielded.add(representative)
                    k = unfreeze(_orientation_diagrams[base_name][representative], inplace=False)
                    k.name = representative
                    yield k


def links(crossings=None, mirror: bool = False, oriented: bool = False) -> list:
    """Return a list of links with the given number(s) of crossings."""
    return list(links_generator(crossings=crossings, mirror=mirror, oriented=oriented))


def _link_candidates(k: Diagram):
    """The canonical diagram and its simplification (mirrors are in the lookup tables)."""
    k = canonical(_without_endpoint_colors(k))
    yield k
    simplified = canonical(simplify_decreasing(k, inplace=False))
    if simplified != k:
        yield simplified


def _identify_unoriented_link(k: PlanarDiagram) -> str | list | None:
    """Identify by canonical diagram, then by HOMFLYPT of all component orientations."""
    for candidate in _link_candidates(k):
        n = candidate.number_of_crossings
        if n not in _LINK_TABLE_CROSSINGS:
            continue
        if (name := _load_unoriented_link_table(n).get(_canonical_unoriented_link(candidate))) is not None:
            return name

    return _link_homflypt_candidates(k)


def _identify_oriented_link(k: OrientedPlanarDiagram) -> str | list | None:
    """Identify an oriented link by its standard name (see ``_normalize_link_name``)."""
    for candidate in _link_candidates(k):
        n = candidate.number_of_crossings
        if n not in _LINK_TABLE_CROSSINGS:
            continue
        if (name := _load_oriented_link_table(n).get(_canonical_oriented_link(candidate))) is not None:
            return name

    return _link_homflypt_candidates(k)
