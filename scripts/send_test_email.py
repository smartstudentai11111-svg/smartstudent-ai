"""Send a test email with the current mail settings.

Run it after putting credentials in .env:

    .venv/Scripts/python.exe scripts/send_test_email.py you@example.com

It prints the provider that will be used and whether the send succeeded. It
never prints the key or the password.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config, mail  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python scripts/send_test_email.py <address>")
        return 2
    to = sys.argv[1].strip()
    provider = mail.provider()
    print(f"provider: {provider}")
    if provider == "outbox":
        print(
            "No provider is configured, so nothing is delivered.\n"
            "Add SMARTSTUDENT_RESEND_API_KEY (Resend) or SMARTSTUDENT_SMTP_HOST /"
            " SMARTSTUDENT_SMTP_USER / SMARTSTUDENT_SMTP_PASSWORD (e.g. Gmail) to .env."
        )
        return 1
    try:
        result = mail.send(
            to,
            "SmartStudent AI - test message",
            "This is a test message from your SmartStudent AI workspace.\n"
            "If you can read it, email delivery works.",
            "<p dir='rtl' style='font-family:Segoe UI,Tahoma,sans-serif'>"
            "هذه رسالة تجربة من SmartStudent AI. إذا وصلتك، فإرسال البريد يعمل.</p>",
        )
    except Exception as exc:  # noqa: BLE001
        print(f"failed: {type(exc).__name__}: {exc}")
        return 1
    print(f"sent via {result.get('provider')} to {to} (id: {result.get('id', '-')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
