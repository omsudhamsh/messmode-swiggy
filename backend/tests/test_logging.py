from __future__ import annotations

import logging

from app.core.logging import REDACTED, RedactSensitiveQueryFilter


def _access_record(path: str) -> logging.LogRecord:
    return logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg='%s - "%s %s HTTP/%s" %d',
        args=("127.0.0.1:1234", "GET", path, "1.1", 302),
        exc_info=None,
    )


def test_access_log_filter_redacts_oauth_code_and_state() -> None:
    record = _access_record(
        "/v1/integrations/swiggy/callback?code=super-secret-code&state=super-secret-state&keep=1"
    )
    assert RedactSensitiveQueryFilter().filter(record) is True
    request_target = record.args[2]
    assert "super-secret" not in request_target
    assert f"code={REDACTED}" in request_target
    assert f"state={REDACTED}" in request_target
    assert "keep=1" in request_target


def test_access_log_filter_leaves_normal_requests_untouched() -> None:
    record = _access_record("/v1/tonight?at=2026-12-21T18:00:00%2B05:30")
    assert RedactSensitiveQueryFilter().filter(record) is True
    assert record.args[2] == "/v1/tonight?at=2026-12-21T18:00:00%2B05:30"
