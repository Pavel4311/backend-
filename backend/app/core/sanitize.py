import re
from typing import Any
import logging

SENSITIVE_KEYS = {
    "password", "token", "secret", "api_key", "apikey", "authorization",
    "email", "mail", "e_mail",
    "storage_key", "storagekey", "signed_url", "signedurl",
    "provider_url", "providerurl", "provider_payload", "providerpayload",
    "credential", "credentials",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
TOKENISH_RE = re.compile(r"\b(?:Bearer|token|secret)\s*[=:]\s*[\w\-\.]{8,}", re.IGNORECASE)


def sanitize_value(value: Any) -> Any:
    if isinstance(value, str):
        v = EMAIL_RE.sub("[redacted-email]", value)
        v = URL_RE.sub("[redacted-url]", v)
        v = TOKENISH_RE.sub("[redacted-token]", v)
        return v
    if isinstance(value, dict):
        return {k: ("[redacted]" if k.lower() in SENSITIVE_KEYS else sanitize_value(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_value(v) for v in value]
    return value


class SanitizingLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = sanitize_value(record.msg)
        if record.args:
            record.args = tuple(sanitize_value(a) for a in record.args) if isinstance(record.args, tuple) else sanitize_value(record.args)
        return True


def configure_logging():
    from app.core.config import settings

    handler = logging.StreamHandler()
    handler.addFilter(SanitizingLogFilter())
    root = logging.getLogger()
    if not root.handlers:
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").addFilter(SanitizingLogFilter())
