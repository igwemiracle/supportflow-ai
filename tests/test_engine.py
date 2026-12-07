from itertools import product

import pytest

from supportflow.engine import TicketEngine
from supportflow.errors import (
    InvalidTransitionError,
    SupportFlowError,
    TicketClosedError,
    TicketNotFoundError,
    ValidationError,
)
from supportflow.models import ALLOWED_TRANSITIONS, Priority, Status


@pytest.fixture
def engine() -> TicketEngine:
    return TicketEngine()


@pytest.fixture
def ticket(engine):
    return engine.create_ticket("Cannot log in", "Login fails", "a@b.com")


# Walking a ticket to a given status, using only legal moves.
PATH_TO = {
    Status.OPEN: [],
    Status.IN_PROGRESS: [Status.IN_PROGRESS],
    Status.RESOLVED: [Status.IN_PROGRESS, Status.RESOLVED],
    Status.CLOSED: [Status.IN_PROGRESS, Status.RESOLVED, Status.CLOSED],
}


def move_to(engine, ticket_id, status):
    for step in PATH_TO[status]:
        engine.change_status(ticket_id, step)


# --- creating and fetching ---

def test_create_ticket_sets_defaults(ticket):
    assert ticket.id == 1
    assert ticket.status is Status.OPEN
    assert ticket.priority is Priority.MEDIUM
    assert ticket.assigned_to is None


def test_ids_are_sequential(engine):
    first = engine.create_ticket("One", "x", "a@b.com")
    second = engine.create_ticket("Two", "x", "a@b.com")
    assert (first.id, second.id) == (1, 2)


@pytest.mark.parametrize(
    "title, email",
    [("", "a@b.com"), ("   ", "a@b.com"), ("Title", "no-at-sign")],
)
def test_create_rejects_invalid_input(engine, title, email):
    with pytest.raises(ValidationError):
        engine.create_ticket(title, "x", email)


def test_failed_create_does_not_consume_id(engine):
    with pytest.raises(ValidationError):
        engine.create_ticket("   ", "x", "a@b.com")
    assert engine.create_ticket("Real", "x", "a@b.com").id == 1


def test_get_missing_ticket_raises(engine):
    with pytest.raises(TicketNotFoundError):
        engine.get_ticket(99)


def test_engine_errors_share_a_base_class(engine):
    with pytest.raises(SupportFlowError):
        engine.get_ticket(99)


# --- status transitions ---

def test_every_status_has_a_transition_entry():
    assert set(ALLOWED_TRANSITIONS) == set(Status)


@pytest.mark.parametrize("src, dst", list(product(Status, Status)))
def test_engine_follows_transition_table(engine, ticket, src, dst):
    move_to(engine, ticket.id, src)
    if dst in ALLOWED_TRANSITIONS[src]:
        assert engine.change_status(ticket.id, dst).status is dst
    else:
        with pytest.raises(InvalidTransitionError):
            engine.change_status(ticket.id, dst)


def test_open_cannot_jump_to_resolved(engine, ticket):
    with pytest.raises(InvalidTransitionError):
        engine.change_status(ticket.id, Status.RESOLVED)


def test_closed_ticket_can_be_reopened(engine, ticket):
    move_to(engine, ticket.id, Status.CLOSED)
    assert engine.change_status(ticket.id, Status.OPEN).status is Status.OPEN


def test_reopen_clears_assignee(engine, ticket):
    engine.assign_ticket(ticket.id, "Ada")
    move_to(engine, ticket.id, Status.CLOSED)
    reopened = engine.change_status(ticket.id, Status.OPEN)
    assert reopened.assigned_to is None


# --- updating, assigning, deleting ---

def test_update_ticket_changes_only_given_fields(engine, ticket):
    updated = engine.update_ticket(ticket.id, title="New title", priority=Priority.URGENT)
    assert updated.title == "New title"
    assert updated.priority is Priority.URGENT
    assert updated.description == ticket.description
    assert updated.updated_at >= ticket.updated_at


def test_update_with_no_changes_raises(engine, ticket):
    with pytest.raises(ValidationError):
        engine.update_ticket(ticket.id)


def test_update_rejects_empty_title(engine, ticket):
    with pytest.raises(ValidationError):
        engine.update_ticket(ticket.id, title="   ")


def test_assign_rejects_blank_agent(engine, ticket):
    with pytest.raises(ValidationError):
        engine.assign_ticket(ticket.id, "  ")


def test_delete_removes_ticket(engine, ticket):
    engine.delete_ticket(ticket.id)
    with pytest.raises(TicketNotFoundError):
        engine.get_ticket(ticket.id)


# --- listing ---

def test_list_tickets_filters(engine):
    a = engine.create_ticket("A", "x", "a@b.com", Priority.HIGH)
    b = engine.create_ticket("B", "x", "a@b.com")
    engine.assign_ticket(b.id, "Ada")
    engine.change_status(b.id, Status.IN_PROGRESS)

    assert [t.id for t in engine.list_tickets()] == [a.id, b.id]
    assert [t.id for t in engine.list_tickets(status=Status.IN_PROGRESS)] == [b.id]
    assert [t.id for t in engine.list_tickets(priority=Priority.HIGH)] == [a.id]
    assert [t.id for t in engine.list_tickets(assigned_to="Ada")] == [b.id]

# --- ordering and closed tickets ---

def test_list_orders_most_urgent_first_then_oldest(engine):
    low = engine.create_ticket("Low", "x", "a@b.com", Priority.LOW)
    urgent = engine.create_ticket("Urgent", "x", "a@b.com", Priority.URGENT)
    medium_a = engine.create_ticket("Medium A", "x", "a@b.com")
    medium_b = engine.create_ticket("Medium B", "x", "a@b.com")
    ids = [t.id for t in engine.list_tickets()]
    assert ids == [urgent.id, medium_a.id, medium_b.id, low.id]


def test_closed_ticket_rejects_update(engine, ticket):
    move_to(engine, ticket.id, Status.CLOSED)
    with pytest.raises(TicketClosedError):
        engine.update_ticket(ticket.id, priority=Priority.LOW)


def test_closed_ticket_rejects_assignment(engine, ticket):
    move_to(engine, ticket.id, Status.CLOSED)
    with pytest.raises(TicketClosedError):
        engine.assign_ticket(ticket.id, "Ada")


def test_reopened_ticket_can_be_edited_again(engine, ticket):
    move_to(engine, ticket.id, Status.CLOSED)
    engine.change_status(ticket.id, Status.OPEN)
    assert engine.update_ticket(ticket.id, title="Edited").title == "Edited"