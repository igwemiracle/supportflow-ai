# Phase 1 Notes: Python Fundamentals and Project Foundation

## Summary

Phase 1 produced a working command-line ticket manager in plain Python (no third-party runtime dependencies), with JSON persistence and 70 automated tests. The goal was to learn Python fundamentals by building the core domain logic that later phases (FastAPI, database, AI features) will reuse.

- **Branch:** `phase-1-python-foundation`
- **Tag:** `phase-1-complete`
- **Environment:** Windows, PowerShell, VS Code, Python 3.14.6, `.venv`, `python -m pip`
- **Tests:** 70 passing (38 engine, 12 storage, 20 CLI)

## What was built

| Area    | File                         | What it does                                                                     |
| ------- | ---------------------------- | -------------------------------------------------------------------------------- |
| Models  | `src/supportflow/models.py`  | `Ticket` dataclass, `Status` and `Priority` enums, the allowed-transitions table |
| Errors  | `src/supportflow/errors.py`  | Custom exception hierarchy under `SupportFlowError`                              |
| Engine  | `src/supportflow/engine.py`  | All business rules: create, list, update, assign, change status, delete          |
| Storage | `src/supportflow/storage.py` | JSON save and load with atomic writes                                            |
| CLI     | `src/supportflow/cli.py`     | argparse commands, output formatting, exit codes                                 |
| Tests   | `tests/`                     | pytest suites for engine, storage, and CLI                                       |

Project layout uses the `src/` layout with an editable install (`python -m pip install -e ".[dev]"`) and a `supportflow` console command declared in `pyproject.toml`.

## Design decisions

1. **Dependency direction is one-way:** `cli -> engine -> models -> errors`, and `cli -> storage -> models`. The engine never prints or touches files, and the CLI never enforces rules.
2. **Business rules live in the engine,** so any future interface (FastAPI) inherits them. A rule placed in the CLI would protect only the CLI.
3. **Status changes are driven by a transition table** (a dict of allowed moves) instead of if/elif chains. It can be inspected, tested directly, and extended by adding one entry.
4. **Lifecycle:** `open -> in_progress -> resolved -> closed`, with `resolved -> in_progress` (reopen) and `closed -> open` (reopen). A ticket cannot skip steps. Reopening from `closed` clears the assignee, so the ticket returns to the queue.
5. **Closed tickets are read-only.** Edits and reassignment are rejected until the ticket is explicitly reopened. Deleting is still allowed.
6. **`Status` is a `StrEnum`; `Priority` is an `IntEnum`.** Priority needs real ordering for sorting. In JSON, priority is stored by name (`"HIGH"`), which is readable and survives renumbering.
7. **Tickets are listed most urgent first, then oldest first.** Sorting lives in the engine so every interface gets the same order.
8. **Persistence is orchestrated by the CLI** (load, run through the engine, save). The engine exposes `snapshot()` and accepts loaded data in its constructor, and it never reads or writes files.
9. **Writes are atomic:** the new file is written completely to a temporary file, then swapped into place, so a crash cannot leave a half-written data file.
10. **IDs are never reused.** The next-ID counter is stored in the file and the engine guards against stale counters and duplicate IDs.
11. **CLI input is forgiving:** `in-progress`, `in_progress`, and `IN_PROGRESS` all work. Status changes use one generic `status` command.
12. **Exit codes:** `0` success, `1` rule or data error (message on stderr), `2` usage error (handled by argparse).

## Lessons learned

- **Do the part that can fail first, then change state.** `create_ticket` builds the `Ticket` before incrementing the ID counter, so failed creates never waste an ID.
- **A test is only meaningful if it fails when the thing it checks is broken.** Breaking the code on purpose showed that the exhaustive transition-table test agrees with a wrong table, and that a storage test passed for the wrong reason until it was pinned with `pytest.raises(..., match=...)`.
- **Read the first error, not the longest list.** One bad line (a misplaced `return`) caused 14 failures; only the first mattered.
- **`dataclasses.replace()` returns a new object,** so callers must use the ticket a method returns instead of holding an old reference.
- **Check `git status` and `git diff` before committing.** Unexpected changes appeared in two files; `git diff` showed exactly what changed, and the files were restored from the last commit. <<< FILL IN: add what you found caused it, if you worked that out, or delete this bullet.
- **Specify encodings explicitly** when reading and writing text files on Windows, and translate low-level errors (`OSError`, `KeyError`) into the project's own `StorageError`.

## Skills practised

Dataclasses, enums, custom exceptions, type hints, `argparse` subcommands, `json` and `pathlib`, atomic file writes, timezone-aware datetimes, pytest fixtures, parametrization and `tmp_path`/`capsys`, layered architecture, and a branch-per-phase Git workflow with tags.

## Commits

<<< FILL IN: generate the list with this command and paste the output below this line.

```powershell
git log --oneline --reverse phase-0-complete..phase-1-complete
```

## Known limitations

- Two commands running at exactly the same moment can overwrite each other's changes. Moving to PostgreSQL removes this.
- There are no users, comments, or permissions yet.

## Next

Phase 2 (planned): put an API in front of the same engine and learn request validation. The engine and its tests should carry over unchanged.
