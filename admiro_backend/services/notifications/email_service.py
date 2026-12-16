# -*- coding: utf-8 -*-
"""
Transactional email delivery.

Uses SMTP (any provider: SES, SendGrid, Resend, Postmark all expose SMTP) when
``SMTP_HOST`` is configured; otherwise logs the message (development only).
Delivery runs on a small background thread pool so request latency never
depends on the mail provider.
"""

import logging
import smtplib
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage

from admiro_backend.config.settings import settings

logger = logging.getLogger("admiro.email")
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="email")


class EmailService:
    def __init__(self, cfg=settings):
        self.cfg = cfg

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.SMTP_HOST)

    def _deliver(self, msg: EmailMessage) -> None:
        try:
            with smtplib.SMTP(self.cfg.SMTP_HOST, self.cfg.SMTP_PORT, timeout=15) as smtp:
                if self.cfg.SMTP_USE_TLS:
                    smtp.starttls()
                if self.cfg.SMTP_USER:
                    smtp.login(self.cfg.SMTP_USER, self.cfg.SMTP_PASSWORD or "")
                smtp.send_message(msg)
            logger.info("Email sent", extra={"to_domain": str(msg["To"]).split("@")[-1], "subject": msg["Subject"]})
        except Exception as e:
            logger.error("Email delivery failed: %s", e)

    def send(self, to: str, subject: str, body: str) -> None:
        if not self.enabled:
            if self.cfg.is_production:
                logger.error("SMTP not configured; dropping email '%s'", subject)
            else:
                logger.info("[dev email] to=%s subject=%s\n%s", to, subject, body)
            return
        msg = EmailMessage()
        msg["From"] = self.cfg.EMAIL_FROM
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        _executor.submit(self._deliver, msg)
