# Soil Sample QR Tracking and Laboratory Workflow

The soil tracking flow is part of the existing FastAPI, SQLAlchemy database, React dashboards, and authenticated notification WebSocket. It uses the configured AgroMind database (`backend/agromind.db` with the default SQLite setup).

## Setup

1. Copy `.env.example` to `.env` and set a private `SECRET_KEY` for any shared or public deployment.
2. Install backend and frontend dependencies as described in `README.md`.
3. Apply migrations from the project root: `cd backend && ../.venv/bin/alembic upgrade head`.
4. Start the app from the project root with `AGROMIND_BACKEND_PORT=8001 AGROMIND_FRONTEND_PORT=5174 ./start.sh`.
5. Open `http://127.0.0.1:5174`; API docs are at `http://127.0.0.1:8001/docs`.

The lifecycle migration revokes older soil QR and OTP credentials because those legacy QR codes included predictable identifiers. Unreported legacy bookings are marked `Expired`; historical reports remain in the database. Farmers can create a new booking for an expired sample.

## Workflow

1. A farmer selects a field and accredited laboratory and books a test. The database stores the sample, booking, history, OTP digest, QR digest, lab assignment, and expiry.
2. The server generates the QR from a random opaque token. Only its HMAC digest is stored; the private QR image is returned to the farmer account. The six-digit OTP is returned once and stored as a keyed digest. Farmers can rotate the OTP before collection; reissuing it also rotates the QR so an old copy is invalidated.
3. A lab or administrator assigns an active `collection_agent` account. Agent accounts can register using the Soil Collection Agent role; they cannot see or change samples unless assigned.
4. The assigned agent scans the QR using a supported device browser camera, or a hardware scanner/manual decoded value. The backend checks the token, expiry, role, assignment and current lifecycle state.
5. The assigned agent enters the farmer's OTP. The browser requests device geolocation at collection time. If permission is denied or no location is available, collection is not recorded. The backend rejects coordinates more than 10 km from the registered field. Successful verification stores the submitted device coordinates, timestamp, collector, and status history. The OTP is one-time and has a five-attempt limit. Browser GPS is device-reported and not cryptographic anti-spoofing proof.
6. The assigned agent marks the sample `In Transit`. The assigned lab receives it and starts testing through the lab dashboard.
7. A lab technician enters the measured N, P, K, pH, organic carbon, electrical conductivity, moisture, zinc, and iron values. The service validates these values, creates a digital PDF from the entered measurements, stores the analysis and recommendations, updates the field's verified soil values, and marks the sample `Report Generated`.
8. The lab can attach its signed source report as a PDF (10 MB maximum). The app checks PDF structure and access authorization; it does not cryptographically verify embedded digital signatures. Generated reports and attachments are stored outside public static folders and can be downloaded only by the report farmer, assigned laboratory, or administrator.

Lifecycle: `Booked → Agent Assigned → Sample Collected → In Transit → Received by Lab → Testing in Progress → Report Generated`.

Farmers can see live status through the authenticated FastAPI notification WebSocket, the full event history, GPS coordinates/map link after collection, and the generated report. Notifications are persisted in the database as well as sent to connected clients.

## API routes

- `POST /api/soil/bookings` — farmer books a test; one-time QR value and OTP returned in this response.
- `POST /api/soil/bookings/{id}/otp` — farmer rotates/reissues OTP before collection.
- `GET /api/soil/agents` — lab/admin views active collection agents.
- `POST /api/soil/bookings/{id}/assign-agent` — lab/admin assigns a collection agent.
- `POST /api/soil/bookings/scan` — authenticated lab/assigned agent/admin verifies QR and sees sample details.
- `POST /api/soil/bookings/{id}/verify-qr-otp` — assigned agent/admin verifies QR + OTP and records required GPS coordinates.
- `POST /api/soil/bookings/{id}/status?status_value=...` — role/state checked transit, lab receipt, and testing transitions.
- `POST /api/soil/bookings/{id}/report` — assigned lab/admin submits measured values and generates the digital report.
- `POST/GET /api/soil/reports/{report_id}/attachment` — lab uploads a signed PDF; farmer/assigned lab/admin downloads it through an authenticated endpoint.
- `GET /api/soil/reports/{report_id}/pdf` — authenticated generated report download for the farmer, assigned lab, or admin.
- `GET /api/soil/bookings` — role-scoped booking status, history, location, and report records; never returns OTP or raw QR token.

## Derived outputs and limitations

The soil screening summary and NPK guidance are explicitly heuristic thresholds based on entered lab measurements, not a replacement for an accredited agronomist's interpretation. Suitable crops are returned only when the existing ML service has verified weather input; otherwise the report says recommendations are unavailable. No soil lab values or GPS coordinates are generated by the app. Camera QR scanning depends on browser `BarcodeDetector`; if unsupported, use a device scanner that types its decoded text into the field.
