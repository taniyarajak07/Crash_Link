"""Deterministic, fictional Chennai examples. Run with python -m app.utils.seed_demo."""

from datetime import datetime
from time import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.services.severity_engine import Signals, assess
from app.track_b.common import token_hash
from app.track_b.demo_db import (
    Ambulance,
    Hospital,
    Incident,
    Supply,
    Volunteer,
    new_engine,
)


def seed_demo(db: Session):
    if db.get_bind().dialect.name != "sqlite" or db.get_bind().url.database:
        raise ValueError("Track B seeding is restricted to disposable in-memory SQLite")

    def add(record):
        if db.get(type(record), record.id) is None:
            db.add(record)

    # The two active incident locations correspond to the dashboard fixtures.
    occurred = "2025-01-01T11:30:00+05:30"
    for ident, lat, lng, g, drop, status, share in [
        ("INC-1042", 13.0067, 80.2206, 5.2, 60, "active", True),
        ("INC-1039", 12.9010, 80.2279, 4.1, 38, "active", False),
        ("INC-WAIT", 13.0067, 80.2206, 4, 30, "countdown", False),
        ("INC-CANCEL", 13.0067, 80.2206, 4, 30, "cancelled", False),
    ]:
        assessment = assess(
            Signals(
                impact_g=g,
                speed_drop_kmh=drop,
                rollover=False,
                local_hour=11,
                vulnerable_road_user=False,
            )
        )
        end = int(datetime.fromisoformat(occurred).timestamp()) + 15
        if status == "countdown":
            end = int(time()) + 15
        add(
            Incident(
                id=ident,
                lat=lat,
                lng=lng,
                status=status,
                occurred_at=occurred,
                severity_level=assessment.severity_level,
                countdown_ends=end,
                blood_group="O+",
                share_blood_group=share,
                contacts=[
                    {"id": "C1", "to": "+12025550101", "consent": True},
                    {"id": "C2", "to": "+12025550102", "consent": True},
                    {"id": "C3", "to": "+12025550103", "consent": False},
                ],
            )
        )

    for ident, lat, lng, skills in [
        ("R1", 13.009, 80.224, ["first_aid", "cpr"]),
        ("R2", 13.010, 80.222, ["bleeding_control"]),
        ("R3", 13.012, 80.217, ["first_aid"]),
        ("R4", 13.017, 80.223, ["cpr"]),
        ("R5", 12.905, 80.230, ["first_aid", "bleeding_control"]),
    ]:
        add(
            Volunteer(
                id=ident,
                lat=lat,
                lng=lng,
                skills=skills,
                consent=True,
                available=True,
                token_hash=token_hash(f"demo-{ident}"),
            )
        )

    for ident, kind, lat, lng in [
        ("S1", "AED", 13.008, 80.221),
        ("S2", "first_aid_kit", 13.006, 80.219),
        ("S3", "AED", 12.902, 80.228),
        ("S4", "first_aid_kit", 12.903, 80.227),
    ]:
        add(Supply(id=ident, kind=kind, lat=lat, lng=lng))

    for ident, name, lat, lng, trauma in [
        ("H1", "Demo Guindy Trauma Centre", 13.010, 80.225, True),
        ("H2", "Demo South Clinic", 13.008, 80.222, False),
        ("H3", "Demo OMR Trauma Centre", 12.905, 80.229, True),
    ]:
        add(Hospital(id=ident, name=name, lat=lat, lng=lng, trauma_capable=trauma))

    for ident, lat, lng in [("AMB-12", 13.015, 80.230), ("AMB-07", 12.915, 80.235)]:
        add(Ambulance(id=ident, lat=lat, lng=lng))
    db.flush()


if __name__ == "__main__":
    engine = new_engine()
    with Session(engine) as session, session.begin():
        seed_demo(session)
        print("DEMO ONLY | Disposable fixtures")
        for model in (Incident, Volunteer, Supply, Hospital, Ambulance):
            print(model.__name__, session.scalar(select(func.count()).select_from(model)))
    engine.dispose()
