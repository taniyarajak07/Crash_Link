"""Run a local 15-second loop of synthetic events with python demo_ws.py."""

import asyncio
from datetime import datetime, timezone

import uvicorn

from app.main import app
from app.services.ws_manager import manager

EVENTS = [
    ("incident_created", {"severity_level": "HIGH"}),
    ("incident_status_updated", {"status": "active"}),
    ("responder_updated", {"responder_id": "R-1", "status": "en_route"}),
    ("hospital_prealerted", {"hospital_id": "H-1"}),
    ("ambulance_updated", {"unit": "AMB-12", "eta_minutes": 6}),
]


async def simulate() -> None:
    while True:
        detected_at = datetime.now(timezone.utc)
        for event, data in EVENTS:
            await manager.broadcast(
                event, incident_id="INC-1042", detected_at=detected_at, data=data
            )
            await asyncio.sleep(3)


async def main() -> None:
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000))
    publisher = asyncio.create_task(simulate())
    try:
        await server.serve()
    finally:
        publisher.cancel()
        await asyncio.gather(publisher, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
