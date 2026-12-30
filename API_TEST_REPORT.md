# API Test Report

Report date: 2026-12-09

## Current run

Command: `.venv/bin/python -m pytest -q`

Result: **6 passed, 1 failed**, with one upstream Starlette/httpx deprecation warning.

The failing test is `test_central_decision_engine_and_agronomy`. It expects a decision plan but the service has no reachable Open-Meteo response or cached observation and correctly returns HTTP 503 with an unavailable-weather message. The test's expected success therefore depends on external weather availability or a controlled weather fixture.

## Existing verification

`API_VERIFICATION_REPORT.md` and `FINAL_TEST_REPORT.md` record earlier API checks, including health/docs endpoints, authentication, validation responses, weather, market history, assistant retrieval and soil workflow persistence. They describe the earlier run and were not all repeated in this pass.
