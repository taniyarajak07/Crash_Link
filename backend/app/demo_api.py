"""Single-worker demo REST API. No dispatch, external calls or stored profiles."""

from datetime import datetime, timezone
from itertools import count
from math import asin, cos, radians, sin, sqrt
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .services.ws_manager import EventType, manager

router = APIRouter(prefix="/api", tags=["DEMO ONLY"])
LABEL = "DEMO ONLY"
_ids = count(1050)
_incidents: dict[str, dict] = {}

# Synthetic coordinates near the dashboard's Chennai demo area.
_resources = {
    "responders": [
        ("R-1", "Demo responder 1", 13.009, 80.224),
        ("R-2", "Demo responder 2", 13.038, 80.232),
    ],
    "hospitals": [
        ("H-1", "Demo hospital 1", 13.010, 80.250),
        ("H-2", "Demo hospital 2", 13.050, 80.240),
    ],
    "ambulances": [
        ("AMB-12", "AMB-12", 13.015, 80.230),
        ("AMB-03", "AMB-03", 13.042, 80.238),
    ],
}


def nearby(kind: str, lat: float, lng: float, radius_km: float = 10) -> list[dict]:
    rows = []
    for key, name, y, x in _resources[kind]:
        a = sin(radians(y - lat) / 2) ** 2 + (
            cos(radians(lat)) * cos(radians(y)) * sin(radians(x - lng) / 2) ** 2
        )
        km = 12742 * asin(sqrt(min(1, a)))
        if km <= radius_km:
            rows.append({
                "id": key, "name": name, "lat": y, "lng": x,
                "distance_km": round(km, 3), "label": LABEL,
            })
    return sorted(rows, key=lambda row: row["distance_km"])


@router.get("/{kind}/nearby")
async def list_nearby(
    kind: Literal["responders", "hospitals", "ambulances"],
    lat: float = Query(13.0067, ge=-90, le=90),
    lng: float = Query(80.2206, ge=-180, le=180),
    radius_km: float = Query(10, gt=0, le=100),
):
    return nearby(kind, lat, lng, radius_km)


class Telemetry(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    peak_g: float = Field(ge=0)
    speed_before: float = Field(ge=0)
    speed_after: float = Field(ge=0)
    possible_rollover: bool = False


class NewIncident(BaseModel):
    client_id: str = Field(default_factory=lambda: uuid4().hex, pattern=r"^[\w-]{1,64}$")
    detected_at: AwareDatetime
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    sensor_summary: Telemetry


class Update(BaseModel):
    status: Literal["active", "resolved"] | None = None
    severity_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] | None = None


def lookup(incident_id: str) -> dict:
    if incident_id not in _incidents:
        raise HTTPException(404, "Unknown demo incident")
    return _incidents[incident_id]


async def publish(event: EventType, row: dict):
    snapshot = row.copy()
    await manager.broadcast(
        event,
        incident_id=snapshot["id"],
        detected_at=datetime.fromisoformat(snapshot["detected_at"]),
        data=snapshot,
    )
    return snapshot


@router.get("/incidents")
async def list_incidents():
    return list(reversed(_incidents.values()))


@router.post("/incidents", status_code=201)
async def create_incident(body: NewIncident):
    incoming = body.model_dump(mode="json")
    incoming["detected_at"] = body.detected_at.astimezone(timezone.utc).isoformat()
    # A mobile timeout can occur after the server has already accepted the POST.
    for row in _incidents.values():
        if row["client_id"] == body.client_id:
            if any(row[key] != value for key, value in incoming.items()):
                raise HTTPException(409, "Demo retry payload changed")
            return row

    # Display categories for synthetic demos only. No clinical triage.
    level = "CRITICAL" if body.sensor_summary.possible_rollover else "HIGH"
    row = dict(
        incoming, id=f"INC-{next(_ids)}", label=LABEL,
        status="active", severity_level=level, hospital_id=None,
    )
    _incidents[row["id"]] = row
    if len(_incidents) > 200:
        del _incidents[next(iter(_incidents))]
    return await publish("incident_created", row)


@router.patch("/incidents/{incident_id}")
async def update_incident(incident_id: str, body: Update):
    row = lookup(incident_id)
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "Specify a status or severity")
    row.update(changes)
    return await publish("incident_status_updated", row)


@router.post("/incidents/{incident_id}/hospital-prealert")
async def prealert(incident_id: str):
    row = lookup(incident_id)
    hospitals = nearby("hospitals", row["lat"], row["lng"])
    if not hospitals:
        raise HTTPException(409, "No nearby demo hospital")
    if row["hospital_id"]:
        return row
    row["hospital_id"] = hospitals[0]["id"]
    return await publish("hospital_prealerted", row)
