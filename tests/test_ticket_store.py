import pytest

from src.agent.models import Ticket, TicketCategory, TicketPriority, TicketStatus
from src.store.ticket_store import TicketStore, TicketNotFoundError


def _make_ticket(**overrides) -> Ticket:
    defaults = dict(
        customer_id="cust-001",
        subject="Test issue",
        description="Something is broken",
        category=TicketCategory.TECHNICAL,
        priority=TicketPriority.MEDIUM,
    )
    defaults.update(overrides)
    return Ticket(**defaults)


def test_create_returns_ticket_with_generated_id(ticket_store: TicketStore):
    ticket = _make_ticket()
    created = ticket_store.create(ticket)
    assert created.id.startswith("TKT-")
    assert len(created.id) == 12


def test_get_returns_created_ticket(ticket_store: TicketStore):
    ticket = _make_ticket()
    created = ticket_store.create(ticket)
    fetched = ticket_store.get(created.id)
    assert fetched.id == created.id
    assert fetched.customer_id == "cust-001"


def test_get_raises_for_unknown_id(ticket_store: TicketStore):
    with pytest.raises(TicketNotFoundError):
        ticket_store.get("TKT-DOESNOTEXIST")


def test_update_changes_status(ticket_store: TicketStore):
    ticket = ticket_store.create(_make_ticket())
    updated = ticket_store.update(ticket.id, status=TicketStatus.RESOLVED)
    assert updated.status == TicketStatus.RESOLVED


def test_update_changes_resolution_notes(ticket_store: TicketStore):
    ticket = ticket_store.create(_make_ticket())
    ticket_store.update(ticket.id, resolution_notes="Found in KB article kb-003")
    fetched = ticket_store.get(ticket.id)
    assert fetched.resolution_notes == "Found in KB article kb-003"


def test_update_increments_updated_at(ticket_store: TicketStore):
    ticket = ticket_store.create(_make_ticket())
    original_updated_at = ticket.updated_at
    updated = ticket_store.update(ticket.id, status=TicketStatus.IN_PROGRESS)
    assert updated.updated_at >= original_updated_at


def test_list_all_returns_all_tickets(ticket_store: TicketStore):
    ticket_store.create(_make_ticket(customer_id="cust-001"))
    ticket_store.create(_make_ticket(customer_id="cust-002"))
    assert len(ticket_store.list_all()) == 2


def test_filter_by_customer_returns_only_matching(ticket_store: TicketStore):
    ticket_store.create(_make_ticket(customer_id="cust-001"))
    ticket_store.create(_make_ticket(customer_id="cust-001"))
    ticket_store.create(_make_ticket(customer_id="cust-002"))
    result = ticket_store.filter_by_customer("cust-001")
    assert len(result) == 2
    assert all(t.customer_id == "cust-001" for t in result)


def test_clear_removes_all_tickets(ticket_store: TicketStore):
    ticket_store.create(_make_ticket())
    ticket_store.clear()
    assert ticket_store.list_all() == []
