"""Read files on a background thread, so a slow disk never freezes the window.

`BackgroundReads(items, read)` calls `read(item)` for each item on its own thread and puts
`(item, result)` in `results`; the window takes them a few at a time and stores them in the
database itself (the SQLite connection stays on the window's thread). Qt-free."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable, Iterable


class BackgroundReads[Item, Result]:
    def __init__(self, items: Iterable[Item], read: Callable[[Item], Result]) -> None:
        self._items = list(items)
        self._read = read
        self.total = len(self._items)
        self.results: queue.SimpleQueue[tuple[Item, Result]] = queue.SimpleQueue()
        self._stop = threading.Event()
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, name="background-reads", daemon=True)

    def start(self) -> BackgroundReads[Item, Result]:
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    @property
    def finished(self) -> bool:
        """Every result read and taken (or stopped)."""
        return self._done.is_set() and self.results.empty()

    def next_result(self, timeout: float = 0.005) -> tuple[Item, Result] | None:
        """The next result, waiting at most `timeout` seconds; None when there is none yet."""
        try:
            return self.results.get(timeout=timeout)
        except queue.Empty:
            return None

    def _run(self) -> None:
        try:
            for item in self._items:
                if self._stop.is_set():
                    return
                self.results.put((item, self._read(item)))
        finally:
            self._done.set()
