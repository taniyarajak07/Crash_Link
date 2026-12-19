"""Disposable Track B fixtures. Never import the shared engine or read DATABASE_URL."""

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


class Located:
    id: Mapped[str] = mapped_column(primary_key=True)
    demo: Mapped[str] = mapped_column(default="DEMO ONLY")
    lat: Mapped[float]
    lng: Mapped[float]


class Incident(Located, Base):
    __tablename__ = "demo_incidents"
    occurred_at: Mapped[str]
    status: Mapped[str]
    countdown_ends: Mapped[int]
    severity_level: Mapped[str]
    injury_hints: Mapped[list[str]] = mapped_column(JSON, default=list)
    contacts: Mapped[list[dict]] = mapped_column(JSON)
    blood_group: Mapped[str | None]
    share_blood_group: Mapped[bool]


class Volunteer(Located, Base):
    __tablename__ = "demo_volunteers"
    skills: Mapped[list[str]] = mapped_column(JSON)
    role_tags: Mapped[list[str]] = mapped_column(JSON)
    available: Mapped[bool]
    consent: Mapped[bool]
    token_hash: Mapped[str]


class Invitation(Base):
    __tablename__ = "demo_invitations"
    incident_id: Mapped[str] = mapped_column(ForeignKey(Incident.id), primary_key=True)
    responder_id: Mapped[str] = mapped_column(ForeignKey(Volunteer.id), primary_key=True)
    status: Mapped[str]
    role_tag: Mapped[str]
    scene_safety_checked: Mapped[bool] = mapped_column(default=False)
    created: Mapped[int]
    __table_args__ = (
        CheckConstraint(
            "status NOT IN ('accepted','arrived') OR scene_safety_checked",
            name="scene_checked_before_accepting",
        ),
        Index(
            "one_active_invitation",
            "responder_id",
            unique=True,
            sqlite_where=text("status IN ('offered','accepted','arrived')"),
        ),
    )


class Supply(Located, Base):
    __tablename__ = "demo_supplies"
    kind: Mapped[str]


class Alert(Base):
    __tablename__ = "demo_alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey(Incident.id))
    contact_id: Mapped[str]
    created_at: Mapped[float]
    mode: Mapped[str]
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str]
    mock_reason: Mapped[str | None]
    __table_args__ = (Index("alerts_by_time", "incident_id", "created_at"),)


class Hospital(Located, Base):
    __tablename__ = "demo_hospitals"
    name: Mapped[str]
    trauma_capable: Mapped[bool]
    capabilities: Mapped[list[str]] = mapped_column(JSON, default=list)


class Prealert(Base):
    __tablename__ = "demo_prealerts"
    incident_id: Mapped[str] = mapped_column(ForeignKey(Incident.id), primary_key=True)
    hospital_id: Mapped[str] = mapped_column(ForeignKey(Hospital.id), primary_key=True)
    elapsed_seconds: Mapped[int]


class Ambulance(Located, Base):
    __tablename__ = "demo_ambulances"
    incident_id: Mapped[str | None] = mapped_column(ForeignKey(Incident.id), unique=True)
    route: Mapped[list | None] = mapped_column(JSON)
    source: Mapped[str | None]
    duration: Mapped[int | None]
    elapsed: Mapped[int] = mapped_column(default=0)
    pin_expires_at: Mapped[float | None]


class Audit(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp: Mapped[int]
    action: Mapped[str]
    subject: Mapped[str]


def new_engine():
    engine = create_engine(
        "sqlite+pysqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")

    Base.metadata.create_all(engine)
    return engine
