"""Localised account e-mails (EN/AR). Codes are shown as text; links use the app's deep-link scheme."""

import html
from typing import Literal

from heloyu.infrastructure.email import OutgoingEmail

Kind = Literal[
    "verify",
    "account_exists",
    "recovery",
    "campus",
    "staff_invite",
    "staff_recovery",
    "language_open",
    "introduction",
]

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
        "staff_invite": {
            "subject": "Your Heloyu staff account: {code}",
            "lead": (
                "You have a Heloyu staff account. Open the admin, choose “Set password” and enter this code:"
            ),
            "tail": (
                "The code works for 1 hour. You'll also set up an authenticator app when you first sign in."
            ),
        },
        "staff_recovery": {
            "subject": "Reset your Heloyu staff password: {code}",
            "lead": "Enter this code in the Heloyu admin to choose a new password:",
            "tail": "The code works for 1 hour. If you didn't ask for this, tell an administrator.",
        },
        "language_open": {
            "subject": "{name} is open on Heloyu",
            "lead": (
                "You asked us to tell you when {name} opens. It's open now: open Heloyu to find a partner."
            ),
            "tail": (
                "You're getting this because you joined the waiting list. We won't write about it again."
            ),
        },
        # Content-free on purpose (brief §2.11): no name, photo, language or university.
        "introduction": {
            "subject": "Someone would like to say hello",
            "lead": "Someone on Heloyu would like to say hello. Open the app to see your introduction.",
            "tail": (
                "You're getting this because e-mails about new introductions are on. "
                "You can turn them off in Settings, under Notifications."
            ),
        },
        "campus": {
            "subject": "Your Heloyu university code: {code}",
            "lead": "Enter this code in Heloyu to confirm your university email:",
            "tail": (
                "The code works for 10 minutes. Heloyu doesn't keep this address. "
                "If you didn't ask for this, ignore this email."
            ),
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
        "staff_invite": {
            "subject": "حسابك كموظف في هيلويو: {code}",
            "lead": "لديك حساب موظف في هيلويو. افتح لوحة الإدارة واختر «تعيين كلمة المرور» وأدخل هذا الرمز:",
            "tail": "الرمز صالح لمدة ساعة واحدة. ستُعِدّ أيضًا تطبيق مصادقة عند تسجيل دخولك الأول.",
        },
        "staff_recovery": {
            "subject": "إعادة تعيين كلمة مرور الموظف في هيلويو: {code}",
            "lead": "أدخل هذا الرمز في لوحة إدارة هيلويو لاختيار كلمة مرور جديدة:",
            "tail": "الرمز صالح لمدة ساعة واحدة. إن لم تطلب ذلك، أخبر أحد المسؤولين.",
        },
        "language_open": {
            "subject": "أصبحت {name} متاحة في هيلويو",
            "lead": "طلبت أن نخبرك حين تُفتح {name}. إنها متاحة الآن: افتح هيلويو لتجد شريكًا.",
            "tail": "تصلك هذه الرسالة لأنك انضممت إلى قائمة الانتظار. لن نراسلك بشأنها مجددًا.",
        },
        "introduction": {
            "subject": "هناك من يودّ أن يقول لك مرحبًا",
            "lead": "هناك من يودّ أن يقول لك مرحبًا في هيلويو. افتح التطبيق لترى التعارف.",
            "tail": (
                "تصلك هذه الرسالة لأن رسائل التعارف الجديد مفعّلة. يمكنك إيقافها من الإعدادات، ضمن الإشعارات."
            ),
        },
        "campus": {
            "subject": "رمز جامعتك في هيلويو: {code}",
            "lead": "أدخل هذا الرمز في هيلويو لتأكيد بريدك الجامعي:",
            "tail": (
                "الرمز صالح لمدة ١٠ دقائق. لا يحتفظ هيلويو بهذا العنوان. إن لم تطلب ذلك، تجاهل هذه الرسالة."  # noqa: RUF001
            ),
        },
    },
}


def render(kind: Kind, to: str, language: str, code: str | None = None, name: str = "") -> OutgoingEmail:
    language = language if language in _COPY else "en"
    copy = {key: value.format(code=code or "", name=name) for key, value in _COPY[language][kind].items()}
    direction = "rtl" if language == "ar" else "ltr"
    subject = copy["subject"]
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
