# Model Evaluation Report

Report date: 2026-12-09

Eight local model artifacts and their previous held-out evaluations are documented in `MODEL_VERIFICATION_REPORT.md`. That report lists crop recommendation (98.18% accuracy), fertilizer (100% on 22 test rows), yield (R² 0.8795, MAPE 47.26%), price forecast (2014–2017 data), demand proxy (64.83% accuracy), irrigation ET0 (R² 0.1241), disease CNN (50.55% accuracy), and pest CNN (86.67% on 60 test images).

These are previously recorded measurements, not a fresh evaluation today. Disease accuracy is too low for standalone diagnosis; fertilizer confidence is not a validated dosing recommendation; yield error is high; irrigation explanatory fit is weak; historical prices must not be presented as live. Human/agronomist confirmation remains appropriate for consequential decisions.
