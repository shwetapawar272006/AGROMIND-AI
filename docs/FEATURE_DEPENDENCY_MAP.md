# AgroMind AI — Feature Dependency Map

This map defines how AgroMind AI's 14 core modules, 13 extended innovations, and Central Decision Engine exchange data so farmers move seamlessly **from soil to sale**.

```mermaid
flowchart LR
    Register["User & Farm Registration"] --> FieldMap["Field Mapping (Lat/Lon Polygon, Area)"]
    FieldMap --> SoilCheck{"Know Soil NPK?"}
    SoilCheck -->|No| LabBook["M2: Lab Discovery & Booking (QR + OTP)"]
    LabBook --> LabReport["M2: Verified Soil Report + Evolution"]
    SoilCheck -->|Yes| SoilInput["Manual Soil Input / SoilGrids Reference"]
    LabReport --> CropRec["M1: AI Crop Recommendation"]
    SoilInput --> CropRec
    FieldMap --> Weather["M6: Weather & Climate Advisor"]
    FieldMap --> Sat["M3: Sentinel-2 Satellite NDVI"]
    Weather --> CropRec
    Weather --> Irrigation["M7: Smart Irrigation & Water Budget"]
    Sat --> Irrigation
    LabReport --> Fert["M8: AI Fertilizer & Nutrient Plan"]
    CropRec --> Central["Central AgroMind Decision Engine"]
    Weather --> Central
    Irrigation --> Central
    Fert --> Central
    Yield["M9: Crop Yield Prediction"] --> Central
    Cost["M10: Cultivation Cost & Profit Optimizer"] --> Central
    Market["M11: Mandi Prices & AI Price Forecast"] --> Central
    BuyerMatch["M12: B2B Marketplace + Matching + Reverse Auction + Group Sell"] --> Central
    Logistics["M13: Smart Transport & Cold Storage"] --> Central

    Central --> CropPlan["Active Farming Plan + Calendar + Activities"]
    CropPlan --> Disease["M4: Disease CNN + Grad-CAM"]
    CropPlan --> Pest["M5: Pest Detection + Outbreak Map"]
    CropPlan --> Harvest["Harvest Prediction & Post-Harvest Advisory"]
    Harvest --> Trace["QR Digital Crop Traceability"]
    Trace --> BuyerMatch
    BuyerMatch --> Orders["Orders & Payments"]
    Orders --> Logistics
    Logistics --> Profit["Final Profit & Expense Reconciliation"]
```

## Inter-Module Data Contracts

1. **M2 (Soil Lab) → M1 (Crop Rec) & M8 (Fertilizer):** Uploading a verified lab report automatically updates the field's latest NPK, pH, EC, and organic carbon, triggering an immediate notification (`soil_report_ready`) and refreshing crop/fertilizer recommendations.
2. **M3 (Satellite NDVI) + M6 (Weather) → M7 (Irrigation) & Emergency Alerts:** Cloud-filtered NDVI dips or forecast heatwaves/heavy rain trigger irrigation schedule adjustments and field verification alerts.
3. **M1 (Crop Rec) + M9 (Yield) + M10 (Cost) + M11 (Market) + M12 (Buyers) + M13 (Transport) → Central Decision Engine:** Aggregates agronomic suitability, water feasibility, expected yield, itemized expenses, forecasted mandi price, active buyer demand, and transport cost into a single explainable farming plan.
4. **M12 (Marketplace / Reverse Auction / Group Sell) → M13 (Logistics) & Traceability:** Confirming an order or accepting an auction bid generates a produce batch QR code and exposes optimized transport quotes for pickup scheduling.
5. **M14 (Multilingual AI Assistant + RAG + Personal Farming Memory):** Reads consented user fields, soil reports, expenses, active plans, and harvest history alongside agricultural RAG documents to answer queries in English, Hindi, Kannada, and Marathi.
