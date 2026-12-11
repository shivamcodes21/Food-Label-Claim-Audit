"""Product catalogue: sample barcodes for demos, and plain barcode lookup (without saving a scan)."""
from fastapi import APIRouter, Depends, HTTPException

from app import database as db
from app.security import get_current_user
from app.services import barcode_service, product_service

router = APIRouter(prefix="/api/products", tags=["Products"])


@router.get("/samples")
def samples(user: dict = Depends(get_current_user)):
    return product_service.sample_products()


@router.get("/{barcode}")
async def lookup(barcode: str, user: dict = Depends(get_current_user)):
    code = barcode_service.clean_barcode(barcode)
    if not code:
        raise HTTPException(400, "A product barcode has 8 to 14 digits.")
    product = await product_service.find_product(code)
    if not product:
        raise HTTPException(404, "Product not found.")
    return product
