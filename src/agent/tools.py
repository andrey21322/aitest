from datetime import datetime, timedelta, timezone
from typing import Any

from ..agent.models import Ticket, TicketCategory, TicketPriority, TicketStatus
from ..store.knowledge_base import KnowledgeBase
from ..store.ticket_store import TicketStore, TicketNotFoundError

_SLA_HOURS: dict[str, int] = {
    "critical": 1,
    "high": 4,
    "medium": 24,
    "low": 72,
}

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "get_customer_history",
        "description": (
            "Retrieve the support ticket history for a customer including past tickets, "
            "open issues, and basic account context."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {
                    "type": "string",
                    "description": "The customer's unique identifier",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of recent tickets to return (default 5)",
                },
            },
            "required": ["customer_id"],
        },
    },
    {
        "name": "search_knowledge_base",
        "description": (
            "Search the internal knowledge base for articles relevant to the customer's issue. "
            "Returns matching articles with title and full content."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural-language description of the customer's issue",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of articles to return, between 1 and 5 (default 3)",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_ticket",
        "description": (
            "Create a new support ticket in the ticketing system. "
            "Must be called before update_ticket."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {
                    "type": "string",
                    "description": "The customer's unique identifier",
                },
                "subject": {
                    "type": "string",
                    "description": "Brief subject line for the ticket (max 200 characters)",
                },
                "description": {
                    "type": "string",
                    "description": "Full description of the issue as understood from the customer's message",
                },
                "category": {
                    "type": "string",
                    "enum": ["billing", "technical", "account", "general"],
                    "description": "Issue category",
                },
                "priority": {
                    "type": "string",
                    "enum": ["critical", "high", "medium", "low"],
                    "description": "Ticket priority based on business impact",
                },
            },
            "required": ["customer_id", "subject", "description", "category", "priority"],
        },
    },
    {
        "name": "calculate_sla_deadline",
        "description": (
            "Calculate the SLA response deadline for a ticket based on its priority. "
            "Returns the deadline timestamp and the number of hours allowed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "priority": {
                    "type": "string",
                    "enum": ["critical", "high", "medium", "low"],
                    "description": "Ticket priority level",
                },
            },
            "required": ["priority"],
        },
    },
    {
        "name": "update_ticket",
        "description": (
            "Update an existing support ticket's status and resolution notes. "
            "Call this after searching the knowledge base and determining the resolution path."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {
                    "type": "string",
                    "description": "The ticket ID returned by create_ticket",
                },
                "status": {
                    "type": "string",
                    "enum": ["open", "in_progress", "resolved", "closed"],
                    "description": "New status for the ticket",
                },
                "resolution_notes": {
                    "type": "string",
                    "description": "Notes describing the resolution, KB articles found, or actions taken",
                },
            },
            "required": ["ticket_id", "status"],
        },
    },
]


def _get_customer_history(
    customer_id: str,
    limit: int,
    ticket_store: TicketStore,
) -> dict[str, Any]:
    tickets = ticket_store.filter_by_customer(customer_id)
    recent = sorted(tickets, key=lambda t: t.created_at, reverse=True)[:limit]
    open_count = sum(1 for t in tickets if t.status == TicketStatus.OPEN)

    return {
        "customer_id": customer_id,
        "total_tickets": len(tickets),
        "open_tickets": open_count,
        "recent_tickets": [
            {
                "id": t.id,
                "subject": t.subject,
                "status": t.status.value,
                "priority": t.priority.value,
                "category": t.category.value,
                "created_at": t.created_at.isoformat(),
            }
            for t in recent
        ],
    }


def _search_knowledge_base(
    query: str,
    max_results: int,
    knowledge_base: KnowledgeBase,
) -> dict[str, Any]:
    articles = knowledge_base.search(query, max_results=min(max_results, 5))
    return {
        "articles": [
            {
                "id": a.id,
                "title": a.title,
                "content": a.content,
                "tags": a.tags,
                "category": a.category,
            }
            for a in articles
        ],
        "count": len(articles),
    }


def _create_ticket(
    customer_id: str,
    subject: str,
    description: str,
    category: str,
    priority: str,
    ticket_store: TicketStore,
) -> dict[str, Any]:
    ticket = Ticket(
        customer_id=customer_id,
        subject=subject[:200],
        description=description,
        category=TicketCategory(category),
        priority=TicketPriority(priority),
        status=TicketStatus.OPEN,
    )
    created = ticket_store.create(ticket)
    return {
        "ticket_id": created.id,
        "status": created.status.value,
        "created_at": created.created_at.isoformat(),
        "message": f"Ticket {created.id} created successfully",
    }


def _calculate_sla_deadline(priority: str) -> dict[str, Any]:
    hours = _SLA_HOURS.get(priority, 24)
    deadline = datetime.now(timezone.utc) + timedelta(hours=hours)
    label = f"{hours} hour{'s' if hours != 1 else ''} from now"
    return {
        "priority": priority,
        "sla_hours": hours,
        "deadline_utc": deadline.isoformat(),
        "deadline_label": label,
    }


def _update_ticket(
    ticket_id: str,
    status: str,
    ticket_store: TicketStore,
    resolution_notes: str | None = None,
) -> dict[str, Any]:
    try:
        kwargs: dict[str, Any] = {"status": TicketStatus(status)}
        if resolution_notes is not None:
            kwargs["resolution_notes"] = resolution_notes
        ticket = ticket_store.update(ticket_id, **kwargs)
        return {
            "ticket_id": ticket.id,
            "status": ticket.status.value,
            "updated_at": ticket.updated_at.isoformat(),
            "message": f"Ticket {ticket_id} updated to '{status}'",
        }
    except TicketNotFoundError as exc:
        return {"error": str(exc)}


def execute_tool(
    name: str,
    inputs: dict[str, Any],
    ticket_store: TicketStore,
    knowledge_base: KnowledgeBase,
) -> dict[str, Any]:
    try:
        match name:
            case "get_customer_history":
                return _get_customer_history(
                    customer_id=inputs["customer_id"],
                    limit=inputs.get("limit", 5),
                    ticket_store=ticket_store,
                )
            case "search_knowledge_base":
                return _search_knowledge_base(
                    query=inputs["query"],
                    max_results=inputs.get("max_results", 3),
                    knowledge_base=knowledge_base,
                )
            case "create_ticket":
                return _create_ticket(
                    customer_id=inputs["customer_id"],
                    subject=inputs["subject"],
                    description=inputs["description"],
                    category=inputs["category"],
                    priority=inputs["priority"],
                    ticket_store=ticket_store,
                )
            case "calculate_sla_deadline":
                return _calculate_sla_deadline(priority=inputs["priority"])
            case "update_ticket":
                return _update_ticket(
                    ticket_id=inputs["ticket_id"],
                    status=inputs["status"],
                    ticket_store=ticket_store,
                    resolution_notes=inputs.get("resolution_notes"),
                )
            case _:
                return {"error": f"Unknown tool: {name}"}
    except KeyError as exc:
        return {"error": f"Missing required parameter: {exc}", "tool": name}
    except ValueError as exc:
        return {"error": f"Invalid parameter value: {exc}", "tool": name}
