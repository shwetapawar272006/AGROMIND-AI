# AgroMind AI API Documentation

Base URL for local development: `http://127.0.0.1:8001`. Swagger: `/docs`; OpenAPI: `/openapi.json`. Most operations require `Authorization: Bearer <access_token>` and role checks.

## Soil Sample Tracking

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/api/soil/labs/nearby?lat=...&lon=...` | public | Find accredited labs by distance |
| POST | `/api/soil/bookings` | farmer | Confirm booking; issues sample ID, QR image, one-time QR token and OTP |
| GET | `/api/soil/bookings` | farmer, assigned lab, assigned agent, admin | Role-scoped status, history, GPS and report; never includes OTP or raw QR token |
| POST | `/api/soil/bookings/{id}/otp` | owning farmer, admin | Rotate a pickup OTP before collection |
| GET | `/api/soil/agents` | lab, admin | List active collection agents for assignment |
| POST | `/api/soil/bookings/{id}/assign-agent` | assigned lab, admin | Assign collection agent and advance status |
| POST | `/api/soil/bookings/scan` | lab, assigned agent, admin | Verify QR authenticity/expiry and return permitted sample summary |
| POST | `/api/soil/bookings/{id}/verify-qr-otp` | assigned agent, admin | Verify one-time OTP and record device GPS coordinates and timestamp |
| POST | `/api/soil/bookings/{id}/status?status_value=...` | assigned agent or lab, admin | Advance only permitted transit, receipt, or testing transitions |
| POST | `/api/soil/bookings/{id}/report` | assigned lab, admin | Submit measured parameters and generate a stored PDF/digital report |
| POST | `/api/soil/reports/{report_id}/attachment` | assigned lab, admin | Upload a lab PDF (PDF structure checked, 10 MB limit, private storage) |
| GET | `/api/soil/reports/{report_id}/attachment` | report farmer, assigned lab, admin | Authenticated private attachment download |
| GET | `/api/soil/reports/{report_id}/pdf` | report farmer, assigned lab, admin | Authenticated generated report download |
| GET | `/api/soil/fields/{field_id}/evolution` | authenticated | Soil report timeline and changes |

Lifecycle: `Booked → Agent Assigned → Sample Collected → In Transit → Received by Lab → Testing in Progress → Report Generated`.

The QR token is random and only its HMAC digest is persisted. The OTP is returned once and stored as a keyed digest. Wrong OTP attempts are limited, OTP cannot be reused, and QR scan/collection requires an authenticated assigned role. Collection GPS is mandatory; the API accepts coordinates submitted by the browser's device location call and stores the collection timestamp. Status history, audit events, and farmer notifications are persisted. Connected clients receive notification events over `/api/notifications/ws/{access_token}`. Lab attachments are checked as complete PDFs but their embedded digital signatures are not cryptographically verified by the application.

Report parameters (N, P, K, pH, organic carbon, EC, moisture, zinc, iron) are required from the laboratory; the UI has no preset lab results. The server generates a PDF and stores screening notes/recommendations. Crop recommendations are returned only when the existing model gets verified weather inputs; otherwise the response explains their unavailability.

## Other verified routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | App/database/cache health |
| POST | `/api/auth/register` | Register farmer/lab/collection agent/buyer/transport/expert |
| POST | `/api/auth/login` | Login and get bearer tokens |
| POST | `/api/crops/recommend` | Crop model inference |
| POST | `/api/yield/predict` | Yield model inference |
| POST | `/api/disease/detect` | Disease image inference |
| POST | `/api/pests/detect` | Pest image inference |
| GET | `/api/weather?lat=...&lon=...` | Open-Meteo weather or explicit unavailable/cached response |
| GET | `/api/market/prices` | Stored historical market data and optional live feed |
| GET | `/api/market/forecast` | Price/demand model forecast with sufficient stored history |

See Swagger for remaining routes. Not all OpenAPI paths have been individually exercised. See `API_VERIFICATION_REPORT.md` for other direct checks and limitations.
