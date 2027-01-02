"""Git against a repository on this disk. Nothing leaves the machine."""

import subprocess

import pytest

from workflows.engine.git import GitError, clone, commit, push, start_branch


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
