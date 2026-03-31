import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class TicketPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketCategory(str, Enum):
    BILLING = "billing"
    TECHNICAL = "technical"
    ACCOUNT = "account"
    GENERAL = "general"


class RecommendedAction(str, Enum):
    AUTO_RESOLVE = "auto_resolve"
    ESCALATE_TO_HUMAN = "escalate_to_human"
    PENDING_CUSTOMER_INFO = "pending_customer_info"


class Ticket(BaseModel):
    id: str = Field(default_factory=lambda: f"TKT-{uuid.uuid4().hex[:8].upper()}")
    customer_id: str
    subject: str
    description: str
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus = TicketStatus.OPEN
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sla_deadline: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    assignee: Optional[str] = None
    draft_response: Optional[str] = None


class KBArticle(BaseModel):
    id: str
    title: str
    content: str
    tags: list[str]
    category: str


class ToolCallRecord(BaseModel):
    tool_name: str
    input: dict[str, Any]
    output: dict[str, Any]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duration_ms: float


class AgentResult(BaseModel):
    ticket_id: str
    ticket: Ticket
    resolution_summary: str
    draft_response: str
    recommended_action: RecommendedAction
    knowledge_articles_used: list[str]
    tool_calls: list[ToolCallRecord]
    success: bool
    error: Optional[str] = None


class CustomerRequest(BaseModel):
    customer_id: str
    message: str
    channel: str = "email"
