"""Tests for structured JSON logging functionality."""

import json
import logging

from app.utils.logging_config import StructuredJsonFormatter


def test_structured_log_formatter_emits_json():
    """Structured log records serialize request metadata as JSON."""
    record = logging.LogRecord(
        "api", logging.INFO, "main.py", 1, "request.completed", (), None
    )
    record.request_id = "request-123"
    record.http_method = "GET"
    record.path = "/health"
    record.status_code = 200

    payload = json.loads(StructuredJsonFormatter().format(record))

    assert payload["request_id"] == "request-123"
    assert payload["http_method"] == "GET"
    assert payload["path"] == "/health"
    assert payload["status_code"] == 200
    assert "timestamp" in payload
    assert payload["level"] == "INFO"
    assert payload["logger"] == "api"
    assert payload["message"] == "request.completed"

