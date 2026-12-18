"""Standalone, offline Track B app. Start with python -m uvicorn app.track_b_demo:app."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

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
            seed_demo(db)
        yield
    finally:
        engine.dispose()


def create_app() -> FastAPI:
    demo = FastAPI(
        title="CrashLink | Track B | DEMO ONLY",
        description="Synthetic fixtures only. No live dispatch, medical triage or external messaging.",
        lifespan=lifespan,
    )
    demo.include_router(router)
    return demo


app = create_app()
