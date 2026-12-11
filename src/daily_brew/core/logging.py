import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_FIELDS = (
    "method",
    "route",
    "status",
    "duration_ms",
    "security_event",
    "provider_ms",
    "input_tokens",
    "output_tokens",
    "retrieval_ms",
    "verification_ms",
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                **({"request_id": request_id.get()} if request_id.get() else {}),
                **{
                    key: getattr(record, key) for key in _FIELDS if hasattr(record, key)
                },
            }
        )


def configure_logging(level: str) -> logging.Logger:
    logger = logging.getLogger("daily_brew")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
