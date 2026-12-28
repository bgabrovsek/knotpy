"""Compute invariants in parallel and save them to a CSV file."""

from __future__ import annotations

__all__ = ["save_invariants_parallel"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

import csv
import io
import os
import re
import sys
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from knotpy.classes.planardiagram import Diagram
from knotpy.notation.native import to_knotpy_notation
from knotpy.tables._utils import _open_text
from knotpy.utils.progressbar import bar

# set in each process by _init_worker
_scratch_dir: Path | None = None
_invariants: dict[str, Callable[[Diagram], Any]] = {}


def _init_worker(scratch_dir: Path, invariants: dict[str, Callable[[Diagram], Any]]) -> None:
    """Set the global variables of a process."""
    global _scratch_dir, _invariants
    _scratch_dir = scratch_dir
    _invariants = invariants


def _diagram_name(k: Diagram) -> str:
    """Return the name of the diagram, or the diagram as a string if it has no name."""
    return str(k.name) if k.name not in (None, "") else str(k)


def _file_stem(index: int, name: str) -> str:
    """Return the file name (without the extension) for a diagram. The index makes it unique."""
    return f"{index:08d}__{re.sub(r'[^A-Za-z0-9._-]+', '_', name.strip())[:80]}"


def _row_path(scratch_dir: Path, index: int, name: str) -> Path:
    """Return the file with the row of a diagram."""
    return scratch_dir / "rows" / (_file_stem(index, name) + ".csvl")


def _error_path(scratch_dir: Path, index: int, name: str) -> Path:
    """Return the file with the errors of a diagram."""
    return scratch_dir / "errors" / (_file_stem(index, name) + ".err.txt")


def _csv_line(values: Iterable[Any]) -> str:
    """Return a line of a CSV file."""
    buffer = io.StringIO()
    csv.writer(buffer).writerow(["None" if value is None else value for value in values])
    return buffer.getvalue()


def _write_file(path: Path, text: str) -> None:
    """Write a file in one step, so that an interrupted computation does not leave a part of it."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def _read_file(path: Path) -> str:
    """Return the content of a file, or an empty string if it does not exist."""
    if not path.exists():
        return ""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def _compute_and_write_row(index: int, k: Diagram) -> None:
    """Compute the invariants of a diagram and write them to its file, unless they are already there."""
    name = _diagram_name(k)
    first_values = [name, to_knotpy_notation(k)]
    row_path = _row_path(_scratch_dir, index, name)
    error_path = _error_path(_scratch_dir, index, name)

    # the file can be from an earlier run with other diagrams
    if next(csv.reader(io.StringIO(_read_file(row_path))), [])[:2] == first_values:
        return

    values, errors = [], []
    for invariant_name, invariant in _invariants.items():
        try:
            values.append(invariant(k))
        except Exception as error:
            values.append(None)
            errors.append(f"{invariant_name} failed: {error!r}")

    if errors:
        _write_file(error_path, "\n".join(errors) + "\n")
    else:
        error_path.unlink(missing_ok=True)
    _write_file(row_path, _csv_line(first_values + values))


def _check_header(scratch_dir: Path, header: str) -> None:
    """Check that the files from an earlier run have the same columns.

    Raises:
        ValueError: If the columns are different.
    """
    header_path = scratch_dir / "header.csvl"
    old_header = _read_file(header_path)
    if old_header and old_header != header:
        raise ValueError(
            f"The folder {scratch_dir} has results for other invariants ({old_header.strip()}). "
            "Delete it or choose another scratch_dir."
        )
    _write_file(header_path, header)


def save_invariants_parallel(
    filename: str | Path,
    diagrams: Iterable[Diagram],
    invariants: dict[str, Callable[[Diagram], Any]],
    workers: int = 0,
    scratch_dir: str | Path | None = None,
) -> dict[str, list[str]]:
    """Compute invariants of diagrams in parallel and save them to a CSV file.

    The row of each diagram is first written to its own file in ``scratch_dir`` and the files are merged at the end. If
    the computation is interrupted, the next call continues with the diagrams that are not computed yet. The files are
    not deleted. Delete the folder to compute the invariants again, e.g. after a function is changed.

    On Windows, the call has to be inside ``if __name__ == "__main__":``.

    Args:
        filename: Name of the file, compressed if it ends with ``.gz``. It has the columns ``name``,
            ``knotpy notation``, and one column for each invariant.
        diagrams: Diagrams.
        invariants: Dictionary {column: function}. The functions should be defined at the top level of a module (no
            ``lambda``).
        workers: Number of processes. If 0, use all the processors.
        scratch_dir: Folder for the files of the diagrams, by default ``<filename>__parts``.

    Returns:
        dict: Error messages {name of the diagram: list of errors}. An invariant that raises an error has the value
        ``None`` in the table.

    Raises:
        ValueError: If ``scratch_dir`` has results for other invariants.
    """
    filename = Path(filename)
    scratch_dir = Path(scratch_dir) if scratch_dir is not None else filename.parent / (filename.stem + "__parts")
    for folder in (filename.parent, scratch_dir / "rows", scratch_dir / "errors"):
        folder.mkdir(parents=True, exist_ok=True)

    header = _csv_line(["name", "knotpy notation", *invariants])
    _check_header(scratch_dir, header)

    diagrams = list(diagrams)
    if workers is None or workers <= 0:
        workers = os.cpu_count() or 1
    if sys.platform == "win32":
        workers = min(workers, 61)  # the limit of ProcessPoolExecutor on Windows

    with ProcessPoolExecutor(workers, initializer=_init_worker, initargs=(scratch_dir, invariants)) as executor:
        futures = [executor.submit(_compute_and_write_row, index, k) for index, k in enumerate(diagrams)]
        for future in bar(as_completed(futures), total=len(diagrams), comment="computing invariants"):
            future.result()  # raises an error if the process failed

    errors: dict[str, list[str]] = {}
    with _open_text(filename, "w", newline="") as f:
        f.write(header)
        for index, k in enumerate(diagrams):
            name = _diagram_name(k)
            f.write(_read_file(_row_path(scratch_dir, index, name)))
            errors.setdefault(name, []).extend(_read_file(_error_path(scratch_dir, index, name)).splitlines())
    return errors
