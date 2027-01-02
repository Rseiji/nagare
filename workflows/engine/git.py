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
    """Move to a branch, created from the newest base unless it already exists.

    It also brings what the user sent to the branch, and stops if the two went apart.
    """
    _check_branch(branch)
    _git(folder, *LOGIN, "fetch", "--quiet", "origin")
    for existing in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        if _exists(folder, existing):
            _git(folder, "switch", "--quiet", branch)
            if _exists(folder, f"refs/remotes/origin/{branch}"):
                _git(folder, "merge", "--quiet", "--ff-only", f"origin/{branch}")
            return
    _git(folder, "switch", "--quiet", "--no-track", "--create", branch, f"origin/{base}")


def open_base(folder: Path, base: str) -> None:
    """Show the newest base, as it is on GitHub. What was not committed here is lost."""
    _git(folder, *LOGIN, "fetch", "--quiet", "origin")
    _git(folder, "switch", "--quiet", "--discard-changes", "--detach", f"origin/{base}")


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


def files(folder: Path) -> list[str]:
    """The files a commit would have: no ignored and no deleted ones."""
    listed = _git(folder, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return sorted({name for name in listed.split("\0") if name and _present(folder / name)})


def restore(folder: Path, paths: tuple[str, ...]) -> list[str]:
    """Put these paths back as in the last commit. Return what had been changed.

    The bytecode that Python writes when the check runs is removed too, but nobody changed it.
    """
    added = _git(folder, "ls-files", "-z", "--others", "--", *paths).split("\0")
    changed = _git(folder, "diff", "-z", "--name-only", "HEAD", "--", *paths).split("\0")
    added, changed = [name for name in added if name], [name for name in changed if name]
    for name in added:
        (folder / name).unlink()
    if changed:
        _git(folder, "checkout", "--quiet", "HEAD", "--", *changed)
    return sorted({*(name for name in added if not _is_bytecode(name)), *changed})


def ignore(folder: Path, patterns: list[str]) -> None:
    """Keep files out of the commits of this copy, without changing the project."""
    path = folder / ".git" / "info" / "exclude"
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(patterns) + "\n", encoding="utf-8")


def current_commit(folder: Path) -> str:
    return _git(folder, "rev-parse", "HEAD")


def changes(folder: Path, since: str) -> dict[str, str]:
    """Every file that is different from a commit, with A for added, D for deleted or M."""
    _git(folder, "add", "--all")
    listed = _git(folder, "diff", "--cached", "--no-renames", "--name-status", "-z", since)
    fields = [field for field in listed.split("\0") if field]
    return dict(zip(fields[1::2], fields[::2], strict=True))


def difference(folder: Path, since: str, names: list[str]) -> str:
    """What changed in these files, as `changes` found them."""
    options = ["--cached", "--no-renames", "--no-ext-diff", "--no-textconv", "--no-color"]
    return _git(folder, "--literal-pathspecs", "diff", *options, since, "--", *names)


def put_back(folder: Path, since: str, names: list[str]) -> None:
    """Make these files as they were in a commit. The ones it did not have are removed."""
    found = changes(folder, since)
    for name in names:
        if found.get(name) == "A":
            (folder / name).unlink(missing_ok=True)
        else:
            _git(folder, "--literal-pathspecs", "checkout", "--quiet", since, "--", name)


def _is_bytecode(name: str) -> bool:
    path = Path(name)
    return path.suffix == ".pyc" and path.parent.name == "__pycache__"


def _present(path: Path) -> bool:
    return path.is_file() or path.is_symlink()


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
