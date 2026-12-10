# API Verification Report

The FastAPI app starts on port 8001 in this environment. `/docs` and `/openapi.json` returned HTTP 200; OpenAPI declares 83 paths. The six existing pytest workflows passed after the model compatibility repair.

## Verified

- Health and schema: `/api/health` 200; `/docs` 200; OpenAPI JSON 200.
- Authentication: demo farmer login 200; pytest covers registration, login and role permissions. Missing auth returned 401; incomplete authenticated crop input returned 422.
- Crop inference: live `/api/crops/recommend` returned 200 and persisted a prediction.
- Image endpoints: CNN inference and disease Grad-CAM passed through the existing API tests; invalid `.txt` image upload returned 400.
- Weather: `/api/weather` returned live Open-Meteo data with provider, location and fetch timestamp. The UI/API proxy returned the same service health.
- Market: historical price endpoint returned stored 2017 observations labeled `Historical Data`. Seven-day forecast returned 200 with the portable price and demand models. A crop with no observations returned 503 instead of a fabricated forecast.
- Marketplace/orders/logistics: pytest workflow browsed listings, placed a buyer order, used test-mode payment, and updated transport status. Existing data remained in SQLite after backend restart.
- Soil workflow: pytest covered lab booking/OTP, soil report PDF and history.
- Assistant: response returned 200 with an 847-character local RAG reply and two citations. No external LLM key is configured.
- Admin: pytest covered analytics and model/dataset registries.

## Not fully verified

OpenAPI contains many additional routes; this pass did not individually exercise every route or every invalid payload. Database failure injection, WebSocket authentication/reconnection, all roles’ page navigation, full upload-size boundaries, Sentinel-2 assets/NDVI, SoilGrids response interpretation, and every external service outage path remain unverified. The LLM’s external synthesis path is credential-blocked; its local RAG path works.

Live data.gov.in observations were not retrieved because `DATA_GOV_API_KEY` is unset. No PostgreSQL or Redis service/client was available; the running app uses persistent SQLite and reports its in-memory cache fallback.
