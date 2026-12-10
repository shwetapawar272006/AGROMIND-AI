# AgroMind AI — Dataset Acquisition Plan

All datasets follow strict provenance, licensing, integrity validation (SHA-256 checksums), train/validation/test separation, and zero silent synthetic replacement.

## Directory Structure

```text
datasets/
├── raw/
│   ├── crop_recommendation/
│   ├── crop_production/
│   ├── crop_yield/
│   ├── soil_health/
│   ├── rainfall/
│   ├── weather/
│   ├── plant_disease/
│   ├── pest_detection/
│   ├── fertilizer/
│   ├── irrigation/
│   ├── market_prices/
│   ├── satellite/
│   ├── crop_demand/
│   ├── crop_calendar/
│   └── groundwater/
├── processed/
├── metadata/
│   └── dataset_registry.json
├── licenses/
└── reports/
```

## Planned Dataset Catalogue & Acquisition Strategy

| Domain | Dataset / Source | Acquisition Method | License / Restrictions | Target Model / Module |
| :--- | :--- | :--- | :--- | :--- |
| Crop Recommendation | Crop Recommendation Dataset (22 crops, NPK/climate) | Direct HTTP download from verified public GitHub/OpenML mirror (+ Kaggle CLI instructions) | CC0 / Public Domain / Educational | Module 1: Crop Recommendation (RF, XGBoost, DT, SVM) |
| Crop Production & Yield | India District-wise Crop Production / ICRISAT / data.gov.in open CSV | Direct HTTP download of public open mirror + data.gov.in API script | GODL-India / Open Research | Module 9: Crop Yield Prediction & Module 1 Regional Suitability |
| Fertilizer Recommendation | Soil & Crop Fertilizer Dataset (N, P, K, Moisture, Soil Type, Crop Type -> Fertilizer) | Direct HTTP download from verified public open repository | CC0 / Open Educational | Module 8: Fertilizer & Nutrient Management |
| Plant Disease Detection | PlantVillage / PlantDoc curated leaf disease subsets | Automated download via public GitHub/HuggingFace/TFDS mirror (dev sample + full download script) | CC0 / CC-BY 4.0 | Module 4: Disease Detection CNN + Grad-CAM |
| Pest Detection | IP102 / Agricultural Pest subset | Automated download of openly licensed subset + full acquisition instructions for restricted full archive | Research / Academic (check IP102 terms) | Module 5: Pest Identification |
| Weather & Rainfall | NASA POWER Daily Agroclimatology + Open-Meteo Archive & Forecast API | Automated API ingestion for major Indian agricultural districts | NASA Open Data / CC-BY 4.0 | Module 6, 7, 9, 11 |
| Soil Health | ISRIC SoilGrids v2.0 REST API | Automated API query for Indian agricultural coordinates (labelled as Modelled Reference Data) | CC-BY 4.0 | Module 2 & 8 Reference Baseline |
| Market Prices | AGMARKNET / data.gov.in Commodity Daily Prices + Historical Open Mandi CSV | Automated download of historical open CSV + live data.gov.in API integration (`DATA_GOV_API_KEY`) | GODL-India | Module 11: Market Intelligence & Price Forecasting |
| Satellite / NDVI | Element84 Earth Search / Microsoft Planetary Computer Sentinel-2 L2A STAC | Live STAC API metadata + COG NDVI band sampling (observation dates & cloud cover preserved) | Copernicus Sentinel Open Data | Module 3: Satellite Field Monitoring |
| Crop Calendar & Schemes | ICAR / Ministry of Agriculture Crop Calendar & Schemes (PM-KISAN, PMFBY, eNAM, Soil Health Card) | Curated structured JSON from official government documentation with source URLs | Public Government Information | Module 14 (RAG), Feature F & G |

## Integrity & Compliance Rules
1. Every downloaded file is hashed (SHA-256) and recorded in `datasets/metadata/dataset_registry.json` and PostgreSQL `dataset_registry` table.
2. License texts/summaries are saved under `datasets/licenses/`.
3. If an external dataset requires Kaggle credentials (`KAGGLE_USERNAME`/`KAGGLE_KEY`) or manual portal login (e.g., full IP102 archive, Soil Health Card portal), the acquisition script prints clear instructions and `DATASET_GUIDE.md` documents exact steps—never fabricating data.
4. Time-series models (price forecasting) strictly use chronological train/validation/test splits.
5. Regional crop/yield models evaluate out-of-sample generalization and report actual unfabricated metrics in `MODEL_PERFORMANCE.md`.
