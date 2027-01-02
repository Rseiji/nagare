"""The git commands the script runs in the copy of a project. Agents never run git."""

import re
import shutil
import subprocess
from pathlib import Path

LONG_LIVED = ("main", "master", "develop")

# The files come from an agent, so nothing in the copy may run while git works.
SAFE = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]
LOGIN = ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]


class GitError(Exception):
    """A git command failed or was refused."""


def clone(url: str, folder: Path) -> None:
    """Make the copy, or keep the one that is already there."""
    if (folder / ".git").is_dir():
        current = _git(folder, "remote", "get-url", "origin")
        if current != url:
            raise GitError(f"{folder} is a copy of {current}, not of {url}.")
        return
    if folder.exists() and any(folder.iterdir()):
        raise GitError(f"{folder} is not empty and is not a copy of a project.")
    # Clone aside and move at the end: a crash never leaves half a copy.
    folder.parent.mkdir(parents=True, exist_ok=True)
    partial = folder.with_name(f".{folder.name}.partial")
    if partial.exists():
        shutil.rmtree(partial)
    _run([*LOGIN, "clone", "--quiet", "--", url, str(partial)], folder.parent)
    if folder.exists():
        folder.rmdir()
    partial.rename(folder)


def start_branch(folder: Path, branch: str, base: str) -> None:
    """Move to a branch, created from the newest base unless it already exists."""
    _check_branch(branch)
    _git(folder, *LOGIN, "fetch", "--quiet", "origin")
    for existing in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        if _exists(folder, existing):
            _git(folder, "switch", "--quiet", branch)
            return
    _git(folder, "switch", "--quiet", "--no-track", "--create", branch, f"origin/{base}")


def commit(folder: Path, message: str) -> bool:
    """Commit everything that changed. Return False if nothing did."""
    _check_branch(_git(folder, "branch", "--show-current"))
    _git(folder, "add", "--all")
    if not _git(folder, "status", "--porcelain"):
        return False
    _git(folder, "commit", "--quiet", "--message", message)
    return True


def push(folder: Path, branch: str) -> None:
    """Send the branch. It never forces, so it cannot erase someone else's commits."""
    _check_branch(branch)
    _git(folder, *LOGIN, "push", "--quiet", "origin", f"refs/heads/{branch}:refs/heads/{branch}")


def _check_branch(branch: str) -> None:
    if branch in LONG_LIVED:
        raise GitError(f"The script never writes to '{branch}'. Only the user merges.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch) or ".." in branch:
        raise GitError(f"'{branch}' is not a valid branch name.")


def _exists(folder: Path, reference: str) -> bool:
    return bool(_git(folder, "for-each-ref", "--format=%(refname)", reference))


def _git(folder: Path, *arguments: str) -> str:
    return _run(list(arguments), folder)


def _run(arguments: list[str], folder: Path) -> str:
    try:
        done = subprocess.run(
            ["git", *SAFE, *arguments],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as error:
        raise GitError("git took more than 5 minutes.") from error
    if done.returncode != 0:
        raise GitError(f"git failed: {done.stderr.strip()[-500:]}")
    return done.stdout.strip()
