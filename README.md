# SupportFlow AI

An AI-powered customer support management platform for managing support tickets, assisting support agents, and improving customer support operations.

## Status

**Current Phase:** Phase 1: Python Fundamentals and Project Foundation

**Progress:** The CLI ticket engine is working: create, list, show, update, assign, change status, and delete, with JSON persistence and an automated test suite. Phase 1 wrap-up is in progress.

## Planned Features

- Allow customers to create and track support tickets.
- Enable support agents to manage and respond to customer enquiries.
- Provide administrators with tools to manage users and departments.
- Categorize tickets by priority and issue type.
- Use AI to classify tickets and suggest responses.
- Summarize conversations and identify recurring customer issues.

## Planned Tech Stack

- **Language:** Python
- **Backend Framework:** FastAPI
- **Validation:** Pydantic
- **Database:** PostgreSQL
- **ORM:** SQLAlchemy
- **Migrations:** Alembic
- **Caching:** Redis
- **Background Jobs:** Celery or a similar task queue (to be decided)
- **Testing:** Pytest
- **AI Integration:** OpenAI API / Gemini API
- **Containerization:** Docker
- **Version Control:** Git & GitHub

## Prerequisites

- Python 3.12 or newer (developed and tested on 3.14.6)
- Git

Check your Python version:

```powershell
python --version
```

## Local Setup

Clone the repository:

```powershell
git clone <repository-url>
cd supportflow-ai
```

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Activate the virtual environment (Windows PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks the script, run this first (it only affects the current window):

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

On macOS/Linux, activate with:

```bash
source .venv/bin/activate
```

Install the project and its development tools (pytest) in editable mode:

```powershell
python -m pip install -e ".[dev]"
```

Check that it works:

```powershell
supportflow --help
python -m pytest
```

## Phase 1: CLI Ticket Engine

A command-line ticket manager written in plain Python with no third-party runtime dependencies. Tickets are stored in a local JSON file.

### Usage

```powershell
supportflow create "Cannot log in" -e user@example.com -p high -d "Login page returns an error"
supportflow list
supportflow list --status open --assignee Ada
supportflow show 1
supportflow update 1 --description "Fails only on mobile"
supportflow assign 1 Ada
supportflow status 1 in-progress
supportflow delete 1
```

Run `supportflow --help` or `supportflow <command> --help` for all options. Tickets are saved to `data/tickets.json`. Use `--data-file PATH` (placed before the command) to change the location.

Example output of `supportflow list` (most urgent first):

```
ID  STATUS       PRIORITY  ASSIGNEE  TITLE
1   open         high      -         Cannot log in
2   in_progress  medium    Ada       Billing issue
```

### Ticket lifecycle

```
open -> in_progress -> resolved -> closed
                ^          |          |
                +----------+          +--> open (reopen)
```

- A ticket cannot skip steps (for example, `open` straight to `resolved`).
- Closed tickets cannot be edited or reassigned until they are reopened with `supportflow status <id> open`. Reopening clears the assignee.
- Tickets are listed most urgent first, then oldest first.

Exit codes: `0` success, `1` a rule or data error (for example an invalid transition), `2` a usage error (for example an unknown priority).

### Design

```
cli  ->  engine   ->  models  ->  errors
cli  ->  storage  ->  models
```

| File         | Responsibility                                                                |
| ------------ | ----------------------------------------------------------------------------- |
| `models.py`  | `Ticket` dataclass, `Status` and `Priority` enums, allowed status transitions |
| `engine.py`  | Business rules; no printing and no file access                                |
| `storage.py` | JSON load and save (atomic writes)                                            |
| `cli.py`     | argparse commands, output formatting, exit codes                              |
| `errors.py`  | Custom exceptions                                                             |

All business rules live in the engine, so the FastAPI layer planned for the next phase can reuse them unchanged.

### Tests

```powershell
python -m pytest -v
```

### Known limitations

- Two commands running at exactly the same moment can overwrite each other's changes. Moving to PostgreSQL removes this.
- There are no users, comments, or permissions yet.
