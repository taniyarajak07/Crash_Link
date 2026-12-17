# CrashLink Architecture

Flutter App (sensors + cancel timer + TTS)
  -> FastAPI Backend (severity rules, alerts, Bystander Beacon, hospital pre-alert)
  -> PostgreSQL (users, incidents, alerts, responders, hospitals, audit logs)
  -> Responder/Hospital Dashboard (HTML/CSS/JS + Leaflet map)

Rules:
- App detects; backend coordinates; dashboard displays.
- Severity/alerting is rule-based; AI is advisory only.
- All alerts are DEMO-labeled. No real dispatch.