"""Simulated vehicles, route estimates and manual, reproducible movement ticks."""

from dataclasses import dataclass, field
from itertools import pairwise
from math import ceil, isfinite
from time import time
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.track_b.common import (
    Demo,
    Id,
    Input,
    Position,
    Reference,
    audit,
    confirmed,
    distance,
    lookup,
    nearby,
)
from app.track_b.demo_db import Ambulance

ORS_URL = "https://api.heigit.org/openrouteservice/v2/directions/driving-car/geojson"
DEMO_SPEED_KMH = 30
HANDOVER_TTL_SECONDS = 15 * 60
DISPATCH_RADIUS_KM = 50
Point = tuple[float, float]


class Assignment(Reference):
    ambulance_id: Id | None = None


class Tick(Input):
    seconds: int = Field(strict=True, gt=0, le=3600)


class Vehicle(Position):
    ambulance_id: str
    distance_km: float


class Fleet(Demo):
    ambulances: list[Vehicle]


class Trip(Demo):
    ambulance_id: str
    incident_id: str
    status: Literal["en_route", "arrived"]
    eta_seconds: int
    position: Position
    route: list[Point]
    route_source: Literal["straight_line", "openrouteservice"]
    handover_pin_expired: bool = Field(
        description="DEMO ONLY. Expires on arrival or after 15 real or simulated minutes."
    )


@dataclass(frozen=True)
class OpenRouteService:
    api_key: str = field(repr=False)
    transport: httpx.BaseTransport | None = None

    def directions(self, start: Point, end: Point) -> tuple[list[Point], int]:
        # GeoJSON uses longitude first. Inside CrashLink all pairs are latitude first.
        with httpx.Client(transport=self.transport, timeout=4, trust_env=False) as client:
            response = client.post(
                ORS_URL,
                headers={"Authorization": self.api_key},
                json={"coordinates": [start[::-1], end[::-1]], "instructions": False},
            )
            response.raise_for_status()
            feature = response.json()["features"][0]
        duration = feature["properties"]["summary"]["duration"]
        geometry = feature["geometry"]
        if (
            geometry["type"] != "LineString"
            or type(duration) not in (int, float)
            or not isfinite(duration)
            or not 0 < duration < 2**63
        ):
            raise ValueError("Invalid route estimate")
        points = []
        for lng, lat, *_ in geometry["coordinates"]:
            if (
                type(lat) not in (int, float) or type(lng) not in (int, float)
                or not (-90 <= lat <= 90 and -180 <= lng <= 180)
            ):
                raise ValueError("Invalid route coordinate")
            points.append((lat, lng))
        if len(points) < 2:
            raise ValueError("Incomplete geometry")
        # Road segments can be snapped to the nearest street. Keep both exact endpoints.
        points[0], points[-1] = start, end
        return points, ceil(duration)


def estimate(start: Point, end: Point, provider: OpenRouteService | None = None):
    if provider and provider.api_key and start != end:
        try:
            path, seconds = provider.directions(start, end)
            return path, seconds, "openrouteservice"
        except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, OverflowError):
            pass
    seconds = ceil(distance(*start, *end) * 3600 / DEMO_SPEED_KMH)
    return [start, end], seconds, "straight_line"


def interpolate(route: list[Point], fraction: float) -> Point:
    if fraction <= 0:
        return route[0]
    if fraction >= 1:
        return route[-1]
    lengths = [distance(*a, *b) for a, b in pairwise(route)]
    remaining = fraction * sum(lengths)
    for (a, b), length in zip(pairwise(route), lengths, strict=True):
        if length and remaining <= length:
            t = remaining / length
            # Follow the shorter longitude interval across the antimeridian.
            delta = (b[1] - a[1] + 180) % 360 - 180
            return a[0] + (b[0] - a[0]) * t, (a[1] + delta * t + 180) % 360 - 180
        remaining -= length
    return route[-1]


def search(db: Session, lat: float, lng: float, radius: float) -> Fleet:
    audit(db, "ambulance.search", "coordinator")
    return Fleet(
        ambulances=[
            Vehicle(ambulance_id=a.id, lat=a.lat, lng=a.lng, distance_km=round(km, 3))
            for km, a in nearby(db, Ambulance, lat, lng, radius)
            if a.incident_id is None
        ]
    )


def _snapshot(unit: Ambulance) -> Trip:
    eta = unit.duration - unit.elapsed
    # The flag models expiry only. Never issue or expose a real handover credential.
    expired = (
        eta == 0
        or unit.elapsed >= HANDOVER_TTL_SECONDS
        or unit.pin_expires_at is None
        or time() >= unit.pin_expires_at
    )
    return Trip(
        ambulance_id=unit.id,
        incident_id=unit.incident_id,
        status="en_route" if eta > 0 else "arrived",
        eta_seconds=eta,
        position=Position(lat=unit.lat, lng=unit.lng),
        route=unit.route,
        route_source=unit.source,
        handover_pin_expired=expired,
    )


def assign(db: Session, data: Assignment, provider: OpenRouteService | None = None) -> Trip:
    event = confirmed(db, data.incident_id)
    existing = db.scalar(select(Ambulance).where(Ambulance.incident_id == event.id))
    if existing:
        if data.ambulance_id and data.ambulance_id != existing.id:
            raise HTTPException(409, "Incident already has an ambulance")
        audit(db, "ambulance.read", existing.id)
        return _snapshot(existing)
    if data.ambulance_id:
        unit = lookup(db, Ambulance, data.ambulance_id)
        if unit.incident_id:
            raise HTTPException(409, "Ambulance busy")
    else:
        unit = next(
            (
                a
                for _, a in nearby(db, Ambulance, event.lat, event.lng, DISPATCH_RADIUS_KM)
                if a.incident_id is None
            ),
            None,
        )
        if unit is None:
            raise HTTPException(409, f"No available ambulance within {DISPATCH_RADIUS_KM} km")

    unit.route, unit.duration, unit.source = estimate(
        (unit.lat, unit.lng),
        (event.lat, event.lng),
        provider,
    )
    unit.incident_id = event.id
    unit.elapsed = 0
    unit.pin_expires_at = time() + HANDOVER_TTL_SECONDS
    audit(db, "ambulance.assign", f"{event.id}/{unit.id}")
    return _snapshot(unit)


def tick(db: Session, ambulance_id: str, seconds: int) -> Trip:
    if type(seconds) is not int or not 1 <= seconds <= 3600:
        raise HTTPException(422, "Tick must advance 1 to 3600 whole seconds")
    unit = lookup(db, Ambulance, ambulance_id)
    if not unit.incident_id:
        raise HTTPException(409, "Assign this ambulance first")
    confirmed(db, unit.incident_id)
    unit.elapsed = min(unit.elapsed + seconds, unit.duration)
    fraction = unit.elapsed / unit.duration if unit.duration else 1
    lat, lng = interpolate(unit.route, fraction)
    if unit.elapsed == unit.duration:
        unit.lat, unit.lng = lat, lng
    else:
        unit.lat, unit.lng = round(lat, 7), round(lng, 7)
    audit(db, "ambulance.tick", unit.id)
    return _snapshot(unit)
