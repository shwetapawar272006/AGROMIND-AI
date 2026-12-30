# AgroMind AI — System Architecture

> **Tagline:** "From Soil to Sale – Empowering Every Farmer with Intelligence."

## 1. High-Level Ecosystem Architecture

AgroMind AI is an end-to-end, database-backed, AI/ML-powered agricultural intelligence and B2B procurement platform built for Indian farmers and agricultural stakeholders.

```mermaid
flowchart TB
    subgraph Clients["Frontend (React 18 + TypeScript + Vite + Tailwind + PWA)"]
        Landing["Public Landing & Demo Portal"]
        FarmerDash["Farmer Dashboard (Offline-capable PWA)"]
        LabDash["Soil Lab Dashboard (QR + OTP + PDF)"]
        BuyerDash["Buyer Dashboard (Matching + Auctions)"]
        TransportDash["Transport & Cold Storage Dashboard"]
        ExpertDash["Agri-Expert & Community Dashboard"]
        AdminDash["Admin & Governance Dashboard"]
    end

    subgraph Realtime["Real-Time Layer"]
        WS["FastAPI WebSockets (Alerts, Auctions, Orders, Chat)"]
    end

    subgraph Backend["FastAPI Modular Monolith (Python)"]
        Auth["JWT Auth + RBAC + Rate Limiting + Audit Logs"]
        CentralEngine["Central AgroMind Decision Engine"]
        CoreModules["14 Core + 13 Extended Feature Routers"]
        MLService["ML Inference & Model Registry Service"]
        NotifService["Notification Engine (In-App, WS, Email/SMS adapters)"]
        ExtInt["External API Integrations (Open-Meteo, NASA POWER, SoilGrids, Sentinel-2 STAC, data.gov.in)"]
    end

    subgraph DataLayer["Persistence & Storage"]
        DB["PostgreSQL (Prod) / SQLite Fallback (Local Dev) + Alembic"]
        Cache["Redis (Prod) / In-Memory TTL Cache Fallback"]
        VectorRAG["TF-IDF / Vector Index + Agricultural Knowledge Base"]
        Models["trained_models/ (Versioned .joblib / .pt / .json)"]
        Datasets["datasets/ (raw, processed, metadata, licenses, reports)"]
    end

    Clients <-->|REST HTTPS/JSON| Backend
    Clients <-->|WebSocket| WS
    Backend <--> DB
    Backend <--> Cache
    Backend <--> MLService
    MLService <--> Models
    Backend <--> VectorRAG
    Backend <--> ExtInt
```

## 2. Role-Based Access Control (RBAC)

| Role | Primary Capabilities |
| :--- | :--- |
| `farmer` | Field boundary mapping, soil lab booking, QR/OTP tracking, crop/fertilizer/irrigation advice, disease/pest AI detection, satellite NDVI monitoring, yield/cost/profit simulation, marketplace listings, reverse auctions, group selling, transport & cold storage booking, AI assistant, expense tracker |
| `lab` | Laboratory profile, incoming sample bookings, QR & OTP verification, sample lifecycle transitions (`Requested` → `Confirmed` → `Sample Collected` → `Testing` → `Report Ready` → `Completed`), report upload & PDF generation |
| `buyer` | Buyer profile (wholesaler/supermarket/restaurant/exporter/processor), smart farmer matching, crop search, purchase requests, price negotiation, reverse auction bidding, group-sell procurement, QR traceability verification, order & payment tracking |
| `transport` | Fleet & vehicle registration, capacity & rate management, logistics cost optimization quotes, pickup/delivery scheduling, status updates & delivery confirmation |
| `expert` | Expert profile, consultation scheduling, farmer query resolution, pest outbreak verification, community advisory |
| `admin` | User & lab verification, dataset & model registry monitoring, marketplace moderation, platform analytics, emergency alert publishing |

## 3. Data Provenance & Transparency Contract

Every data-bearing API response and UI widget carries an explicit `data_source_type` tag:
1. `Live API Data` — Real-time weather forecasts, live STAC satellite catalog queries, live mandi API responses (when API key configured).
2. `Recently Updated Data` — Cached external observations with explicit `fetched_at` timestamp.
3. `Historical Data` — Downloaded archival datasets (e.g., district crop production, historical mandi records, NASA POWER climatology).
4. `Model Prediction` — Outputs from trained ML/DL models with model name, version, confidence/uncertainty, and feature attribution.
5. `Laboratory-Verified Data` — Soil reports uploaded and verified by registered laboratories via QR + OTP workflow.
6. `User-Submitted Data` — Farmer field records, expenses, harvest logs, and community pest sightings (explicitly flagged as `Unverified` until expert/admin review).
7. `Demonstration Data` — Clearly labelled seeded demo accounts, testimonials, and sample transactions for evaluation.

## 4. Tech Stack Mapping

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, Recharts, Leaflet (OpenStreetMap + Sentinel-2 overlay), React Router, Service Worker + IndexedDB offline queue (PWA).
- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Uvicorn, WebSockets, ReportLab (PDF soil/traceability reports), QRCode.
- **ML & Data:** Scikit-learn, XGBoost, LightGBM, Pandas, NumPy, PyTorch / Torchvision / OpenCV (or Pillow + Scikit-learn/PyTorch depending on runtime wheel compatibility, documented accurately), GeoPandas / Shapely / Rasterio (geospatial geometry & NDVI processing).
- **Database & Infra:** PostgreSQL 16 + Redis 7 in Docker (`docker-compose.yml`), portable SQLAlchemy models + Alembic migrations supporting local SQLite fallback when PostgreSQL is unavailable.
