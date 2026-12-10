# Runtime Setup Guide

## Verified environment

- Python 3.14.7 at `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3`.
- Project virtual environment: `.venv`; requirements installed successfully from PyPI.
- Node 20.20.1, npm 10.8.2.
- Frontend: Vite 8.4.1, Vitest 4.1.12, React Router DOM 7.18.7.
- No Docker, `psql`/PostgreSQL, or Redis executable was available.
- Persistent local database: `backend/agromind.db` (SQLite). `DATABASE_URL` is left unset in the template so the app’s absolute project default is used consistently by Alembic, the app and seed script.
- `.env` exists locally and is excluded from the ZIP. Provider keys were not configured.

## Start the running app

From the project root:

```bash
./start.sh
```

This upgrades Alembic to head (including the secure soil lifecycle and removal of synthetic seeded soil reports), then starts/reuses the backend and frontend. In this workspace those ports avoid another checkout’s listeners. The verified manual commands are:

```bash
cd backend && ../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001
```

```bash
cd frontend && VITE_API_TARGET=http://127.0.0.1:8001 npm run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

- App: [http://127.0.0.1:5174/](http://127.0.0.1:5174/)
- API docs: [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)
- Health: [http://127.0.0.1:8001/api/health](http://127.0.0.1:8001/api/health)

Run `./health_check.sh` to check both services and `./stop.sh` to stop PIDs registered by the scripts. Default ports are 8001/5174; override them with `AGROMIND_BACKEND_PORT` and `AGROMIND_FRONTEND_PORT` if needed.

## Setup a fresh copy

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cp .env.example .env
cd backend && ../.venv/bin/python -m alembic upgrade head
cd ..
.venv/bin/python scripts/seed_demo.py
cd frontend && npm ci
```

The startup script also creates `.env`, installs missing dependencies, upgrades the database and starts the services. Seed data contains no sample QR/OTP credentials, fake collection location, or synthetic laboratory measurements. Create a farmer booking to start the real QR workflow. Do not run the seed script repeatedly against an already seeded database.

## Test commands

```bash
.venv/bin/python -m pytest -q
cd frontend && npm test && npm run build && npm audit
```

The demo password is `AgroDemo@2026`; accounts are listed in `DEMO_GUIDE.md`. Use demo credentials only for local evaluation. Register a Soil Collection Agent account to test agent assignment; booking OTPs are created per booking and returned to the farmer once.
