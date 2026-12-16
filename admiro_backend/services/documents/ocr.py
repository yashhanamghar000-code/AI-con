# -*- coding: utf-8 -*-
"""
OCR for scanned PDFs and photos of documents (scorecards, allotment letters, certificates).

Uses the ``tesseract`` binary (English + Marathi + Hindi language data) through a subprocess, so
there is no extra Python dependency. Pages of a scanned PDF are rasterised with pdfplumber
(pypdfium2). When tesseract is not installed, ``available()`` is False and callers ask the
student for the original digital PDF instead.
"""

from __future__ import annotations

import io
import logging
import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from typing import List, Optional

from admiro_backend.config.settings import settings

logger = logging.getLogger("admiro.ocr")

JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_MAX_PIXELS = 4000 * 4000  # refuse decompression bombs before OCR
OCR_TIMEOUT_SECONDS = 40


def image_kind(data: bytes) -> Optional[str]:
    if data.startswith(JPEG_MAGIC):
        return "jpeg"
    if data.startswith(PNG_MAGIC):
        return "png"
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


@lru_cache(maxsize=1)
def _binary() -> Optional[str]:
    return shutil.which("tesseract")


@lru_cache(maxsize=1)
def _languages() -> str:
    """eng+mar+hin when installed (Marathi/Hindi certificates), else whatever is available."""
    binary = _binary()
    if not binary:
        return "eng"
    try:
        out = subprocess.run([binary, "--list-langs"], capture_output=True, text=True, timeout=10).stdout
        have = {ln.strip() for ln in out.splitlines()}
    except Exception:
        return "eng"
    langs = [lang for lang in ("eng", "mar", "hin") if lang in have]
    return "+".join(langs) or "eng"


def available() -> bool:
    return settings.OCR_PROVIDER == "tesseract" and _binary() is not None


def _prepare(img):
    """Greyscale, bounded size, upscale small photos: noticeably better OCR on phone pictures."""
    from PIL import Image, ImageOps

    img = ImageOps.exif_transpose(img)
    if img.width * img.height > _MAX_PIXELS:
        img.thumbnail((4000, 4000))
    img = img.convert("L")
    if max(img.size) < 1600:
        scale = 1600 / max(img.size)
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    return ImageOps.autocontrast(img)


def ocr_image(img) -> str:
    binary = _binary()
    if not binary:
        return ""
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            _prepare(img).save(tmp, format="PNG")
            path = tmp.name
        proc = subprocess.run([binary, path, "stdout", "-l", _languages(), "--psm", "3"],
                              capture_output=True, text=True, timeout=OCR_TIMEOUT_SECONDS)
        return proc.stdout or ""
    except subprocess.TimeoutExpired:
        logger.warning("ocr_timeout")
        return ""
    except Exception as e:
        logger.warning("ocr_failed: %s", type(e).__name__)
        return ""
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass


def ocr_image_bytes(data: bytes) -> str:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = _MAX_PIXELS * 2
    with Image.open(io.BytesIO(data)) as img:
        img.load()
        return ocr_image(img)


def ocr_pdf(data: bytes, max_pages: Optional[int] = None) -> List[str]:
    """Rasterise up to ``max_pages`` pages (200 dpi) and OCR each; returns one text per page."""
    import pdfplumber

    texts: List[str] = []
    limit = max_pages or settings.OCR_MAX_PAGES
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages[:limit]:
            try:
                img = page.to_image(resolution=200).original
            except Exception as e:
                logger.warning("pdf_rasterise_failed: %s", type(e).__name__)
                texts.append("")
                continue
            texts.append(ocr_image(img))
    return texts
