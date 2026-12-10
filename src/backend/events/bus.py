"""In-process pub/sub keyed by run_id."""

import asyncio
from collections import defaultdict


class EventBus:
    def __init__(self):
        self._subs: dict[str, set[asyncio.Queue]] = defaultdict(set)

    def subscribe(self, run_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subs[run_id].add(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue):
        self._subs[run_id].discard(queue)
        if not self._subs[run_id]:
            del self._subs[run_id]

    def publish(self, run_id: str, event: dict):
        for queue in self._subs.get(run_id, ()):
            queue.put_nowait(event)


bus = EventBus()
