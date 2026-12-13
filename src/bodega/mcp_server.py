"""Bodega MCP Server - Model Context Protocol server implementation.

This module provides MCP tools for interacting with bodega tickets programmatically.
Uses zeromcp for the MCP protocol implementation and delegates to operations module
for business logic.
"""

import json
from typing import Annotated, Optional

from zeromcp import McpServer, McpToolError

from bodega.storage import TicketStorage
from bodega.config import BodegaConfig, resolve_component_prefix
from bodega.operations import (
    query_tickets,
    get_ready_tickets,
    create_ticket,
    start_ticket,
    close_ticket,
    add_note,
    edit_ticket,
    add_dependency,
)
from bodega.output import ticket_to_dict, ticket_to_summary_dict, format_ticket_detail
from bodega.errors import TicketNotFoundError, AmbiguousIDError
from bodega.models.ticket import TicketStatus


# ============================================================================
# Server Factory
# ============================================================================

def create_mcp_server(storage: TicketStorage, config: BodegaConfig) -> McpServer:
    """Create and configure an MCP server instance.

    Args:
        storage: TicketStorage instance
        config: BodegaConfig instance

    Returns:
        Configured McpServer instance
    """
    mcp = McpServer("bodega")

    # id_prefix.overrides component keys, surfaced in bodega_create's tool
    # description so agents pick a known value instead of guessing a path.
    _component_keys = sorted(config.id_prefix_overrides.keys())
    _component_desc = (
        "Component/subdirectory scope for ID prefix override "
        f"(known: {', '.join(_component_keys)}). Omit for default prefix."
        if _component_keys
        else "Component/subdirectory scope for ID prefix override "
        "(no overrides configured; omit for default prefix)."
    )

    # ========================================================================
    # High Priority Tools - Core Workflow
    # ========================================================================

    @mcp.tool
    def bodega_query(
        ticket_id: Annotated[
            Optional[str],
            "Query single ticket by ID"
        ] = None,
        include_all: Annotated[bool, "Include closed tickets"] = False,
        status: Annotated[
            Optional[str],
            "Filter by status: open, in-progress, closed"
        ] = None,
        ticket_type: Annotated[
            Optional[str],
            "Filter by type: bug, feature, task, epic, chore"
        ] = None,
        tag: Annotated[Optional[str], "Filter by tag"] = None,
        assignee: Annotated[Optional[str], "Filter by assignee"] = None,
        priority: Annotated[
            Optional[int],
            "Filter by priority (0=critical, 1=high, 2=normal, 3=low, 4=backlog)"
        ] = None,
    ) -> str:
        """Query tickets as JSON for programmatic access.

        Querying a single ticket (via ticket_id) returns full ticket detail,
        including description, design, acceptance criteria, and notes.
        Listing multiple tickets (filters, no ticket_id) returns a compact
        summary per ticket (id, title, type, status, priority, assignee,
        tags, deps, parent) to avoid flooding the response with long
        free-text fields; use bodega_query with a specific ticket_id, or
        bodega_show, to fetch full detail for a ticket found in a list.
        """
        try:
            status_filter = TicketStatus(status) if status else None
            result = query_tickets(
                storage,
                ticket_id=ticket_id,
                status=status_filter,
                ticket_type=ticket_type,
                tag=tag,
                assignee=assignee,
                priority=priority,
                include_closed=include_all,
            )

            # Single ticket: full detail. List: compact summaries.
            if ticket_id:
                data = ticket_to_dict(result)
            else:
                data = [ticket_to_summary_dict(t) for t in result]

            return json.dumps(data, indent=2, default=str)

        except TicketNotFoundError as e:
            raise McpToolError(str(e))
        except AmbiguousIDError as e:
            raise McpToolError(str(e))
        except ValueError as e:
            raise McpToolError(f"Invalid filter value: {e}")
        except Exception as e:
            raise McpToolError(f"Query failed: {e}")

    @mcp.tool
    def bodega_create(
        title: Annotated[str, "Ticket title"],
        ticket_type: Annotated[
            str,
            "Ticket type: bug, feature, task, epic, chore"
        ] = "task",
        priority: Annotated[
            Optional[int],
            "Priority (0=critical, 1=high, 2=normal, 3=low, 4=backlog)"
        ] = None,
        assignee: Annotated[Optional[str], "Assignee name"] = None,
        tags: Annotated[
            Optional[str],
            "Comma-separated tags (e.g. 'api,urgent')"
        ] = None,
        description: Annotated[Optional[str], "Ticket description"] = None,
        deps: Annotated[
            Optional[str],
            "Comma-separated blocking ticket IDs (e.g. 'bg-abc123,bg-def456')"
        ] = None,
        parent: Annotated[Optional[str], "Parent ticket ID (for epics)"] = None,
        external_ref: Annotated[
            Optional[str],
            "External reference (URL, issue number, etc.)"
        ] = None,
        component: Annotated[Optional[str], _component_desc] = None,
    ) -> str:
        """Create a new ticket with the specified properties and returns the ticket ID."""
        try:
            # Parse tags and deps
            tag_list = [t.strip() for t in tags.split(",")] if tags else None
            dep_list = [d.strip() for d in deps.split(",")] if deps else None

            # Resolved explicitly from `component`, never from cwd: the MCP
            # server's cwd is fixed at startup and unrelated to what the
            # calling agent is working on.
            resolved_prefix = resolve_component_prefix(config, component)

            ticket, missing_deps = create_ticket(
                storage,
                config,
                title=title,
                ticket_type=ticket_type,
                priority=priority,
                assignee=assignee,
                tags=tag_list,
                description=description,
                deps=dep_list,
                parent=parent,
                external_ref=external_ref,
                id_prefix=resolved_prefix,
            )

            # Include warning about missing dependencies in response
            if missing_deps:
                warning = f"Warning: Dependencies do not exist: {', '.join(missing_deps)}"
                return f"{ticket.id}\n{warning}"

            return ticket.id

        except ValueError as e:
            raise McpToolError(str(e))
        except Exception as e:
            raise McpToolError(f"Failed to create ticket: {e}")

    @mcp.tool
    def bodega_start(
        ticket_id: Annotated[
            str,
            "Ticket ID"
        ],
        assignee: Annotated[
            Optional[str],
            "Update assignee (defaults to git user if not set)"
        ] = None,
    ) -> str:
        """Set ticket status to in-progress."""
        try:
            ticket, already_in_progress = start_ticket(
                storage, config, ticket_id, assignee
            )

            if already_in_progress and assignee is None:
                return f"{ticket.id} is already in-progress"

            if already_in_progress:
                return f"Updated {ticket.id}"
            return f"{ticket.id} → in-progress"

        except TicketNotFoundError as e:
            raise McpToolError(str(e))
        except AmbiguousIDError as e:
            raise McpToolError(str(e))
        except Exception as e:
            raise McpToolError(f"Failed to start ticket: {e}")

    @mcp.tool
    def bodega_close(
        ticket_id: Annotated[str, "Ticket ID"],
    ) -> str:
        """Set ticket status to closed."""
        try:
            ticket, already_closed = close_ticket(storage, ticket_id)

            if already_closed:
                return f"{ticket.id} is already closed"
            return f"{ticket.id} → closed"

        except TicketNotFoundError as e:
            raise McpToolError(str(e))
        except AmbiguousIDError as e:
            raise McpToolError(str(e))
        except Exception as e:
            raise McpToolError(f"Failed to close ticket: {e}")

    @mcp.tool
    def bodega_note(
        ticket_id: Annotated[str, "Ticket ID"],
        text: Annotated[str, "Note text"],
    ) -> str:
        """Add a timestamped note to a ticket."""
        try:
            ticket = add_note(storage, ticket_id, text)
            return f"Added note to {ticket.id}"

        except TicketNotFoundError as e:
            raise McpToolError(str(e))
        except AmbiguousIDError as e:
            raise McpToolError(str(e))
        except Exception as e:
            raise McpToolError(f"Failed to add note: {e}")

    @mcp.tool
    def bodega_edit(
        ticket_id: Annotated[str, "Ticket ID"],
        title: Annotated[Optional[str], "New title"] = None,
        ticket_type: Annotated[
            Optional[str], "New type: bug, feature, task, epic, chore"
        ] = None,
        priority: Annotated[
            Optional[int], "New priority (0=critical, 4=backlog)"
        ] = None,
        assignee: Annotated[
            Optional[str], "New assignee (empty string clears it)"
        ] = None,
        add_tags: Annotated[Optional[list[str]], "Tags to add"] = None,
        remove_tags: Annotated[Optional[list[str]], "Tags to remove"] = None,
        description: Annotated[Optional[str], "New description"] = None,
    ) -> str:
        """Edit ticket properties. Only the fields provided are changed."""
        try:
            if priority is not None and not 0 <= priority <= 4:
                raise McpToolError("Priority must be between 0 and 4")

            ticket, modified = edit_ticket(
                storage,
                ticket_id,
                title=title,
                ticket_type=ticket_type,
                priority=priority,
                assignee=assignee,
                add_tags=add_tags,
                remove_tags=remove_tags,
                description=description,
            )
            if modified:
                return f"Updated {ticket.id}"
            return f"No changes made to {ticket.id}"

        except McpToolError:
            raise
        except TicketNotFoundError as e:
            raise McpToolError(str(e))
        except AmbiguousIDError as e:
            raise McpToolError(str(e))
        except ValueError as e:
            raise McpToolError(str(e))
        except Exception as e:
            raise McpToolError(f"Failed to edit ticket: {e}")

    # ========================================================================
    # Medium Priority Tools - Enhanced Functionality
    # ========================================================================

    @mcp.tool
    def bodega_show(
        ticket_id: Annotated[str, "Ticket ID"],
    ) -> str:
        """Display detailed ticket information in formatted text."""
        try:
            ticket = query_tickets(storage, ticket_id=ticket_id)
            return format_ticket_detail(ticket, config)

        except TicketNotFoundError as e:
            raise McpToolError(str(e))
        except AmbiguousIDError as e:
            raise McpToolError(str(e))
        except Exception as e:
            raise McpToolError(f"Failed to show ticket: {e}")

    @mcp.tool
    def bodega_ready() -> str:
        """List open tickets with no unresolved dependencies, sorted by priority.

        Returns a compact summary per ticket (id, title, type, status,
        priority, assignee, tags, deps, parent); use bodega_query with a
        specific ticket_id, or bodega_show, to fetch full ticket detail.
        """
        try:
            tickets = get_ready_tickets(storage)
            data = [ticket_to_summary_dict(t) for t in tickets]
            return json.dumps(data, indent=2, default=str)

        except Exception as e:
            raise McpToolError(f"Failed to get ready tickets: {e}")

    @mcp.tool
    def bodega_dep(
        ticket_id: Annotated[
            str,
            "The ticket that must wait (it depends on blocker_id)"
        ],
        blocker_id: Annotated[
            str,
            "The prerequisite ticket that must be closed first (it blocks ticket_id)"
        ],
    ) -> str:
        """Make ticket_id depend on blocker_id: ticket_id cannot be completed until blocker_id is closed. The waiting ticket comes first; do not swap the arguments."""
        try:
            ticket, blocker, already_dep = add_dependency(
                storage, ticket_id, blocker_id
            )

            if already_dep:
                return f"{ticket.id} already depends on {blocker.id}"
            return f"{ticket.id} now depends on {blocker.id}"

        except TicketNotFoundError as e:
            raise McpToolError(str(e))
        except AmbiguousIDError as e:
            raise McpToolError(str(e))
        except ValueError as e:
            raise McpToolError(str(e))
        except Exception as e:
            raise McpToolError(f"Failed to add dependency: {e}")

    return mcp


# ============================================================================
# Server Entry Points
# ============================================================================

def run_stdio_server(storage: TicketStorage, config: BodegaConfig) -> None:
    """Run the MCP server via stdio transport.

    Args:
        storage: TicketStorage instance
        config: BodegaConfig instance
    """
    mcp = create_mcp_server(storage, config)
    mcp.stdio()


def run_http_server(
    storage: TicketStorage,
    config: BodegaConfig,
    host: str = "127.0.0.1",
    port: int = 8000
) -> None:
    """Run the MCP server via HTTP transport.

    Args:
        storage: TicketStorage instance
        config: BodegaConfig instance
        host: Host to bind to
        port: Port to bind to
    """
    mcp = create_mcp_server(storage, config)
    mcp.serve(host, port)
