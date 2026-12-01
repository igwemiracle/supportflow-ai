"""Domain models for SupportFlow AI: statuses, priorities, and Ticket records."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum, StrEnum
from supportflow.errors import ValidationError

class Status(StrEnum):
    """Ticket status enumeration."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"

class Priority(IntEnum):
    """Ticket priority enumeration."""

    LOW = 1
    MEDIUM = 2
    HIGH = 3
    URGENT = 4

ALLOWED_TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.OPEN: frozenset({Status.IN_PROGRESS}),
    Status.IN_PROGRESS: frozenset({Status.RESOLVED}),
    Status.RESOLVED: frozenset({Status.IN_PROGRESS ,Status.CLOSED}),
    Status.CLOSED: frozenset({Status.OPEN}),
}

def utc_now() -> datetime:
    """Return the current UTC time."""
    return datetime.now(timezone.utc)

@dataclass
class Ticket:
    """A customer support ticket."""
    
    id: int
    title: str
    description: str
    customer_email: str
    priority: Priority = Priority.MEDIUM
    status: Status = Status.OPEN
    assigned_to: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:


        self.title = self.title.strip()
        if not self.title:
            raise ValidationError("title must not be empty.")
        if "@" not in self.customer_email:
            raise ValidationError(f"invalid customer_email: {self.customer_email}")