"""Reading and writing tickets as JSON. Knows nothing about business rules."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from supportflow.errors import StorageError
from supportflow.models import Priority, Status, Ticket

SCHEMA_VERSION = 1


def _ticket_to_dict(ticket: Ticket) -> dict[str, Any]:
    return {
        "id": ticket.id,
        "title": ticket.title,
        "description": ticket.description,
        "customer_email": ticket.customer_email,
        "priority": ticket.priority.name,
        "status": ticket.status.value,
        "assigned_to": ticket.assigned_to,
        "created_at": ticket.created_at.isoformat(),
        "updated_at": ticket.updated_at.isoformat(),
    }


def _ticket_from_dict(data: dict[str, Any]) -> Ticket:
    return Ticket(
        id=data["id"],
        title=data["title"],
        description=data["description"],
        customer_email=data["customer_email"],
        priority=Priority[data["priority"]],
        status=Status(data["status"]),
        assigned_to=data["assigned_to"],
        created_at=datetime.fromisoformat(data["created_at"]),
        updated_at=datetime.fromisoformat(data["updated_at"]),
    )


def save_tickets(path: Path, tickets: list[Ticket], next_id: int) -> None:
    payload = {
        "version": SCHEMA_VERSION,
        "next_id": next_id,
        "tickets": [_ticket_to_dict(t) for t in tickets],
    }
    tmp_path = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp_path.replace(path)
    except OSError as exc:
        raise StorageError(f"cannot write {path}: {exc}") from exc


def load_tickets(path: Path) -> tuple[list[Ticket], int]:
    if not path.exists():
        return [], 1
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["version"] != SCHEMA_VERSION:
            raise StorageError(f"unsupported data version: {data['version']}")
        tickets = [_ticket_from_dict(item) for item in data["tickets"]]
        return tickets, data["next_id"]
    except OSError as exc:
        raise StorageError(f"cannot read {path}: {exc}") from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise StorageError(
            f"{path} is corrupt ({type(exc).__name__}: {exc})"
        ) from exc