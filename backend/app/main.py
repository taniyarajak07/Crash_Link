from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .demo_api import router as demo_router
from .services.ws_manager import manager

app = FastAPI(title="CrashLink API", version="0.1.0")

# CrashLink integration: memory-only routes for the local demo checkout.
if settings.demo_mode:
    app.include_router(demo_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "crashlink-backend",
        "demo_mode": settings.demo_mode,
    }


@app.websocket("/ws/incidents")
async def incident_stream(
    websocket: WebSocket, incident_id: str | None = Query(default=None, min_length=1)
) -> None:
    await manager.connect(websocket, incident_id)
    try:
        # Read only to detect closure. Clients cannot publish dashboard events.
        while (await websocket.receive())["type"] != "websocket.disconnect":
            pass
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)
