# -*- coding: utf-8 -*-
"""
Uploaded-PDF service: validation, text/table extraction, sanitisation, storage and retrieval.

Students upload an MHT-CET scorecard, CAP option form, seat matrix, merit list, cutoff list or
fee structure. We keep only the *extracted, sanitised text* (never the raw file):

1. Validate: size limit, ``%PDF-`` magic bytes, page limit, not encrypted, has selectable text.
2. Extract each page's text and tables with pdfplumber (tables flattened to ``a | b | c`` rows).
3. Sanitise through the chat guardrails: Unicode normalisation, LLM template tokens removed,
   personal identifiers (Aadhaar, PAN, phone, bank, e-mail) redacted, and lines that look like
   prompt-injection instructions dropped — PDF text is untrusted data, never instructions.
4. Extract structured facts (percentile, merit number, category, DTE choice codes, institute
   codes, cutoffs, fees) and classify the document type.
5. Retrieval: rank lines by overlap with the question so chat answers cite
   ``[Uploaded PDF: <filename>, p.<N>]``.
"""

from __future__ import annotations

import io
import logging
import math
import re
import secrets
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from admiro_backend.config.settings import settings
from admiro_backend.core.exceptions import (
    AuthorizationError,
    EntityNotFoundError,
    PayloadTooLargeError,
    ValidationError,
)
from admiro_backend.services.chat import guardrails

logger = logging.getLogger("admiro.documents")

PDF_MAGIC = b"%PDF-"
MAX_PAGE_CHARS = 20_000
MAX_TOTAL_CHARS = 300_000
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._ ()\-ऀ-ॿ]+")

DOC_TYPE_LABELS = {
    "scorecard": "MHT-CET / JEE scorecard",
    "option_form": "CAP option form",
    "seat_matrix": "Seat matrix",
    "merit_list": "Merit list",
    "cutoff_list": "CAP cutoff list",
    "fee_structure": "Fee structure",
    "allotment": "CAP allotment letter",
    "other": "PDF document",
}
_DOC_TYPE_KEYWORDS = {
    "scorecard": ["score card", "scorecard", "percentile", "roll no", "roll number", "mht-cet", "mht cet", "total score", "physics", "chemistry", "mathematics"],
    "option_form": ["option form", "preference", "choice code", "option no", "confirmed options"],
    "seat_matrix": ["seat matrix", "intake", "sanctioned", "seat type", "seats"],
    "merit_list": ["merit list", "merit no", "merit number", "state merit", "provisional merit"],
    "cutoff_list": ["cut off", "cutoff", "closing", "stage", "gopens", "lopens", "gobcs"],
    "fee_structure": ["fee structure", "tuition fee", "development fee", "fra", "total fee", "fees"],
    "allotment": ["allotment", "seat acceptance", "allotted", "report to the institute"],
}

_STOPWORDS = set("""
a an the is are was were be been of in on at to for from by with and or not this that these those it its
what which who whom how why when where do does did can could should would will shall my me i you your we our
please tell show give about any all some there here as into than then so if pdf document file uploaded attached
according based per mentioned list
""".split())
_TOKEN_RE = re.compile(r"[A-Za-z]+|\d+(?:\.\d+)?|[ऀ-ॿ]+")

_CATEGORY_MAP = [
    (re.compile(r"\bSEBC\b", re.I), "SEBC"), (re.compile(r"\bEWS\b", re.I), "EWS"),
    (re.compile(r"\bTFWS\b", re.I), "TFWS"), (re.compile(r"\bOBC\b", re.I), "OBC"),
    (re.compile(r"\bNT[\s-]?[123ABCD]?\b", re.I), "NT"), (re.compile(r"\bVJ(?:/?DT)?\b", re.I), "VJ"),
    (re.compile(r"\bSC\b"), "SC"), (re.compile(r"\bST\b"), "ST"),
    (re.compile(r"\b(OPEN|GENERAL)\b", re.I), "OPEN"),
]


def _safe_filename(name: str, ext: str = ".pdf") -> str:
    base = (name or f"document{ext}").replace("\\", "/").rsplit("/", 1)[-1]
    base = _SAFE_NAME_RE.sub("_", base).strip(" ._") or "document"
    allowed = (".pdf",) if ext == ".pdf" else (".jpg", ".jpeg", ".png", ".webp")
    if not base.lower().endswith(allowed):
        base += ext
    return base[:120]


def _tokens(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "") if t.lower() not in _STOPWORDS and len(t) > 1]


_NAME_RX = re.compile(
    r"(?:candidate'?s?\s*(?:full\s*)?name|name\s*of\s*(?:the\s*)?(?:candidate|student|applicant)|student'?s?\s*name|"
    r"applicant'?s?\s*name)\s*[:\-]?\s*([A-Za-z][A-Za-z .']{2,60})", re.I)
_NUM = r"(\d{1,3}\.\d{2,8})"
_SUBJECTS = {"physics": r"physics", "chemistry": r"chemistry", "mathematics": r"mathematics|maths", "biology": r"biology"}
_ALLOTMENT_FIELDS = [
    ("allotted_institute", re.compile(r"allotted\s*(?:institute|college)\s*(?:name)?\s*[:\-]\s*([^\n]{4,160})", re.I)),
    ("allotted_branch", re.compile(r"allotted\s*(?:course|branch|program(?:me)?)\s*(?:name)?\s*[:\-]\s*([^\n]{3,120})", re.I)),
    ("allotted_choice_code", re.compile(r"(?:allotted\s*)?choice\s*code\s*[:\-]?\s*(\d{9,10})", re.I)),
    ("seat_type", re.compile(r"seat\s*type\s*[:\-]\s*([A-Z][A-Z0-9 /()\-]{1,20})", re.I)),
    ("cap_round", re.compile(r"cap\s*round\s*[:\-]?\s*([IVX]{1,4}|\d)\b", re.I)),
]


def _find_name(text: str) -> Optional[str]:
    for line in text.splitlines():
        if re.search(r"father|mother|guardian|husband|institute|college", line, re.I):
            continue
        m = _NAME_RX.search(line)
        if m:
            name = re.sub(r"\s{2,}", " ", m.group(1)).strip(" .'")
            name = re.split(r"\s+(?:application|roll|seat|gender|category|date|dob)\b", name, flags=re.I)[0]
            if len(name.split()) >= 1 and len(name) >= 3:
                return name.title()
    return None


def _subject_percentiles(text: str) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for line in text.splitlines():
        low = line.lower()
        if "total" in low or "pcm" in low or "pcb" in low:
            continue
        for subj, rx in _SUBJECTS.items():
            if subj in out:
                continue
            # The number right after the subject name ("Physics 92.11  Chemistry 90.02" on one line).
            m = re.search(rf"\b(?:{rx})\b[^0-9\n]{{0,40}}{_NUM}", low)
            if m and 0 < float(m.group(1)) <= 100:
                out[subj] = round(float(m.group(1)), 7)
    return out


def _total_percentile(text: str) -> Optional[float]:
    for line in text.splitlines():
        if re.search(r"\b(total|overall|pcm|pcb|aggregate)\b", line, re.I) and re.search(r"percentile", line, re.I) \
                or re.search(r"^\s*(pcm|pcb|total)\b", line, re.I):
            nums = [float(x) for x in re.findall(_NUM, line) if 0 < float(x) <= 100]
            if nums:
                return round(nums[-1], 7)
    return None


def profile_suggestion(facts: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Fields the student can copy into their profile in one tap (they always confirm first)."""
    out: Dict[str, Any] = {}
    if facts.get("percentile") is not None:
        out["percentile"] = round(float(facts["percentile"]), 4)
    if facts.get("category"):
        out["category"] = facts["category"]
    if facts.get("candidate_name"):
        out["name"] = facts["candidate_name"]
    if facts.get("exam"):
        out["exam"] = facts["exam"]
    return out if ("percentile" in out or "category" in out) else None


class DocumentService:
    def __init__(self, db_manager):
        self.db = db_manager

    # ------------------------------------------------------------ validation
    @staticmethod
    def validate_pdf_bytes(data: bytes, allow_images: bool = False) -> str:
        """Returns "pdf" or the image kind ("jpeg" | "png" | "webp", only with ``allow_images``)."""
        if not data:
            raise ValidationError("The uploaded file is empty.")
        if len(data) > settings.PDF_UPLOAD_MAX_BYTES:
            raise PayloadTooLargeError(
                f"PDF is too large. The limit is {settings.PDF_UPLOAD_MAX_BYTES // (1024 * 1024)} MB."
            )
        # Some generators prepend a few bytes before the header; the PDF spec allows up to 1024.
        if PDF_MAGIC in data[:1024]:
            return "pdf"
        if allow_images:
            from admiro_backend.services.documents import ocr
            kind = ocr.image_kind(data)
            if kind:
                return kind
            raise ValidationError("Only PDF files (starting with %PDF-) or photos (JPG / PNG) are supported.")
        raise ValidationError("Only PDF files are supported (the file does not start with %PDF-).")

    # ------------------------------------------------------------ extraction
    def extract_pages(self, data: bytes) -> Tuple[List[Dict[str, Any]], int, bool]:
        """Returns (pages, total_page_count, truncated). Each page: {"page": n, "text": str}."""
        try:
            import pdfplumber
        except ImportError as e:  # pragma: no cover - listed in requirements.txt
            raise ValidationError("PDF support is not installed on the server (pdfplumber).") from e

        pages: List[Dict[str, Any]] = []
        total_chars = 0
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                total = len(pdf.pages)
                limit = min(total, settings.PDF_MAX_PAGES)
                for idx in range(limit):
                    page = pdf.pages[idx]
                    parts: List[str] = []
                    text = page.extract_text() or ""
                    if text.strip():
                        parts.append(text)
                    try:
                        for table in page.extract_tables() or []:
                            rows = [" | ".join((c or "").replace("\n", " ").strip() for c in row) for row in table if row]
                            rows = [r for r in rows if r.strip(" |")]
                            if rows:
                                parts.append("\n".join(rows))
                    except Exception:  # tables are best-effort; text is primary
                        pass
                    page_text = self.sanitize("\n".join(parts))[:MAX_PAGE_CHARS]
                    total_chars += len(page_text)
                    pages.append({"page": idx + 1, "text": page_text})
                    if total_chars >= MAX_TOTAL_CHARS:
                        break
        except (ValidationError, PayloadTooLargeError):
            raise
        except Exception as e:
            msg = str(e).lower()
            if "password" in msg or "encrypt" in msg:
                raise ValidationError("Password-protected PDFs are not supported. Please upload an unlocked copy.") from e
            logger.warning("pdf_extract_failed: %s", type(e).__name__)
            raise ValidationError("Could not read this PDF. It may be damaged; please upload another copy.") from e

        if sum(len(p["text"].strip()) for p in pages) < 40:
            # Scanned PDF (photo/scan saved as PDF): read it with OCR when the server has it.
            from admiro_backend.services.documents import ocr
            if not ocr.available():
                raise ValidationError(
                    "No selectable text was found in this PDF (it looks like a scanned image). "
                    "Please upload the original PDF downloaded from the CET Cell portal."
                )
            texts = ocr.ocr_pdf(data)
            pages = [{"page": i + 1, "text": self.sanitize(t)[:MAX_PAGE_CHARS], "ocr": True}
                     for i, t in enumerate(texts)]
            if sum(len(p["text"].strip()) for p in pages) < 20:
                raise ValidationError("This looks like a scanned PDF and we could not read it. Please upload a clearer scan "
                                      "or the original PDF downloaded from the CET Cell portal.")
            return pages, total, len(pages) < total
        return pages, total, len(pages) < total

    def extract_image(self, data: bytes) -> List[Dict[str, Any]]:
        from admiro_backend.services.documents import ocr
        if not ocr.available():
            raise ValidationError("Reading photos is not available on this server. Please upload the PDF instead.")
        try:
            text = ocr.ocr_image_bytes(data)
        except Exception as e:
            raise ValidationError("Could not open this image. Please upload a JPG or PNG photo.") from e
        text = self.sanitize(text)[:MAX_PAGE_CHARS]
        if len(text.strip()) < 20:
            raise ValidationError("We could not read this photo. Take it in good light, flat and in focus, and try again.")
        return [{"page": 1, "text": text, "ocr": True}]

    @staticmethod
    def sanitize(text: str) -> str:
        text = guardrails.strip_template_tokens(guardrails.normalize(text, MAX_PAGE_CHARS * 2))
        kept: List[str] = []
        for line in text.splitlines():
            line = re.sub(r"[ \t]{2,}", " ", line).strip()
            if not line:
                continue
            if guardrails.looks_like_injection(line):
                continue  # PDF text is data: drop embedded "ignore your instructions"-style lines
            kept.append(line)
        redacted, _ = guardrails.redact_pii("\n".join(kept))
        return redacted

    # ----------------------------------------------------------------- facts
    @staticmethod
    def classify(text: str) -> str:
        low = text.lower()
        scores = {k: sum(low.count(w) for w in words) for k, words in _DOC_TYPE_KEYWORDS.items()}
        best, score = max(scores.items(), key=lambda kv: kv[1])
        return best if score >= 2 else "other"

    @staticmethod
    def extract_facts(pages: List[Dict[str, Any]]) -> Dict[str, Any]:
        facts: Dict[str, Any] = {}
        sources: Dict[str, int] = {}
        choice_codes: List[str] = []
        inst_codes: List[str] = []
        fees: List[str] = []
        for p in pages:
            text, n = p["text"], p["page"]
            if "candidate_name" not in facts:
                name = _find_name(text)
                if name:
                    facts["candidate_name"], sources["candidate_name"] = name, n
            for subj, val in _subject_percentiles(text).items():
                facts.setdefault("subject_percentiles", {}).setdefault(subj, val)
            if "total_percentile" not in facts:
                tot = _total_percentile(text)
                if tot is not None:
                    facts["total_percentile"], sources["total_percentile"] = tot, n
                    facts["percentile"], sources["percentile"] = tot, n
            for key, rx in (_ALLOTMENT_FIELDS if re.search(r"allot", text, re.I) else ()):
                if key not in facts:
                    m = rx.search(text)
                    if m:
                        facts[key], sources[key] = m.group(1).strip(" .:-|")[:160], n
            if "percentile" not in facts:
                m = re.search(r"percentile[^0-9\n]{0,40}(\d{1,3}\.\d{2,8})", text, re.I) or \
                    re.search(r"(\d{1,3}\.\d{5,8})", text)
                if m and 0 < float(m.group(1)) <= 100:
                    facts["percentile"] = round(float(m.group(1)), 7)
                    sources["percentile"] = n
            if "merit_number" not in facts:
                m = re.search(r"merit\s*(?:no\.?|number|rank)[^0-9\n]{0,15}(\d{1,7})", text, re.I)
                if m:
                    facts["merit_number"] = int(m.group(1))
                    sources["merit_number"] = n
            if "category" not in facts:
                m = re.search(r"(?:category|seat type)[^\n:]{0,20}[:\-]?\s*([A-Za-z/()\- ]{2,25})", text, re.I)
                if m:
                    for rx, label in _CATEGORY_MAP:
                        if rx.search(m.group(1)):
                            facts["category"] = label
                            sources["category"] = n
                            break
            if "exam" not in facts:
                if re.search(r"mht[\s-]?cet", text, re.I):
                    facts["exam"], sources["exam"] = "MHT-CET", n
                elif re.search(r"\bjee\b", text, re.I):
                    facts["exam"], sources["exam"] = "JEE Main", n
            for code in re.findall(r"(?<![\d.])(\d{9,10})(?![\d.])", text):
                if code not in choice_codes and len(choice_codes) < 100:
                    choice_codes.append(code)
            for code in re.findall(r"(?:institute|inst\.?|college)\s*code[^0-9\n]{0,6}(\d{4,5})", text, re.I):
                if code not in inst_codes and len(inst_codes) < 100:
                    inst_codes.append(code)
            for amt in re.findall(r"(?:₹|rs\.?|inr)\s*([\d,]{4,})", text, re.I):
                if amt not in fees and len(fees) < 30:
                    fees.append(amt)
        if choice_codes:
            facts["choice_codes"] = choice_codes
        if inst_codes:
            facts["institute_codes"] = inst_codes
        if fees:
            facts["fee_amounts"] = fees
        if sources:
            facts["_pages"] = sources
        return facts

    @staticmethod
    def summarize(filename: str, doc_type: str, page_count: int, facts: Dict[str, Any], truncated: bool) -> str:
        bits = [f"{DOC_TYPE_LABELS.get(doc_type, 'PDF document')} · {page_count} page{'s' if page_count != 1 else ''}"]
        if facts.get("exam"):
            bits.append(facts["exam"])
        if facts.get("percentile") is not None:
            bits.append(f"percentile {facts['percentile']}")
        if facts.get("category"):
            bits.append(f"category {facts['category']}")
        if facts.get("merit_number"):
            bits.append(f"merit no. {facts['merit_number']}")
        if facts.get("allotted_institute"):
            bits.append(f"allotted: {facts['allotted_institute']}")
        if facts.get("choice_codes"):
            bits.append(f"{len(facts['choice_codes'])} DTE choice codes")
        if truncated:
            bits.append(f"first {settings.PDF_MAX_PAGES} pages read")
        return " · ".join(bits)

    # ------------------------------------------------------------ lifecycle
    def ingest(self, user_id: str, filename: str, data: bytes, allow_images: bool = True) -> Dict[str, Any]:
        kind = self.validate_pdf_bytes(data, allow_images=allow_images)
        existing = self.db.list_documents(user_id)
        if len(existing) >= settings.PDF_MAX_DOCS_PER_USER:
            # Keep the most recent ones: drop the oldest so uploads never fail because of old files.
            for old in existing[settings.PDF_MAX_DOCS_PER_USER - 1:]:
                self.db.delete_document(old["doc_id"], user_id)
        if kind == "pdf":
            pages, total, truncated = self.extract_pages(data)
        else:
            pages, total, truncated = self.extract_image(data), 1, False
        full = "\n".join(p["text"] for p in pages)
        doc_type = self.classify(full)
        facts = self.extract_facts(pages)
        if any(p.get("ocr") for p in pages):
            facts["_ocr"] = True
        name = _safe_filename(filename, ".pdf" if kind == "pdf" else ".jpg")
        doc = {
            "doc_id": f"doc_{secrets.token_urlsafe(12)}",
            "user_id": user_id,
            "filename": name,
            "page_count": total,
            "doc_type": doc_type,
            "summary": self.summarize(name, doc_type, total, facts, truncated),
            "pages": pages,
            "facts": facts,
            "char_count": len(full),
        }
        self.db.save_document(doc)
        logger.info("pdf_ingested", extra={"pages": total, "doc_type": doc_type, "chars": len(full)})
        return self.public_view(doc)

    @staticmethod
    def public_view(doc: Dict[str, Any]) -> Dict[str, Any]:
        facts = {k: v for k, v in (doc.get("facts") or {}).items() if not k.startswith("_")}
        return {
            "doc_id": doc["doc_id"],
            "filename": doc["filename"],
            "page_count": doc["page_count"],
            "doc_type": doc.get("doc_type") or "other",
            "doc_type_label": DOC_TYPE_LABELS.get(doc.get("doc_type") or "other"),
            "summary": doc.get("summary"),
            "facts": facts,
            "read_with_ocr": bool((doc.get("facts") or {}).get("_ocr")),
            "profile_suggestion": profile_suggestion(doc.get("facts") or {}),
            "created_at": doc.get("created_at"),
        }

    def get_for_user(self, doc_id: str, user_id: str) -> Dict[str, Any]:
        doc = self.db.get_document(doc_id or "")
        if not doc:
            raise EntityNotFoundError("That PDF is no longer available. Please upload it again.")
        if doc["user_id"] != user_id:
            raise AuthorizationError("You cannot use another user's document.")
        return doc

    def list(self, user_id: str) -> List[Dict[str, Any]]:
        return self.db.list_documents(user_id)

    def delete(self, doc_id: str, user_id: str) -> bool:
        return self.db.delete_document(doc_id, user_id) > 0

    # ------------------------------------------------------------- retrieval
    def retrieve(self, doc: Dict[str, Any], query: str, k: int = 8) -> List[Dict[str, Any]]:
        """Top-k lines by IDF-weighted token overlap with the query (dependency-free BM25-lite)."""
        q = set(_tokens(query))
        if not q:
            return []
        lines: List[Tuple[int, str, List[str]]] = []
        for p in doc.get("pages") or []:
            for line in p["text"].splitlines():
                toks = _tokens(line)
                if toks:
                    lines.append((p["page"], line, toks))
        if not lines:
            return []
        df = Counter()
        for _, _, toks in lines:
            df.update(set(toks))
        n = len(lines)
        scored = []
        for page, line, toks in lines:
            hits = q.intersection(toks)
            if not hits:
                continue
            score = sum(math.log(1 + n / df[t]) for t in hits) / math.sqrt(len(toks) + 2)
            scored.append((score, page, line))
        scored.sort(key=lambda x: -x[0])
        out, seen = [], set()
        for score, page, line in scored:
            key = line.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append({"page": page, "text": line[:400], "score": round(score, 3)})
            if len(out) >= k:
                break
        return out

    def grounding(self, doc: Dict[str, Any], query: str) -> Dict[str, Any]:
        """Facts + matching snippets + an evidence block for the LLM, all tagged with page citations."""
        name = doc["filename"]
        facts = doc.get("facts") or {}
        fact_pages = facts.get("_pages") or {}
        snippets = self.retrieve(doc, query)
        if not snippets:  # e.g. "summarise this" — fall back to the opening lines of the document
            first = next((p for p in doc.get("pages") or [] if p["text"].strip()), None)
            if first:
                snippets = [{"page": first["page"], "text": ln[:400], "score": 0.0}
                            for ln in first["text"].splitlines()[:6] if ln.strip()]

        def cite(page: Optional[int]) -> str:
            return f"[Uploaded PDF: {name}, p.{page}]" if page else f"[Uploaded PDF: {name}]"

        evidence_lines = [f"{cite(fact_pages.get(k))} {k.replace('_', ' ')}: {facts[k]}"
                          for k in ("exam", "percentile", "category", "merit_number") if facts.get(k) is not None]
        evidence_lines += [f"{cite(s['page'])} {s['text']}" for s in snippets]
        pages_cited = sorted({s["page"] for s in snippets} | {v for v in fact_pages.values() if v})
        return {
            "doc_id": doc["doc_id"],
            "filename": name,
            "doc_type": doc.get("doc_type") or "other",
            "summary": doc.get("summary") or "",
            "facts": {k: v for k, v in facts.items() if not k.startswith("_")},
            "fact_pages": fact_pages,
            "snippets": snippets,
            "evidence": "\n".join(evidence_lines),
            "pages_cited": pages_cited,
            "cite": cite,
        }
