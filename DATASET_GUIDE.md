# AgroMind AI — Dataset Guide

This document describes every dataset acquired, validated, preprocessed, and integrated into AgroMind AI.
All checksums, record counts, and metadata are also stored in `datasets/metadata/dataset_registry.json` and the database `dataset_registry` table.

---

## 1. Automated Acquisition & Preprocessing Commands

```bash
# 1. Download curated open datasets (or pass --full for all 28 PlantDoc classes & 2008-2017 Agmarknet)
python scripts/download_datasets.py

# 2. Validate SHA-256 checksums, CSV schemas, missing values, duplicates, and image readability
python scripts/validate_datasets.py

# 3. Clean, normalize units, engineer lag/climate features, and create leakage-free train/val/test splits
python scripts/preprocess_datasets.py

# 4. Train all 8 ML & Deep Learning models
python scripts/train_models.py

# 5. Generate MODEL_PERFORMANCE.md from actual test metrics
python scripts/evaluate_models.py

# 6. Incremental live weather & optional data.gov.in mandi refresh
python scripts/update_data.py
```

---

## 2. Dataset Catalogue

| # | Dataset Name | Original Source | License | Local Raw Location | Records | Features & Target | Preprocessing | ML Model Using It |
| :- | :--- | :--- | :--- | :--- | -: | :--- | :--- | :--- |
| 1 | **Crop Recommendation Dataset (NPK & Climate)** | [Suryam-2023 Mirror](https://raw.githubusercontent.com/Suryam-2023/Crop-and-Fertilizer-Recommendation-System/main/Crop_recommendation.csv) | CC0 / Public Domain | `datasets/raw/crop_recommendation/Crop_recommendation.csv` | 2,200 | `N, P, K, temperature, humidity, ph, rainfall` → `label` (22 crops) | Deduplication + 70/15/15 stratified split | Module 1: Crop Recommendation (XGBoost, RF, DT, SVM) |
| 2 | **Crop Water Availability & Season** | [AnnSenina Mirror](https://raw.githubusercontent.com/AnnSenina/python_hse_2024/main/data/Crop_recommendation.csv) | CC0 / Educational | `datasets/raw/crop_recommendation/Crop_water_season.csv` | 1,400 | `temperature, humidity, ph, water availability, season` → `label` | Schema-validated reference | Module 1 & 7 Water/Season Scoring |
| 3 | **India District-wise Crop Production** | [data.gov.in / Vishnukurra101 Mirror](https://raw.githubusercontent.com/Vishnukurra101/crop-production-india/main/crop_production.csv) | GODL-India | `datasets/raw/crop_production/crop_production.csv` | 246,091 | `State_Name, District_Name, Crop_Year, Season, Crop, Area` → `Production` (`yield_tonnes_per_ha`) | Outlier filtering (`yield <= 120 t/ha`), NASA POWER climate join, chronological split (`<=2010` / `2011-12` / `>=2013`) | Module 9: Crop Yield Prediction |
| 4 | **Fertilizer Prediction Dataset** | [Suryam-2023 Mirror](https://raw.githubusercontent.com/Suryam-2023/Crop-and-Fertilizer-Recommendation-System/main/Fertilizer_Prediction.csv) | CC0 / Public Domain | `datasets/raw/fertilizer/Fertilizer_Prediction.csv` | 99 | `Temperature, Humidity, Moisture, Soil Type, Crop Type, N, K, P` → `Fertilizer Name` | Column normalization + 70/15/15 stratified split | Module 8: AI Fertilizer Recommendation |
| 5 | **NASA POWER India Agroclimatology (2023-2024)** | [NASA POWER API](https://power.larc.nasa.gov/api/temporal/daily/point) | NASA Open Data | `datasets/raw/weather/nasa_power_india_districts.csv` | 4,386 | `T2M, T2M_MAX, T2M_MIN, RH2M, PRECTOTCORR, WS2M, ALLSKY_SFC_SW_DWN` | Sentinel `-999` fill filtering + district aggregation | Module 6 & Module 9 Climate Features |
| 6 | **Open-Meteo FAO-56 ET0 Archive (2024)** | [Open-Meteo Archive API](https://archive-api.open-meteo.com/v1/archive) | CC BY 4.0 | `datasets/raw/irrigation/open_meteo_et0_soil_moisture.csv` | 2,196 | `temp_mean_c, precipitation_mm, wind_max_kmh` → `et0_fao_mm` | Chronological split (Jan-Aug / Sep-Oct / Nov-Dec) | Module 7: Smart Irrigation ET0 Surrogate |
| 7 | **ISRIC SoilGrids v2.0 Reference** | [SoilGrids REST API](https://rest.isric.org/soilgrids/v2.0/properties/query) | CC BY 4.0 | `datasets/raw/soil_health/soilgrids_india_reference.json` | 6 districts | `phh2o, nitrogen, soc, clay, sand, cec` | Tagged strictly as *Modelled Reference Data (Not a Lab Test)* | Module 2 Reference Baseline |
| 8 | **Sentinel-2 L2A STAC Catalog Sample** | [Element84 Earth Search STAC](https://earth-search.aws.element84.com/v1/search) | Copernicus Open Data | `datasets/raw/satellite/sentinel2_stac_catalog_sample.json` | 15 scenes | `scene_id, datetime, cloud_cover_pct, red_b04, nir_b08` | Cloud cover `<35%` filter | Module 3: Satellite Field Monitoring |
| 9 | **AGMARKNET Historical Mandi Prices** | [iancovert/Agmarknet](https://github.com/iancovert/Agmarknet) | GODL-India / Open Mirror | `datasets/raw/market_prices/agmarknet_india_historical_merged.csv` | 1,409,752 raw / 1,271,363 clean | `Commodity_Group, State, District, Market, Arrivals, Min/Max/Modal Price, Date` | Header normalization, deduplication, 7-day lag engineering, chronological split (`<=2015` / `2016` / `>=2017`) | Module 11: Price & Demand Forecasting |
| 10 | **PlantDoc Field Leaf Disease Dataset** | [pratikkayal/PlantDoc-Dataset](https://github.com/pratikkayal/PlantDoc-Dataset) | CC BY 4.0 | `datasets/raw/plant_disease/PlantDoc/` | 522 (10-class dev) / 2,581 (`--full`) | RGB leaf images (160x160) → Disease Class | Corrupted image check + official train/test split | Module 4: Disease CNN + Grad-CAM |
| 11 | **Agricultural Pest Classification (12 Classes)** | [rachelcynthia/Pests_Classification](https://github.com/rachelcynthia/Pests_Classification) | Academic / Research | `datasets/raw/pest_detection/Pests_Classification/` | 240 | RGB insect pest images (160x160) → 12 pest classes | Official train/test split preserved | Module 5: Pest Detection CNN |
| 12 | **ICAR Crop Calendar & MSP Economics** | [ICAR](https://icar.org.in/) & [CACP](https://cacp.dacnet.nic.in/) | Public Govt Reference | `datasets/raw/crop_calendar/icar_india_crop_calendar.json` | 27 crops | `season, duration_days, water_need_mm, family, avg_cost_per_acre_inr, msp_or_ref_price_qtl` | Verified structured JSON | Modules 1, 7, 10, Rotation & Central Engine |

---

## 3. Authenticated / Restricted Full Archives (Manual Setup Instructions)

1. **Live AGMARKNET Daily Mandi API (`data.gov.in`)**:
   - Register free at <https://data.gov.in/> and generate an API key for resource `9ef84268-d588-465a-a308-a864a43d0070`.
   - Set `DATA_GOV_API_KEY=<your_key>` in `.env`.
   - Run `python scripts/update_data.py` or call `GET /api/market/prices`.
2. **Full IP102 Insect Pest Benchmark (75,000+ images, 102 classes)**:
   - Academic/research restricted redistribution; request access via <https://github.com/xpwu95/IP102>.
3. **Soil Health Card Portal (`soilhealth.dac.gov.in`)**:
   - Does not provide an unrestricted public bulk REST API; AgroMind AI models authentic laboratory soil workflows via Module 2 (`POST /api/soil/bookings/{id}/report`) and uses ISRIC SoilGrids v2.0 strictly as a labelled spatial reference.

## Acquisition and readiness snapshot (2026-12-04)

The repository contains local crop recommendation, fertilizer, crop calendar, crop demand reference, historical market price, weather, irrigation, SoilGrids reference, Sentinel-2 sample metadata, plant disease and pest data. See `datasets/reports/validation_report.json` and `datasets/raw/pest_detection/Pests_Classification/README.md` for source-specific validation/context. Existing files were reused; this pass did not download new datasets.

| Dataset family | Local availability | Training/readiness | Access/licence notes |
|---|---|---|---|
| Crop recommendation | Available (`Crop_recommendation.csv`) | Existing model artifact and metrics; runtime load not verified | Dataset provenance/licence should be checked before redistribution |
| Crop season/water | Available (`Crop_water_season.csv`, ICAR crop calendar JSON) | Reference data, not a trained model on its own | Retain source attribution |
| Fertilizer | Available (`Fertilizer_Prediction.csv`) | Existing model artifact; small source set (99 rows, per registry) | Confirm original source/licence before repackaging |
| Indian production/yield | Existing processed/raw data as described in project files | Yield model artifact exists; macro-level limitations documented | Government source terms apply |
| Historical AGMARKNET | Available 2014–2017 commodity CSVs | Price model artifact exists; not a live feed | Historical only; source terms apply |
| Plant disease | PlantDoc subset present | 10-class artifact; small evaluation split, 50.55% reported accuracy | PlantDoc terms apply; do not redistribute without checking |
| Pest classification | Train/test images present | Existing 12-class artifact; reported 86.67% accuracy on 60 test images | Source-specific licence must be confirmed |
| Weather/irrigation | NASA POWER and Open-Meteo-derived local files present | Existing ET0 model artifact | Historical/reference; live forecast requires network |
| SoilGrids | India reference JSON present | Modelled reference only, not laboratory values | ISRIC attribution/terms apply |
| Sentinel-2 | STAC sample metadata present | Metadata only; not evidence of local image-band assets | Copernicus terms apply |

### Acquisition report

- Already available: families listed above; validation details in `datasets/reports/validation_report.json`.
- Downloaded during this task: none.
- Failed downloads during this task: none attempted.
- Authentication required: live data.gov.in feed needs `DATA_GOV_API_KEY`; Copernicus authenticated access may need credentials depending on endpoint/assets; Kaggle downloads require credentials when used by the acquisition script.
- Training readiness: artifacts and training/evaluation scripts exist. Retraining was not run; artifact compatibility and inference remain unverified in this environment because ML dependencies are absent.
- Licence restrictions: source licences/terms differ; the repository should not be zipped with third-party datasets until each dataset's redistribution terms are verified.

See [DATASET_ACQUISITION_REPORT.md](DATASET_ACQUISITION_REPORT.md) for the inventory, access requirements and redistribution decision.
