"""In-process, server-published events for the CrashLink demo dashboard."""

import asyncio
import json
from contextlib import suppress
from datetime import datetime, timezone
from typing import Literal, get_args
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import JsonValue

IncidentId = str | int | UUID
EventType = Literal[
    "incident_created",
    "incident_status_updated",
    "responder_updated",
    "hospital_prealerted",
    "ambulance_updated",
]
SEND_TIMEOUT = 3.0
SOCKET_ERRORS = (WebSocketDisconnect, OSError, RuntimeError, asyncio.TimeoutError)


class ConnectionManager:
    def __init__(self) -> None:
        self._clients: dict[WebSocket, tuple[str | None, asyncio.Lock]] = {}

    async def connect(self, socket: WebSocket, incident_id: IncidentId | None = None) -> None:
        # Query parameters arrive as text, while database IDs may be integers or UUIDs.
        key = None if incident_id is None else str(incident_id)
        await socket.accept()
        self._clients[socket] = (key, asyncio.Lock())

    def disconnect(self, socket: WebSocket) -> None:
        self._clients.pop(socket, None)

    async def broadcast(
        self,
        event: EventType,
        *,
        incident_id: IncidentId,
        detected_at: datetime,
        data: dict[str, JsonValue] | None = None,
        to_all: bool = False,
    ) -> None:
        """Publish after commit to matching and unfiltered sockets, or all with to_all."""
        if event not in get_args(EventType):
            raise ValueError(f"Unsupported incident event: {event}")

        # Naive database timestamps are assumed to be UTC.
        if detected_at.tzinfo is None:
            detected_at = detected_at.replace(tzinfo=timezone.utc)
        elapsed = datetime.now(timezone.utc) - detected_at
        seconds = max(0, int(elapsed.total_seconds()))
        key = str(incident_id)
        message = json.dumps(
            {
                "event": event,
                "incident_id": key,
                "label": "DEMO ONLY",
                "timeline": f"T+{seconds:02d}s",
                "elapsed_seconds": seconds,
                "data": data if data is not None else {},
            },
            allow_nan=False,
        )

        # Snapshot recipients before yielding. A disconnect can occur during any send.
        sends = [
            self._send(socket, lock, message)
            for socket, (subscription, lock) in self._clients.items()
            if to_all or subscription is None or subscription == key
        ]
        await asyncio.gather(*sends)

    async def _send(self, socket: WebSocket, lock: asyncio.Lock, message: str) -> None:
        async with lock:
            if socket not in self._clients:
                return
            try:
                await asyncio.wait_for(socket.send_text(message), SEND_TIMEOUT)
            except SOCKET_ERRORS:
                self.disconnect(socket)
                with suppress(*SOCKET_ERRORS):
                    await asyncio.wait_for(socket.close(code=1011), SEND_TIMEOUT)


manager = ConnectionManager()
