"""Installs Nagare on this machine and updates it. The adapter knows where each file goes."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from adapters import claude_code, claude_hooks, manifests
from adapters.claude_code import InstallError, Report
from workflows.engine import config, gate, roster, state

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "https://github.com/Rseiji/nagare"
BRANCH = "main"
PARTS = ("adapters", "config", "hooks", "rules", "scripts", "skills", "workflows")
LAUNCHER_MARK = "# Created by Nagare. An update writes this file again."


def install(windows: bool = False) -> None:
    """Copy this version to the user's folders. Also replaces an older version."""
    if sys.version_info < (3, 12):  # noqa: UP036
        raise InstallError("Nagare needs Python 3.12 or newer.")
    if not (ROOT / "skills").is_dir():
        raise InstallError("This is the installed copy. To get a new version, use `nagare update`.")
    _refuse_during_a_step()
    # Everything that can fail is checked first, so an error leaves nothing half done.
    windows = windows or _installed().get("windows", False)
    far = _windows_folder() if windows else None
    launcher = _launcher()
    folder = _folder()
    first = not claude_code.command_file(folder).exists()
    mine = config.read(config.user_file()) if config.user_file().exists() else None
    settings, notes = config.update(
        _old_defaults(folder), config.read(ROOT / "config" / "settings.json"), mine
    )
    roster.load(settings)

    command = shlex.quote(str(launcher))
    _show(folder, claude_code.install(ROOT, folder, command))
    if far:
        distribution = os.environ["WSL_DISTRO_NAME"]
        _show(
            far,
            claude_code.install(ROOT, far, f"wsl.exe -d {distribution} -- {command}", False),
        )
    script = shlex.quote(str(claude_code.command_file(folder)))
    text = f'#!/bin/sh\n{LAUNCHER_MARK}\nexec python3 {script} "$@"\n'
    claude_code.write(launcher, text.encode())
    launcher.chmod(0o755)
    details = {**version(ROOT), "windows": windows}
    claude_code.write(_details_file(), (json.dumps(details, indent=2) + "\n").encode())

    if settings != mine:
        backup = config.save(settings)
        print(f"{config.user_file()}: {'updated' if backup else 'created, with the defaults'}")
        if backup:
            print(f"  What was there before is in {backup}")
    for note in notes:
        print(f"  {note}")

    print(f"Installed: {describe(details)}")
    if str(launcher.parent) not in os.environ.get("PATH", "").split(os.pathsep):
        print(f"{launcher.parent} is not in your PATH. Until you add it, use {launcher}")
    if first:
        print("\nTo choose what is allowed in each service, run `nagare configure` in a terminal.")
        print("To connect it to the board, run `nagare login` once.")
        print("Then open a new chat, in any folder, and ask to build a feature with Nagare.")
    elif waiting := without_rules():
        print(f"\nThe access rules of {', '.join(waiting)} are not in use, so no workflow starts.")
        print("Run `nagare configure` in a terminal.")


def _old_defaults(folder: Path) -> dict[str, Any]:
    """The ones of the version that is installed. They tell what the user changed."""
    path = folder / claude_code.PROGRAM / "config" / "settings.json"
    return config.read(path) if path.exists() else {}


def without_rules() -> list[str]:
    """The services with rules that the user did not choose yet, or that changed in one place."""
    hooks = claude_hooks.load(claude_code.settings_file())
    return [item.title for item in manifests.load() if not gate.follows(hooks, item.name)]


def update(source: Path | None = None) -> None:
    """Install the newest version from GitHub, or from a folder with the repository."""
    _refuse_during_a_step()
    if source:
        _install_from(source.resolve())
        return
    with tempfile.TemporaryDirectory(prefix="nagare-update-") as name:
        folder = Path(name) / "nagare"
        print(f"Downloading {REPOSITORY}")
        command = ["git", "clone", "--quiet", "--branch", BRANCH, "--", REPOSITORY, str(folder)]
        try:
            done = subprocess.run(
                command,
                env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise InstallError(f"The download failed: {error}") from error
        if done.returncode != 0:
            raise InstallError(f"The download failed: {done.stderr.strip()[-500:]}")
        _install_from(folder)


def _install_from(source: Path) -> None:
    script = source / "scripts" / "nagare.py"
    if not script.is_file() or not (source / "skills").is_dir():
        raise InstallError(f"{source} is not the Nagare repository.")
    _show_commits(source)
    # The new version installs itself, because it knows its own files.
    done = subprocess.run([sys.executable, str(script), "install"], check=False)
    if done.returncode != 0:
        raise InstallError("The new version could not be installed. See the message above.")


def _show_commits(source: Path) -> None:
    before = _installed().get("commit")
    if not before:
        return
    found = _git(source, "log", "--format=  %h %s", f"{before}..HEAD")
    if found:
        print(f"New since your version:\n{found}")
    sys.stdout.flush()


def _refuse_during_a_step() -> None:
    busy = [run.id for run in state.list_runs() if run.data["running"] and state.is_locked(run)]
    if busy:
        raise InstallError(f"{', '.join(busy)} is in the middle of a step. Wait for it to end.")


def _folder() -> Path:
    return claude_code.config_folder()


def _launcher() -> Path:
    """The short command. A file of another program with this name is not replaced."""
    path = Path.home() / ".local" / "bin" / "nagare"
    ours = path.is_file() and LAUNCHER_MARK.encode() in path.read_bytes()
    if path.is_symlink() or (path.exists() and not ours):
        raise InstallError(f"{path} already exists and is not from Nagare. Nothing changed.")
    return path


def _details_file() -> Path:
    return _folder() / claude_code.PROGRAM / "version.json"


def _installed() -> dict[str, Any]:
    """Which version is installed and how. Empty when it is not known."""
    try:
        details = json.loads(_details_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return details if isinstance(details, dict) else {}


def version(source: Path) -> dict[str, Any]:
    commit = _git(source, "rev-parse", "HEAD")
    return {
        "commit": commit,
        "title": _git(source, "log", "-1", "--format=%s"),
        "changed": bool(commit and _git(source, "status", "--porcelain", "--", *PARTS)),
    }


def describe(details: dict[str, Any]) -> str:
    if not details["commit"]:
        return "a version without a known commit"
    text = f"{details['commit'][:7]} {details['title']}"
    return f"{text} (with changes that were not committed)" if details["changed"] else text


def _git(source: Path, *arguments: str) -> str | None:
    """Ask git about the source. A copy without history has no answer."""
    if not (source / ".git").exists() or not shutil.which("git"):
        return None
    done = subprocess.run(
        ["git", "-C", str(source), *arguments], capture_output=True, text=True, check=False
    )
    return done.stdout.rstrip() if done.returncode == 0 else None


def _windows_folder() -> Path:
    """The .claude of the Windows user, seen from WSL."""
    if not os.environ.get("WSL_DISTRO_NAME"):
        raise InstallError("Installing for Windows only works inside WSL.")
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
