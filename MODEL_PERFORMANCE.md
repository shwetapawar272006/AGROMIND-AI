# Model Performance and Limitations

Verified 2026-12-04 on the project’s saved test splits after rebuilding six portable tabular artifacts. These values are from actual held-out evaluation output, not production guarantees.

| Model | Estimator | Metric on held-out test data | Samples | Key limitation |
|---|---|---:|---:|---|
| Crop recommendation | NumPy decision tree | Accuracy 0.9818; macro F1 0.9819 | 330 | Controlled crop/climate profiles do not represent every farm |
| Fertilizer recommendation | NumPy decision tree | Accuracy 1.000; macro F1 1.000 | 22 | Very small split; not a calibrated dosage model |
| Crop yield | NumPy ridge regression | MAE 1.3516 t/ha; RMSE 4.3375; R² 0.8795; MAPE 47.26% | 24,331 | Macro historical data; high relative error; P75 uncertainty 46% |
| Mandi price | NumPy ridge regression | MAE ₹91.32/qtl; RMSE ₹261.95/qtl; R² 0.9717; MAPE 5.56% | 200,535 | Historical 2014–2017 price patterns; sudden policy/weather shocks are not captured |
| Demand regime | NumPy decision tree | Accuracy 0.6483; macro F1 0.5343 | 200,535 | Proxy labels derived from price movement; trained on a fixed-seed 5,000-row sample |
| Irrigation ET0 | NumPy ridge regression | MAE 0.7351 mm; RMSE 0.9023; R² 0.1241; MAPE 23.14% | 366 | Weak fit; use as a rough estimate alongside sensor and local agronomist input |
| Plant disease | MobileNetV2 + Grad-CAM | Accuracy 0.5055; macro F1 0.4760 | 91 | Small 10-class PlantDoc set; do not treat as a diagnosis |
| Pest detection | MobileNetV2 | Accuracy 0.8667; macro F1 0.8651 | 60 | Small 12-class dataset; unsupported pests may be missed |

## Artifact compatibility

Six serialized tabular XGBoost artifacts crashed during restore in the runtime. The service now uses NumPy-based estimators trained from the existing local splits; artifacts and registry are version 1.1.0 for those six models. Disease and pest CNN artifacts remain version 1.0.0 and were successfully loaded for inference.

See `trained_models/model_registry.json` and `MODEL_VERIFICATION_REPORT.md` for feature schemas, data paths, sample predictions and limitations. Dataset source licences still need review before redistribution.
