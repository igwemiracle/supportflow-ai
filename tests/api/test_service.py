from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from supportflow.api import service as service_module
from supportflow.api.service import TicketService
from supportflow.errors import StorageError


def _failing_save(*args, **kwargs):
    raise StorageError("disk full (simulated)")


def _new_ticket(svc: TicketService, title: str = "Printer broken"):
    return svc.create_ticket(title, "It jams.", "customer@example.com")


def test_create_is_persisted(data_file: Path) -> None:
    svc = TicketService(data_file)
    ticket = _new_ticket(svc)

    reloaded = TicketService(data_file)  # simulates an app restart

    assert reloaded.get_ticket(ticket.id) == ticket


def test_failed_save_rolls_back_create(
    data_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    svc = TicketService(data_file)
    first = _new_ticket(svc)

    with monkeypatch.context() as m:
        m.setattr(service_module, "save_tickets", _failing_save)
        with pytest.raises(StorageError):
            _new_ticket(svc, "Will not persist")

    assert [t.id for t in svc.list_tickets()] == [first.id]  # memory rolled back
    assert len(TicketService(data_file).list_tickets()) == 1  # disk unchanged
    assert _new_ticket(svc, "Next one").id == first.id + 1  # no ID burned


def test_failed_save_rolls_back_delete(
    data_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    svc = TicketService(data_file)
    ticket = _new_ticket(svc)

    with monkeypatch.context() as m:
        m.setattr(service_module, "save_tickets", _failing_save)
        with pytest.raises(StorageError):
            svc.delete_ticket(ticket.id)

    assert svc.get_ticket(ticket.id) == ticket


def test_parallel_creates_get_unique_ids(data_file: Path) -> None:
    svc = TicketService(data_file)
    count = 50

    with ThreadPoolExecutor(max_workers=16) as pool:
        created = list(pool.map(lambda i: _new_ticket(svc, f"Ticket {i}"), range(count)))

    ids = [t.id for t in created]
    assert len(set(ids)) == count
    assert len(svc.list_tickets()) == count
    assert len(TicketService(data_file).list_tickets()) == count