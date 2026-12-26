"""Comparison and inversion of dictionaries, and dictionaries with special behaviour (lazy, identity, classifier)."""

from __future__ import annotations

from typing import Any, Callable, Generic, Iterable, TypeVar

__all__ = [
    "compare_dicts",
    "invert_dict",
    "invert_multi_dict",
    "invert_dict_of_sets",
    "invert_nested_dict",
    "LazyDict",
    "IdentityDict",
    "ClassifierDict",
    "common_dict",
]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

K = TypeVar("K")
V = TypeVar("V")
T = TypeVar("T")


def compare_dicts(
    dict1: dict[str, Any],
    dict2: dict[str, Any],
    exclude_keys: Iterable[str] | None = None,
    include_only_keys: Iterable[str] | None = None,
) -> int:
    """Compare two dictionaries, first by sorted keys, then by values.

    Nested dictionaries are compared recursively, sets are compared as sorted lists.

    Args:
        dict1: First dictionary.
        dict2: Second dictionary.
        exclude_keys: Keys to ignore (not applied to nested dictionaries).
        include_only_keys: If given, compare only these keys (not applied to nested dictionaries).

    Returns:
        int: -1 if ``dict1 < dict2``, 0 if they are equal, 1 if ``dict1 > dict2``.

    Raises:
        TypeError: If two values with the same key have different types.
    """
    keys = set(dict1) | set(dict2) if include_only_keys is None else set(include_only_keys)
    keys -= set(exclude_keys or ())

    keys1 = sorted(keys & set(dict1))
    keys2 = sorted(keys & set(dict2))
    if keys1 != keys2:
        return 1 if keys1 > keys2 else -1

    for key in keys1:
        v1, v2 = dict1[key], dict2[key]

        if type(v1) is not type(v2):
            raise TypeError(f"Cannot compare mismatched types for key '{key}': {type(v1)} vs {type(v2)}")

        if isinstance(v1, dict):
            if result := compare_dicts(v1, v2):
                return result
            continue

        if isinstance(v1, (set, frozenset)):
            v1, v2 = sorted(v1), sorted(v2)  # the operator < on sets is only a partial order
        if v1 != v2:
            return 1 if v1 > v2 else -1

    return 0


def invert_dict(d: dict[K, V]) -> dict[V, K]:
    """Return the inverse {value: key} of an injective dictionary.

    Raises:
        ValueError: If two keys have the same value.
    """
    inverse: dict[V, K] = {}
    for key, value in d.items():
        if value in inverse:
            raise ValueError(f"Cannot invert dictionary with duplicate value {value!r}.")
        inverse[value] = key
    return inverse


def invert_multi_dict(d: dict[K, V]) -> dict[V, set[K]]:
    """Return the preimages {value: set of keys}."""
    inverse: dict[V, set[K]] = {}
    for key, value in d.items():
        inverse.setdefault(value, set()).add(key)
    return inverse


def invert_dict_of_sets(d: dict[K, set[V]]) -> dict[V, set[K]]:
    """Return the inverse relation: {key: set of items} becomes {item: set of keys}."""
    inverse: dict[V, set[K]] = {}
    for key, value_set in d.items():
        for item in value_set:
            inverse.setdefault(item, set()).add(key)
    return inverse


def invert_nested_dict(d: dict[K, dict[str, Any]]) -> dict[tuple[Any, ...], set[K]]:
    """Group the keys with equal inner dictionaries.

    The new keys are tuples of inner values, ordered by the inner keys. A missing inner key counts as None.

    Example:
        >>> invert_nested_dict({"a": {"x": 1, "y": 2}, "b": {"y": 2, "x": 1}}) == {(1, 2): {"a", "b"}}
        True
    """
    inner_keys = sorted({inner_key for inner in d.values() for inner_key in inner})
    result: dict[tuple[Any, ...], set[K]] = {}
    for key, inner in d.items():
        result.setdefault(tuple(inner.get(inner_key) for inner_key in inner_keys), set()).add(key)
    return result


def common_dict(*dicts: dict[str, Any]) -> dict[str, Any]:
    """Return the items that appear in all of the dictionaries.

    Example:
        >>> common_dict({'a': 1, 'b': 1}, {'a': 1, 'b': 2})
        {'a': 1}
    """
    if not dicts:
        return {}
    first, *others = dicts
    return {key: value for key, value in first.items() if all(key in d and d[key] == value for d in others)}


class IdentityDict(dict[K, K]):
    """Dictionary with ``d[key] = key`` for missing keys.

    Example:
        >>> d = IdentityDict()
        >>> d["x"]
        'x'
    """

    def __missing__(self, key: K) -> K:
        return key


class LazyDict(dict[K, V], Generic[K, V]):
    """Dictionary that loads its content on first use and evaluates each value on first access.

    Used for the knot tables, where reading the file and parsing the diagrams takes time.

    Args:
        load_function: Function that returns a dictionary or an iterable of pairs (key, value).
        eval_function: Function applied to a loaded value on first access. Values assigned
            by ``d[key] = value`` are not evaluated.

    Example:
        >>> d = LazyDict(lambda: {"a": "10", "b": "20"}, int)
        >>> d["a"]
        10
    """

    def __init__(
        self,
        load_function: Callable[[], dict[K, V] | Iterable[tuple[K, V]]],
        eval_function: Callable[[V], Any] | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        if eval_function is not None and not callable(eval_function):
            raise TypeError("eval_function must be callable or None")

        super().__init__(*args, **kwargs)
        self._load_function = load_function
        self._eval_function = eval_function
        self._data_loaded = False
        self._evaluated_keys: set[K] = set()

    def _ensure_loaded(self) -> None:
        """Load the content, if not loaded yet."""
        if not self._data_loaded:
            self.update(self._load_function())
            self._data_loaded = True

    def _evaluate(self, key: K) -> None:
        """Evaluate a value, if not evaluated yet."""
        if self._eval_function and key not in self._evaluated_keys:
            super().__setitem__(key, self._eval_function(super().__getitem__(key)))
            self._evaluated_keys.add(key)

    def _evaluate_all(self) -> None:
        """Load the content and evaluate all values."""
        self._ensure_loaded()
        if self._eval_function:
            for key in list(super().keys()):
                self._evaluate(key)

    def reload(self) -> None:
        """Discard the content and load it again."""
        self.clear()
        self._evaluated_keys.clear()
        self._data_loaded = False
        self._ensure_loaded()

    def __getitem__(self, key: K) -> V:
        self._ensure_loaded()
        self._evaluate(key)
        return super().__getitem__(key)

    def __setitem__(self, key: K, value: V) -> None:
        self._ensure_loaded()
        super().__setitem__(key, value)
        self._evaluated_keys.add(key)

    def __delitem__(self, key: K) -> None:
        self._ensure_loaded()
        super().__delitem__(key)
        self._evaluated_keys.discard(key)

    def __contains__(self, key: object) -> bool:
        self._ensure_loaded()
        return super().__contains__(key)

    def __iter__(self):
        self._ensure_loaded()
        return super().__iter__()

    def __len__(self) -> int:
        self._ensure_loaded()
        return super().__len__()

    def __eq__(self, other: object) -> bool:
        self._evaluate_all()
        if isinstance(other, LazyDict):
            other._evaluate_all()
        return super().__eq__(other)

    def __ne__(self, other: object) -> bool:
        return not self == other

    def __repr__(self) -> str:
        return f"LazyDict({dict(self)!r})"

    def keys(self):
        self._ensure_loaded()
        return super().keys()

    def values(self):
        """Return all values, evaluated."""
        self._evaluate_all()
        return super().values()

    def items(self):
        """Return all items, with the values evaluated."""
        self._evaluate_all()
        return super().items()

    def get(self, key: K, default: V | None = None) -> V | None:
        return self[key] if key in self else default

    def pop(self, key: K, *default: V) -> V:
        if key in self:
            self._evaluate(key)
        self._evaluated_keys.discard(key)
        return super().pop(key, *default)


class ClassifierDict(dict[tuple[Any, ...], list[T]], Generic[T]):
    """Dictionary that partitions items by the values of given functions (e.g. invariants).

    The key of an item x is the tuple (f₁(x), f₂(x), ...).

    Args:
        functions: Functions, given as a dictionary {name: function}.

    Example:
        >>> d = ClassifierDict({"parity": lambda x: x % 2})
        >>> for i in range(5):
        ...     d.append(i)
        >>> d
        {(0,): [0, 2, 4], (1,): [1, 3]}
    """

    def __init__(self, functions: dict[str, Callable[[T], Any]]) -> None:
        super().__init__()
        self.functions = functions

    def append(self, item: T) -> None:
        """Add an item to its class."""
        key = tuple(func(item) for func in self.functions.values())
        self.setdefault(key, []).append(item)
