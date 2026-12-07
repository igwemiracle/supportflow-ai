import json

import pytest

from supportflow.engine import TicketEngine
from supportflow.errors import StorageError, ValidationError
from supportflow.models import Priority, Status
from supportflow.storage import load_tickets, save_tickets


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data" / "tickets.json"


def make_engine() -> TicketEngine:
    engine = TicketEngine()
    engine.create_ticket("Cannot log in", "Login fails", "a@b.com", Priority.HIGH)
    second = engine.create_ticket("Billing", "Charged twice", "c@d.com")
    engine.assign_ticket(second.id, "Ọlámidé")
    engine.change_status(second.id, Status.IN_PROGRESS)
    return engine


def test_round_trip_preserves_tickets(path):
    tickets, next_id = make_engine().snapshot()
    save_tickets(path, tickets, next_id)
    loaded, loaded_next_id = load_tickets(path)
    assert loaded == tickets
    assert loaded_next_id == next_id


def test_file_is_readable_json_with_names(path):
    tickets, next_id = make_engine().snapshot()
    save_tickets(path, tickets, next_id)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert data["tickets"][0]["priority"] == "HIGH"
    assert data["tickets"][1]["status"] == "in_progress"


def test_missing_file_means_empty_store(path):
    assert load_tickets(path) == ([], 1)


def test_save_leaves_no_temp_file(path):
    save_tickets(path, [], 1)
    assert [p.name for p in path.parent.iterdir()] == ["tickets.json"]


@pytest.mark.parametrize(
    "content",
    [
        "{not json",
        "[]",
        '{"version": 1, "next_id": 1}',
        '{"version": 99, "next_id": 1, "tickets": []}',
    ],
)
def test_bad_files_raise_storage_error(path, content):
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    with pytest.raises(StorageError):
        load_tickets(path)


def test_unknown_status_in_file_raises_storage_error(path):
    tickets, next_id = make_engine().snapshot()
    save_tickets(path, tickets, next_id)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["tickets"][0]["status"] = "weird"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StorageError, match="weird"):
        load_tickets(path)


# --- engine and storage together ---

def test_deleted_ids_are_not_reused_after_reload(path):
    engine = make_engine()
    third = engine.create_ticket("Third", "x", "a@b.com")
    engine.delete_ticket(third.id)
    tickets, next_id = engine.snapshot()
    save_tickets(path, tickets, next_id)

    loaded_tickets, loaded_next_id = load_tickets(path)
    restored = TicketEngine(loaded_tickets, loaded_next_id)
    assert restored.create_ticket("Next", "x", "a@b.com").id == 4


def test_stale_counter_cannot_cause_duplicate_ids():
    tickets, _ = make_engine().snapshot()
    engine = TicketEngine(tickets, next_id=1)
    assert engine.create_ticket("New", "x", "a@b.com").id == 3


def test_duplicate_ids_are_rejected():
    tickets, next_id = make_engine().snapshot()
    with pytest.raises(ValidationError):
        TicketEngine(tickets + tickets, next_id)