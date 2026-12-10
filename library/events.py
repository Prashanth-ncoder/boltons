"""In-process event bus. Services publish domain events; listeners react.

Listeners run synchronously in subscription order. A listener that raises
does not stop the others: the error is collected and re-raised as
``EventDispatchError`` after every listener has run, so one broken
integration cannot hide events from the rest.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List


@dataclass(frozen=True)
class Event:
    """A domain event. ``name`` is dotted, for example ``loan.borrowed``."""

    name: str
    occurred_on: str
    data: Dict[str, Any] = field(default_factory=dict)


BOOK_ADDED = "book.added"
MEMBER_ADDED = "member.added"
LOAN_BORROWED = "loan.borrowed"
LOAN_RETURNED = "loan.returned"
FINE_PAID = "fine.paid"

Listener = Callable[[Event], None]


class EventDispatchError(Exception):
    def __init__(self, errors: List[BaseException]) -> None:
        super().__init__("%d event listener(s) failed" % len(errors))
        self.errors = errors


class EventBus:
    def __init__(self) -> None:
        self._listeners: Dict[str, List[Listener]] = {}
        self.history: List[Event] = []

    def subscribe(self, name: str, listener: Listener) -> None:
        """Listen to one event name, or ``"*"`` for every event."""
        self._listeners.setdefault(name, []).append(listener)

    def publish(self, event: Event) -> None:
        self.history.append(event)
        errors: List[BaseException] = []
        for listener in self._listeners.get(event.name, []) + self._listeners.get("*", []):
            try:
                listener(event)
            except Exception as exc:  # noqa: BLE001 - collected and re-raised
                errors.append(exc)
        if errors:
            raise EventDispatchError(errors)
