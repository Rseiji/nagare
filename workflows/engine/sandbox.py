"""Runs code that an agent wrote, without network and without the user's files.

The script checks the work by running it, so this protects the user's machine
in the same way the sandbox of Claude Code does while the agent works.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_SECONDS = 10 * 60


class SandboxError(Exception):
    """The isolation did not work, so nothing was run."""


@dataclass(frozen=True)
class Result:
    code: int
    output: str


def run(
    command: list[str],
    folder: Path,
    read_only: dict[Path, Path] | None = None,
    timeout_seconds: float = TIMEOUT_SECONDS,
) -> Result:
    """Run a command that can only change `folder`. `read_only` maps a place to its source."""
    folder = folder.resolve()
    arguments = [
        *("bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv"),
        *("--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc"),
    ]
    # /mnt holds the Windows disks on WSL, and /run the sockets of other programs.
    for hidden in (Path("/tmp"), Path("/run"), Path("/mnt"), Path.home()):
        if hidden.is_dir():
            arguments += ["--tmpfs", str(hidden)]
    arguments += ["--bind", str(folder), str(folder)]
    for place, source in (read_only or {}).items():
        arguments += ["--ro-bind", str(source.resolve()), str(place)]
    arguments += [
        *("--setenv", "PATH", "/usr/bin:/bin", "--setenv", "HOME", "/tmp"),
        *("--setenv", "LANG", "C.UTF-8", "--chdir", str(folder), "--"),
    ]
    try:
        done = subprocess.run(
            [*arguments, *command],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
    except FileNotFoundError as error:
        raise SandboxError("'bwrap' was not found. Install the bubblewrap package.") from error
    except subprocess.TimeoutExpired:
        return Result(124, f"It took more than {timeout_seconds / 60:g} minutes and was ended.")
    if done.returncode != 0 and done.stdout.startswith("bwrap: "):
        raise SandboxError(f"The isolation failed: {done.stdout.strip()[-500:]}")
    return Result(done.returncode, done.stdout)
