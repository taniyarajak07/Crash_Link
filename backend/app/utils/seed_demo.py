"""Seed fictional Track B fixtures. Run with python -m app.utils.seed_demo --help."""

import argparse
import os
from datetime import datetime, timezone
from math import atan2, cos, degrees, hypot, radians, sin
from time import time

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.services.severity_engine import Signals, assess
from app.track_b.common import Position, token_hash
from app.track_b.demo_db import (
    Ambulance,
    Hospital,
    Incident,
    Located,
    Supply,
    Volunteer,
    new_engine,
)

ORIGIN = Position(lat=13.0067, lng=80.2206)
LABEL = "DEMO ONLY"
MODELS = (Incident, Volunteer, Supply, Hospital, Ambulance)


def demo_center(lat: float | None = None, lng: float | None = None) -> Position:
    """Explicit arguments override the process environment, then Chennai defaults."""
    return Position(
        lat=lat if lat is not None else os.getenv("DEMO_LAT", ORIGIN.lat),
        lng=lng if lng is not None else os.getenv("DEMO_LNG", ORIGIN.lng),
    )


def _relocate(lat: float, lng: float, center: Position) -> tuple[float, float]:
    """Rotate the original layout on a sphere to preserve distances at any latitude."""
    if (lat, lng) == (ORIGIN.lat, ORIGIN.lng):
        return center.lat, center.lng
    phi, delta = radians(lat), radians(lng - ORIGIN.lng)
    # Rotate around the equatorial east axis, then restore the new central meridian.
    angle = radians(center.lat - ORIGIN.lat)
    x, y, z = cos(phi) * cos(delta), cos(phi) * sin(delta), sin(phi)
    x, z = x * cos(angle) - z * sin(angle), x * sin(angle) + z * cos(angle)
    new_lat = degrees(atan2(z, hypot(x, y)))
    new_lng = (center.lng + degrees(atan2(y, x)) + 180) % 360 - 180
    return round(new_lat, 7), round(new_lng, 7)


def seed_demo(
    db: Session, *, lat: float | None = None, lng: float | None = None, sms_to: str = ""
) -> int:
    """Insert missing IDs only. The caller owns the transaction and existing state."""
    url = db.get_bind().engine.url
    if url.get_backend_name() != "sqlite" or url.database not in (None, "", ":memory:"):
        raise ValueError("Track B seeding is restricted to disposable in-memory SQLite")
    center = demo_center(lat, lng)
    inserted = 0

    def add(record: Located) -> None:
        nonlocal inserted
        existing = db.get(type(record), record.id)
        if existing is not None:
            # Demo IDs are reserved for fixtures. Reassert the marker on a
            # rerun, but preserve any existing coordinates or state.
            existing.demo = LABEL
            if isinstance(existing, Incident):
                existing.contacts = [
                    {**contact, "demo": LABEL} for contact in existing.contacts
                ]
            return
        record.lat, record.lng = _relocate(record.lat, record.lng, center)
        record.demo = LABEL
        db.add(record)
        inserted += 1

    # The default layout matches the dashboard. Only the active incidents can dispatch.
    detected = int(time()) - 15
    occurred = datetime.fromtimestamp(detected, timezone.utc).isoformat()
    hints = {
        "INC-1042": ["Bystander reports forearm pain (unverified)."],
        "INC-1039": ["Bystander reports a scraped knee (unverified)."],
    }
    for ident, y, x, g, drop, status, share in [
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
        end = detected + 15
        if status == "countdown":
            end = int(time()) + 15
        contacts = [
            {"id": "C1", "to": "+12025550101", "consent": True, "mock_only": True},
            {"id": "C2", "to": "+12025550102", "consent": True, "mock_only": True},
            {"id": "C3", "to": "+12025550103", "consent": False, "mock_only": True},
        ]
        if sms_to and ident == "INC-1042":
            contacts = [{"id": "TEST", "to": sms_to, "consent": True}]
        for contact in contacts:
            contact["demo"] = LABEL
        add(
            Incident(
                id=ident,
                lat=y,
                lng=x,
                status=status,
                occurred_at=occurred,
                severity_level=assessment.severity_level,
                injury_hints=hints.get(ident, []),
                countdown_ends=end,
                blood_group="O+",
                share_blood_group=share,
                contacts=contacts,
            )
        )

    for ident, y, x, skills, consent in [
        ("R1", 13.009, 80.224, ["first_aid", "cpr"], True),
        ("R2", 13.010, 80.222, ["bleeding_control"], True),
        ("R3", 13.012, 80.217, ["first_aid"], True),
        ("R4", 13.017, 80.223, ["cpr", "traffic_control"], True),
        # Closest to the incident but excluded from searches and dispatch by consent.
        ("R5", 13.007, 80.221, ["first_aid", "bleeding_control"], False),
    ]:
        add(
            Volunteer(
                id=ident,
                lat=y,
                lng=x,
                skills=skills,
                role_tags=[skill.upper() for skill in skills],
                consent=consent,
                available=True,
                token_hash=token_hash(f"demo-{ident}"),
            )
        )

    for ident, kind, y, x in [
        ("S1", "AED", 13.008, 80.221),
        ("S2", "first_aid_kit", 13.006, 80.219),
        ("S3", "AED", 12.902, 80.228),
        ("S4", "first_aid_kit", 12.903, 80.227),
    ]:
        add(Supply(id=ident, kind=kind, lat=y, lng=x))

    for ident, name, y, x, trauma, capabilities in [
        (
            "H1", "Demo Guindy Trauma Centre", 13.010, 80.225, True,
            ["TRAUMA_LEVEL_1", "CT_SCAN", "BLOOD_BANK"],
        ),
        ("H2", "Demo South Clinic", 13.008, 80.222, False, ["CT_SCAN"]),
        ("H3", "Demo OMR Trauma Centre", 12.905, 80.229, True, ["BLOOD_BANK"]),
    ]:
        add(
            Hospital(
                id=ident, name=name, lat=y, lng=x,
                trauma_capable=trauma, capabilities=capabilities,
            )
        )

    for ident, y, x in [("AMB-12", 13.015, 80.230), ("AMB-07", 12.915, 80.235)]:
        add(Ambulance(id=ident, lat=y, lng=x))
    db.flush()
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview DEMO ONLY fixtures in memory.")
    parser.add_argument("--lat", type=float, help="Latitude, default DEMO_LAT or 13.0067")
    parser.add_argument("--lng", type=float, help="Longitude, default DEMO_LNG or 80.2206")
    args = parser.parse_args()
    try:
        center = demo_center(args.lat, args.lng)
    except ValidationError as exc:
        parser.error(str(exc))
    engine = new_engine()
    try:
        with Session(engine) as db, db.begin():
            inserted = seed_demo(db, lat=center.lat, lng=center.lng)
            print(f"{LABEL} | {center.lat}, {center.lng} | {inserted} inserted")
            for model in MODELS:
                print(model.__name__, db.scalar(select(func.count()).select_from(model)))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
