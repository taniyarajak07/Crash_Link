"""Shared input constraints, distance calculations and demo incident gate."""

from hashlib import sha256
from math import asin, cos, radians, sin, sqrt
from time import time
from typing import Annotated, Literal, TypeVar

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .demo_db import Audit, Incident, Located

Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Radius = Annotated[float, Field(gt=0, le=50, allow_inf_nan=False)]
Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Position(Input):
    lat: Latitude
    lng: Longitude


class Reference(Input):
    incident_id: Id


class Demo(BaseModel):
    demo: Literal["DEMO ONLY"] = "DEMO ONLY"


def token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def audit(db: Session, action: str, subject: str):
    db.add(Audit(timestamp=int(time()), action=action, subject=subject))


T = TypeVar("T", bound=Located)


def lookup(db: Session, model: type[T], key: str) -> T:
    item = db.get(model, key)
    if item is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return item


def ready(incident: Incident) -> bool:
    return incident.status == "active" and incident.countdown_ends <= time()


def confirmed(db: Session, incident_id: str) -> Incident:
    incident = lookup(db, Incident, incident_id)
    if not ready(incident):
        raise HTTPException(409, "An active incident with a completed countdown is required")
    return incident


def distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometres."""
    h = (
        sin(radians(lat2 - lat1) / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lng2 - lng1) / 2) ** 2
    )
    return 12742 * asin(sqrt(min(1, max(0, h))))


def nearby(db: Session, model: type[T], lat: float, lng: float, radius: float):
    # Small fixtures. A spatial index belongs in the shared database adapter.
    rows = [(distance(lat, lng, obj.lat, obj.lng), obj) for obj in db.scalars(select(model))]
    return sorted(
        ((km, item) for km, item in rows if km <= radius), key=lambda row: (row[0], row[1].id)
    )
