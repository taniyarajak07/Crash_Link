# CrashLink API

All data in this document is synthetic and marked `DEMO ONLY`. The repository
contains two separate FastAPI applications with separate in-memory stores:

| Application | Start command from `backend/` | Base URL | Routes |
| --- | --- | --- | --- |
| Core | `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` | `http://127.0.0.1:8000` | health, core incidents, generic nearby resources, WebSocket |
| Track B | `python -m uvicorn app.track_b_demo:app --host 127.0.0.1 --port 8765` | `http://127.0.0.1:8765` | severity, responders, alerts, hospitals, ambulances |

Track B coordinator routes require `X-Demo-Key: demo-coordinator`.
Seeded responder routes use `X-Demo-Key: demo-R1` through `demo-R5`.
Registration returns a one-time responder key for a newly created responder.

## Route inventory

### Core application

| Method | Exact URL | Parameters |
| --- | --- | --- |
| GET | `/api/health` | None |
| GET | `/api/incidents` | None |
| POST | `/api/incidents` | JSON body |
| PATCH | `/api/incidents/{incident_id}` | Path: `incident_id` |
| POST | `/api/incidents/{incident_id}/hospital-prealert` | Path: `incident_id` |
| GET | `/api/{kind}/nearby` | Path: `kind`; query: `lat`, `lng`, `radius_km` |
| WebSocket | `/ws/incidents` | Query: optional `incident_id` |

### Track B application

| Method | Exact URL | Parameters |
| --- | --- | --- |
| POST | `/api/severity` | JSON body |
| POST | `/api/responders` | JSON body |
| PATCH | `/api/responders/{responder_id}` | Path: `responder_id`; JSON body |
| GET | `/api/responders/{responder_id}/inbox` | Path: `responder_id` |
| POST | `/api/responders/{responder_id}/respond` | Path: `responder_id`; JSON body |
| GET | `/api/responders/nearby` | Query: `lat`, `lng`, `radius_km`, `need_more_help`, `skill`, `preferred_role`, or `incident_id` |
| POST | `/api/incidents/{incident_id}/beacon` | Path: `incident_id`; JSON body |
| POST | `/api/incidents/{incident_id}/alerts` | Path: `incident_id`; JSON body |
| GET | `/api/incidents/{incident_id}/alerts` | Path: `incident_id` |
| GET | `/api/hospitals/nearby` | Query: `lat`, `lng`, `radius_km`, repeated `required_capability`, `trauma_only` |
| POST | `/api/hospitals/{hospital_id}/prealert` | Path: `hospital_id`; JSON body |
| GET | `/api/ambulances/nearby` | Query: `lat`, `lng`, `radius_km` |
| POST | `/api/ambulances/assign` | JSON body |
| POST | `/api/ambulances/{ambulance_id}/tick` | Path: `ambulance_id`; JSON body |

## Common behavior and limitations

- Every seeded record has `demo: "DEMO ONLY"`; alert, incident and responder
  responses also carry the marker where their response model exposes it.
- Track B starts a fresh in-memory SQLite database and seeds it at application
  startup. Restarting the process resets all Track B state.
- The Core and Track B applications do not share incidents or state, even when
  they use the same URL path.
- This is an offline demo. It is not a medical, safety, identity, dispatch or
  delivery system. Coordinator and responder keys are public fixture keys.
- By default, SMS and routing are simulated. Setting Twilio or OpenRouteService
  credentials can make external calls; keep the server on loopback.

## Users

There is no implemented `/api/users` route in this branch. The user-like flow
is volunteer registration at `POST /api/responders` in the Track B application.

### GET `/api/users` (not implemented)

URL: `http://127.0.0.1:8000/api/users`

Path parameters: none. Query parameters: none.

Response: `404 Not Found`.

```json
{
  "detail": "Not Found"
}
```

### POST `/api/users` (not implemented)

URL: `http://127.0.0.1:8000/api/users`

Path parameters: none. Query parameters: none.

Example request JSON:

```json
{
  "name": "Demo User"
}
```

Response: `404 Not Found`.

```json
{
  "detail": "Not Found"
}
```

## Core application: health

### GET `/api/health`

URL: `http://127.0.0.1:8000/api/health`

Path parameters: none. Query parameters: none. Request body: none.

Response: `200 OK`.

```json
{
  "status": "ok",
  "service": "crashlink-backend",
  "demo_mode": true
}
```

## Core application: incidents

Core incident routes are provided by `app.main:app`. They use an in-process
dictionary and are independent of the seeded Track B incidents such as
`INC-1042`.

### GET `/api/incidents`

URL: `http://127.0.0.1:8000/api/incidents`

Path parameters: none. Query parameters: none. Request body: none.

Response: `200 OK`.

```json
[
  {
    "client_id": "phone-1",
    "detected_at": "2026-01-01T10:00:00+00:00",
    "lat": 13.0067,
    "lng": 80.2206,
    "sensor_summary": {
      "peak_g": 6.0,
      "speed_before": 65.0,
      "speed_after": 0.0,
      "possible_rollover": false
    },
    "id": "INC-1050",
    "label": "DEMO ONLY",
    "status": "active",
    "severity_level": "HIGH",
    "hospital_id": null
  }
]
```

### POST `/api/incidents`

URL: `http://127.0.0.1:8000/api/incidents`

Path parameters: none. Query parameters: none.

Example request JSON:

```json
{
  "client_id": "phone-1",
  "detected_at": "2026-01-01T10:00:00+00:00",
  "lat": 13.0067,
  "lng": 80.2206,
  "sensor_summary": {
    "peak_g": 6.0,
    "speed_before": 65.0,
    "speed_after": 0.0,
    "possible_rollover": false
  }
}
```

Response: `201 Created`.

```json
{
  "client_id": "phone-1",
  "detected_at": "2026-01-01T10:00:00+00:00",
  "lat": 13.0067,
  "lng": 80.2206,
  "sensor_summary": {
    "peak_g": 6.0,
    "speed_before": 65.0,
    "speed_after": 0.0,
    "possible_rollover": false
  },
  "id": "INC-1050",
  "label": "DEMO ONLY",
  "status": "active",
  "severity_level": "HIGH",
  "hospital_id": null
}
```

An identical `client_id` and payload is an idempotent retry and returns the
existing row. A changed retry payload returns `409 Conflict`.

### PATCH `/api/incidents/{incident_id}`

URL: `http://127.0.0.1:8000/api/incidents/INC-1050`

Path parameter: `incident_id` is required, for example `INC-1050`. Query
parameters: none.

Example request JSON:

```json
{
  "status": "resolved",
  "severity_level": "LOW"
}
```

Response: `200 OK`.

```json
{
  "client_id": "phone-1",
  "detected_at": "2026-01-01T10:00:00+00:00",
  "lat": 13.0067,
  "lng": 80.2206,
  "sensor_summary": {
    "peak_g": 6.0,
    "speed_before": 65.0,
    "speed_after": 0.0,
    "possible_rollover": false
  },
  "id": "INC-1050",
  "label": "DEMO ONLY",
  "status": "resolved",
  "severity_level": "LOW",
  "hospital_id": null
}
```

At least one of `status` or `severity_level` is required. Valid status values
are `active` and `resolved`; valid severity values are `LOW`, `MEDIUM`, `HIGH`
and `CRITICAL`.

### POST `/api/incidents/{incident_id}/hospital-prealert`

URL: `http://127.0.0.1:8000/api/incidents/INC-1050/hospital-prealert`

Path parameter: `incident_id` is required. Query parameters: none.

Example request JSON: `{}` (the request body may be empty).

Response: `200 OK`.

```json
{
  "client_id": "phone-1",
  "detected_at": "2026-01-01T10:00:00+00:00",
  "lat": 13.0067,
  "lng": 80.2206,
  "sensor_summary": {
    "peak_g": 6.0,
    "speed_before": 65.0,
    "speed_after": 0.0,
    "possible_rollover": false
  },
  "id": "INC-1050",
  "label": "DEMO ONLY",
  "status": "active",
  "severity_level": "HIGH",
  "hospital_id": "H-1"
}
```

The route selects the nearest Core demo hospital. Unknown incidents return
`404`; no nearby Core demo hospital returns `409`.

## Core application: nearby resources

### GET `/api/{kind}/nearby`

URL examples:

- `http://127.0.0.1:8000/api/responders/nearby?lat=13.0067&lng=80.2206&radius_km=10`
- `http://127.0.0.1:8000/api/hospitals/nearby?lat=13.0067&lng=80.2206&radius_km=10`
- `http://127.0.0.1:8000/api/ambulances/nearby?lat=13.0067&lng=80.2206&radius_km=10`

Path parameter `kind` must be `responders`, `hospitals` or `ambulances`.
Query parameters:

| Name | Required | Default | Description |
| --- | --- | --- | --- |
| `lat` | no | `13.0067` | Latitude from -90 to 90 |
| `lng` | no | `80.2206` | Longitude from -180 to 180 |
| `radius_km` | no | `10` | Positive search radius, maximum 100 km |

Request body: none. Example response for `kind=responders`: `200 OK`.

```json
[
  {
    "id": "R-1",
    "name": "Demo responder 1",
    "lat": 13.009,
    "lng": 80.224,
    "distance_km": 0.448,
    "label": "DEMO ONLY"
  },
  {
    "id": "R-2",
    "name": "Demo responder 2",
    "lat": 13.038,
    "lng": 80.232,
    "distance_km": 3.724,
    "label": "DEMO ONLY"
  }
]
```

## Core application: WebSocket

### WebSocket `/ws/incidents`

URL: `ws://127.0.0.1:8000/ws/incidents`

Query parameter: optional `incident_id`. If supplied, only events for that
incident are sent; if omitted, the socket receives all Core events. The client
does not publish events through this socket.

Example server event JSON:

```json
{
  "event": "incident_created",
  "incident_id": "INC-1050",
  "label": "DEMO ONLY",
  "timeline": "T+12s",
  "elapsed_seconds": 12,
  "data": {
    "id": "INC-1050",
    "status": "active"
  }
}
```

Supported event names are `incident_created`, `incident_status_updated`,
`responder_updated`, `hospital_prealerted` and `ambulance_updated`.

## Track B application: severity

### POST `/api/severity`

URL: `http://127.0.0.1:8765/api/severity`

Path parameters: none. Query parameters: none.

Example request JSON:

```json
{
  "impact_g": 5.2,
  "speed_drop_kmh": 60,
  "rollover": false,
  "local_hour": 11,
  "vulnerable_road_user": false
}
```

Response: `200 OK`.

```json
{
  "severity_score": 92,
  "severity_level": "CRITICAL",
  "reasons": [
    "Impact (g) >= 5 (+55)",
    "Speed drop (km/h) >= 60 (+37)"
  ],
  "demo": "DEMO ONLY"
}
```

`rollover_flag`, `vulnerable_road_user_flag` and `hour_of_day` are also
accepted aliases for the three shorter request fields. This is illustrative
scoring only; it does not detect a crash or make a clinical decision.

## Track B application: responders

### POST `/api/responders`

URL: `http://127.0.0.1:8765/api/responders`

Path parameters: none. Query parameters: none. No authentication header is
required for registration.

Example request JSON:

```json
{
  "lat": 13.009,
  "lng": 80.224,
  "skills": [
    "cpr"
  ],
  "available": false,
  "consent": true,
  "role_tags": [
    "CPR"
  ]
}
```

Response: `201 Created`.

```json
{
  "demo": "DEMO ONLY",
  "responder_id": "R-0000000000000000",
  "available": false,
  "consent": true,
  "role_tags": [
    "CPR"
  ],
  "training": "self-declared trained",
  "responder_key": "example-only-key-replace-on-use"
}
```

The ID and key are generated per request. Skills are one or more unique values
from `first_aid`, `cpr`, `bleeding_control` and `traffic_control`. Role tags
are one or more unique values from `FIRST_AID`, `CPR`, `BLEEDING_CONTROL` and
`TRAFFIC_CONTROL`; when omitted, tags are derived from skills.

### PATCH `/api/responders/{responder_id}`

URL: `http://127.0.0.1:8765/api/responders/R4`

Path parameter: `responder_id`, for example `R4`. Query parameters: none.
Header: `X-Demo-Key: demo-R4` for the seeded responder.

Example request JSON:

```json
{
  "available": false,
  "consent": true
}
```

Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "responder_id": "R4",
  "available": false,
  "consent": true,
  "role_tags": [
    "CPR",
    "TRAFFIC_CONTROL"
  ],
  "training": "self-declared trained"
}
```

Setting either `available` or `consent` to false withdraws the responder's
active invitations.

### GET `/api/responders/{responder_id}/inbox`

URL: `http://127.0.0.1:8765/api/responders/R1/inbox`

Path parameter: `responder_id`, for example `R1`. Query parameters: none.
Header: `X-Demo-Key: demo-R1` for the seeded responder.

Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "invitation": {
    "demo": "DEMO ONLY",
    "incident_id": "INC-1042",
    "status": "offered",
    "role_tag": "FIRST_AID",
    "scene_safety_checked": false,
    "severity_level": "CRITICAL",
    "precision": "approximate",
    "location": {
      "lat": 13.0051,
      "lng": 80.2208
    },
    "checklist": [
      "This is a drill. Do not travel or contact real emergency services for this alert.",
      "Check for traffic and other hazards before approaching in the scenario.",
      "Obtain consent where possible. Stay within your training.",
      "In a real emergency, contact local emergency services directly."
    ],
    "good_samaritan_note": "Good Samaritan reminder. Helping is voluntary. Stay within your training and respect the person's privacy. This drill provides no legal assurance.",
    "supplies": []
  }
}
```

If the responder has no active invitation, `invitation` is `null`.

### POST `/api/responders/{responder_id}/respond`

URL: `http://127.0.0.1:8765/api/responders/R1/respond`

Path parameter: `responder_id`, for example `R1`. Query parameters: none.
Header: `X-Demo-Key: demo-R1` for the seeded responder.

Example request JSON for acceptance:

```json
{
  "incident_id": "INC-1042",
  "action": "accept",
  "scene_safety_checked": true
}
```

Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "incident_id": "INC-1042",
  "status": "accepted",
  "role_tag": "FIRST_AID",
  "scene_safety_checked": true,
  "severity_level": "CRITICAL",
  "precision": "exact",
  "location": {
    "lat": 13.0067,
    "lng": 80.2206
  },
  "checklist": [
    "This is a drill. Do not travel or contact real emergency services for this alert.",
    "Check for traffic and other hazards before approaching in the scenario.",
    "Obtain consent where possible. Stay within your training.",
    "In a real emergency, contact local emergency services directly."
  ],
  "good_samaritan_note": "Good Samaritan reminder. Helping is voluntary. Stay within your training and respect the person's privacy. This drill provides no legal assurance.",
  "supplies": [
    {
      "lat": 13.008,
      "lng": 80.221,
      "kind": "AED"
    },
    {
      "lat": 13.006,
      "lng": 80.219,
      "kind": "first_aid_kit"
    }
  ]
}
```

`action` is `accept`, `decline` or `arrived`. Acceptance requires the literal
boolean `scene_safety_checked: true`; arrival requires a prior acceptance.
Declining returns the same response shape with `status: "declined"`,
`precision: "hidden"`, `location: null` and an empty `supplies` array.

### GET `/api/responders/nearby`

URL: `http://127.0.0.1:8765/api/responders/nearby?incident_id=INC-1042&radius_km=0.6`

Header: `X-Demo-Key: demo-coordinator`.

Query parameters:

| Name | Required | Default | Description |
| --- | --- | --- | --- |
| `incident_id` | conditional | none | Use a confirmed incident as the center; cannot be combined with `lat` or `lng` |
| `lat` | conditional | none | Required together with `lng` when `incident_id` is absent |
| `lng` | conditional | none | Required together with `lat` when `incident_id` is absent |
| `radius_km` | no | `1` | Greater than zero and at most 50 km |
| `need_more_help` | no | `false` | When true, expands the minimum radius to 3 km |
| `skill` | no | none | `first_aid`, `cpr`, `bleeding_control` or `traffic_control` |
| `preferred_role` | no | none | `FIRST_AID`, `CPR`, `BLEEDING_CONTROL` or `TRAFFIC_CONTROL` |

Request body: none. Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "radius_km": 0.6,
  "responders": [
    {
      "demo": "DEMO ONLY",
      "responder_id": "R1",
      "available": true,
      "consent": true,
      "role_tags": [
        "FIRST_AID",
        "CPR"
      ],
      "training": "self-declared trained",
      "skills": [
        "first_aid",
        "cpr"
      ],
      "distance_km": 0.448
    },
    {
      "demo": "DEMO ONLY",
      "responder_id": "R2",
      "available": true,
      "consent": true,
      "role_tags": [
        "BLEEDING_CONTROL"
      ],
      "training": "self-declared trained",
      "skills": [
        "bleeding_control"
      ],
      "distance_km": 0.397
    }
  ]
}
```

Search does not notify responders. Providing neither a complete coordinate pair
nor `incident_id`, or providing both kinds of center, returns `422`.

### POST `/api/incidents/{incident_id}/beacon`

URL: `http://127.0.0.1:8765/api/incidents/INC-1042/beacon`

Path parameter: `incident_id`, for example `INC-1042`. Query parameters: none.
Header: `X-Demo-Key: demo-coordinator`.

Example request JSON:

```json
{
  "limit": 2,
  "radius_km": 3,
  "need_more_help": false,
  "preferred_role": "FIRST_AID"
}
```

Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "incident_id": "INC-1042",
  "notified": [
    "R1",
    "R2"
  ],
  "assignments": {
    "R1": "FIRST_AID",
    "R2": "BLEEDING_CONTROL"
  },
  "radius_km": 3.0,
  "total_notified": 2,
  "cap": 3
}
```

`limit` is 1 through 3. `skill` and `preferred_role` are optional filters.
Only a confirmed active incident whose countdown has completed can dispatch.

## Track B application: alerts

### POST `/api/incidents/{incident_id}/alerts`

URL: `http://127.0.0.1:8765/api/incidents/INC-1042/alerts`

Path parameter: `incident_id`, for example `INC-1042`. Query parameters: none.
Header: `X-Demo-Key: demo-coordinator`.

Example request JSON for a standard alert:

```json
{}
```

For the compact fallback, use `{"mode": "LOW_BANDWIDTH_SMS_FALLBACK"}`.

Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "incident_id": "INC-1042",
  "alerts": [
    {
      "demo": "DEMO ONLY",
      "contact_id": "C1",
      "channel": "SMS",
      "mode": "STANDARD",
      "created_at": 1735711216.0,
      "status": "mock_logged",
      "mock_reason": "fixture",
      "provider_template": null,
      "body": "DEMO ONLY | INC-1042 | CRITICAL | 2025-01-01T11:30:00+05:30 | Area 13.01, 80.22. Simulation. No action required."
    },
    {
      "demo": "DEMO ONLY",
      "contact_id": "C2",
      "channel": "SMS",
      "mode": "STANDARD",
      "created_at": 1735711216.0,
      "status": "mock_logged",
      "mock_reason": "fixture",
      "provider_template": null,
      "body": "DEMO ONLY | INC-1042 | CRITICAL | 2025-01-01T11:30:00+05:30 | Area 13.01, 80.22. Simulation. No action required."
    }
  ]
}
```

Only consenting contacts are selected. The response omits phone numbers. The
default fixture contacts are mock-only; external SMS is possible only when the
server is explicitly configured with non-demo credentials and a recipient.

### GET `/api/incidents/{incident_id}/alerts`

URL: `http://127.0.0.1:8765/api/incidents/INC-1042/alerts`

Path parameter: `incident_id`, for example `INC-1042`. Query parameters: none.
Header: `X-Demo-Key: demo-coordinator`.

Request body: none. Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "incident_id": "INC-1042",
  "alerts": [
    {
      "demo": "DEMO ONLY",
      "contact_id": "C1",
      "channel": "SMS",
      "mode": "STANDARD",
      "created_at": 1735711216.0,
      "status": "mock_logged",
      "mock_reason": "fixture",
      "provider_template": null,
      "body": "DEMO ONLY | INC-1042 | CRITICAL | 2025-01-01T11:30:00+05:30 | Area 13.01, 80.22. Simulation. No action required."
    }
  ]
}
```

## Track B application: hospitals

### GET `/api/hospitals/nearby`

URL: `http://127.0.0.1:8765/api/hospitals/nearby?lat=13.0067&lng=80.2206&radius_km=3&required_capability=TRAUMA_LEVEL_1&required_capability=CT_SCAN&required_capability=BLOOD_BANK`

Header: `X-Demo-Key: demo-coordinator`.

Query parameters:

| Name | Required | Default | Description |
| --- | --- | --- | --- |
| `lat` | yes | none | Latitude from -90 to 90 |
| `lng` | yes | none | Longitude from -180 to 180 |
| `radius_km` | no | `10` | Greater than zero and at most 50 km |
| `required_capability` | no | none | Repeat to require every value: `TRAUMA_LEVEL_1`, `CT_SCAN`, `BLOOD_BANK` |
| `trauma_only` | no | derived | Boolean; without a capability filter the default is true |

Request body: none. Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "hospitals": [
    {
      "lat": 13.01,
      "lng": 80.225,
      "hospital_id": "H1",
      "name": "Demo Guindy Trauma Centre",
      "trauma_capable": true,
      "capabilities": [
        "TRAUMA_LEVEL_1",
        "CT_SCAN",
        "BLOOD_BANK"
      ],
      "distance_km": 0.602
    }
  ]
}
```

### POST `/api/hospitals/{hospital_id}/prealert`

URL: `http://127.0.0.1:8765/api/hospitals/H1/prealert`

Path parameter: `hospital_id`, for example `H1`. Query parameters: none.
Header: `X-Demo-Key: demo-coordinator`.

Example request JSON:

```json
{
  "incident_id": "INC-1042"
}
```

Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "hospital_id": "H1",
  "incident_id": "INC-1042",
  "occurred_at": "2025-01-01T11:30:00+05:30",
  "severity_level": "CRITICAL",
  "elapsed_seconds": 15,
  "location": {
    "lat": 13.0067,
    "lng": 80.2206
  },
  "blood_group": "O+",
  "injury_hints": [
    "Bystander reports forearm pain (unverified)."
  ],
  "readiness_checklist": [
    {
      "task": "Confirm the receiving team and handover location.",
      "ready": false
    },
    {
      "task": "Confirm the estimated arrival time with the transport team.",
      "ready": false
    },
    {
      "task": "Review reported injuries and flag missing details for handover.",
      "ready": false
    },
    {
      "task": "Verify current CT scanner availability.",
      "ready": false
    },
    {
      "task": "Verify blood bank contact and availability.",
      "ready": false
    }
  ],
  "status": "simulated",
  "timeline": "T+15s"
}
```

The hospital must be trauma-capable and the incident must be confirmed. This
route records a local simulation; it does not contact a hospital.

## Track B application: ambulances

### GET `/api/ambulances/nearby`

URL: `http://127.0.0.1:8765/api/ambulances/nearby?lat=13.0067&lng=80.2206&radius_km=3`

Header: `X-Demo-Key: demo-coordinator`.

Query parameters:

| Name | Required | Default | Description |
| --- | --- | --- | --- |
| `lat` | yes | none | Latitude from -90 to 90 |
| `lng` | yes | none | Longitude from -180 to 180 |
| `radius_km` | no | `10` | Greater than zero and at most 50 km |

Request body: none. Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "ambulances": [
    {
      "lat": 13.015,
      "lng": 80.23,
      "ambulance_id": "AMB-12",
      "distance_km": 1.374
    }
  ]
}
```

Only unassigned ambulances are returned.

### POST `/api/ambulances/assign`

URL: `http://127.0.0.1:8765/api/ambulances/assign`

Path parameters: none. Query parameters: none. Header:
`X-Demo-Key: demo-coordinator`.

Example request JSON:

```json
{
  "incident_id": "INC-1042"
}
```

To request a particular free unit, add `"ambulance_id": "AMB-12"`.

Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "ambulance_id": "AMB-12",
  "incident_id": "INC-1042",
  "status": "en_route",
  "eta_seconds": 165,
  "position": {
    "lat": 13.015,
    "lng": 80.23
  },
  "route": [
    [
      13.015,
      80.23
    ],
    [
      13.0067,
      80.2206
    ]
  ],
  "route_source": "straight_line",
  "handover_pin_expired": false
}
```

Assignment selects the nearest free unit within 50 km when no unit ID is
provided. It is a simulation and requires an active incident whose countdown
has completed.

### POST `/api/ambulances/{ambulance_id}/tick`

URL: `http://127.0.0.1:8765/api/ambulances/AMB-12/tick`

Path parameter: `ambulance_id`, for example `AMB-12`. Query parameters: none.
Header: `X-Demo-Key: demo-coordinator`.

Example request JSON:

```json
{
  "seconds": 60
}
```

`seconds` must be an integer from 1 through 3600. Response: `200 OK`.

```json
{
  "demo": "DEMO ONLY",
  "ambulance_id": "AMB-12",
  "incident_id": "INC-1042",
  "status": "en_route",
  "eta_seconds": 105,
  "position": {
    "lat": 13.0119818,
    "lng": 80.2265818
  },
  "route": [
    [
      13.015,
      80.23
    ],
    [
      13.0067,
      80.2206
    ]
  ],
  "route_source": "straight_line",
  "handover_pin_expired": false
}
```

## Error shape

Application errors use the standard FastAPI JSON shape:

```json
{
  "detail": "An active incident with a completed countdown is required"
}
```

Typical status codes are `403` for an invalid role key, `404` for an unknown
resource, `409` for a blocked state transition, and `422` for validation
errors. Validation errors may return a `detail` array instead of a string.

## Seed fixtures

From `backend/`, run:

```powershell
python -m app.utils.seed_demo
```

The script inserts four incidents, five volunteers with different role tags
and consent states, four AED/first-aid supply points, three hospitals and two
simulated ambulances. It is idempotent by stable ID. The default center is
`13.0067, 80.2206`; use `DEMO_LAT` and `DEMO_LNG`, or pass `--lat` and
`--lng`, to relocate the layout.

```powershell
$env:DEMO_LAT = "51.5074"
$env:DEMO_LNG = "-0.1278"
python -m app.utils.seed_demo --lat 51.5074 --lng -0.1278
```

The seed command uses disposable in-memory SQLite, prints the inserted count
and exits. The Track B application invokes the same function during startup.
