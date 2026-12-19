"""Exercise one complete offline scenario and show concise, human-readable results."""

from fastapi.testclient import TestClient

from app.track_b_demo import create_app
from app.utils.seed_demo import demo_center

SIGNALS = dict(
    impact_g=5.2, speed_drop_kmh=60, rollover=False, local_hour=11, vulnerable_road_user=False
)
INCIDENT = {"incident_id": "INC-1042"}


def walkthrough(client):
    def call(method, path, data=None, role="coordinator"):
        headers = {"X-Demo-Key": f"demo-{role}"} if role else {}
        response = client.request(method, "/api/" + path, headers=headers, json=data)
        response.raise_for_status()
        result = response.json()
        if result.get("demo") != "DEMO ONLY":
            raise RuntimeError("Expected a DEMO ONLY response")
        return result

    score = call("POST", "severity", SIGNALS, None)
    yield f"INC-1042 | {score['severity_level']} | demo score {score['severity_score']}/100"
    sent = call("POST", "incidents/INC-1042/beacon", {"limit": 2})
    if len(sent["notified"]) != 2:
        raise RuntimeError("Expected two new volunteers in a fresh demo session")
    for person in sent["notified"]:
        invite = call("GET", f"responders/{person}/inbox", role=person)["invitation"]
        accepted = call(
            "POST",
            f"responders/{person}/respond",
            INCIDENT | {"action": "accept", "scene_safety_checked": True},
            person,
        )
        yield (
            f"{person} | {invite['precision']} location -> {accepted['precision']} after acceptance"
            f" | {len(accepted['supplies'])} supply points"
        )
    alerts = call("POST", "incidents/INC-1042/alerts", {})
    yield f"SMS | {len(alerts['alerts'])} mock records | no messages sent"
    center = demo_center()
    path = f"hospitals/nearby?lat={center.lat}&lng={center.lng}&radius_km=3"
    facility = call("GET", path)["hospitals"][0]
    card = call("POST", f"hospitals/{facility['hospital_id']}/prealert", INCIDENT)
    yield f"{facility['name']} | pre-alert {card['status']}"
    unit = call("POST", "ambulances/assign", INCIDENT)
    path = f"ambulances/{unit['ambulance_id']}/tick"
    step = call("POST", path, {"seconds": 60})
    end = call("POST", path, {"seconds": 3600})
    yield (
        f"{unit['ambulance_id']} | {unit['route_source']} ETA {unit['eta_seconds']} s"
        f" -> {step['eta_seconds']} s -> {end['status']}"
    )
    final = call("POST", "responders/R1/respond", INCIDENT | {"action": "arrived"}, "R1")
    yield f"R1 | {final['status']} | simulation complete"


if __name__ == "__main__":
    print("CrashLink | DEMO ONLY | fictional data")
    with TestClient(create_app()) as client:
        for line in walkthrough(client):
            print(line)
