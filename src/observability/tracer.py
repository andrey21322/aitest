import time
import uuid
from datetime import datetime, timezone
from typing import Any

import structlog

from ..agent.models import ToolCallRecord


def _configure_structlog() -> None:
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.BoundLogger,
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
    )


_configure_structlog()
_base_logger = structlog.get_logger()


class Tracer:
    def __init__(self, request_id: str | None = None) -> None:
        self.request_id = request_id or str(uuid.uuid4())
        self.started_at = datetime.now(timezone.utc)
        self._tool_calls: list[ToolCallRecord] = []
        self._events: list[dict[str, Any]] = []
        self._log = _base_logger.bind(request_id=self.request_id)

    def log_event(self, event: str, **kwargs: Any) -> None:
        record: dict[str, Any] = {
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **kwargs,
        }
        self._events.append(record)
        self._log.info(event, **kwargs)

    def record_tool_call(
        self,
        tool_name: str,
        inputs: dict[str, Any],
        output: dict[str, Any],
        duration_ms: float,
    ) -> ToolCallRecord:
        record = ToolCallRecord(
            tool_name=tool_name,
            input=inputs,
            output=output,
            duration_ms=round(duration_ms, 2),
        )
        self._tool_calls.append(record)
        self._log.info(
            "tool_executed",
            tool=tool_name,
            duration_ms=record.duration_ms,
        )
        return record

    def get_tool_calls(self) -> list[ToolCallRecord]:
        return list(self._tool_calls)

    def get_trace_summary(self) -> dict[str, Any]:
        duration_ms = (datetime.now(timezone.utc) - self.started_at).total_seconds() * 1000
        return {
            "request_id": self.request_id,
            "started_at": self.started_at.isoformat(),
            "total_duration_ms": round(duration_ms, 2),
            "tool_calls_count": len(self._tool_calls),
            "events": self._events,
            "tool_calls": [tc.model_dump(mode="json") for tc in self._tool_calls],
        }
