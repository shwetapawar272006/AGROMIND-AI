# Project Feature Status

Status as of 2026-12-04:

| Feature | Status | Evidence or remaining dependency |
|---|---|---|
| Backend startup and health | WORKING | FastAPI running at 127.0.0.1:8001; health 200 |
| Frontend startup and API proxy | WORKING | Vite 8 running at 127.0.0.1:5174; page and proxied health 200 |
| SQLite database and migrations | WORKING | Alembic upgraded; records retained after backend restart |
| Authentication/RBAC | WORKING | Live demo farmer login; pytest auth/RBAC passed |
| Crop recommendation | WORKING | Real artifact inference and database write passed |
| Yield/fertilizer/irrigation models | WORKING WITH LIMITS | Inference passed; yield and ET0 errors are documented in model report |
| Disease/pest uploads and inference | WORKING WITH LIMITS | API tests, CNN inference and Grad-CAM passed; disease accuracy 50.55% |
| Weather | WORKING | Live Open-Meteo response verified; outages are represented as unavailable |
| Market history/forecast | PARTIAL | Historical records and model forecast verified; live data.gov.in feed needs `DATA_GOV_API_KEY` |
| Soil sample tracking | WORKING | End-to-end QR/OTP/GPS/status/report persistence test passed; live WebSocket event delivered. SoilGrids remains modelled reference data, not a laboratory result. |
| Marketplace/order workflows | WORKING | Listings/order/payment test and persistent SQLite data verified |
| Local agricultural assistant | WORKING | RAG reply and citations verified |
| External LLM synthesis | BLOCKED BY CREDENTIALS | Neither OpenAI nor Gemini key is configured |
| PostgreSQL/Redis stack | NOT AVAILABLE HERE | Docker and local services absent; app runs with SQLite and memory cache |
| Sentinel-2 observation/NDVI | PARTIALLY VERIFIED | STAC code/sample metadata exist; live assets and valid band data not verified |
| Frontend production performance | WORKING | Route/module lazy loading; largest production chunk 374.63 kB, no size warning |
| Frontend dependency audit | WORKING | `npm audit` reports 0 vulnerabilities |
