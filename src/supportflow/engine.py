"""Business rules for tickets. No printing, no file access."""

from dataclasses import replace
from typing import Any
from collections.abc import Iterable

from supportflow.errors import (
    InvalidTransitionError,
    TicketNotFoundError,
    TicketClosedError,
    ValidationError,
)
from supportflow.models import (
    ALLOWED_TRANSITIONS,
    Priority,
    Status,
    Ticket,
    utc_now,
)


class TicketEngine:
    def __init__(
        self,
        tickets: Iterable[Ticket] = (),
        next_id: int | None = None,
    ) -> None:
        tickets = list(tickets)
        self._tickets: dict[int, Ticket] = {t.id: t for t in tickets}
        if len(self._tickets) != len(tickets):
            raise ValidationError("duplicate ticket ids")
        highest = max(self._tickets, default=0)
        self._next_id: int = max(next_id or 1, highest + 1)

    def create_ticket(
        self,
        title: str,
        description: str,
        customer_email: str,
        priority: Priority = Priority.MEDIUM,
    ) -> Ticket:
        ticket = Ticket(
            id=self._next_id,
            title=title,
            description=description,
            customer_email=customer_email,
            priority=priority,
        )
        self._tickets[ticket.id] = ticket
        self._next_id += 1
        return ticket

    def get_ticket(self, ticket_id: int) -> Ticket:
        try:
            return self._tickets[ticket_id]
        except KeyError:
            raise TicketNotFoundError(ticket_id) from None

    def list_tickets(
        self,
        status: Status | None = None,
        priority: Priority | None = None,
        assigned_to: str | None = None,
    ) -> list[Ticket]:
        tickets = list(self._tickets.values())
        if status is not None:
            tickets = [t for t in tickets if t.status == status]
        if priority is not None:
            tickets = [t for t in tickets if t.priority == priority]
        if assigned_to is not None:
            tickets = [t for t in tickets if t.assigned_to == assigned_to]
        return sorted(tickets, key=lambda t: (-t.priority, t.id))

    def update_ticket(
        self,
        ticket_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        priority: Priority | None = None,
    ) -> Ticket:
        ticket = self._get_editable(ticket_id)
        candidates = {
            "title": title,
            "description": description,
            "priority": priority,
        }
        changes = {k: v for k, v in candidates.items() if v is not None}
        if not changes:
            raise ValidationError("nothing to update")
        return self._apply(ticket, **changes)

    def change_status(self, ticket_id: int, new_status: Status) -> Ticket:
        ticket = self.get_ticket(ticket_id)
        if new_status not in ALLOWED_TRANSITIONS[ticket.status]:
            raise InvalidTransitionError(ticket.status, new_status)
        changes: dict[str, Any] = {"status": new_status}
        if ticket.status is Status.CLOSED:
            changes["assigned_to"] = None  # reopened tickets go back to the queue
        return self._apply(ticket, **changes)

    def assign_ticket(self, ticket_id: int, agent: str) -> Ticket:
        ticket = self._get_editable(ticket_id)
        agent = agent.strip()
        if not agent:
            raise ValidationError("agent name must not be empty")
        return self._apply(ticket, assigned_to=agent)

    def delete_ticket(self, ticket_id: int) -> None:
        self.get_ticket(ticket_id)  # raises TicketNotFoundError if missing
        del self._tickets[ticket_id]

    def snapshot(self) -> tuple[list[Ticket], int]:
        """Everything needed to save the engine's state."""

        return list(self._tickets.values()), self._next_id

    def _get_editable(self, ticket_id: int) -> Ticket:
        ticket = self.get_ticket(ticket_id)
        if ticket.status is Status.CLOSED:
            raise TicketClosedError(ticket_id)
        return ticket

    def _apply(self, ticket: Ticket, **changes: Any) -> Ticket:
        updated = replace(ticket, updated_at=utc_now(), **changes)
        self._tickets[updated.id] = updated
        return updated