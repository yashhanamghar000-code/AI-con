# -*- coding: utf-8 -*-
"""WhatsApp bot on the Meta WhatsApp Cloud API.

* A student links their WhatsApp number by sending ``LINK <code>`` (code shown in the app).
* After that, any text message is answered by the same pipeline as the in-app chat, in Marathi,
  Hindi or English, as plain WhatsApp text (bold with *…*).
* Webhook calls are authenticated with the X-Hub-Signature-256 HMAC of the raw body (app secret),
  message ids are de-duplicated (Meta retries), and replies are sent from a background thread.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

from admiro_backend.config.settings import settings

logger = logging.getLogger("admiro.whatsapp")

LINK_RE = re.compile(r"^\s*(link|लिंक)\s+(\d{6})\s*$", re.I)
CODE_TTL_MIN = 30
LINK_MAX_FAILURES = 5  # wrong LINK codes per phone per CODE_TTL_MIN window (6-digit codes are guessable otherwise)
MAX_REPLY = 3500  # WhatsApp text limit is 4096 characters

TEXT = {
    "welcome": {
        "en": "Welcome to Admiro! To use this chat, open the Admiro app → Profile → Connect WhatsApp, and send the code shown there as: LINK 123456",
        "mr": "Admiro मध्ये स्वागत! ही चॅट वापरण्यासाठी Admiro ॲप → प्रोफाइल → WhatsApp जोडा उघडा आणि तिथे दिसणारा कोड असा पाठवा: LINK 123456",
        "hi": "Admiro में स्वागत है! यह चैट इस्तेमाल करने के लिए Admiro ऐप → प्रोफ़ाइल → WhatsApp जोड़ें खोलें और वहाँ दिखा कोड ऐसे भेजें: LINK 123456",
    },
    "linked": {
        "en": "Your WhatsApp is now connected to Admiro. Ask anything about MHT-CET colleges, cutoffs or CAP rounds.",
        "mr": "तुमचे WhatsApp आता Admiro शी जोडले आहे. MHT-CET कॉलेज, कटऑफ किंवा CAP फेऱ्यांबद्दल काहीही विचारा.",
        "hi": "आपका WhatsApp अब Admiro से जुड़ गया है। MHT-CET कॉलेज, कटऑफ़ या CAP राउंड के बारे में कुछ भी पूछें।",
    },
    "bad_code": {
        "en": "That code is wrong or has expired. Create a new one in the app (Profile → Connect WhatsApp).",
        "mr": "हा कोड चुकीचा आहे किंवा कालबाह्य झाला आहे. ॲपमध्ये नवीन कोड तयार करा (प्रोफाइल → WhatsApp जोडा).",
        "hi": "यह कोड ग़लत है या उसकी अवधि ख़त्म हो गई है। ऐप में नया कोड बनाएँ (प्रोफ़ाइल → WhatsApp जोड़ें)।",
    },
    "no_plan": {
        "en": "Your Admiro plan is not active. Renew it in the app to keep chatting here.",
        "mr": "तुमचा Admiro प्लॅन सक्रिय नाही. इथे चॅट सुरू ठेवण्यासाठी ॲपमध्ये तो नूतनीकरण करा.",
        "hi": "आपका Admiro प्लान सक्रिय नहीं है। यहाँ चैट जारी रखने के लिए ऐप में उसे रिन्यू करें।",
    },
    "text_only": {
        "en": "Please send your question as a text message.",
        "mr": "कृपया तुमचा प्रश्न मजकूर संदेश म्हणून पाठवा.",
        "hi": "कृपया अपना सवाल टेक्स्ट संदेश के रूप में भेजें।",
    },
    "error": {
        "en": "Sorry, something went wrong. Please try again in a minute.",
        "mr": "माफ करा, काहीतरी चुकले. कृपया एका मिनिटाने पुन्हा प्रयत्न करा.",
        "hi": "माफ़ कीजिए, कुछ गड़बड़ हुई। कृपया एक मिनट बाद फिर कोशिश करें।",
    },
    "more": {"en": "Open the Admiro app for the full list and PDF report.", "mr": "पूर्ण यादी आणि PDF अहवालासाठी Admiro ॲप उघडा.",
             "hi": "पूरी सूची और PDF रिपोर्ट के लिए Admiro ऐप खोलें।"},
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _detect_lang(text: str, fallback: str = "en") -> str:
    """Latin text -> English; Devanagari -> Marathi or Hindi by common words, else the last language used."""
    if sum(1 for ch in text if "\u0900" <= ch <= "\u097f") < 3:
        return "en"
    if any(w in text for w in ("आहे", "काय", "मला", "साठी", "कोणते", "किती", "नाही", "पाहिजे", "मध्ये")):
        return "mr"
    if any(w in text for w in ("है", "क्या", "मुझे", "के लिए", "कौन", "कितना", "नहीं", "चाहिए", "में")):
        return "hi"
    return fallback if fallback in ("mr", "hi") else "mr"


def format_answer(result: Dict[str, Any], lang: str) -> str:
    """StructuredAnswer -> WhatsApp text (bold uses *…*)."""
    sa = result.get("structured_answer") or {}
    lines: List[str] = []
    if sa.get("title"):
        lines.append(f"*{sa['title']}*")
    if sa.get("summary"):
        lines.append(sa["summary"])
    shortlist = result.get("shortlist") or []
    if shortlist:
        lines.append("")
        for i, c in enumerate(shortlist[:5], start=1):
            cut = c.get("cutoff_percentile") or c.get("closing_percentile")
            pred = c.get("predicted_cutoff")
            bits = [f"{i}. *{c.get('institute_name', '')}* — {c.get('branch', '')}"]
            if cut is not None:
                bits.append(f"   {cut:.2f}%" + (f" → ~{pred:.2f}%" if pred is not None else ""))
            lines.extend(bits)
    else:
        for sec in (sa.get("sections") or [])[:3]:
            lines.append("")
            lines.append(f"*{sec.get('heading', '')}*")
            lines.extend(f"• {re.sub(r'[*`]{2,}', '*', str(it))}" for it in (sec.get("items") or [])[:5])
    if shortlist or len(sa.get("sections") or []) > 3:
        lines += ["", TEXT["more"][lang]]
    if sa.get("disclaimer"):
        lines += ["", f"_{sa['disclaimer']}_"]
    text = "\n".join(lines).strip() or (result.get("message") or "")
    return text[:MAX_REPLY]


class WhatsAppService:
    def __init__(self, db, chat_service, subscription_service, sender: Optional[Callable[[str, str], None]] = None):
        self.db = db
        self.chat = chat_service
        self.subs = subscription_service
        self._sender = sender

    @property
    def enabled(self) -> bool:
        return bool(settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID and settings.WHATSAPP_APP_SECRET)

    @property
    def ph(self) -> str:
        return self.db.ph

    # ---------------------------------------------------------------- linking
    def create_link_code(self, user_id: str) -> Dict[str, Any]:
        ph = self.ph
        self.db._execute(f"DELETE FROM whatsapp_link_codes WHERE user_id = {ph}", (user_id,))
        code = f"{secrets.randbelow(900000) + 100000}"
        expires = (_now() + timedelta(minutes=CODE_TTL_MIN)).isoformat()
        self.db._execute(f"INSERT INTO whatsapp_link_codes (code, user_id, expires_at) VALUES ({ph}, {ph}, {ph})", (code, user_id, expires))
        return {"code": code, "expires_at": expires, "message": f"LINK {code}"}

    def link_status(self, user_id: str) -> Dict[str, Any]:
        row = self.db._fetchone(f"SELECT phone, linked_at FROM whatsapp_links WHERE user_id = {self.ph}", (user_id,))
        phone = row["phone"] if row else None
        return {"enabled": self.enabled, "linked": bool(row),
                "phone": f"+{phone[:2]} ••••• {phone[-4:]}" if phone and len(phone) > 6 else None,
                "linked_at": row["linked_at"] if row else None}

    def unlink(self, user_id: str) -> None:
        self.db._execute(f"DELETE FROM whatsapp_links WHERE user_id = {self.ph}", (user_id,))

    def _link(self, phone: str, code: str, lang: str) -> bool:
        ph = self.ph
        row = self.db._fetchone(f"SELECT user_id, expires_at FROM whatsapp_link_codes WHERE code = {ph}", (code,))
        if not row or str(row["expires_at"]) < _now().isoformat():
            return False
        self.db._execute(f"DELETE FROM whatsapp_links WHERE phone = {ph} OR user_id = {ph}", (phone, row["user_id"]))
        self.db._execute(f"INSERT INTO whatsapp_links (phone, user_id, language, linked_at) VALUES ({ph}, {ph}, {ph}, {ph})",
                         (phone, row["user_id"], lang, _now().isoformat()))
        self.db._execute(f"DELETE FROM whatsapp_link_codes WHERE code = {ph}", (code,))
        self.db.record_audit_event("whatsapp_linked", row["user_id"])
        return True

    @staticmethod
    def _cache():
        try:
            from scripts.cache_service import get_cache_service
        except ImportError:  # pragma: no cover
            from cache_service import get_cache_service
        return get_cache_service()

    def _link_blocked(self, phone: str) -> bool:
        """Brute-force guard: after LINK_MAX_FAILURES wrong codes a phone cannot link for CODE_TTL_MIN minutes."""
        try:
            return int(self._cache().get(f"wa:linkfail:{phone}") or 0) >= LINK_MAX_FAILURES
        except Exception:
            return False

    def _note_link_failure(self, phone: str) -> None:
        try:
            self._cache().incr(f"wa:linkfail:{phone}", CODE_TTL_MIN * 60)
        except Exception as e:
            logger.debug("whatsapp link-failure counter unavailable: %s", e)

    # ---------------------------------------------------------------- webhook
    @staticmethod
    def verify_signature(raw_body: bytes, header: Optional[str]) -> bool:
        if not settings.WHATSAPP_APP_SECRET or not header or not header.startswith("sha256="):
            return False
        expected = hmac.new(settings.WHATSAPP_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, header.split("=", 1)[1])

    def _seen(self, message_id: str) -> bool:
        try:
            self.db._execute(f"INSERT INTO whatsapp_seen (message_id, seen_at) VALUES ({self.ph}, {self.ph})",
                             (message_id[:250], _now().isoformat()))
            return False
        except Exception:
            return True

    @staticmethod
    def extract_messages(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        out = []
        for entry in payload.get("entry") or []:
            for change in entry.get("changes") or []:
                value = change.get("value") or {}
                for msg in value.get("messages") or []:
                    out.append({"id": msg.get("id"), "from": re.sub(r"\D", "", str(msg.get("from") or "")),
                                "type": msg.get("type"), "text": ((msg.get("text") or {}).get("body") or "").strip()})
        return out

    def handle_payload(self, payload: Dict[str, Any], background: bool = True) -> int:
        msgs = [m for m in self.extract_messages(payload) if m["id"] and m["from"] and not self._seen(m["id"])]
        for m in msgs:
            if background:
                threading.Thread(target=self._handle_one, args=(m,), name="whatsapp", daemon=True).start()
            else:
                self._handle_one(m)
        return len(msgs)

    def _handle_one(self, m: Dict[str, Any]) -> None:
        phone, text = m["from"], m["text"]
        link = self.db._fetchone(f"SELECT user_id, language FROM whatsapp_links WHERE phone = {self.ph}", (phone,))
        lang = _detect_lang(text, (link or {}).get("language") or "en")
        try:
            match = LINK_RE.match(text or "")
            if match:
                ok = not self._link_blocked(phone) and self._link(phone, match.group(2), lang)
                if not ok:
                    self._note_link_failure(phone)
                self.send(phone, TEXT["linked" if ok else "bad_code"][lang])
                return
            if not link:
                self.send(phone, TEXT["welcome"][lang])
                return
            if m["type"] != "text" or not text:
                self.send(phone, TEXT["text_only"][lang])
                return
            uid = link["user_id"]
            if settings.SUBSCRIPTION_REQUIRED and not self.subs.is_active(uid):
                self.send(phone, TEXT["no_plan"][lang])
                return
            if lang != link.get("language"):
                self.db._execute(f"UPDATE whatsapp_links SET language = {self.ph} WHERE phone = {self.ph}", (lang, phone))
            user = self.db.get_user_by_id(uid) or {}
            claims = {"sub": uid, "role": user.get("role") or "student", "email": user.get("email"), "name": user.get("name")}
            result = self.chat.answer_query(query=text[:500], user_id=uid, claims=claims, language=lang)
            self.send(phone, format_answer(result, lang))
        except Exception as e:
            logger.exception("whatsapp message failed: %s", e)
            try:
                self.send(phone, TEXT["error"][lang])
            except Exception:
                pass

    # ------------------------------------------------------------------ send
    def send(self, phone: str, text: str) -> None:
        if self._sender:
            self._sender(phone, text)
            return
        if not self.enabled:
            logger.info("whatsapp disabled; not sending to %s", phone[-4:])
            return
        url = f"https://graph.facebook.com/{settings.WHATSAPP_GRAPH_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        body = json.dumps({"messaging_product": "whatsapp", "to": phone, "type": "text",
                           "text": {"body": text, "preview_url": False}}).encode()
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - fixed https URL
            r.read()
