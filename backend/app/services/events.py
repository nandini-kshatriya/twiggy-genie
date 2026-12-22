"""In-process pub/sub used to push cart and order updates to open browser tabs (SSE).

Publishers may run in worker threads (sync DB code), so `publish` hops onto the
event loop with call_soon_threadsafe.
"""

import asyncio
import contextlib
from collections import defaultdict
from typing import Any


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[int, set[asyncio.Queue]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, user_id: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers[user_id].add(q)
        return q

    def unsubscribe(self, user_id: int, q: asyncio.Queue) -> None:
        self._subscribers[user_id].discard(q)
        if not self._subscribers[user_id]:
            self._subscribers.pop(user_id, None)

    def _deliver(self, user_id: int, event: dict[str, Any]) -> None:
        for q in list(self._subscribers.get(user_id, ())):
            if q.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()
            q.put_nowait(event)

    def publish(self, user_id: int, event_type: str, data: dict[str, Any]) -> None:
        event = {"type": event_type, "data": data}
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            self._deliver(user_id, event)
        else:
            loop.call_soon_threadsafe(self._deliver, user_id, event)


bus = EventBus()
