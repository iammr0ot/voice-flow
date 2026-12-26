from dataclasses import dataclass

from voiceflow.core.events import EventBus


@dataclass(frozen=True)
class DictationStarted:
    session_id: str


def test_event_bus_delivers_matching_events() -> None:
    bus = EventBus()
    received: list[DictationStarted] = []
    bus.subscribe(DictationStarted, received.append)

    event = DictationStarted(session_id="session-1")
    bus.publish(event)

    assert received == [event]


def test_event_bus_unsubscribe_stops_delivery() -> None:
    bus = EventBus()
    received: list[DictationStarted] = []
    subscription = bus.subscribe(DictationStarted, received.append)

    assert bus.unsubscribe(subscription) is True
    assert bus.unsubscribe(subscription) is False
    bus.publish(DictationStarted(session_id="session-1"))

    assert received == []
