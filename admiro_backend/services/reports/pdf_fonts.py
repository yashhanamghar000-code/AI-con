# -*- coding: utf-8 -*-
"""
Fonts for generated PDFs: Noto Sans (Latin, ₹) + Noto Sans Devanagari (Marathi / Hindi).

ReportLab draws Devanagari correctly only with HarfBuzz shaping (``uharfbuzz``) and a
paragraph style with ``shaping=1``; otherwise vowel signs land in the wrong place
("हिंदी" -> "हदिंी"). ``mix()`` wraps every Devanagari run in ``<font name="NotoDeva">`` so
mixed text ("COEP — पडताळलेली यादी") uses the right font for each script.

Falls back to Helvetica (English only) when the fonts or HarfBuzz are missing.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
# A run = Devanagari plus the digits/punctuation that Noto Sans Devanagari also has, so a whole word such as
# "(रँक" or "बचत:" stays in ONE font (words split across fonts break HarfBuzz shaping -> boxes).
# Never includes < > & ; so markup tags and entities like &nbsp; are left intact.
_DEVANAGARI_RUN = re.compile(r"[\u0900-\u097f\ua8e0-\ua8ff\u200c\u200d!\"#%'()*+,\-./0-9:=?\[\]^_{|}~ ]+")
_HAS_DEVANAGARI = re.compile(r"[\u0900-\u097f\ua8e0-\ua8ff]")


@lru_cache(maxsize=1)
def register() -> dict:
    """Register fonts once. Returns {"base", "bold", "deva", "deva_bold", "shaping"}."""
    fallback = {"base": "Helvetica", "bold": "Helvetica-Bold", "deva": None, "deva_bold": None, "shaping": 0}
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.lib.fonts import addMapping

        files = {
            "NotoSans": "NotoSans-Regular.ttf", "NotoSans-Bold": "NotoSans-Bold.ttf",
            "NotoDeva": "NotoSansDevanagari-Regular.ttf", "NotoDeva-Bold": "NotoSansDevanagari-Bold.ttf",
        }
        if not all((FONT_DIR / f).exists() for f in files.values()):
            return fallback
        for name, f in files.items():
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / f)))
        addMapping("NotoSans", 0, 0, "NotoSans")
        addMapping("NotoSans", 1, 0, "NotoSans-Bold")
        addMapping("NotoSans", 0, 1, "NotoSans")
        addMapping("NotoSans", 1, 1, "NotoSans-Bold")
        addMapping("NotoDeva", 0, 0, "NotoDeva")
        addMapping("NotoDeva", 1, 0, "NotoDeva-Bold")
        addMapping("NotoDeva", 0, 1, "NotoDeva")
        addMapping("NotoDeva", 1, 1, "NotoDeva-Bold")
        try:
            import uharfbuzz  # noqa: F401
            shaping = 1
        except ImportError:
            shaping = 0
        return {"base": "NotoSans", "bold": "NotoSans-Bold", "deva": "NotoDeva", "deva_bold": "NotoDeva-Bold",
                "shaping": shaping}
    except Exception:
        return fallback


def can_render_devanagari() -> bool:
    fonts = register()
    return bool(fonts["deva"] and fonts["shaping"])


def mix(markup: str) -> str:
    """Wrap Devanagari runs of already-escaped ReportLab markup in the Devanagari font.

    Runs never cross a tag (``<`` / ``>`` are not in the run alphabet), so existing markup stays valid.
    """
    fonts = register()
    if not fonts["deva"]:
        return markup
    def wrap(m):
        run, text = m.group(0), m.string
        if not _HAS_DEVANAGARI.search(run):
            return run
        head = tail = ""
        # A run that starts mid-word ("Rs." -> ". 90,600 वर्ष") gives that word's piece back to the Latin font,
        # likewise at the end ("पगार (CTC" -> "(" stays Latin): a word must never span two fonts.
        if m.start() > 0 and not text[m.start() - 1].isspace() and text[m.start() - 1] not in ">;":
            cut = run.find(" ")
            head, run = (run, "") if cut < 0 else (run[:cut], run[cut:])
        if m.end() < len(text) and not text[m.end()].isspace() and text[m.end()] not in "<&":
            cut = run.rfind(" ")
            run, tail = ("", run) if cut < 0 else (run[:cut + 1], run[cut + 1:])
        core = run.strip(" ")
        if not _HAS_DEVANAGARI.search(core):
            return head + run + tail
        lead = run[: len(run) - len(run.lstrip(" "))]
        trail = run[len(run.rstrip(" ")):]
        return f'{head}{lead}<font name="{fonts["deva"]}">{core}</font>{trail}{tail}'

    # Only touch text between tags, never attribute values inside a tag.
    parts = re.split(r"(<[^>]*>)", markup)
    return "".join(p if p.startswith("<") else _DEVANAGARI_RUN.sub(wrap, p) for p in parts)
