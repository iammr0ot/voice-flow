from collections.abc import Callable
from dataclasses import dataclass
from itertools import count
from threading import RLock
from typing import TypeVar, cast

EventT = TypeVar("EventT")
EventHandler = Callable[[EventT], None]


@dataclass(frozen=True, slots=True)
class Subscription:
    event_type: type[object]
    token: int


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type[object], dict[int, Callable[[object], None]]] = {}
        self._tokens = count()
        self._lock = RLock()

    def subscribe(
        self, event_type: type[EventT], handler: EventHandler[EventT]
    ) -> Subscription:
        with self._lock:
            token = next(self._tokens)
            self._handlers.setdefault(event_type, {})[token] = cast(
                Callable[[object], None], handler
            )
        return Subscription(event_type=event_type, token=token)

    def unsubscribe(self, subscription: Subscription) -> bool:
        with self._lock:
            handlers = self._handlers.get(subscription.event_type)
            if handlers is None or subscription.token not in handlers:
                return False
            del handlers[subscription.token]
            if not handlers:
                del self._handlers[subscription.event_type]
            return True

    def publish(self, event: object) -> None:
        with self._lock:
            handlers = tuple(
                handler
                for event_type, subscribers in self._handlers.items()
                if isinstance(event, event_type)
                for handler in subscribers.values()
            )
        for handler in handlers:
            handler(event)
