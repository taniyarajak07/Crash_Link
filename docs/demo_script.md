# CrashLink three-minute live demo

**DEMO ONLY:** All people, coordinates, alerts, hospitals and vehicles in this
script are fictional. Do not contact real emergency services or send a real
message during the pitch.

## What is on stage

Keep three surfaces ready before the timer starts:

1. **CrashLink mobile injector:** the Flutter app showing `Simulate Crash
   (Demo)`.
2. **Taniya's dashboard:** `http://127.0.0.1:8080/login.html`, already logged
   in with **Continue as Demo User (Instant)**.
3. **Track B operator tab/terminal:** `http://127.0.0.1:8765/docs` or the
   prepared `curl.exe` commands below. This surface shows the Beacon,
   hospital, ambulance and SMS-simulation steps.

The current checkout has two intentionally separate demo stores: Core on port
`8000` powers the mobile-to-dashboard incident, and Track B on port `8765`
starts with the downstream fixture `INC-1042`. Use the Core incident card for
the first dashboard moment and `INC-1042` for the downstream Track B calls.

## One-time setup before the pitch

Run each command in its own terminal from `backend/` unless noted otherwise.
The Track B process seeds a fresh in-memory fixture set every time it starts.

```bash
# Terminal 1: mobile + Taniya dashboard API
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Beacon, hospital and ambulance demo API
python -m uvicorn app.track_b_demo:app --host 127.0.0.1 --port 8765

# Terminal 3: serve dashboard/ from the dashboard directory
cd ../dashboard
python -m http.server 8080
```

Open the dashboard and mobile app. For a laptop-only pitch, the mobile
injector can run in Chrome:

```bash
cd mobile
flutter run -d chrome --dart-define=API_BASE_URL=http://127.0.0.1:8000
```

For an Android emulator, use
`--dart-define=API_BASE_URL=http://10.0.2.2:8000`. For a physical phone, use
the pitch laptop's LAN address and bind the Core server to `0.0.0.0`.

Before the audience arrives, restart both FastAPI processes once. Confirm that
the dashboard feed says `DEMO ONLY • Live` or `Reconnecting`, and keep the
Track B tab on `INC-1042` commands. If a previous run left a Core incident on
the dashboard, restart the Core process so the first new card is obvious.

## The three-minute script

### 0:00–0:15 — Frame the problem

**Operator:** Show the dashboard map and the empty/quiet incident list.

**Say:**

> “CrashLink turns a suspected crash into a privacy-aware response chain. This
> is a synthetic, DEMO ONLY run: the driver gets a chance to cancel, responders
> get only an approximate location until they pass a safety gate, and the
> hospital and ambulance steps are simulated.”

### 0:15–0:30 — Simulate a severe crash

**Operator:** On the mobile injector, tap **Simulate Crash (Demo)** once. This
uses the `realCrash` scenario: synthetic 6 g impact, a 65 km/h to 0 km/h speed
change, and a rotation spike. Do not tap again while the detector is guarded.

**Show:** The mobile state changes to **Possible impact** and the dashboard is
still waiting; no incident should exist before the cancel window finishes.

**Say:**

> “The detector is using the same gates as the device path: impact, prior
> motion, post-impact stop and an optional rotation flag. This is not a real
> sensor reading or a clinical decision.”

### 0:30–0:45 — Show the 12-second cancel window

**Operator:** Point the audience at the mobile countdown. Let the loud alert,
vibration/notification and TTS play. Keep the **I'm OK (Cancel)** button
visible; do not press it in the main run.

**Say:**

> “The user has a 12-second cancel window—inside the requested 10-to-15-second
> range. A genuine phone drop is treated differently: the `phoneDrop` synthetic
> path has no qualifying moving-before-impact evidence, so it expires as
> `IGNORED_DROP` instead of opening this alert countdown.”

**If the audience asks to see cancellation:** Press **I'm OK (Cancel)**, point
out **Simulation cancelled**, restart the mobile demo state if necessary, and
run the main sequence again. Do not claim an incident was created from the
cancelled run.

### 0:45–1:00 — Let the countdown finish and show Taniya's dashboard

**Operator:** Let the countdown reach zero. The mobile app posts the evidence
to Core; the dashboard receives the `incident_created` WebSocket event. Select
the new card in Taniya's incident list.

**Show:** The red **CRITICAL** severity badge, sensor summary, map pin, and
**Golden hour • T+00s** anchor. The live clock may already read approximately
`T+12s`, because the 12-second cancel window is included in elapsed time; point
out that the golden-hour clock is anchored at detection, not at a later manual
dispatch action.

**Say:**

> “The alert is now confirmed. Taniya sees the severity badge and the golden
> hour timeline immediately, with the evidence that produced the synthetic
> category visible beside it.”

### 1:00–1:35 — Bystander Beacon and Scene Safety Gate

Use the Track B operator tab or terminal for fixture `INC-1042`.

**Operator:** Dispatch one first-aid volunteer:

```powershell
curl.exe -sS -X POST http://127.0.0.1:8765/api/incidents/INC-1042/beacon -H "X-Demo-Key: demo-coordinator" -H "Content-Type: application/json" --data-raw '{\"limit\":1,\"radius_km\":3,\"preferred_role\":\"FIRST_AID\"}'
```

Open the volunteer inbox before acceptance:

```powershell
curl.exe -sS http://127.0.0.1:8765/api/responders/R1/inbox -H "X-Demo-Key: demo-R1"
```

**Show:** `precision: "approximate"`, a location displaced by roughly 200 m,
and the `checklist` headed by the Scene Safety Gate items: drill notice,
traffic/hazard check, consent/training boundary, and real-emergency disclaimer.

**Say:**

> “Before acceptance, the volunteer gets an area-sized location, not the exact
> crash pin. The safety checklist is a deliberate gate: check traffic, obtain
> consent where possible and stay within training.”

Accept only after showing the checklist:

```powershell
curl.exe -sS -X POST http://127.0.0.1:8765/api/responders/R1/respond -H "X-Demo-Key: demo-R1" -H "Content-Type: application/json" --data-raw '{\"incident_id\":\"INC-1042\",\"action\":\"accept\",\"scene_safety_checked\":true}'
```

**Show:** `status: "accepted"`, `precision: "exact"`, and the exact incident
coordinates. The response also reveals nearby simulated supplies.

**Say:**

> “Only after the volunteer accepts and confirms the Scene Safety Gate does the
> system reveal the exact location.”

### 1:35–2:05 — Hospital pre-alert card

**Operator:** Send the pre-alert to the seeded trauma-capable hospital:

```powershell
curl.exe -sS -X POST http://127.0.0.1:8765/api/hospitals/H1/prealert -H "X-Demo-Key: demo-coordinator" -H "Content-Type: application/json" --data-raw '{\"incident_id\":\"INC-1042\"}'
```

**Show:** The simulated hospital card for **Demo Guindy Trauma Centre**, the
`CRITICAL` severity, `T+NNs` timeline, injury hints, blood-group sharing state,
and readiness checklist.

**Say:**

> “The hospital gets a structured pre-alert card rather than an unstructured
> phone call: what is known, what is still unknown, and which readiness checks
> the receiving team should confirm.”

### 2:05–2:40 — Assign the ambulance and tick the route/ETA

**Operator:** Assign the nearest seeded ambulance and advance the simulation in
visible ticks:

```powershell
curl.exe -sS -X POST http://127.0.0.1:8765/api/ambulances/assign -H "X-Demo-Key: demo-coordinator" -H "Content-Type: application/json" --data-raw '{\"incident_id\":\"INC-1042\",\"ambulance_id\":\"AMB-12\"}'

curl.exe -sS -X POST http://127.0.0.1:8765/api/ambulances/AMB-12/tick -H "X-Demo-Key: demo-coordinator" -H "Content-Type: application/json" --data-raw '{\"seconds\":60}'

curl.exe -sS -X POST http://127.0.0.1:8765/api/ambulances/AMB-12/tick -H "X-Demo-Key: demo-coordinator" -H "Content-Type: application/json" --data-raw '{\"seconds\":60}'
```

**Show:** `ambulance_id`, `status: "en_route"` or `"arrived"`, the decreasing
`eta_seconds`, the moving `position`, and `route_source`.

**Say:**

> “The route and ETA are reproducible simulation ticks. We can demonstrate
> progress without pretending that an ambulance was dispatched.”

### 2:40–3:00 — Close with the safety boundary

**Say:**

> “The complete chain is detection, cancel protection, severity, privacy-gated
> community help, hospital readiness and transport coordination. Every item on
> screen is marked DEMO ONLY; this build does not replace emergency services.”

Leave the dashboard on the selected incident and the last ambulance response
visible for questions.

## Exact fallback steps

### If Wi-Fi or the network link is down

1. Stop using a physical phone and switch to the laptop-only injector:

   ```bash
   cd mobile
   flutter run -d chrome --dart-define=API_BASE_URL=http://127.0.0.1:8000
   ```

2. Keep the Core server, Track B server and dashboard static server on the same
   laptop. Open `http://127.0.0.1:8080/login.html` and use the local dashboard.
3. Use `127.0.0.1` for all Track B commands above. The detector, countdown,
   TTS, Beacon responses, hospital card and ambulance ticks are local.
4. If the external map or icon CDN is unavailable, continue with the incident
   list and detail panel; say, “The coordination data is local; map tiles are a
   presentation layer.” Use the Track B JSON responses for the Beacon,
   hospital and ambulance visuals.
5. If a local process was not started, the fully offline downstream rehearsal
   is:

   ```bash
   cd backend
   python -m app.utils.run_demo
   ```

   It exercises severity, Beacon, simulated SMS, hospital pre-alert and
   ambulance ticks without requiring Wi-Fi, Twilio or OpenRouteService.

### If Twilio is down or credentials are unavailable

1. Do not retry a real SMS during the pitch and do not say “delivered.” The
   seeded contacts are mock-only, so the normal result is `status: "mock_logged"`.
2. To show the compact low-bandwidth fallback explicitly, run:

   ```powershell
   curl.exe -sS -X POST http://127.0.0.1:8765/api/incidents/INC-1042/alerts -H "X-Demo-Key: demo-coordinator" -H "Content-Type: application/json" --data-raw '{\"mode\":\"LOW_BANDWIDTH_SMS_FALLBACK\"}'
   ```

3. Point to the recorded outbox body and say, “The fallback is captured for
   retry; no message was sent.” If a configured provider call fails, the demo
   records `mock_logged` with `mock_reason: "provider_error"` instead of
   claiming delivery.

### If OpenRouteService is down or has no API key

1. Restart Track B without an ORS key, or leave `ORS_API_KEY` blank:

   ```powershell
   $env:ORS_API_KEY = ""
   python -m uvicorn app.track_b_demo:app --host 127.0.0.1 --port 8765
   ```

2. Repeat the ambulance assignment and tick commands. The service falls back
   to a deterministic straight-line route and still returns `eta_seconds`,
   position updates and route ticks.
3. Point to `route_source: "straight_line"` and say, “Road routing is
   unavailable, so the demo keeps the coordination workflow alive with a
   clearly labelled fallback estimate.” Never present the straight-line ETA as
   a real traffic ETA.

## Reset after a rehearsal

Stop and restart both FastAPI processes. This clears the Core in-memory
incidents and reseeds Track B's `INC-1042`, volunteers, hospital and ambulance
fixtures. Refresh the dashboard and leave the mobile injector in its idle state.
