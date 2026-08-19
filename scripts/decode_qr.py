#!/usr/bin/env python3
"""Decode QR codes on every slide of every deck; print slide-level hits."""
import io
import json
import os

import cv2
import fitz
import numpy as np
from pptx import Presentation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
det = cv2.QRCodeDetector()


def decode(img_bytes):
    arr = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
    if arr is None:
        return []
    hits = []
    ok, texts, _, _ = det.detectAndDecodeMulti(arr)
    if ok:
        hits = [t for t in texts if t]
    if not hits:
        t, _, _ = det.detectAndDecode(arr)
        if t:
            hits = [t]
    return hits


def pptx_images(path):
    prs = Presentation(path)
    for n, slide in enumerate(prs.slides, 1):
        shapes = list(slide.shapes)
        for sh in shapes:
            if getattr(sh, "shape_type", None) == 6 and hasattr(sh, "shapes"):
                shapes.extend(sh.shapes)
        for sh in shapes:
            if sh.shape_type == 13:  # picture
                try:
                    yield n, sh.image.blob
                except Exception:
                    pass


def main():
    results = {}
    for fname in sorted(os.listdir(RAW)):
        path = os.path.join(RAW, fname)
        hits = []
        if fname.endswith(".pptx"):
            for n, blob in pptx_images(path):
                for t in decode(blob):
                    hits.append((n, t))
        elif fname.endswith(".pdf"):
            doc = fitz.open(path)
            for n, page in enumerate(doc, 1):
                png = page.get_pixmap(matrix=fitz.Matrix(2, 2)).tobytes("png")
                for t in decode(png):
                    hits.append((n, t))
            doc.close()
        else:
            continue
        if hits:
            results[fname] = hits
            for n, t in hits:
                print(f"{fname} slide {n}: {t}")
    with open(os.path.join(ROOT, "qr_codes.json"), "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n{sum(len(v) for v in results.values())} QR codes decoded")


if __name__ == "__main__":
    main()
