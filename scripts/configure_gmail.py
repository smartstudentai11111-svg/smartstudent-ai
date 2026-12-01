"""Store Gmail SMTP settings in .env and prove that sending works.

Usage (from the project folder):

    .venv\\Scripts\\python.exe scripts\\configure_gmail.py

It asks for the Gmail address and the 16-character App Password (typed hidden),
writes the SMARTSTUDENT_SMTP_* keys into .env without touching anything else,
then sends a real test message to that same address. The password is never
printed. Restart the server afterwards so it picks up the new settings.

Console output stays in ASCII: a Windows console with a legacy code page cannot
print Arabic and would crash the script.
"""

from __future__ import annotations

import getpass
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ENV = BASE / ".env"


def upsert(values: dict[str, str]) -> None:
    lines: list[str] = []
    if ENV.exists():
        lines = ENV.read_text(encoding="utf-8").splitlines()
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if key in values and not line.strip().startswith("#"):
            out.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            out.append(line)
    for key, value in values.items():
        if key not in seen:
            out.append(f"{key}={value}")
    ENV.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")


def main() -> int:
    print("Gmail SMTP setup for SmartStudent AI")
    print("Requirements: 2-step verification ON, and a 16-character App Password.")
    print("Create one at: https://myaccount.google.com/apppasswords")
    email = input("Gmail address: ").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$", email):
        print("ERROR: that does not look like an email address.")
        return 2

    if sys.stdin is not None and sys.stdin.isatty():
        raw = getpass.getpass("App Password (16 chars, hidden): ")
    else:
        # Redirected input: getpass would wait on the console and hang.
        raw = input("App Password (16 chars): ")
    app_password = re.sub(r"\s+", "", raw)
    if len(app_password) != 16:
        print(f"ERROR: length after removing spaces is {len(app_password)}, expected 16.")
        print("Create a fresh App Password and try again.")
        return 2

    upsert(
        {
            "SMARTSTUDENT_SMTP_HOST": "smtp.gmail.com",
            "SMARTSTUDENT_SMTP_PORT": "587",
            "SMARTSTUDENT_SMTP_USER": email,
            "SMARTSTUDENT_SMTP_PASSWORD": app_password,
            "SMARTSTUDENT_MAIL_FROM": f"SmartStudent AI <{email}>",
        }
    )
    print(f"Saved to {ENV.name} (password hidden).")

    print("Sending a test message...")
    result = subprocess.run(
        [sys.executable, str(BASE / "scripts" / "send_test_email.py"), email],
        cwd=str(BASE),
    )
    if result.returncode != 0:
        print("Send failed. Check that the password is an App Password and 2-step is on.")
        return result.returncode
    print("Test sent. Check the inbox (and Spam). Now restart the server:")
    print("  .venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
