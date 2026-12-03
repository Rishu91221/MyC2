import re
import logging
from typing import Any

from routes import HEADERS

REDACTED = "***REDACTED***"

SENSITIVE_HEADERS = {v.lower() for v in HEADERS.values()} | {
    "authorization", "cookie", "set-cookie", "x-api-key",
}

B64_LONG = re.compile(r"[A-Za-z0-9+/=_-]{64,}")
HEX_LONG = re.compile(r"\b[0-9a-fA-F]{64,}\b")

SENSITIVE_KEYS = {
    "psk", "key", "secret", "token", "session", "dek", "kek", "master_key",
    "signature", "sig", "ciphertext", "wrapped_dek", "password",
}


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._scrub(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: (REDACTED if k.lower() in SENSITIVE_KEYS
                        else self._scrub_value(v))
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(self._scrub_value(a)
                                    for a in record.args)
        return True

    def _scrub(self, s: str) -> str:
        s = B64_LONG.sub(REDACTED, s)
        s = HEX_LONG.sub(REDACTED, s)
        for h in SENSITIVE_HEADERS:
            s = re.sub(rf"(?i){re.escape(h)}\s*[:=]\s*\S+",
                       f"{h}: {REDACTED}", s)
        return s

    def _scrub_value(self, v: Any) -> Any:
        if isinstance(v, (bytes, bytearray)):
            return REDACTED
        if isinstance(v, str):
            return self._scrub(v)
        if isinstance(v, dict):
            return {k: (REDACTED if k.lower() in SENSITIVE_KEYS
                        else self._scrub_value(val))
                    for k, val in v.items()}
        return v
