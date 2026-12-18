"""Fictional trauma-centre search and idempotent, local pre-alert cards."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.track_b.common import Demo, Position, audit, confirmed, lookup, nearby
from app.track_b.demo_db import Hospital, Prealert


class Facility(Position):
    hospital_id: str
    name: str
    trauma_capable: bool
    distance_km: float


class Facilities(Demo):
    hospitals: list[Facility]


class Card(Demo):
    hospital_id: str
    incident_id: str
    occurred_at: str
    severity_level: str
    location: Position
    blood_group: str | None
    status: str = "simulated"


def search(db: Session, lat: float, lng: float, radius: float, trauma_only: bool) -> Facilities:
    audit(db, "hospital.search", "coordinator")
    return Facilities(
        hospitals=[
            Facility(
                hospital_id=h.id,
                name=h.name,
                trauma_capable=h.trauma_capable,
                lat=h.lat,
                lng=h.lng,
                distance_km=round(km, 3),
            )
            for km, h in nearby(db, Hospital, lat, lng, radius)
            if h.trauma_capable or not trauma_only
        ]
    )


def prealert(db: Session, incident_id: str, hospital_id: str) -> Card:
    event = confirmed(db, incident_id)
    hospital = lookup(db, Hospital, hospital_id)
    if not hospital.trauma_capable:
        raise HTTPException(409, "Only trauma-capable hospitals can receive a demo pre-alert")
    if db.get(Prealert, (event.id, hospital.id)) is None:
        db.add(Prealert(incident_id=event.id, hospital_id=hospital.id))
        audit(db, "hospital.prealert", f"{event.id}/{hospital.id}")
    audit(db, "hospital.card", f"{event.id}/{hospital.id}")
    return Card(
        hospital_id=hospital.id,
        incident_id=event.id,
        occurred_at=event.occurred_at,
        severity_level=event.severity_level,
        location=Position(lat=event.lat, lng=event.lng),
        blood_group=event.blood_group if event.share_blood_group else None,
    )
