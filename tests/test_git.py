"""Git against a repository on this disk. Nothing leaves the machine."""

import subprocess

import pytest

from workflows.engine.gate import AccessError
from workflows.engine.git import (
    GitError,
    clone,
    commit,
    current_branch,
    files,
    github_name,
    open_base,
    push,
    restore,
    start_branch,
)


def git(folder, *arguments):
    done = subprocess.run(
        ["git", *arguments], cwd=folder, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture(autouse=True)
def identity(monkeypatch):
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


@pytest.fixture
def remote(tmp_path):
    seed = tmp_path / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    (seed / "README.md").write_text("hello\n")
    git(seed, "add", ".")
    git(seed, "commit", "-q", "-m", "first")
    git(tmp_path, "clone", "-q", "--bare", "seed", "remote.git")
    return tmp_path / "remote.git"


@pytest.fixture
def copy(remote, tmp_path):
    folder = tmp_path / "work" / "copy"
    clone(str(remote), folder)
    return folder


def test_cloning_twice_keeps_the_work(remote, copy):
    (copy / "new.txt").write_text("x")
    clone(str(remote), copy)
    assert (copy / "new.txt").exists()
    with pytest.raises(GitError, match="is a copy of"):
        clone("https://example.com/other.git", copy)


def test_a_clone_cut_in_the_middle_starts_again(remote, tmp_path):
    partial = tmp_path / ".copy.partial"
    partial.mkdir()
    (partial / "junk").write_text("x")
    clone(str(remote), tmp_path / "copy")
    assert (tmp_path / "copy/README.md").exists()
    assert not partial.exists()


def test_a_folder_with_other_files_is_not_touched(remote, tmp_path):
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine/notes.txt").write_text("x")
    with pytest.raises(GitError, match="not empty"):
        clone(str(remote), tmp_path / "mine")


def test_every_action_can_be_repeated(remote, copy):
    for _ in range(2):
        start_branch(copy, "feat/rse-1-part", "main")
    (copy / "new.txt").write_text("x")
    assert commit(copy, "feat: part")
    assert not commit(copy, "feat: part")
    for _ in range(2):
        push(copy, "feat/rse-1-part")
    assert git(remote, "rev-list", "--count", "main..feat/rse-1-part") == "1"


def test_a_lost_copy_continues_from_the_branch_that_was_sent(remote, copy, tmp_path):
    start_branch(copy, "feat/x", "main")
    (copy / "new.txt").write_text("x")
    commit(copy, "feat: x")
    push(copy, "feat/x")
    other = tmp_path / "other"
    clone(str(remote), other)
    start_branch(other, "feat/x", "main")
    assert (other / "new.txt").exists()


def test_a_new_branch_starts_from_the_newest_base(remote, copy, tmp_path):
    seed = tmp_path / "seed"
    (seed / "merged.txt").write_text("x")
    git(seed, "add", ".")
    git(seed, "commit", "-q", "-m", "merged by the user")
    git(seed, "push", "-q", str(remote), "main")
    start_branch(copy, "feat/next", "main")
    assert (copy / "merged.txt").exists()


def test_commits_of_others_are_never_erased(remote, copy, tmp_path):
    other = tmp_path / "other"
    clone(str(remote), other)
    for folder in (copy, other):
        start_branch(folder, "feat/x", "main")
        (folder / "new.txt").write_text(folder.name)
        commit(folder, "feat: x")
    push(other, "feat/x")
    with pytest.raises(GitError, match="rejected"):
        push(copy, "feat/x")


@pytest.mark.parametrize("branch", ["main", "develop", "--force", "a..b", "x:main", ""])
def test_some_branches_are_refused(copy, branch):
    with pytest.raises(GitError):
        push(copy, branch)
    with pytest.raises(GitError):
        start_branch(copy, branch, "main")


def test_nothing_is_committed_on_main(copy):
    (copy / "new.txt").write_text("x")
    with pytest.raises(GitError, match="Only the user merges"):
        commit(copy, "feat: x")


def test_a_hook_left_in_the_copy_does_not_run(copy, tmp_path):
    hook = copy / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\ntouch {tmp_path}/ran\n")
    hook.chmod(0o755)
    start_branch(copy, "feat/x", "main")
    (copy / "new.txt").write_text("x")
    assert commit(copy, "feat: x")
    assert not (tmp_path / "ran").exists()


def test_what_the_user_sent_to_the_branch_is_kept(remote, copy, tmp_path):
    other = tmp_path / "other"
    clone(str(remote), other)
    start_branch(copy, "feat/x", "main")
    (copy / "new.txt").write_text("x")
    commit(copy, "feat: x")
    push(copy, "feat/x")
    start_branch(other, "feat/x", "main")
    (other / "fix.txt").write_text("by the user")
    commit(other, "fix: y")
    push(other, "feat/x")
    start_branch(copy, "feat/x", "main")
    assert (copy / "fix.txt").exists()


def test_protected_files_go_back_to_the_last_commit(copy):
    start_branch(copy, "feat/x", "main")
    (copy / "safe").mkdir()
    (copy / "safe/one.txt").write_text("1")
    (copy / "safe/two.txt").write_text("2")
    (copy / "check.py").write_text("ok")
    commit(copy, "feat: x")
    protected = ("check.py", "safe", "missing.txt")
    assert restore(copy, protected) == []

    (copy / "check.py").write_text("cheat")
    (copy / "safe/one.txt").unlink()
    (copy / "safe/ação nova.txt").write_text("x")
    (copy / "free.txt").write_text("x")
    assert restore(copy, protected) == ["check.py", "safe/ação nova.txt", "safe/one.txt"]
    assert (copy / "check.py").read_text() == "ok"
    assert files(copy) == ["README.md", "check.py", "free.txt", "safe/one.txt", "safe/two.txt"]


def test_what_python_generates_is_removed_and_is_not_a_change(copy):
    start_branch(copy, "feat/x", "main")
    (copy / "safe/__pycache__").mkdir(parents=True)
    (copy / ".gitignore").write_text("__pycache__/\n")
    (copy / "safe/test_a.py").write_text("1")
    commit(copy, "feat: x")
    generated = copy / "safe/__pycache__/test_a.cpython-312.pyc"
    generated.write_bytes(b"x")
    assert restore(copy, ("safe",)) == []
    assert not generated.exists()

    # Anything else is still a change, also beside the generated files.
    generated.write_bytes(b"x")
    (copy / "safe/__pycache__/conftest.py").write_text("x")
    (copy / "safe/loose.pyc").write_bytes(b"x")
    assert restore(copy, ("safe",)) == ["safe/__pycache__/conftest.py", "safe/loose.pyc"]
    assert files(copy) == [".gitignore", "README.md", "safe/test_a.py"]


def test_ignored_and_deleted_files_are_not_listed(copy):
    (copy / ".gitignore").write_text("*.log\n")
    (copy / "a.log").write_text("x")
    (copy / "README.md").unlink()
    assert files(copy) == [".gitignore"]


def test_the_newest_base_can_be_seen_again_and_again(copy, tmp_path, remote):
    seed = tmp_path / "seed"
    for text in ("one", "two"):
        (seed / "README.md").write_text(text)
        git(seed, "commit", "-q", "-a", "-m", text)
        git(seed, "push", "-q", str(remote), "main")
        (copy / "README.md").write_text("formatted here")
        open_base(copy, "main")
        assert (copy / "README.md").read_text() == text


def test_git_does_not_reach_github_without_a_rule(copy, tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    url = "https://github.invalid/me/app.git"
    with pytest.raises(AccessError, match="git_fetch"):
        clone(url, tmp_path / "other")
    start_branch(copy, "feat/x", "main")
    git(copy, "remote", "set-url", "origin", url)
    with pytest.raises(AccessError, match="git_push"):
        push(copy, "feat/x")
    with pytest.raises(AccessError, match="git_fetch"):
        start_branch(copy, "feat/y", "main")


def test_the_git_hooks_run_only_in_a_folder_of_the_user(copy):
    start_branch(copy, "feat/x", "main")
    hook = copy / ".git" / "hooks" / "pre-push"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho refused by the hook >&2\nexit 1\n")
    hook.chmod(0o755)
    (copy / "new.txt").write_text("x")
    commit(copy, "feat: x")
    with pytest.raises(GitError, match="refused by the hook"):
        push(copy, "feat/x", own_hooks=True)
    push(copy, "feat/x")


@pytest.mark.parametrize(
    ("url", "name"),
    [
        ("https://github.com/team/app.git", "team/app"),
        ("https://user@github.com/team/app", "team/app"),
        ("git@github.com:team/my.app.git", "team/my.app"),
        ("ssh://git@github.com/team/app.git", "team/app"),
        ("https://github.com.other.com/team/app.git", None),
        ("https://other.com/github.com/team/app.git", None),
        ("https://gitlab.com/team/app.git", None),
    ],
)
def test_the_repository_comes_from_the_address(copy, url, name):
    git(copy, "remote", "set-url", "origin", url)
    if name:
        assert github_name(copy) == name
    else:
        with pytest.raises(GitError, match="not a repository on GitHub"):
            github_name(copy)


def test_a_folder_without_a_branch_is_reported(copy):
    assert current_branch(copy) == "main"
    git(copy, "switch", "-q", "--detach")
    with pytest.raises(GitError, match="not in a branch"):
        current_branch(copy)
