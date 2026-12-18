# CrashLink backend services · Track B

**DEMO ONLY** · All people, facilities, supplies and assignments are fictional. The API never calls an emergency number, contacts a hospital or sends a message. The score is an unvalidated demonstration rule. Never use this build to make care or dispatch decisions.

## Run it

Use Python 3.11 or newer. From the repository root, create an isolated environment on Windows and run the example.

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.utils.seed_demo
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m app.utils.run_demo
.\.venv\Scripts\python.exe -m uvicorn app.track_b_demo:app --host 127.0.0.1 --port 8765
```

On Linux or macOS use `python3 -m venv .venv` and `.venv/bin/python` for the remaining commands. Open [the interactive API](http://127.0.0.1:8765/docs). Stop with Ctrl+C. Only the standalone demo entry point exposes these routes. No credentials, .env, Supabase or migration are needed.

The seed command prints a count and exits. Each demo run and each server start creates a fresh **in-memory SQLite database** and seeds it automatically. Use one worker on loopback. Restart to reset it. The walkthrough accepts two volunteers. The examples below show one acceptance and one decline to illustrate both paths.

## API contract

Each JSON example includes the HTTP method, path, headers when required, exact JSON request body if any, response status and JSON response. For Swagger, paste only the value of `request.json` into the request body. The registration example substitutes illustrative values for the two random fields. Use the actual returned key and ID for a new volunteer.

| Access | X-Demo-Key |
| --- | --- |
| Scoring and registration | No header |
| Search, dispatch, contact log, hospital and ambulance operations | `demo-coordinator` |
| Seeded volunteer R1 through R5 | `demo-R1` through `demo-R5`, matching the URL |
| Newly registered volunteer | The one-time `responder_key` returned at registration |

These public fixture keys demonstrate role separation. They provide no production identity assurance. Do not publish this demo server. Registration stores a key hash. Successful accesses to stored incident or responder data write audit events without tokens or phone numbers.

**Fixtures.** INC-1042 is in Guindy and INC-1039 is in OMR, Chennai. INC-WAIT and INC-CANCEL are permanent blocked scenarios. Only a confirmed active incident past its countdown can start notifications, pre-alerts or simulated movement. The mobile timer and incident creation belong to the core backend and detection tracks.

**Severity.** Send peak impact in g, nonnegative speed drop in km/h, local hour 0–23 and both boolean flags. The largest reached threshold in each row contributes once.

| Input | Thresholds | Points in order |
| --- | --- | --- |
| Impact | 2, 3, 4, 5 g | 18, 34, 48, 55 |
| Speed drop | 10, 20, 35, 60 km/h | 8, 18, 28, 37 |
| Rollover | true | 25 |
| Local hour | 22–23 or 0–5 | 5 |
| Vulnerable road user | true | 10 |

Scores are capped at 100. LOW covers 0–24, MODERATE 25–54, HIGH 55–79 and CRITICAL 80–100. These illustrative weights reproduce the two dashboard examples at 92 and 76. They do not predict injury or detect crashes. Scoring never sends alerts or changes incident state. No AI is used.

**Beacon.** A volunteer must explicitly consent, be available and declare at least one unique skill from `first_aid`, `cpr` and `bleeding_control`. Training is self-declared. The optional `skill` filter requires a match. Search and dispatch default to 3 km. Rank by great-circle distance with a 0.1 km credit per additional skill, then distance and ID. Dispatch accepts `limit` from 1 to 3, default 3. Each call can fill unused slots. Three distinct invitations total are permitted per incident, including declines. A responder has one active invitation at most. Offers expire after 5 minutes. A 15-minute quiet period runs from each offer, including declined or withdrawn offers. A responder never receives a second invitation for the same incident.

The inbox rounds coordinates to two decimals before acceptance and hides supply points. Acceptance unlocks exact coordinates and supply fixtures within 2 km. Repeating an identical response is safe. An offered invitation can be declined or accepted. Arrival requires prior acceptance. Accepted and arrived responders remain busy until paused, withdrawn or the event ends. Set either preference to false to withdraw immediately. The drill checklist covers scene safety and consent. [American Red Cross first aid steps](https://www.redcross.org/take-a-class/first-aid/performing-first-aid/first-aid-steps)

**SMS.** POST an empty JSON object. The server selects consented contacts and deduplicates by incident and destination. The temporary outbox stores the exact mock payload with To, From and Body. The API omits phone numbers. No user-supplied destination is accepted. The trial adapter accepts only an injected mock transport and verified test recipients. It uses the internal-alerts template and falls back to the local log. It never reports delivery. Twilio restricts trial messages to its templates. [Twilio trial SMS API](https://www.twilio.com/docs/usage/trials/try-out-sms)

**Hospitals and ambulances.** Supply latitude and longitude in decimal degrees. Searches default to 10 km. All radii must be above 0 and at most 50 km. Trauma filtering defaults to true. Pre-alerts require a trauma-capable facility, deduplicate by facility and incident and withhold blood group unless sharing is enabled. A simulated card indicates no actual hospital acknowledgement.

Automatic assignment selects the nearest free unit within 50 km. An optional `ambulance_id` selects a particular free unit. Retrying returns the same trip. Each tick advances 1–3600 seconds along the path and clamps at arrival. The unit remains assigned until reset. Positions use [latitude, longitude]. The offline demo uses great-circle distance at a fictional 30 km/h with ETA rounded up to seconds. The optional OpenRouteService adapter converts GeoJSON [longitude, latitude] and falls back when a key or valid route is unavailable. The demo app never supplies a key. Tests inject simulated responses. [Directions API](https://giscience.github.io/openrouteservice/api-reference/endpoints/directions/) and [provider endpoint change](https://ask.openrouteservice.org/t/deprecating-api-openrouteservice-org-in-favour-of-api-heigit-org/7912)

**Errors.** Wrong role keys return 403. Unknown resources return 404 and blocked transitions return 409. These errors use a JSON object with a string `detail`. Missing headers, invalid coordinates, unsupported actions and unexpected body fields return 422 with FastAPI validation details.

## Team integration

This standalone adapter targets the current main checkout while the shared database branch is unavailable. It does not edit the shared app, configuration, migrations, UI, or dashboard. Before integration, map the temporary tables in `app/track_b/demo_db.py` to the team's SQLAlchemy models and replace demo keys with authenticated identities. Replace the single-process lock and SQLite-only partial index with transactional PostgreSQL constraints. Keep the consent, audit and countdown checks. Re-run the tests against that database before attaching the router or broadcasts.

- The backend uses `MODERATE`. The dashboard currently checks `MEDIUM`. Agree on the display mapping before integration.
- The dashboard currently sketches an incident-based pre-alert URL. This contract uses `POST /api/hospitals/{hospital_id}/prealert` with an incident ID in the body.
- The separate starter app at `app.main:app` owns `GET /api/health`. With default demo settings the response is `{"status":"ok","service":"crashlink-backend","demo_mode":true}`. The examples below cover every Track B operation.

## Verified HTTP examples

### Score a detected event

`POST /api/severity`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/severity",
    "json": {
      "impact_g": 5.2,
      "speed_drop_kmh": 60,
      "rollover": false,
      "local_hour": 11,
      "vulnerable_road_user": false
    }
  },
  "status": 200,
  "response": {
    "severity_score": 92,
    "severity_level": "CRITICAL",
    "reasons": [
      "Impact (g) >= 5 (+55)",
      "Speed drop (km/h) >= 60 (+37)"
    ],
    "demo": "DEMO ONLY"
  }
}
```

### Register a volunteer who is initially paused

`POST /api/responders`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/responders",
    "json": {
      "lat": 13.009,
      "lng": 80.224,
      "skills": [
        "cpr"
      ],
      "available": false,
      "consent": true
    }
  },
  "status": 201,
  "response": {
    "demo": "DEMO ONLY",
    "responder_id": "R-0000000000000000",
    "available": false,
    "consent": true,
    "training": "self-declared trained",
    "responder_key": "example-only-key-replace-on-use"
  }
}
```

### Update availability and consent

`PATCH /api/responders/R4`

```json
{
  "request": {
    "method": "PATCH",
    "path": "/api/responders/R4",
    "headers": {
      "X-Demo-Key": "demo-R4"
    },
    "json": {
      "available": false,
      "consent": true
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "responder_id": "R4",
    "available": false,
    "consent": true,
    "training": "self-declared trained"
  }
}
```

### Find eligible volunteers without notifying them

`GET /api/responders/nearby?incident_id=INC-1042&radius_km=0.6`

```json
{
  "request": {
    "method": "GET",
    "path": "/api/responders/nearby?incident_id=INC-1042&radius_km=0.6",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "responders": [
      {
        "demo": "DEMO ONLY",
        "responder_id": "R1",
        "available": true,
        "consent": true,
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
        "training": "self-declared trained",
        "skills": [
          "bleeding_control"
        ],
        "distance_km": 0.397
      }
    ]
  }
}
```

### Notify the two highest ranked volunteers

`POST /api/incidents/INC-1042/beacon`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/incidents/INC-1042/beacon",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    },
    "json": {
      "limit": 2,
      "radius_km": 3
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "incident_id": "INC-1042",
    "notified": [
      "R1",
      "R2"
    ],
    "total_notified": 2,
    "cap": 3
  }
}
```

### Read the invitation before accepting

`GET /api/responders/R1/inbox`

```json
{
  "request": {
    "method": "GET",
    "path": "/api/responders/R1/inbox",
    "headers": {
      "X-Demo-Key": "demo-R1"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "invitation": {
      "demo": "DEMO ONLY",
      "incident_id": "INC-1042",
      "status": "offered",
      "severity_level": "CRITICAL",
      "precision": "approximate",
      "location": {
        "lat": 13.01,
        "lng": 80.22
      },
      "checklist": [
        "This is a drill. Do not travel or contact real emergency services for this alert.",
        "Check for traffic and other hazards before approaching in the scenario.",
        "Obtain consent where possible. Stay within your training.",
        "In a real emergency, contact local emergency services directly."
      ],
      "supplies": []
    }
  }
}
```

### Record R1's response (accept)

`POST /api/responders/R1/respond`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/responders/R1/respond",
    "headers": {
      "X-Demo-Key": "demo-R1"
    },
    "json": {
      "incident_id": "INC-1042",
      "action": "accept"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "incident_id": "INC-1042",
    "status": "accepted",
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
}
```

### Record R2's response (decline)

`POST /api/responders/R2/respond`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/responders/R2/respond",
    "headers": {
      "X-Demo-Key": "demo-R2"
    },
    "json": {
      "incident_id": "INC-1042",
      "action": "decline"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "incident_id": "INC-1042",
    "status": "declined",
    "severity_level": "CRITICAL",
    "precision": "hidden",
    "location": null,
    "checklist": [
      "This is a drill. Do not travel or contact real emergency services for this alert.",
      "Check for traffic and other hazards before approaching in the scenario.",
      "Obtain consent where possible. Stay within your training.",
      "In a real emergency, contact local emergency services directly."
    ],
    "supplies": []
  }
}
```

### Record R1's response (arrived)

`POST /api/responders/R1/respond`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/responders/R1/respond",
    "headers": {
      "X-Demo-Key": "demo-R1"
    },
    "json": {
      "incident_id": "INC-1042",
      "action": "arrived"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "incident_id": "INC-1042",
    "status": "arrived",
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
}
```

### Log consented emergency contact alerts

`POST /api/incidents/INC-1042/alerts`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/incidents/INC-1042/alerts",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    },
    "json": {}
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "incident_id": "INC-1042",
    "alerts": [
      {
        "demo": "DEMO ONLY",
        "contact_id": "C1",
        "channel": "SMS",
        "status": "mock_logged",
        "body": "DEMO ONLY | INC-1042 | CRITICAL | 2025-01-01T11:30:00+05:30 | Area 13.01, 80.22. Simulation. No action required."
      },
      {
        "demo": "DEMO ONLY",
        "contact_id": "C2",
        "channel": "SMS",
        "status": "mock_logged",
        "body": "DEMO ONLY | INC-1042 | CRITICAL | 2025-01-01T11:30:00+05:30 | Area 13.01, 80.22. Simulation. No action required."
      }
    ]
  }
}
```

### Read previously logged alerts

`GET /api/incidents/INC-1042/alerts`

```json
{
  "request": {
    "method": "GET",
    "path": "/api/incidents/INC-1042/alerts",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "incident_id": "INC-1042",
    "alerts": [
      {
        "demo": "DEMO ONLY",
        "contact_id": "C1",
        "channel": "SMS",
        "status": "mock_logged",
        "body": "DEMO ONLY | INC-1042 | CRITICAL | 2025-01-01T11:30:00+05:30 | Area 13.01, 80.22. Simulation. No action required."
      },
      {
        "demo": "DEMO ONLY",
        "contact_id": "C2",
        "channel": "SMS",
        "status": "mock_logged",
        "body": "DEMO ONLY | INC-1042 | CRITICAL | 2025-01-01T11:30:00+05:30 | Area 13.01, 80.22. Simulation. No action required."
      }
    ]
  }
}
```

### Find nearby trauma facilities

`GET /api/hospitals/nearby?lat=13.0067&lng=80.2206&radius_km=3&trauma_only=true`

```json
{
  "request": {
    "method": "GET",
    "path": "/api/hospitals/nearby?lat=13.0067&lng=80.2206&radius_km=3&trauma_only=true",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "hospitals": [
      {
        "lat": 13.01,
        "lng": 80.225,
        "hospital_id": "H1",
        "name": "Demo Guindy Trauma Centre",
        "trauma_capable": true,
        "distance_km": 0.602
      }
    ]
  }
}
```

### Prepare a hospital pre-alert card

`POST /api/hospitals/H1/prealert`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/hospitals/H1/prealert",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    },
    "json": {
      "incident_id": "INC-1042"
    }
  },
  "status": 200,
  "response": {
    "demo": "DEMO ONLY",
    "hospital_id": "H1",
    "incident_id": "INC-1042",
    "occurred_at": "2025-01-01T11:30:00+05:30",
    "severity_level": "CRITICAL",
    "location": {
      "lat": 13.0067,
      "lng": 80.2206
    },
    "blood_group": "O+",
    "status": "simulated"
  }
}
```

### Find available ambulances

`GET /api/ambulances/nearby?lat=13.0067&lng=80.2206&radius_km=3`

```json
{
  "request": {
    "method": "GET",
    "path": "/api/ambulances/nearby?lat=13.0067&lng=80.2206&radius_km=3",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    }
  },
  "status": 200,
  "response": {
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
}
```

### Assign the nearest available unit

`POST /api/ambulances/assign`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/ambulances/assign",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    },
    "json": {
      "incident_id": "INC-1042"
    }
  },
  "status": 200,
  "response": {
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
    "route_source": "straight_line"
  }
}
```

### Advance the simulation by one minute

`POST /api/ambulances/AMB-12/tick`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/ambulances/AMB-12/tick",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    },
    "json": {
      "seconds": 60
    }
  },
  "status": 200,
  "response": {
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
    "route_source": "straight_line"
  }
}
```

### Reject a cancelled incident

`POST /api/incidents/INC-CANCEL/beacon`

```json
{
  "request": {
    "method": "POST",
    "path": "/api/incidents/INC-CANCEL/beacon",
    "headers": {
      "X-Demo-Key": "demo-coordinator"
    },
    "json": {}
  },
  "status": 409,
  "response": {
    "detail": "An active incident with a completed countdown is required"
  }
}
```
