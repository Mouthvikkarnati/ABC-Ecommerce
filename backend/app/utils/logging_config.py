import contextvars
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from logging.handlers import RotatingFileHandler

BASE_DIR = Path(__file__).resolve().parents[2]
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
request_id_context = contextvars.ContextVar("request_id", default="-")


class RequestContextFilter(logging.Filter):
    """Attach the current request ID to each log record."""

    def filter(self, record):
        record.request_id = request_id_context.get()
        return True


class StructuredJsonFormatter(logging.Formatter):
    """Format log records as single-line JSON objects."""

    def format(self, record):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", request_id_context.get()),
        }
        for field in (
            "http_method",
            "path",
            "status_code",
            "duration_ms",
            "user_id",
            "role",
            "authorized",
            "verification_id",
            "checkout_id",
            "amount",
            "order_id",
        ):
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)

def setup_logging():
    formatter = StructuredJsonFormatter()
    request_filter = RequestContextFilter()
    file_handler = RotatingFileHandler(
        LOG_DIR / "app.log", maxBytes=5_000_000, backupCount=3,encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(request_filter)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(request_filter)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)