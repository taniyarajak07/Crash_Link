"""Bystander Beacon. Only a confirmed incident can create invitations."""

import secrets
from time import time
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, StrictBool, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.track_b.common import (
    Demo,
    Input,
    Position,
    Radius,
    Reference,
    audit,
    confirmed,
    nearby,
    ready,
    token_hash,
)
from app.track_b.demo_db import Incident, Invitation, Supply, Volunteer

CAP = 3
OFFER_SECONDS = 300
QUIET_SECONDS = 900
ACTIVE = ("offered", "accepted", "arrived")
Skill = Literal["first_aid", "cpr", "bleeding_control"]
CHECKLIST = [
    "This is a drill. Do not travel or contact real emergency services for this alert.",
    "Check for traffic and other hazards before approaching in the scenario.",
    "Obtain consent where possible. Stay within your training.",
    "In a real emergency, contact local emergency services directly.",
]


class Preferences(Input):
    available: StrictBool
    consent: StrictBool


class Registration(Position, Preferences):
    skills: list[Skill] = Field(min_length=1, max_length=3)

    @field_validator("skills")
    @classmethod
    def unique_skills(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("List each skill only once")
        return value


class Profile(Demo):
    responder_id: str
    available: bool
    consent: bool
    training: str = "self-declared trained"


class Registered(Profile):
    responder_key: str


class Candidate(Profile):
    skills: list[Skill]
    distance_km: float


class Candidates(Demo):
    responders: list[Candidate]


class Dispatch(Input):
    radius_km: Radius = 3
    skill: Skill | None = None
    limit: int = Field(default=CAP, ge=1, le=CAP, strict=True)


class Sent(Demo):
    incident_id: str
    notified: list[str]
    total_notified: int
    cap: int = CAP


class Reply(Reference):
    action: Literal["accept", "decline", "arrived"]


class SupplyPoint(Position):
    kind: str


class Notice(Demo):
    incident_id: str
    status: str
    severity_level: str
    precision: Literal["approximate", "exact", "hidden"]
    location: Position | None
    checklist: list[str]
    supplies: list[SupplyPoint]


class Inbox(Demo):
    invitation: Notice | None


def register(db: Session, data: Registration) -> Registered:
    key = secrets.token_urlsafe(24)
    person = Volunteer(
        id="R-" + secrets.token_hex(8), token_hash=token_hash(key), **data.model_dump()
    )
    db.add(person)
    audit(db, "responder.register", person.id)
    return Registered(
        responder_id=person.id,
        available=person.available,
        consent=person.consent,
        responder_key=key,
    )


def authenticate(db: Session, responder_id: str, key: str) -> Volunteer:
    person = db.get(Volunteer, responder_id)
    if person is None or not secrets.compare_digest(person.token_hash, token_hash(key)):
        raise HTTPException(403, "Responder key required")
    return person


def change_preferences(db: Session, person: Volunteer, data: Preferences) -> Profile:
    person.available, person.consent = data.available, data.consent
    if not person.available or not person.consent:
        for invite in db.scalars(
            select(Invitation).where(
                Invitation.responder_id == person.id, Invitation.status.in_(ACTIVE)
            )
        ):
            invite.status = "withdrawn"
    audit(db, "responder.preferences", person.id)
    return Profile(responder_id=person.id, available=person.available, consent=person.consent)


def _active(invite: Invitation, incident: Incident, now: int) -> bool:
    return (
        invite.status in ACTIVE
        and ready(incident)
        and (invite.status != "offered" or now < invite.created + OFFER_SECONDS)
    )


def _rank(db, incident, radius, skill, *, expire=False):
    now = int(time())
    blocked = set()
    for invite, event in db.execute(select(Invitation, Incident).join(Incident)):
        if _active(invite, event, now):
            blocked.add(invite.responder_id)
        elif expire and invite.status in ACTIVE:
            invite.status = "expired"
        if invite.incident_id == incident.id or now < invite.created + QUIET_SECONDS:
            blocked.add(invite.responder_id)
    if expire:
        db.flush()

    ranked = []
    for km, person in nearby(db, Volunteer, incident.lat, incident.lng, radius):
        if not person.consent or not person.available or person.id in blocked:
            continue
        if skill and skill not in person.skills:
            continue
        # Each additional relevant skill offsets 100 metres, up to 200 metres.
        ranked.append((km - 0.1 * (len(person.skills) - 1), km, person))
    ranked.sort(key=lambda row: (row[0], row[1], row[2].id))
    return [
        Candidate(
            responder_id=p.id,
            skills=p.skills,
            distance_km=round(km, 3),
            available=p.available,
            consent=p.consent,
        )
        for _, km, p in ranked
    ]


def candidates(db: Session, incident_id: str, radius: float, skill: Skill | None) -> Candidates:
    event = confirmed(db, incident_id)
    audit(db, "beacon.search", event.id)
    return Candidates(responders=_rank(db, event, radius, skill))


def dispatch(db: Session, incident_id: str, data: Dispatch) -> Sent:
    event = confirmed(db, incident_id)
    previous = list(db.scalars(select(Invitation).where(Invitation.incident_id == event.id)))
    remaining = max(0, min(data.limit, CAP - len(previous)))
    ranked = _rank(db, event, data.radius_km, data.skill, expire=True)
    notified = [p.responder_id for p in ranked[:remaining]]
    for responder_id in notified:
        db.add(
            Invitation(
                incident_id=event.id,
                responder_id=responder_id,
                status="offered",
                created=int(time()),
            )
        )
    audit(db, "beacon.dispatch", event.id)
    return Sent(
        incident_id=event.id, notified=notified, total_notified=len(previous) + len(notified)
    )


def _notice(db: Session, invite: Invitation, event: Incident) -> Notice:
    points = []
    if invite.status in ("accepted", "arrived"):
        precision = "exact"
        location = Position(lat=event.lat, lng=event.lng)
        points = [
            SupplyPoint(kind=p.kind, lat=p.lat, lng=p.lng)
            for _, p in nearby(db, Supply, event.lat, event.lng, 2)
        ]
    elif invite.status == "offered":
        precision = "approximate"
        location = Position(lat=round(event.lat, 2), lng=round(event.lng, 2))
    else:
        precision, location = "hidden", None
    audit(db, f"beacon.view.{precision}", f"{event.id}/{invite.responder_id}")
    return Notice(
        incident_id=event.id,
        status=invite.status,
        severity_level=event.severity_level,
        precision=precision,
        location=location,
        checklist=CHECKLIST,
        supplies=points,
    )


def inbox(db: Session, person: Volunteer) -> Inbox:
    audit(db, "responder.inbox", person.id)
    if person.consent and person.available:
        result = db.execute(
            select(Invitation, Incident)
            .join(Incident)
            .where(Invitation.responder_id == person.id, Invitation.status.in_(ACTIVE))
        ).one_or_none()
        if result and _active(*result, int(time())):
            return Inbox(invitation=_notice(db, *result))
    return Inbox(invitation=None)


def respond(db: Session, person: Volunteer, data: Reply) -> Notice:
    event = confirmed(db, data.incident_id)
    invite = db.get(Invitation, (event.id, person.id))
    if invite is None:
        raise HTTPException(404, "No invitation for this incident")
    if not person.consent or not person.available:
        raise HTTPException(409, "Responder has opted out or paused")
    target = {"accept": "accepted", "decline": "declined", "arrived": "arrived"}[data.action]
    if invite.status != target:
        required = "accepted" if target == "arrived" else "offered"
        if invite.status != required or not _active(invite, event, int(time())):
            raise HTTPException(409, "Invalid or expired invitation transition")
        invite.status = target
        audit(db, "beacon." + target, f"{event.id}/{person.id}")
    return _notice(db, invite, event)
