import asyncio
import json
import unittest
from datetime import datetime, timedelta, timezone
from functools import partial
from unittest.mock import AsyncMock, patch
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect
from fastapi.testclient import TestClient

from app.main import app
from app.services.ws_manager import ConnectionManager, manager

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class IncidentStreamTests(unittest.TestCase):
    def test_delivery_and_timeline(self):
        events = [
            ("incident_created", 0),
            ("incident_status_updated", 15),
            ("responder_updated", 44),
            ("hospital_prealerted", 100),
            ("ambulance_updated", 3601),
        ]
        with (
            TestClient(app) as client,
            client.websocket_connect("/ws/incidents") as dashboard,
            client.websocket_connect("/ws/incidents?incident_id=A") as a,
            client.websocket_connect("/ws/incidents?incident_id=B") as b,
            patch("app.services.ws_manager.datetime") as clock,
        ):
            # Inbound frames must never be relayed as events.
            a.send_json({"event": "incident_created", "label": "forged"})
            for event, seconds in events:
                clock.now.return_value = NOW + timedelta(seconds=seconds)
                client.portal.call(
                    partial(
                        manager.broadcast, event, incident_id="A", detected_at=NOW,
                        data={"status": "active"},
                    )
                )
                expected = {
                    "event": event,
                    "incident_id": "A",
                    "label": "DEMO ONLY",
                    "timeline": f"T+{seconds:02d}s",
                    "elapsed_seconds": seconds,
                    "data": {"status": "active"},
                }
                self.assertEqual(dashboard.receive_json(), expected)
                self.assertEqual(a.receive_json(), expected)

            client.portal.call(
                partial(
                    manager.broadcast, "ambulance_updated",
                    incident_id="B", detected_at=NOW, to_all=True,
                )
            )
            # B's first message must be the global event, with no earlier A events.
            for socket in (dashboard, a, b):
                self.assertEqual(socket.receive_json()["incident_id"], "B")
        self.assertFalse(manager._clients)


class ConnectionManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_ids_match_text_subscriptions_in_both_directions(self):
        for key in (0, 42, UUID("7418cf44-9029-4d67-9b01-bf019571c878")):
            with self.subTest(key=key):
                pool = ConnectionManager()
                typed = AsyncMock(spec=WebSocket)
                text = AsyncMock(spec=WebSocket)
                await pool.connect(typed, key)
                await pool.connect(text, str(key))
                for value in (key, str(key), "other"):
                    await pool.broadcast(
                        "incident_created", incident_id=value, detected_at=NOW
                    )
                for socket in (typed, text):
                    ids = [
                        json.loads(call.args[0])["incident_id"]
                        for call in socket.send_text.await_args_list
                    ]
                    self.assertEqual(ids, [str(key), str(key)])

    async def test_failed_sends_do_not_interrupt_other_clients(self):
        pool = ConnectionManager()
        healthy = AsyncMock(spec=WebSocket)
        await pool.connect(healthy)
        errors = (WebSocketDisconnect(), RuntimeError(), OSError(), asyncio.TimeoutError())
        for error in errors:
            broken = AsyncMock(spec=WebSocket)
            broken.send_text.side_effect = error
            broken.close.side_effect = RuntimeError()
            await pool.connect(broken)
            await pool.broadcast("incident_created", incident_id=1, detected_at=NOW)
            self.assertNotIn(broken, pool._clients)
            pool.disconnect(broken)
        self.assertEqual(healthy.send_text.await_count, len(errors))

    async def test_disconnect_during_send(self):
        pool = ConnectionManager()
        socket = AsyncMock(spec=WebSocket)
        started = asyncio.Event()
        release = asyncio.Event()

        async def slow_send(message):
            started.set()
            await release.wait()

        socket.send_text.side_effect = slow_send
        await pool.connect(socket)
        first = asyncio.create_task(
            pool.broadcast("incident_created", incident_id="A", detected_at=NOW)
        )
        await asyncio.wait_for(started.wait(), 1)
        second = asyncio.create_task(
            pool.broadcast("responder_updated", incident_id="A", detected_at=NOW)
        )
        await asyncio.sleep(0)
        pool.disconnect(socket)
        release.set()
        await asyncio.gather(first, second)
        socket.send_text.assert_awaited_once()
        self.assertFalse(pool._clients)

    async def test_clock_skew_and_invalid_event(self):
        pool = ConnectionManager()
        socket = AsyncMock(spec=WebSocket)
        await pool.connect(socket, "1")
        with patch("app.services.ws_manager.datetime") as clock:
            clock.now.return_value = NOW - timedelta(seconds=5)
            await pool.broadcast("incident_created", incident_id=1, detected_at=NOW)
        message = json.loads(socket.send_text.await_args.args[0])
        self.assertEqual(message["timeline"], "T+00s")
        with self.assertRaises(ValueError):
            await pool.broadcast("unknown", incident_id=1, detected_at=NOW)
        socket.send_text.assert_awaited_once()
