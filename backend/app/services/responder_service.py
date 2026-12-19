"""Bystander Beacon. Only a confirmed incident can create invitations."""

import hmac
import secrets
from itertools import product
from math import asin, atan2, cos, degrees, pi, radians, sin
from time import time
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import AliasChoices, BeforeValidator, Field, StrictBool, field_validator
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
# One private key per demo process. Every viewer gets the same displaced point.
_BLUR_KEY = secrets.token_bytes(32)


def _lower(value):
    return value.lower() if isinstance(value, str) else value


Skill = Annotated[
    Literal["first_aid", "cpr", "bleeding_control", "traffic_control"], BeforeValidator(_lower)
]
RoleTag = Literal["FIRST_AID", "CPR", "BLEEDING_CONTROL", "TRAFFIC_CONTROL"]
GOOD_SAMARITAN = (
    "Good Samaritan reminder. Helping is voluntary. Stay within your training and "
    "respect the person's privacy. This drill provides no legal assurance."
)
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
    skills: list[Skill] = Field(min_length=1, max_length=4)
    role_tags: list[RoleTag] = Field(default_factory=list, min_length=1, max_length=4)

    @field_validator("skills", "role_tags")
    @classmethod
    def unique_tags(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("List each skill or role only once")
        return value


class Profile(Demo):
    responder_id: str
    available: bool
    consent: bool
    role_tags: list[RoleTag]
    training: str = "self-declared trained"


class Registered(Profile):
    responder_key: str


class Candidate(Profile):
    skills: list[Skill]
    distance_km: float


class Candidates(Demo):
    radius_km: float
    responders: list[Candidate]


class Dispatch(Input):
    radius_km: Radius = 1
    need_more_help: StrictBool = Field(
        default=False, validation_alias=AliasChoices("need_more_help", "NEED_MORE_HELP")
    )
    skill: Skill | None = None
    preferred_role: RoleTag | None = None
    limit: int = Field(default=CAP, ge=1, le=CAP, strict=True)


class Sent(Demo):
    incident_id: str
    notified: list[str]
    assignments: dict[str, RoleTag]
    radius_km: float
    total_notified: int
    cap: int = CAP


class Reply(Reference):
    action: Annotated[Literal["accept", "decline", "arrived"], BeforeValidator(_lower)]
    scene_safety_checked: StrictBool = False


class SupplyPoint(Position):
    kind: str


class Notice(Demo):
    incident_id: str
    status: str
    role_tag: RoleTag
    scene_safety_checked: bool
    severity_level: str
    precision: Literal["approximate", "exact", "hidden"]
    location: Position | None
    checklist: list[str]
    good_samaritan_note: str = GOOD_SAMARITAN
    supplies: list[SupplyPoint]


class Inbox(Demo):
    invitation: Notice | None


def register(db: Session, data: Registration) -> Registered:
    key = secrets.token_urlsafe(24)
    roles = data.role_tags or [skill.upper() for skill in data.skills]
    person = Volunteer(
        id="R-" + secrets.token_hex(8),
        token_hash=token_hash(key),
        role_tags=roles,
        **data.model_dump(exclude={"role_tags"}),
    )
    db.add(person)
    audit(db, "responder.register", person.id)
    return Registered(
        responder_id=person.id,
        available=person.available,
        consent=person.consent,
        role_tags=person.role_tags,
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
    return Profile(
        responder_id=person.id, available=person.available,
        consent=person.consent, role_tags=person.role_tags,
    )


def _active(invite: Invitation, incident: Incident, now: int) -> bool:
    return (
        invite.status in ACTIVE
        and ready(incident)
        and (invite.status != "offered" or now < invite.created + OFFER_SECONDS)
    )


def _radius(radius: float, need_more_help: bool) -> float:
    return max(radius, 3.0) if need_more_help else radius


def _rank(
    db: Session,
    center: Position,
    incident_id: str | None,
    radius: float,
    skill: Skill | None,
    preferred_role: RoleTag | None,
    *,
    expire: bool = False,
) -> list[Candidate]:
    now = int(time())
    blocked = set()
    for invite, event in db.execute(select(Invitation, Incident).join(Incident)):
        if _active(invite, event, now):
            blocked.add(invite.responder_id)
        elif expire and invite.status in ACTIVE:
            invite.status = "expired"
        if invite.incident_id == incident_id or now < invite.created + QUIET_SECONDS:
            blocked.add(invite.responder_id)
    if expire:
        db.flush()

    ranked = []
    for km, person in nearby(db, Volunteer, center.lat, center.lng, radius):
        if not person.consent or not person.available or person.id in blocked:
            continue
        if skill and skill not in person.skills:
            continue
        # A hard skill filter can be combined with a soft preference for a role.
        matches = {s.upper() for s in person.skills}.intersection(person.role_tags)
        if preferred_role:
            credit = 0.2 if preferred_role in matches else 0.0
        else:
            credit = min(0.2, 0.1 * max(0, len(matches) - 1))
        ranked.append((km - credit, km, person))
    ranked.sort(key=lambda row: (row[0], row[1], row[2].id))
    return [
        Candidate(
            responder_id=p.id,
            skills=p.skills,
            role_tags=p.role_tags,
            distance_km=round(km, 3),
            available=p.available,
            consent=p.consent,
        )
        for _, km, p in ranked
    ]


def candidates(
    db: Session,
    incident_id: str | None = None,
    radius: float = 1,
    skill: Skill | None = None,
    *,
    lat: float | None = None,
    lng: float | None = None,
    need_more_help: bool = False,
    preferred_role: RoleTag | None = None,
) -> Candidates:
    if incident_id is not None and lat is None and lng is None:
        event = confirmed(db, incident_id)
        center = Position(lat=event.lat, lng=event.lng)
    elif incident_id is None and lat is not None and lng is not None:
        center = Position(lat=lat, lng=lng)
    else:
        raise HTTPException(422, "Provide both lat and lng or just incident_id")
    radius = _radius(radius, need_more_help)
    audit(db, "beacon.search", incident_id or "coordinates")
    return Candidates(
        radius_km=radius,
        responders=_rank(db, center, incident_id, radius, skill, preferred_role),
    )


def _split_roles(
    team: list[Candidate], covered: set[str], preferred: RoleTag | None
) -> dict[str, RoleTag]:
    # At most four choices for each of three people. Trying all 64 avoids
    # assigning a flexible volunteer the only role a teammate can cover.
    def score(roles):
        return len(covered.union(roles)), roles.count(preferred)

    choices = product(*(person.role_tags for person in team))
    roles = max(choices, key=score)
    return {p.responder_id: role for p, role in zip(team, roles, strict=True)}


def dispatch(db: Session, incident_id: str, data: Dispatch) -> Sent:
    event = confirmed(db, incident_id)
    previous = list(db.scalars(select(Invitation).where(Invitation.incident_id == event.id)))
    remaining = max(0, min(data.limit, CAP - len(previous)))
    radius = _radius(data.radius_km, data.need_more_help)
    center = Position(lat=event.lat, lng=event.lng)
    ranked = _rank(db, center, event.id, radius, data.skill, data.preferred_role, expire=True)
    covered = {i.role_tag for i in previous if i.status in ACTIVE}
    preferred = data.preferred_role or (data.skill and data.skill.upper())
    assignments = _split_roles(ranked[:remaining], covered, preferred)
    for responder_id, role in assignments.items():
        db.add(
            Invitation(
                incident_id=event.id,
                responder_id=responder_id,
                role_tag=role,
                status="offered",
                created=int(time()),
            )
        )
    audit(db, "beacon.dispatch", event.id)
    return Sent(
        incident_id=event.id, notified=list(assignments), assignments=assignments,
        radius_km=radius, total_notified=len(previous) + len(assignments),
    )


def _blur(event: Incident) -> Position:
    # A common offset prevents volunteers from averaging repeated samples.
    digest = hmac.digest(_BLUR_KEY, event.id.encode(), "sha256")
    bearing = 2 * pi * int.from_bytes(digest[:2], "big") / 65536
    arc = (175 + 50 * digest[2] / 255) / 6_371_000
    lat = radians(event.lat)
    shifted = asin(sin(lat) * cos(arc) + cos(lat) * sin(arc) * cos(bearing))
    delta = atan2(sin(bearing) * sin(arc) * cos(lat), cos(arc) - sin(lat) * sin(shifted))
    return Position(
        lat=round(degrees(shifted), 4),
        lng=round((event.lng + degrees(delta) + 180) % 360 - 180, 4),
    )


def _notice(db: Session, invite: Invitation, event: Incident) -> Notice:
    points = []
    if invite.status in ("accepted", "arrived") and invite.scene_safety_checked:
        precision = "exact"
        location = Position(lat=event.lat, lng=event.lng)
        points = [
            SupplyPoint(kind=p.kind, lat=p.lat, lng=p.lng)
            for _, p in nearby(db, Supply, event.lat, event.lng, 2)
        ]
    elif invite.status == "offered":
        precision = "approximate"
        location = _blur(event)
    else:
        precision, location = "hidden", None
    audit(db, f"beacon.view.{precision}", f"{event.id}/{invite.responder_id}")
    return Notice(
        incident_id=event.id,
        status=invite.status,
        role_tag=invite.role_tag,
        scene_safety_checked=invite.scene_safety_checked,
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
    if data.action == "accept" and data.scene_safety_checked is not True:
        raise HTTPException(422, "Accept requires scene_safety_checked=true")
    target = {"accept": "accepted", "decline": "declined", "arrived": "arrived"}[data.action]
    if invite.status != target:
        required = "accepted" if target == "arrived" else "offered"
        if invite.status != required or not _active(invite, event, int(time())):
            raise HTTPException(409, "Invalid or expired invitation transition")
        if target == "accepted":
            invite.scene_safety_checked = True
        invite.status = target
        audit(db, "beacon." + target, f"{event.id}/{person.id}")
    return _notice(db, invite, event)
