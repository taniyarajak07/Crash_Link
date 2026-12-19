"""Track B routes. All role keys here are local fixtures, not production auth."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.services import alert_service as sms
from app.services import ambulance_service as ambulance
from app.services import hospital_service as hospital
from app.services import responder_service as beacon
from app.services.severity_engine import Assessment, Signals, assess

from .common import Demo, Id, Latitude, Longitude, Radius, Reference
from .demo_db import Volunteer


async def session(request: Request):
    # One process, one SQLite connection. Keep check-and-write atomic, including retries.
    async with request.app.state.db_lock:
        with request.app.state.sessions.begin() as db:
            yield db


DB = Annotated[Session, Depends(session)]
Key = Annotated[str, Header(alias="X-Demo-Key")]


def coordinator(key: Key):
    if key != "demo-coordinator":
        raise HTTPException(403, "Coordinator key required")


def volunteer(db: DB, responder_id: Id, key: Key) -> Volunteer:
    return beacon.authenticate(db, responder_id, key)


Person = Annotated[Volunteer, Depends(volunteer)]
router = APIRouter(prefix="/api")
ops = APIRouter(dependencies=[Depends(coordinator)])


class DemoScore(Demo, Assessment):
    pass


@router.post("/severity", tags=["Severity"])
def score(data: Signals) -> DemoScore:
    return DemoScore(**assess(data).model_dump())


@router.post("/responders", status_code=201, tags=["Beacon"])
def register(db: DB, data: beacon.Registration) -> beacon.Registered:
    return beacon.register(db, data)


@ops.get("/responders/nearby", tags=["Beacon"])
def nearby_responders(
    db: DB,
    lat: Latitude | None = None,
    lng: Longitude | None = None,
    radius_km: Radius = 1,
    need_more_help: bool = False,
    skill: beacon.Skill | None = None,
    preferred_role: beacon.RoleTag | None = None,
    incident_id: Id | None = None,
) -> beacon.Candidates:
    return beacon.candidates(
        db, incident_id, radius_km, skill, lat=lat, lng=lng,
        need_more_help=need_more_help, preferred_role=preferred_role,
    )


@ops.post("/incidents/{incident_id}/beacon", tags=["Beacon"])
def notify(db: DB, incident_id: Id, data: beacon.Dispatch) -> beacon.Sent:
    return beacon.dispatch(db, incident_id, data)


@router.patch("/responders/{responder_id}", tags=["Beacon"])
def preferences(db: DB, person: Person, data: beacon.Preferences) -> beacon.Profile:
    return beacon.change_preferences(db, person, data)


@router.get("/responders/{responder_id}/inbox", tags=["Beacon"])
def inbox(db: DB, person: Person) -> beacon.Inbox:
    return beacon.inbox(db, person)


@router.post("/responders/{responder_id}/respond", tags=["Beacon"])
def reply(db: DB, person: Person, data: beacon.Reply) -> beacon.Notice:
    return beacon.respond(db, person, data)


@ops.post("/incidents/{incident_id}/alerts", tags=["SMS"])
def send_alerts(
    db: DB, incident_id: Id, data: sms.SendAlerts = Body(default_factory=sms.SendAlerts)
) -> sms.Outbox:
    return sms.send(db, incident_id, mode=data.mode)


@ops.get("/incidents/{incident_id}/alerts", tags=["SMS"])
def get_alerts(db: DB, incident_id: Id) -> sms.Outbox:
    return sms.history(db, incident_id)


@ops.get("/hospitals/nearby", tags=["Hospitals"])
def nearby_hospitals(
    db: DB,
    lat: Latitude,
    lng: Longitude,
    radius_km: Radius = 10,
    required_capability: hospital.CapabilityFilter = None,
    trauma_only: bool | None = None,
) -> hospital.Facilities:
    return hospital.search(
        db, lat, lng, radius_km, trauma_only, required_capability=required_capability
    )


@ops.post("/hospitals/{hospital_id}/prealert", tags=["Hospitals"])
def prealert(db: DB, hospital_id: Id, data: Reference) -> hospital.Card:
    return hospital.prealert(db, data.incident_id, hospital_id)


@ops.get("/ambulances/nearby", tags=["Ambulances"])
def nearby_ambulances(
    db: DB, lat: Latitude, lng: Longitude, radius_km: Radius = 10
) -> ambulance.Fleet:
    return ambulance.search(db, lat, lng, radius_km)


@ops.post("/ambulances/assign", tags=["Ambulances"])
def assign(request: Request, db: DB, data: ambulance.Assignment) -> ambulance.Trip:
    """Assign the nearest available demo unit unless a specific unit is requested."""
    return ambulance.assign(db, data, provider=request.app.state.routing_provider)


@ops.post("/ambulances/{ambulance_id}/tick", tags=["Ambulances"])
def tick(db: DB, ambulance_id: Id, data: ambulance.Tick) -> ambulance.Trip:
    """Advance the stored simulation by 1 to 3600 seconds without rerouting."""
    return ambulance.tick(db, ambulance_id, data.seconds)


router.include_router(ops)
