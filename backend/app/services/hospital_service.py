"""Local hospital search and simulated pre-alerts. No external messaging."""

from datetime import datetime
from time import time
from typing import Annotated, Literal

from fastapi import HTTPException, Query
from pydantic import BaseModel, Field, computed_field
from sqlalchemy.orm import Session

from app.services.severity_engine import Level
from app.track_b.common import Demo, Position, audit, confirmed, lookup, nearby
from app.track_b.demo_db import Hospital, Prealert

Capability = Literal["TRAUMA_LEVEL_1", "CT_SCAN", "BLOOD_BANK"]
CapabilityFilter = Annotated[
    list[Capability] | None,
    Query(description="Repeat required_capability to require every listed capability."),
]


class Facility(Position):
    hospital_id: str
    name: str
    trauma_capable: bool
    capabilities: list[Capability]
    distance_km: float


class Facilities(Demo):
    hospitals: list[Facility]


class ReadinessItem(BaseModel):
    task: str
    ready: bool = False


class Card(Demo):
    hospital_id: str
    incident_id: str
    occurred_at: str
    severity_level: Level
    elapsed_seconds: int = Field(ge=0)
    location: Position
    blood_group: str | None
    injury_hints: list[str]
    readiness_checklist: list[ReadinessItem]
    status: Literal["simulated"] = "simulated"

    @computed_field
    @property
    def timeline(self) -> str:
        return f"T+{self.elapsed_seconds:02d}s"


def search(
    db: Session,
    lat: float,
    lng: float,
    radius: float,
    trauma_only: bool | None = None,
    *,
    required_capability: Capability | list[Capability] | None = None,
) -> Facilities:
    if isinstance(required_capability, str):
        required_capability = [required_capability]
    required = set(required_capability or ())
    # Preserve the original trauma-only default for searches without a capability.
    if trauma_only is None:
        trauma_only = not required
    audit(db, "hospital.search", "coordinator")
    # nearby() sorts by unrounded great-circle distance, then by hospital ID.
    return Facilities(
        hospitals=[
            Facility(
                hospital_id=h.id,
                name=h.name,
                trauma_capable=h.trauma_capable,
                capabilities=h.capabilities,
                lat=h.lat,
                lng=h.lng,
                distance_km=round(km, 3),
            )
            for km, h in nearby(db, Hospital, lat, lng, radius)
            if (h.trauma_capable or not trauma_only) and required.issubset(h.capabilities)
        ]
    )


def _elapsed(occurred_at: str) -> int:
    try:
        detected = datetime.fromisoformat(occurred_at)
        if detected.tzinfo is None:
            raise ValueError("Missing time zone")
        return max(0, int(time() - detected.timestamp()))
    except (ValueError, OverflowError, OSError) as exc:
        raise HTTPException(409, "Incident requires a valid detection time with offset") from exc


def _checklist(hospital: Hospital) -> list[ReadinessItem]:
    tasks = [
        "Confirm the receiving team and handover location.",
        "Confirm the estimated arrival time with the transport team.",
        "Review reported injuries and flag missing details for handover.",
    ]
    if "CT_SCAN" in hospital.capabilities:
        tasks.append("Verify current CT scanner availability.")
    if "BLOOD_BANK" in hospital.capabilities:
        tasks.append("Verify blood bank contact and availability.")
    return [ReadinessItem(task=task) for task in tasks]


def prealert(db: Session, incident_id: str, hospital_id: str) -> Card:
    event = confirmed(db, incident_id)
    hospital = lookup(db, Hospital, hospital_id)
    if not hospital.trauma_capable:
        raise HTTPException(409, "Only trauma-capable hospitals can receive a demo pre-alert")
    # The Track B session lock serializes this check and insert through commit.
    record = db.get(Prealert, (event.id, hospital.id))
    if record is None:
        record = Prealert(
            incident_id=event.id,
            hospital_id=hospital.id,
            elapsed_seconds=_elapsed(event.occurred_at),
        )
        db.add(record)
        audit(db, "hospital.prealert", f"{event.id}/{hospital.id}")
    audit(db, "hospital.card", f"{event.id}/{hospital.id}")
    # Preserve the first pre-alert time, but recheck sharing consent on every read.
    return Card(
        hospital_id=hospital.id,
        incident_id=event.id,
        occurred_at=event.occurred_at,
        severity_level=event.severity_level,
        elapsed_seconds=record.elapsed_seconds,
        location=Position(lat=event.lat, lng=event.lng),
        blood_group=event.blood_group if event.share_blood_group else None,
        injury_hints=event.injury_hints,
        readiness_checklist=_checklist(hospital),
    )
