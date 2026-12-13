"""Tests for MCP server tools."""

import pytest

from bodega.config import load_config
from bodega.mcp_server import create_mcp_server
from bodega.models import Ticket
from bodega.storage import TicketStorage


@pytest.fixture
def server_and_storage(tmp_bodega):
    config = load_config()
    storage = TicketStorage(config)
    ticket = storage.create(Ticket(id="", title="Original", tags=["x"]))
    return create_mcp_server(storage, config), storage, ticket.id


def _call(server, name, **args):
    return server._mcp_tools_call(name, args)


def test_bodega_edit_registered(server_and_storage):
    server, _, _ = server_and_storage
    names = [t["name"] for t in server._mcp_tools_list()["tools"]]
    assert "bodega_edit" in names


def test_bodega_edit_updates_fields(server_and_storage):
    server, storage, tid = server_and_storage
    res = _call(
        server, "bodega_edit", ticket_id=tid, title="New", ticket_type="bug",
        priority=0, assignee="sam", add_tags=["y"], remove_tags=["x"],
        description="D",
    )
    assert not res["isError"]
    t = storage.get(tid)
    assert (t.title, t.type.value, t.priority, t.assignee) == ("New", "bug", 0, "sam")
    assert t.tags == ["y"]
    assert t.description == "D"


def test_bodega_edit_no_changes(server_and_storage):
    server, _, tid = server_and_storage
    res = _call(server, "bodega_edit", ticket_id=tid)
    assert not res["isError"]
    assert "No changes" in res["content"][0]["text"]


def test_bodega_edit_not_found(server_and_storage):
    server, _, _ = server_and_storage
    res = _call(server, "bodega_edit", ticket_id="bg-nope", title="x")
    assert res["isError"]


def test_bodega_edit_invalid_priority(server_and_storage):
    server, storage, tid = server_and_storage
    res = _call(server, "bodega_edit", ticket_id=tid, priority=9)
    assert res["isError"]
    assert storage.get(tid).priority == 2


def test_bodega_edit_invalid_type(server_and_storage):
    server, storage, tid = server_and_storage
    res = _call(server, "bodega_edit", ticket_id=tid, ticket_type="nope")
    assert res["isError"]
    assert storage.get(tid).type.value == "task"


def test_bodega_edit_empty_assignee_clears(server_and_storage):
    server, storage, tid = server_and_storage
    _call(server, "bodega_edit", ticket_id=tid, assignee="sam")
    assert storage.get(tid).assignee == "sam"
    res = _call(server, "bodega_edit", ticket_id=tid, assignee="")
    assert not res["isError"]
    assert storage.get(tid).assignee is None
