from datetime import datetime, timezone
from typing import Any

from ..agent.models import Ticket, TicketStatus


class TicketNotFoundError(Exception):
    pass


class TicketStore:
    def __init__(self) -> None:
        self._tickets: dict[str, Ticket] = {}

    def create(self, ticket: Ticket) -> Ticket:
        self._tickets[ticket.id] = ticket
        return ticket

    def get(self, ticket_id: str) -> Ticket:
        ticket = self._tickets.get(ticket_id)
        if ticket is None:
            raise TicketNotFoundError(f"Ticket {ticket_id} not found")
        return ticket

    def update(self, ticket_id: str, **kwargs: Any) -> Ticket:
        ticket = self.get(ticket_id)
        data = ticket.model_dump()
        data.update(kwargs)
        data["updated_at"] = datetime.now(timezone.utc)
        updated = Ticket(**data)
        self._tickets[ticket_id] = updated
        return updated

    def list_all(self) -> list[Ticket]:
        return list(self._tickets.values())

    def filter_by_customer(self, customer_id: str) -> list[Ticket]:
        return [t for t in self._tickets.values() if t.customer_id == customer_id]

    def clear(self) -> None:
        self._tickets.clear()
