from __future__ import annotations

import asyncio
import json
from typing import Any

MAX_EVENT_QUEUE_SIZE = 100

_subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = {}


def subscribe_assignment_events(assignment_id: str) -> asyncio.Queue[dict[str, Any]]:
    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=MAX_EVENT_QUEUE_SIZE)
    _subscribers.setdefault(assignment_id, set()).add(queue)
    return queue


def unsubscribe_assignment_events(
    assignment_id: str,
    queue: asyncio.Queue[dict[str, Any]],
) -> None:
    subscribers = _subscribers.get(assignment_id)
    if subscribers is None:
        return

    subscribers.discard(queue)
    if not subscribers:
        _subscribers.pop(assignment_id, None)


def publish_assignment_event(assignment_id: str, payload: dict[str, Any]) -> None:
    event = {"assignment_id": assignment_id, **payload}
    for queue in list(_subscribers.get(assignment_id, ())):
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            pass


def format_sse(event: str, payload: dict[str, Any]) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"event: {event}\nretry: 30000\ndata: {data}\n\n"
