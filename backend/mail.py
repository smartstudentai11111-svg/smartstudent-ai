"""Outbound email for verification and password reset.

Settings are read from ``.env`` on every send, not only at start-up, so adding
an App Password or an API key starts working immediately - no restart needed.

Three providers, chosen by what is configured:

``resend``  ``SMARTSTUDENT_RESEND_API_KEY`` (or ``RESEND_API_KEY``) is set.
``smtp``    ``SMARTSTUDENT_SMTP_HOST`` is set (Gmail, Outlook, a school server).
``outbox``  nothing is configured: messages are written to
            ``data/mail/outbox.jsonl`` and logged, and the API hands the link back
            to the local page so the flow can still be completed and tested.

Nothing logs a token or a password; the outbox exists only on this machine.
"""

from __future__ import annotations

import json
import logging
import os
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from . import config

log = logging.getLogger(__name__)
OUTBOX = config.DATA_DIR / "mail" / "outbox.jsonl"


MANAGED_KEYS = (
    "SMARTSTUDENT_SMTP_HOST",
    "SMARTSTUDENT_SMTP_PORT",
    "SMARTSTUDENT_SMTP_USER",
    "SMARTSTUDENT_SMTP_PASSWORD",
    "SMARTSTUDENT_SMTP_STARTTLS",
    "SMARTSTUDENT_MAIL_FROM",
    "SMARTSTUDENT_RESEND_API_KEY",
    "RESEND_API_KEY",
)
# What the process started with, so a key removed from .env is not left behind
# in the environment (load_dotenv only ever adds or overrides).
_STARTUP_ENV = {name: os.environ.get(name) for name in MANAGED_KEYS}


def _refresh_env() -> None:
    """Re-read .env so a key added or removed while running takes effect."""
    path = config.BASE_DIR / ".env"
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, raw = line.split("=", 1)
            values[key.strip()] = raw.strip().strip('"').strip("'")
    for name in MANAGED_KEYS:
        os.environ.pop(name, None)
    for name, value in _STARTUP_ENV.items():
        if value:
            os.environ[name] = value
    for name in MANAGED_KEYS:
        if name in values:
            os.environ[name] = values[name]


def _settings() -> dict:
    _refresh_env()

    def value(name: str, default: str = "") -> str:
        return (os.getenv(name) or default).strip()

    resend_key = value("SMARTSTUDENT_RESEND_API_KEY") or value("RESEND_API_KEY")
    smtp_host = value("SMARTSTUDENT_SMTP_HOST")
    smtp_user = value("SMARTSTUDENT_SMTP_USER")
    mail_from = value("SMARTSTUDENT_MAIL_FROM")
    if not mail_from:
        mail_from = (
            f"SmartStudent AI <{smtp_user}>"
            if smtp_host and smtp_user
            else "SmartStudent AI <onboarding@resend.dev>"
        )
    return {
        "provider": "resend" if resend_key else "smtp" if smtp_host else "outbox",
        "resend_key": resend_key,
        "from": mail_from,
        "smtp_host": smtp_host,
        "smtp_port": int(value("SMARTSTUDENT_SMTP_PORT", "587") or 587),
        "smtp_user": smtp_user,
        "smtp_password": value("SMARTSTUDENT_SMTP_PASSWORD"),
        "starttls": value("SMARTSTUDENT_SMTP_STARTTLS", "1").lower() not in {"0", "false", "no", "off"},
    }


def provider() -> str:
    return _settings()["provider"]


def configured() -> bool:
    return provider() != "outbox"


def sender() -> str:
    return _settings()["from"]


def _write_outbox(message: dict) -> None:
    OUTBOX.parent.mkdir(parents=True, exist_ok=True)
    with OUTBOX.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(message, ensure_ascii=False) + "\n")


def send(to: str, subject: str, text: str, html: str | None = None) -> dict:
    settings = _settings()
    kind = settings["provider"]

    if kind == "resend":
        import httpx

        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings['resend_key']}"},
            json={
                "from": settings["from"],
                "to": [to],
                "subject": subject,
                "text": text,
                "html": html or f"<pre>{text}</pre>",
            },
            timeout=20,
        )
        if response.status_code >= 400:
            raise RuntimeError(
                f"Resend rejected the message ({response.status_code}): {response.text[:200]}"
            )
        return {"provider": kind, "id": response.json().get("id")}

    if kind == "smtp":
        message = EmailMessage()
        message["From"] = settings["from"]
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        if html:
            message.add_alternative(html, subtype="html")
        if settings["smtp_port"] == 465:
            server = smtplib.SMTP_SSL(settings["smtp_host"], settings["smtp_port"], timeout=25)
        else:
            server = smtplib.SMTP(settings["smtp_host"], settings["smtp_port"], timeout=25)
        try:
            if settings["starttls"] and settings["smtp_port"] != 465:
                server.starttls(context=ssl.create_default_context())
            if settings["smtp_user"]:
                try:
                    server.login(settings["smtp_user"], settings["smtp_password"])
                except smtplib.SMTPAuthenticationError as exc:
                    raise RuntimeError(
                        "The mail server rejected the sign-in (535). For Gmail use a "
                        "16-character App Password created at "
                        "https://myaccount.google.com/apppasswords with 2-step "
                        "verification enabled - not your normal password."
                    ) from exc
            server.send_message(message)
        finally:
            server.quit()
        return {"provider": kind}

    _write_outbox(
        {
            "to": to,
            "subject": subject,
            "text": text,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
    )
    log.info("Email for %s written to the local outbox (%s)", to, subject)
    return {"provider": "outbox"}


def _layout(title: str, body: str, link: str, button: str) -> str:
    return f"""<!doctype html><html dir="rtl"><body style="font-family:Segoe UI,Tahoma,sans-serif;background:#f5f6fa;padding:24px">
  <div style="max-width:520px;margin:auto;background:#fff;border-radius:14px;padding:28px">
    <h2 style="margin:0 0 12px;color:#1e1b4b">{title}</h2>
    <p style="color:#334155;line-height:1.7">{body}</p>
    <p style="text-align:center;margin:26px 0">
      <a href="{link}" style="background:#4f46e5;color:#fff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:600">{button}</a>
    </p>
    <p style="color:#64748b;font-size:13px">If the button does not work, copy this link:<br>{link}</p>
  </div></body></html>"""


def verification_email(to: str, name: str, link: str) -> dict:
    title = "تأكيد بريدك في SmartStudent AI"
    body = f"أهلاً {name}، اضغط الزر لتأكيد بريدك الإلكتروني وتشغيل التنبيهات وحماية حسابك."
    text = f"{title}\n\n{body}\n\n{link}\n\nThe link expires in {config.VERIFY_TOKEN_MINUTES // 60} hours."
    return send(to, title, text, _layout(title, body, link, "تأكيد البريد"))


def reset_email(to: str, name: str, link: str) -> dict:
    title = "إعادة تعيين كلمة المرور"
    body = (
        f"أهلاً {name}، وصلنا طلب لإعادة تعيين كلمة المرور. "
        "اضغط الزر لاختيار كلمة مرور جديدة. إذا لم تطلب ذلك فتجاهل هذه الرسالة."
    )
    text = f"{title}\n\n{body}\n\n{link}\n\nThe link expires in {config.RESET_TOKEN_MINUTES} minutes."
    return send(to, title, text, _layout(title, body, link, "كلمة مرور جديدة"))