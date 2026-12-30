# Final Test Report

Date: 2026-12-07

## Passed

- Backend test suite: **7 passed**, 1 Starlette/httpx deprecation warning. The full run used network access for the existing Open-Meteo-dependent decision-engine test.
- Frontend Vitest: **3 passed**.
- Frontend TypeScript/production build: passed; largest chunk 374.63 kB, no chunk-size warning.
- Frontend dependency audit: last successful run reported **0 vulnerabilities**. A fresh audit could not reach `registry.npmjs.org` in this run, so no new advisory result was available.
- Python requirements installed in `.venv`; Alembic initial and provenance migrations applied; demo seed succeeded.
- Eight model artifacts loaded and inference succeeded (details in `MODEL_VERIFICATION_REPORT.md`).
- Soil workflow integration verified on the persistent SQLite database: booking, QR digest verification, OTP attempt/replay rejection, agent role and assignment, 10 km GPS radius enforcement and coordinate persistence, farmer-owned history access, each lifecycle transition, lab-entered measurements, private generated PDF, private lab-PDF attachment upload/download authorization, and history persistence. Embedded digital signatures are not cryptographically verified.
- Soil WebSocket notification delivery tested; status notifications include booking metadata and are dispatched from synchronous FastAPI worker threads to connected clients.
- Database migrations through `d17a6ce48b30` are applied. Legacy predictable QR tokens were revoked, and synthetic demo soil bookings, reports, and measurements were removed from demo accounts.
- Live backend: `/api/health` 200, `/docs` 200, OpenAPI 200 with 83 paths.
- Live frontend: HTTP 200; proxied health returned backend health JSON.
- Live Open-Meteo weather response returned actual observations with timestamp and provider.
- Historical market endpoint returned stored, correctly labeled 2017 observations; price/demand forecast returned seven values.
- Authentication and crop inference passed against the running server. Invalid auth returned 401, incomplete authenticated request 422, invalid file type 400, and no-history forecast 503.
- Assistant RAG returned a reply with citations.
- Backend restart preserved seeded users, market rows, model registry, prior crop recommendations and orders in `backend/agromind.db`.
- Startup and health scripts recognized the running app on ports 8001 and 5174.

## Resolved failures observed during work

- PyPI DNS initially failed in the sandbox; authorized package access later installed all requirements from PyPI.
- Legacy XGBoost pickle restore segfaulted. Six tabular artifacts were retrained from local splits with NumPy models; all eight models then passed inference.
- First demo seed attempt rejected new model provenance keys; migration/model fields were added and the seed then succeeded.
- Vite/Vitest/React Router had 8 reported npm vulnerabilities. Compatible versions were upgraded; the final audit is clean.
- Old soil seed data included a fixed OTP and synthetic laboratory values. The seed path no longer creates them; migrations revoke old QR/OTP credentials and remove synthetic demo soil bookings, reports, readings, and QR image files.

## Blocked or not verified

- Live data.gov.in market feed: `DATA_GOV_API_KEY` is not configured. Only stored historical records and forecasts from those observations were verified.
- External OpenAI/Gemini answer synthesis: no provider key configured; local retrieval assistant works.
- PostgreSQL, Redis and Docker: unavailable on this host. The app was verified with persistent SQLite and in-memory cache fallback.
- Sentinel-2 live scenes/assets and NDVI, SoilGrids response interpretation, WebSocket reconnect behavior, database failure injection, camera scanning across device/browser combinations, and every OpenAPI path were not individually verified.
- Collection geolocation requires a browser with permission and is captured only from the collection device; it was verified through the backend workflow using explicit test coordinates, not a physical field visit.
- Soil health score and nutrient suggestions are labeled screening guidance; they are not certified agronomist advice. Model crop suggestions are withheld when verified weather inputs are unavailable.
- Pytest emitted one upstream deprecation warning from Starlette’s use of httpx; tests passed.
