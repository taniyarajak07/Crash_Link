"""Local SMS outbox. A trial request can be exercised only with a supplied test transport."""

from dataclasses import dataclass, field

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.track_b.common import Demo, Input, audit, confirmed, lookup
from app.track_b.demo_db import Alert, Incident


class SendAlerts(Input):
    """Recipients come only from the incident's consented demo contacts."""


class Receipt(Demo):
    contact_id: str
    channel: str = "SMS"
    status: str
    body: str


class Outbox(Demo):
    incident_id: str
    alerts: list[Receipt]


@dataclass(frozen=True)
class TwilioTrial:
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
        try:
            # The trial accepts templates. Keep the full DEMO ONLY text in our outbox.
            with httpx.Client(transport=self.transport, timeout=3, trust_env=False) as client:
                result = client.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json",
                    data={"To": to, "From": self.sender, "Body": "sms_internal_alerts"},
                    auth=(self.account_sid, self.auth_token),
                )
                result.raise_for_status()
                receipt = result.json()
                if isinstance(receipt, dict) and receipt.get("sid"):
                    return "trial_simulated"
        except (httpx.HTTPError, ValueError):
            pass
        return "mock_logged"


def _outbox(db: Session, incident_id: str) -> Outbox:
    query = select(Alert).where(Alert.incident_id == incident_id).order_by(Alert.contact_id)
    receipts = [
        Receipt(contact_id=item.contact_id, status=item.status, body=item.payload["Body"])
        for item in db.scalars(query)
    ]
    return Outbox(incident_id=incident_id, alerts=receipts)


def history(db: Session, incident_id: str) -> Outbox:
    lookup(db, Incident, incident_id)
    audit(db, "alerts.read", incident_id)
    return _outbox(db, incident_id)


def send(db: Session, incident_id: str, trial: TwilioTrial | None = None) -> Outbox:
    event = confirmed(db, incident_id)
    body = (
        f"DEMO ONLY | {event.id} | {event.severity_level} | {event.occurred_at} | "
        f"Area {event.lat:.2f}, {event.lng:.2f}. Simulation. No action required."
    )
    # Deduplicate by destination even if two contact records share a number.
    logged = {
        a.payload["To"] for a in db.scalars(select(Alert).where(Alert.incident_id == event.id))
    }
    for contact in event.contacts:
        if not contact["consent"] or contact["to"] in logged:
            continue
        payload = {"To": contact["to"], "From": "CrashLink-Demo", "Body": body}
        status = trial.simulate(contact["to"]) if trial else "mock_logged"
        db.add(
            Alert(incident_id=event.id, contact_id=contact["id"], payload=payload, status=status)
        )
        logged.add(contact["to"])
        audit(db, "alerts." + status, f"{event.id}/{contact['id']}")
    db.flush()
    return _outbox(db, incident_id)
