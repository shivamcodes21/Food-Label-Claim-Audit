"""
Scanning endpoints.

  POST /api/scans/barcode        {"barcode": "8901..."}         -> audit a product by its barcode
  POST /api/scans/label          photos (+ optional barcode)    -> AI reads the label, then audit
  POST /api/scans/read-barcode   one photo                      -> just find the barcode digits in it
  GET  /api/scans                                               -> my history
  GET  /api/scans/{id}           /  DELETE /api/scans/{id}      -> one report / delete it
  GET  /api/scans/{id}/pdf                                      -> report as PDF
"""
import logging
import re
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from app import database as db
from app.security import get_current_user
from app.services import audit_service, barcode_service, image_service, llm_client, pdf_service, product_service, vision_service

logger = logging.getLogger("auditor.scans")
router = APIRouter(prefix="/api/scans", tags=["Scans"])

MAX_PHOTOS = 4
MAX_BYTES = 12 * 1024 * 1024


class BarcodeIn(BaseModel):
    barcode: str


async def _audit_and_save(product: dict, user: dict, method: str, images: list[str] | None = None) -> dict:
    report = await audit_service.run_audit(product, user, method, images)
    db.save_scan(report["id"], user["id"], method, report)
    return report


@router.post("/barcode")
async def scan_barcode(body: BarcodeIn, user: dict = Depends(get_current_user)):
    code = barcode_service.clean_barcode(body.barcode)
    if not code:
        raise HTTPException(400, "A product barcode has 8 to 14 digits. Please check the number.")
    product = await product_service.find_product(code)
    if not product:
        raise HTTPException(404, "We don't have this product yet. Take photos of its label instead — "
                                 "after that, this barcode will work too.")
    return await _audit_and_save(product, user, "barcode")


@router.post("/label")
async def scan_label(
    files: list[UploadFile] = File(..., description="1–4 photos: front, ingredients, nutrition table"),
    barcode: Optional[str] = Form(None),
    user: dict = Depends(get_current_user),
):
    if not files:
        raise HTTPException(400, "Add at least one photo of the label.")
    if len(files) > MAX_PHOTOS:
        raise HTTPException(400, f"Please use at most {MAX_PHOTOS} photos.")

    # 1. OpenCV: open, rotate, blur-check, enhance
    prepared = []
    for f in files:
        raw = await f.read()
        if len(raw) > MAX_BYTES:
            raise HTTPException(400, "One of the photos is larger than 12 MB.")
        try:
            prepared.append(image_service.prepare(raw))
        except image_service.BadImage as e:
            raise HTTPException(400, str(e))

    # 2. Barcode printed in the photos? (helps fill gaps and lets us save the product)
    code = barcode_service.clean_barcode(barcode)
    if not code:
        for item in prepared:
            code = barcode_service.decode_from_image(item["image"])
            if code:
                break
    known = await product_service.find_product(code) if code else None

    # 3. AI reads the label
    try:
        product = await vision_service.read_label_photos([item["jpeg"] for item in prepared])
    except llm_client.AIUnavailable as e:
        logger.warning("Label reading unavailable: %s", e)
        if known:   # we can still give a result from the barcode
            return await _audit_and_save(known, user, "barcode")
        raise HTTPException(503, "The AI label reader isn't available right now (check LLM_API_KEY in backend/.env and internet). "
                                 "Scanning the barcode still works for products in our database.")
    except vision_service.LabelUnreadable:
        if known:
            return await _audit_and_save(known, user, "barcode")
        raise HTTPException(422, "We couldn't read this label clearly. Try a closer, well-lit photo of the ingredients "
                                 "or the nutrition table.")

    if not product["isFood"]:
        raise HTTPException(400, product["notFoodReason"] or "This doesn't look like a food label.")

    product["barcode"] = code or barcode_service.clean_barcode(product.get("barcode"))
    if known:   # label photo wins; the database fills anything the photos didn't show
        for key in ("name", "brand", "category", "imageUrl", "servingSize"):
            product[key] = product.get(key) or known.get(key)
        for k, v in (known.get("nutrition100") or {}).items():
            if product["nutrition100"].get(k) is None:
                product["nutrition100"][k] = v
        product["ingredients"] = product["ingredients"] or known.get("ingredients", [])
        product["claims"] = list(dict.fromkeys(product["claims"] + known.get("claims", [])))
        product["allergens"] = known.get("allergens", [])

    read_something = product["name"] or product["ingredients"] or product["claims"] or \
        any(v is not None for v in product["nutrition100"].values())
    if not read_something:
        raise HTTPException(422, "We couldn't read any text on this label. Take a closer, well-lit photo of the "
                                 "ingredients or the nutrition table.")

    # 4. Save photos so the report can show them, and remember the product for future barcode scans
    scan_images = [image_service.save_upload(item["jpeg"], f"{uuid.uuid4().hex[:12]}.jpg") for item in prepared]
    if not product.get("imageUrl"):
        product["imageUrl"] = scan_images[0]
    product["source"] = "Label photos (read by AI)"
    product_service.save_scanned_label(product)
    return await _audit_and_save(product, user, "label", scan_images)


@router.post("/read-barcode")
async def read_barcode(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    """Backup barcode reader for when the browser couldn't decode a photo."""
    try:
        img = image_service.load_image(await file.read())
    except image_service.BadImage as e:
        raise HTTPException(400, str(e))
    return {"barcode": barcode_service.decode_from_image(img)}


@router.get("")
def history(user: dict = Depends(get_current_user)):
    return db.list_scans(user["id"])


@router.get("/{scan_id}")
def get_report(scan_id: str, user: dict = Depends(get_current_user)):
    report = db.get_scan(scan_id, user["id"])
    if not report:
        raise HTTPException(404, "Scan not found.")
    return report


@router.delete("/{scan_id}")
def delete_report(scan_id: str, user: dict = Depends(get_current_user)):
    if not db.delete_scan(scan_id, user["id"]):
        raise HTTPException(404, "Scan not found.")
    return {"deleted": scan_id}


@router.get("/{scan_id}/pdf")
def report_pdf(scan_id: str, user: dict = Depends(get_current_user)):
    report = get_report(scan_id, user)
    name = re.sub(r"[^A-Za-z0-9_-]", "", (report["product"].get("name") or "").replace(" ", "_"))[:40] or "product"
    return Response(pdf_service.build_pdf(report), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="audit_{name}.pdf"'})
