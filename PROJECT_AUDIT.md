# AgroMind AI Project Audit

Audit updated 2026-12-04 after runtime installation and tests. Statuses reflect observed checks, not just source presence.

| Module | Frontend | Backend | Database | ML Model | External API | Status |
|---|---|---|---|---|---|---|
| Runtime/startup | Vite 8 page and proxy return 200 | Uvicorn running on 8001 | SQLite | Eight artifacts loaded/inferred | — | WORKING |
| Auth/RBAC | Auth flow/build present | Live demo login; registration/RBAC tests pass | 26 seeded users | — | — | WORKING |
| Crop recommendation | Form connected | Live inference/persistence pass | Prediction row stored | NumPy decision tree v1.1.0 | Live weather optional when inputs omitted | WORKING |
| Yield/fertilizer/irrigation | Agronomy module wired | Service inference pass | Yield/irrigation persistence covered by API workflow | Portable tabular models v1.1.0 | Weather live for irrigation | WORKING WITH LIMITS |
| Disease/pest | Upload flows present | API inference tests pass; disease Grad-CAM generated | Disease history is persisted by endpoint | CNNs load; disease accuracy 50.55%, pest 86.67% | — | WORKING WITH LIMITS |
| Weather | Page/API proxy verified | Live Open-Meteo result verified; explicit unavailable fallback | In-memory/Redis optional cache | — | Open-Meteo live | WORKING |
| Soil sample tracking | Farmer booking, browser QR camera, collection-agent and lab dashboards | One-time hashed QR/OTP, assigned-agent GPS collection, guarded lifecycle transitions, generated lab report, audit history, persistent notifications/WebSocket | SQLite migrations and persistence; raw QR/OTP values not stored | Crop recommendations only when verified weather is available | SoilGrids is separate modelled reference and not a lab result | WORKING (QR-to-report tested); SoilGrids live interpretation remains unverified |
| Mandi prices | Historical list/forecast UI exists | Historical endpoint and 7-day forecast verified | 480 stored observations | Price + demand v1.1.0 | Live data.gov.in key absent | PARTIALLY WORKING; live source BLOCKED BY CREDENTIALS |
| Marketplace/orders | Browse and offer UI exists | Order/payment/logistics workflow tests pass | SQLite orders persisted across restart | — | Test payment mode | WORKING |
| AI assistant | Chat UI exists | Local retrieval reply/citations verified | Chat persistence route | RAG corpus | External LLM keys absent | WORKING LOCALLY; EXTERNAL LLM BLOCKED BY CREDENTIALS |
| Decision engine | Module code-split | Existing decision/agronomy pytest passes | Crop plan/activity models | Crop/yield/market inference | Live weather required | WORKING WITH ESTIMATE LIMITS |
| Sentinel-2 | Map component present | STAC service exists | Observation model | NDVI only with valid red/NIR assets | Live result/bands not verified | PARTIALLY WORKING |
| PostgreSQL/Redis | — | Compose configuration exists | App uses persistent SQLite here | — | Services unavailable locally | NOT AVAILABLE IN THIS ENVIRONMENT |
| Automated checks | Vitest 3/3; build passed | Pytest 6/6 | Migration/seed/restart checked | 8 inference checks passed | Open-Meteo tested; credentialed feeds blocked | WORKING; see reports |

## Repairs made during runtime verification

- Installed the backend dependency set and Vitest in the project environment after network access was enabled.
- Corrected the SQLite example so startup, Alembic and seeding all use the same absolute project database path.
- Added a migration and SQLAlchemy fields for model training-data provenance.
- Capped XGBoost below v3 for the legacy training script. Replaced unstable XGBoost pickle artifacts with six portable NumPy models trained from existing splits; updated model registry and database rows.
- Required seven actual historical prices and a real arrivals observation before generating price/demand forecasts.
- Added route/module lazy loading and updated Vite’s chunk configuration. Largest emitted chunk is 374.63 kB.
- Upgraded Vite/Vitest/React Router to audit-fixed versions; `npm audit` now reports zero vulnerabilities.
