"""Tests for view commands (show, edit, note)."""

import json
import re
import sys

from bodega.cli import main
from bodega.config import load_config
from bodega.storage import TicketStorage


# ============================================================================
# Show Command Tests
# ============================================================================

def test_show_displays_ticket(runner, temp_repo_with_ticket):
    """Test that show displays ticket details."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["show", ticket_id])

    assert result.exit_code == 0
    assert ticket_id in result.output
    assert "Test ticket" in result.output
    assert "Status:" in result.output
    assert "Type:" in result.output


def test_show_with_partial_id(runner, temp_repo_with_ticket):
    """Test that show works with partial ID."""
    ticket_id = temp_repo_with_ticket
    partial_id = ticket_id[:5]  # Use first 5 chars

    result = runner.invoke(main, ["show", partial_id])

    assert result.exit_code == 0
    assert ticket_id in result.output


def test_show_json_format(runner, temp_repo_with_ticket):
    """Test that show --json outputs valid JSON."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["show", "--json", ticket_id])

    assert result.exit_code == 0

    # Parse JSON
    data = json.loads(result.output)
    assert data["id"] == ticket_id
    assert data["title"] == "Test ticket"
    assert data["type"] == "task"
    assert data["priority"] == 2


def test_show_raw_format(runner, temp_repo_with_ticket):
    """Test that show --raw outputs raw markdown."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["show", "--raw", ticket_id])

    assert result.exit_code == 0
    # Should contain YAML frontmatter
    assert "---" in result.output
    assert "title: Test ticket" in result.output
    assert "type: task" in result.output


def test_show_displays_all_fields(runner, temp_repo_with_ticket):
    """Test that show displays all ticket fields."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["show", ticket_id])

    assert result.exit_code == 0
    assert "task" in result.output.lower()
    assert "priority: 2" in result.output.lower()


def test_show_displays_description(runner, temp_repo_with_ticket):
    """Test that show displays description section."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["show", ticket_id])

    assert result.exit_code == 0
    assert "Description" in result.output
    assert "Test description" in result.output


def test_show_not_found(runner, temp_repo):
    """Test that show fails for non-existent ticket."""
    result = runner.invoke(main, ["show", "bg-notfound"])

    assert result.exit_code == 1
    assert "Error" in result.output


def test_show_requires_id(runner, temp_repo):
    """Test that show requires a ticket ID."""
    result = runner.invoke(main, ["show"])

    assert result.exit_code == 2
    assert "Missing argument" in result.output


def test_show_fails_without_repo(runner):
    """Test that show fails when not in a repository."""
    with runner.isolated_filesystem():
        result = runner.invoke(main, ["show", "bg-test"])

        assert result.exit_code == 1
        assert "Not in a bodega repository" in result.output


# ============================================================================
# Note Command Tests
# ============================================================================

def test_note_adds_note(runner, temp_repo_with_ticket):
    """Test that note adds a note to a ticket."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["note", ticket_id, "This is a test note"])

    assert result.exit_code == 0
    assert "Added note" in result.output
    assert ticket_id in result.output


def test_note_appears_in_show(runner, temp_repo_with_ticket):
    """Test that added note appears when showing ticket."""
    ticket_id = temp_repo_with_ticket

    # Add note
    result = runner.invoke(main, ["note", ticket_id, "Test note content"])
    assert result.exit_code == 0

    # Show ticket
    result = runner.invoke(main, ["show", ticket_id])
    assert "Test note content" in result.output
    assert "Notes" in result.output


def test_note_appears_in_json(runner, temp_repo_with_ticket):
    """Test that added note appears in JSON output."""
    ticket_id = temp_repo_with_ticket

    # Add note
    result = runner.invoke(main, ["note", ticket_id, "JSON test note"])
    assert result.exit_code == 0

    # Get JSON
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)

    assert any("JSON test note" in note for note in data["notes"])


def test_note_has_timestamp(runner, temp_repo_with_ticket):
    """Test that note includes timestamp."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["note", ticket_id, "Timestamped note"])
    assert result.exit_code == 0

    # Show ticket
    result = runner.invoke(main, ["show", ticket_id])

    # Should contain a timestamp pattern (YYYY-MM-DD HH:MM)
    assert "Timestamped note" in result.output
    # Note should be in format: "YYYY-MM-DD HH:MM: Timestamped note"
    timestamp_pattern = r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:.*Timestamped note'
    assert re.search(timestamp_pattern, result.output)


def test_note_multiple_notes(runner, temp_repo_with_ticket):
    """Test adding multiple notes."""
    ticket_id = temp_repo_with_ticket

    # Add first note
    result = runner.invoke(main, ["note", ticket_id, "First note"])
    assert result.exit_code == 0

    # Add second note
    result = runner.invoke(main, ["note", ticket_id, "Second note"])
    assert result.exit_code == 0

    # Both should appear
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)

    assert len(data["notes"]) >= 2
    note_texts = " ".join(data["notes"])
    assert "First note" in note_texts
    assert "Second note" in note_texts


def test_note_with_partial_id(runner, temp_repo_with_ticket):
    """Test that note works with partial ID."""
    ticket_id = temp_repo_with_ticket
    partial_id = ticket_id[:5]

    result = runner.invoke(main, ["note", partial_id, "Partial ID note"])

    assert result.exit_code == 0


def test_note_not_found(runner, temp_repo):
    """Test that note fails for non-existent ticket."""
    result = runner.invoke(main, ["note", "bg-notfound", "Test note"])

    assert result.exit_code == 1
    assert "Error" in result.output


def test_note_requires_text(runner, temp_repo_with_ticket):
    """Test that note requires text argument."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["note", ticket_id])

    assert result.exit_code == 2
    assert "Missing argument" in result.output


def test_note_fails_without_repo(runner):
    """Test that note fails when not in a repository."""
    with runner.isolated_filesystem():
        result = runner.invoke(main, ["note", "bg-test", "Test note"])

        assert result.exit_code == 1
        assert "Not in a bodega repository" in result.output


# ============================================================================
# Edit Command Tests
# ============================================================================

def test_edit_requires_id(runner, temp_repo):
    """Test that edit requires a ticket ID."""
    result = runner.invoke(main, ["edit"])

    assert result.exit_code == 2
    assert "Missing argument" in result.output


def test_edit_not_found(runner, temp_repo):
    """Test that edit fails for non-existent ticket."""
    # Set a mock editor that won't actually run
    result = runner.invoke(main, ["edit", "bg-notfound"])

    assert result.exit_code == 1
    assert "Error" in result.output


def test_edit_fails_without_repo(runner):
    """Test that edit fails when not in a repository."""
    with runner.isolated_filesystem():
        result = runner.invoke(main, ["edit", "bg-test"])

        assert result.exit_code == 1
        assert "Not in a bodega repository" in result.output


# Note: Full edit command testing with actual editor is difficult in unit tests
# as it requires interactive editor. These tests cover the basic error cases.

def test_edit_updates_title(runner, temp_repo_with_ticket):
    """Test that edit --title updates ticket title."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["edit", ticket_id, "--title", "Updated title"])
    assert result.exit_code == 0
    assert "Updated" in result.output

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["title"] == "Updated title"


def test_edit_updates_type(runner, temp_repo_with_ticket):
    """Test that edit --type updates ticket type."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["edit", ticket_id, "--type", "bug"])
    assert result.exit_code == 0

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["type"] == "bug"


def test_edit_updates_priority(runner, temp_repo_with_ticket):
    """Test that edit --priority updates ticket priority."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["edit", ticket_id, "--priority", "1"])
    assert result.exit_code == 0

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["priority"] == 1


def test_edit_updates_assignee(runner, temp_repo_with_ticket):
    """Test that edit --assignee updates ticket assignee."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["edit", ticket_id, "--assignee", "John Doe"])
    assert result.exit_code == 0

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["assignee"] == "John Doe"


def test_edit_adds_tags(runner, temp_repo_with_ticket):
    """Test that edit --tag adds tags to ticket."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["edit", ticket_id, "--tag", "urgent", "--tag", "backend"])
    assert result.exit_code == 0

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert "urgent" in data["tags"]
    assert "backend" in data["tags"]


def test_edit_removes_tags(runner, temp_repo_with_ticket):
    """Test that edit --remove-tag removes tags from ticket."""
    ticket_id = temp_repo_with_ticket

    # First add some tags
    runner.invoke(main, ["edit", ticket_id, "--tag", "urgent", "--tag", "backend"])

    # Then remove one
    result = runner.invoke(main, ["edit", ticket_id, "--remove-tag", "urgent"])
    assert result.exit_code == 0

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert "urgent" not in data["tags"]
    assert "backend" in data["tags"]


def test_edit_updates_description(runner, temp_repo_with_ticket):
    """Test that edit --description updates ticket description."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["edit", ticket_id, "--description", "New description text"])
    assert result.exit_code == 0

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["description"] == "New description text"


def test_edit_multiple_fields(runner, temp_repo_with_ticket):
    """Test that edit can update multiple fields at once."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, [
        "edit", ticket_id,
        "--title", "Multi-update",
        "--type", "feature",
        "--priority", "0",
        "--tag", "critical"
    ])
    assert result.exit_code == 0

    # Verify all changes
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["title"] == "Multi-update"
    assert data["type"] == "feature"
    assert data["priority"] == 0
    assert "critical" in data["tags"]


def test_edit_with_partial_id(runner, temp_repo_with_ticket):
    """Test that edit works with partial ID."""
    ticket_id = temp_repo_with_ticket
    partial_id = ticket_id[:5]

    result = runner.invoke(main, ["edit", partial_id, "--title", "Partial ID test"])
    assert result.exit_code == 0

    # Verify the change
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["title"] == "Partial ID test"


def test_edit_duplicate_tag_not_added(runner, temp_repo_with_ticket):
    """Test that adding a duplicate tag doesn't create duplicates."""
    ticket_id = temp_repo_with_ticket

    # Add tag twice
    runner.invoke(main, ["edit", ticket_id, "--tag", "urgent"])
    runner.invoke(main, ["edit", ticket_id, "--tag", "urgent"])

    # Verify only one occurrence
    result = runner.invoke(main, ["show", "--json", ticket_id])
    data = json.loads(result.output)
    assert data["tags"].count("urgent") == 1


# ============================================================================
# Integration Tests
# ============================================================================

def test_show_note_integration(runner, temp_repo):
    """Test full flow: create, note, show."""
    # Create ticket
    result = runner.invoke(main, ["create", "Integration test ticket"])
    ticket_id = result.output.strip()

    # Add note
    result = runner.invoke(main, ["note", ticket_id, "Integration note"])
    assert result.exit_code == 0

    # Show and verify
    result = runner.invoke(main, ["show", ticket_id])
    assert "Integration test ticket" in result.output
    assert "Integration note" in result.output


def test_json_output_serializable(runner, temp_repo_with_ticket):
    """Test that JSON output is fully serializable."""
    ticket_id = temp_repo_with_ticket

    # Add a note to test note serialization
    runner.invoke(main, ["note", ticket_id, "Serialization test"])

    result = runner.invoke(main, ["show", "--json", ticket_id])

    # Should be valid JSON
    data = json.loads(result.output)

    # Re-serialize to ensure all fields are JSON-serializable
    json_str = json.dumps(data)
    assert json_str is not None
    assert len(json_str) > 0


def test_raw_output_is_valid_markdown(runner, temp_repo_with_ticket):
    """Test that raw output is valid markdown with frontmatter."""
    ticket_id = temp_repo_with_ticket

    result = runner.invoke(main, ["show", "--raw", ticket_id])

    lines = result.output.split("\n")

    # Should start with frontmatter delimiter
    assert lines[0] == "---"

    # Should have closing frontmatter delimiter
    assert "---" in lines[1:]

    # Should contain required frontmatter fields
    output_text = result.output
    assert "id:" in output_text
    assert "title:" in output_text
    assert "type:" in output_text
    assert "status:" in output_text


# ============================================================================
# Edit Command - Flag and Editor Flow Tests
# ============================================================================

def _make_ticket(runner):
    result = runner.invoke(main, ["create", "Original", "-p", "2"])
    assert result.exit_code == 0
    storage = TicketStorage(load_config())
    return storage, storage.list_ids()[0]


def _fake_editor(tmp_path, body: str) -> str:
    """Create an editor script that runs `body` (Python) with the file as `path`."""
    script = tmp_path / "editor.py"
    script.write_text(f"import sys\npath = sys.argv[1]\n{body}\n")
    return f"{sys.executable} {script}"


def test_edit_flags_update_fields(runner, temp_repo):
    storage, tid = _make_ticket(runner)
    before = storage.get(tid).updated

    result = runner.invoke(
        main,
        ["edit", tid, "--title", "New", "-t", "bug", "-p", "1", "-a", "sam",
         "--tag", "a", "--tag", "b", "--description", "Desc"],
    )
    assert result.exit_code == 0
    assert f"Updated {tid}" in result.output

    t = storage.get(tid)
    assert (t.title, t.type.value, t.priority, t.assignee) == ("New", "bug", 1, "sam")
    assert t.tags == ["a", "b"]
    assert t.description == "Desc"
    assert t.updated > before


def test_edit_remove_tag(runner, temp_repo):
    storage, tid = _make_ticket(runner)
    runner.invoke(main, ["edit", tid, "--tag", "a", "--tag", "b"])
    result = runner.invoke(main, ["edit", tid, "--remove-tag", "a"])
    assert result.exit_code == 0
    assert storage.get(tid).tags == ["b"]


def test_edit_invalid_priority_rejected(runner, temp_repo):
    _, tid = _make_ticket(runner)
    result = runner.invoke(main, ["edit", tid, "-p", "9"])
    assert result.exit_code == 2


def test_edit_editor_saves_valid_change(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    before = storage.get(tid).updated
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path,
        "s = open(path).read().replace('title: Original', 'title: Edited')\n"
        "open(path, 'w').write(s)",
    ))
    result = runner.invoke(main, ["edit", tid])
    assert result.exit_code == 0
    assert f"Saved {tid}" in result.output
    t = storage.get(tid)
    assert t.title == "Edited"
    assert t.updated > before


def test_edit_editor_no_changes(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    before = storage.get(tid).updated
    monkeypatch.setenv("EDITOR", _fake_editor(tmp_path, "pass"))
    result = runner.invoke(main, ["edit", tid])
    assert result.exit_code == 0
    assert "No changes made" in result.output
    assert storage.get(tid).updated == before


def test_edit_editor_invalid_abort_leaves_original(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path, "open(path, 'w').write('---\\ntitle: [unclosed\\n---\\n')"
    ))
    result = runner.invoke(main, ["edit", tid], input="n\n")
    assert result.exit_code == 1
    assert "Aborted" in result.output
    assert storage.get(tid).title == "Original"


def test_edit_editor_rejects_id_change(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path,
        f"s = open(path).read().replace('id: {tid}', 'id: bg-other')\n"
        "open(path, 'w').write(s)",
    ))
    result = runner.invoke(main, ["edit", tid], input="n\n")
    assert result.exit_code == 1
    assert "cannot be changed" in result.output
    assert storage.get(tid).id == tid


def test_edit_editor_reopen_after_error(runner, temp_repo, tmp_path, monkeypatch):
    """First pass writes garbage; on re-open the editor fixes it."""
    storage, tid = _make_ticket(runner)
    created = storage.get(tid).created.isoformat()
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path,
        "s = open(path).read()\n"
        "if 'title: [' in s:\n"
        "    s = '---\\nid: " + tid + "\\ntitle: Fixed\\ncreated: " + created + "\\n---\\n'\n"
        "else:\n"
        "    s = '---\\ntitle: [unclosed\\n---\\n'\n"
        "open(path, 'w').write(s)",
    ))
    result = runner.invoke(main, ["edit", tid], input="y\n")
    assert result.exit_code == 0
    assert storage.get(tid).title == "Fixed"


def test_edit_editor_nonzero_exit(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path, "open(path, 'w').write('garbage')\nsys.exit(3)"
    ))
    result = runner.invoke(main, ["edit", tid])
    assert result.exit_code == 1
    assert storage.get(tid).title == "Original"


# ============================================================================
# Edit Command - Validation and Editor Handling Tests
# ============================================================================

def _run_editor_replace(runner, monkeypatch, tmp_path, tid, old, new, input_="n\n"):
    """Run `edit` with an editor that replaces `old` with `new` in the file."""
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path,
        f"s = open(path).read()\nassert {old!r} in s\n"
        f"open(path, 'w').write(s.replace({old!r}, {new!r}, 1))",
    ))
    return runner.invoke(main, ["edit", tid], input=input_)


def test_edit_editor_partial_id(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    result = _run_editor_replace(
        runner, monkeypatch, tmp_path, tid[:5], "title: Original", "title: Partial"
    )
    assert result.exit_code == 0
    assert storage.get(tid).title == "Partial"


def test_edit_editor_rejects_string_tags(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    result = _run_editor_replace(
        runner, monkeypatch, tmp_path, tid, "title: Original",
        "title: Original\ntags: abc",
    )
    assert result.exit_code == 1
    assert "'tags' must be a list" in result.output
    assert storage.get(tid).tags == []


def test_edit_editor_rejects_string_deps(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    result = _run_editor_replace(
        runner, monkeypatch, tmp_path, tid, "title: Original",
        "title: Original\ndeps: bg-x",
    )
    assert result.exit_code == 1
    assert "'deps' must be a list" in result.output
    assert storage.get(tid).deps == []


def test_edit_editor_empty_tags_clears(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    runner.invoke(main, ["edit", tid, "--tag", "a"])
    result = _run_editor_replace(
        runner, monkeypatch, tmp_path, tid, "tags:\n- a\n", "tags:\n",
    )
    assert result.exit_code == 0
    assert storage.get(tid).tags == []


def test_edit_editor_rejects_unknown_frontmatter_key(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    result = _run_editor_replace(
        runner, monkeypatch, tmp_path, tid, "title: Original",
        "title: Original\nextra_key: 1",
    )
    assert result.exit_code == 1
    assert "would be discarded" in result.output
    assert "extra_key" in result.output


def test_edit_editor_rejects_text_outside_sections(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    runner.invoke(main, ["edit", tid, "--description", "Desc"])
    result = _run_editor_replace(
        runner, monkeypatch, tmp_path, tid, "## Description",
        "stray text\n\n## Description",
    )
    assert result.exit_code == 1
    assert "would be discarded" in result.output
    assert storage.get(tid).description == "Desc"


def test_edit_editor_rejects_duplicate_section(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    runner.invoke(main, ["edit", tid, "--description", "First body"])
    result = _run_editor_replace(
        runner, monkeypatch, tmp_path, tid, "First body",
        "First body\n\n## Description\n\nSecond",
    )
    assert result.exit_code == 1
    assert "duplicate section" in result.output
    assert storage.get(tid).description == "First body"


def test_edit_editor_missing_created_is_restored(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    original = storage.get(tid).created
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path,
        "s = open(path).read()\n"
        "s = '\\n'.join(l for l in s.split('\\n') if not l.startswith('created:'))\n"
        "open(path, 'w').write(s.replace('title: Original', 'title: Changed'))",
    ))
    result = runner.invoke(main, ["edit", tid])
    assert result.exit_code == 0
    t = storage.get(tid)
    assert t.title == "Changed"
    assert t.created == original


def test_edit_editor_rejects_naive_created(runner, temp_repo, tmp_path, monkeypatch):
    storage, tid = _make_ticket(runner)
    original = storage.get(tid).created
    monkeypatch.setenv("EDITOR", _fake_editor(
        tmp_path,
        "import re\ns = open(path).read()\n"
        "s = re.sub(r'created: .*', 'created: \"2020-01-01T00:00:00\"', s)\n"
        "open(path, 'w').write(s)",
    ))
    result = runner.invoke(main, ["edit", tid], input="n\n")
    assert result.exit_code == 1
    assert "'created' must be" in result.output
    assert storage.get(tid).created == original


def test_edit_editor_empty_command(runner, temp_repo, monkeypatch):
    storage, tid = _make_ticket(runner)
    monkeypatch.setenv("EDITOR", "   ")
    result = runner.invoke(main, ["edit", tid])
    assert result.exit_code == 1
    assert "no editor configured" in result.output
    assert storage.get(tid).title == "Original"


def test_edit_editor_missing_binary(runner, temp_repo, monkeypatch):
    storage, tid = _make_ticket(runner)
    monkeypatch.setenv("EDITOR", "definitely-not-a-real-editor-xyz")
    result = runner.invoke(main, ["edit", tid])
    assert result.exit_code == 1
    assert "could not run editor" in result.output
    assert storage.get(tid).title == "Original"


def test_edit_editor_unbalanced_quotes(runner, temp_repo, monkeypatch):
    _, tid = _make_ticket(runner)
    monkeypatch.setenv("EDITOR", "vi 'unclosed")
    result = runner.invoke(main, ["edit", tid])
    assert result.exit_code == 1
    assert "could not run editor" in result.output
