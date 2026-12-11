"""
Food Label Claims Auditor — FastAPI backend.

Run it with:   python run.py        (from the backend/ folder)
API docs:      http://localhost:8000/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import database as db
from app.config import settings
from app.routes import assistant, auth, info, products, scans, users
from app.services import product_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("auditor")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    n = product_service.seed_products()
    auth.ensure_demo_user()
    logger.info("Database ready: %s (%d demo products loaded)", settings.DATABASE_PATH, n)
    if settings.ai_enabled:
        logger.info("AI: %s key found. Vision models: %s", settings.LLM_PROVIDER_NAME, ", ".join(settings.VISION_MODELS))
    else:
        logger.warning("AI: LLM_API_KEY missing — label photos can't be read; barcode scans still work.")
    yield


app = FastAPI(title=settings.APP_NAME, version=settings.VERSION, lifespan=lifespan,
              description="Scan a food barcode or label photo → FSSAI claim checks, health score, allergens and a plain-language summary.")

# The React app normally talks to us through the Vite proxy (same origin), but allow direct calls in development too.
app.add_middleware(CORSMiddleware, allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?",
                   allow_methods=["*"], allow_headers=["*"])

for module in (auth, users, scans, products, assistant, info):
    app.include_router(module.router)

settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")


@app.get("/", include_in_schema=False)
def root():
    return {"app": settings.APP_NAME, "docs": "/docs", "health": "/api/health"}
