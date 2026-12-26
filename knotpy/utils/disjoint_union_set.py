"""Disjoint set union (union-find): a partition of a set with fast merging of classes."""

__all__ = ["DisjointSetUnion"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

from typing import Hashable, Iterable, Iterator, Optional


class DisjointSetUnion:
    """Partition of a set into disjoint classes, i.e. an equivalence relation.

    Initially, each element forms its own class. Iterating over the partition yields the classes as sets,
    the length is the number of classes.

    Args:
        iterable: Elements of the set. More can be added later.

    Example:
        >>> dsu = DisjointSetUnion([1, 2, 3])
        >>> dsu[1] = 2  # 1 ~ 2
        >>> dsu.connected(1, 2)
        True
        >>> list(dsu)
        [{1, 2}, {3}]
    """

    def __init__(self, iterable: Optional[Iterable[Hashable]] = None) -> None:
        self.parent: dict[Hashable, Hashable] = {}
        self.rank: dict[Hashable, int] = {}
        for item in iterable if iterable is not None else ():
            self.add(item)

    def add(self, item: Hashable) -> None:
        """Add an element as a new class, if it does not exist yet."""
        if item not in self.parent:
            self.parent[item] = item
            self.rank[item] = 0

    def find(self, item: Hashable) -> Optional[Hashable]:
        """Return the root of the class of an element, or None if the element does not exist.

        Two elements are equivalent if and only if they have the same root. The root can change after a union.
        """
        if item not in self.parent:
            return None
        if self.parent[item] != item:
            self.parent[item] = self.find(self.parent[item])  # path compression
        return self.parent[item]

    def union(self, item1: Hashable, item2: Hashable) -> None:
        """Merge the classes of two elements. Do nothing if one of them does not exist."""
        root1 = self.find(item1)
        root2 = self.find(item2)
        if root1 is None or root2 is None or root1 == root2:
            return

        # union by rank
        if self.rank[root1] < self.rank[root2]:
            root1, root2 = root2, root1
        self.parent[root2] = root1
        if self.rank[root1] == self.rank[root2]:
            self.rank[root1] += 1

    def connected(self, a: Hashable, b: Hashable) -> bool:
        """Return True if a ~ b."""
        root = self.find(a)
        return root is not None and root == self.find(b)

    def __iadd__(self, item: Hashable):
        """Add an element, same as :meth:`add`."""
        self.add(item)
        return self

    def __setitem__(self, item1: Hashable, item2: Hashable) -> None:
        """Set ``item1 ~ item2``. The elements are added if they do not exist."""
        self.add(item1)
        self.add(item2)
        self.union(item1, item2)

    def __iter__(self) -> Iterator[set[Hashable]]:
        """Iterate over the classes (as sets)."""
        classes: dict[Hashable, set[Hashable]] = {}
        for item in self.parent:
            classes.setdefault(self.find(item), set()).add(item)
        return iter(classes.values())

    def __len__(self) -> int:
        """Return the number of classes."""
        return sum(item == parent for item, parent in self.parent.items())

    @property
    def elements(self) -> Iterator[Hashable]:
        """Iterator over all elements."""
        return iter(self.parent)

    def classes(self) -> list[set[Hashable]]:
        """Return the list of classes."""
        return list(self)

    def to_set(self, item: Hashable) -> set[Hashable]:
        """Return the class of an element (empty if the element does not exist)."""
        root = self.find(item)
        if root is None:
            return set()
        return {x for x in self.parent if self.find(x) == root}

    def representatives(self) -> Iterator[Hashable]:
        """Iterate over the minimal elements of the classes. The elements must be comparable."""
        for component in self:
            yield min(component)

    def to_dict(self) -> dict[Hashable, set[Hashable]]:
        """Return the dictionary {minimal element: other elements of the class}."""
        return {(representative := min(component)): component - {representative} for component in self}

    def __repr__(self) -> str:
        return f"DisjointSetUnion({self.parent}, {self.rank})"

    def __str__(self) -> str:
        return str(self.classes())


class SymmetryDSU:
    """Partition of a set, together with symmetries that relate the classes.

    A symmetry s (e.g. "mirror") is a symmetric relation between classes. The orbit of an element consists
    of the classes that can be reached by the symmetries. With :meth:`collapse`, related classes are merged.

    Args:
        dsu: Partition to start with. It is used directly, not copied.
        iterable: Elements of the set, if ``dsu`` is not given.

    Example:
        >>> s = SymmetryDSU(iterable=["K", "mK", "L"])
        >>> s.relate("K", "mK", "mirror")
        >>> s.orbit_items("K") == [{"K"}, {"mK"}]
        True
        >>> s.collapse("mirror")
        >>> len(s)
        2
    """

    def __init__(self, dsu: Optional[DisjointSetUnion] = None, *, iterable: Optional[Iterable[Hashable]] = None):
        self.dsu = dsu if dsu is not None else DisjointSetUnion(iterable)
        self._relations: dict[Hashable, list[tuple[Hashable, Hashable]]] = {}  # symmetry -> pairs of elements

    def add(self, item: Hashable) -> None:
        """Add an element as a new class, if it does not exist yet."""
        self.dsu.add(item)

    def union(self, a: Hashable, b: Hashable) -> None:
        """Merge the classes of two elements."""
        self.dsu.union(a, b)

    def find(self, item: Hashable) -> Optional[Hashable]:
        """Return the root of the class of an element."""
        return self.dsu.find(item)

    def classes(self) -> list[set[Hashable]]:
        """Return the list of classes."""
        return self.dsu.classes()

    def __len__(self) -> int:
        """Return the number of classes."""
        return len(self.dsu)

    def relate(self, a: Hashable, b: Hashable, sym: Hashable) -> None:
        """Relate the classes of ``a`` and ``b`` by the symmetry ``sym``.

        Do nothing if one of the elements does not exist or if a ~ b.
        """
        if self.find(a) is None or self.find(b) is None or self.find(a) == self.find(b):
            return
        self._relations.setdefault(sym, []).append((a, b))

    def edges(self) -> Iterator[tuple[Hashable, Hashable, Hashable]]:
        """Iterate over the related pairs of classes as triples (root, root, symmetry)."""
        for sym, pairs in self._relations.items():
            seen = set()
            for a, b in pairs:
                u, v = self.find(a), self.find(b)
                if u != v and frozenset((u, v)) not in seen:
                    seen.add(frozenset((u, v)))
                    yield u, v, sym

    def orbit_reps(self, item: Hashable, allowed: Optional[Iterable[Hashable]] = None) -> set[Hashable]:
        """Return the roots of the classes in the orbit of an element (empty if the element does not exist).

        Args:
            item: Element.
            allowed: Symmetries to use, all if None.
        """
        root = self.find(item)
        if root is None:
            return set()

        orbits = DisjointSetUnion([root])
        for u, v, sym in self.edges():
            if allowed is None or sym in allowed:
                orbits[u] = v
        return orbits.to_set(root)

    def orbit_items(self, item: Hashable, allowed: Optional[Iterable[Hashable]] = None) -> list[set[Hashable]]:
        """Return the classes in the orbit of an element. For the arguments, see :meth:`orbit_reps`."""
        roots = self.orbit_reps(item, allowed)
        return [component for component in self.dsu if self.find(next(iter(component))) in roots]

    def collapse(self, sym: Hashable) -> None:
        """Merge all classes related by the symmetry ``sym``."""
        for a, b in self._relations.pop(sym, []):
            self.union(a, b)
