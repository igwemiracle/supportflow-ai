"""Custom exceptions for SupportFlow AI."""

class SupportFlowError(Exception):
    """Base exception class for SupportFlow AI."""

class ValidationError(SupportFlowError, ValueError):
    """Input data is invalid (empty title, bad email, nothing to update...)."""

class TicketNotFoundError(SupportFlowError):
    def __init__(self, ticket_id: int) -> None:
        super().__init__(f"ticket {ticket_id} not found.")

class TicketClosedError(SupportFlowError):
    def __init__(self, ticket_id: int) -> None:
        self.ticket_id = ticket_id
        super().__init__(f"ticket {ticket_id} is closed; reopen it first.")

class InvalidTransitionError(SupportFlowError):
    def __init__(self, current: str, requested: str) -> None:
        self.current = current
        self.requested = requested
        super().__init__(f"cannot move ticket from '{current}' to '{requested}'.")

class StorageError(SupportFlowError):
    """The data file cannot be read, written, or understood."""