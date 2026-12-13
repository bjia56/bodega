"""View commands - Display and edit tickets."""

import click
import json
import os
import shlex
import subprocess
import tempfile
from pathlib import Path

from bodega.commands.utils import pass_context, Context, require_repo
from bodega.errors import TicketNotFoundError, AmbiguousIDError
from bodega.output import format_ticket_detail, ticket_to_dict
from bodega.operations import add_note, edit_ticket, save_edited_ticket


@click.command()
@click.help_option("-h", "--help", help="Show this message and exit")
@click.argument("ticket_id", metavar="ID")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
@click.option("--raw", is_flag=True, help="Output raw markdown file")
@pass_context
def show(ctx: Context, ticket_id: str, as_json: bool, raw: bool):
    """
    Display ticket details

    Examples:

        bodega show bg-a1b2c3

        bodega show bg-a1b  # Partial ID

        bodega show --json bg-a1b2c3

        bodega show --raw bg-a1b2c3
    """
    storage = require_repo(ctx)

    try:
        ticket = storage.get(ticket_id)

        if raw:
            # Output raw markdown file
            path = storage._ticket_path(ticket.id)
            click.echo(path.read_text())
        elif as_json:
            # Output as JSON
            data = ticket_to_dict(ticket)
            click.echo(json.dumps(data, indent=2, default=str))
        else:
            # Formatted display
            click.echo(format_ticket_detail(ticket, ctx.config))

    except TicketNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except AmbiguousIDError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


def _split_editor(editor: str) -> list[str]:
    """Split an editor command string into argv, e.g. 'code -w' -> ['code', '-w'].

    Raises:
        ValueError: Editor command is empty or has unbalanced quotes
    """
    parts = shlex.split(editor, posix=os.name != "nt")
    if os.name == "nt":
        # Non-POSIX splitting keeps quotes and preserves backslashes
        parts = [p[1:-1] if len(p) > 1 and p[0] == p[-1] == '"' else p for p in parts]
    if not parts:
        raise ValueError("no editor configured (set $EDITOR or the editor config)")
    return parts


def _edit_loop(ctx: Context, storage, original, temp_path: Path) -> None:
    """Run the editor on temp_path until the content is valid or the user aborts."""
    while True:
        try:
            editor_cmd = _split_editor(ctx.config.effective_editor)
            result = subprocess.run([*editor_cmd, str(temp_path)])
        except (OSError, ValueError) as e:
            click.echo(f"Error: could not run editor: {e}", err=True)
            raise SystemExit(1)
        if result.returncode != 0:
            click.echo(f"Editor exited with code {result.returncode}", err=True)
            raise SystemExit(1)

        try:
            ticket, modified = save_edited_ticket(
                storage, original, temp_path.read_text()
            )
        except ValueError as e:
            click.echo(f"Error: {e}", err=True)
            if click.confirm("Re-open editor?", default=True):
                continue
            click.echo(f"Aborted; {original.id} was not changed", err=True)
            raise SystemExit(1)

        click.echo(f"Saved {ticket.id}" if modified else f"No changes made to {ticket.id}")
        return


@click.command()
@click.help_option("-h", "--help", help="Show this message and exit")
@click.argument("ticket_id", metavar="ID")
@click.option("--title", default=None, help="Update ticket title")
@click.option("--type", "-t", "ticket_type",
              type=click.Choice(["bug", "feature", "task", "epic", "chore"]),
              default=None, help="Update ticket type")
@click.option("--priority", "-p", type=click.IntRange(0, 4),
              default=None, help="Update priority (0=critical, 4=backlog)")
@click.option("--assignee", "-a", default=None, help="Update assignee name")
@click.option("--tag", multiple=True, help="Add tag (can be repeated)")
@click.option("--remove-tag", multiple=True, help="Remove tag (can be repeated)")
@click.option("--description", default=None, help="Update description text")
@pass_context
def edit(
    ctx: Context,
    ticket_id: str,
    title: str | None,
    ticket_type: str | None,
    priority: int | None,
    assignee: str | None,
    tag: tuple[str, ...],
    remove_tag: tuple[str, ...],
    description: str | None,
):
    """
    Edit ticket properties or open in $EDITOR

    If no options are provided, opens the ticket in $EDITOR for interactive editing.
    If any options are provided, updates those fields directly without opening an editor.

    Examples:

        bodega edit bg-a1b2c3  # Opens in editor

        bodega edit bg-a1b2c3 --title "New title"

        bodega edit bg-a1b2c3 -t bug -p 1

        bodega edit bg-a1b2c3 --tag urgent --tag api

        bodega edit bg-a1b2c3 --remove-tag old-tag

        bodega edit bg-a1b2c3 -a "John Doe" --description "Updated description"
    """
    storage = require_repo(ctx)

    try:
        ticket = storage.get(ticket_id)

        # Check if any modification options were provided
        has_modifications = any([
            title is not None,
            ticket_type is not None,
            priority is not None,
            assignee is not None,
            len(tag) > 0,
            len(remove_tag) > 0,
            description is not None,
        ])

        if has_modifications:
            # Apply modifications using operations module
            ticket, modified = edit_ticket(
                storage,
                ticket_id,
                title=title,
                ticket_type=ticket_type,
                priority=priority,
                assignee=assignee,
                add_tags=list(tag) if tag else None,
                remove_tags=list(remove_tag) if remove_tag else None,
                description=description,
            )

            if modified:
                click.echo(f"Updated {ticket.id}")
            else:
                click.echo(f"No changes made to {ticket.id}")

        else:
            # No options provided: edit a temp copy, validate, then save
            original = ticket
            path = storage._ticket_path(original.id)
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".md", delete=False
            ) as f:
                f.write(path.read_text())
                temp_path = Path(f.name)

            try:
                _edit_loop(ctx, storage, original, temp_path)
            finally:
                temp_path.unlink(missing_ok=True)

    except TicketNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except AmbiguousIDError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)


@click.command()
@click.help_option("-h", "--help", help="Show this message and exit")
@click.argument("ticket_id", metavar="ID")
@click.argument("text")
@pass_context
def note(ctx: Context, ticket_id: str, text: str):
    """
    Add a timestamped note to a ticket

    Notes are appended to the ## Notes section with a timestamp.

    Examples:

        bodega note bg-a1b2c3 "Blocked waiting for API spec"

        bodega note bg-a1b "Discussed with team, moving forward"
    """
    storage = require_repo(ctx)

    try:
        ticket = add_note(storage, ticket_id, text)
        click.echo(f"Added note to {ticket.id}")

    except TicketNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except AmbiguousIDError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
