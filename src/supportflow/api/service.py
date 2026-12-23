"""Application service: the engine plus persistence, behind one lock.

Every public method holds the lock for its whole duration. Returned Ticket
objects are shared with the engine and must be treated as read-only; the
engine never mutates a stored ticket, it replaces it.
"""

import threading
from collections.abc import Callable
from pathlib import Path

from supportflow.engine import TicketEngine
from supportflow.errors import StorageError
from supportflow.models import Priority, Status, Ticket
from supportflow.storage import load_tickets, save_tickets


class TicketService:
    def __init__(self, data_file: Path) -> None:
        self._path = data_file
        self._lock = threading.Lock()
        tickets, next_id = load_tickets(data_file)  # fail fast on a corrupt file
        self._engine = TicketEngine(tickets, next_id)

    # ---- reads ----------------------------------------------------------

    def get_ticket(self, ticket_id: int) -> Ticket:
        with self._lock:
            return self._engine.get_ticket(ticket_id)

    def list_tickets(
        self,
        status: Status | None = None,
        priority: Priority | None = None,
        assigned_to: str | None = None,
    ) -> list[Ticket]:
        with self._lock:
            return self._engine.list_tickets(
                status=status, priority=priority, assigned_to=assigned_to
            )

    # ---- writes ---------------------------------------------------------

    def create_ticket(
        self,
        title: str,
        description: str,
        customer_email: str,
        priority: Priority = Priority.MEDIUM,
    ) -> Ticket:
        return self._mutate(
            lambda engine: engine.create_ticket(
                title, description, customer_email, priority
            )
        )

    def update_ticket(
        self,
        ticket_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        priority: Priority | None = None,
    ) -> Ticket:
        return self._mutate(
            lambda engine: engine.update_ticket(
                ticket_id, title=title, description=description, priority=priority
            )
        )

    def change_status(self, ticket_id: int, new_status: Status) -> Ticket:
        return self._mutate(lambda engine: engine.change_status(ticket_id, new_status))

    def assign_ticket(self, ticket_id: int, agent: str) -> Ticket:
        return self._mutate(lambda engine: engine.assign_ticket(ticket_id, agent))

    def delete_ticket(self, ticket_id: int) -> None:
        self._mutate(lambda engine: engine.delete_ticket(ticket_id))

    # ---- internals ------------------------------------------------------

    def _mutate[T](self, operation: Callable[[TicketEngine], T]) -> T:
        """Run an engine operation, persist the result, roll back if saving fails."""
        with self._lock:
            before = self._engine.snapshot()
            result = operation(self._engine)  # engine errors propagate, nothing changed
            try:
                tickets, next_id = self._engine.snapshot()
                save_tickets(self._path, tickets, next_id)
            except StorageError:
                self._engine = TicketEngine(*before)  # memory matches disk again
                raise
            return result