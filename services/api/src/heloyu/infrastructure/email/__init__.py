"""Outgoing e-mail. SMTP (Mailpit in development and test) or Resend, chosen by EMAIL_PROVIDER."""

import asyncio
import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import make_msgid
from typing import Protocol

import httpx

from heloyu.core.config import Settings

logger = logging.getLogger("heloyu.email")


@dataclass(frozen=True)
class OutgoingEmail:
    to: str
    subject: str
    text: str
    html: str
    language: str = "en"


class EmailSender(Protocol):
    async def send(self, message: OutgoingEmail) -> None: ...


class SmtpSender:
    def __init__(self, settings: Settings) -> None:
        self._host = settings.smtp_host
        self._port = settings.smtp_port
        self._from = settings.email_from

    def _send_sync(self, message: OutgoingEmail) -> None:
        mail = EmailMessage()
        mail["From"] = self._from
        mail["To"] = message.to
        mail["Subject"] = message.subject
        mail["Message-ID"] = make_msgid(domain="heloyu.local")
        mail["Content-Language"] = message.language
        mail.set_content(message.text)
        mail.add_alternative(message.html, subtype="html")
        with smtplib.SMTP(self._host, self._port, timeout=10) as smtp:
            smtp.send_message(mail)

    async def send(self, message: OutgoingEmail) -> None:
        await asyncio.to_thread(self._send_sync, message)


class ResendSender:
    """Resend HTTP API adapter. Inactive unless EMAIL_PROVIDER=resend (needs a verified sending domain)."""

    endpoint = "https://api.resend.com/emails"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._key = settings.resend_api_key.get_secret_value()
        self._from = settings.email_from
        self._client = client

    async def send(self, message: OutgoingEmail) -> None:
        if not self._key:
            raise RuntimeError("RESEND_API_KEY is not configured")
        payload = {
            "from": self._from,
            "to": [message.to],
            "subject": message.subject,
            "text": message.text,
            "html": message.html,
        }
        headers = {"Authorization": f"Bearer {self._key}"}
        if self._client is not None:
            response = await self._client.post(self.endpoint, json=payload, headers=headers)
        else:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(self.endpoint, json=payload, headers=headers)
        response.raise_for_status()


def sender_for(settings: Settings) -> EmailSender:
    return ResendSender(settings) if settings.email_provider == "resend" else SmtpSender(settings)


async def deliver(sender: EmailSender, message: OutgoingEmail) -> None:
    """Send, logging (redacted) instead of raising: callers run this after the response is sent."""
    try:
        await sender.send(message)
    except Exception:
        logger.exception("E-mail delivery failed (subject %r)", message.subject)
