"""Tests for sync command."""

import subprocess

from bodega.cli import main
from bodega.storage import init_repository


# ============================================================================
# Sync Command Tests
# ============================================================================

def test_sync_command_requires_git_repo(runner):
    """Test that sync fails if not in a git repository."""
    with runner.isolated_filesystem():
        init_repository()

        result = runner.invoke(main, ["sync"])

        assert result.exit_code != 0
        assert "Not in a git repository" in result.output


def test_sync_command_requires_bodega_init(runner, temp_git_repo):
    """Test that sync fails if bodega not initialized."""
    result = runner.invoke(main, ["sync"])
    print(result.output)

    assert result.exit_code != 0
    assert "Not in a bodega repository" in result.output


def test_sync_command_basic(runner, temp_git_repo):
    """Test basic sync command execution."""
    # Initialize bodega with worktree
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    print(result.output)
    assert result.exit_code == 0

    # Commit initial worktree setup
    subprocess.run(
        ["git", "add", ".bodega/"],
        check=True,
        capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial bodega worktree setup"],
        check=True,
        capture_output=True
    )

    # Create a ticket
    result = runner.invoke(main, ["create", "Test ticket"])
    print(result.output)
    assert result.exit_code == 0

    # Sync
    result = runner.invoke(main, ["sync"])
    print(result.output)
    assert result.exit_code == 0
    assert "Merged" in result.output
    assert "bodega → main" in result.output or "bodega → master" in result.output


def test_sync_command_dry_run(runner, temp_git_repo):
    """Test sync --dry-run doesn't make changes."""
    # Initialize bodega
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    assert result.exit_code == 0

    # Commit initial worktree setup
    subprocess.run(
        ["git", "add", ".bodega/"],
        check=True,
        capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial bodega worktree setup"],
        check=True,
        capture_output=True
    )

    # Create a ticket
    result = runner.invoke(main, ["create", "Test ticket"])
    assert result.exit_code == 0

    # Dry run
    result = runner.invoke(main, ["sync", "--dry-run"])

    assert result.exit_code == 0
    assert "Sync status:" in result.output
    assert "commits" in result.output


def test_sync_command_no_merge_main(runner, temp_git_repo):
    """Test sync --no-merge-main flag."""
    # Initialize bodega
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    assert result.exit_code == 0

    # Commit initial worktree setup
    subprocess.run(
        ["git", "add", ".bodega/"],
        check=True,
        capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial bodega worktree setup"],
        check=True,
        capture_output=True
    )

    # Create a ticket
    result = runner.invoke(main, ["create", "Test ticket"])
    assert result.exit_code == 0

    # Sync without merging to main
    result = runner.invoke(main, ["sync", "--no-merge-main"])

    assert result.exit_code == 0
    # Should not mention merge to main
    output_lower = result.output.lower()
    assert "bodega → main" not in output_lower and "bodega → master" not in output_lower


def test_sync_command_with_uncommitted_changes(runner, temp_git_repo):
    """Test sync fails with uncommitted changes in .bodega."""
    # Initialize bodega
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    assert result.exit_code == 0

    # Commit initial worktree setup
    subprocess.run(
        ["git", "add", ".bodega/"],
        check=True,
        capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial bodega worktree setup"],
        check=True,
        capture_output=True
    )

    # Create uncommitted file in .bodega
    bodega_dir = temp_git_repo / ".bodega"
    test_file = bodega_dir / "test.txt"
    test_file.write_text("uncommitted")

    # Sync should fail
    result = runner.invoke(main, ["sync"])

    assert result.exit_code != 0
    assert "Uncommitted changes" in result.output


def test_sync_command_updates_main_branch(runner, temp_git_repo):
    """Test that sync creates files in main branch's .bodega."""
    # Initialize bodega
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    assert result.exit_code == 0

    # Commit initial worktree setup
    subprocess.run(
        ["git", "add", ".bodega/"],
        check=True,
        capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial bodega worktree setup"],
        check=True,
        capture_output=True
    )

    # Create a ticket
    result = runner.invoke(main, ["create", "Test ticket"])
    assert result.exit_code == 0
    ticket_id = result.output.strip()

    # Sync
    result = runner.invoke(main, ["sync"])
    assert result.exit_code == 0

    # Check that ticket file appears in main's .bodega (uncommitted)
    bodega_dir = temp_git_repo / ".bodega"
    ticket_file = bodega_dir / f"{ticket_id}.md"

    # File is created and committed
    assert ticket_file.exists()

    # Git is clean
    git_status = subprocess.run(
        ["git", "status", "--porcelain"],
        capture_output=True,
        text=True
    )
    assert git_status.stdout.strip() == ""


# ============================================================================
# Integration Tests
# ============================================================================

def test_full_workflow_create_sync_commit(runner, temp_git_repo):
    """Test full workflow: init, create tickets, sync, commit."""
    # 1. Initialize bodega
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    assert result.exit_code == 0

    # Commit initial worktree setup
    subprocess.run(
        ["git", "add", ".bodega/"],
        check=True,
        capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial bodega worktree setup"],
        check=True,
        capture_output=True
    )

    # 2. Create multiple tickets
    ticket_ids = []
    for i in range(3):
        result = runner.invoke(main, ["create", f"Ticket {i+1}"])
        assert result.exit_code == 0
        ticket_ids.append(result.output.strip())

    # 3. List tickets (should show all 3)
    result = runner.invoke(main, ["list"])
    assert result.exit_code == 0
    for ticket_id in ticket_ids:
        assert ticket_id in result.output

    # 4. Sync to main
    result = runner.invoke(main, ["sync"])
    assert result.exit_code == 0

    # 5. Verify tickets exist in main's .bodega
    bodega_dir = temp_git_repo / ".bodega"
    for ticket_id in ticket_ids:
        ticket_file = bodega_dir / f"{ticket_id}.md"
        assert ticket_file.exists()


def test_workflow_with_ticket_updates(runner, temp_git_repo):
    """Test workflow with creating, updating, and syncing tickets."""
    # Initialize
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    assert result.exit_code == 0

    # Commit initial worktree setup
    subprocess.run(
        ["git", "add", ".bodega/"],
        check=True,
        capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial bodega worktree setup"],
        check=True,
        capture_output=True
    )

    # Create ticket
    result = runner.invoke(main, ["create", "Initial ticket"])
    assert result.exit_code == 0
    ticket_id = result.output.strip()

    # Update ticket (e.g., close it)
    result = runner.invoke(main, ["close", ticket_id])
    assert result.exit_code == 0

    # Sync
    result = runner.invoke(main, ["sync"])
    assert result.exit_code == 0

    # Verify ticket is closed in synced files
    bodega_dir = temp_git_repo / ".bodega"
    ticket_file = bodega_dir / f"{ticket_id}.md"

    # After sync, file should exist in main's .bodega (uncommitted)
    # Check via git diff
    git_diff = subprocess.run(
        ["git", "diff", "HEAD", str(ticket_file)],
        capture_output=True,
        text=True
    )
    # Should show the file as new or modified
    assert len(git_diff.stdout) > 0 or ticket_file.exists()


# ============================================================================
# Safety Tests
# ============================================================================

def _git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True)


def _init_bodega(runner):
    result = runner.invoke(main, ["init", "--branch", "bodega"])
    assert result.exit_code == 0, result.output
    _git("add", ".bodega/")
    _git("commit", "-m", "Initial bodega worktree setup")


def test_sync_refuses_on_feature_branch(runner, temp_git_repo):
    """Sync must not merge a feature branch (WIP code) into the bodega branch."""
    _init_bodega(runner)
    _git("checkout", "-b", "feature/wip")
    (temp_git_repo / "wip.py").write_text("half done\n")
    _git("add", "wip.py")
    _git("commit", "-m", "WIP")

    result = runner.invoke(main, ["sync"])

    assert result.exit_code != 0
    assert "Refusing to sync from 'feature/wip'" in result.output
    tree = _git("ls-tree", "-r", "--name-only", "bodega").stdout
    assert "wip.py" not in tree


def test_sync_allow_any_branch_overrides(runner, temp_git_repo):
    """--allow-any-branch lets sync run from a feature branch."""
    _init_bodega(runner)
    _git("checkout", "-b", "feature/x")

    result = runner.invoke(main, ["sync", "--allow-any-branch"])

    assert result.exit_code == 0, result.output
    assert "feature/x → bodega" in result.output


def test_sync_dry_run_allowed_on_feature_branch(runner, temp_git_repo):
    """Dry-run changes nothing, so it is not blocked off main."""
    _init_bodega(runner)
    _git("checkout", "-b", "feature/x")

    result = runner.invoke(main, ["sync", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert "Sync status" in result.output


def test_sync_configured_main_branch(runner, temp_git_repo):
    """git.main_branch in config selects the branch sync may run from."""
    _init_bodega(runner)
    config_path = temp_git_repo / ".bodega" / "config.yaml"
    config_path.write_text(
        config_path.read_text().replace("  branch: bodega\n", "  branch: bodega\n  main_branch: develop\n")
    )
    _git("add", ".bodega/")
    _git("commit", "-m", "Set main_branch")
    _git("checkout", "-b", "develop")

    result = runner.invoke(main, ["sync"])
    assert result.exit_code == 0, result.output
    _git("checkout", "main")
    result = runner.invoke(main, ["sync"])
    assert result.exit_code != 0
    assert "Refusing to sync from 'main'" in result.output


def test_sync_fails_loudly_on_unrelated_histories(runner, temp_git_repo):
    """A merge git refuses (not a conflict) must be an error, not 'auto-resolved'."""
    _init_bodega(runner)
    # Rewrite main so it no longer shares history with the bodega branch
    # (what a shallow clone looks like to git).
    _git("checkout", "--orphan", "rewritten")
    _git("commit", "-m", "Rewritten root")
    _git("branch", "-M", "rewritten", "main")

    result = runner.invoke(main, ["sync"])

    assert result.exit_code != 0
    assert "Failed to merge" in result.output
    assert "unrelated histories" in result.output
    assert "auto-resolved" not in result.output


def test_sync_requires_worktree(runner, temp_git_repo):
    """Missing worktree gives a helpful error instead of a traceback."""
    _init_bodega(runner)
    _git("worktree", "remove", "--force", ".bodega/worktree")

    result = runner.invoke(main, ["sync"])

    assert result.exit_code != 0
    assert "Worktree not found" in result.output
    assert "bodega init" in result.output
