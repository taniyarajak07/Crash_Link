"""DEMO ONLY. Send to consenting incident contacts and keep a local SMS outbox."""

import logging
import re
from dataclasses import dataclass, field
from time import time
from typing import Literal

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.track_b.common import Demo, Input, audit, confirmed, lookup
from app.track_b.demo_db import Alert, Incident

Mode = Literal["STANDARD", "LOW_BANDWIDTH_SMS_FALLBACK"]
TRIAL_TEMPLATE = "sms_internal_alerts"
logger = logging.getLogger(__name__)


class SendAlerts(Input):
    mode: Mode = "STANDARD"


class Receipt(Demo):
    contact_id: str
    channel: str = "SMS"
    mode: Mode
    created_at: float
    status: str
    body: str
    mock_reason: str | None
    provider_template: str | None = None


class Outbox(Demo):
    incident_id: str
    alerts: list[Receipt]


def _submit(
    sid: str, token: str, form: dict[str, str], transport: httpx.MockTransport | None = None
) -> bool:
    """A message SID acknowledges submission only. Never retry an ambiguous timeout."""
    try:
        with httpx.Client(transport=transport, timeout=3, trust_env=False) as client:
            response = client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                data=form,
                auth=(sid, token),
            )
            response.raise_for_status()
            result = response.json()
            return (
                isinstance(result, dict)
                and isinstance(result.get("sid"), str)
                and bool(result["sid"].strip())
                and result.get("status") not in ("failed", "undelivered", "canceled")
                and not result.get("error_code")
            )
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        return False


@dataclass(frozen=True)
class TwilioTrial:
    """Offline adapter retained for the branch's injected trial simulations."""

    account_sid: str
    auth_token: str = field(repr=False)
    sender: str
    verified: frozenset[str]
    transport: httpx.MockTransport

    def simulate(self, to: str) -> str:
        if (
            not self.account_sid
            or not self.auth_token
            or not self.sender
            or to not in self.verified
            or not isinstance(self.transport, httpx.MockTransport)
        ):
            return "mock_logged"
        form = {"To": to, "Body": TRIAL_TEMPLATE}
        if _submit(self.account_sid, self.auth_token, form, self.transport):
            return "trial_simulated"
        return "mock_logged"


def _deliver(payload: dict[str, str], mode: Mode) -> tuple[str, str | None]:
    sid = settings.twilio_account_sid.strip()
    token = settings.twilio_auth_token.strip()
    if not sid or not token:
        return "mock_logged", "missing_credentials"
    if settings.twilio_trial:
        # Twilio assigns the trial sender. A template cannot carry coordinates.
        if mode == "LOW_BANDWIDTH_SMS_FALLBACK":
            return "mock_logged", "trial_requires_template"
        form = {"To": payload["To"], "Body": TRIAL_TEMPLATE}
        status = "trial_accepted"
    else:
        if not settings.twilio_from_number.strip():
            return "mock_logged", "missing_sender"
        form = payload
        status = "twilio_accepted"
    if not _submit(sid, token, form):
        return "mock_logged", "provider_error"
    return status, None


def _body(event: Incident, mode: Mode) -> str:
    if mode == "LOW_BANDWIDTH_SMS_FALLBACK":
        text = (
            f"DEMO ONLY {event.id} {event.severity_level} "
            f"lat={event.lat:.5f} lng={event.lng:.5f}"
        )
        if not text.isascii() or len(text) > 160:
            raise HTTPException(422, "Incident data exceeds the compact SMS format")
        return text
    return (
        f"DEMO ONLY | {event.id} | {event.severity_level} | {event.occurred_at} | "
        f"Area {event.lat:.2f}, {event.lng:.2f}. Simulation. No action required."
    )


def _outbox(db: Session, incident_id: str) -> Outbox:
    query = select(Alert).where(Alert.incident_id == incident_id).order_by(Alert.id)
    receipts = [
        Receipt(
            contact_id=row.contact_id,
            mode=row.mode,
            created_at=row.created_at,
            status=row.status,
            body=row.payload["Body"],
            mock_reason=row.mock_reason,
            provider_template=TRIAL_TEMPLATE if row.status.startswith("trial_") else None,
        )
        for row in db.scalars(query)
    ]
    return Outbox(incident_id=incident_id, alerts=receipts)


def history(db: Session, incident_id: str) -> Outbox:
    lookup(db, Incident, incident_id)
    audit(db, "alerts.read", incident_id)
    return _outbox(db, incident_id)


def send(
    db: Session,
    incident_id: str,
    trial: TwilioTrial | None = None,
    *,
    mode: Mode = "STANDARD",
) -> Outbox:
    event = confirmed(db, incident_id)
    body = _body(event, mode)
    # The Track B session dependency serializes the check and writes through commit.
    recent = select(Alert).where(
        Alert.incident_id == event.id,
        Alert.created_at > time() - settings.alert_cooldown_seconds,
    )
    seen = {row.payload["To"] for row in db.scalars(recent) if row.payload["Body"] == body}
    for contact in event.contacts:
        if contact.get("consent") is not True or not isinstance(contact.get("to"), str):
            continue
        to = re.sub(r"[\s().-]", "", contact["to"])
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", to) or to in seen:
            continue
        seen.add(to)
        sender = "" if contact.get("mock_only") else settings.twilio_from_number.strip()
        payload = {"To": to, "From": sender or "CrashLink-Demo", "Body": body}
        if trial is not None and mode == "LOW_BANDWIDTH_SMS_FALLBACK":
            status, reason = "mock_logged", "trial_requires_template"
        elif trial is not None:
            status = trial.simulate(to)
            reason = "simulation" if status == "mock_logged" else None
        elif contact.get("mock_only"):
            status, reason = "mock_logged", "fixture"
        else:
            status, reason = _deliver(payload, mode)
        if status == "mock_logged":
            # Save To/From/Body exactly in SQL. Keep phone numbers out of ordinary logs.
            logger.info("DEMO ONLY mock SMS (%s) %s", contact["id"], body)
        db.add(
            Alert(
                incident_id=event.id,
                contact_id=contact["id"],
                created_at=time(),
                mode=mode,
                payload=payload,
                status=status,
                mock_reason=reason,
            )
        )
        audit(db, "alerts." + status, f"{event.id}/{contact['id']}")
    db.flush()
    return _outbox(db, incident_id)
