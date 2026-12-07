import pytest

from supportflow.cli import main


@pytest.fixture
def data_file(tmp_path):
    return tmp_path / "data" / "tickets.json"


@pytest.fixture
def run(data_file, capsys):
    """Run the CLI with a temp data file; return (exit_code, stdout, stderr)."""

    def _run(*args):
        code = main(["--data-file", str(data_file), *args])
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return _run


def make_ticket(run, title="Cannot log in"):
    return run("create", title, "--email", "a@b.com")


def test_create_prints_id_and_persists(run, data_file):
    code, out, err = make_ticket(run)
    assert code == 0
    assert "#1" in out
    assert err == ""
    assert data_file.exists()


def test_list_on_empty_store_does_not_create_file(run, data_file):
    code, out, _ = run("list")
    assert code == 0
    assert "No tickets found" in out
    assert not data_file.exists()


def test_tickets_persist_between_commands(run):
    make_ticket(run, "First issue")
    run("create", "Second issue", "--email", "c@d.com", "--priority", "urgent")
    code, out, _ = run("list")
    assert code == 0
    assert "First issue" in out
    assert "Second issue" in out
    assert "urgent" in out


def test_list_filters_by_assignee(run):
    make_ticket(run, "First issue")
    make_ticket(run, "Second issue")
    run("assign", "2", "Ada")
    _, out, _ = run("list", "--assignee", "Ada")
    assert "Second issue" in out
    assert "First issue" not in out


def test_show_displays_ticket_details(run):
    run("create", "Cannot log in", "-e", "a@b.com", "-d", "Login fails", "-p", "high")
    code, out, _ = run("show", "1")
    assert code == 0
    for expected in ("Cannot log in", "Login fails", "a@b.com", "high", "open"):
        assert expected in out


def test_show_missing_ticket_fails_cleanly(run):
    code, out, err = run("show", "99")
    assert code == 1
    assert out == ""
    assert "ticket 99 not found" in err


def test_workflow_assign_and_progress(run):
    make_ticket(run)
    run("assign", "1", "Ada")
    code, out, _ = run("status", "1", "in-progress")
    assert code == 0
    assert "in_progress" in out
    _, shown, _ = run("show", "1")
    assert "Ada" in shown
    assert "in_progress" in shown


def test_invalid_transition_fails_cleanly(run):
    make_ticket(run)
    code, _, err = run("status", "1", "resolved")
    assert code == 1
    assert "cannot move ticket" in err


def test_failed_create_does_not_write_file(run, data_file):
    code, _, err = run("create", "Title", "--email", "not-an-email")
    assert code == 1
    assert "invalid customer_email" in err
    assert not data_file.exists()


def test_update_changes_title(run):
    make_ticket(run)
    code, _, _ = run("update", "1", "--title", "New title")
    assert code == 0
    _, out, _ = run("show", "1")
    assert "New title" in out


def test_update_without_changes_fails(run):
    make_ticket(run)
    code, _, err = run("update", "1")
    assert code == 1
    assert "nothing to update" in err


def test_delete_removes_ticket(run):
    make_ticket(run)
    code, _, _ = run("delete", "1")
    assert code == 0
    code, _, err = run("show", "1")
    assert code == 1
    assert "not found" in err


def test_bad_priority_is_a_usage_error(run, capsys):
    with pytest.raises(SystemExit) as exc_info:
        run("create", "Title", "--email", "a@b.com", "--priority", "extreme")
    assert exc_info.value.code == 2
    assert "invalid priority" in capsys.readouterr().err


def test_command_is_required(run):
    with pytest.raises(SystemExit) as exc_info:
        run()
    assert exc_info.value.code == 2


def test_corrupt_data_file_fails_cleanly(run, data_file):
    data_file.parent.mkdir(parents=True)
    data_file.write_text("{not json", encoding="utf-8")
    code, _, err = run("list")
    assert code == 1
    assert "corrupt" in err


@pytest.mark.parametrize("spelling", ["in_progress", "in-progress", "IN_PROGRESS"])
def test_status_input_is_forgiving(run, spelling):
    make_ticket(run)
    code, _, _ = run("status", "1", spelling)
    assert code == 0

def test_closed_ticket_cannot_be_edited(run):
    make_ticket(run)
    for status in ("in-progress", "resolved", "closed"):
        run("status", "1", status)
    code, _, err = run("update", "1", "--title", "New")
    assert code == 1
    assert "closed" in err
    code, _, _ = run("assign", "1", "Ada")
    assert code == 1


def test_list_shows_most_urgent_first(run):
    run("create", "Minor", "-e", "a@b.com", "-p", "low")
    run("create", "Critical", "-e", "a@b.com", "-p", "urgent")
    _, out, _ = run("list")
    assert out.index("Critical") < out.index("Minor")