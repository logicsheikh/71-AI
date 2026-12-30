"""PII detection and redaction for text collected from public sources."""

from __future__ import annotations

import re

REDACTED_EMAIL = "[REDACTED_EMAIL]"
REDACTED_PHONE = "[REDACTED_PHONE]"

EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w-])")
# Bangladeshi mobile numbers: 01[3-9]xxxxxxxx, optionally +880 / 880 prefixed.
PHONE_RE = re.compile(r"(?<![\w+])(?:\+880|880|0)[\s-]?1[3-9](?:[\s-]?\d){8}(?!\d)")


def redact_pii(text: str) -> tuple[str, dict[str, int]]:
    """Replace emails and Bangladeshi phone numbers with redaction markers.

    Returns the redacted text and a count per PII category.
    """
    counts = {"email": 0, "phone": 0}
    text, counts["email"] = EMAIL_RE.subn(REDACTED_EMAIL, text)
    text, counts["phone"] = PHONE_RE.subn(REDACTED_PHONE, text)
    return text, counts
