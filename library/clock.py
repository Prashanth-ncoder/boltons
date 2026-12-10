"""Clock abstraction so business rules never call ``date.today()`` directly.

Tests and the CLI ``--today`` flag use ``FixedClock``; production uses
``SystemClock``.
"""

from datetime import date


class Clock:
    def today(self) -> date:  # pragma: no cover - interface
        raise NotImplementedError


class SystemClock(Clock):
    def today(self) -> date:
        return date.today()


class FixedClock(Clock):
    def __init__(self, day: date) -> None:
        self.day = day

    def today(self) -> date:
        return self.day

    def advance(self, days: int) -> None:
        from datetime import timedelta

        self.day = self.day + timedelta(days=days)
