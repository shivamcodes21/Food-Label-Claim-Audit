"""Public info: health check (is everything set up?) and the list of FSSAI rules the engine uses."""
from fastapi import APIRouter

from app import database as db
from app.config import settings
from app.services import compliance_service, ml_service

router = APIRouter(prefix="/api", tags=["Info"])


@router.get("/health")
def health():
    return {
        "status": "ok",
        "version": settings.VERSION,
        "database": {"file": settings.DATABASE_PATH, "products": db.count_products(), "scans": db.count_scans()},
        "ai": {"configured": settings.ai_enabled, "visionModels": settings.VISION_MODELS, "textModels": settings.TEXT_MODELS},
        "mlModel": ml_service.model_info(),
        "openFoodFacts": settings.USE_OPENFOODFACTS,
    }


@router.get("/rules")
def rules():
    return compliance_service.list_rules()
