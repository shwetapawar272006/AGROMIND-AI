# Model Verification Report

Date: 2026-12-04. Artifacts were checked for presence, loaded through the application inference service, and run with real local inputs. The six tabular artifacts that crashed in XGBoost pickle restoration were replaced with reproducible NumPy models trained from the existing processed train/test splits. No datasets were downloaded. Their registry versions are 1.1.0.

| Model | Artifact and data | Verification result | Held-out metrics and limits |
|---|---|---|---|
| Crop recommendation | `crop_recommendation/crop_model.joblib`; local processed crop split | PASS: inference returned Jute at 93.3% model confidence for the recorded sample | Accuracy 98.18%, macro F1 98.19%, 330 test samples; controlled dataset, not a farm-level guarantee |
| Fertilizer recommendation | `fertilizer_recommendation/fertilizer_model.joblib`; local processed fertilizer split | PASS: inference returned Urea at 100% confidence for the sample | Accuracy 100%, 22 test rows; small dataset, confidence is not calibrated for field dosing |
| Crop yield | `crop_yield/yield_model.joblib`; local Indian production split | PASS: estimate 21.36 quintals for the recorded 2-acre sample | MAE 1.3516 t/ha, RMSE 4.3375, R² 0.8795, MAPE 47.26%, 24,331 test samples; high relative error and 46% P75 uncertainty |
| Mandi price forecast | `price_forecasting/price_model.joblib`; historical AGMARKNET splits | PASS: produced a seven-day model forecast from seven real sample prices plus recorded arrivals | MAE ₹91.32/qtl, RMSE ₹261.95/qtl, R² 0.9717, MAPE 5.56%, 200,535 test samples; trained on 2014–2017 data |
| Demand regime | `demand_forecasting/demand_model.joblib`; historical market split | PASS: forecast path returned a demand class | Accuracy 64.83%, macro F1 53.43%, 200,535 test samples; regime is a proxy based on price movement |
| Irrigation ET0 | `irrigation/irrigation_model.joblib`; Open-Meteo historical split | PASS: returned 4.32 mm/day for the recorded sample | MAE 0.7351 mm, RMSE 0.9023 mm, R² 0.1241, 366 test samples; weak explanatory fit, treat as an estimate |
| Disease CNN | `disease_detection/disease_cnn.pt`; local PlantDoc subset | PASS: predicted Tomato Early blight leaf at 76.1% on a test image and generated Grad-CAM | Accuracy 50.55%, macro F1 47.60%, 91 test images; low accuracy, expert confirmation recommended |
| Pest CNN | `pest_detection/pest_cnn.pt`; local pest image subset | PASS: predicted Earheadbug at 95.3% on a test image | Accuracy 86.67%, macro F1 86.51%, 60 test images; small supported-class dataset |

All eight registry entries include artifact path, training dataset, feature list, metrics and limitations. Local training data exists for each entry. Dataset redistribution terms remain source-specific and were not verified for public redistribution.

The four portable tabular inference responses (crop, fertilizer, yield and market forecast) report registry version 1.1.0.

## Compatibility repair

The original XGBoost pickle artifacts intermittently segfaulted during restore on the latest runtime. Pinning XGBoost 2.1.2 alone did not make all artifacts reliable. The tabular models were retrained on the repository’s existing data splits using the already-present NumPy decision tree and ridge implementations. `backend/requirements.txt` caps XGBoost below 3 for compatibility with the legacy training script. Inference now loads the portable model artifacts without XGBoost pickle restoration.
