"""Send the scene again once the DJ software has started (Qt-free).

The maintainer's set of 2026-12-31 showed why: the controllers were switched on at 22:23-22:25 and got their
sync sets then, but Serato DJ Pro was opened only at 22:54. When it starts, Serato sets up the controllers it
supports natively itself (the XDJ-XZ, the DDJ-XP2), so what the scene had set was gone. Now the app watches for
the DJ software to start and sends the scene again a little later, twice (once Serato has finished its own setup).

`SoftwareStartWatch.feed(running, now)` is called on every plug-in poll (`running` is None between two process
checks); it returns True when a send is due. Software already open when the app starts is never a "start".
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

FIRST_RESEND_S = 15.0  # after the software was first seen running
SECOND_RESEND_S = 45.0  # once more, after its own setup of the controllers
CHECK_EVERY_S = 6.0  # how often the process list is read (a `ps` call)


@dataclass
class SoftwareStartWatch:
    delays: tuple[float, ...] = field(default_factory=lambda: (FIRST_RESEND_S, SECOND_RESEND_S))
    check_every: float = field(default_factory=lambda: CHECK_EVERY_S)
    running: bool | None = None  # None until the first check
    started_at: float | None = None
    sent: int = 0
    _last_check: float = field(default=-math.inf, repr=False)

    def check_due(self, now: float) -> bool:
        """Whether it's time to read the process list again."""
        if now - self._last_check < self.check_every:
            return False
        self._last_check = now
        return True

    def feed(self, running: bool | None, now: float) -> bool:
        """`running`: what the process list says now, or None when it wasn't read this time."""
        if running is not None:
            if self.running is None:
                self.running = running  # already open (or not) when the app started: not a start
                return False
            if running and not self.running:
                self.started_at, self.sent = now, 0
            elif not running:
                self.started_at = None
            self.running = running
        if self.started_at is None or self.sent >= len(self.delays):
            return False
        if now - self.started_at >= self.delays[self.sent]:
            self.sent += 1
            return True
        return False


__all__ = ["CHECK_EVERY_S", "FIRST_RESEND_S", "SECOND_RESEND_S", "SoftwareStartWatch"]
