"""
Image preparation with OpenCV before the AI reads the label.

1. Fix phone-camera rotation (EXIF) and shrink huge photos to max 1600 px.
2. Measure sharpness (variance of the Laplacian). Very low = too blurry to read.
3. Improve contrast with CLAHE on the lightness channel only, so colours stay
   intact (the green/brown veg dot must keep its colour).
4. Save the result to backend/uploads/ so the report can show the photo later.
"""
import io
import logging

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings

logger = logging.getLogger("auditor.image")

MAX_SIDE = 1600
BLUR_REJECT = 15.0     # below this the text is unreadable
BLUR_WARN = 60.0       # below this we warn but continue


class BadImage(Exception):
    pass


def load_image(raw: bytes) -> np.ndarray:
    """bytes -> OpenCV BGR array, upright and at most 1600 px on the long side."""
    try:
        pil = Image.open(io.BytesIO(raw))
        pil = ImageOps.exif_transpose(pil).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise BadImage("That file isn't a photo we can open. Please use a JPG or PNG image.")
    pil.thumbnail((MAX_SIDE, MAX_SIDE))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def sharpness(img: np.ndarray) -> float:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def enhance(img: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)


def to_jpeg(img: np.ndarray, quality: int = 88) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buf.tobytes() if ok else b""


def prepare(raw: bytes) -> dict:
    """Returns {'image': original BGR, 'jpeg': enhanced JPEG bytes, 'sharpness': float, 'blurry': bool}."""
    img = load_image(raw)
    score = sharpness(img)
    if score < BLUR_REJECT:
        raise BadImage("This photo is too blurry to read. Hold the phone steady, get closer, and use good light.")
    return {"image": img, "jpeg": to_jpeg(enhance(img)), "sharpness": round(score, 1), "blurry": score < BLUR_WARN}


def save_upload(jpeg: bytes, name: str) -> str:
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (settings.UPLOAD_DIR / name).write_bytes(jpeg)
    return f"/uploads/{name}"
