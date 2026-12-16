# -*- coding: utf-8 -*-
"""
Server-side speech-to-text fallback for voice questions (English / Marathi / Hindi).

Browsers with the Web Speech API (Chrome, Edge, Safari) transcribe on the device and never call
this. It is used by the Expo app (records with expo-audio) and by browsers without speech
recognition (e.g. Firefox), which upload a short clip.

Provider: ``faster-whisper`` (CPU, int8), loaded lazily on first use. It is an optional
dependency (``pip install faster-whisper``); without it the endpoint answers 503
``TRANSCRIPTION_UNAVAILABLE`` and the clients tell the student to type instead.
"""

from __future__ import annotations

import logging
import os
import tempfile
import threading
from typing import Optional

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import PayloadTooLargeError, ServiceUnavailableError, ValidationError

logger = logging.getLogger("admiro.speech")
_MODEL = None
_MODEL_LOCK = threading.Lock()
_WHISPER_LANG = {"en": "en", "mr": "mr", "hi": "hi"}


def sniff_audio(data: bytes) -> Optional[str]:
    """Return a file suffix for recognised audio containers, else None."""
    head = data[:16]
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return ".m4a"  # MP4 / M4A / 3GP (iOS + Android recorders)
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm"  # Chrome / Firefox MediaRecorder
    if head.startswith(b"OggS"):
        return ".ogg"
    if head.startswith(b"RIFF") and head[8:12] == b"WAVE":
        return ".wav"
    if head.startswith(b"ID3") or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return ".mp3"
    if head.startswith(b"caff"):
        return ".caf"
    return None


def _model():
    global _MODEL
    if _MODEL is None:
        with _MODEL_LOCK:
            if _MODEL is None:
                try:
                    from faster_whisper import WhisperModel
                except ImportError as e:
                    raise ServiceUnavailableError(
                        "Voice transcription is not installed on this server. Please type your question.",
                        code="TRANSCRIPTION_UNAVAILABLE",
                    ) from e
                _MODEL = WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8")
                logger.info("Whisper model loaded: %s", settings.WHISPER_MODEL)
    return _MODEL


# Biases Whisper towards admission vocabulary (college names, CAP terms) in each language.
_PROMPTS = {
    "en": "MHT-CET percentile, CAP round, cutoff, COEP, VJTI, PICT, Computer Engineering, OBC, EWS, TFWS, option form.",
    "mr": "एमएचटी-सीईटी पर्सेंटाइल, कॅप फेरी, कटऑफ, कॉलेज, कॉम्प्युटर इंजिनिअरिंग, ओबीसी, पुणे, मुंबई, ऑप्शन फॉर्म.",
    "hi": "एमएचटी-सीईटी परसेंटाइल, कैप राउंड, कटऑफ, कॉलेज, कंप्यूटर इंजीनियरिंग, ओबीसी, पुणे, मुंबई, ऑप्शन फॉर्म।",
}


def status() -> dict:
    """What the clients need to decide whether to offer server-side voice input."""
    if settings.STT_PROVIDER in ("", "none", "off"):
        return {"available": False, "provider": "none", "reason": "disabled"}
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return {"available": False, "provider": settings.STT_PROVIDER, "reason": "not_installed"}
    return {"available": True, "provider": settings.STT_PROVIDER, "model": settings.WHISPER_MODEL,
            "loaded": _MODEL is not None, "languages": sorted(_WHISPER_LANG)}


def preload() -> bool:
    """Load the model now (startup warm-up). Returns False when the provider is unavailable."""
    if not status()["available"]:
        return False
    _model()
    return True


def transcribe(data: bytes, filename: str, language: str = "en") -> str:
    if settings.STT_PROVIDER in ("", "none", "off"):
        raise ServiceUnavailableError("Voice transcription is turned off on this server. Please type your question.",
                                      code="TRANSCRIPTION_UNAVAILABLE")
    if not data:
        raise ValidationError("The audio clip is empty.")
    if len(data) > settings.AUDIO_UPLOAD_MAX_BYTES:
        raise PayloadTooLargeError("The voice clip is too long. Please keep questions under a minute.")
    suffix = sniff_audio(data)
    if not suffix:
        raise ValidationError("Unsupported audio format. Please record again.")

    model = _model()
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            path = tmp.name
        segments, _info = model.transcribe(path, language=_WHISPER_LANG.get(language, None), vad_filter=True,
                                           beam_size=1, initial_prompt=_PROMPTS.get(language))
        text = " ".join(seg.text.strip() for seg in segments).strip()
    except ServiceUnavailableError:
        raise
    except Exception as e:
        logger.warning("transcription_failed: %s", type(e).__name__)
        raise ValidationError("Could not understand the recording. Please try again or type your question.") from e
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass
    if not text:
        raise ValidationError("No speech was detected. Please speak clearly and try again.")
    return text[: settings.CHAT_MAX_QUERY_CHARS]
