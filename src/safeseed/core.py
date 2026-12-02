"""Core deterministic PII detection and anonymization engine."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import re
import secrets
from typing import Any

# Compiled regex patterns for common PII and secrets
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.-]?\d{3,4}[\s.-]?\d{3,4}(?!\w)")
CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
SECRET_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,})\b"
)


def _deterministic_token(value: str, salt: str, length: int = 8) -> str:
    """Return a deterministic hex token for a given value and salt."""
    digest = hmac.new(salt.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()
    return digest[:length]


def anonymize_email(email: str, salt: str) -> str:
    """Anonymize an email deterministically using RFC 2606 .test domain."""
    token = _deterministic_token(email.lower(), salt, 8)
    return f"user_{token}@example.test"


def anonymize_ipv4(ip: str, salt: str) -> str:
    """Anonymize an IPv4 address into TEST-NET-1 (192.0.2.0/24)."""
    token = _deterministic_token(ip, salt, 2)
    last_octet = (int(token, 16) % 253) + 1
    return f"192.0.2.{last_octet}"


def anonymize_phone(phone: str, salt: str) -> str:
    """Anonymize a phone number into a synthetic 555 number."""
    token = _deterministic_token(re.sub(r"\D", "", phone), salt, 4)
    num = int(token, 16) % 10000
    return f"+1-555-010-{num:04d}"


def _luhn_valid(digits: str) -> bool:
    """Return True if digit string passes Luhn checksum."""
    total = 0
    reverse_digits = digits[::-1]
    for i, ch in enumerate(reverse_digits):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def anonymize_card(card: str) -> str:
    """Mask a Luhn-valid credit card number, preserving only the last 4 digits."""
    digits = re.sub(r"\D", "", card)
    if len(digits) < 13 or len(digits) > 16 or not _luhn_valid(digits):
        return card
    return f"XXXX-XXXX-XXXX-{digits[-4:]}"


def scrub_text(text: str, salt: str | None = None) -> str:
    """Scrub PII and secrets from arbitrary text using an ephemeral salt if omitted."""
    if not text:
        return text
    active_salt = salt if salt is not None else secrets.token_hex(16)
    result = SECRET_RE.sub("[REDACTED_SECRET]", text)
    result = EMAIL_RE.sub(lambda m: anonymize_email(m.group(0), active_salt), result)
    result = IPV4_RE.sub(lambda m: anonymize_ipv4(m.group(0), active_salt), result)
    result = CARD_RE.sub(lambda m: anonymize_card(m.group(0)), result)
    result = PHONE_RE.sub(lambda m: anonymize_phone(m.group(0), active_salt), result)
    return result


def scrub_json_data(data: Any, salt: str | None = None) -> Any:
    """Recursively scrub PII from parsed JSON data with consistent salt."""
    active_salt = salt if salt is not None else secrets.token_hex(16)
    if isinstance(data, dict):
        return {k: scrub_json_data(v, active_salt) for k, v in data.items()}
    if isinstance(data, list):
        return [scrub_json_data(item, active_salt) for item in data]
    if isinstance(data, str):
        return scrub_text(data, active_salt)
    return data


def scrub_csv_text(csv_text: str, salt: str | None = None) -> str:
    """Scrub PII from CSV text while preserving headers and cross-row consistency."""
    if not csv_text.strip():
        return csv_text
    active_salt = salt if salt is not None else secrets.token_hex(16)
    reader = csv.reader(io.StringIO(csv_text))
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    rows = list(reader)
    if not rows:
        return csv_text
    writer.writerow(rows[0])  # Preserve header row
    for row in rows[1:]:
        writer.writerow([scrub_text(cell, active_salt) for cell in row])
    return output.getvalue()


def scrub_json_text(json_text: str, salt: str | None = None) -> str:
    """Scrub PII from a JSON string."""
    active_salt = salt if salt is not None else secrets.token_hex(16)
    parsed = json.loads(json_text)
    scrubbed = scrub_json_data(parsed, active_salt)
    return json.dumps(scrubbed, indent=2, ensure_ascii=False)
