"""Compare the link HOMFLYPT and multivariable Alexander CSV tables.

Run with ``python compare_link_polys.py``. This script uses only the standard
library and does not import KnotPy or load link diagrams.
"""

from __future__ import annotations

import argparse
import ast
import csv
import gzip
import re
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent / "knotpy" / "tables" / "data"
CROSSINGS = (2, 4, 5, 6, 7, 8, 9, 10, 11)
NAME_PATTERN = re.compile(r"^L(\d+)[an]_\d+([+-]+)$")


class Laurent:
    """A sparse Laurent polynomial with exact rational coefficients."""

    def __init__(self, dimensions: int, terms: dict[tuple[int, ...], Fraction] | None = None):
        self.dimensions = dimensions
        self.terms = {power: value for power, value in (terms or {}).items() if value}

    @classmethod
    def monomial(cls, powers: tuple[int, ...], coefficient: int = 1) -> Laurent:
        return cls(len(powers), {powers: Fraction(coefficient)})

    def __add__(self, other: Laurent) -> Laurent:
        terms = self.terms.copy()
        for power, value in other.terms.items():
            terms[power] = terms.get(power, Fraction(0)) + value
        return Laurent(self.dimensions, terms)

    def __neg__(self) -> Laurent:
        return Laurent(self.dimensions, {power: -value for power, value in self.terms.items()})

    def __sub__(self, other: Laurent) -> Laurent:
        return self + -other

    def __mul__(self, other: Laurent) -> Laurent:
        terms: dict[tuple[int, ...], Fraction] = {}
        for left_power, left_value in self.terms.items():
            for right_power, right_value in other.terms.items():
                power = tuple(a + b for a, b in zip(left_power, right_power))
                terms[power] = terms.get(power, Fraction(0)) + left_value * right_value
        return Laurent(self.dimensions, terms)

    def __truediv__(self, other: Laurent) -> Laurent:
        if len(other.terms) != 1:
            raise ValueError("Only division by a monomial is supported")
        (divisor_power, divisor_value), = other.terms.items()
        return Laurent(self.dimensions, {
            tuple(a - b for a, b in zip(power, divisor_power)): value / divisor_value
            for power, value in self.terms.items()
        })

    def __pow__(self, exponent: int) -> Laurent:
        if len(self.terms) == 1:
            (power, value), = self.terms.items()
            return Laurent(self.dimensions, {
                tuple(p * exponent for p in power): value ** exponent
            })
        if exponent < 0:
            raise ValueError("Negative powers require a monomial")
        result = Laurent.monomial((0,) * self.dimensions)
        for _ in range(exponent):
            result = result * self
        return result

    def signature(self) -> tuple:
        return tuple(sorted(self.terms.items()))

    def up_to_unit(self) -> tuple:
        """Identify Alexander polynomials differing by ± a monomial."""
        if not self.terms:
            return ()
        minimum = tuple(min(power[i] for power in self.terms) for i in range(self.dimensions))
        shifted = sorted(
            (tuple(p - minimum[i] for i, p in enumerate(power)), value)
            for power, value in self.terms.items()
        )
        sign = -1 if shifted[0][1] < 0 else 1
        return tuple((power, sign * value) for power, value in shifted)


def parse_polynomial(expression: str, kind: str, file_crossings: int) -> Laurent:
    """Parse the table's arithmetic expressions without evaluating Python code."""
    if kind == "homflypt":
        # KnotPy's _xyz_to_vz convention: x=v^-1, y=-v, z=-z.
        variables = {
            "x": Laurent.monomial((-1, 0)),
            "y": Laurent.monomial((1, 0), -1),
            "z": Laurent.monomial((0, 1), -1),
            "v": Laurent.monomial((1, 0)),
        }
        # The cumulative 11-crossing file is already in v,z.
        if file_crossings == 11:
            variables["z"] = Laurent.monomial((0, 1))
        dimensions = 2
    else:
        dimensions = 5
        variables = {
            f"t{i}": Laurent.monomial(tuple(int(j == i) for j in range(1, 6)))
            for i in range(1, 6)
        }

    def visit(node: ast.AST) -> Laurent:
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return Laurent.monomial((0,) * dimensions, node.value)
        if isinstance(node, ast.Name) and node.id in variables:
            return variables[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -visit(node.operand)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
            return visit(node.operand)
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Pow):
                exponent = ast.literal_eval(node.right)
                if type(exponent) is not int:
                    raise ValueError("Noninteger exponent")
                return visit(node.left) ** exponent
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
        raise ValueError(f"Unsupported expression element: {ast.dump(node)}")

    return visit(ast.parse(expression, mode="eval").body)


@dataclass(frozen=True)
class Entry:
    name: str
    crossings: int
    components: int
    homflypt: tuple
    alexander: tuple


def read_tables(kind: str, column: str) -> tuple[dict[str, tuple], dict[str, tuple],
                                                    dict[str, list[tuple[int, tuple]]]]:
    """Retain both crossing-specific and cumulative-11 choices, plus all overlaps."""
    selected: dict[str, tuple] = {}
    cumulative: dict[str, tuple] = {}
    all_rows: dict[str, list[tuple[int, tuple]]] = defaultdict(list)
    for file_crossings in CROSSINGS:
        path = DATA_DIR / f"links_{kind}_{file_crossings}.csv.gz"
        with gzip.open(path, "rt", encoding="utf-8") as source:
            for row in csv.DictReader(source):
                name = row["name"]
                match = NAME_PATTERN.fullmatch(name)
                if match is None:
                    raise ValueError(f"Unexpected link name {name!r} in {path}")
                try:
                    polynomial = parse_polynomial(row[column], kind, file_crossings)
                except (ValueError, SyntaxError, ZeroDivisionError) as error:
                    raise ValueError(f"Cannot parse {name} in {path}: {error}") from error
                signature = polynomial.signature() if kind == "homflypt" else polynomial.up_to_unit()
                all_rows[name].append((file_crossings, signature))
                if file_crossings == 11:
                    cumulative[name] = signature
                if int(match.group(1)) == file_crossings:
                    if name in selected:
                        raise ValueError(f"Duplicate {name} within its crossing-count file")
                    selected[name] = signature
    return selected, cumulative, all_rows


def overlap_report(label: str, rows: dict[str, list[tuple[int, tuple]]], examples: int) -> None:
    overlapping = {name: values for name, values in rows.items() if len(values) > 1}
    conflicting = {name: values for name, values in overlapping.items()
                   if len({value for _, value in values}) > 1}
    print(f"{label} repeated names across files: {len(overlapping)}; "
          f"different normalized values: {len(conflicting)}")
    for name, values in list(sorted(conflicting.items()))[:examples]:
        print(f"  {name}: files {', '.join(str(index) for index, _ in values)}")


def pair_count(size: int) -> int:
    return size * (size - 1) // 2


def example_pairs(entries: list[Entry], tied_on: str, other: str,
                  other_differs: bool, limit: int) -> list[tuple[str, str]]:
    groups: dict[tuple, list[Entry]] = defaultdict(list)
    for entry in entries:
        groups[(entry.components, getattr(entry, tied_on))].append(entry)
    pairs = []
    for group in groups.values():
        if len(group) < 2:
            continue
        for left, right in combinations(group, 2):
            if left.name.rstrip("+-") == right.name.rstrip("+-"):
                continue
            if (getattr(left, other) != getattr(right, other)) != other_differs:
                continue
            pairs.append((left.name, right.name))
            if len(pairs) == limit:
                return pairs
    return pairs


def compare(entries: list[Entry], title: str, examples: int) -> None:
    by_h: dict[tuple, list[Entry]] = defaultdict(list)
    by_a: dict[tuple, list[Entry]] = defaultdict(list)
    by_both: dict[tuple, list[Entry]] = defaultdict(list)
    by_components: dict[int, int] = defaultdict(int)
    for entry in entries:
        by_components[entry.components] += 1
        by_h[(entry.components, entry.homflypt)].append(entry)
        by_a[(entry.components, entry.alexander)].append(entry)
        by_both[(entry.components, entry.homflypt, entry.alexander)].append(entry)

    h_ties = sum(pair_count(len(group)) for group in by_h.values())
    a_ties = sum(pair_count(len(group)) for group in by_a.values())
    both_ties = sum(pair_count(len(group)) for group in by_both.values())
    comparable = sum(pair_count(size) for size in by_components.values())

    print(f"\n{title}: {len(entries)} entries; {comparable:,} same-component pairs")
    print(f"  distinct signatures: HOMFLYPT {len(by_h)}, Alexander {len(by_a)}, "
          f"combined {len(by_both)}")
    print(f"  pairs tied by HOMFLYPT: {h_ties:,}; split by Alexander: {h_ties - both_ties:,}")
    print(f"  pairs tied by Alexander: {a_ties:,}; split by HOMFLYPT: {a_ties - both_ties:,}")
    print(f"  pairs tied by both: {both_ties:,}")
    if examples:
        for description, tied_on, other, other_differs in (
            ("Same HOMFLYPT, different Alexander", "homflypt", "alexander", True),
            ("Same Alexander, different HOMFLYPT", "alexander", "homflypt", True),
            ("Same both", "homflypt", "alexander", False),
        ):
            pairs = example_pairs(entries, tied_on, other, other_differs, examples)
            print(f"  {description}: {', '.join(f'{a} / {b}' for a, b in pairs) or 'none'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples", type=int, default=3,
                        help="example pairs per category (default: 3)")
    parser.add_argument("--source", choices=("per-crossing", "cumulative-11"),
                        default="per-crossing", help="which duplicate row to compare")
    args = parser.parse_args()
    if args.examples < 0:
        parser.error("--examples must be nonnegative")

    h_specific, h_cumulative, homflypt_rows = read_tables("homflypt", "homflypt")
    a_specific, a_cumulative, alexander_rows = read_tables(
        "multivariable_alexander", "multivariable alexander"
    )
    homflypt = h_specific if args.source == "per-crossing" else h_cumulative
    alexander = a_specific if args.source == "per-crossing" else a_cumulative
    print(f"Comparison source: {args.source}")
    overlap_report("HOMFLYPT", homflypt_rows, args.examples)
    overlap_report("Alexander", alexander_rows, args.examples)

    only_h = sorted(homflypt.keys() - alexander.keys())
    only_a = sorted(alexander.keys() - homflypt.keys())
    print(f"Unpaired names: HOMFLYPT only {len(only_h)}, Alexander only {len(only_a)}")
    entries = []
    for name in sorted(homflypt.keys() & alexander.keys()):
        match = NAME_PATTERN.fullmatch(name)
        entries.append(Entry(name, int(match.group(1)), len(match.group(2)),
                             homflypt[name], alexander[name]))

    compare(entries, "All listed orientation rows", args.examples)
    all_plus = [entry for entry in entries
                if set(NAME_PATTERN.fullmatch(entry.name).group(2)) == {"+"}]
    compare(all_plus, "One all-plus row per base link", args.examples)
    print("\nAll comparisons keep component count fixed. Alexander is normalized up to")
    print("an overall sign and monomial; component variables remain in table order.")
    print("HOMFLYPT x,y,z entries are converted to v,z using KnotPy's substitution.")


if __name__ == "__main__":
    main()
