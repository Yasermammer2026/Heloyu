"""Localised account e-mails (EN/AR). Codes are shown as text; links use the app's deep-link scheme."""

import html
from typing import Literal

from heloyu.infrastructure.email import OutgoingEmail

Kind = Literal["verify", "account_exists", "recovery"]

_COPY: dict[str, dict[Kind, dict[str, str]]] = {
    "en": {
        "verify": {
            "subject": "Your Heloyu code: {code}",
            "lead": "Welcome to Heloyu. Enter this code in the app to confirm your email:",
            "tail": "The code works for 24 hours. If you didn't sign up, ignore this email.",
        },
        "account_exists": {
            "subject": "You already have a Heloyu account",
            "lead": "Someone tried to create a Heloyu account with this email. You already have one.",
            "tail": (
                "If it was you, sign in, or choose “Forgot password?” in the app. If not, ignore this email."
            ),
        },
        "recovery": {
            "subject": "Reset your Heloyu password: {code}",
            "lead": "Enter this code in the app to choose a new password:",
            "tail": "The code works for 1 hour. If you didn't ask for this, ignore this email.",
        },
    },
    "ar": {
        "verify": {
            "subject": "رمزك في هيلويو: {code}",
            "lead": "أهلًا بك في هيلويو. أدخل هذا الرمز في التطبيق لتأكيد بريدك الإلكتروني:",
            "tail": "الرمز صالح لمدة ٢٤ ساعة. إن لم تنشئ حسابًا، تجاهل هذه الرسالة.",
        },
        "account_exists": {
            "subject": "لديك حساب في هيلويو بالفعل",
            "lead": "حاول أحدهم إنشاء حساب في هيلويو بهذا البريد الإلكتروني، ولديك حساب بالفعل.",
            "tail": (
                "إن كنت أنت، سجّل الدخول أو اختر «نسيت كلمة المرور؟» في التطبيق. "
                "وإن لم تكن أنت، تجاهل هذه الرسالة."
            ),
        },
        "recovery": {
            "subject": "إعادة تعيين كلمة المرور في هيلويو: {code}",
            "lead": "أدخل هذا الرمز في التطبيق لاختيار كلمة مرور جديدة:",
            "tail": "الرمز صالح لمدة ساعة واحدة. إن لم تطلب ذلك، تجاهل هذه الرسالة.",
        },
    },
}


def render(kind: Kind, to: str, language: str, code: str | None = None) -> OutgoingEmail:
    language = language if language in _COPY else "en"
    copy = _COPY[language][kind]
    direction = "rtl" if language == "ar" else "ltr"
    subject = copy["subject"].format(code=code or "")
    code_html = (
        f'<p style="font-size:32px;font-weight:800;letter-spacing:6px;margin:24px 0" dir="ltr">'
        f"{html.escape(code)}</p>"
        if code
        else ""
    )
    body_html = (
        f'<div dir="{direction}" lang="{language}" style="font-family:Figtree,Arial,sans-serif;'
        f'background:#FFF7EC;color:#1B1B1F;padding:24px">'
        f'<p style="font-size:22px;font-weight:800">heloyu</p>'
        f"<p>{html.escape(copy['lead'])}</p>{code_html}<p>{html.escape(copy['tail'])}</p></div>"
    )
    text = "\n\n".join(part for part in (copy["lead"], code or "", copy["tail"]) if part)
    return OutgoingEmail(to=to, subject=subject, text=text, html=body_html, language=language)
