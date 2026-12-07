"""Command-line interface. Parses input, calls the engine, prints results."""

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from supportflow.engine import TicketEngine
from supportflow.errors import SupportFlowError
from supportflow.models import Priority, Status, Ticket
from supportflow.storage import load_tickets, save_tickets

DEFAULT_DATA_FILE = Path("data") / "tickets.json"
PRIORITY_HELP = "low, medium, high or urgent"
STATUS_HELP = "open, in_progress, resolved or closed"


@dataclass
class Outcome:
    text: str
    changed: bool = False


Handler = Callable[[TicketEngine, argparse.Namespace], Outcome]


# --- converting command-line text into domain values ---

def parse_status(text: str) -> Status:
    try:
        return Status(text.strip().lower().replace("-", "_"))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid status {text!r} (choose from: {STATUS_HELP})"
        ) from None


def parse_priority(text: str) -> Priority:
    try:
        return Priority[text.strip().upper()]
    except KeyError:
        raise argparse.ArgumentTypeError(
            f"invalid priority {text!r} (choose from: {PRIORITY_HELP})"
        ) from None


# --- formatting output ---

def _format_time(moment: datetime) -> str:
    return moment.astimezone().strftime("%Y-%m-%d %H:%M")


def format_ticket(ticket: Ticket) -> str:
    return "\n".join(
        [
            f"Ticket #{ticket.id}",
            f"  Title:       {ticket.title}",
            f"  Description: {ticket.description or '-'}",
            f"  Customer:    {ticket.customer_email}",
            f"  Priority:    {ticket.priority.name.lower()}",
            f"  Status:      {ticket.status.value}",
            f"  Assigned to: {ticket.assigned_to or '-'}",
            f"  Created:     {_format_time(ticket.created_at)}",
            f"  Updated:     {_format_time(ticket.updated_at)}",
        ]
    )


def format_table(tickets: list[Ticket]) -> str:
    if not tickets:
        return "No tickets found."
    rows = [("ID", "STATUS", "PRIORITY", "ASSIGNEE", "TITLE")]
    for t in tickets:
        rows.append(
            (
                str(t.id),
                t.status.value,
                t.priority.name.lower(),
                t.assigned_to or "-",
                t.title,
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]) - 1)]
    lines = []
    for row in rows:
        padded = [cell.ljust(width) for cell, width in zip(row, widths)]
        lines.append("  ".join([*padded, row[-1]]))
    return "\n".join(lines)


# --- one handler per command ---

def cmd_create(engine: TicketEngine, args: argparse.Namespace) -> Outcome:
    ticket = engine.create_ticket(
        args.title, args.description, args.email, args.priority
    )
    return Outcome(f"Created ticket #{ticket.id}: {ticket.title}", changed=True)


def cmd_list(engine: TicketEngine, args: argparse.Namespace) -> Outcome:
    tickets = engine.list_tickets(
        status=args.status, priority=args.priority, assigned_to=args.assignee
    )
    return Outcome(format_table(tickets))


def cmd_show(engine: TicketEngine, args: argparse.Namespace) -> Outcome:
    return Outcome(format_ticket(engine.get_ticket(args.ticket_id)))


def cmd_update(engine: TicketEngine, args: argparse.Namespace) -> Outcome:
    ticket = engine.update_ticket(
        args.ticket_id,
        title=args.title,
        description=args.description,
        priority=args.priority,
    )
    return Outcome(f"Updated ticket #{ticket.id}", changed=True)


def cmd_status(engine: TicketEngine, args: argparse.Namespace) -> Outcome:
    ticket = engine.change_status(args.ticket_id, args.new_status)
    return Outcome(f"Ticket #{ticket.id} is now {ticket.status.value}", changed=True)


def cmd_assign(engine: TicketEngine, args: argparse.Namespace) -> Outcome:
    ticket = engine.assign_ticket(args.ticket_id, args.agent)
    return Outcome(f"Ticket #{ticket.id} assigned to {ticket.assigned_to}", changed=True)


def cmd_delete(engine: TicketEngine, args: argparse.Namespace) -> Outcome:
    engine.delete_ticket(args.ticket_id)
    return Outcome(f"Deleted ticket #{args.ticket_id}", changed=True)


# --- argument parser ---

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="supportflow",
        description="SupportFlow AI: manage support tickets.",
    )
    parser.add_argument(
        "--data-file",
        type=Path,
        default=DEFAULT_DATA_FILE,
        help=f"where tickets are stored (default: {DEFAULT_DATA_FILE})",
    )
    subparsers = parser.add_subparsers(
        dest="command", required=True, metavar="COMMAND"
    )

    create = subparsers.add_parser("create", help="create a ticket")
    create.add_argument("title", help="short summary of the problem")
    create.add_argument("-e", "--email", required=True, help="customer email")
    create.add_argument("-d", "--description", default="", help="full details")
    create.add_argument(
        "-p",
        "--priority",
        type=parse_priority,
        default=Priority.MEDIUM,
        metavar="PRIORITY",
        help=f"{PRIORITY_HELP} (default: medium)",
    )
    create.set_defaults(handler=cmd_create)

    list_cmd = subparsers.add_parser("list", help="list tickets")
    list_cmd.add_argument(
        "--status", type=parse_status, metavar="STATUS", help=STATUS_HELP
    )
    list_cmd.add_argument(
        "--priority", type=parse_priority, metavar="PRIORITY", help=PRIORITY_HELP
    )
    list_cmd.add_argument("--assignee", help="only tickets assigned to this agent")
    list_cmd.set_defaults(handler=cmd_list)

    show = subparsers.add_parser("show", help="show one ticket in detail")
    show.add_argument("ticket_id", type=int)
    show.set_defaults(handler=cmd_show)

    update = subparsers.add_parser(
        "update", help="change a ticket's title, description, or priority"
    )
    update.add_argument("ticket_id", type=int)
    update.add_argument("--title")
    update.add_argument("--description")
    update.add_argument(
        "--priority", type=parse_priority, metavar="PRIORITY", help=PRIORITY_HELP
    )
    update.set_defaults(handler=cmd_update)

    status = subparsers.add_parser("status", help="move a ticket to a new status")
    status.add_argument("ticket_id", type=int)
    status.add_argument(
        "new_status", type=parse_status, metavar="STATUS", help=STATUS_HELP
    )
    status.set_defaults(handler=cmd_status)

    assign = subparsers.add_parser("assign", help="assign a ticket to an agent")
    assign.add_argument("ticket_id", type=int)
    assign.add_argument("agent")
    assign.set_defaults(handler=cmd_assign)

    delete = subparsers.add_parser("delete", help="delete a ticket")
    delete.add_argument("ticket_id", type=int)
    delete.set_defaults(handler=cmd_delete)

    return parser


# --- entry point ---

def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        tickets, next_id = load_tickets(args.data_file)
        engine = TicketEngine(tickets, next_id)
        outcome = args.handler(engine, args)
        if outcome.changed:
            save_tickets(args.data_file, *engine.snapshot())
    except SupportFlowError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(outcome.text)
    return 0