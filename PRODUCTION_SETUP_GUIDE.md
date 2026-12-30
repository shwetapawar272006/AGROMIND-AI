# Production Setup Guide

## Local development

1. Copy `.env.example` to `.env` and set unique secrets for the environment.
2. Create and activate a Python virtual environment; install `backend/requirements.txt`.
3. Install frontend dependencies with `cd frontend && npm ci`.
4. Apply migrations from `backend` with `alembic upgrade head`.
5. Start using `./start.sh`; check with `./health_check.sh`.

SQLite is the development option. `docker-compose.yml` describes the PostgreSQL/Redis production services; validate it in the target deployment environment before use. Configure `DATA_GOV_API_KEY` for the live market feed and a supported LLM provider key only if external synthesis is desired. Open-Meteo access requires outbound network access.

Do not use seeded demo credentials for production. Configure TLS, strong secrets, backups, access controls, monitoring, and a production data retention policy before deployment. See `RUNTIME_SETUP_GUIDE.md` and `.env.example` for additional configuration.
