import smtplib

import httpx
import pytest

from heloyu.core.config import Settings
from heloyu.infrastructure.email import OutgoingEmail, ResendSender, SmtpSender, deliver, sender_for
from heloyu.modules.auth.emails import render


def test_verify_email_in_english_carries_the_code() -> None:
    mail = render("verify", "a@example.com", "en", "123456")
    assert "123456" in mail.subject
    assert "123456" in mail.text
    assert "123456" in mail.html
    assert 'dir="ltr"' in mail.html
    assert mail.language == "en"


def test_arabic_email_is_right_to_left_but_the_code_stays_left_to_right() -> None:
    mail = render("recovery", "a@example.com", "ar", "654321")
    assert 'dir="rtl"' in mail.html
    assert 'lang="ar"' in mail.html
    assert (
        '<p style="font-size:32px;font-weight:800;letter-spacing:6px;margin:24px 0" dir="ltr">654321'
        in mail.html
    )
    assert "هيلويو" in mail.subject


def test_account_exists_email_has_no_code_and_unknown_language_falls_back_to_english() -> None:
    mail = render("account_exists", "a@example.com", "fr")
    assert mail.language == "en"
    assert not any(ch.isdigit() for ch in mail.text)


def test_sender_selection() -> None:
    assert isinstance(sender_for(Settings(_env_file=None)), SmtpSender)
    assert isinstance(sender_for(Settings(_env_file=None, email_provider="resend")), ResendSender)


async def test_resend_adapter_posts_the_message() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": "x"})

    settings = Settings(_env_file=None, email_provider="resend", resend_api_key="re_test_key")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await ResendSender(settings, client).send(OutgoingEmail("a@example.com", "S", "T", "<p>H</p>"))
    assert seen[0].headers["Authorization"] == "Bearer re_test_key"
    assert b'"to":["a@example.com"]' in seen[0].content.replace(b" ", b"")


async def test_resend_without_a_key_refuses() -> None:
    settings = Settings(_env_file=None, resend_api_key="")
    with pytest.raises(RuntimeError, match="RESEND_API_KEY"):
        await ResendSender(settings).send(OutgoingEmail("a@example.com", "S", "T", "H"))


async def test_deliver_logs_failures_instead_of_raising(caplog: pytest.LogCaptureFixture) -> None:
    class Broken:
        async def send(self, message: OutgoingEmail) -> None:
            raise ConnectionError("smtp down")

    await deliver(Broken(), OutgoingEmail("a@example.com", "Subject", "T", "H"))
    assert "E-mail delivery failed" in caplog.text


async def test_smtp_sender_reports_connection_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    # Deterministic: a refused connection, without depending on how the host treats a closed port.
    def refuse(*_: object, **__: object) -> None:
        raise ConnectionRefusedError("refused")

    monkeypatch.setattr(smtplib, "SMTP", refuse)
    settings = Settings(_env_file=None, smtp_host="127.0.0.1", smtp_port=1)
    with pytest.raises(ConnectionRefusedError):
        await SmtpSender(settings).send(OutgoingEmail("a@example.com", "S", "T", "H"))
