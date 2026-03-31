from pathlib import Path

import pytest

from src.agent.models import CustomerRequest, Ticket, TicketCategory, TicketPriority, TicketStatus
from src.store.knowledge_base import KnowledgeBase
from src.store.ticket_store import TicketStore

_DATA_DIR = Path(__file__).parent.parent / "data"


@pytest.fixture
def ticket_store() -> TicketStore:
    store = TicketStore()
    yield store
    store.clear()


@pytest.fixture
def knowledge_base() -> KnowledgeBase:
    return KnowledgeBase(_DATA_DIR / "knowledge_base.json")


@pytest.fixture
def sample_ticket() -> Ticket:
    return Ticket(
        customer_id="cust-test-001",
        subject="Password reset not working",
        description="Customer cannot log in; reset email not arriving",
        category=TicketCategory.ACCOUNT,
        priority=TicketPriority.MEDIUM,
    )


@pytest.fixture
def password_request() -> CustomerRequest:
    return CustomerRequest(
        customer_id="cust-test-001",
        message=(
            "I've been trying to reset my password for two hours but I'm not "
            "receiving the reset email. I checked spam too. Please help."
        ),
        channel="email",
    )


@pytest.fixture
def billing_request() -> CustomerRequest:
    return CustomerRequest(
        customer_id="cust-test-002",
        message=(
            "We were charged twice for our Pro subscription this month. "
            "Invoice #INV-20260301 shows two identical $49 charges. Please refund."
        ),
        channel="email",
    )
