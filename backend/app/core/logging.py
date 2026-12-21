from __future__ import annotations

import logging
from urllib.parse import parse_qsl, urlencode

# Query parameters that can carry OAuth authorization codes, tokens, or CSRF state.
# These must never be written to access logs verbatim.
SENSITIVE_QUERY_KEYS = frozenset(
    {
        "access_token",
        "code",
        "code_verifier",
        "error_description",
        "id_token",
        "refresh_token",
        "state",
        "token",
    }
)
REDACTED = "redacted"


class RedactSensitiveQueryFilter(logging.Filter):
    """Mask sensitive query parameter values in uvicorn access log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if not isinstance(args, tuple) or len(args) < 3:
            return True
        request_target = args[2]
        if not isinstance(request_target, str) or "?" not in request_target:
            return True
        path, query = request_target.split("?", 1)
        if not query:
            return True
        pairs = parse_qsl(query, keep_blank_values=True)
        if not any(key.lower() in SENSITIVE_QUERY_KEYS for key, _ in pairs):
            return True
        redacted_pairs = [
            (key, REDACTED if key.lower() in SENSITIVE_QUERY_KEYS else value)
            for key, value in pairs
        ]
        updated = list(args)
        updated[2] = f"{path}?{urlencode(redacted_pairs)}"
        record.args = tuple(updated)
        return True


def install_access_log_redaction() -> None:
    """Attach the redaction filter once to uvicorn's access logger."""
    access_logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, RedactSensitiveQueryFilter) for item in access_logger.filters):
        access_logger.addFilter(RedactSensitiveQueryFilter())
