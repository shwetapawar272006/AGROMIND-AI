from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import (
    admin,
    agronomy,
    assistant_community,
    auth,
    decision_engine,
    fields_soil,
    logistics,
    market,
    marketplace,
    notifications,
)
from app.core.cache import cache
from app.core.config import settings
from app.database.session import Base, engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="From Soil to Sale – Intelligent Agriculture, Predictive Farming & Digital Agricultural Marketplace",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=str(settings.UPLOADS_DIR)), name="uploads")
app.mount("/reports", StaticFiles(directory=str(settings.REPORTS_DIR)), name="reports")

app.include_router(auth.router)
app.include_router(notifications.router)
app.include_router(admin.router)
app.include_router(fields_soil.router)
app.include_router(agronomy.router)
app.include_router(market.router)
app.include_router(marketplace.router)
app.include_router(logistics.router)
app.include_router(assistant_community.router)
app.include_router(decision_engine.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "database_dialect": engine.dialect.name,
        "cache_backend": cache.backend_name,
        "payment_mode": settings.PAYMENT_MODE,
    }
