#!/usr/bin/env python3
"""Installs Nagare on this machine, or updates it. Run it with --help to see the options."""

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SOURCE))

from adapters import claude_code
from adapters.claude_code import InstallError, Report


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="install", description="Copies Nagare to the folder of Claude Code."
    )
    parser.add_argument(
        "--windows",
        action="store_true",
        help="from WSL, also install for Claude Code on Windows, such as the desktop app",
    )
    options = parser.parse_args(arguments)
    try:
        if sys.version_info < (3, 12):  # noqa: UP036
            raise InstallError("Nagare needs Python 3.12 or newer.")
        # Both folders are found first, so an error leaves nothing half done.
        windows = _windows_folder() if options.windows else None
        folder = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").absolute()
        command = f"python3 {shlex.quote(str(claude_code.command_file(folder)))}"
        _show(folder, claude_code.install(SOURCE, folder, command))
        if windows:
            far = f"wsl.exe -d {os.environ['WSL_DISTRO_NAME']} -- {command}"
            _show(windows, claude_code.install(SOURCE, windows, far, program=False))
    except (InstallError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"\nTo connect it to Linear, run once:\n\n  {command} login\n")
    print("Then open a new chat, in any folder, and ask to build a feature with Nagare.")
    return 0


def _windows_folder() -> Path:
    """The .claude of the Windows user, seen from WSL."""
    if not os.environ.get("WSL_DISTRO_NAME"):
        raise InstallError("--windows only works inside WSL.")
    try:
        home = subprocess.run(
            ["/mnt/c/Windows/System32/cmd.exe", "/c", "echo %USERPROFILE%"],
            cwd="/mnt/c",
            capture_output=True,
            timeout=30,
            check=True,
        ).stdout.decode("utf-8", "replace")
        path = subprocess.run(
            ["wslpath", "-u", home.strip()], capture_output=True, text=True, timeout=30, check=True
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise InstallError(f"The Windows user was not found: {error}") from error
    if not Path(path).is_dir():
        raise InstallError(f"The folder of the Windows user was not found: {home.strip()}")
    return Path(path) / ".claude"


def _show(folder: Path, report: Report) -> None:
    changes = f"{len(report.written)} files written, {len(report.removed)} removed"
    print(f"{folder}: {changes if report.written or report.removed else 'already up to date'}")
    if report.backup:
        print(f"  What was there before is in {report.backup}")


if __name__ == "__main__":
    sys.exit(main())
