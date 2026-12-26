"""String utilities."""

from __future__ import annotations

import string

__all__ = ["abcABC", "multi_replace"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

abcABC = string.ascii_letters  # a-z, A-Z


def multi_replace(text: str, *replacements: tuple[str, str] | dict[str, str]) -> str:
    """Replace substrings repeatedly, until the text no longer changes.

    In each pass, the replacements are applied one after another in the given order.

    Args:
        text: Input string.
        *replacements: Pairs ``(old, new)`` or dictionaries ``{old: new}``.

    Raises:
        ValueError: If the replacements never stabilize, e.g. ``("a", "b"), ("b", "ca")``.

    Examples:
        >>> multi_replace("AAAABC", ("AA", "a"), {"B": "b"}, ("C", "c"))
        'aabc'
        >>> multi_replace("foo-bar", ("foo", "bar"), ("bar", "baz"))
        'baz-baz'
    """
    pairs = []
    for r in replacements:
        pairs.extend(r.items() if isinstance(r, dict) else [r])

    seen = set()
    max_length = 1000 * (len(text) + sum(len(new) for _, new in pairs))
    while text not in seen:
        seen.add(text)
        before = text
        for old, new in pairs:
            if old:
                text = text.replace(old, new)
        if text == before:
            return text
        if len(text) > max_length or len(seen) > 1000:
            break

    raise ValueError("The replacements do not stabilize.")
