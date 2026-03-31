from src.agent.models import Ticket, TicketCategory, TicketPriority, TicketStatus
from src.agent.tools import execute_tool
from src.store.knowledge_base import KnowledgeBase
from src.store.ticket_store import TicketStore


def test_create_ticket_returns_ticket_id(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    result = execute_tool(
        name="create_ticket",
        inputs={
            "customer_id": "cust-001",
            "subject": "Cannot log in",
            "description": "User is unable to reset password",
            "category": "account",
            "priority": "medium",
        },
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert "ticket_id" in result
    assert result["ticket_id"].startswith("TKT-")
    assert result["status"] == "open"


def test_create_ticket_persists_to_store(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    result = execute_tool(
        name="create_ticket",
        inputs={
            "customer_id": "cust-001",
            "subject": "Billing issue",
            "description": "Double charge on invoice",
            "category": "billing",
            "priority": "high",
        },
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    ticket = ticket_store.get(result["ticket_id"])
    assert ticket.category == TicketCategory.BILLING
    assert ticket.priority == TicketPriority.HIGH


def test_update_ticket_changes_status(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    create_result = execute_tool(
        name="create_ticket",
        inputs={
            "customer_id": "cust-001",
            "subject": "Test",
            "description": "Test description",
            "category": "general",
            "priority": "low",
        },
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    ticket_id = create_result["ticket_id"]

    update_result = execute_tool(
        name="update_ticket",
        inputs={
            "ticket_id": ticket_id,
            "status": "resolved",
            "resolution_notes": "Solved via kb-001",
        },
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert update_result["status"] == "resolved"
    assert ticket_store.get(ticket_id).resolution_notes == "Solved via kb-001"


def test_update_ticket_unknown_id_returns_error(
    ticket_store: TicketStore, knowledge_base: KnowledgeBase
):
    result = execute_tool(
        name="update_ticket",
        inputs={"ticket_id": "TKT-UNKNOWN", "status": "resolved"},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert "error" in result


def test_search_knowledge_base_returns_results(
    ticket_store: TicketStore, knowledge_base: KnowledgeBase
):
    result = execute_tool(
        name="search_knowledge_base",
        inputs={"query": "password reset login", "max_results": 3},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert result["count"] >= 1
    assert any("password" in a["title"].lower() for a in result["articles"])


def test_search_knowledge_base_caps_results(
    ticket_store: TicketStore, knowledge_base: KnowledgeBase
):
    result = execute_tool(
        name="search_knowledge_base",
        inputs={"query": "account billing api", "max_results": 10},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert result["count"] <= 5


def test_search_knowledge_base_no_match_returns_empty(
    ticket_store: TicketStore, knowledge_base: KnowledgeBase
):
    result = execute_tool(
        name="search_knowledge_base",
        inputs={"query": "zqxjvkm completely nonsense query xyz"},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert result["count"] == 0


def test_calculate_sla_deadline_critical(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    result = execute_tool(
        name="calculate_sla_deadline",
        inputs={"priority": "critical"},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert result["sla_hours"] == 1
    assert "deadline_utc" in result


def test_calculate_sla_deadline_low(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    result = execute_tool(
        name="calculate_sla_deadline",
        inputs={"priority": "low"},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert result["sla_hours"] == 72


def test_get_customer_history_empty(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    result = execute_tool(
        name="get_customer_history",
        inputs={"customer_id": "cust-new"},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert result["total_tickets"] == 0
    assert result["open_tickets"] == 0
    assert result["recent_tickets"] == []


def test_get_customer_history_with_tickets(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    for _ in range(3):
        execute_tool(
            name="create_ticket",
            inputs={
                "customer_id": "cust-history",
                "subject": "Some issue",
                "description": "Details",
                "category": "general",
                "priority": "low",
            },
            ticket_store=ticket_store,
            knowledge_base=knowledge_base,
        )

    result = execute_tool(
        name="get_customer_history",
        inputs={"customer_id": "cust-history", "limit": 2},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert result["total_tickets"] == 3
    assert len(result["recent_tickets"]) == 2


def test_unknown_tool_returns_error(ticket_store: TicketStore, knowledge_base: KnowledgeBase):
    result = execute_tool(
        name="nonexistent_tool",
        inputs={},
        ticket_store=ticket_store,
        knowledge_base=knowledge_base,
    )
    assert "error" in result
