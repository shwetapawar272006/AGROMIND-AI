# AgroMind AI — Intelligent Agriculture, Predictive Farming & Digital Marketplace

> **“From Soil to Sale – Empowering Every Farmer with Intelligence.”**

AgroMind AI is an end-to-end, database-backed AgriTech ecosystem built for Indian farmers, soil testing laboratories, agricultural buyers, transport providers, and agricultural experts.

---

## Key Capabilities
- **Central AgroMind AI Decision Engine:** Translates farmer constraints (e.g., *"2 acres, limited water, ₹40,000 budget"*) into an explainable crop, yield, cost, market, buyer, and logistics plan.
- **14 Core Modules + 13 Extended Innovations:**
  - Multi-Factor Crop Recommendation (XGBoost, Random Forest, Decision Tree, SVM)
  - Soil Sample Tracking (one-time QR + OTP, agent assignment, device GPS, audited status history, WebSocket notifications, lab-entered results and generated PDF)
  - Sentinel-2 L2A STAC Satellite Monitoring (real acquisition dates & cloud cover %)
  - Leaf Disease Detection CNN (MobileNetV2 + real PyTorch Grad-CAM heatmaps)
  - Pest Detection CNN + 25 km Spatial Community Outbreak Map
  - Live Open-Meteo Weather & Crop-Specific Advisor
  - Smart Irrigation, Water Budget Simulator & ESP32/Arduino IoT Telemetry
  - AI Fertilizer & Organic Nutrient Management
  - Chronological Crop Yield Prediction & Cultivation Cost/Profit Simulator
  - AGMARKNET Mandi Intelligence & Chronological AI Price/Demand Forecasting
  - B2B Procurement Marketplace (Intelligent Buyer Matching, WebSocket Reverse Auctions, 3-Farmer Group Selling, Test-Mode Payments, QR Traceability)
  - Logistics Cost Optimizer & Cold Storage Discovery
  - Multilingual AI Assistant (English, Hindi, Kannada, Marathi) with RAG, Voice STT/TTS & Personal Farming Memory
  - Crop Rotation, Harvest Prediction, Post-Harvest Advisory, Gov Schemes, Crop Insurance Risk Assistant, Expense Tracker, Expert Connect, Community Network & Offline PWA Mode

---

## Quick Start (Local Development)

### 1. Backend & ML Setup
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
.venv/bin/python -m pip install -r backend/requirements.txt
cp .env.example .env

# Acquire datasets, validate, preprocess, and train models (optional if trained_models/ is already populated)
python scripts/download_datasets.py
python scripts/validate_datasets.py
python scripts/preprocess_datasets.py
python scripts/retrain_portable_models.py
python scripts/evaluate_models.py

# Migrate database & seed 25 demo accounts + historical AGMARKNET records
cd backend
../.venv/bin/python -m alembic upgrade head
cd ..
.venv/bin/python scripts/seed_demo.py

# Start both local services (uses SQLite by default; no Docker required)
./start.sh
```

Open `http://127.0.0.1:5174`; API docs: `http://127.0.0.1:8001/docs`. These are the default ports used by `./start.sh`. Check both services with `./health_check.sh` and stop them with `./stop.sh`. For a fresh install, use `npm ci` (the lockfile includes Vitest).

### 3. Docker Production Stack (PostgreSQL 16 + Redis 7 + FastAPI + Nginx)
```bash
docker-compose up --build
```

---

## Demo Evaluator Credentials
All seeded demonstration accounts share password **`AgroDemo@2026`**:
- **Farmer:** `farmer1@agromind.in` (Ramesh Gowda, Mandya) through `farmer10@agromind.in`
- **Soil Lab:** `lab1@agromind.in` (Mandya KVK Lab) through `lab3@agromind.in`
- **Buyer:** `buyer1@agromind.in` (FreshHarvest Supermarkets) through `buyer5@agromind.in`
- **Transport:** `transport1@agromind.in` through `transport3@agromind.in`
- **Expert:** `expert1@agromind.in` through `expert3@agromind.in`
- **Admin:** `admin@agromind.in`

---

## Runtime verification

See `PROJECT_AUDIT.md`, `FINAL_TEST_REPORT.md`, `MODEL_VERIFICATION_REPORT.md`, `API_VERIFICATION_REPORT.md`, `RUNTIME_SETUP_GUIDE.md`, `PROJECT_FEATURE_STATUS.md`, and `SOIL_SAMPLE_TRACKING_GUIDE.md` for current verified status and limitations. Seed accounts contain no synthetic laboratory values or sample OTP.

## Documentation
- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [DATASET_ACQUISITION_PLAN.md](docs/DATASET_ACQUISITION_PLAN.md)
- [FEATURE_DEPENDENCY_MAP.md](docs/FEATURE_DEPENDENCY_MAP.md)
- [ROADMAP.md](docs/ROADMAP.md)
- [DATASET_GUIDE.md](DATASET_GUIDE.md)
- [MODEL_PERFORMANCE.md](MODEL_PERFORMANCE.md)
