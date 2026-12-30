# Feature Verification Report

Report date: 2026-12-09

| Feature group | Status | Current evidence / limitation |
|---|---|---|
| React/Vite app | Verified build | Production build passed; lazy-loaded dashboard modules compile |
| Frontend service tests | Verified | 3 tests passed |
| FastAPI application | Partially verified | Existing API and prior API verification report; this run's backend test suite is 6/7 |
| Decision engine | Limited by weather availability | Current backend test receives honest 503 when Open-Meteo is unavailable and no cached observation exists |
| Authentication, RBAC, SQLite persistence | Prior verification available | See `FINAL_TEST_REPORT.md`; current full persistence workflow was not rerun |
| ML inference | Prior verification available | Eight model checks and held-out metrics are in `MODEL_VERIFICATION_REPORT.md`; not all models rerun today |
| Disease / pest recommendations | Limited | Detection is present; disease performance is weak and verified crop-specific pesticide label knowledge is not established |
| Live mandi | Credential-dependent | Historical data is not live; `DATA_GOV_API_KEY` required for configured feed |
| External LLM | Credential-dependent | Local RAG available; external synthesis needs an LLM provider key |
| Satellite NDVI | Not fully verified | Need actual scenes, cloud cover and valid band assets to establish current NDVI |
| Browser camera / mobile | Not verified | Requires testing across actual device/browser permissions |
| PostgreSQL/Redis production | Not verified | No Docker-backed run in this environment |
| Dataset acquisition | Not performed in this pass | Existing repository inventory only; no claim of new downloads |
