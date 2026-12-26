"""Text progress bar for long loops, also with multiprocessing.

Loop::

    for k in bar(diagrams, comment="simplifying"):
        simplify(k)

Manual updates::

    pb = bar(total=100)
    for _ in range(100):
        pb.tick()

Multiprocessing: the workers increase a shared counter, the main process redraws the bar::

    counter = multiprocessing.Value("i", 0)  # in a worker: with counter.get_lock(): counter.value += 1
    pb = bar(total=200, shared_counter=counter)
    while any(p.is_alive() for p in processes):
        pb.refresh()
        time.sleep(0.5)
"""

from __future__ import annotations

import sys
import time
from collections import deque
from typing import Deque, Iterable, Iterator, Optional, Tuple, TypeVar, Any

__all__ = ["ProgressBar", "bar"]
__version__ = "1.0"
__author__ = "Boštjan Gabrovšek <bostjan.gabrovsek@pef.uni-lj.si>"

T = TypeVar("T")


def _human_time(t: float) -> str:
    """Return a time in seconds as a short string, e.g. "3m 20s"."""
    if t == float("inf"):
        return "∞"
    t = int(t)
    seconds = t % 60
    minutes = (t // 60) % 60
    hours = (t // 3600) % 24
    days = (t // 86400)

    if t < 2 * 60:
        return f"{minutes * 60 + seconds}s"
    if t < 5 * 60:
        return f"{minutes}m {seconds}s"
    if t < 2 * 60 * 60:
        return f"{hours * 60 + minutes}m"
    if t < 5 * 60 * 60:
        return f"{hours}h {minutes}m"
    if t < 2 * 60 * 60 * 24:
        return f"{hours}h"
    if t < 5 * 60 * 60 * 24:
        return f"{days} days {hours}h"
    return f"{days} days"


class ProgressBar(Iterator[T]):
    """Progress bar in the terminal, showing the percentage, remaining time, and speed.

    Args:
        iterable: Iterable to loop over. If omitted, use :meth:`tick`.
        total: Number of items. Can be omitted if ``iterable`` has a length.
        comment: Text shown beside the bar.
        width: Width of the bar in characters.
        alpha: Smoothing factor of the speed, between 0 and 1. A larger factor adapts faster.
        update_interval: Minimal time between two redraws, in seconds.
        shared_counter: Counter shared between processes, e.g. ``multiprocessing.Value("i", 0)``.
            If given, the bar shows this counter.

    Raises:
        TypeError: If the number of items is not known.
    """

    _blocks: Tuple[Tuple[float, str], ...] = (
        (1.00, "█"), (0.875, "▉"), (0.75, "▊"), (0.625, "▋"),
        (0.5, "▌"), (0.375, "▍"), (0.25, "▎"), (0.125, "▏"),
    )

    BLUE = "\033[0;34m"
    CYAN = "\033[1;35m"
    GRAY = "\033[0;37m"
    RESET = "\033[0m"

    def __init__(
        self,
        iterable: Optional[Iterable[T]] = None,
        *,
        total: Optional[int] = None,
        comment: Optional[str] = None,
        width: int = 80,
        alpha: float = 0.2,
        update_interval: float = 0.5,
        shared_counter: Any = None,
    ) -> None:
        self.iterable = iter(iterable) if iterable is not None else None

        if total is None:
            try:
                total = len(iterable)
            except TypeError:
                raise TypeError("ProgressBar: 'total' is required if the iterable is missing or has no length.") from None
        self.total: int = max(0, int(total))

        self.comment: Optional[str] = comment
        self.width: int = max(20, int(width))
        self.alpha: float = float(alpha)
        self.update_interval: float = float(update_interval)

        self.index: int = 0  # not used if there is a shared counter
        self._shared = shared_counter

        self.start_time: float = time.time()
        self.smoothed_speed: Optional[float] = None
        self.last_bar_size: int = 0
        self.last_update_time: float = self.start_time

        # the last few pairs (index, time), used for computing the speed
        window_len = max(2, min(50, (self.total // 10) or 10))
        self._history: Deque[Tuple[int, float]] = deque(maxlen=window_len)
        self._history.append((0, self.start_time))

    def set_comment(self, text: Optional[str]) -> None:
        """Set the text beside the bar (None for no text)."""
        self.comment = None if text is None else str(text)

    def tick(self, n: int = 1) -> None:
        """Increase the progress by ``n``. The bar is redrawn at most once per ``update_interval``."""
        if self._shared is None:
            self.index += n
        elif hasattr(self._shared, "get_lock"):
            with self._shared.get_lock():
                self._shared.value += n
        else:
            self._shared.value += n

        self._update_stats()
        self._maybe_print()

    def refresh(self) -> None:
        """Redraw the bar."""
        self._update_stats()
        self._print_progress()

    def _current_index(self) -> int:
        """Return the number of finished items."""
        return self.index if self._shared is None else int(self._shared.value)

    def _progress_bar(self, percent: float) -> str:
        """Return the bar for ``percent`` in [0, 1]."""
        blocks = max(1, self.width - 45)  # leave space for the text
        full = int(percent * blocks)
        frac = percent * blocks - full
        s = "█" * full

        for cutoff, ch in self._blocks:
            if frac >= cutoff:
                s += ch
                break

        s += "·" * (blocks - len(s))
        return f"|{self.BLUE}{s}{self.RESET}|"

    def _format_time(self, seconds: float) -> str:
        """Return the time as a string, with "<1s" for short times."""
        return "<1s" if seconds < 1 else _human_time(seconds)

    def _update_stats(self) -> None:
        """Update the smoothed speed."""
        now = time.time()
        idx = self._current_index()
        self._history.append((idx, now))

        idx0, t0 = self._history[0]
        idx1, t1 = self._history[-1]
        delta_i = idx1 - idx0
        delta_t = t1 - t0

        if delta_t <= 0:
            return

        raw_speed = delta_i / delta_t
        if self.smoothed_speed is None:
            self.smoothed_speed = raw_speed
        else:
            self.smoothed_speed = self.alpha * raw_speed + (1 - self.alpha) * self.smoothed_speed

    def _maybe_print(self) -> None:
        """Redraw the bar, if enough time has passed or if the loop is finished."""
        now = time.time()
        if now - self.last_update_time >= self.update_interval or self._current_index() >= self.total:
            self._print_progress()
            self.last_update_time = now

    def _print_progress(self) -> None:
        """Draw the bar over the previous one."""
        idx = self._current_index()
        percent = 1.0 if self.total == 0 else min(1.0, idx / max(1, self.total))
        speed = self.smoothed_speed or 0.0
        eta = (self.total - idx) / speed if speed > 0 else float("inf")
        it_speed = f"{speed:.1f} it/s"

        bar_str = self._progress_bar(percent)
        pct_str = f"{percent * 100:5.1f}%"
        eta_str = f"{self.BLUE}{self._format_time(eta)}{self.RESET}"
        speed_str = f"{self.CYAN}{it_speed}{self.RESET}"
        count_str = f"{self.GRAY}{idx}/{self.total}{self.RESET}"
        comment_str = f" ({self.comment})" if self.comment else ""

        output = f"\r{bar_str} {pct_str} eta {eta_str} {speed_str}{comment_str} {count_str}"
        output += " " * max(0, self.last_bar_size - len(output))  # clear the rest of the previous bar
        self.last_bar_size = len(output)

        sys.stdout.write(output)
        sys.stdout.flush()

        if idx >= self.total:
            sys.stdout.write("\n")
            sys.stdout.flush()

    def __iter__(self) -> ProgressBar[T]:
        if self.iterable is None:
            raise TypeError("ProgressBar: no iterable provided; use tick() or pass an iterable.")
        return self

    def __next__(self) -> T:
        item = next(self.iterable)
        self.tick()
        return item


bar = ProgressBar
