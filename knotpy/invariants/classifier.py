"""Computation of invariants for many diagrams, also in parallel."""

from __future__ import annotations

__all__ = ["group_by_invariants", "save_invariants"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import os
import re
import warnings
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Iterator, Mapping
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from knotpy.tables.invariant_writer import save_invariant_table
from knotpy.utils.progressbar import bar

Invariants = Mapping[str, Callable[[Any], Any]] | Callable[[Any], Any]


def _evaluate(args: tuple[Any, Invariants]) -> tuple[Any, str | None]:
    """Return the value of the invariant (or a tuple of pairs (name, value)) and the error message."""
    diagram, invariant_funcs = args
    try:
        if callable(invariant_funcs):
            return invariant_funcs(diagram), None
        return tuple((name, func(diagram)) for name, func in invariant_funcs.items()), None
    except Exception as error:
        return None, f"{type(error).__name__}: {error}"


def _evaluate_all(
    diagrams: list, invariant_funcs: Invariants, parallel: bool, max_workers: int | None
) -> Iterator[tuple[int, Any]]:
    """Yield pairs (index of the diagram, value). The diagrams with errors are skipped with a warning."""
    args = [(diagram, invariant_funcs) for diagram in diagrams]
    errors = []

    def results(values: Iterable[tuple[Any, str | None]]) -> Iterator[tuple[int, Any]]:
        for i, (value, error) in enumerate(bar(values, total=len(args), comment="computing invariants")):
            if error is None:
                yield i, value
            else:
                errors.append(error)

    if parallel:
        with ProcessPoolExecutor(max_workers=max_workers or os.cpu_count()) as executor:
            yield from results(executor.map(_evaluate, args))
    else:
        yield from results(map(_evaluate, args))

    if errors:
        warnings.warn(
            f"{len(errors)} of {len(args)} diagrams were skipped, the first error is {errors[0]}", stacklevel=3
        )


def _row(diagram: Any, value: Any, invariant_funcs: Invariants) -> dict[str, Any]:
    """Return the row of an invariant table."""
    return {"diagram": diagram} | ({"value": value} if callable(invariant_funcs) else dict(value))


def _filenames(diagrams: list) -> list[str]:
    """Return different file names, made of the names of diagrams.

    Characters that are not allowed in Windows are replaced, e.g. "*" by "_". The names that are missing or repeated
    get the index of the diagram.
    """
    names: list[str] = []
    for i, diagram in enumerate(diagrams):
        name = re.sub(r'[<>:"/\\|?*]', "_", str(getattr(diagram, "name", None) or "unnamed"))
        if name == "unnamed" or name in names:
            name = f"{name}_{i}"
        names.append(name)
    return [f"{name}.json" for name in names]


def group_by_invariants(
    diagrams: Iterable[Any],
    invariant_funcs: Invariants,
    parallel: bool = True,
    max_workers: int | None = None,
) -> dict[Hashable, list[Any]]:
    """Group diagrams with equal invariants.

    Diagrams for which an invariant raises an error are skipped with a warning.

    Args:
        diagrams: Diagrams.
        invariant_funcs: Invariant or a dictionary {name: invariant}.
        parallel: If True, use several processes. In this case, the invariants cannot be lambda functions, and in
            Windows the script must have the ``if __name__ == "__main__":`` guard.
        max_workers: Number of processes, by default the number of processors.

    Returns:
        dict: Dictionary {value: list of diagrams}. If there are more invariants, the value is a tuple of pairs
        (name, value).

    Example:
        >>> import knotpy as kp
        >>> groups = kp.group_by_invariants(kp.knots([3, 4, 5]), kp.writhe, parallel=False)
        >>> {writhe: len(group) for writhe, group in groups.items()}
        {3: 1, 0: 1, 5: 2}
    """
    diagrams = list(diagrams)
    groups = defaultdict(list)
    for i, value in _evaluate_all(diagrams, invariant_funcs, parallel, max_workers):
        groups[value].append(diagrams[i])
    return dict(groups)


def save_invariants(
    diagrams: Iterable[Any],
    invariant_funcs: Invariants,
    path: str | Path,
    parallel: bool = True,
    max_workers: int | None = None,
) -> None:
    """Compute invariants and save them as invariant tables.

    Diagrams for which an invariant raises an error are skipped with a warning.

    Args:
        diagrams: Diagrams.
        invariant_funcs: Invariant or a dictionary {name: invariant}.
        path: If ``parallel``, an existing directory, where each diagram is saved to its own file. Otherwise, a file.
        parallel: If True, use several processes, see :func:`group_by_invariants`.
        max_workers: Number of processes, by default the number of processors.

    Raises:
        ValueError: If ``path`` is not a directory for ``parallel``, or if it is a directory otherwise.
    """
    diagrams = list(diagrams)
    path = Path(path)

    if parallel and not path.is_dir():
        raise ValueError("If parallel is True, the path must be an existing directory.")
    if not parallel and path.is_dir():
        raise ValueError("If parallel is False, the path must be a file.")

    values = _evaluate_all(diagrams, invariant_funcs, parallel, max_workers)
    if parallel:
        filenames = _filenames(diagrams)
        for i, value in values:
            save_invariant_table(path / filenames[i], [_row(diagrams[i], value, invariant_funcs)])
    else:
        save_invariant_table(path, [_row(diagrams[i], value, invariant_funcs) for i, value in values])
