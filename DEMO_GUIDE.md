# AgroMind AI Demo Guide

## Start the existing project

From the project root, run `AGROMIND_BACKEND_PORT=8001 AGROMIND_FRONTEND_PORT=5174 ./start.sh`. This runs database migrations, starts FastAPI and Vite, and keeps the existing SQLite database. Open `http://127.0.0.1:5174`; API docs are at `http://127.0.0.1:8001/docs`. Check `./health_check.sh` and stop with `./stop.sh`.

## Demo accounts

The local seed accounts share password `AgroDemo@2026`:

- Farmer: `farmer1@agromind.in`
- Soil labs: `lab1@agromind.in` through `lab3@agromind.in`
- Buyer: `buyer1@agromind.in`
- Transport: `transport1@agromind.in`
- Admin: `admin@agromind.in`

No soil report, collection location, sample collection, or reusable OTP is pre-seeded. Register a separate **Soil Collection Agent** account to demonstrate agent work. Demo credentials are for local evaluation only.

## End-to-end soil tracking demonstration

1. Sign in as the farmer, create/select a field, open Soil Labs, and book an accredited lab. The response creates a unique sample ID and QR code. The farmer dashboard shows the QR image and pickup OTP; the OTP is only revealed once in that session. Use “Issue a pickup OTP” if it needs rotation.
2. Register a Soil Collection Agent account, then sign in to the lab account. Open the booking and assign the active collection agent from the selector. If the farmer reissues pickup credentials, the old QR is revoked along with the old OTP.
3. Sign in as the assigned agent. Scan the sample QR with the browser camera where supported or a device QR reader. Enter the farmer's OTP and allow device location. If location is denied, collection is rejected and no GPS point is saved.
4. Agent records `In Transit`. The lab signs in, scans/authenticates the QR, records `Received by Lab`, then `Testing in Progress`.
5. Enter the values from the real laboratory measurement sheet. The app validates the entries, records an audit event, generates the digital report PDF, updates field soil data, and marks `Report Generated`. Upload the lab's signed PDF attachment if one is provided.
6. The farmer sees each status event live through WebSocket notifications and the booking history; after collection they can open the recorded map location and download the report.

Status sequence: `Booked → Agent Assigned → Sample Collected → In Transit → Received by Lab → Testing in Progress → Report Generated`.

## Other workflows

- Farmer: crop recommendation, weather, leaf diagnosis, yield estimate, marketplace listing.
- Buyer: browse actual stored listings and submit an offer/request.
- Admin: review platform analytics and registries.
- AI: model predictions should be treated according to limits in `MODEL_PERFORMANCE.md`.

## Data limitations

The sample test measurements are never prefilled. Soil screening and fertilizer suggestions are labeled as rule-based guidance. Suitable crop ML recommendations require verified weather inputs; if unavailable the report says so. GPS is captured from the device only after permission. Live data.gov.in requires `DATA_GOV_API_KEY`; market records already stored locally are historical. PostgreSQL/Redis/Docker are optional for local SQLite development. See `FINAL_TEST_REPORT.md` and `SOIL_SAMPLE_TRACKING_GUIDE.md`.
