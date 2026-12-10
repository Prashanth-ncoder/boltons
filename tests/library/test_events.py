import pytest

from library.events import Event, EventBus, EventDispatchError


def test_subscribers_and_wildcard():
    bus = EventBus()
    seen = []
    bus.subscribe("loan.borrowed", lambda e: seen.append(("one", e.name)))
    bus.subscribe("*", lambda e: seen.append(("all", e.name)))
    bus.publish(Event("loan.borrowed", "2026-12-10"))
    bus.publish(Event("fine.paid", "2026-12-10"))
    assert seen == [("one", "loan.borrowed"), ("all", "loan.borrowed"), ("all", "fine.paid")]
    assert len(bus.history) == 2


def test_failing_listener_does_not_stop_others():
    bus = EventBus()
    seen = []

    def boom(event):
        raise RuntimeError("down")

    bus.subscribe("x", boom)
    bus.subscribe("x", lambda e: seen.append(e.name))
    with pytest.raises(EventDispatchError) as info:
        bus.publish(Event("x", "2026-12-10"))
    assert seen == ["x"]
    assert len(info.value.errors) == 1
