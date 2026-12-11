"""
Barcode helpers.

The browser does most of the barcode reading (live camera, ZXing library).
The server can also read a barcode from an uploaded photo using OpenCV's BarcodeDetector —
used as a backup when the browser can't, and on label photos that include the barcode.
"""
import logging

import cv2
import numpy as np

logger = logging.getLogger("auditor.barcode")


def clean_barcode(code: str | None) -> str | None:
    """Keep digits only. Product barcodes (EAN-8, UPC-A, EAN-13, GTIN-14) have 8–14 digits."""
    if not code:
        return None
    digits = "".join(ch for ch in str(code) if ch.isdigit())
    return digits if 8 <= len(digits) <= 14 else None


def checksum_ok(code: str) -> bool:
    """GS1 check digit (used by EAN/UPC). Catches most mis-typed or mis-read barcodes."""
    if not code or not code.isdigit() or len(code) not in (8, 12, 13, 14):
        return False
    body, check = code[:-1], int(code[-1])
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def _strings_in(result) -> list[str]:
    """OpenCV changed what detectAndDecode returns between versions; collect every string in it."""
    out = []
    items = result if isinstance(result, (tuple, list)) else [result]
    for item in items:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, (tuple, list)):
            out.extend(s for s in item if isinstance(s, str))
    return [s for s in out if s]


def decode_from_image(img: np.ndarray) -> str | None:
    """Try OpenCV's barcode detector on the image, a 2× upscale and a padded copy."""
    if not hasattr(cv2, "barcode"):
        return None
    detector = cv2.barcode.BarcodeDetector()
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    attempts = [
        img,
        cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC),
        cv2.copyMakeBorder(gray, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255),
    ]
    for attempt in attempts:
        try:
            for text in _strings_in(detector.detectAndDecode(attempt)):
                code = clean_barcode(text)
                if code:
                    return code
        except cv2.error as e:
            logger.debug("OpenCV barcode attempt failed: %s", e)
    return None
