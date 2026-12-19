"""Start the local Track B demo with python -m uvicorn app.track_b_demo:app."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from .config import settings
from .services.ambulance_service import OpenRouteService
from .track_b.api import router
from .track_b.demo_db import new_engine
from .utils.seed_demo import seed_demo


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = new_engine()
    try:
        app.state.db_lock = asyncio.Lock()
        app.state.sessions = sessionmaker(engine)
        with app.state.sessions.begin() as db:
            seed_demo(db, sms_to=app.state.sms_to)
        yield
    finally:
        engine.dispose()


def create_app(*, sms_to: str = "", ors_api_key: str = "") -> FastAPI:
    demo = FastAPI(
        title="CrashLink | Track B | DEMO ONLY",
        description=(
            "Demo incidents. Configured routing sends coordinates to OpenRouteService. "
            "Configuring a test contact and Twilio enables real SMS."
        ),
        lifespan=lifespan,
    )
    demo.state.sms_to = sms_to
    key = ors_api_key.strip()
    demo.state.routing_provider = OpenRouteService(key) if key else None
    demo.include_router(router)
    return demo


app = create_app(sms_to=settings.demo_sms_to, ors_api_key=settings.ors_api_key)
